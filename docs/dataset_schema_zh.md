# ISAC 天气识别数据集 Schema

本文档定义 `weather_recognition` 分支中真实天气数据的目录结构、标签字段、特征导出字段和校验规则。当前分支只处理天气识别；桥梁形变识别使用独立分支。

## 1. 推荐目录结构

```text
datasets/weather_real/
  sessions/
    weather_clear_indoor_office_siteA_001/
      labels.json
      manifest.jsonl
      frames/
        frame_0000000001_ch0.npz
    weather_clear_outdoor_siteA_001/
      labels.json
      manifest.jsonl
      frames/
        frame_0000000001_ch0.npz
```

一个 session 表示一次连续采集。天气任务中，一个 session 尽量只对应一种主要天气/环境状态。不要把晴天、雨天、人员频繁走动等不同条件混在同一个 session 中。

## 2. labels.json 示例

室内办公室 clear 基线推荐写法：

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
  "distance_m": null,
  "view_angle": "front",
  "antenna_note": "fixed desktop placement",
  "collection_goal": "weather",
  "session_quality": "usable",
  "negative_scene_note": "",
  "operator_note": "Office indoor clear baseline; signal path does not directly pass through outdoor weather."
}
```

## 3. 必填字段

`validate_dataset.py` 当前要求以下字段存在：

| 字段 | 说明 |
| --- | --- |
| `weather_label` | 天气标签 |
| `weather_source` | 天气标签来源 |
| `bridge_present` | 兼容旧数据格式，天气分支可填 `unknown` |
| `scene_type` | 场景类型 |
| `site` | 稳定采集地点编号 |

## 4. 天气与环境字段取值

| 字段 | 推荐取值 | 说明 |
| --- | --- | --- |
| `weather_label` | `unknown`, `clear`, `light_rain`, `heavy_rain`, `fog`, `snow_or_sleet`, `precipitation_or_clutter` | 第一阶段优先使用 `clear / precipitation_or_clutter / unknown` |
| `weather_source` | `manual`, `weather_api`, `weather_station`, `video`, `video_note`, `real_weather`, `manual_simulated`, `synthetic`, `external`, `unknown` | 不确定时填 `unknown`，人工模拟不要冒充真实雨雪 |
| `environment_type` | `indoor`, `outdoor`, `semi_outdoor`, `unknown` | 区分室内、室外、半室外，防止模型学错 |
| `room_type` | `office`, `corridor`, `lab`, `open_area`, `roadside`, `bridge_site`, `unknown` | 室内/现场空间类型 |
| `weather_exposure` | `indoor_only`, `direct_outdoor`, `through_window`, `unknown` | 电波传播路径是否直接受天气介质影响 |
| `people_motion` | `none`, `occasional`, `frequent`, `unknown` | 人员运动是强干扰项 |
| `computer_density` | `low`, `medium`, `high`, `unknown` | 办公室设备反射和电磁环境标记 |
| `window_state` | `open`, `closed`, `none`, `unknown` | 穿窗/半室外场景需要记录 |
| `collection_goal` | `weather`, `bridge`, `link_smoke`, `unknown` | 当前分支通常填 `weather` |
| `session_quality` | `usable`, `questionable`, `bad`, `unknown` | 标记该 session 是否适合训练 |

数值字段：

| 字段 | 说明 |
| --- | --- |
| `tx_rx_distance_m` | 发射端到接收端或主传播路径估计距离 |
| `antenna_height_m` | 天线离地高度 |
| `distance_m` | 兼容旧字段，可记录主要目标/场景距离 |

文本字段：

| 字段 | 说明 |
| --- | --- |
| `antenna_direction` | 天线朝向，例如 `toward_window`, `roadside_forward` |
| `view_angle` | 视角，例如 `front`, `side`, `oblique` |
| `antenna_note` | 天线位置、摆放方式、固定方式 |
| `operator_note` | 采集员现场备注 |
| `negative_scene_note` | 负样本或特殊干扰说明 |

## 5. session 命名建议

不要使用语义不足的名称：

```text
weather_clear_siteA_001
```

推荐写成：

```text
weather_clear_indoor_office_siteA_001
weather_clear_outdoor_siteA_001
weather_precipitation_outdoor_siteA_001
weather_light_rain_outdoor_siteA_001
weather_heavy_rain_outdoor_siteA_001
weather_fog_semi_outdoor_siteA_001
```

命名至少包含：天气标签、环境类型、地点编号、序号。

## 6. manifest.jsonl

`manifest.jsonl` 每行对应一个已保存 frame：

```json
{
  "frame_path": "frames/frame_0000000001_ch0.npz",
  "frame_id": 1,
  "channel_id": 0,
  "mode": "mono",
  "timestamp": "2026-06-18T00:00:00+00:00",
  "runtime_params": {},
  "metadata": {},
  "result": null
}
```

如果由 `run_recognition_service.py` 同步保存识别结果，`result` 中可以包含 `features` 和 `predictions`。如果由 `record_sensing_dataset.py` 录制原始 session，后续 `export_features.py` 会从 `.npz` 重新提取特征。

## 7. frames/*.npz

每个 `.npz` 至少包含：

| 字段 | 说明 |
| --- | --- |
| `matrix` | OpenISAC sensing matrix，通常是二维 Range-Doppler 或相近表示 |
| `frame_id` | frame 编号 |
| `channel_id` | 通道编号 |

`matrix` 必须是非空二维矩阵。三维/四维外部雷达数据需要先通过 adapter 转换为当前特征管线可处理的二维表示。

## 8. features.csv

`tools/export_features.py` 会把 session 标签和 frame 特征合并到一个 CSV。关键元数据列包括：

```text
session
frame_id
channel_id
mode
timestamp
weather_label
weather_source
bridge_present
scene_type
site
environment_type
room_type
weather_exposure
people_motion
computer_density
tx_rx_distance_m
antenna_height_m
antenna_direction
window_state
collection_goal
session_quality
negative_scene_note
distance_m
view_angle
antenna_note
operator_note
```

主要特征列包括：

```text
rows
cols
mean_power_db
median_power_db
noise_floor_db
high_power_db
max_power_db
dynamic_range_db
rd_entropy
high_power_density
low_doppler_energy_fraction
cfar_hits
cfar_density
target_cluster_count
micro_doppler_energy
mean_power_db_rolling_std
cfar_density_rolling_mean
```

## 9. 当前 office clear 数据的正确定位

如果 Tx/Rx 都在办公室内部，且传播路径没有直接穿过室外雨、雾、雪等天气介质，那么这类数据不能当作标准室外晴天数据。推荐定位为：

```text
indoor_office_clear_baseline
```

它的作用是：

1. 验证 OpenISAC sensing 到 recognition 数据闭环已经打通。
2. 建立室内办公环境下的无直接天气暴露基线。
3. 后续与 `outdoor_clear`、`outdoor_precipitation_or_clutter` 做对照。
4. 检查模型是否错误地把室内多径、电脑反射或人员运动当作天气特征。

## 10. 校验命令

单个 session：

```bash
python tools/validate_dataset.py \
  --session-dir datasets/weather_real/sessions/weather_clear_indoor_office_siteA_001 \
  --output reports/weather_clear_indoor_office_siteA_validation.md
```

整个数据集：

```bash
python tools/validate_dataset.py \
  --dataset-dir datasets/weather_real \
  --output reports/weather_real_validation.md
```

如果出现 `FAIL`，不要进入训练；先修复标签、manifest 或 frame 文件。
