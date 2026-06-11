# ISAC 天气/桥梁识别传统模型推理接入说明

## 1. 本次接入解决什么问题

识别分支原来只有启发式 baseline：`WeatherRecognizer` 和 `BridgeRecognizer`
根据人工阈值直接输出天气或桥梁样静态结构判断。这种方式适合早期跑通流程，
但后续真实数据回来后，需要能把训练好的模型接入实时识别服务。

本次新增的模型推理层解决的是：

```text
features.csv / 实时 sensing features
        -> 已训练 joblib 模型
        -> 统一 TaskPrediction 输出
        -> JSON / JSONL / 实时服务结果
```

因此，识别服务现在有两种运行方式：

- `heuristic_baseline`：默认模式，不依赖训练数据和模型文件。
- `classical:<model_name>`：加载 `train_classical_model.py` 生成的 `.joblib` 模型。

## 2. 模型产物格式

`tools\train_classical_model.py` 保存的 `.joblib` 文件是一个字典，关键字段包括：

```text
task          weather 或 bridge
model         random_forest / svm / logistic_regression
feature_names 训练时使用的特征顺序
labels        标签列表
estimator     scikit-learn 模型对象
```

推理时会严格按照 `feature_names` 的顺序组装特征向量。若某个特征缺失，
当前实现会用 `0.0` 填充，并在输出 `details.missing_features` 中记录。

## 3. 输出字段变化

`TaskPrediction` 新增 `model_type` 字段，用于区分结果来源：

```json
{
  "task": "weather",
  "label": "clear",
  "confidence": 0.72,
  "model_type": "heuristic_baseline",
  "details": {}
}
```

传统模型接入后：

```json
{
  "task": "bridge",
  "label": "bridge_like_static_structure",
  "confidence": 0.91,
  "model_type": "classical:random_forest",
  "details": {
    "raw_model_label": "bridge_present",
    "feature_names": ["low_doppler_energy_fraction", "target_cluster_count"],
    "missing_features": [],
    "artifact_path": "models\\artifacts\\bridge_rf.joblib"
  }
}
```

桥梁模型的训练标签会映射为服务层业务标签：

- `bridge_present` -> `bridge_like_static_structure`
- `bridge_absent` -> `no_bridge_evidence`

天气模型标签暂时保持模型原始输出，例如 `clear`、
`precipitation_or_clutter`、`fog` 等。

## 4. 离线预测

离线预测用于在没有硬件时验证模型能否被正确加载和调用：

```powershell
cd D:\isac\recognition
python tools\predict_with_model.py `
  --features reports\synthetic_features.csv `
  --model models\artifacts\weather_rf.joblib `
  --output reports\weather_rf_predictions.jsonl
```

输出文件是 JSONL，每行对应一个 frame 或一个样本：

```json
{"frame_id":1,"prediction":{"task":"weather","label":"clear","confidence":0.83,"model_type":"classical:random_forest"}}
```

## 5. 实时服务接入

默认实时服务仍然使用启发式 baseline：

```powershell
python tools\run_recognition_service.py `
  --mode mono `
  --sensing-port 8888 `
  --control-port 9999 `
  --output-json reports\recognition_latest.json
```

如果要使用训练模型：

```powershell
python tools\run_recognition_service.py `
  --mode mono `
  --sensing-port 8888 `
  --control-port 9999 `
  --weather-model models\artifacts\weather_rf.joblib `
  --bridge-model models\artifacts\bridge_rf.joblib `
  --output-json reports\recognition_latest.json
```

也可以写入 YAML 配置：

```yaml
weather:
  enabled: true
  model_type: classical
  artifact: "models/artifacts/weather_rf.joblib"

bridge:
  enabled: true
  model_type: classical
  artifact: "models/artifacts/bridge_rf.joblib"
```

## 6. baseline 与模型对比评估

训练模型接入后，建议不要只看单个模型的评估结果，而是固定同一份
`features.csv`，同时评估启发式 baseline 和 classical 模型：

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

报告会输出：

- 启发式 baseline 的 accuracy、macro precision、macro recall、macro F1。
- classical 模型的同类指标。
- 每类 precision、recall、F1、support。
- 混淆矩阵。
- 合成数据限制说明。

这一步用于形成后续论文或项目汇报中的对照实验结构：

```text
heuristic baseline
    vs
classical machine learning model
    vs
future deep / temporal model
```

## 7. 重要限制

当前模型推理层已经具备工程替换能力，但不要把合成数据模型的结果写成真实效果：

- 合成数据只用于验证代码链路。
- 合成数据训练出的模型不代表真实天气或桥梁识别准确率。
- 真正可汇报的准确率必须来自真实采集、人工标注、独立测试集和跨场景评估。
- 当前传统模型只使用统计特征，还不是 RD 图像级深度模型。

这一步的价值是：先把“规则 baseline -> 训练模型 -> 实时服务替换”的工程闭环打通。
