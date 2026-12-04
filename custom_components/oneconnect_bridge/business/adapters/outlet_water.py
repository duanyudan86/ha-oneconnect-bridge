"""``outletWater`` 服务：直饮机各档出水量的设置。

``sid``          : ``outletWater``
``serviceType``  : ``outletWater``
来源             : ``9MZY``
Profile          : https://smarthome-drcn.dbankcdn.com/device/guide/9MZY/9MZY.json

特性（全部 float RW，单位 ml）
    customCap   ``0..9999``，步长 1
    largeCap    ``0..9999999``，步长 1
    smallCap    ``0..9999999``，步长 1
    middleCap   ``0..9999999``，步长 1

契约示例
    services:
      - st: outletWater
        sid: outletWater
        contract:
          fields: [middleCap, largeCap, customCap]
          kinds:
            middleCap: {kind: number}
            largeCap: {kind: number}
            customCap: {kind: number}
    bindings:
      - sid: outletWater
        entities: [number.cup_middle, number.cup_large, number.cup_custom]

边界：只声明需要映射的档位即可，未列出的特性不上报也不下发。

未验证：尚未在真实投影中验证；写入档位是否会被云端当成“出水量设置”需实测。
"""

from __future__ import annotations

from .field_group import FieldGroupAdapter


ADAPTER = FieldGroupAdapter("outletWater", ("outletWater",))
