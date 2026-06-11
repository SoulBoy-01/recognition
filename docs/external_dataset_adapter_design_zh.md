# 外部公开数据集适配设计

## 1. 目标

本设计用于把公开数据集以“轻量、可追溯、可验证”的方式接入当前 ISAC 识别工程。

接入目标不是直接替代本地真实 ISAC 数据，而是服务三件事：

- 方法预研：验证 Range-Doppler / Range-Azimuth-Doppler / radar tensor 特征处理方法。
- 工程验证：让外部数据也能进入当前 `validate -> export_features -> train -> compare` 工具链。
- 论文支撑：形成“公开数据预研 + 本地 ISAC 实测”的实验叙事。

## 2. 统一转换目标

所有外部数据集如果要进入当前 pipeline，最终都应转换成与本地采集一致的 session 结构：

```text
datasets/external/<dataset_name>/converted/
  sessions/
    <session_name>/
      labels.json
      source_metadata.json
      manifest.jsonl
      frames/
        frame_0000000000_ch0.npz
```

其中：

- `labels.json`：映射到当前天气/桥梁任务标签。
- `source_metadata.json`：保存外部数据集原始元信息，避免转换后失去来源。
- `manifest.jsonl`：每行一个 frame。
- `frames/*.npz`：统一保存二维或投影后的 sensing matrix。

转换后必须能通过：

```powershell
python tools\validate_dataset.py `
  --dataset-dir datasets\external\<dataset_name>\converted `
  --output reports\<dataset_name>_validation.md
```

## 3. 外部数据目录结构

推荐目录：

```text
datasets/external/
  README.md
  radiate/
    raw/
    converted/
    notes.md
  k_radar/
    raw/
    converted/
    notes.md
  carrada/
    raw/
    converted/
    notes.md
  glh_bridge/
    raw/
    converted/
    notes.md
```

目录含义：

- `raw/`：原始公开数据，通常不纳入 git。
- `converted/`：转换成当前 ISAC recognition session schema 的小规模样本。
- `notes.md`：记录下载来源、许可、字段映射、转换假设和不能用于最终结论的限制。

## 4. 数据字段映射

### 4.1 天气标签映射

当前项目的天气标签：

```text
unknown
clear
light_rain
heavy_rain
fog
snow_or_sleet
precipitation_or_clutter
```

公开数据集映射建议：

| 外部标签/场景 | 当前标签 |
| --- | --- |
| clear, sunny, normal, good weather | clear |
| rain, wet, rainy | precipitation_or_clutter 或 light_rain |
| heavy rain | heavy_rain |
| fog, dense fog | fog |
| snow, heavy snow, snowfall | snow_or_sleet |
| 不确定或混合天气 | unknown |

第一阶段训练时建议二分类：

```text
clear / precipitation_or_clutter
```

雾、雪等细分类可保留在 `labels.json` 中，但训练时可先归并。

### 4.2 桥梁标签映射

当前项目的桥梁标签：

```text
bridge_present: true / false / unknown
scene_type: bridge / road / building / guardrail / parked_vehicle / open_area / unknown
```

公开桥梁图像数据集映射建议：

| 外部数据 | 当前字段 |
| --- | --- |
| 图像中存在桥梁框 | bridge_present=true, scene_type=bridge |
| 图像中没有桥梁 | bridge_present=false, scene_type 按场景填写 |
| 只有桥梁正样本，没有负样本 | 只能用于桥梁形态先验，不适合训练二分类 |

注意：GLH-Bridge 等遥感图像数据不能直接转换成 ISAC sensing matrix。若要进入当前 pipeline，只能作为单独视觉分支或弱桥梁先验，不应和本地雷达矩阵混训后声称是 ISAC 雷达识别性能。

## 5. 矩阵转换策略

### 5.1 已有二维 radar image / RD / RA 数据

如果公开数据集提供二维 radar image、Range-Doppler 或 Range-Azimuth 图：

```text
external radar matrix
  -> numpy array
  -> frame_XXXXXXXXXX_ch0.npz
```

`.npz` 至少包含：

```text
matrix
frame_id
channel_id
```

要求：

- `matrix` 为二维数组。
- 如果是实数功率图，可保存为 `float32`；当前 `FeatureExtractor` 支持 `np.abs(matrix)`，可以处理实数矩阵。
- 如果原始是复数 IQ 或 complex RD，可保存为 `complex64`。

