# ISAC 天气与桥梁识别分支完整操作使用手册

## 1. 文档定位

这份手册用于说明当前 `D:\isac\recognition` 目录下天气识别与桥梁识别分支的整体使用方法。它不是单篇设计说明，而是一份面向实际操作的总手册，覆盖：

- 当前代码已经实现了什么
- 各目录和脚本分别起什么作用
- 在没有硬件时如何验证工程链路
- 在拿到硬件后如何采集真实数据
- 如何训练传统机器学习模型
- 如何将训练后的模型接入实时识别服务
- 如何把 `recognition` 部署到连通 USRP 的主机
- 如何利用外部公开数据做前期适配验证
- 常见报错与排查办法

这份手册对应的是“识别功能分支”，重点是天气识别和桥梁识别，不包含 Agent 学术方向的系统设计。

---

## 2. 当前分支的目标与边界

### 2.1 当前分支的目标

当前分支要做的事情是：

1. 从 ISAC/OpenISAC 的感知 UDP 数据流中读取 sensing 帧
2. 将 sensing 帧解析为可处理的二维复数矩阵
3. 从矩阵中提取一组统计特征
4. 对天气状态和桥梁场景进行识别
5. 支持记录数据、校验数据、导出特征、训练模型、评估模型和实时部署

### 2.2 当前分支不做什么

当前分支不直接修改 OpenISAC 的 C++ 实时主链路，不侵入原有发射接收核心代码，而是以“sidecar 旁路识别层”的方式工作：

- OpenISAC 继续负责通信和感知主链路
- `recognition` 负责从已有感知输出中读取数据并做识别

这意味着当前识别层更容易部署、调试和后续替换模型。

### 2.3 当前识别结果的性质

当前系统有两种识别模式：

1. 启发式 baseline  
   使用人工阈值规则直接判断天气和桥梁

2. classical 传统机器学习模型  
   使用由 `train_classical_model.py` 训练得到的 `.joblib` 模型进行推理

注意：

- 当前仓库里已有的合成数据和基于合成数据训练出的模型，只能用于验证工程链路是否打通
- 它们不能代表真实天气识别精度或真实桥梁识别精度

---

## 3. 当前目录结构说明

建议重点关注以下目录：

```text
D:\isac\recognition
  README.md
  requirements.txt
  configs/
  datasets/
  docs/
  models/
  openisac_recognition/
  reports/
  tests/
  tools/
```

### 3.1 `openisac_recognition/`

这是识别核心代码目录，主要包括：

- `protocol_adapter.py`  
  负责兼容 OpenISAC 的 sensing 协议，解析 UDP 数据包

- `receiver.py`  
  负责监听 sensing 端口和控制端口，并持续接收帧

- `features.py`  
  负责从 sensing 矩阵中提取统计特征

- `tasks/weather.py`  
  天气启发式识别器

- `tasks/bridge.py`  
  桥梁启发式识别器

- `models/classical.py`  
  传统机器学习模型推理封装

- `fusion.py`  
  对多帧结果做时间窗口融合

- `outputs.py`  
  控制结果输出到控制台、JSON、JSONL

- `recorder.py`  
  将实时 sensing 数据保存成可训练的数据集格式

### 3.2 `tools/`

这是最常用的脚本目录。绝大多数操作都从这里进入。

### 3.3 `configs/`

这里存放识别配置文件，包括：

- `recognition_default.yaml`：默认启发式识别配置
- `recognition_classical_example.yaml`：传统模型接入示例配置
- `labels_template.json`：真实采集时的标签模板

### 3.4 `datasets/`

用于存放：

- 合成数据
- 真实采集数据
- 外部公开数据集转换后的样例

### 3.5 `models/`

用于存放训练好的模型产物，例如：

- `models/artifacts/weather_rf.joblib`
- `models/artifacts/bridge_rf.joblib`

### 3.6 `reports/`

用于存放：

- 数据校验报告
- 标签统计报告
- 特征 CSV
- 训练报告
- 评估报告
- baseline 对比报告
- 实验流水线 summary

---

## 4. 运行环境要求

### 4.1 Python 依赖

当前最基本依赖在 [D:\isac\recognition\requirements.txt](D:\isac\recognition\requirements.txt) 中：

```text
numpy
PyYAML
scikit-learn
joblib
```

安装方法：

```powershell
cd D:\isac\recognition
python -m pip install -r requirements.txt
```

