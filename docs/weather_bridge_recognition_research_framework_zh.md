# ISAC 平台天气识别与桥梁识别可行性调研及技术框架

## 1. 先回答两个关键问题

### 1.1 “baseline heuristic”是什么意思

当前 `D:\isac\recognition` 目录里的天气识别和桥梁识别逻辑属于 **baseline heuristic**，中文可以理解为“基线启发式规则”。

它不是训练出来的模型，而是人工设定若干规则，例如：

- 如果 CFAR 点密度较高、Range-Doppler 图熵较高，则倾向判断为雨或强雨。
- 如果低多普勒能量占比较高、强散射点明显，则倾向判断为桥梁/静态结构。
- 如果动态范围较低且能量分布较平滑，则倾向判断为雾或弱散射环境。

这种方法的作用是：

- 快速验证 OpenISAC/ISAC 的感知输出能否被解码、特征化、送入识别模块。
- 在没有真实标注数据时，先搭建完整工程链路。
- 为后续采集数据、训练模型和设计实验指标提供 baseline。

但它的问题也很明确：

- 阈值是人工设定的，不一定适合真实场景。
- 换地点、换天线、换发射功率、换带宽、换目标距离后，阈值可能失效。
- 天气和桥梁对雷达/ISAC 信号的影响不是单一特征能决定的。
- 当前规则不能证明识别准确率，只能说明“有一个可运行的识别流程”。

所以，当前效果不能直接认为可靠。它能跑通，但还没有足够证据证明能稳定、准确地识别天气或桥梁。

### 1.2 为什么天气和桥梁识别需要训练模型

天气识别和桥梁识别本质上不是简单的参数判断，而是 **从复杂感知观测到语义类别的映射问题**。

以天气识别为例，不同天气会影响无线传播和感知回波：

- 雨滴会增加散射、衰减和杂波点。
- 大雨、小雨、雾、雪的回波统计特征不同，但会受到距离、天线方向、地面反射、目标运动和硬件增益影响。
- 单帧 Range-Doppler 图可能看不出天气，需要多帧时序统计。
- 不同环境下，同样的 CFAR 密度不一定代表同一种天气。

以桥梁识别为例，桥梁不是单个点目标，而是复杂静态结构：

- 桥梁会表现为低多普勒、高静态能量、多个强散射中心或连续结构。
- 建筑物、护栏、路牌、大型金属物体也可能产生类似回波。
- 是否能看出桥梁取决于观测角度、距离分辨率、多径、遮挡和环境。
- 仅凭一个强静态散射点不能证明“这是桥梁”。

训练模型的作用不是为了“显得更AI”，而是为了从真实数据中学习这些复杂关系：

- 学习多维特征之间的组合关系，而不是固定阈值。
- 适应不同场景、不同距离、不同姿态和不同信噪比。
- 给出可量化的准确率、召回率、误报率和置信度。
- 支撑论文或项目申报中的实验结论。

因此，当前 baseline heuristic 可以作为第一阶段，但如果要形成可信研究结果，必须采集标注数据，并训练/验证模型。

## 2. 当前 recognition 目录理解

当前目录：

```text
D:\isac\recognition
├─ configs
│  ├─ recognition_default.yaml
│  ├─ weather.yaml
│  └─ bridge.yaml
├─ openisac_recognition
│  ├─ protocol_adapter.py
│  ├─ features.py
│  ├─ tasks/weather.py
│  ├─ tasks/bridge.py
│  ├─ fusion.py
│  ├─ recorder.py
│  ├─ receiver.py
│  └─ outputs.py
└─ tools
   ├─ self_check.py
   ├─ run_recognition_service.py
   ├─ record_sensing_dataset.py
   └─ evaluate_recognition.py
```

当前架构是一个 **sidecar recognition layer**：

```text
OpenISAC/ISAC C++ 实时链路
        |
        | sensing UDP, 例如 mono 8888 / bi 8889
        v
recognition sidecar
        |
        | 协议解码、特征提取、识别、融合、输出
        v
JSON / JSONL / 数据集 / Agent 观测
```

优点：

- 不改 C++ 实时链路，风险低。
- 能复用现有 sensing UDP 输出。
- 可以先做数据采集和离线分析。
- 后续可以接入 Agent，让 Agent 读取识别结果作为系统状态。

当前已实现能力：

