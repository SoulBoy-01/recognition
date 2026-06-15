# USRP 主机 Agent 交接执行手册

## 0. 给远端 Agent 的硬性说明

你正在连通 USRP 的主机上操作。你的任务不是重新设计系统，也不是改写 OpenISAC 主链路，而是把 `recognition` 识别分支部署到 USRP 主机，验证它能读取 ISAC/OpenISAC 的 sensing UDP 数据流，并在条件允许时完成短帧采集与数据校验。

请严格遵守以下规则：

1. 不要改动 OpenISAC 的 C++ 发射、接收、通信主链路源码，除非用户明确要求。
2. 不要删除已有数据集、模型、报告或 OpenISAC 原始文件。
3. 不要把合成数据或公开外部数据的准确率当作真实识别准确率。
4. 如果端口、模式、路径不确定，先检查本机文件和运行日志；仍不确定时向用户回传问题。
5. 所有操作都应保留可复现命令、输出摘要和失败原因。
6. 文件夹标准名称是 `recognition`，不要写成 `recgnition`。
7. 本次远端 USRP 主机是 Ubuntu 24.04；远端 Agent 应优先执行本文中的 Linux/Ubuntu 命令，Windows 命令只作为用户本机参考。

---

## 1. 你的任务目标

你的最低目标是完成以下闭环：

```text
确认目录结构
  -> 安装 Python 依赖
  -> 设置 OPENISAC_ROOT
  -> 运行 recognition 自检
  -> 验证是否能连接 OpenISAC sensing UDP
  -> 尝试短帧实时识别
  -> 如果有数据流，录制一个短 session
  -> 校验录制数据
  -> 回传执行报告
```

如果硬件或 OpenISAC 数据流暂时不可用，你也要完成到 `self_check.py` 为止，并明确说明卡在“没有 sensing UDP 输入”还是“协议/端口/路径问题”。

---

## 2. 项目关系

本识别分支是一个旁路 sidecar，不替代 OpenISAC 主程序。

关系如下：

```text
OpenISAC 主系统
  -> 输出 sensing UDP 数据
  -> recognition 监听 sensing UDP
  -> 解码帧
  -> 提取特征
  -> 输出天气识别与桥梁形变/振动异常感知结果
```

`recognition` 依赖 OpenISAC 中的：

```text
OpenISAC/scripts/sensing_runtime_protocol.py
```

因此，目标主机上必须能找到这个文件。

---

## 3. 推荐目录结构

优先使用以下结构：

```text
<工作目录>/
  OpenISAC/
    scripts/
      sensing_runtime_protocol.py
  recognition/
    openisac_recognition/
    tools/
    configs/
    requirements.txt
```

Windows 示例：

```text
D:\isac\
  OpenISAC\
  recognition\
```

Linux 示例：

```text
/home/user/isac/
  OpenISAC/
  recognition/
```

### 3.1 本次已知 USRP 主机信息

用户已补充确认：

- USRP 主机系统：`Ubuntu 24.04`
- `OpenISAC` 项目文件夹位于系统根目录一级
- 因此优先假设 OpenISAC 路径为：`/OpenISAC`
- 建议将 `recognition` 文件夹也放在系统根目录一级：`/recognition`
- Ubuntu 24.04 默认不建议全局安装 pip 包；依赖安装统一使用项目内 `.venv`

本次 Ubuntu 主机推荐结构为：

```text
/
  OpenISAC/
    scripts/
      sensing_runtime_protocol.py
  recognition/
    openisac_recognition/
    tools/
    configs/
    requirements.txt
```

如果 `recognition` 没有权限放到 `/recognition`，可以放到其他可写目录，例如 `/home/<user>/recognition`。但 `OPENISAC_ROOT` 仍应设置为：

```bash
export OPENISAC_ROOT=/OpenISAC
```

如果目录不一致，不要强行移动 OpenISAC。应优先通过 `OPENISAC_ROOT` 指向 OpenISAC 根目录。

---

## 4. 环境检查

### 4.1 确认当前系统

Windows PowerShell：

```powershell
pwd
python --version
git --version
```

Linux shell：

```bash
pwd
python3 --version || python --version
git --version
```

记录输出中的：

- 当前路径
- Python 版本
- 是否存在 git

### 4.2 确认 recognition 目录

Windows：

```powershell
Test-Path .\recognition
Test-Path .\OpenISAC
Test-Path .\OpenISAC\scripts\sensing_runtime_protocol.py
```

