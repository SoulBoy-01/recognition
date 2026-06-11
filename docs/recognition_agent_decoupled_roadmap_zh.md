# ISAC 天气/桥梁识别功能与 Agent 学术方向解耦路线报告

## 1. 路线结论

后续项目建议拆成两条相互独立、通过接口保持兼容的路线：

```text
路线 A：recognition 功能分支
目标：完成公司要求的天气识别与桥梁识别功能。
重点：工程可运行、数据可采集、模型可替换、结果可评估。

路线 B：agent-research 学术分支
目标：完成 ISAC + Vertical AI Agent 的学术创新研究。
重点：系统状态理解、RAG、工具调用、闭环参数优化、6G 智能网络叙事。
```

两条路线当前不强耦合。天气/桥梁识别功能不需要内置 Agent，也不需要依赖大模型。Agent 方向可以未来读取识别模块的结构化输出，但这只是可选集成，不是识别功能的验收条件。

这个拆分的原因是：

- 公司需求更关注“天气识别和桥梁识别能不能加上、能不能跑、能不能后续替换模型”。
- 学术创新更关注“ISAC 系统如何被 Agent 理解和闭环优化”，不应被某个具体识别任务绑定。
- 如果强行耦合，识别模块会被 Agent 复杂度拖慢，Agent 论文方向也会受限于天气/桥梁识别效果。

因此推荐采用：

> 识别分支独立交付，Agent 分支独立研究；二者通过稳定 JSON/API 接口保持未来融合能力。

## 2. 分支 A：天气/桥梁识别功能路线

### 2.1 目标定位

识别分支的目标不是先证明高精度识别，而是先建立一个可复现、可扩展、可评估的 ISAC 语义识别工程链路：

```text
ISAC sensing UDP
    -> 协议解码
    -> Range-Doppler / CFAR / micro-Doppler 特征
    -> 天气识别 / 桥梁样静态结构识别
    -> 多帧融合
    -> JSON / JSONL / 数据集 / 评估报告
```

第一阶段对外可描述为：

> 基于 ISAC 感知输出的天气状态与桥梁样静态结构识别模块。

注意边界：

- 不称为摄像头图像识别。
- 不承诺桥梁类型识别。
- 不承诺桥梁健康诊断。
- 不承诺在无真实数据条件下达到可靠准确率。
- 当前 baseline heuristic 只作为跑通链路和后续模型对比的基线。

### 2.2 当前基础

当前 `D:\isac\recognition` 已经具备：

- `protocol_adapter.py`：解码 OpenISAC/ISAC sensing UDP。
- `features.py`：提取功率、噪声底、动态范围、RD 熵、CFAR 密度、低多普勒能量等特征。
- `tasks/weather.py`：天气启发式识别。
- `tasks/bridge.py`：桥梁样静态结构启发式识别。
- `fusion.py`：多帧融合。
- `recorder.py`：保存数据集。
- `run_recognition_service.py`：实时识别服务。
- `record_sensing_dataset.py`：采集带标签数据。
- `evaluate_recognition.py`：统计预测输出。

当前主要短板：

- 路径假设还不适配你现在 `D:\isac\recognition` 与 `D:\isac\OpenISAC` 并列的目录结构。
- 识别规则是人工阈值，不是训练模型。
- 数据集 schema 还不完整。
- 缺少特征导出、模型训练、模型推理、模型评估脚本。
- 没有足够真实标注数据支撑准确率结论。

### 2.3 推荐阶段

#### Phase A0：工程稳定化

周期：3 到 5 天。

目标：让识别分支在当前目录结构下稳定运行。

任务：

- 支持 `OPENISAC_ROOT=D:\isac\OpenISAC`。
- 修复 `protocol_adapter.py` 对 OpenISAC `scripts` 目录的依赖方式。
- 更新 README，给出从 `D:\isac\recognition` 直接运行的命令。
- 让 `python tools\self_check.py` 不再需要手动设置 `PYTHONPATH`。
- 在识别输出中加入 `model_type` 字段，例如 `heuristic_baseline`。

验收：

```powershell
cd D:\isac\recognition
python tools\self_check.py
```

应直接通过。

#### Phase A1：数据集与标签规范

周期：3 到 5 天。

目标：先把未来采集真实数据时需要保存什么定义清楚。

建议数据结构：

```text
datasets/weather_bridge/
  sessions/
    weather_clear_siteA_2026xxxx_001/
      labels.json
      config_snapshot.yaml
      manifest.jsonl
      frames/
        frame_000001_ch0.npz
    bridge_present_siteA_angle01_2026xxxx_001/
      labels.json
      config_snapshot.yaml
      manifest.jsonl
      frames/
        frame_000001_ch0.npz
```