- `ProtocolAdapter`：解码 OpenISAC viewer 使用的 sensing runtime protocol。
- `FeatureExtractor`：提取功率、熵、动态范围、低多普勒能量、CFAR 密度、目标簇数量等特征。
- `WeatherRecognizer`：基于规则判断 clear / light_rain / heavy_rain / fog / snow_or_sleet。
- `BridgeRecognizer`：基于规则判断 bridge_like_static_structure / no_bridge_evidence。
- `TemporalFusion`：对多帧结果做窗口投票融合。
- `DatasetRecorder`：保存 `.npz` sensing frame 和 `manifest.jsonl`。
- `run_recognition_service.py`：运行实时识别服务。
- `record_sensing_dataset.py`：采集带标签的数据集。
- `evaluate_recognition.py`：统计预测结果。

当前发现的问题：

- `protocol_adapter.py` 默认认为 `recognition` 位于 OpenISAC 仓库内部。
- 你当前实际目录是 `D:\isac\recognition`，和 `D:\isac\OpenISAC` 并列。
- 直接运行：

```powershell
cd D:\isac\recognition
python tools\self_check.py
```

会报错：

```text
ModuleNotFoundError: No module named 'sensing_runtime_protocol'
```

临时解决方式：

```powershell
cd D:\isac\recognition
$env:PYTHONPATH='D:\isac\OpenISAC\scripts'
python tools\self_check.py
```

验证结果：

```text
recognition self-check passed
```

说明代码逻辑本身可以跑通，但路径配置需要工程化修复。

## 3. 是否能用 ISAC 平台做天气识别

### 3.1 可行性判断

结论：**可以做探索性研究和原型验证，但要谨慎定义任务边界。**

OpenISAC/ISAC 当前基于 OFDM 感知，能够输出 Range-Doppler 或感知矩阵。天气会影响无线传播和感知回波，因此理论上可以从以下观测中提取天气相关信息：

- 回波平均功率变化。
- 噪声底变化。
- 动态范围变化。
- Range-Doppler 图像熵。
- CFAR 检测点密度。
- 低多普勒/高多普勒能量分布。
- 多帧统计波动。
- 微多普勒或散射模式变化。

这与气象雷达、毫米波雷达降雨/雾/雪感知的思路有相似性。不同点是：OpenISAC 不是专用气象雷达，频段、带宽、天线、观测距离和标定方式都不同，因此不能直接套用气象雷达结论。

### 3.2 适合的天气识别任务

建议第一阶段不要把任务定义得太宽。推荐任务分级：

第一阶段：二分类或三分类

```text
clear / precipitation_or_clutter
clear / rain_or_snow / fog_or_low_visibility
```

第二阶段：细分类

```text
clear / light_rain / heavy_rain / fog / snow_or_sleet
```

第三阶段：强度估计

```text
rain intensity level: none / light / moderate / heavy
visibility proxy: high / medium / low
```

### 3.3 主要技术难点

天气识别难点包括：

- 天气标签不容易精确同步，需要现场记录或接入气象站/天气 API。
- 天气影响可能弱于环境多径、地面反射和硬件增益变化。
- 雨、雾、雪在单帧 RD 图上的差异可能不稳定。
- 需要多地点、多时段、多天气的数据，否则模型只记住场景背景。
- 需要区分“天气造成的杂波变化”和“目标/环境变化”。

### 3.4 推荐技术路线

天气识别建议采用三层路线：

```text
Level 1: 启发式 baseline
Level 2: 传统机器学习
Level 3: 深度学习/时序模型
```

Level 1：启发式 baseline

- 使用当前 `WeatherRecognizer`。
- 指标：CFAR density、RD entropy、dynamic range、rolling std。
- 作用：跑通流程，不作为最终性能结论。

Level 2：传统机器学习

- 输入：每帧/多帧统计特征。
- 模型：Random Forest、SVM、XGBoost、Logistic Regression。
- 优点：数据量要求较低，可解释性强。
- 适合论文早期实验。

Level 3：深度学习/时序模型

- 输入：Range-Doppler 图、micro-Doppler 图、多帧序列。
- 模型：CNN、CNN-LSTM、Temporal CNN、Transformer encoder。
- 优点：能学习复杂空间/时序模式。
- 条件：需要足够标注数据。

### 3.5 天气识别实验设计

建议采集：

- 晴天、轻雨、大雨、雾、雪/雨夹雪。
- 每类至少多个 session。
- 每个 session 保存 1-5 分钟数据。
- 同时保存 OpenISAC 配置快照、发射功率、接收增益、天线位置、距离、环境描述。

每帧数据保存：

