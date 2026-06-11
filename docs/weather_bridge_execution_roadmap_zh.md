# ISAC 天气识别与桥梁识别后续工作路线

## 0. 本次规划使用的工具与结论

本次规划结合了三类信息：

- 本地代码梳理：读取 `D:\isac\recognition` 中的 sidecar 原型、特征提取、天气/桥梁启发式识别、数据记录和评估脚本。
- MCP 调研：使用 `open-webSearch` 补充雷达天气分类、桥梁/静态结构识别、ISAC 语义感知相关方向。
- MCP 文档查询：使用 `Context7` 查询 `scikit-learn`、`PyTorch`、`FastAPI` 的实现路线，确认第一阶段应优先采用传统机器学习和清晰的数据管线。

当前不建议再安装新的 MCP 或 skill。已有工具已经覆盖当前阶段：

- `open-webSearch`：文献、技术路线、网页内容检索。
- `Context7`：查官方库文档，后续实现 `scikit-learn`、`PyTorch`、`FastAPI` 时使用。
- `Playwright MCP`：后续验证前端页面、可视化看板、实验报告页。
- `Superpowers skills`：已安装，但需要重启 Codex 后加载，可用于后续 brainstorming、writing-plans、TDD、code-review。

## 1. 总体定位

后续方向不应写成“给系统外挂一个图像识别模块”，而应定位为：

> 面向 ISAC 平台的语义感知增强模块：利用 OFDM/ISAC 感知链路输出的 Range-Doppler、CFAR、微多普勒和时序统计特征，实现天气状态与桥梁样静态结构识别，并将识别结果反馈给 ISAC Agent，用于通信与感知参数的闭环优化。

这个定位有三个关键点：

- 数据来源是 ISAC 感知链路，而不是普通摄像头图像。
- 识别结果服务于系统状态理解和闭环决策，而不是单独做分类 demo。
- 当前从 baseline heuristic 出发，逐步升级到数据驱动模型，形成可量化实验结果。

## 2. 当前工程状态

当前 `D:\isac\recognition` 已经具备一个 sidecar 原型：

```text
OpenISAC/ISAC sensing UDP
        |
        v
ProtocolAdapter
        |
        v
FeatureExtractor
        |
        v
WeatherRecognizer / BridgeRecognizer
        |
        v
TemporalFusion
        |
        v
JSON / JSONL / Dataset / Agent observation
```

已有模块：

- `protocol_adapter.py`：解码 sensing UDP 数据包。
- `features.py`：提取功率、噪声底、动态范围、RD 熵、CFAR 密度、低多普勒能量、目标簇等特征。
- `tasks/weather.py`：基于规则识别 `clear / light_rain / heavy_rain / fog / snow_or_sleet`。
- `tasks/bridge.py`：基于规则识别 `bridge_like_static_structure / no_bridge_evidence`。
- `recorder.py`：保存 `.npz` 感知帧和 `manifest.jsonl`。
- `evaluate_recognition.py`：统计预测输出。

当前核心问题：

- 识别器是 baseline heuristic，只能跑通流程，不能证明真实识别准确率。
- `protocol_adapter.py` 目前依赖相对目录假设，实际目录为 `D:\isac\recognition` 与 `D:\isac\OpenISAC` 并列，需要支持 `OPENISAC_ROOT` 配置。
- 数据集 schema 还不够完整，缺少配置快照、场景描述、采集条件、天气来源、通信指标联动字段。
- 还没有训练脚本、特征导出脚本、混淆矩阵和跨场景评估。

## 3. 天气识别路线

### 3.1 任务边界

天气识别建议分三级，不要一开始就追求细粒度：

```text
阶段 A：clear / precipitation_or_clutter
阶段 B：clear / rain_or_snow / fog_or_low_visibility
阶段 C：clear / light_rain / heavy_rain / fog / snow_or_sleet
```

阶段 A 最适合当前无硬件条件下先做工程准备。阶段 C 需要足够真实数据后再做。

### 3.2 特征路线

已有特征可保留：

- `mean_power_db`
- `noise_floor_db`
- `dynamic_range_db`
- `rd_entropy`
- `cfar_density`
- `low_doppler_energy_fraction`
- `mean_power_db_rolling_std`

建议新增特征：

- 多帧均值、方差、斜率、峰度、偏度。
- CFAR 点的距离分布、Doppler 分布、连通区域数量。
- RD 图纹理统计，例如局部能量块、谱扩散度。
- 通信联动指标，例如 SNR、BER、EVM、CSI 变化，如果原链路能导出。
- 外部标签辅助字段，例如天气 API、人工记录、视频截图备注。

