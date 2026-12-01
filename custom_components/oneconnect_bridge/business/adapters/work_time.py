"""``workTime`` 服务：空气炸锅的定时时长设置（可写）。

``sid``          : ``workTime``
``serviceType``  : ``time``
来源             : ``9MYJ``
Profile          : https://smarthome-drcn.dbankcdn.com/device/guide/9MYJ/9MYJ.json

特性
    time  int RW 单位 s，``0..7200``，步长 1

契约示例
    services:
      - st: time
        sid: workTime
        contract:
          fields: [time]
          kinds:
            time: {kind: number, integer: true}
    bindings:
      - sid: workTime
        entities: [number.air_fryer_cook_time]

与 ``leftTime`` 的界限：``workTime`` 是“设定时长”，绑定 ``number`` 实体可双向读写；
``leftTime`` 是“剩余时间”，只做上报。

未验证：尚未在真实投影中验证。
"""

from __future__ import annotations

from .field_group import FieldGroupAdapter


ADAPTER = FieldGroupAdapter("workTime", ("time",))
