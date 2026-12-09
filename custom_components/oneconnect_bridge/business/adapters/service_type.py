"""``serviceType`` 校验：精确匹配，或按空值放行。

部分品牌机型的 Profile 把 ``serviceType`` 留空（``serviceId`` 仍然有值），云端
接受以空值注册这类服务。适配器因此统一用本模块校验：写错非空 ``serviceType``
仍会报错，只有显式留空才放行。

适配器自己认什么 ``serviceType`` 不受影响：注册时用的仍是 Profile 里的原值。
"""

from __future__ import annotations

from ..models import ServiceRef


def matches(service: ServiceRef, *expected: str) -> bool:
    """``st`` 命中期望值之一，或为空。"""
    return service.service_type == "" or service.service_type in expected


def require(service: ServiceRef, *expected: str) -> None:
    """校验 ``st``；不通过时按 ``serviceId`` 报错。"""
    if matches(service, *expected):
        return
    raise ValueError(f"{service.service_id} requires st: " + " or ".join(expected))
