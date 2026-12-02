"""Huawei ``temperature`` measurement service adapter.

``sid`` is ``temperature`` for most Profiles; ``bathTemperature`` and
``heatTemperature`` are the per-circuit temperature services a wall-hung boiler
exposes, and ``inletTemperature`` is the read-only inlet-side reading some
Profiles carry next to ``temperature``; all four share ``current`` / ``target``,
so they are declared as aliases here instead of duplicated adapters.

品牌机型还会把整条温度服务直接命名为特性名：冰箱的 ``refrigerator`` /
``freezer``（``st: temperature``，只有 ``target``）、``refrigeratorTemperatureC`` /
``freezerTemperatureC``（``st`` 与 ``sid`` 同名，只有 ``current``）；华为为 HA
构建的智控冰箱 ``9MYK`` 则用 ``heat`` 承载 ``refrigeratorFloat`` /
``freezerFloat``，一条服务同时带 ``target`` 与 ``current``。

一条服务跨两条实体（``select`` 给设定、``sensor`` 给读数）时，``bindings`` 里
按「先设定、再读数」的顺序列出两个实体即可。
"""

from __future__ import annotations

import math

from ..models import ServiceRef

from .service_type import require


# current 与 target 可能分属两条实体：climate/sensor 给读数（climate 还兼给设定值），
# select / input_select 只能给设定值，用于 Profile 里只有 target 的服务（如冰箱设定温度）。
_CURRENT_DOMAINS = {"sensor", "climate"}
_TARGET_DOMAINS = {"select", "input_select"}


class TemperatureServiceAdapter:
    service_id = "temperature"
    aliases = (
        "bathTemperature",
        "heatTemperature",
        "inletTemperature",
        # 冰箱 Profile 的两条温度服务：设定温度（target）与箱内读数（特性名即服务名）
        "refrigerator",
        "freezer",
        "refrigeratorTemperatureC",
        "freezerTemperatureC",
        "vtRoom",
        "vtRoomTemperature",
        # 华为 HA 专属物模型 9MYK（智控冰箱）的两条温度服务
        "refrigeratorFloat",
        "freezerFloat",
    )

    def validate_service(self, service: ServiceRef) -> None:
        # 冰箱这类品牌机型把温度特性直接命名为服务名，st 与 sid 同名时同样放行；
        # 9MYK 用 ``heat`` 承载两条温度服务。
        require(service, "temperature", "heat", service.service_id)
        unknown = set(dict(service.contract)) - {
            "field",
            "target_field",
            "scale",
            "constants",
        }
        if unknown:
            raise ValueError(
                "temperature has unsupported contract keys: "
                f"{', '.join(sorted(unknown))}"
            )
        _measurement_contract(service)
        _constant_fields(service)

    def validate_entities(self, entity_ids: tuple[str, ...]) -> None:
        for entity_id in entity_ids:
            domain, separator, object_id = entity_id.partition(".")
            if not separator or not object_id:
                raise ValueError("temperature entities must be entity IDs")
            if domain not in _CURRENT_DOMAINS | _TARGET_DOMAINS:
                raise ValueError(
                    "temperature requires sensor, climate, select or input_select entities"
                )
        if len(entity_ids) == 1:
            return
        if len(entity_ids) != 2:
            raise ValueError(
                "temperature requires one entity, or a target entity plus a reading entity"
            )
        domains = [entity_id.partition(".")[0] for entity_id in entity_ids]
        if not any(domain in _TARGET_DOMAINS for domain in domains):
            raise ValueError("temperature pair needs a select/input_select target entity")
        if "sensor" not in domains:
            raise ValueError("temperature pair needs a sensor reading entity")

    async def read_state(
        self, hass, service: ServiceRef, entity_ids: tuple[str, ...]
    ) -> dict[str, object]:
        self.validate_service(service)
        self.validate_entities(entity_ids)
        field, target_field, scale = _measurement_contract(service)
        result: dict[str, object] = {}
        for entity_id in entity_ids:
            state = hass.states.get(entity_id)
            if state is None or state.state in {"unknown", "unavailable"}:
                continue
            domain = entity_id.partition(".")[0]
            if domain in _TARGET_DOMAINS:
                # 只有 target 的服务：设定值以选项文本存在 select / input_select 上
                if target_field is None:
                    continue
                value = _number(state.state)
                if value is not None:
                    result[target_field] = _wire_number(value * scale)
                continue
            if domain == "sensor":
                if field is None:
                    continue
                value = _number(state.state)
                if value is not None:
                    result[field] = _wire_number(value * scale)
                continue
            attributes = state.attributes
            current = _number(attributes.get("current_temperature"))
            if field is not None and current is not None:
                result[field] = _wire_number(current * scale)
            target = _number(attributes.get("temperature"))
            if target is None:
                target = _number(attributes.get("target_temperature"))
            if target_field is not None and target is not None:
                result[target_field] = _wire_number(target * scale)
        result.update(_constant_fields(service))
        return result

    async def apply_command(
        self,
        hass,
        service: ServiceRef,
        entity_ids: tuple[str, ...],
        payload: dict[str, object],
    ) -> None:
        self.validate_service(service)
        self.validate_entities(entity_ids)
        _field, target_field, scale = _measurement_contract(service)
        if target_field is None:
            return
        target = _command_number(payload.get(target_field))
        if target is None:
            return
        for entity_id in entity_ids:
            domain = entity_id.partition(".")[0]
            if domain in _TARGET_DOMAINS:
                option = _selector_option(hass.states.get(entity_id), target * scale)
                if option is None:
                    return
                await hass.services.async_call(
                    domain,
                    "select_option",
                    {"entity_id": entity_id, "option": option},
                    blocking=True,
                )
                return
            if domain == "climate":
                await hass.services.async_call(
                    "climate",
                    "set_temperature",
                    {"entity_id": entity_id, "temperature": target / scale},
                    blocking=True,
                )
                return


