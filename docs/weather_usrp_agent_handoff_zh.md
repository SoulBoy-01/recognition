# ISAC 天气识别分支 USRP 主机 Agent 执行手册

本文档给部署在 Ubuntu 24.04 USRP 主机上的 agent 使用。你的任务是运行天气识别分支、采集真实 sensing 数据、导出特征，并把结果反馈给本地开发主机。不要在本分支中加入 `isac_agent`，不要做桥梁形变逻辑，也不要修改 OpenISAC 主链路源码。

## 0. 当前角色边界

你所在主机负责：

```text
运行 OpenISAC
连接 USRP
输出 sensing UDP
运行 /home/user/recognition 天气识别 sidecar
采集 datasets/weather_real
生成 reports
反馈运行日志和问题
```

正式代码修改、Git 提交和分支管理由 Windows 本地开发目录完成：

```text
D:\isac\worktrees\weather
```

远端目录通常是从 Windows worktree 拷贝过来的：

```text
/home/user/recognition
```

如果远端 `.git` 指向 Windows 路径导致 Git 不可用，这是已知情况。远端不要做正式 Git 管理。

## 1. 必须确认的目录

```bash
test -d /home/user/OpenISAC && echo openisac_exists
test -f /home/user/OpenISAC/scripts/sensing_runtime_protocol.py && echo protocol_exists
test -d /home/user/recognition && echo recognition_exists
```

必须看到：

```text
openisac_exists
protocol_exists
recognition_exists
```

如果 `protocol_exists` 不出现，后续 recognition 无法解析 OpenISAC sensing UDP，先停止并反馈路径问题。

## 2. 环境准备

```bash
cd /home/user/recognition
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
export OPENISAC_ROOT=/home/user/OpenISAC
```

验证环境变量：

```bash
test -f "$OPENISAC_ROOT/scripts/sensing_runtime_protocol.py" && echo protocol_ok
```

## 3. 检查本次代码是否包含 models 修复

此前远端出现过：

```text
ModuleNotFoundError: No module named 'openisac_recognition.models'
```

当前代码应包含：

```bash
test -f openisac_recognition/models/__init__.py && echo models_init_ok
test -f openisac_recognition/models/classical.py && echo classical_model_ok
```

如果缺失，说明远端代码不是最新版本。优先让用户重新同步 `D:\isac\worktrees\weather` 到 `/home/user/recognition`，不要只在远端长期手工补丁。

## 4. 本地自检

```bash
cd /home/user/recognition
source .venv/bin/activate
export OPENISAC_ROOT=/home/user/OpenISAC
python tools/self_check.py
```

成功标准：

```text
recognition self-check passed
```

自检通过只说明 recognition 代码链路可运行，不说明 USRP/OpenISAC 正在输出真实数据。

## 5. 启动 OpenISAC sensing UDP

在运行 recognition 之前，必须确认 OpenISAC 端已经启动，并且正在向本机输出 sensing UDP。

默认 recognition 参数：

```text
mode = mono
sensing_port = 8888
control_host = 127.0.0.1
control_port = 9999
```

如果 OpenISAC 实际端口不同，以 OpenISAC 运行参数为准，并同步修改 recognition 命令。

## 6. 天气识别 smoke test

目标：确认 sidecar 能收到真实 OpenISAC sensing frame，并生成 JSON/JSONL 输出。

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

检查输出：

```bash
test -f reports/weather_latest.json && echo latest_exists
test -f reports/weather_smoke.jsonl && echo jsonl_exists
wc -l reports/weather_smoke.jsonl
cat reports/weather_latest.json
```

成功标准：

```text
weather_latest.json 存在
weather_smoke.jsonl 存在
weather_smoke.jsonl 行数 >= 1
```

当前 `heuristic_baseline` 只是启发式工程基线，不代表真实天气识别准确率。

## 7. 如果 smoke test 收不到 frame

不要继续采集数据。按以下顺序排查并反馈：

```text
1. OpenISAC 是否已经运行
2. USRP 是否正常连接
3. OpenISAC 是否真的输出 sensing UDP
4. sensing_port 是否为 8888
5. control_port 是否为 9999
6. mode 是否应为 mono 或 bi
7. recognition 和 OpenISAC 是否在同一主机
8. 防火墙是否阻断 UDP
9. OPENISAC_ROOT 是否正确
```

可辅助查看端口：

```bash
ss -lunp | grep 8888 || true
```

反馈时写清：

```text
self_check 是否通过:
OpenISAC 是否运行:
等待了多少秒:
是否生成 weather_latest.json:
是否生成 weather_smoke.jsonl:
weather_smoke.jsonl 行数:
完整报错:
```

## 8. 采集室内 office clear 基线

只有 smoke test 能收到 frame 后，才能执行采集。当前办公室晴天数据应标为室内链路基线，不是标准室外晴天。

```bash
cd /home/user/recognition
source .venv/bin/activate
export OPENISAC_ROOT=/home/user/OpenISAC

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
  --tx-rx-distance-m 4.5 \
  --antenna-height-m 1.2 \
  --antenna-direction toward_window \
  --window-state closed \
  --operator-note "Office indoor clear baseline; many computers and monitors; signal path does not directly pass through outdoor weather." \
  --mode mono \
  --sensing-port 8888 \
  --control-port 9999 \
  --max-frames 512
```

