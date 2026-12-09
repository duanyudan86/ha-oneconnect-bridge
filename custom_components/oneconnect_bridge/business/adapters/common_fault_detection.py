"""``commonFaultDetection`` 服务：设备自检结果与故障描述。

``sid``          : ``commonFaultDetection``
``serviceType``  : ``fault``
来源             : ``9MTW``
Profile          : https://smarthome-drcn.dbankcdn.com/device/guide/9MTW/9MTW.json

特性
    status   bool   R  ``1=设备运行异常 0=运行正常``
    message  string R  故障描述

契约示例
    services:
      - st: fault
        sid: commonFaultDetection
        contract:
          fields: [status, message]
          kinds:
            status: {kind: bool, integer: true}
            message: {kind: text}
    bindings:
      - sid: commonFaultDetection
        entities: [binary_sensor.rice_cooker_fault, sensor.rice_cooker_fault_message]

说明：``status`` 用 ``integer: true`` 是因为 Profile 的布尔特性在云侧按 ``1/0``
传递；HA 侧仍按 binary_sensor 的 on/off 读取。

未验证：尚未在真实投影中验证。
"""

from __future__ import annotations

from .field_group import FieldGroupAdapter


ADAPTER = FieldGroupAdapter("commonFaultDetection", ("fault",))