如果是 Linux：

```bash
cd /path/to/recognition
python -m pip install -r requirements.txt
```

### 4.2 Python 版本建议

建议使用 Python 3.10 及以上版本。当前目录中已有 `.pyc` 文件表明本地已经在 Python 3.12 环境下验证过。

---

## 5. 与 OpenISAC 的关系和部署位置

### 5.1 推荐目录结构

最推荐的部署方式是：

```text
某个工作目录/
  OpenISAC/
  recognition/
```

例如：

```text
D:\isac\
  OpenISAC\
  recognition\
```

### 5.2 为什么同级目录就可以工作

识别分支会在 [D:\isac\recognition\openisac_recognition\protocol_adapter.py](D:\isac\recognition\openisac_recognition\protocol_adapter.py) 中自动查找 OpenISAC 的协议脚本。它的查找顺序是：

1. `OPENISAC_ROOT/scripts`
2. `recognition` 同级目录下的 `OpenISAC/scripts`
3. 父目录下的 `scripts`
4. `recognition/scripts`

因此，当目录结构是：

```text
D:\isac\
  OpenISAC\
    scripts\
      sensing_runtime_protocol.py
  recognition\
```

时，代码可以自动识别到 OpenISAC 的协议模块。

### 5.3 更稳妥的做法

虽然自动发现可用，但更推荐显式设置环境变量：

```powershell
$env:OPENISAC_ROOT="D:\isac\OpenISAC"
```

Linux：

```bash
export OPENISAC_ROOT=/path/to/OpenISAC
```

这样更不容易因为目录调整导致报错。

---

## 6. 当前代码的总体工作流程

当前系统完整流程可以概括为：

```text
OpenISAC sensing UDP 输出
    -> protocol_adapter 解码
    -> receiver 接收帧
    -> feature extractor 提取统计特征
    -> 天气识别 / 桥梁识别
    -> temporal fusion 多帧平滑
    -> JSON / JSONL / 控制台输出
    -> 可选：保存成数据集
```

如果走训练路线，则流程是：

```text
采集或准备数据
    -> validate_dataset
    -> export_features
    -> train_classical_model
    -> evaluate_model
    -> compare_baseline_model
    -> run_recognition_service 接入实时推理
```

---

## 7. 当前默认配置说明

默认配置文件是 [D:\isac\recognition\configs\recognition_default.yaml](D:\isac\recognition\configs\recognition_default.yaml)。

关键项如下：

### 7.1 receiver

- `mode: mono`  
  当前默认单通道模式

- `bind_ip: 0.0.0.0`  
  监听所有网卡

- `sensing_port: 8888`  
  接收 sensing 数据的 UDP 端口

- `control_host: 127.0.0.1`
- `control_port: 9999`  
  用于请求运行时参数的控制端口

- `request_runtime_params: true`  
  是否周期性请求 OpenISAC 的运行参数

### 7.2 features

- `history_frames: 32`
- `low_doppler_half_width: 2`
- `high_power_percentile: 95`

这些参数影响特征提取方式。

### 7.3 weather / bridge

当前默认使用：

- `model_type: heuristic`
- `artifact: ""`

也就是默认走启发式规则，而不是训练模型。

### 7.4 fusion

- `enabled: true`
- `window_frames: 8`

表示对最近若干帧做结果融合，降低单帧抖动。

### 7.5 outputs

- `console: true`
- `json_latest: reports/recognition_latest.json`
- `jsonl: ""`

表示输出到控制台，并把最新结果写入一个 JSON 文件。

---

## 8. 最基础的自检

无论你现在是否有硬件，最建议先跑一遍自检：

```powershell
cd D:\isac\recognition
python tools\self_check.py
```

如果成功，你会看到：

```text
recognition self-check passed
```

### 8.1 这个自检做了什么

`self_check.py` 会：

1. 构造模拟的 OpenISAC 控制包和 sensing 数据包
2. 检查协议适配器是否能解码
3. 检查特征提取是否正常
4. 检查天气和桥梁启发式识别是否能跑通
5. 检查 JSON 输出和数据录制是否正常

### 8.2 这个自检不能证明什么

它只能证明本地代码链路没坏，不能证明：

- USRP 端实际正在输出 sensing
- 端口真的匹配
- 真实识别精度可靠

---

## 9. 无硬件阶段建议操作顺序

