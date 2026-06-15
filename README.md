# ISAC Recognition Sidecar

This directory contains a sidecar recognition layer for ISAC sensing output.
It does not modify the real-time C++ transmitter or receiver path.

The sidecar listens to the existing sensing UDP stream, decodes the same packet
format used by the OpenISAC viewers, extracts frame-level features, and runs
baseline recognizers for:

- weather state recognition
- bridge deformation / vibration anomaly sensing

## OpenISAC Root

If this directory is next to the original OpenISAC repository, set:

```powershell
$env:OPENISAC_ROOT='D:\isac\OpenISAC'
```

The sidecar also auto-detects the common layout:

```text
D:\isac\OpenISAC
D:\isac\recognition
```

## Quick Self Check

From this recognition directory:

```powershell
cd D:\isac\recognition
python tools\self_check.py
```

The self check builds synthetic OpenISAC sensing packets, decodes them through
the sidecar protocol adapter, runs both recognizers, and writes temporary JSON
and dataset artifacts.

## Live Sidecar

```powershell
cd D:\isac\recognition
$env:OPENISAC_ROOT='D:\isac\OpenISAC'
python tools\run_recognition_service.py `
  --mode mono `
  --sensing-port 8888 `
  --control-port 9999 `
  --output-json reports\recognition_latest.json
```

The default implementation is intentionally conservative: it uses deterministic
features and simple heuristics so it can run without training data. Once real
weather and bridge-deformation datasets are recorded, the same feature
interface can be backed by trained classical or deep models.

## Classical Model Inference

默认实时服务使用启发式 baseline。天气输出中的 `model_type` 为
`heuristic_baseline`，桥梁形变输出中的 `model_type` 为
`heuristic_deformation_baseline`。当你已经训练出 `.joblib` 模型后，可以在
不改源码的情况下切换到传统机器学习模型。

离线预测 `features.csv`：

```powershell
cd D:\isac\recognition
python tools\predict_with_model.py `
  --features reports\synthetic_features.csv `
  --model models\artifacts\weather_rf.joblib `
  --output reports\weather_rf_predictions.jsonl
```

对比启发式 baseline 和训练模型：

```powershell
cd D:\isac\recognition
python tools\compare_baseline_model.py `
  --task weather `
  --features reports\synthetic_features.csv `
  --model models\artifacts\weather_rf.joblib `
  --output reports\weather_baseline_vs_rf.md

python tools\compare_baseline_model.py `
  --task bridge `
  --features reports\synthetic_features.csv `
  --model models\artifacts\bridge_rf.joblib `
  --output reports\bridge_baseline_vs_rf.md
```

## Experiment Pipeline

可以用一条命令完成数据校验、特征导出、传统模型训练、评估、baseline 对比和
summary 汇总：

```powershell
cd D:\isac\recognition

python tools\run_experiment_pipeline.py `
  --dataset-dir datasets\weather_bridge_synthetic `
  --task bridge `
  --experiment-name synthetic_bridge_rf `
  --model random_forest `
  --output-root reports\experiments `
  --overwrite
```

输出目录：

```text
reports/experiments/synthetic_bridge_rf/
  validation.md
  features.csv
  model.joblib
  train_report.md
  eval_report.md
  baseline_vs_model.md
  summary.md
```

详细说明见 `docs\experiment_pipeline_usage_zh.md`。

实时服务加载模型：

```powershell
cd D:\isac\recognition
$env:OPENISAC_ROOT='D:\isac\OpenISAC'
python tools\run_recognition_service.py `
  --mode mono `
  --sensing-port 8888 `
  --control-port 9999 `
  --weather-model models\artifacts\weather_rf.joblib `
  --bridge-model models\artifacts\bridge_rf.joblib `
  --output-json reports\recognition_latest.json
```

也可以在 `configs\recognition_default.yaml` 中为 `weather` 或 `bridge`
设置 `model_type: classical` 和 `artifact: "<模型路径>"`。注意：当前仓库里的
合成数据和基于合成数据训练出的模型只用于验证工程链路，不能作为真实准确率。

## Record A Labeled Session

```powershell
cd D:\isac\recognition
$env:OPENISAC_ROOT='D:\isac\OpenISAC'
python tools\record_sensing_dataset.py `
  --output-dir datasets\weather_bridge\sessions\bridge_normal_siteA_001 `
  --weather-label clear `
  --weather-source manual `
  --bridge-present true `
  --bridge-deformation-label normal `
  --deformation-reference baseline `
  --vibration-label stable `
  --scene-type bridge `
  --site siteA `
  --max-frames 256
