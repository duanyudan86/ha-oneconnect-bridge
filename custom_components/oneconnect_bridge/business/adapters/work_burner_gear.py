"""``workBurnerGear`` 服务：燃气灶左右炉头的火力档位（只读）。

``sid``          : ``workBurnerGear``
``serviceType``  : ``gear``
来源             : ``9MZW``
Profile          : https://smarthome-drcn.dbankcdn.com/device/guide/9MZW/9MZW.json

特性（均为 enum R，``1=1档 2=2档 3=3档``）
    leftGear
    rightGear

契约示例
    services:
      - st: gear
        sid: workBurnerGear
        contract:
          fields: [leftGear, rightGear]
          kinds:
            leftGear: {kind: enum, values: {"1": 1, "2": 2, "3": 3}}
            rightGear: {kind: enum, values: {"1": 1, "2": 2, "3": 3}}
    bindings:
      - sid: workBurnerGear
        entities: [sensor.burner_left_gear, sensor.burner_right_gear]

说明：仅当 HA 实体的状态正好是 ``1`` / ``2`` / ``3`` 时才命中枚举映射；若实在
设备把档位显示成中文（例如“2档”），请把 ``values`` 的键改成中文文本。

未验证：尚未在真实投影中验证。
"""

from __future__ import annotations

from .field_group import FieldGroupAdapter


ADAPTER = FieldGroupAdapter("workBurnerGear", ("gear",))
