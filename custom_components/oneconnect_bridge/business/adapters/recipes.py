"""``recipes`` 服务：空气煎锅的菜单选择。

``sid``          : ``recipes``
``serviceType``  : ``recipes``
来源             : ``9MYJ``
Profile          : https://smarthome-drcn.dbankcdn.com/device/guide/9MYJ/9MYJ.json

特性
    id         enum   RW  ``0=DIY 1=浓情烤翅 2=童趣鸡米花 3=薯条 4=蛋挞 5=蛋糕``
    workFlow   string W   云端下发的执行流程（写入型，本适配器不上报）

契约示例
    services:
      - st: recipes
        sid: recipes
        contract:
          fields: [id]
          kinds:
            id: {kind: enum, values: {DIY: 0, 薯条: 3}}
    bindings:
      - sid: recipes
        entities: [select.air_fryer_recipe]

边界：``workFlow`` 是只写字符串，单靠 HA 实体无法生成执行流程，因此不绑定该特性；
经 App 选菜单时云端通常同时下发 ``id`` + ``workFlow``，只绑定 ``id`` 时云端是否接受
需真实投影确认。

未验证：尚未在真实投影中验证。
"""

from __future__ import annotations

from .field_group import FieldGroupAdapter


ADAPTER = FieldGroupAdapter("recipes", ("recipes",))
