"""``gear`` 服务：风机/烟机的档位。

``sid``          : ``gear``
``serviceType``  : ``gear``
来源             : ``9MZV``
Profile          : https://smarthome-drcn.dbankcdn.com/device/guide/9MZV/9MZV.json

特性
    gear  enum RW  ``0=风机不转 1=1档 2=2档 3=3档``

支持的实体
    ``fan``            档位按百分比换算：``percentage`` 0 -> 0 档，其余按
                       ``ceil(percentage * max / 100)`` 取档；下发时
                       ``set_percentage(round(gear * 100 / max))``，0 档走 ``turn_off``
    ``select``         选项文本 <-> 档位，用 ``values`` 声明，例如
                       ``values: {不转: 0, 1档: 1, 2档: 2, 3档: 3}``
    ``number`` / ``input_number`` / ``sensor``
                       实体状态本身就是档位整数；number 类可写，sensor 只读

contract
    values     : 选项文本 -> 档位，``select`` 实体必填
    max        : ``fan`` 实体的最高档位，默认 3
    off_value  : 停机档位，默认 0

未验证：尚未在真实投影中验证；``fan`` 的百分比换算需要按实体的档位数量调整
``max``，否则 App 显示的档位会与 HA 不一致。
"""

from __future__ import annotations

import logging
import math

from ..models import ServiceRef


_LOGGER = logging.getLogger(__name__)

_WARNED: set[tuple[str, str, object]] = set()


class GearServiceAdapter:
    service_id = "gear"
    _domains = {"fan", "select", "number", "input_number", "sensor"}

    def validate_service(self, service: ServiceRef) -> None:
        if service.service_type != "gear":
            raise ValueError("gear requires st: gear")
        unknown = set(dict(service.contract)) - {"values", "max", "off_value"}
        if unknown:
            raise ValueError(
                f"gear has unsupported contract keys: {', '.join(sorted(unknown))}"
            )
        _contract(service)

    def validate_entities(self, entity_ids: tuple[str, ...]) -> None:
        if len(entity_ids) != 1:
            raise ValueError("gear requires exactly one HA entity")
        domain, separator, _object_id = entity_ids[0].partition(".")
        if not separator or domain not in self._domains:
            raise ValueError(
                "gear requires a fan, select, number, input_number or sensor entity"
            )

    async def read_state(
        self, hass, service: ServiceRef, entity_ids: tuple[str, ...]
    ) -> dict[str, object]:
        self.validate_service(service)
        self.validate_entities(entity_ids)
        state = hass.states.get(entity_ids[0])
        if state is None or state.state in {"unknown", "unavailable"}:
            return {}
        values, maximum, off_value = _contract(service)
        domain = entity_ids[0].partition(".")[0]
        if domain == "fan":
            percentage = state.attributes.get("percentage")
            if state.state == "off" or percentage in {None, 0}:
                return {"gear": off_value}
            number = _number(percentage)
            if number is None:
                return {}
            gear = max(1, math.ceil(number * maximum / 100))
            return {"gear": min(gear, maximum)}
        if domain == "select":
            gear = values.get(state.state)
            if gear is None:
                _warn_once(
                    (entity_ids[0], state.state),
                    f"gear: select option {state.state!r} has no contract mapping",
                )
                return {}
            return {"gear": gear}
        number = _number(state.state)
        return {"gear": int(round(number))} if number is not None else {}

    async def apply_command(
        self,
        hass,
        service: ServiceRef,
        entity_ids: tuple[str, ...],
        payload: dict[str, object],
    ) -> None:
        self.validate_service(service)
        self.validate_entities(entity_ids)
        gear = _wire_int(payload.get("gear"))
        if gear is None:
            return
        values, maximum, off_value = _contract(service)
        entity_id = entity_ids[0]
        domain = entity_id.partition(".")[0]
        if domain == "fan":
            if gear == off_value:
                await hass.services.async_call(
                    "fan", "turn_off", {"entity_id": entity_id}, blocking=True
                )
                return
            percentage = int(round(min(gear, maximum) * 100 / maximum))
            await hass.services.async_call(
                "fan",
                "set_percentage",
                {"entity_id": entity_id, "percentage": percentage},
                blocking=True,
            )
            return
        if domain == "select":
            option = _options_by_value(values).get(gear)
            if option is None:
                _warn_once(
                    (entity_id, gear),
                    f"gear: value {gear} has no select option",
                )
                return
            state = hass.states.get(entity_id)
            if state is not None and state.state == option:
                return
            await hass.services.async_call(
                "select",
                "select_option",
                {"entity_id": entity_id, "option": option},
                blocking=True,
            )
            return
        if domain in {"number", "input_number"}:
            await hass.services.async_call(
                "number", "set_value", {"entity_id": entity_id, "value": gear},
                blocking=True,
            )


ADAPTER = GearServiceAdapter()


def _contract(service: ServiceRef) -> tuple[dict[str, int], int, int]:
    raw_values = service.contract_value("values")
    if raw_values is None:
        values: dict[str, int] = {}
    elif not isinstance(raw_values, dict) or not raw_values:
        raise ValueError("gear contract values must be a non-empty mapping")
    else:
        values = {}
        for text, gear in raw_values.items():
            if not isinstance(text, str) or not text:
                raise ValueError("gear contract values keys must be non-empty text")
            if isinstance(gear, bool) or not isinstance(gear, int):
                raise ValueError("gear contract values must map to integers")
            values[text] = gear

    maximum = service.contract_value("max", 3)
    if isinstance(maximum, bool) or not isinstance(maximum, int) or maximum < 1:
        raise ValueError("gear contract max must be a positive integer")
    off_value = service.contract_value("off_value", 0)
    if isinstance(off_value, bool) or not isinstance(off_value, int):
        raise ValueError("gear contract off_value must be an integer")
    return values, maximum, off_value


def _options_by_value(values: dict[str, int]) -> dict[int, str]:
    options: dict[int, str] = {}
    for text, gear in values.items():
        options.setdefault(gear, text)
    return options


def _number(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    if not isinstance(value, (int, float)):
        try:
            value = float(value)
        except (OverflowError, TypeError, ValueError):
            return None
    number = float(value)
    return number if math.isfinite(number) else None


def _wire_int(value: object) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def _warn_once(key: tuple[str, object], message: str) -> None:
    if key in _WARNED:
        return
    _WARNED.add(key)
    _LOGGER.warning(message)
