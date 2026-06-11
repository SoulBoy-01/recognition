# ISAC 识别实验闭环脚本使用说明

## 1. 作用

`tools\run_experiment_pipeline.py` 用于把当前识别工程里的离散步骤串成一条可复现实验流程：

```text
validate_dataset
  -> export_features
  -> train_classical_model
  -> evaluate_model
  -> compare_baseline_model
  -> summary.md
```

它适合用于：

- 合成数据工程链路验证。
- CARRADA / K-Radar 等外部数据适配后的 smoke test。
- 未来真实 ISAC 采集数据的训练、评估和汇报。

## 2. 基本命令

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

## 3. 参数说明

| 参数 | 作用 |
| --- | --- |
| `--dataset-dir` | 数据集根目录，内部应包含 `sessions/` |
| `--task` | `weather` 或 `bridge` |
| `--experiment-name` | 实验输出目录名称 |
| `--output-root` | 实验报告根目录，默认 `reports/experiments` |
| `--model` | `random_forest`、`svm` 或 `logistic_regression` |
| `--config` | 可选识别配置文件 |
| `--test-size` | 训练/测试切分比例 |
| `--seed` | 随机种子 |
| `--overwrite` | 若输出目录已存在，则覆盖 |
| `--strict-training` | 标签不足时直接失败；默认会跳过训练并写入 summary |

## 4. 外部数据集场景

CARRADA 目前没有天气/桥梁有效标签，K-Radar 小样例通常也只有单一天气标签。因此对这些外部样例运行实验闭环时，脚本可能输出：

```text
实验状态: skipped_training
```

这不是错误。它表示：

- 数据校验已完成。
- 特征导出已完成。
- 但该任务没有足够类别用于训练。

例如：

```powershell
python tools\run_experiment_pipeline.py `
  --dataset-dir datasets\external\k_radar\converted `
  --task weather `
  --experiment-name k_radar_weather_smoke `
  --model random_forest `
  --overwrite
```

这种输出适合作为“外部数据已接入工程链路”的证据，但不能作为真实识别准确率。

## 5. 真实数据使用建议

当硬件恢复后，建议每次采集后都运行：

```powershell
python tools\run_experiment_pipeline.py `
  --dataset-dir datasets\weather_bridge `
  --task weather `
  --experiment-name local_weather_rf_v1 `
  --model random_forest `
  --overwrite
```

然后对 `bridge` 再运行一次：

```powershell
python tools\run_experiment_pipeline.py `
  --dataset-dir datasets\weather_bridge `
  --task bridge `
  --experiment-name local_bridge_rf_v1 `
  --model random_forest `
  --overwrite
```

真实论文或公司验收中，应优先引用本地 ISAC 数据实验的 `summary.md`、`eval_report.md` 和 `baseline_vs_model.md`。