Linux：

```bash
test -d /recognition && echo recognition_exists
test -d /OpenISAC && echo openisac_exists
test -f /OpenISAC/scripts/sensing_runtime_protocol.py && echo protocol_exists
```

如果 `recognition` 不在 `/recognition`，请使用实际路径，但必须确认 `/OpenISAC/scripts/sensing_runtime_protocol.py` 存在。

---

## 5. 安装依赖

进入 `recognition` 目录。

Windows：

```powershell
cd D:\isac\recognition
python -m pip install -r requirements.txt
```

Linux：

```bash
cd /recognition
sudo apt update
sudo apt install -y python3 python3-venv python3-pip
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Ubuntu 24.04 通常不建议直接对系统 Python 执行全局 `pip install`。如果出现 `externally-managed-environment` 类错误，必须使用上面的 venv 流程，不要使用 `sudo pip install` 强行写入系统 Python。

依赖列表应至少包括：

```text
numpy
PyYAML
scikit-learn
joblib
```

如果安装失败，回传：

- Python 版本
- pip 报错
- 当前网络是否可访问 PyPI 或镜像源

---

## 6. 设置 OpenISAC 路径

### 6.1 Windows

```powershell
$env:OPENISAC_ROOT="D:\isac\OpenISAC"
```

检查：

```powershell
Test-Path "$env:OPENISAC_ROOT\scripts\sensing_runtime_protocol.py"
```

应该返回：

```text
True
```

### 6.2 Linux

```bash
export OPENISAC_ROOT=/OpenISAC
```

检查：

```bash
test -f "$OPENISAC_ROOT/scripts/sensing_runtime_protocol.py" && echo OK
```

应该返回：

```text
OK
```

---

## 7. 本地 recognition 自检

在 `recognition` 目录运行：

Windows：

```powershell
python tools\self_check.py
```

Linux：

```bash
source .venv/bin/activate
python tools/self_check.py
```

成功判据：

```text
recognition self-check passed
```

这个自检只证明 recognition 本地协议解析、特征提取、启发式识别、JSON 输出和数据录制功能能跑通。它不证明 USRP 或 OpenISAC 正在输出真实 sensing 数据。

如果自检失败，优先检查：

1. `OPENISAC_ROOT` 是否正确
2. `sensing_runtime_protocol.py` 是否存在
3. Python 依赖是否安装完整
4. 是否从 `recognition` 根目录运行命令

---

## 8. 启动 OpenISAC sensing 数据流前的确认

在运行 recognition 实时服务前，必须确认 OpenISAC 侧已经启动，并且正在输出 sensing UDP。

需要确认以下信息：

| 项目 | 默认值 | 说明 |
| --- | --- | --- |
| mode | `mono` | 单站模式；如果 OpenISAC 用双站输出，应改为 `bi` |
| sensing_port | `8888` | recognition 监听 sensing 数据的 UDP 端口 |
| control_host | `127.0.0.1` | OpenISAC 控制端 host |
| control_port | `9999` | 请求运行时参数的控制端口 |

如果 OpenISAC 的前端或脚本使用了不同端口，以实际端口为准。

---

## 9. 短帧实时识别连通性测试

### 9.1 Windows 命令

```powershell
cd D:\isac\recognition
$env:OPENISAC_ROOT="D:\isac\OpenISAC"

python tools\run_recognition_service.py `
  --mode mono `
  --sensing-port 8888 `
  --control-port 9999 `
  --max-frames 10 `
  --output-json reports\recognition_latest.json `
  --output-jsonl reports\recognition_smoke.jsonl `
  --print-every 1
```

### 9.2 Linux 命令

```bash
cd /recognition
source .venv/bin/activate
export OPENISAC_ROOT=/OpenISAC

python tools/run_recognition_service.py \
  --mode mono \
  --sensing-port 8888 \
  --control-port 9999 \
  --max-frames 10 \
  --output-json reports/recognition_latest.json \
  --output-jsonl reports/recognition_smoke.jsonl \
  --print-every 1
```

### 9.3 成功判据

成功时应看到控制台不断输出识别结果，并生成：

```text
reports/recognition_latest.json
reports/recognition_smoke.jsonl
```

检查文件是否存在。

Windows：

```powershell
Test-Path reports\recognition_latest.json
Test-Path reports\recognition_smoke.jsonl
```

Linux：

