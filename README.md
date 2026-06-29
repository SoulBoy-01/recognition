# ISAC Weather Recognition Sidecar

本目录是 ISAC/OpenISAC 感知输出的天气识别旁路模块。它不修改 OpenISAC 的实时通信与感知主链路，而是监听已有 sensing UDP 数据流，解析 sensing frame，提取 Range-Doppler/统计特征，并为天气环境识别提供数据采集、特征导出、基线分析和传统机器学习模型接入能力。

当前分支为 `weather_recognition`，只聚焦天气识别。桥梁形变识别应放在独立分支中推进，`isac_agent` 学术创新方向也不接入本分支的工程链路。

## 1. 两台主机分工

本地 Windows 开发主机：

```text
D:\isac\worktrees\weather
```

负责代码修改、文档维护、测试、Git 提交和报告整理。

Ubuntu 24.04 USRP 主机：

```text
/home/user/OpenISAC
/home/user/recognition
```

负责运行 OpenISAC、连接 USRP、输出 sensing UDP、运行识别 sidecar、采集真实数据和导出特征。远端运行前必须设置：

```bash
export OPENISAC_ROOT=/home/user/OpenISAC
```

如果远端 `/home/user/recognition` 是从 Windows worktree 直接拷贝过去的，`.git` 可能不可用。远端只作为硬件运行与数据采集环境，正式代码修改和 Git 管理仍在本地 Windows worktree 完成。

## 2. 当前阶段目标

当前目标不是证明天气识别准确率，而是打通真实硬件数据闭环：

```text
OpenISAC sensing UDP
  -> recognition 接收与协议解析
  -> frame 保存为数据集
  -> labels.json 记录天气与环境元数据
  -> validate_dataset 校验
  -> export_features 导出 features.csv
  -> analyze_weather_feature_baseline 做特征基线分析
  -> 后续训练 classical model
```

第一阶段建议只做：

```text
clear / precipitation_or_clutter / unknown
```

不要直接从少量 office clear 数据训练并宣称天气识别精度。

## 3. 快速自检

Windows 本地开发环境：

```powershell
cd D:\isac\worktrees\weather
$env:OPENISAC_ROOT='D:\isac\OpenISAC'
python tools\self_check.py
```

Ubuntu USRP 主机：

```bash
cd /home/user/recognition
source .venv/bin/activate
export OPENISAC_ROOT=/home/user/OpenISAC
python tools/self_check.py
```

自检只证明协议解析、特征提取、基础输出和数据录制代码可运行，不证明 USRP 已经输出真实 sensing UDP，也不证明天气分类准确。

## 4. 远端 smoke test

确认 OpenISAC 已经运行并输出 sensing UDP 后，在 USRP 主机执行：

```bash
cd /home/user/recognition
source .venv/bin/activate
export OPENISAC_ROOT=/home/user/OpenISAC
mkdir -p reports

python tools/run_recognition_service.py \
  --config configs/weather.yaml \
  --mode mono \
  --sensing-port 8888 \
  --control-port 9999 \
  --max-frames 10 \
  --output-json reports/weather_latest.json \
  --output-jsonl reports/weather_smoke.jsonl \
  --print-every 1
```

成功标准：

```bash
test -f reports/weather_latest.json && echo latest_exists
test -f reports/weather_smoke.jsonl && echo jsonl_exists
wc -l reports/weather_smoke.jsonl
```

## 5. 录制一个室内 office clear 基线

当前办公室晴天数据应定位为 `indoor_office_clear_baseline`，它只能说明工程链路可用，不能代表标准室外晴天样本。

```bash
python tools/record_sensing_dataset.py \
  --config configs/weather.yaml \
  --output-dir datasets/weather_real/sessions/weather_clear_indoor_office_siteA_001 \
  --weather-label clear \
  --weather-source manual \
  --bridge-present unknown \
  --scene-type office \
  --environment-type indoor \
  --room-type office \
  --weather-exposure indoor_only \
  --computer-density high \
  --people-motion unknown \
  --site siteA \
  --operator-note "Office indoor clear baseline; many computers and monitors; signal path does not directly pass through outdoor weather." \
  --mode mono \
  --sensing-port 8888 \
  --control-port 9999 \
  --max-frames 512
```

## 6. 校验、导出和基线分析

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

## 7. 关键文档

- `docs/weather_usrp_agent_handoff_zh.md`：给远端 Ubuntu agent 的逐步执行手册。
- `docs/weather_recognition_collection_plan_zh.md`：天气数据采集与阶段路线。
- `docs/weather_dataset_metadata_schema_zh.md`：天气数据集元数据字段和取值规范。
- `docs/dataset_schema_zh.md`：数据集目录、labels、manifest、features 结构说明。

## 8. 当前代码能力

- 支持从 OpenISAC sensing UDP 接收真实 frame。
- 支持天气数据 session 录制。
- 支持天气/环境元数据写入 `labels.json`。
- 支持数据集结构校验。
- 支持导出带元数据的 `features.csv`。
- 支持按 session、天气标签、环境类型和天气暴露方式做特征基线统计。
- 支持传统机器学习模型 artifact 的离线预测和实时服务接入。

当前 `heuristic_baseline` 只是工程基线，不是可靠天气模型。后续应在真实 `outdoor_clear` 与 `outdoor_precipitation_or_clutter` 数据积累后，再训练 logistic regression、random forest 或 SVM。