`labels.json` 建议包括：

```json
{
  "weather_label": "clear",
  "weather_source": "manual",
  "bridge_present": "true",
  "scene_type": "bridge",
  "site": "siteA",
  "distance_m": 30.0,
  "antenna_note": "fixed roadside observation",
  "operator_note": ""
}
```

验收：

- 生成中文数据集 schema 文档。
- `record_sensing_dataset.py` 输出符合 schema。
- 每个 session 能保存标签、配置快照和帧数据。

#### Phase A2：特征导出与离线评估

周期：1 周。

目标：即使没有硬件，也能通过已有/合成数据跑通离线分析闭环。

任务：

- 增加 `tools\export_features.py`。
- 输入：session 目录。
- 输出：`features.csv`。
- 每行对应一帧或一个窗口。
- 字段包括：frame_id、channel_id、weather_label、bridge_present、所有数值特征。

建议导出两种粒度：

- frame-level：每帧一个样本。
- window-level：每 N 帧聚合成一个样本，适合天气识别。

验收：

```powershell
python tools\export_features.py `
  --dataset-dir datasets\weather_bridge `
  --output reports\features.csv
```

能生成可用于训练的 CSV。

#### Phase A3：传统机器学习 baseline

周期：1 到 2 周。

目标：从人工阈值升级到可训练模型。

模型建议：

- `RandomForestClassifier`
- `SVC`
- `LogisticRegression`

天气任务先做：

```text
clear / precipitation_or_clutter
```

桥梁任务先做：

```text
bridge_present: true / false
```

任务：

- 增加 `tools\train_classical_model.py`。
- 增加 `tools\predict_with_model.py`。
- 增加 `tools\evaluate_model.py`。
- 保存模型到 `models/artifacts/`。
- 输出分类报告、混淆矩阵、中文摘要。

验收：

```powershell
python tools\train_classical_model.py `
  --features reports\features.csv `
  --task weather `
  --model random_forest `
  --output models\artifacts\weather_rf.joblib
```

```powershell
python tools\evaluate_model.py `
  --features reports\features.csv `
  --model models\artifacts\weather_rf.joblib `
  --output reports\weather_eval.md
```

#### Phase A4：真实数据采集与模型替换

周期：硬件到位后持续推进，首轮建议 2 到 4 周。

目标：用真实 ISAC sensing 数据替换合成/少量样本，形成可信评估。

采集建议：

- 天气：晴天、小雨、大雨、雾、雪/雨夹雪。
- 桥梁：桥梁正样本，非桥梁负样本，包括道路、建筑、护栏、车辆、空旷区域。
- 每类至少多个 session。
- 每个 session 保存 1 到 5 分钟数据。

注意：

- 天气识别必须记录标签来源。
- 桥梁识别必须记录观测角度、距离和场景照片/备注。
- 负样本比正样本更重要，否则桥梁识别容易误报。

#### Phase A5：功能交付接口

周期：3 到 5 天。

目标：给公司功能一个稳定输出。

推荐输出：

```json
{
  "timestamp": "2026-06-09T15:00:00+08:00",
  "frame_id": 1234,
  "mode": "mono",
  "channel_id": 0,
  "predictions": {
    "weather": {
      "label": "clear",
      "confidence": 0.72,
      "model_type": "heuristic_baseline"
    },
    "bridge": {
      "label": "bridge_like_static_structure",
      "confidence": 0.81,
      "model_type": "heuristic_baseline"
    }
  }
}
```

后续如果模型升级，`model_type` 可变为：

```text
random_forest
svm
cnn
```

接口原则：

- 识别模块只输出结果，不调用 Agent。
- 不把 Agent prompt、RAG、LLM key 写进识别分支。
- 未来 Agent 可以读取该 JSON，但这是外部消费，不是识别模块职责。

## 3. 分支 B：Agent 学术研究路线

### 3.1 目标定位

Agent 分支服务论文和开题，不绑定天气/桥梁功能成功与否。

建议标题方向：

> 面向 ISAC 系统的垂类智能体闭环优化框架研究。

或：

> 基于 LLM Agent 的 ISAC 通信感知系统状态理解与参数优化方法。

Agent 的核心不是聊天，而是：

```text
读取系统状态
理解系统配置
检索通信/ISAC知识
调用工具分析实验结果
输出可执行参数建议
形成闭环优化记录
```

### 3.2 Agent 分支输入

Agent 分支可以读取：

- BER、SNR、CSI、吞吐量、视频质量。
- OFDM/UFMC/WOLA 等波形实验结果。
- RS + LDPC 编码参数。
- YAML 配置文件。
- 实验摘要 JSON。
- 可选：recognition 分支输出的天气/桥梁 JSON。

注意：天气/桥梁结果是可选输入，不是 Agent 分支成立的前提。

### 3.3 Agent 分支能力

建议优先实现：

- 实验结果总结。
- 参数异常解释。
- 配置文件检查。
- 波形/编码方案建议。
- RAG 检索 ISAC、信道编码、波形优化相关文档。
- 工具调用，例如读取 JSON、汇总 CSV、生成 Markdown 报告。

暂缓实现：

- 直接控制硬件实时参数。
- 自动长时间无人值守实验。
- 复杂多 Agent 协同。
- 多模态视频理解。

### 3.4 Agent 分支分期

#### Phase B0：Agent 知识库和工具壳

周期：1 到 2 周。

任务：

- 整理 ISAC、OFDM/UFMC、RS+LDPC、OpenISAC 二次开发文档。
- 建 RAG 文档目录。
- 定义工具接口：读配置、读实验结果、生成建议。
- 继续使用 DeepSeek 兼容 API，避免 OpenAI key 依赖。

#### Phase B1：实验分析 Agent

周期：2 到 3 周。

任务：

- 输入实验目录。
- 读取 `summary.json`、`features.csv`、配置 YAML。
- 输出中文实验分析报告。
- 给出参数优化建议。

#### Phase B2：闭环优化 Agent

周期：3 到 5 周。

任务：

- 让 Agent 输出结构化 action proposal。
- 例如：调整编码率、调制阶数、CFAR 参数、视频码率。
- 每条建议必须包含理由、风险、预期收益、是否需要人工确认。

#### Phase B3：论文实验

周期：4 到 8 周。

任务：

- 对比人工经验调参和 Agent 辅助调参。
- 对比无 RAG / 有 RAG。
- 对比单次建议 / 多轮闭环建议。
- 指标包括收敛速度、配置错误率、实验分析效率、通信性能改善。

## 4. 两条分支的接口关系

两条分支只通过稳定文件或 API 接口连接：

```text
recognition 分支
    -> recognition_latest.json
    -> predictions.jsonl
    -> features.csv