```

## Export Features

Export one session:

```powershell
cd D:\isac\recognition
python tools\export_features.py `
  --session-dir datasets\weather_bridge\sessions\weather_clear_siteA_001 `
  --output reports\features.csv
```

Export all sessions under a dataset root:

```powershell
python tools\export_features.py `
  --dataset-dir datasets\weather_bridge `
  --output reports\features.csv
```

See `docs/dataset_schema_zh.md` for the recommended dataset format.

## Validate A Dataset

采集后建议立即校验 session 或整个数据集：

```powershell
cd D:\isac\recognition
python tools\validate_dataset.py `
  --dataset-dir datasets\weather_bridge_synthetic `
  --output reports\synthetic_dataset_validation.md
```

真实数据采集前请先阅读：

- `docs\real_data_collection_guide_zh.md`
- `configs\labels_template.json`

采集或生成数据后，可以统计标签分布并检查训练条件：

```powershell
python tools\summarize_dataset_labels.py `
  --dataset-dir datasets\weather_bridge_synthetic `
  --output reports\synthetic_label_summary.md

python tools\check_label_balance.py `
  --dataset-dir datasets\weather_bridge_synthetic `
  --task bridge `
  --min-classes 2 `
  --min-sessions-per-class 1 `
  --min-frames-per-class 32 `
  --output reports\synthetic_bridge_label_balance.md
```

无硬件阶段的完成度判断见 `docs\no_hardware_readiness_checklist_zh.md`。

## Public Dataset Pre-study

公开数据集可以用于方法预研和文献支撑，但不能替代本地 ISAC 真实采集数据。

请先阅读：

- `docs\public_dataset_survey_zh.md`
- `docs\external_dataset_adapter_design_zh.md`
- `docs\external_matrix_adapter_usage_zh.md`
- `datasets\external\README.md`

当前建议优先级：

1. `K-Radar`：天气/恶劣天气 4D radar 预研。
2. `CARRADA`：Range-Doppler / Range-Angle-Doppler 适配试点。
3. `RADIATE`：恶劣天气 radar perception 背景。
4. `GLH-Bridge`：桥梁检测背景，不直接进入当前 radar pipeline。

CARRADA 小样本适配命令：

```powershell
python tools\external_adapters\convert_carrada_sample.py `
  --carrada-root datasets\external\carrada\raw_sample `
  --matrix-dir datasets\external\carrada\raw_sample\range_doppler_numpy `
  --output-dir datasets\external\carrada\converted `
  --session-name carrada_rd_sample_001 `
  --view range_doppler `
  --max-frames 2 `
  --overwrite
```

K-Radar 小样本适配命令：

```powershell
python tools\external_adapters\convert_k_radar_sample.py `
  --k-radar-root datasets\external\k_radar\raw_sample `
  --matrix-dir datasets\external\k_radar\raw_sample\radar_tensor `
  --output-dir datasets\external\k_radar\converted `
  --session-name k_radar_fog_sample_001 `
  --view range_doppler `
  --weather-label fog `
  --max-frames 2 `
  --overwrite
```

## Offline Synthetic Pipeline

Synthetic data is only for validating the engineering pipeline. Do not report
synthetic accuracy as real weather or bridge-deformation performance.

```powershell
cd D:\isac\recognition
python -m pip install -r requirements.txt

python tools\generate_synthetic_dataset.py `
  --output-dir datasets\weather_bridge_synthetic `
  --frames-per-session 64 `
  --overwrite

python tools\export_features.py `
  --dataset-dir datasets\weather_bridge_synthetic `
  --output reports\synthetic_features.csv

python tools\train_classical_model.py `
  --features reports\synthetic_features.csv `
  --task weather `
  --model random_forest `
  --output models\artifacts\weather_rf.joblib `
  --report reports\weather_rf_train_report.md

python tools\train_classical_model.py `
  --features reports\synthetic_features.csv `
  --task bridge `
  --model random_forest `
  --output models\artifacts\bridge_rf.joblib `
  --report reports\bridge_rf_train_report.md

python tools\evaluate_model.py `
  --features reports\synthetic_features.csv `
  --model models\artifacts\weather_rf.joblib `
  --output reports\weather_rf_eval.md
```
