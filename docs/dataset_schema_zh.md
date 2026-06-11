# ISAC 天气/桥梁识别数据集 Schema

## 1. 目录结构

推荐数据集根目录：

```text
datasets/weather_bridge/
  sessions/
    weather_clear_siteA_20260609_001/
      labels.json
      config_snapshot.yaml
      manifest.jsonl
      frames/
        frame_0000000123_ch0.npz
    bridge_present_siteA_angle01_20260609_001/
      labels.json
      config_snapshot.yaml
      manifest.jsonl
      frames/
        frame_0000000456_ch0.npz
```

一个 session 表示一次连续采集。天气识别建议一个 session 只对应一种主要天气标签；桥梁识别建议一个 session 只对应一个主要场景标签。

## 2. labels.json

`labels.json` 保存 session 级标签和采集条件。

建议字段：

```json
{
  "weather_label": "clear",
  "weather_source": "manual",
  "bridge_present": "false",
  "scene_type": "road",
  "site": "siteA",
  "distance_m": 30.0,
  "view_angle": "front",
  "antenna_note": "fixed roadside observation",
  "operator_note": ""
}
```

字段说明：

- `weather_label`：天气标签。建议取值为 `unknown`、`clear`、`light_rain`、`heavy_rain`、`fog`、`snow_or_sleet`、`precipitation_or_clutter`。
- `weather_source`：天气标签来源。建议取值为 `manual`、`weather_api`、`weather_station`、`video_note`、`synthetic`、`external`。
- `bridge_present`：桥梁是否存在。建议取值为 `unknown`、`true`、`false`。
- `scene_type`：场景类型。建议取值为 `bridge`、`road`、`building`、`guardrail`、`parked_vehicle`、`open_area`、`unknown`。
- `site`：采集地点编号。
- `distance_m`：目标或主要结构距离估计，未知时可为空。
- `view_angle`：观测角度描述，例如 `front`、`side`、`oblique`。
- `antenna_note`：天线位置、朝向、安装方式说明。
- `operator_note`：人工备注。

## 3. config_snapshot.yaml

`config_snapshot.yaml` 保存采集时的识别配置和关键 ISAC 参数。至少建议包含：

```yaml
recognition:
  config_file: configs/recognition_default.yaml
  mode: mono
  sensing_port: 8888

isac:
  fft_size: null
  subcarrier_spacing: null
  sensing_symbol_num: null
  tx_gain: null
  rx_gain: null
```

如果暂时无法自动读取 ISAC 配置，可以先手动填写或保留 `null`。真实实验阶段应尽量保存完整配置快照。

## 4. manifest.jsonl

`manifest.jsonl` 每行对应一个已保存帧。

当前 `DatasetRecorder` 已写入：

```json
{
  "frame_path": "frames/frame_0000000123_ch0.npz",
  "frame_id": 123,
  "channel_id": 0,
  "mode": "mono",
  "timestamp": "2026-06-09T00:00:00+00:00",
  "runtime_params": {},
  "metadata": {},
  "result": null
}
```

字段说明：

- `frame_path`：相对 session 根目录的 `.npz` 文件路径。
- `frame_id`：感知帧编号。
- `channel_id`：通道编号。
- `mode`：`mono` 或 `bi`。
- `timestamp`：保存时间。
- `runtime_params`：OpenISAC viewer runtime 参数。
- `metadata`：CFAR、目标簇、微多普勒等元数据。
- `result`：如果实时识别服务同时保存结果，则包含 features 和 predictions。

## 5. frame npz

每个 `.npz` 至少包含：

- `matrix`：Range-Doppler 或 sensing matrix。
- `frame_id`：帧号。
- `channel_id`：通道号。

后续可扩展字段：

- `rd_power_db`
- `cfar_points`
- `micro_doppler`
- `raw_iq_reference`

## 6. features.csv

`tools/export_features.py` 导出的 CSV 建议包含：

基础字段：

- `session`
- `frame_id`
- `channel_id`
- `mode`
- `timestamp`
- `weather_label`
- `bridge_present`
- `scene_type`
- `site`

特征字段：

- `rows`
- `cols`
- `mean_power_db`
- `median_power_db`
- `noise_floor_db`
- `high_power_db`
- `max_power_db`
- `dynamic_range_db`
- `rd_entropy`
- `high_power_density`
- `low_doppler_energy_fraction`
- `cfar_hits`
- `cfar_density`
- `target_cluster_count`
- `micro_doppler_energy`
- `mean_power_db_rolling_std`
- `cfar_density_rolling_mean`

## 7. 第一阶段标签建议

天气任务优先做二分类：

```text
clear / precipitation_or_clutter
```

桥梁任务优先做二分类：

```text
bridge_present: true / false
```

细粒度天气和桥梁结构类型应在真实数据量足够后再做。