- sensing matrix / Range-Doppler matrix。
- runtime params。
- CFAR metadata。
- micro-Doppler metadata。
- 时间戳。
- 天气标签。

评价指标：

- Accuracy。
- Macro-F1。
- Confusion Matrix。
- 每类召回率。
- 跨日期/跨地点测试准确率。

## 4. 是否能用 ISAC 平台做桥梁识别

### 4.1 可行性判断

结论：**可以做“桥梁/大型静态结构存在性识别”或“桥梁场景识别”，但不建议一开始声称能做精细桥梁目标检测。**

桥梁识别可以利用以下 ISAC 感知特征：

- 桥梁作为大型静态结构，通常低多普勒能量占比高。
- 金属或混凝土结构可能产生稳定强散射中心。
- 桥梁边缘、桥墩、栏杆、路面会形成多个稳定 range bins。
- 多帧下目标簇位置稳定。
- 若平台相对桥梁运动，还可能形成特定 range-time / Doppler-time 轨迹。

但需要注意：

- 静态建筑物、墙体、车辆、护栏、树木也可能产生类似静态散射。
- 单站固定视角下，“桥梁”和“普通静态结构”很难仅靠一个 RD 图区分。
- 若要真正做桥梁识别，需要明确任务定义：桥梁存在性、桥墩检测、桥面边缘检测、桥梁场景分类，还是结构健康监测。

### 4.2 推荐任务定义

第一阶段建议定义为：

```text
bridge-like static structure recognition
```

即：识别当前感知场景中是否存在“桥梁类大型静态结构证据”。

不要一开始定义为：

```text
精确识别桥梁类型、桥梁损伤、桥墩编号、结构健康状态
```

这些任务需要更高分辨率、更稳定几何标定和大量标注数据。

### 4.3 推荐技术路线

桥梁识别建议分三步：

第一步：静态结构证据识别

- 使用当前 `BridgeRecognizer`。
- 特征：低多普勒能量占比、target clusters、dynamic range、strong scatterer。
- 输出：`bridge_like_static_structure` 或 `no_bridge_evidence`。

第二步：桥梁/非桥梁场景分类

- 采集桥梁场景和非桥梁场景。
- 输入多帧 RD 图或特征序列。
- 模型：Random Forest / CNN / CNN-LSTM。
- 输出：bridge scene / non-bridge scene。

第三步：结构目标检测或区域定位

- 在 RD 图、range-time 图或投影图上标注桥墩、桥面、栏杆等结构。
- 模型：YOLO、U-Net、Mask R-CNN、轻量 CNN detector。
- 条件：需要像素级或区域级标注。

### 4.4 桥梁识别实验设计

数据采集建议：

- 桥梁场景：不同距离、不同角度、不同桥型、不同背景。
- 非桥梁场景：建筑、道路、空旷区域、护栏、树木、车辆。
- 同一地点多次采集，用于验证稳定性。
- 若平台可移动，可采集接近/远离桥梁过程中的连续帧。

标签建议：

```json
{
  "bridge_present": "true",
  "site": "bridge_A",
  "viewpoint": "side_view",
  "range_note": "approx_30m",
  "background": "roadside",
  "weather_label": "clear"
}
```

评价指标：

- bridge present accuracy。
- false alarm rate。
- missed detection rate。
- cross-site generalization。
- 对天气变化的鲁棒性。

## 5. 推荐系统架构

建议整体架构如下：

```text
ISAC 实时链路
  ├─ OFDM TX/RX
  ├─ 单站/双站感知
  ├─ Range-Doppler / CFAR / Micro-Doppler 输出
  └─ sensing UDP stream
          |
          v
Recognition Sidecar
  ├─ UDP Receiver
  ├─ Protocol Adapter
  ├─ Feature Extractor
  ├─ Weather Recognizer
  ├─ Bridge Recognizer
  ├─ Temporal Fusion
  ├─ Dataset Recorder
  └─ JSON/JSONL Output
          |
          v
ISAC Agent
  ├─ 读取 recognition_latest.json
  ├─ 结合 BER/SNR/CSI/video 状态
  ├─ 判断天气/桥梁场景对链路的影响
  ├─ 输出参数调整建议
  └─ 形成实验总结和闭环报告
```

Agent 接入方式：

```text
recognition_latest.json -> Agent observation -> closed-loop recommendation
```

可作为 Agent 状态字段：

```json
{
  "recognition": {
    "weather": {
      "label": "heavy_rain",
      "confidence": 0.72
    },
    "bridge": {
      "label": "bridge_like_static_structure",
      "confidence": 0.68
    }
  }
}
```