在你还没有设备时，建议按下面顺序推进：

1. 安装依赖
2. 运行 `self_check.py`
3. 生成合成数据
4. 校验合成数据
5. 导出特征
6. 训练一个天气模型
7. 训练一个桥梁模型
8. 评估模型
9. 对比 baseline 与模型
10. 跑完整实验流水线

这条链路的意义不是得到“真实效果”，而是把工程闭环先打通。

---

## 10. 合成数据链路使用方法

### 10.1 生成合成数据

```powershell
cd D:\isac\recognition
python tools\generate_synthetic_dataset.py `
  --output-dir datasets\weather_bridge_synthetic `
  --frames-per-session 64 `
  --overwrite
```

### 10.2 这个脚本会生成什么

当前默认会生成四类 session：

- `weather_clear_synthetic_001`
- `weather_precipitation_synthetic_001`
- `bridge_present_synthetic_001`
- `bridge_absent_static_synthetic_001`

生成位置一般是：

```text
datasets/weather_bridge_synthetic/
  sessions/
    weather_clear_synthetic_001/
    weather_precipitation_synthetic_001/
    bridge_present_synthetic_001/
    bridge_absent_static_synthetic_001/
```

### 10.3 合成数据的用途

合成数据只用于：

- 检查数据集格式是否成立
- 检查特征提取是否能跑
- 检查训练和评估脚本是否可用
- 检查模型接入实时服务的工程链路

不能把合成数据上的准确率写成真实识别性能。

---

## 11. 数据集格式说明

每个 session 至少应包含：

```text
<session_dir>/
  labels.json
  manifest.jsonl
  frames/
    frame_0000000000_ch0.npz
    frame_0000000001_ch0.npz
    ...