agent-research 分支
    -> 可选择读取这些文件
    -> 但不要求 recognition 内部依赖 Agent
```

推荐接口边界：

- recognition 分支输出事实和置信度。
- Agent 分支解释事实并给出建议。
- recognition 分支不生成通信参数建议。
- Agent 分支不负责训练识别模型。

这样可以保证：

- 公司功能可以独立交付。
- 学术研究可以独立推进。
- 未来融合时不会重构底层。

## 5. Git 分支建议

建议建立两个长期分支：

```text
feature/recognition-weather-bridge
research/isac-agent
```

也可以更简洁：

```text
recognition
agent-research
```

推荐：

```text
feature/recognition-weather-bridge
research/isac-agent
```

原因：

- 语义清晰。
- 公司功能和研究功能边界明确。
- 后续 PR/commit 更容易归档。

识别分支 commit 粒度建议：

```text
recognition: support external OPENISAC_ROOT
recognition: document dataset schema
recognition: export frame features to csv
recognition: train classical weather model
recognition: train classical bridge model
recognition: add model evaluation report
```

Agent 分支 commit 粒度建议：

```text
agent: add provider and model client config
agent: add RAG document index
agent: add experiment summary tool
agent: add waveform advisor tool
agent: add structured action proposal
```

## 6. 近期执行建议

建议先做识别分支，因为这是公司明确需求，而且当前不依赖 Agent。

第一批工作：

```text
feature/recognition-weather-bridge
    1. 修复 OPENISAC_ROOT 路径问题
    2. 更新 README 运行命令
    3. 写 dataset_schema_zh.md
    4. 增加 export_features.py
    5. 增加合成数据或最小样例数据
```

完成后再做：

```text
research/isac-agent
    1. 保持独立项目结构
    2. 明确 Agent observation schema
    3. 整理 RAG 文档
    4. 接实验总结和参数建议工具
```

## 7. 最终表述

项目整体可以这样描述：

> 本项目采用双分支路线推进：一方面构建基于 ISAC 感知输出的天气状态与桥梁样静态结构识别模块，满足工程功能扩展需求；另一方面独立研究面向 ISAC 系统的垂类智能体闭环优化框架，用于系统状态理解、实验分析和参数优化。两条路线通过结构化数据接口保持兼容，避免功能交付与学术创新相互耦合。

