"""``leftTime`` 服务：剩余时间（只读）。

``sid``          : ``leftTime``
``serviceType``  : ``time``
来源             : ``9MZK`` / ``9MTW`` / ``9MYJ``
Profile          : https://smarthome-drcn.dbankcdn.com/device/guide/9MZK/9MZK.json

特性
    time  int  R  单位 min（洗衣机 ``0..1440``、电饭煲 ``0..9999999``）
                 空气炸锅的 ``leftTime`` 单位是 s 且可写，写入方向本适配器不实现

契约示例（HA 侧为时长传感器时按秒换算成分钟）
    services:
      - st: time
        sid: leftTime
        contract:
          fields: [time]
          kinds:
            time: {kind: number, integer: true, scale: 0.0166666667}
    bindings:
      - sid: leftTime
        entities: [sensor.washer_remaining_time]

说明：``scale`` 是 HA 值 -> 云端值的换算系数。HA 的 duration 传感器通常以秒为
单位，Profile 若以分钟为单位就填 ``1/60``；实体本身已是分钟则保持 1。
只读服务绑定 ``sensor`` 时不响应云端命令。

未验证：尚未在真实投影中验证。
"""

from __future__ import annotations

from .field_group import FieldGroupAdapter


ADAPTER = FieldGroupAdapter("leftTime", ("time",))
