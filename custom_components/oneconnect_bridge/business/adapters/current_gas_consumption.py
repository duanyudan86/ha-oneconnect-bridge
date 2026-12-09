"""``currentGasConsumption`` 服务：燃气灶的用气量。

``sid``          : ``currentGasConsumption``
``serviceType``  : ``currentGasConsumption``
来源             : ``9MZW``
Profile          : https://smarthome-drcn.dbankcdn.com/device/guide/9MZW/9MZW.json

特性
    current  float R  单位 m³，``0..9999999``，步长 1

契约示例
    services:
      - st: currentGasConsumption
        sid: currentGasConsumption
        contract:
          fields: [current]
          kinds:
            current: {kind: number}
    bindings:
      - sid: currentGasConsumption
        entities: [sensor.gas_consumption]

未验证：尚未在真实投影中验证。
"""

from __future__ import annotations

from .field_group import FieldGroupAdapter


ADAPTER = FieldGroupAdapter("currentGasConsumption", ("currentGasConsumption",))
