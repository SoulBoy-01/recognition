# ISAC 天气/桥梁形变真实数据采集操作手册

## 1. 目标

本手册用于设备回来后采集真实 ISAC sensing 数据，服务两个任务：

- 天气识别：`clear / precipitation_or_clutter` 起步，后续扩展到小雨、大雨、雾、雨夹雪等。
- 桥梁形变/振动异常感知：`normal / deformation_anomaly` 起步，后续扩展到 `possible_deformation` 中间告警类。

当前识别分支不依赖 Agent，也不依赖 LLM。采集目标是形成可训练、可评估、可复现的数据集。

## 2. 采集前检查

每次采集前确认：

```powershell
cd D:\isac\recognition
python tools\self_check.py
```

确认 ISAC sensing UDP 端口、控制端口和模式：

```powershell
$env:OPENISAC_ROOT='D:\isac\OpenISAC'
python tools\run_recognition_service.py `
  --mode mono `
  --sensing-port 8888 `
  --control-port 9999 `
  --max-frames 10 `
  --output-json reports\recognition_latest.json
```

如果没有报错，说明识别 sidecar 能够启动。正式采集时使用
`record_sensing_dataset.py`。

## 3. 目录命名规范

推荐根目录：

```text
datasets/weather_bridge_real/
  sessions/
```

天气 session 命名：

```text
weather_clear_siteA_20260609_001
weather_precipitation_siteA_20260609_001
weather_fog_siteA_20260609_001
```

桥梁形变 session 命名：

```text
bridge_normal_siteA_front_20260609_001
bridge_anomaly_siteA_front_20260609_001
bridge_possible_deformation_siteA_front_20260609_001
```

命名原则：

- 一个 session 尽量只对应一个主要天气状态。
- 一个 session 尽量只对应一种主要桥梁结构状态。
- `siteA/siteB` 必须稳定复用，不能今天叫 `siteA` 明天叫 `road1`。
- 桥梁形变任务必须区分基线稳定样本和异常/变化样本，便于后续分析误报和漏报。

## 4. labels.json 必填字段

每个 session 必须包含：

```json
{
  "weather_label": "clear",
  "weather_source": "manual",
  "bridge_present": "true",
  "bridge_deformation_label": "normal",
  "deformation_reference": "baseline",
  "displacement_mm": 0.0,
  "vibration_label": "stable",
  "scene_type": "bridge",
  "site": "siteA",
  "distance_m": 50.0,
  "view_angle": "front",
  "antenna_note": "fixed observation toward bridge span",
  "operator_note": ""
}
```

字段取值：

- `weather_label`: `unknown`, `clear`, `light_rain`, `heavy_rain`, `fog`, `snow_or_sleet`, `precipitation_or_clutter`
- `weather_source`: `manual`, `weather_api`, `weather_station`, `video_note`, `synthetic`, `external`
- `bridge_present`: `unknown`, `true`, `false`。该字段只说明观测场景是否含桥梁，不作为当前桥梁分支的训练主标签。
- `bridge_deformation_label`: `unknown`, `normal`, `possible_deformation`, `deformation_anomaly`
- `deformation_reference`: `baseline`, `visual_note`, `sensor_reference`, `synthetic_changed`, `unknown`
- `displacement_mm`: 有可靠外部标定时填写数值；没有可靠标定时保持 `null`
- `vibration_label`: `unknown`, `stable`, `abnormal`
- `scene_type`: `bridge`, `road`, `building`, `guardrail`, `parked_vehicle`, `open_area`, `unknown`

第一阶段建议：

- 天气先用 `clear` 和 `precipitation_or_clutter`。
- 桥梁形变先用 `normal/deformation_anomaly`。不确定时写 `unknown`，不要强行标成异常。
- 不确定就写 `unknown`，不要强行标注。

## 5. 天气数据采集

晴天示例：

```powershell
cd D:\isac\recognition
$env:OPENISAC_ROOT='D:\isac\OpenISAC'
python tools\record_sensing_dataset.py `
  --output-dir datasets\weather_bridge_real\sessions\weather_clear_siteA_20260609_001 `
  --weather-label clear `
  --weather-source manual `
  --bridge-present false `
  --scene-type open_area `
  --site siteA `
  --distance-m 30 `
  --view-angle front `
  --antenna-note "fixed roadside observation" `
  --operator-note "clear sky, no visible rain or fog" `
  --mode mono `
  --sensing-port 8888 `
  --control-port 9999 `
  --max-frames 512
```

降雨/杂波示例：

```powershell
python tools\record_sensing_dataset.py `
  --output-dir datasets\weather_bridge_real\sessions\weather_precipitation_siteA_20260609_001 `
  --weather-label precipitation_or_clutter `
  --weather-source manual `
  --bridge-present false `
  --scene-type road `
  --site siteA `
  --distance-m 30 `
  --view-angle front `
  --operator-note "visible rain-like clutter; confirm by video note if available" `
  --max-frames 512
```

天气采集建议：

- 每类天气至少 5 个 session 起步。
- 每个 session 建议 512 到 2000 帧。
- 天气变化明显时不要混在同一个 session 里。
- 尽量记录人工观察、天气 API 或现场气象站来源。

## 6. 桥梁形变数据采集

桥梁基线稳定样本：

```powershell
python tools\record_sensing_dataset.py `
  --output-dir datasets\weather_bridge_real\sessions\bridge_normal_siteA_front_20260609_001 `
  --weather-label clear `
  --weather-source manual `
  --bridge-present true `
  --bridge-deformation-label normal `
  --deformation-reference baseline `
  --displacement-mm 0 `
  --vibration-label stable `
  --scene-type bridge `
  --site siteA `
  --distance-m 50 `
  --view-angle front `
  --antenna-note "tripod, antenna points to bridge span" `
  --operator-note "bridge span visible; no large moving vehicle blocking target" `
  --max-frames 512
```