```

### 11.1 `labels.json`

用于描述该 session 的标签和场景元信息。

模板可参考 [D:\isac\recognition\configs\labels_template.json](D:\isac\recognition\configs\labels_template.json)。

### 11.2 `manifest.jsonl`

用于描述每一帧对应的文件路径、帧号、模式、时间戳等信息。

### 11.3 `frames/*.npz`

每帧保存为压缩的 `.npz` 文件，至少应包含：

- `matrix`
- `frame_id`
- `channel_id`

### 11.4 标签推荐值

天气标签可使用：

- `unknown`
- `clear`
- `light_rain`
- `heavy_rain`
- `fog`
- `snow_or_sleet`
- `precipitation_or_clutter`

桥梁标签使用：

- `bridge_present`: `true / false / unknown`

场景类型可用：

- `bridge`
- `road`
- `building`
- `guardrail`
- `parked_vehicle`
- `open_area`
- `unknown`

---

## 12. 校验数据集

### 12.1 校验整个数据集

```powershell
cd D:\isac\recognition
python tools\validate_dataset.py `
  --dataset-dir datasets\weather_bridge_synthetic `
  --output reports\synthetic_dataset_validation.md
```

### 12.2 校验单个 session

```powershell
python tools\validate_dataset.py `
  --session-dir datasets\weather_bridge_synthetic\sessions\weather_clear_synthetic_001 `
  --output reports\weather_clear_validation.md
```

### 12.3 校验内容

该脚本会检查：

- `labels.json` 是否存在
- `manifest.jsonl` 是否存在
- 标签字段是否完整
- 标签取值是否合法
- `frame_path` 指向的 `.npz` 是否存在
- `.npz` 中是否包含 `matrix/frame_id/channel_id`
- `matrix` 是否为二维且非空

如果校验失败，不建议直接进入训练阶段，先修数据格式。

---

## 13. 导出特征

### 13.1 导出整个数据集的特征

```powershell
cd D:\isac\recognition
python tools\export_features.py `
  --dataset-dir datasets\weather_bridge_synthetic `
  --output reports\synthetic_features.csv
```

### 13.2 导出单个 session 的特征

```powershell
python tools\export_features.py `
  --session-dir datasets\weather_bridge_synthetic\sessions\weather_clear_synthetic_001 `
  --output reports\weather_clear_features.csv
```

### 13.3 导出的特征包括什么

当前主要输出以下统计特征：

- `mean_power_db`
- `median_power_db`
- `noise_floor_db`
- `high_power_db`
- `max_power_db`
- `dynamic_range_db`
- `rd_entropy`
- `high_power_density`
- `low_doppler_energy_fraction`
- `cfar_hits`
- `cfar_density`
- `target_cluster_count`
- `micro_doppler_energy`
- 若干 rolling 特征

同时保留：

- `weather_label`
- `weather_source`
- `bridge_present`
- `scene_type`
- `site`

这些列用于后续训练。

---

## 14. 训练传统机器学习模型

### 14.1 训练天气模型

```powershell
cd D:\isac\recognition
python tools\train_classical_model.py `
  --features reports\synthetic_features.csv `
  --task weather `
  --model random_forest `
  --output models\artifacts\weather_rf.joblib `
  --report reports\weather_rf_train_report.md
```

### 14.2 训练桥梁模型

```powershell
python tools\train_classical_model.py `
  --features reports\synthetic_features.csv `
  --task bridge `
  --model random_forest `
  --output models\artifacts\bridge_rf.joblib `
  --report reports\bridge_rf_train_report.md
```

### 14.3 可选模型类型

当前支持：

- `random_forest`
- `svm`
- `logistic_regression`

### 14.4 输出产物

模型文件 `.joblib` 中会保存：

- `task`
- `model`
- `feature_names`
- `labels`
- `estimator`

这个设计的好处是，后续实时服务可以直接读取同一个 artifact 做推理。

---

## 15. 模型评估

### 15.1 评估训练后的模型

```powershell
cd D:\isac\recognition
python tools\evaluate_model.py `
  --features reports\synthetic_features.csv `
  --model models\artifacts\weather_rf.joblib `
  --output reports\weather_rf_eval.md
```

桥梁模型同理：

```powershell
python tools\evaluate_model.py `
  --features reports\synthetic_features.csv `
  --model models\artifacts\bridge_rf.joblib `
  --output reports\bridge_rf_eval.md
```

### 15.2 评估报告包含什么

- 分类报告
- 混淆矩阵
- 样本数
- 标签顺序

注意：如果评估使用的还是训练时同一份特征 CSV，这更偏向工程验证，不应被写成严格的独立测试结果。

---

## 16. baseline 与训练模型对比

### 16.1 对比天气识别

```powershell
cd D:\isac\recognition
python tools\compare_baseline_model.py `
  --task weather `
  --features reports\synthetic_features.csv `
  --model models\artifacts\weather_rf.joblib `
  --output reports\weather_baseline_vs_rf.md
```

### 16.2 对比桥梁识别

```powershell
python tools\compare_baseline_model.py `
  --task bridge `
  --features reports\synthetic_features.csv `
  --model models\artifacts\bridge_rf.joblib `
  --output reports\bridge_baseline_vs_rf.md
```

### 16.3 这个对比的意义

这一步很重要，因为它给你后面论文或汇报里的模型演进路线提供了一个结构：

```text
启发式 baseline
    ->
传统机器学习模型
    ->
未来更复杂的深度模型 / 时序模型
```

也就是先让“规则法”和“训练法”站到同一个对比框架里。

---

## 17. 离线推理

当你已经有了 `features.csv` 和模型文件时，可以不依赖实时硬件做离线预测：

```powershell
cd D:\isac\recognition
python tools\predict_with_model.py `
  --features reports\synthetic_features.csv `
  --model models\artifacts\weather_rf.joblib `
  --output reports\weather_rf_predictions.jsonl
```

桥梁同理：

```powershell
python tools\predict_with_model.py `
  --features reports\synthetic_features.csv `
  --model models\artifacts\bridge_rf.joblib `
  --output reports\bridge_rf_predictions.jsonl
```

输出是 JSONL，每行一条预测。

---

## 18. 实验流水线一键执行

如果你不想手动一条条执行，可以直接使用实验闭环脚本：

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

### 18.1 这个脚本会自动做什么

它会自动执行：

```text
validate_dataset
  -> export_features
  -> train_classical_model
  -> evaluate_model
  -> compare_baseline_model
  -> summary.md
```

### 18.2 输出目录结构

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

### 18.3 `skipped_training` 是什么意思

如果你的数据集只有一个有效类别，或者标签不足以训练模型，这个脚本可能输出：

```text
status = skipped_training
```

这不是脚本坏了，而是在提醒：

- 数据校验已经通过
- 特征导出已经完成
- 但当前标签不够支撑训练

这在外部公开数据适配阶段很常见。

---

## 19. 标签统计与训练可用性检查

### 19.1 统计数据集标签分布

```powershell
cd D:\isac\recognition
python tools\summarize_dataset_labels.py `
  --dataset-dir datasets\weather_bridge_synthetic `
  --output reports\synthetic_label_summary.md
```

### 19.2 检查天气任务是否足够训练

```powershell
python tools\check_label_balance.py `
  --dataset-dir datasets\weather_bridge_synthetic `
  --task weather `
  --min-classes 2 `
  --min-sessions-per-class 1 `
  --min-frames-per-class 32 `
  --output reports\synthetic_weather_label_balance.md
```

### 19.3 检查桥梁任务是否足够训练

```powershell
python tools\check_label_balance.py `
  --dataset-dir datasets\weather_bridge_synthetic `
  --task bridge `
  --min-classes 2 `
  --min-sessions-per-class 1 `
  --min-frames-per-class 32 `
  --output reports\synthetic_bridge_label_balance.md
```

### 19.4 这两个脚本的意义

它们能回答两个很实际的问题：

1. 我的数据到底采了多少？
2. 这些数据够不够拿来训练？

这在真实硬件回来后尤其重要。

---

## 20. 实时识别服务

### 20.1 启动默认启发式实时识别

```powershell
cd D:\isac\recognition
$env:OPENISAC_ROOT="D:\isac\OpenISAC"

python tools\run_recognition_service.py `
  --mode mono `
  --sensing-port 8888 `
  --control-port 9999 `
  --output-json reports\recognition_latest.json
```

### 20.2 这个服务会做什么

它会：

1. 绑定 `sensing_port`
2. 监听 OpenISAC 发来的 sensing UDP 数据
3. 解析成帧
4. 提取特征
5. 输出天气和桥梁识别结果
6. 把最新结果写到 JSON 文件

### 20.3 常用参数说明

- `--config`：指定配置文件
- `--mode mono|bi`：单站或双站模式
- `--sensing-port`：感知数据端口
- `--control-host`
- `--control-port`
- `--output-json`：最新结果文件
- `--output-jsonl`：持续追加结果文件
- `--weather-model`：天气模型文件
- `--bridge-model`：桥梁模型文件
- `--max-frames`：只处理固定帧数后退出
- `--print-every`：控制打印频率
- `--no-param-request`：不主动请求 OpenISAC 运行参数

---

## 21. 将训练模型接入实时识别服务

### 21.1 命令行方式接入

```powershell
cd D:\isac\recognition
$env:OPENISAC_ROOT="D:\isac\OpenISAC"

python tools\run_recognition_service.py `
  --mode mono `
  --sensing-port 8888 `
  --control-port 9999 `
  --weather-model models\artifacts\weather_rf.joblib `
  --bridge-model models\artifacts\bridge_rf.joblib `
  --output-json reports\recognition_latest.json
```

### 21.2 配置文件方式接入

你也可以直接写配置文件，例如在 [D:\isac\recognition\configs\recognition_classical_example.yaml](D:\isac\recognition\configs\recognition_classical_example.yaml) 中就有示例：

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

运行时：

```powershell
python tools\run_recognition_service.py `
  --config configs\recognition_classical_example.yaml
```

### 21.3 为什么推荐这种接入方式

因为它不需要改实时服务源码，只是把模型路径作为配置输入，方便后续替换：

- 先接 random forest
- 后续再换成更高级模型

---

## 22. 实时结果分析

如果你开启了 `--output-jsonl`，可以在运行一段时间后使用：

```powershell
cd D:\isac\recognition
python tools\evaluate_recognition.py `
  --predictions reports\recognition_predictions.jsonl
```

如果你还有对应 session 的 `labels.json`，可以一起传入：

```powershell
python tools\evaluate_recognition.py `
  --predictions reports\recognition_predictions.jsonl `
  --labels datasets\weather_bridge_real\sessions\weather_clear_siteA_20260609_001\labels.json
```

这个脚本更像一个快速统计工具，会输出：

- 各天气标签出现次数
- 各桥梁标签出现次数
- 如果提供标签，还会给出和 session 标签的粗略一致率

---

## 23. 真实数据采集

当硬件设备回到手上后，真实数据采集是最关键的一步。更详细的专题手册可参考 [D:\isac\recognition\docs\real_data_collection_guide_zh.md](D:\isac\recognition\docs\real_data_collection_guide_zh.md)，这里给出总流程。

### 23.1 采集前准备

先确保：

1. OpenISAC 正在运行
2. sensing UDP 正在输出
3. `recognition` 已安装依赖
4. `OPENISAC_ROOT` 已设置
5. `tools\self_check.py` 已通过

### 23.2 先做短帧连通性试跑

```powershell
cd D:\isac\recognition
$env:OPENISAC_ROOT="D:\isac\OpenISAC"

python tools\run_recognition_service.py `
  --mode mono `
  --sensing-port 8888 `
  --control-port 9999 `
  --max-frames 10 `
  --output-json reports\recognition_latest.json
```

如果这一步不报错，说明基本连通。

### 23.3 录制真实 session

例如录一个晴天 session：

```powershell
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

### 23.4 桥梁正样本采集示例

```powershell
python tools\record_sensing_dataset.py `
  --output-dir datasets\weather_bridge_real\sessions\bridge_present_siteA_front_20260609_001 `
  --weather-label clear `
  --weather-source manual `
  --bridge-present true `
  --scene-type bridge `
  --site siteA `
  --distance-m 50 `
  --view-angle front `
  --antenna-note "tripod, antenna points to bridge span" `
  --operator-note "bridge span visible; no large moving vehicle blocking target" `
  --max-frames 512
```

### 23.5 桥梁负样本采集示例

```powershell
python tools\record_sensing_dataset.py `
  --output-dir datasets\weather_bridge_real\sessions\bridge_absent_building_siteB_20260609_001 `
  --weather-label clear `
  --weather-source manual `
  --bridge-present false `
  --scene-type building `
  --site siteB `
  --distance-m 40 `
  --view-angle oblique `
  --operator-note "static building facade, no bridge in scene" `
  --max-frames 512
```

---

## 24. 真实数据采集后的标准流程

每次采集完成后，建议固定执行以下步骤：

### 步骤 1：数据校验

```powershell
python tools\validate_dataset.py `
  --dataset-dir datasets\weather_bridge_real `
  --output reports\real_dataset_validation.md
```

### 步骤 2：标签统计

```powershell
python tools\summarize_dataset_labels.py `
  --dataset-dir datasets\weather_bridge_real `
  --output reports\real_label_summary.md
```

### 步骤 3：训练可用性检查

```powershell
python tools\check_label_balance.py `
  --dataset-dir datasets\weather_bridge_real `
  --task weather `
  --min-classes 2 `
  --min-sessions-per-class 3 `
  --min-frames-per-class 512 `
  --output reports\real_weather_label_balance.md

python tools\check_label_balance.py `
  --dataset-dir datasets\weather_bridge_real `
  --task bridge `
  --min-classes 2 `
  --min-sessions-per-class 3 `
  --min-frames-per-class 512 `
  --output reports\real_bridge_label_balance.md
```

### 步骤 4：导出特征

```powershell
python tools\export_features.py `
  --dataset-dir datasets\weather_bridge_real `
  --output reports\real_features.csv
```

### 步骤 5：训练模型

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
  --output models\artifacts\bridge_rf_real.joblib `
  --report reports\bridge_rf_real_train_report.md
```

### 步骤 6：评估与对比

```powershell
python tools\evaluate_model.py `
  --features reports\real_features.csv `
  --model models\artifacts\weather_rf_real.joblib `
  --output reports\weather_rf_real_eval.md

python tools\compare_baseline_model.py `
  --task weather `
  --features reports\real_features.csv `
  --model models\artifacts\weather_rf_real.joblib `
  --output reports\weather_real_baseline_vs_rf.md
```

桥梁同理。

### 步骤 7：接入实时服务

```powershell
python tools\run_recognition_service.py `
  --weather-model models\artifacts\weather_rf_real.joblib `
  --bridge-model models\artifacts\bridge_rf_real.joblib `
  --output-json reports\recognition_latest.json
```

---

## 25. 对真实数据量的最低建议

### 25.1 工程验证起步线

如果只是想证明“链路通了”，最低可先做到：

- 天气：`clear` 与 `precipitation_or_clutter` 各 3 个 session
- 桥梁：正样本 3 个 session，负样本 5 个 session

### 25.2 比较像样的研究起步线

如果是面向论文或项目申报，建议至少：

- 天气：每类 5 到 10 个 session
- 桥梁：正样本至少 10 个 session，负样本至少 20 个 session
- 至少保留一个站点或一天的数据作为独立测试集

### 25.3 为什么桥梁负样本要更多

因为桥梁识别里最大的风险通常不是“识别不到桥”，而是把别的静态强散射结构误判成桥。  
所以负样本应该尽量覆盖：

- road
- building
- guardrail
- parked_vehicle
- open_area

---

## 26. 外部公开数据适配

公开数据集的作用是前期方法预研和适配验证，不是替代本地 ISAC 真实数据。

总体说明可参考：

- [D:\isac\recognition\docs\external_matrix_adapter_usage_zh.md](D:\isac\recognition\docs\external_matrix_adapter_usage_zh.md)
- [D:\isac\recognition\docs\external_dataset_adapter_design_zh.md](D:\isac\recognition\docs\external_dataset_adapter_design_zh.md)
- [D:\isac\recognition\datasets\external\README.md](D:\isac\recognition\datasets\external\README.md)

### 26.1 通用矩阵目录转换

```powershell
cd D:\isac\recognition
python tools\external_adapters\convert_matrix_directory.py `
  --input-dir datasets\external\demo_matrix\raw `
  --output-dir datasets\external\demo_matrix\converted `
  --dataset-name demo_matrix `
  --session-name demo_matrix_clear_001 `
  --weather-label clear `
  --bridge-present false `
  --scene-type road `
  --site external_demo `
  --overwrite
```

### 26.2 CARRADA 小样本适配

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

### 26.3 K-Radar 小样本适配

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

### 26.4 适配后的标准操作

对外部样例完成转换后，也走同样流程：

1. `validate_dataset.py`
2. `export_features.py`
3. `run_experiment_pipeline.py`

如果因为标签不足而 `skipped_training`，这是正常现象。

---

## 27. 部署到连通 USRP 的主机

### 27.1 你需要复制什么

最少需要把 `recognition` 整个目录复制过去，或者至少复制以下内容：

- `openisac_recognition/`
- `tools/`
- `configs/`
- `requirements.txt`
- 如要加载训练模型，还要带上 `models/`

如果只是运行实时服务，`reports/` 和 `datasets/` 不是必须的，可以在目标主机上自动生成。

### 27.2 目录摆放方式

推荐放成：

```text
目标主机工作目录/
  OpenISAC/
  recognition/
```

### 27.3 目标主机上的最基本启动流程

Windows PowerShell：

```powershell
cd D:\isac\recognition
python -m pip install -r requirements.txt

$env:OPENISAC_ROOT="D:\isac\OpenISAC"
python tools\self_check.py

python tools\run_recognition_service.py `
  --mode mono `
  --sensing-port 8888 `
  --control-port 9999 `
  --output-json reports\recognition_latest.json
```

Linux：

```bash
cd /path/to/recognition
python -m pip install -r requirements.txt

export OPENISAC_ROOT=/path/to/OpenISAC
python tools/self_check.py

python tools/run_recognition_service.py \
  --mode mono \
  --sensing-port 8888 \
  --control-port 9999 \
  --output-json reports/recognition_latest.json
```

### 27.4 成功运行的前提

只复制文件夹还不够，实时运行还必须满足：

1. OpenISAC 端真实在发 sensing UDP 数据
2. `sensing_port` 和 `control_port` 配对正确
3. `mono/bi` 模式与 OpenISAC 当前输出一致
4. 目标主机的 Python 依赖装好了
5. `OPENISAC_ROOT` 指向正确

---

## 28. 常见报错与处理办法

### 28.1 报错：找不到 `sensing_runtime_protocol.py`

典型原因：

- `recognition` 没和 `OpenISAC` 摆在同级目录
- 没设置 `OPENISAC_ROOT`
- `OpenISAC/scripts` 目录不完整

解决方法：

```powershell
$env:OPENISAC_ROOT="D:\isac\OpenISAC"
```

并确认：

```text
D:\isac\OpenISAC\scripts\sensing_runtime_protocol.py
```

确实存在。

### 28.2 报错：没有收到任何帧

典型原因：

- OpenISAC 没有在发 sensing UDP
- 端口不一致
- 防火墙阻挡
- `mode` 错了

建议先用短帧试跑：

```powershell
python tools\run_recognition_service.py `
  --max-frames 10 `
  --sensing-port 8888 `
  --control-port 9999
```

### 28.3 报错：`Need at least two classes`

这表示训练数据只有一个有效类别，比如：

- 只有 `clear`
- 没有 `precipitation_or_clutter`
- 只有桥梁正样本，没有负样本

解决思路：

- 先运行 `summarize_dataset_labels.py`
- 再运行 `check_label_balance.py`
- 看缺的是哪一类，再去补采

### 28.4 报错：`manifest.jsonl has no frame rows`

表示 session 目录结构不完整或录制失败。检查：

- `manifest.jsonl` 是否为空
- `frames/` 下是否真的有 `.npz`

### 28.5 报错：`matrix must be 2D`

说明你输入的是 3D/4D 张量，没有先转换成当前特征管线使用的二维矩阵。  
这种情况通常发生在外部数据适配阶段，需要先经过 `convert_matrix_directory.py` 或专用 adapter。

---

## 29. 当前阶段你最应该怎么用

结合你现在的状态，建议分成两阶段：

### 29.1 现在，没有硬件时

优先做：

1. `self_check.py`
2. 合成数据链路
3. 外部公开数据适配链路
4. 熟悉数据格式、脚本关系和模型接入方式

这一阶段的目标不是精度，而是把工程闭环彻底理解和跑通。

### 29.2 之后，硬件回来后

立刻做：

1. 用 `run_recognition_service.py` 验证端口和协议连通
2. 用 `record_sensing_dataset.py` 录真实数据
3. 先做最小天气二分类和桥梁二分类
4. 用真实数据训练模型
5. 把真实模型接回实时服务

这时才开始形成真正有价值的识别结果和可写入论文/汇报的数据。

---

## 30. 建议的最小执行清单

如果你只想知道“我现在最少要做哪些命令”，可以照这个清单走。

### 无硬件阶段

```powershell
cd D:\isac\recognition
python -m pip install -r requirements.txt
python tools\self_check.py

python tools\generate_synthetic_dataset.py `
  --output-dir datasets\weather_bridge_synthetic `
  --frames-per-session 64 `
  --overwrite

python tools\validate_dataset.py `
  --dataset-dir datasets\weather_bridge_synthetic `
  --output reports\synthetic_dataset_validation.md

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

python tools\compare_baseline_model.py `
  --task bridge `
  --features reports\synthetic_features.csv `
  --model models\artifacts\bridge_rf.joblib `
  --output reports\bridge_baseline_vs_rf.md
```

### 有硬件后的最小部署与试跑

```powershell
cd D:\isac\recognition
python -m pip install -r requirements.txt

$env:OPENISAC_ROOT="D:\isac\OpenISAC"
python tools\self_check.py

python tools\run_recognition_service.py `
  --mode mono `
  --sensing-port 8888 `
  --control-port 9999 `
  --max-frames 10 `
  --output-json reports\recognition_latest.json
```

---

## 31. 相关参考文档

如果你想继续查更细的专题说明，可以看：

- [D:\isac\recognition\README.md](D:\isac\recognition\README.md)
- [D:\isac\recognition\docs\real_data_collection_guide_zh.md](D:\isac\recognition\docs\real_data_collection_guide_zh.md)
- [D:\isac\recognition\docs\experiment_pipeline_usage_zh.md](D:\isac\recognition\docs\experiment_pipeline_usage_zh.md)
- [D:\isac\recognition\docs\classical_model_inference_zh.md](D:\isac\recognition\docs\classical_model_inference_zh.md)
- [D:\isac\recognition\docs\external_matrix_adapter_usage_zh.md](D:\isac\recognition\docs\external_matrix_adapter_usage_zh.md)
- [D:\isac\recognition\docs\external_dataset_adapter_design_zh.md](D:\isac\recognition\docs\external_dataset_adapter_design_zh.md)
- [D:\isac\recognition\docs\no_hardware_readiness_checklist_zh.md](D:\isac\recognition\docs\no_hardware_readiness_checklist_zh.md)

---

## 32. 一句话总结

当前这套 `recognition` 分支，本质上已经形成了一条完整的识别工程闭环：

```text
感知数据接入 -> 数据录制 -> 数据校验 -> 特征导出 -> 模型训练 -> 模型评估 -> 实时部署
```

你现在最需要做的，不是继续堆概念，而是按这条闭环把“无硬件验证”和“有硬件后的真实数据采集”两阶段分别执行扎实。