### 5.2 4D radar tensor

例如 K-Radar 的 RAED tensor，不应强行完整塞进当前二维 feature pipeline。

第一阶段可做投影：

```text
RAED tensor
  -> sum/max over azimuth/elevation
  -> Range-Doppler-like 2D matrix
```

或：

```text
RAED tensor
  -> sum/max over Doppler/elevation
  -> Range-Azimuth-like 2D matrix
```

转换假设必须写入 `source_metadata.json`：

```json
{
  "source_dataset": "k_radar",
  "source_tensor": "RAED",
  "projection": "max_over_azimuth_elevation_to_range_doppler",
  "note": "External radar tensor projected to 2D for ISAC recognition pipeline validation only."
}
```

### 5.3 点云数据

例如 RadarScenes 主要是 radar point cloud，不适合直接进入当前 `FeatureExtractor`。

如果一定要适配，只能先栅格化：

```text
radar point cloud
  -> range-velocity / range-azimuth grid
  -> matrix
```

但这种转换引入较强人为假设，建议先不作为优先任务。

### 5.4 遥感图像桥梁数据

例如 GLH-Bridge 是桥梁遥感图像检测数据，不建议转换成 `matrix` 后进入当前雷达 pipeline。

推荐使用方式：

- 写入论文背景。
- 可选建立单独 `vision_bridge` 分支。
- 不参与当前 `BridgeRecognizer` 的雷达特征训练。

## 6. 转换后的 manifest.jsonl

每行建议格式：

```json
{
  "frame_path": "frames/frame_0000000000_ch0.npz",
  "frame_id": 0,
  "channel_id": 0,
  "mode": "external",
  "timestamp": "",
  "runtime_params": {
    "external_dataset": "k_radar",
    "projection": "range_doppler"
  },
  "metadata": {
    "source_sequence": "sequence_001",
    "source_frame": "000123"
  },
  "result": null
}
```

## 7. source_metadata.json

每个 session 建议额外保存：

```json
{
  "source_dataset": "k_radar",
  "source_url": "https://github.com/kaist-avelab/K-Radar",
  "license": "CC BY-NC-ND for dataset; confirm before company use",
  "raw_path": "datasets/external/k_radar/raw",
  "converted_by": "manual_adapter_v0",
  "conversion_note": "Projected 4D radar tensor to a 2D matrix for pipeline validation only.",
  "domain_gap_note": "External automotive radar data is not equivalent to local ISAC sensing data."
}
```

`source_metadata.json` 不参与当前训练，但必须保留，用于可追溯性和论文/项目说明。

## 8. 适配器脚本规划

后续可新增：

```text
tools/external_adapters/
  convert_carrada_sample.py
  convert_k_radar_sample.py
  convert_radiate_sample.py
```

每个脚本只负责一个数据集，不写成一个万能转换器。

推荐 CLI 形式：

```powershell
python tools\external_adapters\convert_carrada_sample.py `
  --raw-dir datasets\external\carrada\raw `
  --output-dir datasets\external\carrada\converted `
  --max-frames 200
```

输出后统一跑：

```powershell
python tools\validate_dataset.py `
  --dataset-dir datasets\external\carrada\converted `
  --output reports\carrada_external_validation.md
```

## 9. 优先实施建议

第一优先级不是写所有 adapter，而是先做一个最小试点：

```text
CARRADA 小样本适配
  -> 转出 1 到 2 个 session
  -> 每个 session 不超过 200 帧
  -> 跑 validate_dataset.py
  -> 跑 export_features.py
  -> 仅验证外部 radar matrix 能进入 pipeline
```

天气方向如果要试点：

```text
K-Radar 小样本适配
  -> 选择 clear / fog / rain / snow 中少量序列
  -> 4D tensor 投影到 2D
  -> weather_label 映射
```

桥梁方向暂时不建议接 GLH-Bridge 到当前雷达 pipeline。它更适合单独写背景和未来视觉/多模态扩展。

## 10. 验收标准

外部数据适配第一阶段完成的标准：

- `datasets/external/README.md` 说明清楚。
- 至少一个公开数据集有 `notes.md`。
- 至少一个小样本外部 session 能通过 `validate_dataset.py`。
- 能导出 `features.csv`。
- 文档明确写出不能把外部数据性能当作本地 ISAC 性能。
