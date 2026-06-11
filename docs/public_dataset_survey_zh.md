# ISAC 天气/桥梁识别公开数据集调研

## 1. 结论

公开数据集可以用于方法预研、文献支撑、预训练和数据格式适配验证，但不能完全替代本项目自己的 ISAC sensing 真实采集数据。

核心原因是 domain gap：

- 公开雷达数据集多来自自动驾驶毫米波雷达、车载 4D radar 或机械扫描 radar。
- 本项目数据来自 ISAC 链路，波形、硬件、坐标系、矩阵含义和采集场景不同。
- 桥梁公开数据集多为遥感图像或 SAR/光学图像，不是当前 ISAC sensing 矩阵。
- 论文或公司验收中的最终准确率必须来自本系统真实采集、人工标注和独立测试集。

因此推荐策略是：

```text
公开数据集
  -> 文献背景 / 方法预研 / 适配器验证 / 预训练
本地 ISAC 真实数据
  -> 最终训练 / 测试 / 验收指标 / 论文主结果
```

## 2. 数据集分级

### A 类：可尝试转换到当前工程格式

这类数据集包含 radar tensor、RF image、Range-Doppler、Range-Azimuth-Doppler 或可生成类似二维矩阵的数据。可以尝试转换为：

```text
labels.json
manifest.jsonl
frames/*.npz
features.csv
```

但转换后的结果仍然只能作为预研数据。

### B 类：适合文献背景，不适合直接训练当前 ISAC 模型

这类数据集任务相关，但数据形态与本项目差异较大，例如遥感图像桥梁检测、点云级 radar object detection。

### C 类：可用于预训练或算法灵感

这类数据集有低层雷达信号、ADC/RD/RA 等数据，可以用于学习雷达表征，但需要本地 ISAC 数据微调。

## 3. 数据集对比表

| 数据集 | 官方来源 | 数据类型 | 天气标签 | 桥梁标签 | 对本项目用途 | 建议等级 |
| --- | --- | --- | --- | --- | --- | --- |
| RADIATE | https://pro.hw.ac.uk/radiate/ | 高分辨率 radar image、camera、LiDAR、GPS/IMU | 有 adverse weather 场景，如 fog、snow 等 | 无 | 天气方向文献支撑；可尝试按场景天气标签做天气分类预研 | A/C |
| K-Radar | https://github.com/kaist-avelab/K-Radar | 4D radar tensor，RAED: Range-Azimuth-Elevation-Doppler | 有 fog、rain、snow 等恶劣天气场景 | 无 | 最接近“多维雷达感知 + 天气”的公开数据之一；适合做外部雷达天气预研 | A/C |
| CARRADA | https://github.com/valeoai/carrada_dataset | camera + automotive radar，Range-Angle-Doppler annotations，含 RAD tensors | 无明确天气任务 | 无 | 适合验证 RD/RAD 适配器和雷达特征工程，不适合直接做天气/桥梁结论 | A |
| RADDet | https://github.com/ZhangAoCanada/RADDet | Range-Azimuth-Doppler radar object detection | 无明确天气任务 | 无 | 适合学习 RAD 目标检测数据格式和 stationary radar 设置 | A/B |
| CRUW | https://www.cruwdataset.org/ | camera-radar，FMCW radar RF images | 无明确天气任务 | 无 | 适合参考 radar object detection 和 RF image 表示 | A/B |
| RADIal | https://github.com/valeoai/RADIal | raw high-definition radar、camera、LiDAR、GPS/CAN | 无明确天气任务 | 无 | 适合研究 ADC/RD/RA 等低层雷达表征和预训练 | C |
| RadarScenes | https://radar-scenes.com/ | 多车载 radar point cloud，点级标注 | 无明确天气任务 | 无 | 点云级目标检测参考；不适合直接复用当前矩阵特征 pipeline | B |
| GLH-Bridge | https://github.com/Luo-Z13/GLH-Bridge-Code | VHR remote sensing image，桥梁 OBB/HBB 标注 | 无 | 有桥梁标注 | 桥梁检测任务背景和视觉预训练参考；不能证明 ISAC 雷达桥梁识别有效 | B/C |

