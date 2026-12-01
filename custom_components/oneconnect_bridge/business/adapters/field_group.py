"""多特性服务的公共实现：一条华为服务里的多个特性分别绑定一个 HA 实体。

部分 ``sid`` 的一条服务同时声明多个特性（例如 ``microWave`` 的 ``action``、
``mode``、``level``、``microWaveTime``、``upTemp``），单个标量实体表达不了。
本模块把 ``fields`` 里的每个特性按顺序绑定到 ``bindings`` 的一个实体，并完成
双向转换；具体 ``sid`` 由各自的薄适配器模块注册，并在模块文档里记录 Profile 出处。

contract
    fields : 特性名列表，顺序与 ``bindings`` 的实体顺序一一对应（必填）
    kinds  : 特性名 -> 类型声明，每个 field 恰好一项（必填）
        ``kind: enum``   枚举。两种写法二选一：
                         ``values: {选项文本: 云端值}`` 用于 ``select`` 实体；
                         ``on: 云端值`` + ``off: 云端值`` 用于 ``switch`` /
                         ``input_boolean`` 实体（只有通断两态，第三态无法表达）
        ``kind: bool``   布尔。``integer: true`` 时上报 ``1`` / ``0``，默认布尔值
        ``kind: number`` 数值。``scale``（默认 1.0）为 HA -> 云端的换算系数，
                         ``integer: true`` 时按整数上报
        ``kind: text``   文本。只读上报 HA 状态；写入仅支持 ``text`` / ``input_text``

读取
    ``sensor`` / ``binary_sensor`` / ``switch`` / ``input_boolean`` / ``number`` /
    ``input_number`` / ``select`` / ``text`` / ``input_text`` 都可以作为数据源；
    ``unknown`` / ``unavailable`` 跳过，非数值或未命中的枚举只告警一次。

写入
    只对可写实体生效：``number`` / ``input_number`` 走 ``number.set_value``，
    ``select`` 走 ``select.select_option``，``switch`` / ``input_boolean`` 走
    ``turn_on`` / ``turn_off``，``text`` / ``input_text`` 走 ``text.set_value``；
    只读实体（sensor、binary_sensor）收到命令时告警一次并跳过。

边界
    一条服务里的多个特性在云端往往要求**同时下发**（例如 ``delay`` 的
    ``action`` + ``num`` + ``delay`` 数组）。本模块只转换命令里出现的特性，
    缺项由各自 Profile 的语义决定，映射注释里应写明哪些组合尚未验证。
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass

from ..models import ServiceRef


_LOGGER = logging.getLogger(__name__)

_WARNED: set[tuple[str, str, object]] = set()
_WARNED_LIMIT = 1024

_KIND_KEYS = {
    "enum": {"kind", "values", "on", "off"},
    "bool": {"kind", "integer"},
    "number": {"kind", "scale", "integer"},
    "text": {"kind"},
}

# 能作为数据源的实体域
_READABLE = {
    "sensor",
    "binary_sensor",
    "switch",
    "input_boolean",
    "number",
    "input_number",
    "select",
    "text",
    "input_text",
}
# 能接收命令的实体域
_WRITABLE = {"switch", "input_boolean", "number", "input_number", "select", "text", "input_text"}


@dataclass(frozen=True)
class _Spec:
    name: str
    kind: str
    values: dict[str, int] | None = None
    on_value: int | None = None
    off_value: int | None = None
    scale: float = 1.0
    integer: bool = False


class FieldGroupAdapter:
    """一条服务多特性时的通用适配器；``service_id`` 由子类/实例给出。"""

    def __init__(self, service_id: str, service_types: tuple[str, ...]) -> None:
        if not service_id or not service_types:
            raise ValueError("field group adapter needs a service id and service types")
        self.service_id = service_id
        self.service_types = tuple(service_types)
        self.aliases: tuple[str, ...] = ()

    def validate_service(self, service: ServiceRef) -> None:
        if service.service_type not in self.service_types:
            raise ValueError(
                f"{self.service_id} requires st: " + " or ".join(self.service_types)
            )
        unknown = set(dict(service.contract)) - {"fields", "kinds"}
        if unknown:
            raise ValueError(
                f"{self.service_id} has unsupported contract keys: "
                + ", ".join(sorted(unknown))
            )
        _specs(service, self.service_id)

    def validate_entities(self, entity_ids: tuple[str, ...]) -> None:
        if not entity_ids:
            raise ValueError(f"{self.service_id} requires at least one HA entity")
        for entity_id in entity_ids:
            domain, separator, _object_id = entity_id.partition(".")
            if not separator or domain not in _READABLE:
                raise ValueError(
                    f"{self.service_id} cannot read {entity_id!r}; "
                    "bind sensor, binary_sensor, switch, input_boolean, number, "
                    "input_number, select or text entities"
                )

    async def read_state(
        self, hass, service: ServiceRef, entity_ids: tuple[str, ...]
    ) -> dict[str, object]:
        self.validate_service(service)
        self.validate_entities(entity_ids)
        specs = _specs(service, self.service_id)
        if len(entity_ids) != len(specs):
            _warn_once(
                (self.service_id, "count", len(entity_ids)),
                f"{self.service_id}: {len(entity_ids)} entities bound for "
                f"{len(specs)} fields; report skipped",
            )
            return {}
        payload: dict[str, object] = {}
        for spec, entity_id in zip(specs, entity_ids):
            state = hass.states.get(entity_id)
            if state is None or state.state in {"unknown", "unavailable"}:
                continue
            value = _read_value(spec, state.state, entity_id, self.service_id)
            if value is not None:
                payload[spec.name] = value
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
        specs = _specs(service, self.service_id)
        if len(entity_ids) != len(specs):
            _warn_once(
                (self.service_id, "count", len(entity_ids)),
                f"{self.service_id}: {len(entity_ids)} entities bound for "
                f"{len(specs)} fields; command skipped",
            )
            return
        for spec, entity_id in zip(specs, entity_ids):
            if spec.name not in payload:
                continue
            domain = entity_id.partition(".")[0]
            if domain not in _WRITABLE:
                _warn_once(
                    (self.service_id, entity_id, spec.name),
                    f"{self.service_id}: {entity_id} is read-only for "
                    f"{spec.name}; command skipped",
                )
                continue
            await _write_value(hass, spec, entity_id, payload[spec.name], self.service_id)


def _read_value(spec: _Spec, state_text: str, entity_id: str, service_id: str) -> object | None:
    if spec.kind == "enum":
        if spec.values is not None:
            if state_text in spec.values:
                return spec.values[state_text]
            _warn_once(
                (service_id, entity_id, state_text),
                f"{service_id}: state {state_text!r} has no enum mapping for {spec.name}",
            )
            return None
        if state_text == "on":
            return spec.on_value
        if state_text == "off":
            return spec.off_value
        _warn_once(
            (service_id, entity_id, state_text),
            f"{service_id}: {entity_id} is not on/off for {spec.name}",
        )
        return None
    if spec.kind == "bool":
        if state_text == "on":
            return 1 if spec.integer else True
        if state_text == "off":
            return 0 if spec.integer else False
        _warn_once(
            (service_id, entity_id, state_text),
            f"{service_id}: {entity_id} is not on/off for {spec.name}",
        )
        return None
    if spec.kind == "number":
        number = _number(state_text)
        if number is None:
            _warn_once(
                (service_id, entity_id, state_text),
                f"{service_id}: {entity_id} is not a number for {spec.name}",
            )
            return None
        value = number * spec.scale
        if not math.isfinite(value):
            return None
        return int(round(value)) if spec.integer else round(value, 4)
    return state_text


async def _write_value(
    hass, spec: _Spec, entity_id: str, value: object, service_id: str
) -> None:
    domain = entity_id.partition(".")[0]

    if spec.kind == "enum":
        if spec.values is not None:
            if domain != "select":
                _warn_once(
                    (service_id, entity_id, spec.name),
                    f"{service_id}: {spec.name} needs a select entity to write; "
                    f"got {entity_id}",
                )
                return
            wire = _wire_int(value)
            if wire is None:
                _warn_once(
                    (service_id, entity_id, "value"),
                    f"{service_id}: ignoring non-integer command {value!r} for {spec.name}",
                )
                return
            options, ambiguous = _options_by_value(spec.values)
            option = options.get(wire)
            if wire in ambiguous:
                _warn_once(
                    (service_id, entity_id, wire),
                    f"{service_id}: value {wire} matches several options for "
                    f"{spec.name}; skipping write",
                )
                return
            if option is None:
                _warn_once(
                    (service_id, entity_id, wire),
                    f"{service_id}: value {wire} has no select option for {spec.name}",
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
        wire = _wire_int(value)
        if wire is None:
            _warn_once(
                (service_id, entity_id, "value"),
                f"{service_id}: ignoring non-integer command {value!r} for {spec.name}",
            )
            return
        if wire == spec.on_value:
            await hass.services.async_call(
                domain, "turn_on", {"entity_id": entity_id}, blocking=True
            )
            return
        if wire == spec.off_value:
            await hass.services.async_call(
                domain, "turn_off", {"entity_id": entity_id}, blocking=True
            )
            return
        _warn_once(
            (service_id, entity_id, wire),
            f"{service_id}: value {wire} is neither on nor off for {spec.name}",
        )
        return

    if spec.kind == "bool":
        if isinstance(value, bool):
            enabled = value
        else:
            wire = _wire_int(value)
            if wire not in {0, 1}:
                _warn_once(
                    (service_id, entity_id, "value"),
                    f"{service_id}: ignoring non-boolean command {value!r} for {spec.name}",
                )
                return
            enabled = bool(wire)
        await hass.services.async_call(
            domain, "turn_on" if enabled else "turn_off", {"entity_id": entity_id},
            blocking=True,
        )
        return

    if spec.kind == "number":
        if domain not in {"number", "input_number"}:
            _warn_once(
                (service_id, entity_id, spec.name),
                f"{service_id}: {spec.name} needs a number entity to write; "
                f"got {entity_id}",
            )
            return
        number = _command_number(value)
        if number is None:
            _warn_once(
                (service_id, entity_id, "value"),
                f"{service_id}: ignoring non-numeric command {value!r} for {spec.name}",
            )
            return
        target = int(round(number / spec.scale)) if spec.integer else number / spec.scale
        await hass.services.async_call(
            "number", "set_value", {"entity_id": entity_id, "value": target},
            blocking=True,
        )
        return

    if domain not in {"text", "input_text"}:
        _warn_once(
            (service_id, entity_id, spec.name),
            f"{service_id}: {spec.name} needs a text entity to write; got {entity_id}",
        )
        return
    if not isinstance(value, str):
        _warn_once(
            (service_id, entity_id, "value"),
            f"{service_id}: ignoring non-text command {value!r} for {spec.name}",
        )
        return
    await hass.services.async_call(
        "text", "set_value", {"entity_id": entity_id, "value": value}, blocking=True
    )


def _specs(service: ServiceRef, service_id: str) -> list[_Spec]:
    raw_fields = service.contract_value("fields")
    if not isinstance(raw_fields, list) or not raw_fields:
        raise ValueError(f"{service_id} contract fields must be a non-empty list")
    fields: list[str] = []
    for name in raw_fields:
        if not isinstance(name, str) or not name:
            raise ValueError(f"{service_id} contract fields must be non-empty text")
        if name in fields:
            raise ValueError(f"{service_id} contract fields repeats {name!r}")
        fields.append(name)

    raw_kinds = service.contract_value("kinds")
    if not isinstance(raw_kinds, dict) or not raw_kinds:
        raise ValueError(f"{service_id} contract kinds must be a non-empty mapping")
    unknown = sorted(str(key) for key in set(raw_kinds) - set(fields))
    if unknown:
        raise ValueError(
            f"{service_id} contract kinds has undeclared fields: " + ", ".join(unknown)
        )
    missing = [name for name in fields if name not in raw_kinds]
    if missing:
        raise ValueError(
            f"{service_id} contract kinds is missing: " + ", ".join(missing)
        )

    specs: list[_Spec] = []
    for name in fields:
        raw = raw_kinds[name]
        if not isinstance(raw, dict):
            raise ValueError(f"{service_id} contract kinds.{name} must be a mapping")
        kind = raw.get("kind")
        if kind not in _KIND_KEYS:
            raise ValueError(
                f"{service_id} contract kinds.{name}.kind must be one of: "
                "enum, bool, number, text"
            )
        extra = set(raw) - _KIND_KEYS[kind]
        if extra:
            raise ValueError(
                f"{service_id} contract kinds.{name} has unsupported keys: "
                + ", ".join(sorted(extra))
            )
        if kind == "enum":
            specs.append(_enum_spec(name, raw, service_id))
        elif kind == "bool":
            specs.append(_Spec(name=name, kind=kind, integer=_flag(raw, "integer", name, service_id)))
        elif kind == "number":
            specs.append(_number_spec(name, raw, service_id))
        else:
            specs.append(_Spec(name=name, kind=kind))
    return specs


def _enum_spec(name: str, raw: dict[str, object], service_id: str) -> _Spec:
    has_values = "values" in raw
    has_on = "on" in raw
    has_off = "off" in raw
    if has_values and (has_on or has_off):
        raise ValueError(
            f"{service_id} contract kinds.{name} must use values or on/off, not both"
        )
    if has_on != has_off:
        raise ValueError(
            f"{service_id} contract kinds.{name} needs both on and off"
        )
    if has_on:
        on_value = _wire_int(raw.get("on"))
        off_value = _wire_int(raw.get("off"))
        if on_value is None or off_value is None:
            raise ValueError(
                f"{service_id} contract kinds.{name}.on / off must be integers"
            )
        if on_value == off_value:
            raise ValueError(
                f"{service_id} contract kinds.{name}.on and off must differ"
            )
        return _Spec(name=name, kind="enum", on_value=on_value, off_value=off_value)
    raw_values = raw.get("values")
    if not isinstance(raw_values, dict) or not raw_values:
        raise ValueError(
            f"{service_id} contract kinds.{name}.values must be a non-empty mapping"
        )
    values: dict[str, int] = {}
    for text, wire in raw_values.items():
        if not isinstance(text, str) or not text:
            raise ValueError(
                f"{service_id} contract kinds.{name}.values keys must be non-empty text "
                "(quote YAML booleans such as 'on' / 'off')"
            )
        if isinstance(wire, bool) or not isinstance(wire, int):
            raise ValueError(
                f"{service_id} contract kinds.{name}.values must map to integers"
            )
        values[text] = wire
    return _Spec(name=name, kind="enum", values=values)


def _number_spec(name: str, raw: dict[str, object], service_id: str) -> _Spec:
    scale = raw.get("scale", 1)
    if isinstance(scale, bool) or not isinstance(scale, (int, float)):
        raise ValueError(f"{service_id} contract kinds.{name}.scale must be numeric")
    scale_value = float(scale)
    if not math.isfinite(scale_value) or scale_value <= 0:
        raise ValueError(
            f"{service_id} contract kinds.{name}.scale must be positive and finite"
        )
    integer = _flag(raw, "integer", name, service_id)
    if integer and scale_value < 1:
        raise ValueError(
            f"{service_id} contract kinds.{name} is integer with scale below 1, "
            "which would round to 0"
        )
    return _Spec(name=name, kind="number", scale=scale_value, integer=integer)


def _flag(raw: dict[str, object], key: str, name: str, service_id: str) -> bool:
    value = raw.get(key, False)
    if not isinstance(value, bool):
        raise ValueError(f"{service_id} contract kinds.{name}.{key} must be boolean")
    return value


def _options_by_value(values: dict[str, int]) -> tuple[dict[int, str], set[int]]:
    """云端值 -> select 选项文本，以及多个选项共用一个值时无法反查的集合。"""

    options: dict[int, str] = {}
    ambiguous: set[int] = set()
    for text, wire in values.items():
        if wire in options and options[wire] != text:
            ambiguous.add(wire)
        else:
            options.setdefault(wire, text)
    for wire in ambiguous:
        options.pop(wire, None)
    return options, ambiguous


def _wire_int(value: object) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def _command_number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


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


def _warn_once(key: tuple[str, str, object], message: str) -> None:
    if key in _WARNED:
        return
    if len(_WARNED) >= _WARNED_LIMIT:
        _WARNED.pop()
    _WARNED.add(key)
    _LOGGER.warning(message)
