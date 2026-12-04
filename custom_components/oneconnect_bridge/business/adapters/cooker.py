"""``cooker`` 服务：电饭煲的烹饪模式与启停动作。

``sid``          : ``cooker``
``serviceType``  : ``cooker``
来源             : ``9MTW``
Profile          : https://smarthome-drcn.dbankcdn.com/device/guide/9MTW/9MTW.json

特性
    mode    enum RW  ``1=快煮饭 2=10A饭 3=杂粮饭 4=低糖饭 5=五谷粥 6=美味汤
                       7=热饭 8=蒸煮``
    action  enum RW  ``0=取消 1=开始 2=暂停``

契约示例（``action`` 绑 switch 时只能表达“开始 / 取消”）
    services:
      - st: cooker
        sid: cooker
        contract:
          fields: [mode, action]
          kinds:
            mode: {kind: enum, values: {快煮饭: 1, 蒸煮: 8}}
            action: {kind: enum, on: 1, off: 0}
    bindings:
      - sid: cooker
        entities: [select.rice_cooker_mode, switch.rice_cooker_start]

未验证：尚未在真实投影中验证。
"""

from __future__ import annotations

from .field_group import FieldGroupAdapter


ADAPTER = FieldGroupAdapter("cooker", ("cooker",))