Agent 可做的闭环动作：

- 若识别为 heavy rain 且 BER/EVM 变差：建议提高编码冗余、降低调制负载、调整 TX gain 或切换更稳健参数。
- 若识别为 fog/low visibility：提示感知结果可能更依赖低动态范围特征，要求补充长期统计。
- 若识别为 bridge-like static structure：提示当前场景静态强散射明显，感知算法应关注旁瓣、虚警和静态杂波抑制。
- 若桥梁场景下目标检测不稳定：建议开启/关闭 MTI 对比，调整 CFAR 阈值或保存 RD 快照。

## 6. 工程实施路线

### 阶段 0：修复当前 sidecar 路径问题

当前 `protocol_adapter.py` 需要找到：

```text
D:\isac\OpenISAC\scripts\sensing_runtime_protocol.py
```

建议增加配置项：

```yaml
openisac_root: "D:/isac/OpenISAC"
```

或者读取环境变量：

```powershell
$env:OPENISAC_ROOT='D:\isac\OpenISAC'
```

然后在 `protocol_adapter.py` 中优先使用：

```text
OPENISAC_ROOT/scripts
```

这样不要求 `recognition` 必须放在 OpenISAC 仓库内部。

### 阶段 1：跑通 sidecar 自检和实时监听

自检：

```powershell
cd D:\isac\recognition
$env:PYTHONPATH='D:\isac\OpenISAC\scripts'
python tools\self_check.py
```

实时服务：

```powershell
cd D:\isac\recognition
$env:PYTHONPATH='D:\isac\OpenISAC\scripts'
python tools\run_recognition_service.py --mode mono --sensing-port 8888 --control-port 9999 --output-json reports\recognition_latest.json
```

### 阶段 2：采集标注数据

天气数据：

```powershell
python tools\record_sensing_dataset.py --output-dir datasets\weather_bridge\sessions\rain_001 --weather-label light_rain --bridge-present false --site campus_road --max-frames 512
```

桥梁数据：

```powershell
python tools\record_sensing_dataset.py --output-dir datasets\weather_bridge\sessions\bridge_001 --weather-label clear --bridge-present true --site bridge_A --max-frames 512
```

### 阶段 3：训练传统模型

优先训练传统机器学习模型：

- Random Forest。
- SVM。
- XGBoost 或 LightGBM。
- Logistic Regression baseline。

输入：`features.py` 输出的统计特征。

输出：

- weather label。
- bridge_present。

### 阶段 4：训练深度模型

当数据量足够后，再做：

- Range-Doppler CNN。
- 多帧 CNN-LSTM。
- micro-Doppler 时频图 CNN。
- 多任务模型：共享 backbone，同时输出 weather 和 bridge。

### 阶段 5：Agent 闭环融合

最终将识别结果纳入 ISAC Agent：

```text
通信指标：BER / BLER / EVM / SNR / throughput / video_status
感知指标：RD available / target_count / false_alarm / sidelobe
识别指标：weather_label / bridge_present / confidence
系统指标：CPU / latency / underrun / overflow
```

Agent 输出：

- 参数调整建议。
- 数据采集建议。
- 场景解释。
- 实验总结。
- 是否进入下一种波形或编码策略。

## 7. 科研价值与创新点

### 创新点 1：面向 ISAC 场景语义理解的识别 sidecar

不是单纯做通信链路，也不是单独做视觉识别，而是利用 ISAC 感知输出识别环境语义，例如天气状态和桥梁类静态结构。

### 创新点 2：天气/结构识别驱动的通信-感知闭环优化

识别结果不是终点，而是作为 Agent 状态输入，进一步影响编码、波形、感知参数和实验策略。

### 创新点 3：从 Range-Doppler 到语义标签的多任务识别框架

同一套 ISAC 感知数据同时服务于：

- 天气环境分类。
- 桥梁/静态结构识别。
- 通信链路状态解释。

这比单一目标检测更适合体现 ISAC + AI Agent 的研究价值。

### 创新点 4：低风险 sidecar 架构

不改 OpenISAC 实时 C++ 主链路，先通过 UDP sidecar 做识别、数据采集和模型验证，降低工程风险。

### 创新点 5：从启发式 baseline 到训练模型的可复现实验路线

当前 heuristic baseline 是论文实验的第一条对照线，后续可以与传统 ML、深度模型、多模态 Agent 逐步比较。