```bash
test -f reports/recognition_latest.json && echo latest_exists
test -f reports/recognition_smoke.jsonl && echo jsonl_exists
```

### 9.4 如果命令长时间无输出

如果 30 秒以上没有任何识别结果，通常说明没有收到 sensing UDP。请不要立刻改源码。先检查：

1. OpenISAC 是否正在运行
2. sensing 端口是否真的是 `8888`
3. 是否应该用 `--mode bi`
4. 防火墙是否阻止 UDP
5. recognition 与 OpenISAC 是否在同一台主机
6. 如果不在同一台主机，OpenISAC 是否向 recognition 主机 IP 发送 UDP

回传时请说明：

```text
self_check: pass/fail
live_smoke: no_frames
wait_time_seconds: 30
used_mode: mono
used_sensing_port: 8888
used_control_port: 9999
```

---

## 10. 实时识别输出格式

最新结果写入：

```text
reports/recognition_latest.json
```

持续结果写入：

```text
reports/recognition_smoke.jsonl
```

输出中应包含：

- `frame_id`
- `timestamp`
- `channel_id`
- `mode`
- `features`
- `predictions.weather`
- `predictions.bridge`

当前默认识别器是启发式 baseline。天气任务的 `model_type` 通常是：

```text
heuristic_baseline
```

桥梁形变任务的 `model_type` 通常是：

```text
heuristic_deformation_baseline
```

如果加载了训练模型，`model_type` 会类似：

```text
classical:random_forest
```

---

## 11. 录制短帧测试数据

如果第 9 步能收到实时帧，再录制一个短 session。

### 11.1 天气晴天/普通场景短采集

Windows：

```powershell
cd D:\isac\recognition
$env:OPENISAC_ROOT="D:\isac\OpenISAC"

python tools\record_sensing_dataset.py `
  --output-dir datasets\weather_bridge_real\sessions\smoke_clear_siteA_001 `
  --weather-label clear `
  --weather-source manual `
  --bridge-present unknown `
  --scene-type unknown `
  --site siteA `
  --distance-m 30 `
  --view-angle front `
  --antenna-note "smoke test on USRP host" `
  --operator-note "short smoke collection; update labels after human confirmation" `
  --mode mono `
  --sensing-port 8888 `
  --control-port 9999 `
  --max-frames 64
```

Linux：

```bash
cd /recognition
source .venv/bin/activate
export OPENISAC_ROOT=/OpenISAC

python tools/record_sensing_dataset.py \
  --output-dir datasets/weather_bridge_real/sessions/smoke_clear_siteA_001 \
  --weather-label clear \
  --weather-source manual \
  --bridge-present unknown \
  --scene-type unknown \
  --site siteA \
  --distance-m 30 \
  --view-angle front \
  --antenna-note "smoke test on USRP host" \
  --operator-note "short smoke collection; update labels after human confirmation" \
  --mode mono \
  --sensing-port 8888 \
  --control-port 9999 \
  --max-frames 64
```

### 11.2 采集成功判据

采集目录应包含：

```text
datasets/weather_bridge_real/sessions/smoke_clear_siteA_001/
  labels.json
  manifest.jsonl
  frames/
```

其中 `frames/` 下应存在 `.npz` 文件。

---

## 12. 校验采集数据

采集后立即运行：

Windows：

```powershell
python tools\validate_dataset.py `
  --session-dir datasets\weather_bridge_real\sessions\smoke_clear_siteA_001 `
  --output reports\smoke_clear_siteA_validation.md
```

Linux：

```bash
source .venv/bin/activate
python tools/validate_dataset.py \
  --session-dir datasets/weather_bridge_real/sessions/smoke_clear_siteA_001 \
  --output reports/smoke_clear_siteA_validation.md
```

成功判据：

控制台应出现类似：

```text
PASS <session_path> frames=64 errors=0 ...
```

如果出现 `FAIL`，读取报告：

```text
reports/smoke_clear_siteA_validation.md
```

常见原因：

- `manifest.jsonl` 为空
- `frames/` 中没有 `.npz`
- `.npz` 缺少 `matrix`
- `labels.json` 标签不合法

---

## 13. 导出短采集特征

校验通过后导出特征：

Windows：

```powershell
python tools\export_features.py `
  --session-dir datasets\weather_bridge_real\sessions\smoke_clear_siteA_001 `
  --output reports\smoke_clear_siteA_features.csv
```

Linux：

