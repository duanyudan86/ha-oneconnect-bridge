"""Huawei ``mode`` service: working mode of a device.

The same ``sid`` carries two entity shapes:

- ``climate`` -- an air conditioner's HVAC mode (the standard shape)
- ``select``  -- other devices model their mode as a dropdown (washing program,
                 range hood mode, water-dispenser drink type, ...). ``values``
                 keys are the select option texts.

Default contract source (climate)
    prodId    : ``A0NQ`` -- wall-mounted air conditioner
    Profile   : https://smarthome-drcn.dbankcdn.com/device/guide/A0NQ/A0NQ.json
    common    : yes -- air conditioners expose a ``mode`` enum
    verified  : candidate, 2026-10-22 -- the enum mapping is checked field by
                field against the Profile and has run for months on the legacy
                bridge (full panel, voice control). It is **not** verified over
                this repository's projection yet; promote it only after the five
                acceptance steps in ``docs/service-adapter-contributing.md``.

Contract
    target : ``climate`` (default) or ``select`` -- decides the entity domain
             accepted for this service and how a command is written back.
    values : HA text -> Huawei integer enum value. Default is the air
             conditioner enum ``{auto: 1, cool: 2, heat: 3, fan_only: 4,
             dry: 5}``; a ``select`` service must declare it, keys being the
             select option texts.

Two rules from the device itself:

* An unmapped value is never reported. Passing a raw vendor value through makes
  the cloud drop the whole service (the air conditioner then shows only its
  power switch in the app).
* ``off`` has no enum value in the Profile, so the mode service stays silent
  while the entity is off. Power belongs to the ``switch`` service, which can
  bind the same climate entity and use ``contract.on_mode`` when turning it on.

Alias
    ``waterMode`` is how water dispensers spell a ``mode`` enum over a
    ``select`` entity; it is declared here as an alias instead of a duplicate
    adapter, per ``docs/service-adapter-contributing.md``.
    ``bathMode`` / ``zeroColdMode`` are the same shape on water heaters: a
    bathing-mode enum and a zero-cold-water mode enum, both over ``select``.

``select`` 目标同时接受 HA 原生 ``select`` 与 YAML 定义的 ``input_select`` 助手：
后者常用于 Profile 枚举值不是数字、又不想新建模板 select 的场景。
"""

from __future__ import annotations

import logging

from ..models import ServiceRef

from .service_type import require


_LOGGER = logging.getLogger(__name__)

_WARNED: set[tuple[str, str]] = set()

_DEFAULT_HA_TO_MODE = {"auto": 1, "cool": 2, "heat": 3, "fan_only": 4, "dry": 5}
_TARGETS = {"climate": "climate", "select": "select"}
# select 目标同时接受 HA 原生 select 与 YAML 定义的 input_select 助手。
_SELECT_DOMAINS = {"select", "input_select"}


class ModeServiceAdapter:
    service_id = "mode"
    aliases = ("waterMode", "bathMode", "zeroColdMode")

    def validate_service(self, service: ServiceRef) -> None:
        require(service, "mode")
        unknown = set(dict(service.contract)) - {"values", "target"}
        if unknown:
            raise ValueError(
                f"mode has unsupported contract keys: {', '.join(sorted(unknown))}"
            )
        _target(service)

    def validate_entities(self, entity_ids: tuple[str, ...]) -> None:
        if len(entity_ids) != 1:
            raise ValueError("mode requires exactly one HA entity")
        domain, separator, _object_id = entity_ids[0].partition(".")
        allowed = {"climate"} | _SELECT_DOMAINS
        if not separator or domain not in allowed:
            raise ValueError("mode requires one climate, select, or input_select entity")

    async def read_state(
        self, hass, service: ServiceRef, entity_ids: tuple[str, ...]
    ) -> dict[str, object]:
        self.validate_service(service)
        self.validate_entities(entity_ids)
        if not _domain_matches(service, entity_ids[0]):
            return {}
        state = hass.states.get(entity_ids[0])
        if state is None or state.state in {"unknown", "unavailable"}:
            return {}
        mode = _mode_values(service).get(state.state)
        return {} if mode is None else {"mode": mode}

    async def apply_command(
        self,
        hass,
        service: ServiceRef,
        entity_ids: tuple[str, ...],
        payload: dict[str, object],
    ) -> None:
        self.validate_service(service)
        self.validate_entities(entity_ids)
        if not _domain_matches(service, entity_ids[0]):
            return
        mode = _wire_int(payload.get("mode"))
        if mode is None:
            return
        mode_to_ha = {value: name for name, value in _mode_values(service).items()}
        target = mode_to_ha.get(mode)
        if target is None:
            return
        entity_id = entity_ids[0]
        state = hass.states.get(entity_id)
        if entity_id.partition(".")[0] in _SELECT_DOMAINS:
            if state is not None and state.state == target:
                return
            await hass.services.async_call(
                entity_id.partition(".")[0],
                "select_option",
                {"entity_id": entity_id, "option": target},
                blocking=True,
            )
            return
        allowed = state.attributes.get("hvac_modes") if state else None
        if isinstance(allowed, list) and allowed and target not in allowed:
            return
        await hass.services.async_call(
            "climate",
            "set_hvac_mode",
            {"entity_id": entity_id, "hvac_mode": target},
            blocking=True,
        )


ADAPTER = ModeServiceAdapter()


def _target(service: ServiceRef) -> str:
    target = service.contract_value("target", "climate")
    if not isinstance(target, str) or target not in _TARGETS:
        raise ValueError("mode contract target must be climate or select")
    return target


def _domain_matches(service: ServiceRef, entity_id: str) -> bool:
    """Warn once when the bound entity domain does not match ``contract.target``."""

    target = _target(service)
    domain = entity_id.partition(".")[0]
    if domain == _TARGETS[target]:
        return True
    if target == "select" and domain in _SELECT_DOMAINS:
        return True
    key = (service.service_id, entity_id)
    if key not in _WARNED:
        _WARNED.add(key)
        _LOGGER.warning(
            "mode: %s target is %s but the bound entity is a %s; service skipped",
            service.service_id,
            target,
            domain,
        )
    return False


def _mode_values(service: ServiceRef) -> dict[str, int]:
    default = _DEFAULT_HA_TO_MODE if _target(service) == "climate" else None
    raw = service.contract_value("values", default)
    if not isinstance(raw, dict) or not raw:
        raise ValueError(
            "mode contract values are required for a select service"
            if default is None
            else "mode contract values must be a non-empty mapping"
        )
    values: dict[str, int] = {}
    for name, value in raw.items():
        if not isinstance(name, str) or not name:
            raise ValueError("mode contract values must use non-empty text keys")
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("mode contract values must be integers")
        values[name] = value
    if len(set(values.values())) != len(values):
        raise ValueError("mode contract values must be unique")
    return values


def _wire_int(value: object) -> int | None:
    """Accept only wire-plausible numbers (int or integral float); reject bool/str."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None