## 8. 风险边界

必须明确以下边界：

- 当前系统尚不能证明能可靠识别天气。
- 当前系统尚不能证明能可靠识别桥梁。
- 当前 heuristic 只适合做 baseline 和数据采集前的流程验证。
- 最终结论必须依赖真实标注数据、训练模型和跨场景验证。
- 桥梁识别应先定义为 bridge-like static structure recognition，不应直接宣传为精细桥梁检测或结构健康诊断。
- 天气识别应先定义为环境状态分类，不应直接宣传为专业气象雷达替代方案。

## 9. 建议论文/项目题目

可选题目：

1. 面向 ISAC 感知语义理解的天气与桥梁场景识别智能体框架
2. 基于 OFDM-ISAC 感知输出的环境状态与静态结构识别方法研究
3. 面向 6G 智能网络的 ISAC 场景语义识别与闭环参数优化 Agent
4. 基于 OpenISAC Sidecar 的天气-结构多任务识别与通信感知闭环优化

更推荐第 3 个：

```text
面向 6G 智能网络的 ISAC 场景语义识别与闭环参数优化 Agent
```

它能同时覆盖：

- ISAC。
- 天气/桥梁语义识别。
- Agent。
- 闭环优化。
- 6G 智能网络。

## 10. 最终建议

当前 recognition 目录已经具备一个合理的第一版 sidecar 原型。下一步不应急着声称识别效果，而应按以下顺序推进：

1. 修复 `OpenISAC/scripts` 路径配置问题。
2. 跑通 self check 和实时 sensing UDP 监听。
3. 用 `record_sensing_dataset.py` 采集天气/桥梁标注数据。
4. 在 heuristic baseline 之外训练传统机器学习模型。
5. 当数据量足够后，再引入 CNN/时序深度模型。
6. 将 `recognition_latest.json` 接入 ISAC Agent，作为闭环状态输入。

一句话定义最终系统：

```text
构建一个基于 OFDM-ISAC 感知输出的天气与桥梁场景语义识别 sidecar，并将识别结果接入 ISAC Agent，实现通信、感知、环境语义联合驱动的闭环参数优化系统。
```

## 11. 参考依据

本报告的判断来自两类证据：本地代码检查与公开资料调研。

本地代码依据：

- `D:\isac\recognition\README.md`
- `D:\isac\recognition\openisac_recognition\protocol_adapter.py`
- `D:\isac\recognition\openisac_recognition\features.py`
- `D:\isac\recognition\openisac_recognition\tasks\weather.py`
- `D:\isac\recognition\openisac_recognition\tasks\bridge.py`
- `D:\isac\recognition\tools\self_check.py`
- 自检命令：`$env:PYTHONPATH='D:\isac\OpenISAC\scripts'; python tools\self_check.py`
- 自检结果：`recognition self-check passed`

公开资料依据：

- OpenISAC 论文说明该平台具备 OFDM 通信、单站/双站 delay-Doppler 感知、C++ 实时 PHY 与 Python 感知数据处理接口，适合作为 ISAC 感知算法验证平台：[OpenISAC arXiv 2601.03535](https://arxiv.org/abs/2601.03535)
- 气象雷达领域长期使用雷达回波和极化特征进行降水/水凝物分类，并逐步引入机器学习方法，这支持“天气可由雷达观测进行分类，但需要标定和模型验证”的判断：[Dual-Polarization Radar Fingerprints Review](https://www.mdpi.com/2072-4292/14/15/3706)，[Weather Radar Rainfall Estimation Review](https://www.mdpi.com/2072-4292/13/3/351)
- 桥梁检测在 SAR/遥感雷达图像中已有模型方法和深度学习路线，说明“桥梁类静态结构可以在雷达观测中形成可识别模式”，但也依赖数据集、场景和模型泛化能力：[Offshore Bridge Detection in PolSAR](https://www.mdpi.com/2072-4292/14/16/3888)，[Deep Learning Bridge Detection from SAR Images](https://eprints.ncl.ac.uk/263696)，[GLH-Bridge / HBD-Net](https://arxiv.org/abs/2312.02481)
- 早期 SAR 道路/桥梁识别研究也指出桥梁栏杆等强散射结构可通过 CFAR 等雷达检测手段提供判别线索，这与当前 `BridgeRecognizer` 使用强散射点和静态结构特征的 baseline 逻辑一致：[Recognition of roads and bridges in SAR images](https://www.sciencedirect.com/science/article/pii/S0031320397000988)