如果现场距离、高度、朝向不确定，可以把数值参数删掉，或使用 `unknown`。

## 9. 后续室外数据采集建议

真正用于天气识别的关键数据应优先补：

```text
weather_clear_outdoor_siteA_001
weather_clear_outdoor_siteA_002
weather_precipitation_outdoor_siteA_001
weather_precipitation_outdoor_siteA_002
```

室外晴天示例：

```bash
python tools/record_sensing_dataset.py \
  --config configs/weather.yaml \
  --output-dir datasets/weather_real/sessions/weather_clear_outdoor_siteA_001 \
  --weather-label clear \
  --weather-source manual \
  --bridge-present unknown \
  --scene-type open_area \
  --environment-type outdoor \
  --room-type open_area \
  --weather-exposure direct_outdoor \
  --people-motion none \
  --computer-density low \
  --site siteA \
  --tx-rx-distance-m 30 \
  --antenna-height-m 1.2 \
  --antenna-direction fixed_forward \
  --window-state none \
  --operator-note "Outdoor clear baseline; fixed Tx/Rx geometry." \
  --mode mono \
  --sensing-port 8888 \
  --control-port 9999 \
  --max-frames 512
```

室外降雨/杂波示例：

```bash
python tools/record_sensing_dataset.py \
  --config configs/weather.yaml \
  --output-dir datasets/weather_real/sessions/weather_precipitation_outdoor_siteA_001 \
  --weather-label precipitation_or_clutter \
  --weather-source real_weather \
  --bridge-present unknown \
  --scene-type open_area \
  --environment-type outdoor \
  --room-type open_area \
  --weather-exposure direct_outdoor \
  --people-motion none \
  --computer-density low \
  --site siteA \
  --tx-rx-distance-m 30 \
  --antenna-height-m 1.2 \
  --antenna-direction fixed_forward \
  --window-state none \
  --operator-note "Outdoor precipitation or wet clutter condition; fixed Tx/Rx geometry." \
  --mode mono \
  --sensing-port 8888 \
  --control-port 9999 \
  --max-frames 512
```

如果是人工喷雾、湿地面、雨伞扰动等模拟条件，`weather_source` 必须写 `manual_simulated`，不要写 `real_weather`。

## 10. 采集后立即校验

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

如果输出 `FAIL`，不要训练模型，先反馈错误摘要。

## 11. 导出 features.csv

```bash
python tools/export_features.py \
  --dataset-dir datasets/weather_real \
  --output reports/weather_real_features.csv
```

检查：

```bash
test -f reports/weather_real_features.csv && echo features_exists
wc -l reports/weather_real_features.csv
head -n 3 reports/weather_real_features.csv
```

## 12. 天气特征基线分析

```bash
python tools/analyze_weather_feature_baseline.py \
  --features reports/weather_real_features.csv \
  --group-by session,weather_label,environment_type,weather_exposure \
  --output-md reports/weather_feature_baseline_summary.md \
  --output-csv reports/weather_feature_baseline_summary.csv
```

这一步用于比较不同 session/天气/环境下的特征均值、标准差、最小值、最大值。进入模型训练前，优先确认 `outdoor_clear` 与 `outdoor_precipitation_or_clutter` 在多个特征上存在稳定差异。

## 13. 不要做的事

```text
不要把本分支和 isac_agent 耦合。
不要在 weather_recognition 分支做桥梁形变。
不要修改 OpenISAC 主链路源码，除非用户明确要求。
不要把 office clear 当作标准室外 clear。
不要用一个 clear 类训练天气分类模型。
不要报告真实准确率，除非已经有独立测试集。
不要使用 frame-level random split 作为主要实验结论。
不要把人工喷雾或湿地面标成真实 rain。
```

## 14. 远端执行报告模板

请按以下格式反馈给本地开发端：

```text
## weather_recognition USRP 主机执行报告

### 1. 环境
- OS:
- recognition 路径:
- OpenISAC 路径:
- Python 版本:
- OPENISAC_ROOT:
- sensing_runtime_protocol.py 是否存在:

### 2. 依赖与自检
- .venv 是否创建:
- requirements 是否安装:
- self_check 结果:
- 关键输出/报错:

### 3. OpenISAC sensing
- OpenISAC 是否运行:
- USRP 是否连接:
- mode:
- sensing_port:
- control_port:
- 是否确认 sensing UDP 输出:

### 4. smoke test
- 命令:
- 是否收到 frame:
- 处理 frame 数:
- weather_latest.json 是否生成:
- weather_smoke.jsonl 是否生成:
- weather_smoke.jsonl 行数:
- latest.json 中 weather label:
- latest.json 中 model_type:

### 5. 采集 session
- 是否执行 record_sensing_dataset:
- session 路径:
- weather_label:
- weather_source:
- environment_type:
- weather_exposure:
- site:
- 目标 frame 数:
- 实际保存 frame 数:
- labels.json 是否存在:
- manifest.jsonl 是否存在:
- frames/*.npz 数量:

### 6. 校验与导出
- validate_dataset 结果:
- validation report 路径:
- export_features 结果:
- features.csv 路径:
- features.csv 行数:
- analyze_weather_feature_baseline 结果:
- summary.md 路径:

### 7. 需要本地开发端处理的问题
- 问题 1:
- 问题 2:
```