### 3.3 模型路线

推荐顺序：

```text
Rule baseline
    -> RandomForest / SVM / Logistic Regression
    -> XGBoost 或 LightGBM
    -> CNN / CNN-LSTM / Temporal Transformer
```

第一篇论文或阶段性成果建议优先采用 `scikit-learn`：

- 数据量要求低。
- 可解释性好。
- 训练和验证成本低。
- 能明确和 baseline heuristic 对比。

深度模型要等数据量足够后再上，否则容易变成“模型很大但样本很少”的弱实验。

## 4. 桥梁识别路线

### 4.1 任务边界

桥梁识别不能一开始写成“识别桥梁类型”或“桥梁健康诊断”。建议定义为：

```text
bridge-like static structure recognition
```

中文表述：

> 桥梁样静态结构识别，重点判断场景中是否存在具有桥梁结构特征的强静态散射体或结构性散射区域。

第一阶段标签：

```text
bridge_present: true / false / unknown
scene_type: bridge / road / building / guardrail / open_area / unknown
```

### 4.2 特征路线

已有特征可保留：

- `low_doppler_energy_fraction`
- `target_cluster_count`
- `dynamic_range_db`
- `high_power_density`
- CFAR clusters

建议新增特征：

- 静态散射点在距离维的跨度。
- 强散射点数量、峰值强度、峰值间距。
- 低多普勒区域的连续性。
- 多帧静态点稳定性。
- 多通道或双站条件下的角度/几何一致性。
- 负样本特征：建筑、护栏、路牌、停放车辆、大型金属物体。

### 4.3 模型路线

桥梁方向建议从二分类做起：

```text
no_bridge_evidence
bridge_like_static_structure
```

然后扩展到候选区域输出：

```text
static_scatterer objects
range_idx
doppler_idx
cluster_size
peak_strength_db
stability_score
```

最终可升级为：

- 桥梁样结构检测。
- 静态结构区域定位。
- 桥梁/非桥梁静态结构区分。
- 与通信链路遮挡、多径、衰落风险联动。

## 5. 分阶段执行路线

### Phase 0：工程地基修复，约 3 到 5 天

目标：让 recognition sidecar 在当前目录结构下稳定可运行。

任务：

- 修复 `protocol_adapter.py`，支持 `OPENISAC_ROOT=D:\isac\OpenISAC`。
- 更新 README，给出当前目录下可直接运行的命令。
- 增强 `self_check.py`，不依赖手动设置 `PYTHONPATH`。
- 增加 `dataset_schema_zh.md`，明确 session、frame、label、config、metadata 字段。
- 保留 heuristic baseline，但在输出中明确标记 `model_type=heuristic_baseline`。

验收：

```powershell
cd D:\isac\recognition
python tools\self_check.py
```

应直接通过，不再需要手动设置 `PYTHONPATH`。

### Phase 1：离线数据管线与合成样本，约 1 到 2 周

目标：即使暂时没有硬件，也能先完成训练和评估框架。

任务：

- 增加 `tools\export_features.py`，把 `.npz + manifest.jsonl` 转为 `features.csv`。
- 增加 `tools\train_classical_model.py`，支持 RandomForest、SVM、Logistic Regression。
- 增加 `tools\predict_with_model.py`，让训练模型替换 heuristic。
- 增加 `tools\evaluate_model.py`，输出 accuracy、macro-F1、confusion matrix。
- 增加合成数据生成器，模拟 clear、rain-like clutter、bridge-like static scatterers、negative static structures。
- 增加模型配置文件，例如 `configs\weather_classical.yaml`、`configs\bridge_classical.yaml`。

验收：

- 合成数据能生成。
- 特征能导出。
- 传统模型能训练。
- 评估能输出中文摘要和混淆矩阵。

### Phase 2：真实数据采集规范，约 1 周准备，硬件到位后持续采集

目标：让后续数据可复现、可比较、可写进论文。

天气 session 命名建议：

```text
weather_clear_siteA_2026xxxx_001
weather_light_rain_siteA_2026xxxx_001
weather_heavy_rain_siteA_2026xxxx_001
weather_fog_siteA_2026xxxx_001
```

桥梁 session 命名建议：

```text
bridge_present_siteA_angle01_2026xxxx_001
bridge_absent_road_siteA_2026xxxx_001
bridge_absent_building_siteB_2026xxxx_001
bridge_absent_guardrail_siteC_2026xxxx_001
```

