# 外部矩阵数据轻量适配器使用说明

## 1. 作用

`tools\external_adapters\convert_matrix_directory.py` 用于把外部公开数据集中抽取出来的小规模雷达矩阵样本转换成当前 ISAC recognition 工程统一的数据集格式。

它不负责下载公开数据集，也不负责解析所有公开数据集的复杂原始格式。它只做一件事：

```text
外部 .npy / .npz 矩阵文件
  -> labels.json
  -> source_metadata.json
  -> manifest.jsonl
  -> frames/*.npz
  -> validate/export/train/compare 工具链
```

这样后续 K-Radar、CARRADA、RADIATE 等专用 adapter 可以先把原始数据读成 numpy 矩阵，再复用这层统一写盘逻辑。

## 2. 输入要求

输入目录中放 `.npy` 或 `.npz` 文件：

```text
datasets/external/demo_matrix/raw/
  demo_rd_000.npy
  demo_rd_001.npz
```

支持：

- 2D matrix：直接保存为当前 sensing matrix。
- 3D/4D tensor：通过 `--keep-axes` 和 `--reducer` 投影为 2D matrix。

`.npz` 默认读取 `matrix` 字段；如果字段名不同，可以用 `--matrix-key` 指定。

## 3. 基本命令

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
  --source-url local_demo `
  --license internal_demo `
  --overwrite
```

输出：

```text
datasets/external/demo_matrix/converted/
  sessions/
    demo_matrix_clear_001/
      labels.json
      source_metadata.json
      manifest.jsonl
      frames/
        frame_0000000000_ch0.npz
        frame_0000000001_ch0.npz
```

## 4. 4D tensor 投影

如果输入是 4D tensor，例如：

```text
shape = (doppler, range, azimuth, elevation)
```

可以保留其中两个轴，其他轴用 `max/sum/mean` 聚合：

```powershell
python tools\external_adapters\convert_matrix_directory.py `
  --input-dir datasets\external\k_radar\raw_sample `
  --output-dir datasets\external\k_radar\converted `
  --dataset-name k_radar `
  --session-name k_radar_fog_sample_001 `
  --weather-label fog `
  --bridge-present unknown `
  --scene-type road `
  --site external_k_radar `
  --keep-axes 2,3 `
  --reducer max `
  --overwrite
```

注意：`--keep-axes` 的真实含义必须根据外部数据集的 tensor 轴定义来填写。不要在不了解轴定义的情况下把指标写进论文。

## 5. 转换后校验

```powershell
python tools\validate_dataset.py `
  --dataset-dir datasets\external\demo_matrix\converted `
  --output reports\demo_matrix_external_validation.md
```

应看到类似：

```text
PASS datasets\external\demo_matrix\converted\sessions\demo_matrix_clear_001 frames=2 errors=0 warnings=0
```

## 6. 导出特征

```powershell
python tools\export_features.py `
  --dataset-dir datasets\external\demo_matrix\converted `
  --output reports\demo_matrix_external_features.csv
```

导出的 CSV 可以进入后续训练或对比流程，但要注意：

- 外部数据只用于适配器验证和方法预研。
- 不要把外部数据结果写成当前 ISAC 系统真实性能。
- 最终性能仍需要本地 ISAC sensing 数据。

## 7. 与公开数据集的关系

### CARRADA

CARRADA 若能抽取 RD/RA/RAD view，可以先保存为 `.npy/.npz`，再调用本适配器。

当前已新增 CARRADA 小样本包装脚本：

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

这个脚本本质上复用 `convert_matrix_directory.py`，但会自动写入 CARRADA 的来源、许可和 `carrada_view` 元数据。

### K-Radar

K-Radar 是 4D radar tensor，需要根据官方轴定义选择投影方式。第一阶段建议只转换极小样本。

当前已提供 K-Radar 小样本包装脚本：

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

默认假设输入 tensor 轴顺序为：

```text
RAED=(range, azimuth, elevation, doppler)
```

其中 `range_doppler` 会保留 range 和 doppler 两个轴，并对 azimuth/elevation 做
`max` 聚合。这个投影只用于把外部 4D radar 数据接入当前二维特征链路，不代表真实
ISAC sensing 矩阵。

### RADIATE

RADIATE 的 radar image 可尝试保存为二维矩阵后接入，但天气标签要根据 sequence metadata 谨慎映射。

### GLH-Bridge

GLH-Bridge 是遥感图像桥梁检测数据，不建议使用本适配器进入当前 radar pipeline。

## 8. 当前 demo 文件

当前仓库中已生成一个本地 demo：

```text
datasets/external/demo_matrix/raw/
datasets/external/demo_matrix/converted/
reports/demo_matrix_external_validation.md
reports/demo_matrix_external_features.csv
```

该 demo 只用于验证适配器工程链路，不对应真实公开数据集。
