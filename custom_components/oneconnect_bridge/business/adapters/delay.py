"""``delay`` 服务：灭蚊器的定时开关。

``sid``          : ``delay``
``serviceType``  : ``timer``
来源             : ``9MTV``
Profile          : https://smarthome-drcn.dbankcdn.com/device/guide/9MTV/9MTV.json

特性
    action   enum          RW  ``0=创建 1=编辑 2=删除``
    num      int           RW  ``0..9999999``，步长 1（定时时长/序号，按单品语义）
    delay    array[object] RW  定时计划数组

契约示例
    services:
      - st: timer
        sid: delay
        contract:
          fields: [action, num]
          kinds:
            action: {kind: enum, values: {创建: 0, 删除: 2}}
            num: {kind: number, integer: true}
    bindings:
      - sid: delay
        entities: [select.mosquito_timer_action, number.mosquito_timer_value]

边界：``delay`` 是数组特性，单个 HA 实体表达不了，因此不绑定；云端要求
``action`` + ``num`` + ``delay`` 同时下发才能创建计划，只绑定前两项时命令可能被
云端忽略，需真实投影确认。

未验证：尚未在真实投影中验证。
"""

from __future__ import annotations

from .field_group import FieldGroupAdapter


ADAPTER = FieldGroupAdapter("delay", ("timer",))