每个 session 至少保存：

- sensing matrix。
- runtime params。
- CFAR metadata。
- target clusters。
- OpenISAC 配置快照。
- 天线位置、朝向、距离估计。
- 天气标签来源。
- 备注照片或短视频截图。
- 通信指标，如果可获取：BER、SNR、CSI、视频质量。

建议最低数据量：

- 天气：每类至少 5 个 session，每个 session 1 到 5 分钟。
- 桥梁：桥梁正样本至少 5 个 session，非桥梁负样本至少 10 个 session。
- 初期可以更少，但论文性能结论不能建立在极少样本上。

### Phase 3：传统机器学习模型，约 2 到 4 周

目标：从规则 baseline 升级为可训练、可评估、可解释的模型。

天气模型：

- 输入：多帧统计特征。
- 模型：RandomForestClassifier、SVC、LogisticRegression。
- 对比：heuristic baseline vs classical ML。
- 指标：accuracy、macro-F1、每类召回率、混淆矩阵。

桥梁模型：

- 输入：静态散射、CFAR cluster、低多普勒稳定性、多帧一致性特征。
- 模型：RandomForestClassifier、SVC。
- 指标：precision、recall、false positive rate。
- 重点关注负样本误报：建筑、护栏、停放车辆。

### Phase 4：深度模型与时序模型，约 4 到 8 周

触发条件：

- 每类数据量足够。
- 传统模型出现明显瓶颈。
- 有 GPU 或可接受的训练时间。

模型路线：

- RD 图输入：2D CNN。
- 多帧输入：CNN-LSTM 或 Temporal CNN。
- 多模态输入：RD 图 + 统计特征 + 通信指标。
- 桥梁方向可尝试轻量检测或弱定位，但不要过早承诺像 YOLO 那样做精确检测。

### Phase 5：接入 ISAC Agent 闭环，约 2 到 4 周

目标：让识别结果不是孤立分类，而是进入 ISAC Agent 的状态观测和决策。

Agent observation 增加：

```json
{
  "recognition": {
    "weather": {
      "label": "light_rain",
      "confidence": 0.73
    },
    "bridge": {
      "label": "bridge_like_static_structure",
      "confidence": 0.81
    }
  },
  "communication": {
    "snr_db": 18.5,
    "ber": 0.0012
  },
  "sensing": {
    "cfar_density": 0.006,
    "rd_entropy": 0.68
  }
}
```

Agent 可输出：

- 是否需要调整 CFAR 阈值。
- 是否需要增加 sensing symbol 数量。
- 是否需要切换更鲁棒编码配置。
- 是否降低视频码率。
- 是否记录当前片段作为高价值样本。
- 是否提示人工确认标签。

闭环逻辑示例：

```text
天气识别为 heavy_rain
    -> SNR 下降、BER 上升
    -> Agent 建议提高纠错强度、降低视频码率、增加感知融合窗口

桥梁样静态结构置信度高
    -> 强静态散射、多径风险升高
    -> Agent 建议调整 CFAR 参数、记录桥梁场景、标记结构散射区域
```

## 6. 论文与项目申报可写的创新点

### 创新点 1：面向 ISAC 的环境语义感知 sidecar

不是单独做天气分类，而是从 ISAC 感知链路中提取环境语义状态，将物理层感知输出映射为天气和静态结构语义。

### 创新点 2：通信性能与环境识别联合建模

将天气/桥梁识别结果与 BER、SNR、CSI、视频质量等通信指标关联，研究环境语义对通信链路质量的影响。

### 创新点 3：基于 Agent 的闭环参数优化

Agent 不只是解释结果，而是根据识别状态、通信质量和系统配置，生成可执行的参数调整建议，形成感知、通信、决策闭环。

### 创新点 4：从启发式 baseline 到数据驱动模型的渐进式 ISAC 识别框架

先用可解释规则跑通链路，再用真实标注数据训练模型，兼顾工程可行性和科研可验证性。

## 7. 近期最推荐的下一步

建议下一步直接执行 Phase 0 和 Phase 1 的前半部分：

1. 修复 `OPENISAC_ROOT` 路径配置。
2. 写数据集 schema 中文文档。
3. 增加 `export_features.py`。
4. 增加 `train_classical_model.py`。
5. 增加合成样本生成和评估闭环。

这批工作不依赖硬件，可以立即推进，并且会让后续真实数据回来以后直接进入采集、训练和实验对比。

