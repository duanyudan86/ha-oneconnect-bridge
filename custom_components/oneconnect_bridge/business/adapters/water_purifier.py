"""``waterPurifier`` 服务：直饮机的电源与取水开关。

``sid``          : ``waterPurifier``
``serviceType``  : ``waterPurifier``
来源             : ``9MZY``
Profile          : https://smarthome-drcn.dbankcdn.com/device/guide/9MZY/9MZY.json

特性（均为 bool RW，``1=开 0=关``）
    on            设备电源
    outletWater   取水

契约示例
    services:
      - st: waterPurifier
        sid: waterPurifier
        contract:
          fields: [on, outletWater]
          kinds:
            on: {kind: bool}
            outletWater: {kind: bool}
    bindings:
      - sid: waterPurifier
        entities: [switch.water_purifier_power, switch.water_purifier_dispense]

未验证：尚未在真实投影中验证；``bool`` 特性按 JSON 布尔上报，若单品要求 ``1/0``
请在 kinds 里加 ``integer: true``。
"""

from __future__ import annotations

from .field_group import FieldGroupAdapter


ADAPTER = FieldGroupAdapter("waterPurifier", ("waterPurifier",))
