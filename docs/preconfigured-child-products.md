# 预置子设备模型

集成默认仅支持华为为 Home Assistant 构建的专属物模型。使用此类模型时，仍需声明对应的 `device_type`，并填写服务与 HA 实体映射。`sub_prod_id`、`manufacturer`、`protocol_type`、`setup_type` 固定为 `00`、`002`、`6`、`0`，`model` 自动生成为 `HA-<prod_id>`。下表列出当前收录的模型、`device_type`、适配状态及对应 Profile。

如需使用自定义物模型，请自行查阅相关资料，并在配置文件中显式配置对应子设备的注册信息。由此产生的不可控因素及法律责任由您自行承担。

默认配置启用 9MU7 智控灯泡，需将 HA 实体占位符替换为实际实体；9MY5 智控窗帘示例与 20 个设备预置都在 `default_mapping.yaml` 末尾以注释形式提供，取消注释并替换实体即可。
“已适配”为“是”表示设备的核心控制或监测服务已由当前适配器覆盖，不代表 Profile 中所有附加服务均已适配。9MTJ、9MTL 和 9MTX 的 `switch.on` 为布尔值，需设置 `on_type: bool`；9MTJ/9MTL 的亮度契约需设为 `min: 1`、`max: 100`、`step: 1`；9MTX 的电参量由 `electric` 适配器按字段绑定。

新增的 11 类预置均有适配器覆盖核心服务，但**尚未在真实投影中验证**：注册、状态上报与下发链路是否与 App 一致，仍需按 [服务适配器贡献说明](service-adapter-contributing.md) 的验收步骤实测后再确认。适配状态只表示代码已按单品 Profile 实现转换，不代表云端接受。