## 4. 推荐优先级

### 优先级 1：K-Radar

理由：

- 提供完整 4D radar tensor。
- 包含 fog、rain、snow 等恶劣天气场景。
- 与“雷达感知 + 天气状态”关系最直接。

适合任务：

- 外部 radar weather 预研。
- 将 RAED tensor 投影为 RD/RA 特征。
- 验证天气标签到 `weather_label` 的映射。

风险：

- 数据规模可能较大。
- 许可为非商业限制，正式使用前需确认公司场景是否允许。
- 仍不是本地 ISAC 链路，不能直接作为最终性能证明。

### 优先级 2：CARRADA

理由：

- 数据结构与 Range-Doppler / Range-Azimuth-Doppler 方法关系密切。
- 有成熟代码仓库和标注流程。
- 适合验证本项目的外部 radar adapter。

适合任务：

- RD/RAD 特征提取预研。
- `frames/*.npz` 转换格式验证。
- 雷达目标/语义分割方法学习。

风险：

- 官方说明中完整数据解压后空间约 90GB，RAD tensors 体积更大。
- 没有天气/桥梁标签，不能直接训练本项目的天气或桥梁分类器。

### 优先级 3：RADIATE

理由：

- 明确面向恶劣天气中的 radar perception。
- 包含 fog、rain、snow 等环境。
- 适合写“恶劣天气下雷达感知”的研究背景。

适合任务：

- 天气识别背景调研。
- 以 sequence/weather metadata 作为弱标签做预研。

风险：

- 主要任务是道路参与者检测、跟踪和场景理解，不是天气分类。
- radar image 与本项目 sensing matrix 仍有差异。

### 优先级 4：GLH-Bridge

理由：

- 是桥梁检测方向规模较大的公开数据集。
- 有大量桥梁框标注，适合任务背景和视觉桥梁检测参考。

适合任务：

- 桥梁检测研究背景。
- 说明“桥梁检测是有公开 benchmark 的任务”。
- 可选视觉预训练或桥梁形态先验学习。

风险：

- 数据是 VHR remote sensing image，不是 radar/ISAC sensing。
- 不能与当前 `FeatureExtractor`、`BridgeRecognizer` 直接共用。
- 不能作为 ISAC 桥梁识别效果证明。

## 5. 不建议立刻做的事

不建议一开始就下载全部公开数据集：

- 占用空间大，很多数据集几十 GB 到上百 GB。
- 适配成本高。
- 很可能花大量时间处理格式，而不是推进公司需要的识别功能。

不建议把公开数据集训练结果写成最终成果：

- 公开数据和本地 ISAC 系统分布不同。
- 天气/桥梁标签定义不同。
- 最终系统仍需本地设备采集数据闭环。

## 6. 推荐下一步

先做轻量级外部数据适配层：

```text
datasets/external/
  README.md
  <dataset_name>/
    raw/
    converted/
    notes.md
```

然后选择一个小规模试点：

- 如果优先天气：选 K-Radar 或 RADIATE。
- 如果优先雷达矩阵适配：选 CARRADA。
- 如果优先桥梁背景：先不接入 pipeline，只整理 GLH-Bridge 文献和任务背景。

## 7. 本次调研使用的主要来源

- RADIATE: https://pro.hw.ac.uk/radiate/
- K-Radar: https://github.com/kaist-avelab/K-Radar
- CARRADA: https://github.com/valeoai/carrada_dataset
- RADDet: https://github.com/ZhangAoCanada/RADDet
- CRUW: https://www.cruwdataset.org/
- RADIal: https://github.com/valeoai/RADIal
- RadarScenes: https://radar-scenes.com/
- GLH-Bridge: https://github.com/Luo-Z13/GLH-Bridge-Code