```bash
source .venv/bin/activate
python tools/export_features.py \
  --session-dir datasets/weather_bridge_real/sessions/smoke_clear_siteA_001 \
  --output reports/smoke_clear_siteA_features.csv
```

成功判据：

```text
reports/smoke_clear_siteA_features.csv
```

存在，并且行数大于 1。

Windows 可检查：

```powershell
(Get-Content reports\smoke_clear_siteA_features.csv).Count
```

Linux 可检查：

```bash
wc -l reports/smoke_clear_siteA_features.csv
```

---

## 14. 不要在短采集上急着训练真实模型

64 帧 smoke test 只用于验证链路，不足以训练可靠模型。

如果必须做工程测试，可以运行实验流水线，但回传时必须标注：

```text
仅为工程链路验证，不代表真实识别性能。
```

真实训练至少需要：

- 天气任务：至少两个天气类别
- 桥梁形变任务：至少 `normal` 和 `deformation_anomaly` 两类有效 `bridge_deformation_label`
- 每类多个 session
- 最好保留独立测试场景

---

## 15. 如果已有训练模型

如果用户提供了模型文件，例如：

```text
models/artifacts/weather_rf.joblib
models/artifacts/bridge_rf.joblib
```

可以加载模型运行实时服务：

Windows：

```powershell
python tools\run_recognition_service.py `
  --mode mono `
  --sensing-port 8888 `
  --control-port 9999 `
  --weather-model models\artifacts\weather_rf.joblib `
  --bridge-model models\artifacts\bridge_rf.joblib `
  --output-json reports\recognition_latest.json `
  --output-jsonl reports\recognition_model_live.jsonl `
  --print-every 1
```

Linux：

```bash
source .venv/bin/activate
python tools/run_recognition_service.py \
  --mode mono \
  --sensing-port 8888 \
  --control-port 9999 \
  --weather-model models/artifacts/weather_rf.joblib \
  --bridge-model models/artifacts/bridge_rf.joblib \
  --output-json reports/recognition_latest.json \
  --output-jsonl reports/recognition_model_live.jsonl \
  --print-every 1
```

如果模型不存在，不要自己编造模型路径。

---

## 16. 端口与模式调整规则

默认值：

```text
mode = mono
sensing_port = 8888
control_port = 9999
control_host = 127.0.0.1
```

只有在确认 OpenISAC 使用不同配置时，才调整这些参数。

如果 OpenISAC 是双站输出：

```powershell
--mode bi
```

如果 sensing 端口不是 8888，例如 8890：

```powershell
--sensing-port 8890
```

如果 OpenISAC 控制端不是本机：

```powershell
--control-host <OpenISAC主机IP>
```

注意：如果 recognition 与 OpenISAC 在同一台 USRP 主机上，通常 `control_host=127.0.0.1` 即可。

---

## 17. 失败处理决策树

### 17.1 `self_check.py` 失败

优先判断：

```text
是否能找到 OpenISAC/scripts/sensing_runtime_protocol.py？
Python 依赖是否完整？
是否从 recognition 根目录运行？
```

不要继续做实时测试，先解决 self_check。

### 17.2 `self_check.py` 成功，但实时服务收不到帧

判断：

```text
OpenISAC 是否运行？
sensing UDP 是否开启？
端口是否正确？
mode 是否正确？
防火墙是否拦截 UDP？
recognition 是否监听在正确网卡？
```

这通常不是 recognition 代码问题。

### 17.3 能收到帧，但采集数据校验失败

优先检查：

```text
session 目录是否写入 labels.json？
manifest.jsonl 是否有行？
frames/*.npz 是否存在？
npz 中是否包含 matrix/frame_id/channel_id？
```

### 17.4 能采集，但识别结果不可信

这是正常现象。当前默认是启发式 baseline。真实可靠识别需要：

```text
真实采集数据
人工或可信标签
足够类别覆盖
训练模型
独立测试集
```

---

## 18. 远端 Agent 必须回传的执行报告

执行完成后，请按以下模板回传。

