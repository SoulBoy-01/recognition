# 无硬件阶段完成度清单

## 1. 当前目标

本清单用于判断识别分支是否已经推进到“没有真实硬件和真实 ISAC 数据就无法继续实质验证”的阶段。

当前离线阶段应完成：

- 数据 schema 固化。
- 合成数据工程链路验证。
- 外部公开数据轻量适配验证。
- 实验闭环脚本。
- 真实数据采集协议。
- 标签统计与标签均衡检查。

## 2. 已具备的离线能力

```text
数据入口
  ├─ 本地真实采集 session schema
  ├─ synthetic dataset
  ├─ generic external matrix adapter
  ├─ CARRADA small-sample adapter
  └─ K-Radar RAED tensor adapter

数据质量检查
  ├─ validate_dataset.py
  ├─ summarize_dataset_labels.py
  └─ check_label_balance.py

实验闭环
  ├─ export_features.py
  ├─ train_classical_model.py
  ├─ evaluate_model.py
  ├─ compare_baseline_model.py
  └─ run_experiment_pipeline.py
```

## 3. 硬件回来后的第一天流程

1. 启动识别 sidecar 自检：

```powershell
cd D:\isac\recognition
python tools\self_check.py
```

2. 采集少量试运行 session：

```powershell
python tools\record_sensing_dataset.py `
  --output-dir datasets\weather_bridge_real\sessions\weather_clear_siteA_trial_001 `
  --weather-label clear `
  --weather-source manual `
  --bridge-present false `
  --scene-type open_area `
  --site siteA `
  --max-frames 128
```

3. 校验和统计：

```powershell
python tools\validate_dataset.py `
  --dataset-dir datasets\weather_bridge_real `
  --output reports\real_dataset_validation.md

python tools\summarize_dataset_labels.py `
  --dataset-dir datasets\weather_bridge_real `
  --output reports\real_label_summary.md
```

4. 数据够两类后，跑实验闭环：

```powershell
python tools\run_experiment_pipeline.py `
  --dataset-dir datasets\weather_bridge_real `
  --task weather `
  --experiment-name local_weather_rf_v1 `
  --overwrite
```

## 4. 仍然必须依赖硬件的数据

以下内容无法用当前离线工作真正替代：

- 本地 ISAC 链路下的真实 sensing matrix。
- 不同天气条件下的实际散射/杂波分布。
- 同一桥梁在稳定基线、疑似形变和异常振动状态下的真实 sensing 特征差异。
- 当前设备参数、天线朝向、部署距离对特征分布的影响。
- 真实视频/现场记录对天气和桥梁标签的校准。

因此，在没有硬件前，不能给出真实准确率、泛化性能或最终验收指标。

## 5. 是否达到无硬件阻塞阶段

如果以下命令全部通过，说明离线阶段已经基本完成：

```powershell
python -m unittest discover -s tests
python tools\self_check.py
python -m compileall openisac_recognition tools
python tools\run_experiment_pipeline.py `
  --dataset-dir datasets\weather_bridge_synthetic `
  --task bridge `
  --experiment-name synthetic_bridge_rf `
  --overwrite
```

后续真正有科研价值的改进将依赖真实数据，包括标签覆盖、特征分布、误报样本和跨场景测试集。