def _measurement_contract(
    service: ServiceRef,
) -> tuple[str | None, str | None, float]:
    """Map HA Celsius to the Huawei field using ``scale`` in both directions."""

    field = service.contract_value("field", "current")
    target_field = service.contract_value("target_field", "target")
    scale = service.contract_value("scale", 1)
    if field == "":
        field = None
    elif not isinstance(field, str):
        raise ValueError("temperature contract field must be text")
    if target_field == "":
        target_field = None
    elif not isinstance(target_field, str):
        raise ValueError("temperature contract target_field must be text")
    if field is None and target_field is None:
        raise ValueError("temperature contract must enable a current or target field")
    if isinstance(scale, bool) or not isinstance(scale, (int, float)):
        raise ValueError("temperature contract scale must be numeric")
    try:
        scale = float(scale)
    except (OverflowError, ValueError) as error:
        raise ValueError("temperature contract scale must be finite") from error
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("temperature contract scale must be positive and finite")
    return field, target_field, scale


def _constant_fields(service: ServiceRef) -> dict[str, int | float]:
    """只读的固定特性（``max`` / ``min`` 这类上下限），每次同步随值一起上报。"""

    raw = service.contract_value("constants", None)
    if raw is None:
        return {}
    if not isinstance(raw, dict) or not raw:
        raise ValueError("temperature contract constants must be a non-empty mapping")
    result: dict[str, int | float] = {}
    for name, value in raw.items():
        if not isinstance(name, str) or not name:
            raise ValueError("temperature contract constants keys must be text")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("temperature contract constants values must be numeric")
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("temperature contract constants values must be finite")
        result[name] = _wire_number(number)
    return result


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


def _command_number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def _wire_number(value: float) -> int | float:
    return int(value) if value.is_integer() else value


def _selector_option(state, target: float) -> str | None:
    """从选项文本里挑出数值与 ``target`` 相同的那一项（冰箱设定温度是数字文本）。"""

    if state is None:
        return None
    options = state.attributes.get("options")
    if not isinstance(options, list):
        return None
    for option in options:
        if not isinstance(option, str):
            continue
        value = _number(option)
        if value is not None and abs(value - target) < 0.01:
            return option
    return None


ADAPTER = TemperatureServiceAdapter()