```text
## USRP 主机 recognition 部署执行报告

### 1. 环境
- OS:
- 当前工作目录:
- Python 版本:
- recognition 路径:
- OpenISAC 路径:
- sensing_runtime_protocol.py 是否存在: yes/no

### 2. 依赖安装
- .venv 是否创建成功: yes/no
- requirements.txt 安装是否成功: yes/no
- 失败原因:

### 3. OPENISAC_ROOT
- 设置值:
- 协议文件检查: pass/fail

### 4. self_check
- 命令:
- 结果: pass/fail
- 关键输出:

### 5. 实时识别 smoke test
- mode:
- sensing_port:
- control_host:
- control_port:
- 是否收到帧: yes/no
- 处理帧数:
- recognition_latest.json 是否生成: yes/no
- recognition_smoke.jsonl 是否生成: yes/no
- 如失败，等待了多少秒:
- 初步判断:

### 6. 短采集
- 是否执行 record_sensing_dataset: yes/no
- session 路径:
- 目标帧数:
- 实际保存帧数:
- labels.json 是否存在: yes/no
- manifest.jsonl 是否存在: yes/no
- frames 下 npz 数量:

### 7. 数据校验
- validate_dataset 结果: pass/fail/not_run
- 报告路径:
- 如失败，错误摘要:

### 8. 特征导出
- export_features 结果: pass/fail/not_run
- features.csv 路径:
- 行数:

### 9. 需要用户确认的问题
- 问题 1:
- 问题 2:
```

---

## 19. 推荐的最小执行序列

如果没有额外信息，按此顺序执行。

### Windows

```powershell
cd D:\isac\recognition
python -m pip install -r requirements.txt

$env:OPENISAC_ROOT="D:\isac\OpenISAC"
Test-Path "$env:OPENISAC_ROOT\scripts\sensing_runtime_protocol.py"

python tools\self_check.py

python tools\run_recognition_service.py `
  --mode mono `
  --sensing-port 8888 `
  --control-port 9999 `
  --max-frames 10 `
  --output-json reports\recognition_latest.json `
  --output-jsonl reports\recognition_smoke.jsonl `
  --print-every 1

python tools\record_sensing_dataset.py `
  --output-dir datasets\weather_bridge_real\sessions\smoke_clear_siteA_001 `
  --weather-label clear `
  --weather-source manual `
  --bridge-present unknown `
  --scene-type unknown `
  --site siteA `
  --mode mono `
  --sensing-port 8888 `
  --control-port 9999 `
  --max-frames 64

python tools\validate_dataset.py `
  --session-dir datasets\weather_bridge_real\sessions\smoke_clear_siteA_001 `
  --output reports\smoke_clear_siteA_validation.md

python tools\export_features.py `
  --session-dir datasets\weather_bridge_real\sessions\smoke_clear_siteA_001 `
  --output reports\smoke_clear_siteA_features.csv
```

### Linux

```bash
cd /recognition
sudo apt update
sudo apt install -y python3 python3-venv python3-pip
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

export OPENISAC_ROOT=/OpenISAC
test -f "$OPENISAC_ROOT/scripts/sensing_runtime_protocol.py" && echo protocol_ok

python tools/self_check.py

python tools/run_recognition_service.py \
  --mode mono \
  --sensing-port 8888 \
  --control-port 9999 \
  --max-frames 10 \
  --output-json reports/recognition_latest.json \
  --output-jsonl reports/recognition_smoke.jsonl \
  --print-every 1

python tools/record_sensing_dataset.py \
  --output-dir datasets/weather_bridge_real/sessions/smoke_clear_siteA_001 \
  --weather-label clear \
  --weather-source manual \
  --bridge-present unknown \
  --scene-type unknown \
  --site siteA \
  --mode mono \
  --sensing-port 8888 \
  --control-port 9999 \
  --max-frames 64

python tools/validate_dataset.py \
  --session-dir datasets/weather_bridge_real/sessions/smoke_clear_siteA_001 \
  --output reports/smoke_clear_siteA_validation.md

python tools/export_features.py \
  --session-dir datasets/weather_bridge_real/sessions/smoke_clear_siteA_001 \
  --output reports/smoke_clear_siteA_features.csv
```

如果实时识别 smoke test 收不到帧，不要继续 record。先回传“self_check 成功但无 sensing 帧”。

---

## 20. 最终成功定义

本次远端 Agent 操作的成功不是“识别准确率很高”，而是：

```text
recognition 能在 USRP 主机上启动
  -> 能找到 OpenISAC 协议文件
  -> self_check 通过
  -> 能收到 OpenISAC sensing UDP 帧
  -> 能输出 JSON/JSONL 识别结果
  -> 能录制短 session
  -> 录制数据能通过 validate_dataset
  -> 能导出 features.csv
```

只要完成上述闭环，就说明识别功能已经在 USRP 主机上具备继续采集真实数据和后续训练模型的基础。
