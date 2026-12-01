"""``alarmBell`` 服务：压力传感器的“有无”状态。

``sid``          : ``alarmBell``
``serviceType``  : ``mode``
来源             : ``9MTM``
Profile          : https://smarthome-drcn.dbankcdn.com/device/guide/9MTM/9MTM.json

特性
    mode  enum R  ``1=无 2=有``

契约示例（binary_sensor 映射 on -> 2、off -> 1）
    services:
      - st: mode
        sid: alarmBell
        contract:
          fields: [mode]
          kinds:
            mode: {kind: enum, values: {"on": 2, "off": 1}}
    bindings:
      - sid: alarmBell
        entities: [binary_sensor.pressure_pad]

注意：``values`` 的键是 HA 侧状态文本（``on`` / ``off`` 必须加引号，否则 YAML
会把它解析成布尔值）。``st`` 是 ``mode`` 但不是 ``sid: mode``，因此不与
``mode`` 适配器冲突。

未验证：尚未在真实投影中验证。
"""

from __future__ import annotations

from .field_group import FieldGroupAdapter


ADAPTER = FieldGroupAdapter("alarmBell", ("mode",))
