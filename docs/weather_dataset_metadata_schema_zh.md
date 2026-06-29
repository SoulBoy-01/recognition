# ISAC 天气识别 Metadata 字段规范

本文档专门说明 `labels.json` 中与天气识别相关的元数据字段。目标是让采集、校验、特征导出和后续建模使用同一套语义，避免模型把场景差异、室内外差异或人员运动误学成天气差异。

## 1. 最小可用 labels.json

```json
{
  "weather_label": "clear",
  "weather_source": "manual",
  "bridge_present": "unknown",
  "scene_type": "office",
  "site": "siteA",
  "environment_type": "indoor",
  "room_type": "office",
  "weather_exposure": "indoor_only",
  "people_motion": "unknown",
  "computer_density": "high",
  "collection_goal": "weather",
  "session_quality": "usable",
  "operator_note": ""
}
```

## 2. 核心标签字段

| 字段 | 必填 | 允许值 | 说明 |
| --- | --- | --- | --- |
| `weather_label` | 是 | `unknown`, `clear`, `light_rain`, `heavy_rain`, `fog`, `snow_or_sleet`, `precipitation_or_clutter` | 天气识别任务标签 |
| `weather_source` | 是 | `manual`, `weather_api`, `weather_station`, `video`, `video_note`, `real_weather`, `manual_simulated`, `synthetic`, `external`, `unknown` | 标签来源 |
| `site` | 是 | 自定义稳定编号 | 例如 `siteA`, `siteB`，同一地点不要频繁改名 |
| `scene_type` | 是 | `office`, `corridor`, `lab`, `roadside`, `open_area`, `bridge_site`, `road`, `building`, `bridge`, `unknown` | 现场场景类型 |
| `bridge_present` | 是 | `unknown`, `true`, `false` | 兼容旧数据格式，天气分支通常填 `unknown` |

## 3. 环境字段

| 字段 | 允许值 | 推荐说明 |
| --- | --- | --- |
| `environment_type` | `indoor`, `outdoor`, `semi_outdoor`, `unknown` | 天气识别最关键字段之一 |
| `room_type` | `office`, `corridor`, `lab`, `open_area`, `roadside`, `bridge_site`, `unknown` | 描述物理空间 |
| `weather_exposure` | `indoor_only`, `direct_outdoor`, `through_window`, `unknown` | 电波路径是否直接受天气影响 |
| `window_state` | `open`, `closed`, `none`, `unknown` | 穿窗或室内场景必须记录 |

典型组合：

| 场景 | `environment_type` | `room_type` | `weather_exposure` | `window_state` |
| --- | --- | --- | --- | --- |
| 办公室内部 | `indoor` | `office` | `indoor_only` | `closed` 或 `unknown` |
| 室外开阔地 | `outdoor` | `open_area` | `direct_outdoor` | `none` |
| 窗边向外观测 | `semi_outdoor` | `office` | `through_window` | `closed` 或 `open` |
| 路边采集 | `outdoor` | `roadside` | `direct_outdoor` | `none` |

## 4. 干扰字段

| 字段 | 允许值 | 说明 |
| --- | --- | --- |
| `people_motion` | `none`, `occasional`, `frequent`, `unknown` | 人员走动会产生低速 Doppler 干扰 |
| `computer_density` | `low`, `medium`, `high`, `unknown` | 办公室电脑、显示器、设备会改变多径和反射 |
| `negative_scene_note` | 任意字符串 | 记录特殊负样本或不应被当作天气的干扰 |

## 5. 几何字段

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `tx_rx_distance_m` | 数值或 `null` | Tx/Rx 或主传播路径距离 |
| `antenna_height_m` | 数值或 `null` | 天线离地高度 |
| `antenna_direction` | 字符串 | 例如 `fixed_forward`, `toward_window`, `roadside_forward` |
| `distance_m` | 数值或 `null` | 兼容旧字段，可记录主要观察距离 |
| `view_angle` | 字符串 | 例如 `front`, `side`, `oblique` |
| `antenna_note` | 字符串 | 天线摆放、固定、朝向的文字说明 |

## 6. 质量字段

| 字段 | 允许值 | 说明 |
| --- | --- | --- |
| `collection_goal` | `weather`, `bridge`, `link_smoke`, `unknown` | 当前分支填 `weather`，链路测试可填 `link_smoke` |
| `session_quality` | `usable`, `questionable`, `bad`, `unknown` | 后续训练时可过滤低质量 session |
| `operator_note` | 任意字符串 | 现场人工备注 |

## 7. 当前 office clear 的推荐写法

```json
{
  "weather_label": "clear",
  "weather_source": "manual",
  "bridge_present": "unknown",
  "scene_type": "office",
  "site": "siteA",
  "environment_type": "indoor",
  "room_type": "office",
  "weather_exposure": "indoor_only",
  "people_motion": "unknown",
  "computer_density": "high",
  "tx_rx_distance_m": 4.5,
  "antenna_height_m": 1.2,
  "antenna_direction": "toward_window",
  "window_state": "closed",
  "collection_goal": "weather",
  "session_quality": "usable",
  "operator_note": "Office indoor clear baseline; many computers and monitors; signal path does not directly pass through outdoor weather."
}
```

该数据在报告中应称为：

```text
indoor_office_clear_baseline
```

不要称为：

```text
outdoor_clear
```

## 8. 人工模拟天气的标注

如果现场没有真实雨、雾、雪，而是使用喷雾、湿地面、水滴扰动等方式构造天气相关扰动：

```json
{
  "weather_label": "precipitation_or_clutter",
  "weather_source": "manual_simulated"
}
```

不要写：

```json
{
  "weather_label": "heavy_rain",
  "weather_source": "real_weather"
}
```

除非确实存在真实大雨，并且有人为记录或天气站/API/视频证据支撑。

## 9. 为什么这些 metadata 很重要

天气识别不是图像分类。ISAC sensing 特征会同时受到以下因素影响：

```text
天气介质
室内/室外传播路径
天线几何
墙体和窗户
人员走动
电脑和显示器反射
地面湿度
车辆或其他移动散射体
```

如果不记录 metadata，后续模型可能学到的是：

```text
indoor vs outdoor
siteA vs siteB
people moving vs people static
antenna changed vs antenna fixed
```

而不是：

```text
clear vs precipitation_or_clutter
```

因此，metadata 是本项目科研有效性的基础，不只是工程备注。
