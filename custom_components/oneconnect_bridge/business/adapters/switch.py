"""Huawei `switch.on` adapter with configurable wire and climate control."""

from __future__ import annotations

import logging

from ..models import ServiceRef

from .service_type import require


_LOGGER = logging.getLogger(__name__)


class SwitchServiceAdapter:
    service_id = "switch"
    aliases = (
        "switch1",
        "switch2",
        "switch3",
        "heatSwitch",
        "lightSwitch",
        "zeroColdSwitch",
        "boostMode",
        "inchingSwitch",
        "scheduledZeroColdSwitch",
        # 冰箱这类品牌机型把开关特性直接命名为服务名，开关状态字段名即服务名
        "intelligenceMode",
        "humanSensingStatus",
        "dailyStatus",
        "travelMode",
        "speedFreezerStatus",
        "quickFreezingMode",
        "quickRefrigeratingMode",
        # 美的冰箱 A08L：速冷 / 速冻 / 智能
        "refrigerateSwitch",
        "freezeSwitch",
        "intelligentSwitch",
    )
    _domains = {"climate", "light", "switch", "fan"}

    def validate_service(self, service: ServiceRef) -> None:
        # st 与 sid 同名（特性名即服务名）的品牌机型同样放行
        require(service, "switch", "binarySwitch", service.service_id)
        unknown = set(dict(service.contract)) - {"on_type", "on_mode", "on_key"}
        if unknown:
            raise ValueError(
                f"switch has unsupported contract keys: {', '.join(sorted(unknown))}"
            )
        if _on_type(service) not in {"int", "bool"}:
            raise ValueError("switch contract on_type must be int or bool")
        if not isinstance(_on_mode(service), str) or not _on_mode(service):
            raise ValueError("switch contract on_mode must be non-empty text")
        if not isinstance(_on_key(service), str) or not _on_key(service):
            raise ValueError("switch contract on_key must be non-empty text")

    def validate_entities(self, entity_ids: tuple[str, ...]) -> None:
        if len(entity_ids) != 1:
            raise ValueError("switch currently requires exactly one HA entity")
        domain, separator, _object_id = entity_ids[0].partition(".")
        if not separator or domain not in self._domains:
            raise ValueError("switch requires a climate, light, switch, or fan entity")

    async def read_state(
        self, hass, service: ServiceRef, entity_ids: tuple[str, ...]
    ) -> dict[str, object]:
        self.validate_service(service)
        self.validate_entities(entity_ids)
        state = hass.states.get(entity_ids[0])
        if state is None:
            return {}
        domain = entity_ids[0].partition(".")[0]
        if domain == "climate":
            if state.state in {"unknown", "unavailable", "off"}:
                is_on = False
            else:
                is_on = True
        elif state.state in {"on", "off"}:
            is_on = state.state == "on"
        else:
            return {}
        return {_on_key(service): is_on if _on_type(service) == "bool" else int(is_on)}

    async def apply_command(
        self,
        hass,
        service: ServiceRef,
        entity_ids: tuple[str, ...],
        payload: dict[str, object],
    ) -> None:
        self.validate_service(service)
        self.validate_entities(entity_ids)
        enabled = _parse_on_value(service, payload.get(_on_key(service)))
        if enabled is None:
            _LOGGER.warning(
                "switch command payload cannot be parsed: sid=%s payload=%s",
                service.service_id,
                payload,
            )
            return
        domain, _separator, _object_id = entity_ids[0].partition(".")
        if domain == "climate":
            state = hass.states.get(entity_ids[0])
            hvac_mode = "off" if not enabled else _on_mode(service)
            allowed = state.attributes.get("hvac_modes") if state else None
            if isinstance(allowed, list) and allowed and hvac_mode not in allowed:
                return
            await hass.services.async_call(
                "climate",
                "set_hvac_mode",
                {"entity_id": entity_ids[0], "hvac_mode": hvac_mode},
                blocking=True,
            )
            return
        await hass.services.async_call(
            domain,
            "turn_on" if enabled else "turn_off",
            {"entity_id": entity_ids[0]},
            blocking=True,
        )


ADAPTER = SwitchServiceAdapter()


def _parse_on_value(service: ServiceRef, value: object) -> bool | None:
    if _on_type(service) == "int":
        parsed = _coerce_switch_value(value)
        return parsed
    if isinstance(value, bool):
        return value
    return _coerce_switch_value(value)


_TRUE_TEXTS = {"1", "true", "on", "yes"}
_FALSE_TEXTS = {"0", "false", "off", "no"}


def _coerce_switch_value(value: object) -> bool | None:
    """云端的 ``on`` 有时是 ``true``，有时是 ``1`` / ``"1"``，统一收口。"""

    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return bool(value) if value in {0, 1} else None
    if isinstance(value, float):
        return bool(int(value)) if value in {0.0, 1.0} else None
    if isinstance(value, str):
        text = value.strip().lower()
        if text in _TRUE_TEXTS:
            return True
        if text in _FALSE_TEXTS:
            return False
    return None


def _on_type(service: ServiceRef) -> str:
    return service.contract_value("on_type", "int")


def _on_mode(service: ServiceRef) -> str:
    return service.contract_value("on_mode", "auto")


def _on_key(service: ServiceRef) -> str:
    """开关状态字段名；品牌机型把特性直接命名为服务名（如冰箱的 ``quickFreezingMode``）。"""

    return service.contract_value("on_key", "on")
