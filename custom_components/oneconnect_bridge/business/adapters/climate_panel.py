"""``1`` 服务：一个服务承载整台空调，整机通过一个 ``climate`` 实体控制。

多数空调 Profile 把电源、模式、温度、风速拆成多条服务（``switch`` /
``mode`` / ``temperature`` / ``fan``）。部分品牌空调不同：只有一条
``serviceId: 1`` / ``serviceType: 1`` 的服务，一次声明 ``on``、
``operationMode``、``currentTemperature``、``targetTemperature``、
``windSpeed``、``windDirection`` 等全部特性，本模块按单条服务整机读写。

默认契约来源
    prodId    : ``100g``
    Profile   : https://smarthome-drcn.dbankcdn.com/device/guide/100g/100g.json
    services  : ``1`` / ``1``
    特性      : ``on`` bool RW、``operationMode`` int RW（1 自动 2 制冷 3 制热
                4 送风 5 抽湿 7 送风）、``currentTemperature`` int R（单位 0.1℃）、
                ``targetTemperature`` int RW（单位 0.1℃，步长 10）、
                ``windSpeed`` int RW（1..5，无名称）、``windDirection`` int RW
                （1..4，无名称）
    未验证    : 仅按 Profile 实现，尚未在真实投影中验证；``windSpeed`` /
                ``windDirection`` 的枚举没有名称，取值顺序需实测后写进契约。

contract
    mode_values       : HA hvac 模式 -> 云端 ``operationMode``，默认
                        ``{auto: 1, cool: 2, heat: 3, fan_only: 4, dry: 5}``
    on_mode           : 云端从关机切到开机时使用的 hvac 模式，默认 ``cool``
    temperature_scale : 云端每 1℃ 的数值，默认 1；单位 ``0.1℃`` 时填 10
    speed_values      : HA fan_mode -> 云端 ``windSpeed``；不填则不上报也不下发风速
    swing_values      : HA swing_mode -> 云端 ``windDirection``；不填则不动摆风

边界
    关机只由 ``on`` 表达：``operationMode`` 没有关机枚举，实体处于 off 时不上报
    该特性。``status`` / ``code`` / ``action`` 依赖整机状态机，未绑定。
"""

from __future__ import annotations

import logging
import math

from ..models import ServiceRef


_LOGGER = logging.getLogger(__name__)

_WARNED: set[tuple[str, str, object]] = set()

_DEFAULT_MODE_VALUES = {"auto": 1, "cool": 2, "heat": 3, "fan_only": 4, "dry": 5}


class ClimatePanelAdapter:
    service_id = "1"
    aliases = ()
    _domains = {"climate"}

    def validate_service(self, service: ServiceRef) -> None:
        if service.service_type != "1":
            raise ValueError("1 requires st: 1")
        unknown = set(dict(service.contract)) - {
            "mode_values",
            "on_mode",
            "temperature_scale",
            "speed_values",
            "swing_values",
        }
        if unknown:
            raise ValueError(
                f"1 has unsupported contract keys: {', '.join(sorted(unknown))}"
            )
        _contract(service)

    def validate_entities(self, entity_ids: tuple[str, ...]) -> None:
        if len(entity_ids) != 1:
            raise ValueError("1 requires exactly one climate entity")
        domain, separator, _object_id = entity_ids[0].partition(".")
        if not separator or domain not in self._domains:
            raise ValueError("1 requires exactly one climate entity")

    async def read_state(
        self, hass, service: ServiceRef, entity_ids: tuple[str, ...]
    ) -> dict[str, object]:
        self.validate_service(service)
        self.validate_entities(entity_ids)
        state = hass.states.get(entity_ids[0])
        if state is None or state.state in {"unknown", "unavailable"}:
            return {}
        contract = _contract(service)
        modes = contract["mode_values"]
        scale = contract["temperature_scale"]
        payload: dict[str, object] = {}
        if state.state == "off":
            payload["on"] = False
            return payload
        payload["on"] = True
        mode = modes.get(state.state)
        if mode is None:
            _warn_once((service.service_id, state.state), f"1: hvac mode {state.state!r} has no operationMode map")
        else:
            payload["operationMode"] = mode

        attributes = state.attributes
        current = _number(attributes.get("current_temperature"))
        if current is not None:
            payload["currentTemperature"] = _wire(current * scale)
        target = _number(attributes.get("temperature"))
        if target is None:
            target = _number(attributes.get("target_temperature"))
        if target is not None:
            payload["targetTemperature"] = _wire(target * scale)

        speed_values = contract["speed_values"]
        fan_mode = attributes.get("fan_mode")
        if speed_values and isinstance(fan_mode, str) and fan_mode in speed_values:
            payload["windSpeed"] = speed_values[fan_mode]
        swing_values = contract["swing_values"]
        swing_mode = attributes.get("swing_mode")
        if swing_values and isinstance(swing_mode, str) and swing_mode in swing_values:
            payload["windDirection"] = swing_values[swing_mode]
        return payload

    async def apply_command(
        self,
        hass,
        service: ServiceRef,
        entity_ids: tuple[str, ...],
        payload: dict[str, object],
    ) -> None:
        self.validate_service(service)
        self.validate_entities(entity_ids)
        entity_id = entity_ids[0]
        contract = _contract(service)
        state = hass.states.get(entity_id)

        if "on" in payload:
            enabled = _flag(payload["on"])
            if enabled is None:
                _warn_once((entity_id, "on"), f"1: ignoring non-boolean on {payload['on']!r}")
            elif not enabled:
                await hass.services.async_call(
                    "climate", "turn_off", {"entity_id": entity_id}, blocking=True
                )
                return
            elif state is not None and state.state == "off":
                await _set_hvac_mode(hass, entity_id, contract["on_mode"], state)

        mode = _wire_int(payload.get("operationMode"))
        if mode is not None:
            target = _reverse(contract["mode_values"]).get(mode)
            if target is None:
                _warn_once((entity_id, mode), f"1: operationMode {mode} has no hvac mode")
            else:
                await _set_hvac_mode(hass, entity_id, target, state)

        target_temperature = _number(payload.get("targetTemperature"))
        if target_temperature is not None:
            value = target_temperature / contract["temperature_scale"]
            await hass.services.async_call(
                "climate",
                "set_temperature",
                {"entity_id": entity_id, "temperature": _wire(value)},
                blocking=True,
            )

        speed = _wire_int(payload.get("windSpeed"))
        speed_values = contract["speed_values"]
        if speed is not None and speed_values:
            fan_mode = _reverse(speed_values).get(speed)
            if fan_mode is None:
                _warn_once((entity_id, speed), f"1: windSpeed {speed} has no fan mode")
            else:
                await hass.services.async_call(
                    "climate",
                    "set_fan_mode",
                    {"entity_id": entity_id, "fan_mode": fan_mode},
                    blocking=True,
                )

        direction = _wire_int(payload.get("windDirection"))
        swing_values = contract["swing_values"]
        if direction is not None and swing_values:
            swing_mode = _reverse(swing_values).get(direction)
            if swing_mode is None:
                _warn_once((entity_id, direction), f"1: windDirection {direction} has no swing mode")
            else:
                await hass.services.async_call(
                    "climate",
                    "set_swing_mode",
                    {"entity_id": entity_id, "swing_mode": swing_mode},
                    blocking=True,
                )