桥梁异常/变化样本：

```powershell
python tools\record_sensing_dataset.py `
  --output-dir datasets\weather_bridge_real\sessions\bridge_anomaly_siteA_front_20260609_001 `
  --weather-label clear `
  --weather-source manual `
  --bridge-present true `
  --bridge-deformation-label deformation_anomaly `
  --deformation-reference visual_note `
  --vibration-label abnormal `
  --scene-type bridge `
  --site siteA `
  --distance-m 50 `
  --view-angle front `
  --operator-note "abnormal vibration or deformation reference must be explained here" `
  --max-frames 512
```

桥梁形变采集建议：

- `normal` 样本至少 5 个 session 起步，用作同一站点、同一角度下的稳定基线。
- `deformation_anomaly` 样本必须有来源说明，例如外部位移传感器、人工制造轻微结构变化、振动激励实验或仿真注入；没有来源时不要标成异常。
- 同一桥梁建议采不同角度和距离，但要分别保存为不同 session。
- 当前阶段不要声称毫米级位移测量能力，除非已经完成外部标定和误差验证。

## 7. 采集后立即校验

单个 session 校验：

```powershell
python tools\validate_dataset.py `
  --session-dir datasets\weather_bridge_real\sessions\weather_clear_siteA_20260609_001 `
  --output reports\weather_clear_siteA_validation.md
```

整个数据集校验：

```powershell
python tools\validate_dataset.py `
  --dataset-dir datasets\weather_bridge_real `
  --output reports\real_dataset_validation.md
```

若出现 `FAIL`，优先修复：

- 缺少 `labels.json`
- 缺少 `manifest.jsonl`
- `frame_path` 指向的 `.npz` 文件不存在
- 标签值不在允许范围内
- `.npz` 中缺少 `matrix/frame_id/channel_id`

## 8. 标签统计与均衡检查

数据集结构校验通过后，立即生成标签统计报告：

```powershell
python tools\summarize_dataset_labels.py `
  --dataset-dir datasets\weather_bridge_real `
  --output reports\real_label_summary.md
```

检查天气任务是否至少具备两个有效类别：

```powershell
python tools\check_label_balance.py `
  --dataset-dir datasets\weather_bridge_real `
  --task weather `
  --min-classes 2 `
  --min-sessions-per-class 3 `
  --min-frames-per-class 512 `
  --output reports\real_weather_label_balance.md
```

检查桥梁形变任务类别是否够用：

```powershell
python tools\check_label_balance.py `
  --dataset-dir datasets\weather_bridge_real `
  --task bridge `
  --min-classes 2 `
  --min-sessions-per-class 3 `
  --min-frames-per-class 512 `
  --output reports\real_bridge_deformation_label_balance.md
```

如果检查失败，不要急着训练模型。优先补采缺少的类别，例如：

- 天气只有 `clear`，缺少 `precipitation_or_clutter`。
- 桥梁只有 `normal`，缺少 `deformation_anomaly` 或其他有效形变状态标签。
- 某个类别只有一个 session，容易造成偶然性过强。

## 9. 采集后进入训练闭环

校验和标签均衡检查通过后，建议直接运行实验闭环脚本：

```powershell
python tools\run_experiment_pipeline.py `
  --dataset-dir datasets\weather_bridge_real `
  --task weather `
  --experiment-name local_weather_rf_v1 `
  --model random_forest `
  --overwrite

python tools\run_experiment_pipeline.py `
  --dataset-dir datasets\weather_bridge_real `
  --task bridge `
  --experiment-name local_bridge_deformation_rf_v1 `
  --model random_forest `
  --overwrite
```

也可以手动分步运行。先导出特征：

```powershell
python tools\export_features.py `
  --dataset-dir datasets\weather_bridge_real `
  --output reports\real_features.csv
```

训练模型：

```powershell
python tools\train_classical_model.py `
  --features reports\real_features.csv `
  --task weather `
  --model random_forest `
  --output models\artifacts\weather_rf_real.joblib `
  --report reports\weather_rf_real_train_report.md

python tools\train_classical_model.py `
  --features reports\real_features.csv `
  --task bridge `
  --model random_forest `
  --output models\artifacts\bridge_deformation_rf_real.joblib `
  --report reports\bridge_deformation_rf_real_train_report.md
```

对比 baseline 和模型：

```powershell
python tools\compare_baseline_model.py `
  --task weather `
  --features reports\real_features.csv `
  --model models\artifacts\weather_rf_real.joblib `
  --output reports\weather_real_baseline_vs_rf.md

python tools\compare_baseline_model.py `
  --task bridge `
  --features reports\real_features.csv `
  --model models\artifacts\bridge_deformation_rf_real.joblib `
  --output reports\bridge_deformation_real_baseline_vs_rf.md
```

## 10. 最低可汇报数据量建议

工程验收起步：

- 天气：`clear` 与 `precipitation_or_clutter` 各 3 个 session。
- 桥梁形变：`normal` 3 个 session，`deformation_anomaly` 3 个 session。

论文或项目申报起步：

- 天气：每类至少 5 到 10 个 session。
- 桥梁形变：`normal` 至少 10 个 session，`deformation_anomaly` 至少 10 个 session，并尽量覆盖不同振动/形变来源。
- 至少保留一个 site 或一天数据作为独立测试集，不参与训练。

当前没有达到这些数量时，可以汇报“工程链路已打通”，但不要汇报真实性能结论。
