"""``workBurnerStatus`` 服务：燃气灶左右炉头的工作状态（只读）。

``sid``          : ``workBurnerStatus``
``serviceType``  : ``status``
来源             : ``9MZW``
Profile          : https://smarthome-drcn.dbankcdn.com/device/guide/9MZW/9MZW.json

特性（均为 enum R，``0=关闭 1=工作中 2=故障``）
    leftStatus
    rightStatus

契约示例
    services:
      - st: status
        sid: workBurnerStatus
        contract:
          fields: [leftStatus, rightStatus]
          kinds:
            leftStatus: {kind: enum, values: {关闭: 0, 工作中: 1, 故障: 2}}
            rightStatus: {kind: enum, values: {关闭: 0, 工作中: 1, 故障: 2}}
    bindings:
      - sid: workBurnerStatus
        entities: [sensor.burner_left_status, sensor.burner_right_status]

说明：``values`` 的键必须与 HA 实体的状态文本完全一致；键重复的枚举无法反查，
写入方向会被跳过并告警一次。该服务只读，只上报。

未验证：尚未在真实投影中验证。
"""

from __future__ import annotations

from .field_group import FieldGroupAdapter


ADAPTER = FieldGroupAdapter("workBurnerStatus", ("status",))
