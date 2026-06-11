# 公开桥梁数据集接入方向说明

## 1. 结论

公开桥梁数据集可以支撑“桥梁检测”这个需求的背景调研和视觉算法预研，但不应直接接入当前雷达矩阵 pipeline。当前 `BridgeRecognizer` 面向的是 ISAC sensing matrix 中的静态散射结构特征，而 GLH-Bridge 这类数据集面向的是遥感图像中的桥梁目标框检测，两者的数据形态和物理含义不同。

因此本阶段建议采用分层路线：

```text
GLH-Bridge / 遥感图像桥梁数据
  -> 文献背景 / 视觉桥梁检测预研 / 多模态扩展储备

本地 ISAC sensing 数据
  -> 雷达桥梁识别训练 / 测试 / 公司验收 / 论文主结果
```

## 2. 为什么不直接转换成 frames/*.npz

当前 `frames/*.npz` 的核心字段是二维雷达感知矩阵，后续特征包括功率分布、低多普勒能量、CFAR 点密度、静态散射簇等。这些特征默认具有雷达信号物理含义。

GLH-Bridge 的输入是 VHR remote sensing image，标注是 OBB/HBB 目标框。即使把图像灰度矩阵强行保存成 `matrix`，导出的 `mean_power_db`、`low_doppler_energy_fraction`、`target_cluster_count` 等字段也不再有雷达意义，会污染后续训练结论。

## 3. 工程建议

短期：

- 保留 `datasets/external/glh_bridge/notes.md` 作为公开桥梁数据来源说明。
- 在论文或项目文档中使用 GLH-Bridge 证明“桥梁检测是明确存在公开 benchmark 的任务”。
- 当前雷达桥梁识别仍以本地采集的 `bridge_present=true/false` session 为准。

中期：

- 如果公司需要图像桥梁识别，单独建立 `vision_bridge` 分支。
- 视觉分支可以使用独立 schema，例如 `images/`、`annotations/`、`vision_manifest.jsonl`。
- 视觉模型输出只能作为图像桥梁检测结果，不与当前雷达 baseline 混写。

长期：

- 当本地设备恢复后，可探索“视觉桥梁先验 + ISAC 雷达静态散射特征”的多模态融合。
- 融合时需要独立记录每个模态的来源、时间同步方式和标注规则。

## 4. 本阶段验收边界

本阶段只完成公开桥梁数据方向规划，不实现 GLH-Bridge 到雷达矩阵的转换器。原因是该转换在科研上不严谨，在工程上也会误导后续模型训练。
