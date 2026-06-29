# ISAC 天气识别采集与建模路线

本文档定义 `weather_recognition` 分支的执行路线。当前路线以工程落地为优先，不把 Agent 学术方向接入天气识别功能，也不与桥梁形变识别耦合。

## 1. 总体目标

基于 OpenISAC/ISAC 的实时 OFDM sensing 输出，建立一条可复现的天气环境识别闭环：

```text
真实 sensing frame 采集
  -> 天气与环境元数据标注
  -> 数据集校验
  -> 特征导出
  -> 特征基线分析
  -> classical model 训练
  -> 独立 session 测试
  -> 可选实时接入
```

第一阶段目标不是完整天气多分类，而是验证：

```text
clear / precipitation_or_clutter / unknown
```

在 OpenISAC sensing 特征中是否存在稳定、可解释、可复现的差异。

## 2. 阶段 0：链路验证

目标：

```text
确认 OpenISAC sensing UDP 可以被 recognition 接收、解析、保存并导出 features.csv。
```

验收标准：

```text
self_check 通过
run_recognition_service 收到至少 10 帧
生成 weather_latest.json
生成 weather_smoke.jsonl
record_sensing_dataset 保存一个短 session
validate_dataset 通过
export_features 生成 CSV
```

当前已经完成过一次 office clear 链路验证：

```text
session: weather_clear_siteA_001
weather_label: clear
weather_source: manual
frames: 64
```

但该数据应重新整理/命名为：

```text
indoor_office_clear_baseline
```

它不代表标准室外晴天样本。

## 3. 阶段 1：室内 office clear 基线复采

目的：

```text
评估同一室内办公环境下，系统特征的自然波动范围。
```

建议 session：

```text
weather_clear_indoor_office_siteA_001
weather_clear_indoor_office_siteA_002
weather_clear_indoor_office_siteA_003
```

每个 session 建议：

```text
512 frames 起步
固定 Tx/Rx 位置
记录人员运动情况
记录电脑/显示器密度
记录天线高度和朝向
```

用途：

1. 验证数据采集重复性。
2. 评估室内多径、人员走动和设备反射带来的特征波动。
3. 为后续室外数据做对照。

限制：

```text
不能作为 outdoor clear 主训练数据。
不能单独用于训练天气分类模型。
```

## 4. 阶段 2：室外 clear 基线

目的：

```text
建立真正用于天气识别的 outdoor clear baseline。
```

建议 session：

```text
weather_clear_outdoor_siteA_001
weather_clear_outdoor_siteA_002
weather_clear_outdoor_siteB_001
```

采集要求：

```text
environment_type: outdoor
weather_exposure: direct_outdoor
weather_label: clear
weather_source: manual 或 weather_api
people_motion: none 或 occasional
computer_density: low
```

尽量固定：

```text
Tx/Rx 距离
天线高度
天线方向
采集时间长度
OpenISAC 参数
```

## 5. 阶段 3：室外降雨/杂波数据

目的：

```text
采集 precipitation_or_clutter，与 outdoor clear 做对照。
```

优先级：

```text
真实降雨 > 湿地面/雨后环境 > 人工喷雾/水滴扰动 > 其他低速杂波扰动
```

真实天气：

```yaml
weather_label: precipitation_or_clutter
weather_source: real_weather
environment_type: outdoor
weather_exposure: direct_outdoor
```

人工模拟：

```yaml
weather_label: precipitation_or_clutter
weather_source: manual_simulated
environment_type: outdoor
weather_exposure: direct_outdoor
```

不要把人工喷雾、湿地面或雨伞扰动标成真实 `light_rain` 或 `heavy_rain`。

## 6. 阶段 4：特征基线分析

每次采集后固定执行：

```bash
python tools/validate_dataset.py \
  --dataset-dir datasets/weather_real \
  --output reports/weather_real_validation.md

python tools/export_features.py \
  --dataset-dir datasets/weather_real \
  --output reports/weather_real_features.csv

python tools/analyze_weather_feature_baseline.py \
  --features reports/weather_real_features.csv \
  --group-by session,weather_label,environment_type,weather_exposure \
  --output-md reports/weather_feature_baseline_summary.md \
  --output-csv reports/weather_feature_baseline_summary.csv
```

重点观察特征：

```text
mean_power_db
noise_floor_db
dynamic_range_db
rd_entropy
cfar_density
low_doppler_energy_fraction
micro_doppler_energy
mean_power_db_rolling_std
```

进入模型训练前，应优先判断：

```text
类间差异是否大于类内波动
outdoor_clear 和 outdoor_precipitation_or_clutter 是否可分
indoor/offline 环境差异是否比天气差异更强
```

如果模型更容易区分 indoor/outdoor，而不是 clear/precipitation，说明采集设计需要调整。

## 7. 阶段 5：classical model baseline

满足以下条件后再训练：

```text
至少 2 类天气标签
每类至少 3 个 session
每类至少 512 frames
训练/测试按 session 切分
至少保留一个 site 或 date 作为独立测试
```

优先模型：

```text
logistic_regression
random_forest
svm
```

暂时不建议深度学习。当前数据量和任务定义还不足以支撑深度模型，过早引入会掩盖数据采集问题。

训练示例：

```bash
python tools/train_classical_model.py \
  --features reports/weather_real_features.csv \
  --task weather \
  --model random_forest \
  --output models/artifacts/weather_rf_real.joblib \
  --report reports/weather_rf_real_train_report.md
```

## 8. 阶段 6：独立测试和实时接入

评估原则：

```text
不要使用 frame-level random split 作为主要结果。
同一 session 内连续帧高度相关，随机切分会造成数据泄漏。
```

推荐评估：

```text
train on siteA, test on siteB
train on day1, test on day2
train on outdoor sessions only, test on held-out outdoor sessions
```

模型接入示例：

```bash
python tools/run_recognition_service.py \
  --config configs/weather.yaml \
  --mode mono \
  --sensing-port 8888 \
  --control-port 9999 \
  --weather-model models/artifacts/weather_rf_real.joblib \
  --output-json reports/weather_latest.json
```

## 9. 汇报时的正确表述

当前阶段可以说：

```text
已完成基于 ISAC/OpenISAC sensing UDP 的天气识别工程闭环，包括真实 frame 接收、session 录制、数据集校验、特征导出和特征基线分析。
```

不要说：

```text
已经实现可靠天气识别。
已经验证天气分类准确率。
办公室晴天数据证明系统能识别晴天。
```

更准确的项目表述：

```text
本分支面向 ISAC sensing 的天气传播环境识别，当前以 clear / precipitation_or_clutter 二分类为切入点，通过真实 sensing 数据采集、环境元数据标注和可解释特征基线分析，为后续传统机器学习模型和实时部署建立可复现的数据闭环。
```
