"""``microWave`` 服务：微波烹饪的启停与火力/时长/目标温度设置。

``sid``          : ``microWave``
``serviceType``  : ``microWave``
来源             : ``9MZR``
Profile          : https://smarthome-drcn.dbankcdn.com/device/guide/9MZR/9MZR.json

特性
    action          enum  RW  ``0=暂停 1=开始 2=取消``
    mode            enum  RW  ``0=微波烹饪 … 23=3℃解冻``（24 项）
    level           enum  RW  ``1=20% … 10=100%``
    microWaveTime   int   RW  秒，``0..5400``，步长 1
    upTemp          float RW  ℃，``30..400``，步长 1

契约示例（``action`` 只能绑 switch 实体，第三态“暂停”无法表达）
    services:
      - st: microWave
        sid: microWave
        contract:
          fields: [action, mode, level, microWaveTime, upTemp]
          kinds:
            action: {kind: enum, on: 1, off: 2}
            mode: {kind: enum, values: {微波烹饪: 0, 煲汤: 1}}
            level: {kind: enum, values: {20%: 1, 100%: 10}}
            microWaveTime: {kind: number, integer: true}
            upTemp: {kind: number}
    bindings:
      - sid: microWave
        entities: [switch.microwave, select.microwave_mode,
                   select.microwave_level, number.microwave_time,
                   number.microwave_temp]

未验证：尚未在真实投影中验证；``mode``/``level`` 的枚举值需按单品 Profile 原样填写。
"""

from __future__ import annotations

from .field_group import FieldGroupAdapter


ADAPTER = FieldGroupAdapter("microWave", ("microWave",))