| `prod_id` | `device_type` | 已适配 | `DeviceNameSpreading` | `Profile` |
| --- | --- | --- | --- | --- |
| `9MU7` | `119` | 是 | [智控灯泡](https://smarthome-drcn.dbankcdn.com/device/guide/9MU7/h5_001/index.html) | [9MU7 Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MU7/9MU7.json) |
| `9MXO` | `012` | 是 | [智控空调](https://smarthome-drcn.dbankcdn.com/device/guide/9MXO/h5_001/index.html) | [9MXO Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MXO/9MXO.json) |
| `9MY5` | `01C` | 是 | [智控窗帘](https://smarthome-drcn.dbankcdn.com/device/guide/9MY5/h5_001/index.html) | [9MY5 Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MY5/9MY5.json) |
| `9MZK` | `015` | 是 | [智控洗衣机](https://smarthome-drcn.dbankcdn.com/device/guide/9MZK/h5_001/index.html) | [9MZK Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MZK/9MZK.json) |
| `9MZR` | `023` | 是 | [智控微波炉](https://smarthome-drcn.dbankcdn.com/device/guide/9MZR/h5_001/index.html) | [9MZR Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MZR/9MZR.json) |
| `9MZT` | `079` | 是 | [智控电磁炉](https://smarthome-drcn.dbankcdn.com/device/guide/9MZT/h5_001/index.html) | [9MZT Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MZT/9MZT.json) |
| `9MZU` | `174` | 是 | [智控壁挂炉](https://smarthome-drcn.dbankcdn.com/device/guide/9MZU/h5_001/index.html) | [9MZU Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MZU/9MZU.json) |
| `9MZV` | `021` | 是 | [智控烟机](https://smarthome-drcn.dbankcdn.com/device/guide/9MZV/h5_001/index.html) | [9MZV Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MZV/9MZV.json) |
| `9MZW` | `090` | 是 | [智控燃气灶](https://smarthome-drcn.dbankcdn.com/device/guide/9MZW/h5_001/index.html) | [9MZW Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MZW/9MZW.json) |
| `9MZY` | `06F` | 是 | [智控直饮机](https://smarthome-drcn.dbankcdn.com/device/guide/9MZY/h5_001/index.html) | [9MZY Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MZY/9MZY.json) |
| `9MTJ` | `21F` | 是 | [智控夜灯](https://smarthome-drcn.dbankcdn.com/device/guide/9MTJ/h5_001/index.html) | [9MTJ Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MTJ/9MTJ.json) |
| `9MTL` | `10E` | 是 | [智控床头灯](https://smarthome-drcn.dbankcdn.com/device/guide/9MTL/h5_001/index.html) | [9MTL Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MTL/9MTL.json) |
| `9MTM` | `1F1` | 是 | [智控压力传感器](https://smarthome-drcn.dbankcdn.com/device/guide/9MTM/h5_001/index.html) | [9MTM Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MTM/9MTM.json) |
| `9MTV` | `0B0` | 是 | [智控灭蚊器](https://smarthome-drcn.dbankcdn.com/device/guide/9MTV/h5_001/index.html) | [9MTV Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MTV/9MTV.json) |
| `9MTW` | `026` | 是 | [智控电饭煲](https://smarthome-drcn.dbankcdn.com/device/guide/9MTW/h5_001/index.html) | [9MTW Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MTW/9MTW.json) |
| `9MTX` | `211` | 是 | [智控断路器](https://smarthome-drcn.dbankcdn.com/device/guide/9MTX/h5_001/index.html) | [9MTX Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MTX/9MTX.json) |
| `9MYJ` | `063` | 是 | [智控炸锅](https://smarthome-drcn.dbankcdn.com/device/guide/9MYJ/h5_001/index.html) | [9MYJ Profile](https://smarthome-drcn.dbankcdn.com/device/guide/9MYJ/9MYJ.json) |

## 设备类型预置

`default_mapping.yaml` 末尾的预置按单品 Profile 逐项填写，取消注释即可使用。所有 `REPLACE_WITH_*` 占位符都要替换为实际实体；只保留需要的服务，未选中或未绑定的服务不会上报也不会下发。

| 预置 | `prod_id` | 覆盖的服务 | 关键契约与已知边界 |
| --- | --- | --- | --- |
| 洗衣机 | `9MZK` | `switch`、`action`、`mode`、`leftTime`、`status` | `switch.on` 布尔；`mode` 用 `target: select`；`leftTime` 以分钟为单位；`action` 绑开关只能表达启动/取消 |
| 微波炉 | `9MZR` | `microWave`、`status` | 一条服务 5 个特性按 `fields` 顺序绑实体；`action` 用 `\"on\": 1` / `\"off\": 2`；`level` 中 7 档与 9 档同为 80%，select 只能保留一个 |
| 电磁炉 | `9MZT` | `switch`、`mode`、`status` | `mode` 用 `target: select`（煎炒/煮/油炸/云菜谱） |
| 壁挂炉 | `9MZU` | `switch`、`heatSwitch`、`bathTemperature`、`heatTemperature`、`status` | 卫浴与采暖各一套温度服务，需分别绑到气候实体；没有对应气候实体时删除该服务 |
| 烟机 | `9MZV` | `switch`、`lightSwitch`、`gear`、`mode`、`status` | `gear` 绑 `fan` 时按 `max` 档位换算百分比，也可改绑 `select` 并提供 `values` |
| 燃气灶 | `9MZW` | `currentGasConsumption`、`workBurnerGear`、`workBurnerStatus` | 左右炉头各一个特性，全部只读；`values` 的键需与实体状态文本一致 |
| 直饮机 | `9MZY` | `waterPurifier`、`mode`、`waterMode`、`temperature`、`outletWater`、`status` | 水温目标绑气候实体（`field: \"\"` 关闭当前温度）；水量档位与取水开关分别绑 number / switch |
| 压力传感器 | `9MTM` | `alarmBell` | 只有一个枚举，用 `binary_sensor` 承载：`\"on\": 2`、`\"off\": 1` |
| 灭蚊器 | `9MTV` | `switch`、`delay` | `delay` 数组特性不在映射范围内，云端可能要求 `action` + `num` + `delay` 同发 |
| 电饭煲 | `9MTW` | `switch`、`action`、`cooker`、`leftTime`、`commonFaultDetection`、`status` | `cooker` 只绑模式；故障自检按 `1/0` 上报布尔并附文本描述 |
| 空气炸锅 | `9MYJ` | `action`、`recipes`、`workTime`、`leftTime`、`temperature`、`status` | `workTime` 为设定时长（可写），`leftTime` 为剩余时长（只读，单位秒）；`recipes` 的 `workFlow` 只写，不绑定 |
| 空调 | `9MXO` | `switch`、`mode`、`temperature`、`fan` | 四条服务共绑一个 `climate` 实体；`on_mode` 指定开机切入的 hvac 模式，`fan` 的 `gear_values` 按实体档位填写 |

多特性服务的通用契约写在 `field_group` 模块：`fields` 决定上报哪些特性、顺序与 `bindings` 实体一致，`kinds` 为每个特性声明 `enum` / `bool` / `number` / `text` 之一。`kinds` 里的 `on`、`off` 以及字段名 `on` 在 YAML 中必须加引号，否则会被解析成布尔值。

## 自定义物模型预置

部分品牌机型的 Profile 不是华为专属物模型，可以在配置中显式填写注册信息，把它当作自定义物模型接入：`sub_prod_id`、`manufacturer`、`model`、`protocol_type`、`setup_type` 全部写在 `product` 下，此时不再套用 `00` / `002` / `6` / `0` 与 `HA-<prod_id>` 的默认值。

| 预置 | `prod_id` | `device_type` | 覆盖的服务 | 关键契约与已知边界 |
| --- | --- | --- | --- | --- |
| 整机空调 | `100g` | `012` | `1`（单服务） | 一条服务同时承载电源、模式、室温、设定温度、风速、摆风，全部绑一个 `climate` 实体；`temperature_scale: 10` 对应 0.1℃；`windSpeed` / `windDirection` 无枚举名称，`speed_values` / `swing_values` 是占位顺序，需实测后调整；`protocol_type: 1` 的取值尚未在真实投影中验证 |
| 滚筒洗衣机 | `A0CQ` | `015` | `switch`、`action`、`mode`、`leftTime`、`status` | 服务 `serviceType` 为空，`st` 也写空字符串；洗程枚举 40 多项且有重值（单脱水 `100` 出现两次），预置只列常用项 |
| 干衣机 | `A3CG` | `0D7` | `switch`、`mode`、`action`、`leftTime`、`status` | `serviceType` 与 `sid` 同名，按 Profile 原值填写；预约、防皱结束只体现在状态枚举里 |
| 燃气热水器 | `A3D4` | `124` | `switch`、`temperature`、`status`、`commonFaultDetection` | 温度服务同时声明 `max` / `min` / `target` / `current`，只绑当前与设定；故障自检一条服务里 `status` 是布尔、`code` 是枚举 |
| 燃气热水器 | `2SCJ` | `124` | `switch`、`temperature`、`inletTemperature`、`status`、`zeroColdSwitch`、`commonFaultDetection` | 出水温度与设定温度同在一个 `temperature` 服务里，共绑一个气候实体；`max` / `min` 是只读上下限，用 `constants` 常量上报，面板滑杆才有量程；`inletTemperature` 只读进水侧；`zeroColdSwitch` 是 Profile 的“单次零冷水”；`status` 含零冷水加热 / 保温两态；故障码 23 项枚举，`message` 绑文本传感器 |
| 电视 | `A094` | `02E` | `switch` | 只有电源一条服务且 `serviceType` 为空；音量服务没有独立 `sid`，未收录。电源需绑 `switch` 实体，只有 `media_player` 时先建模板开关 |
| 扫地机器人 | `A36L` | `031` | `action`、`status` | 动作枚举里的“继续 / 设备查找”无法用真空实体表达，只映射回充 / 清扫 / 暂停 |
| 冰箱 | `A08L` | `08A` | `refrigerator`、`freezer`、`refrigerateSwitch`、`freezeSwitch`、`intelligentSwitch` | 美的冰箱，`manufacturer: 147`；Profile 里所有服务 `serviceType` 都为空，`st` 写空字符串。冷藏 / 冷冻设定只有 `target`，用 `select` 的选项文本承载（等级 1–9 与 Profile 的 2–8 ℃ 范围语义并不完全一致）；速冷 / 速冻 / 智能三条开关特性名是 `on`，按 `1/0` 上报。Profile 没有箱内温度读数与故障自检 |

单服务整机空调由 `climate_panel` 适配器处理，它在 `validate_service` 阶段只做契约自检，不要求 `service_type` 必须是某个固定值，因此 `st` 与 `sid` 都写 Profile 里的 `1` 即可。若目标机型 Profile 的服务 `serviceType` 为空，仍应显式填写 Profile 中的值，不要留空。

**空 `serviceType` 的注册**：部分品牌机型的 Profile 把 `serviceType` 留空，配置里把 `st` 写成空字符串即可。映射解析不再要求 `st` 非空，适配器统一按“精确匹配或为空”校验——写错的非空 `st` 仍会报错，只有显式留空才放行。`switch`、`mode`、`status`、`temperature`、`action` 与所有按 `field_group` 实现的多特性服务都已支持；其余专用适配器在下一次改动中补齐同一规则。

此类预置同样**尚未在真实投影中验证**：`protocol_type` 与 Profile 中 `protocolType` 文本的对应关系、`known_fields_only` 是否需要开启、无名称枚举的实际取值顺序，都要在配网与状态上报中确认后再定型。
