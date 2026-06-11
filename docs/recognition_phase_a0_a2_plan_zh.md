# Recognition Phase A0-A2 执行计划

## 目标

在不依赖硬件的情况下，完成天气/桥梁识别分支的第一批工程地基：

- `recognition` 可在 `D:\isac\recognition` 与 `D:\isac\OpenISAC` 并列目录结构下运行。
- 数据集 schema 明确，后续采集真实数据时格式稳定。
- 已记录 session 可导出为 `features.csv`，为传统机器学习训练做准备。

## 文件变更

- 修改 `openisac_recognition/protocol_adapter.py`
  - 增加 `OPENISAC_ROOT` 环境变量支持。
  - 保留兼容旧目录结构的 fallback。
- 新增 `docs/dataset_schema_zh.md`
  - 定义 session、labels、manifest、frame npz、feature csv 字段。
- 新增 `tools/export_features.py`
  - 从 session manifest 导出 frame/window 特征 CSV。
  - 优先使用 manifest 中已保存的 `result.features`。
  - 缺失 result 时从 `.npz` 重新计算。
- 修改 `README.md`
  - 更新当前目录结构下的运行命令。
  - 增加 `OPENISAC_ROOT`、数据采集和特征导出说明。

## 验收命令

```powershell
cd D:\isac\recognition
$env:OPENISAC_ROOT='D:\isac\OpenISAC'
python tools\self_check.py
python tools\export_features.py --session-dir <session_dir> --output reports\features.csv
```

`self_check.py` 应输出：

```text
recognition self-check passed
```