ADAPTER = ClimatePanelAdapter()


async def _set_hvac_mode(hass, entity_id: str, mode: str, state) -> None:
    allowed = state.attributes.get("hvac_modes") if state else None
    if isinstance(allowed, list) and allowed and mode not in allowed:
        _warn_once((entity_id, mode), f"1: hvac mode {mode} is not supported by {entity_id}")
        return
    if state is not None and state.state == mode:
        return
    await hass.services.async_call(
        "climate", "set_hvac_mode", {"entity_id": entity_id, "hvac_mode": mode}, blocking=True
    )


def _contract(service: ServiceRef) -> dict[str, object]:
    modes = _mapping(service.contract_value("mode_values", _DEFAULT_MODE_VALUES), "mode_values")
    on_mode = service.contract_value("on_mode", "cool")
    if not isinstance(on_mode, str) or on_mode not in modes:
        raise ValueError("1 contract on_mode must be one of mode_values")
    scale = service.contract_value("temperature_scale", 1)
    if isinstance(scale, bool) or not isinstance(scale, (int, float)) or not math.isfinite(float(scale)) or float(scale) <= 0:
        raise ValueError("1 contract temperature_scale must be positive and finite")
    speed = service.contract_value("speed_values", None)
    swing = service.contract_value("swing_values", None)
    return {
        "mode_values": modes,
        "on_mode": on_mode,
        "temperature_scale": float(scale),
        "speed_values": _mapping(speed, "speed_values") if speed is not None else {},
        "swing_values": _mapping(swing, "swing_values") if swing is not None else {},
    }


def _mapping(raw: object, key: str) -> dict[str, int]:
    if not isinstance(raw, dict) or not raw:
        raise ValueError(f"1 contract {key} must be a non-empty mapping")
    values: dict[str, int] = {}
    for name, wire in raw.items():
        if not isinstance(name, str) or not name:
            raise ValueError(f"1 contract {key} keys must be non-empty text")
        if isinstance(wire, bool) or not isinstance(wire, int):
            raise ValueError(f"1 contract {key} values must be integers")
        if len(values) and wire in values.values():
            raise ValueError(f"1 contract {key} values must be unique")
        values[name] = wire
    return values


def _reverse(values: dict[str, int]) -> dict[int, str]:
    return {wire: name for name, wire in values.items()}


def _flag(value: object) -> bool | None:
    if isinstance(value, bool):
        return value
    wire = _wire_int(value)
    if wire in {0, 1}:
        return bool(wire)
    return None


def _wire(value: float) -> int | float:
    if not math.isfinite(value):
        return value
    return int(round(value)) if abs(value - round(value)) < 1e-9 else round(value, 4)


def _wire_int(value: object) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def _number(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    if not isinstance(value, (int, float)):
        try:
            value = float(value)
        except (OverflowError, TypeError, ValueError):
            return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def _warn_once(key: tuple[str, object], message: str) -> None:
    if key in _WARNED:
        return
    _WARNED.add(key)
    _LOGGER.warning(message)
