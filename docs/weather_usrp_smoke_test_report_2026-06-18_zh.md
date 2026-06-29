# 天气识别分支 USRP 硬件闭环测试记录

## 1. 测试结论

本轮 `weather_recognition` 分支已经完成 USRP 主机上的最小硬件闭环。

本轮结果证明：

```text
OpenISAC sensing UDP 输出
  -> recognition 侧接收与解析
  -> 天气识别服务输出 JSON/JSONL
  -> 真实 session 录制
  -> 数据集校验
  -> 特征导出
```

上述链路已经跑通。

注意：本轮测试不证明天气分类准确率，只证明天气识别分支已经具备真实数据采集和后续训练模型的工程基础。

---

## 2. 测试环境

- 远端主机：连通 USRP 的 Ubuntu 主机
- 远端代码路径：`/home/user/recognition`
- OpenISAC sensing UDP：`127.0.0.1:8888`
- 当前任务分支：`weather_recognition`
- 天气标签：`clear`
- 标签来源：`manual`
- session 名称：`weather_clear_siteA_001`

---

## 3. 已完成项目

本轮远端 Agent 回传的完成项如下：

```text
self_check 通过
OpenISAC sensing UDP 已输出到 127.0.0.1:8888
run_recognition_service 收到 10 帧
生成 reports/weather_latest.json
生成 reports/weather_smoke.jsonl
weather_smoke.jsonl 共 10 行
录制 clear 天气短 session
session 为 weather_clear_siteA_001
录制 64 帧
validate_dataset 通过
export_features 通过
生成 reports/weather_clear_siteA_features.csv
weather_clear_siteA_features.csv 共 65 行
```

`reports/weather_clear_siteA_features.csv` 的 65 行表示：

```text
1 行表头
64 行帧级特征
```

---

## 4. 本轮成功判据

本轮最小目标已经完成：

| 检查项 | 结果 |
| --- | --- |
| `self_check.py` | 通过 |
| sensing UDP | 可用 |
| 实时服务收帧 | 10 帧 |
| `weather_latest.json` | 已生成 |
| `weather_smoke.jsonl` | 已生成，10 行 |
| 短 session 录制 | 已完成 |
| session 帧数 | 64 帧 |
| `validate_dataset.py` | 通过 |
| `export_features.py` | 通过 |
| features.csv 行数 | 65 行 |

---

## 5. 异常与处理记录

### 5.1 远端 Git 状态不可用

远端 `/home/user/recognition` 是从 Windows worktree 拷贝过去的目录，其中 `.git` 指向了 Windows 路径 `D:/...`。

因此远端 Ubuntu 主机上 `git status` 不可用。

处理建议：

```text
远端仅作为运行与采集环境；
本地 D:\isac\worktrees\weather 仍作为 Git 管理和开发环境。
```

后续如果需要在远端使用 Git，应通过 `git clone` 正式克隆仓库，而不是直接拷贝带 `.git` 指针的 worktree。

### 5.2 缺失 `openisac_recognition.models`

远端首次运行 `tools/run_recognition_service.py` 时出现：

```text
ModuleNotFoundError: No module named 'openisac_recognition.models'
```

原因：

```text
run_recognition_service.py 引用了 ClassicalModelRecognizer；
但 weather_recognition 分支缺少 openisac_recognition.models 模块。
```

处理：

```text
按开发端方案补成包目录版：

openisac_recognition/
  models/
    __init__.py
    classical.py
```

处理后远端已验证：

```text
import 通过
self_check 通过
```

本地开发端也已修正 `.gitignore`，避免 `openisac_recognition/models/` 被顶层 `models/` 忽略规则误忽略。

---

## 6. 结果解释

本轮测试说明天气识别分支已经具备以下能力：

1. 可以接入 OpenISAC sensing UDP。
2. 可以解析 sensing 帧。
3. 可以输出天气识别结果文件。
4. 可以录制真实数据 session。
5. 可以校验数据集结构。
6. 可以导出帧级特征。

但本轮仍不能说明：

1. 天气识别模型已经准确。
2. `clear` 与其他天气类别可以被可靠区分。
3. 当前启发式 baseline 具备可发表或可交付的识别精度。

当前阶段的正确表述是：

```text
天气识别分支已经完成 USRP 实机最小闭环，
具备继续采集真实天气数据和训练模型的基础。
```

---

## 7. 下一步建议

下一阶段建议不要急着训练正式模型，而是先扩充真实天气数据。

建议采集顺序：

```text
clear 多 session
light_rain 多 session
heavy_rain 多 session
fog 可选
snow_or_sleet 可选
```

每个 session 应记录：

```text
weather_label
weather_source
site
采集时间
设备位置
OpenISAC 参数
是否有视频或人工备注
```

建议近期目标：

```text
每类天气至少 3 个 session；
每个 session 至少 64 到 256 帧；
先做特征分布分析，再考虑训练 classical model。
```

