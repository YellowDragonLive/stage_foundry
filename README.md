# stage_foundry — 独立 3D 舞台资产工坊与自包含场景包库

100% 独立运行的 3D 舞台资产工坊、360° 无缝环景构建器、空间几何安检台与自包含场景包（Stage Bundle）检索库。与下游演播厅渲染宿主物理隔离，仅通过只读检索契约（`vmd_scene_card.v1` / `vmd_scene_index.v1`）与 StageHost SDK v1 模块规范单向交付资产。

## 目录结构

- `stage_foundry/`：高内聚 Python 资产工坊包与内生空间探针（单文件均 `< 16 KB`，遵循 `§0 规则表 -> §1 主干编排 -> §2 底层算子` 首屏倒金字塔）：
  - `_pano_io.py`：4800×640 标准环景画幅常量、参数校验、输出目录防越界与 360° 首尾接缝 MAE 度量。
  - `pano_tools.py`：4 段远景柔焦无缝环景构建（`build_nature_panoramas`）、7 种自然光影调色算子，以及覆盖全库 8 套舞台的贴图命名规格真源 `BUNDLE_PANO_SPECS`（`build_bundle_panoramas`）。
  - `anchored_pano.py`：非克隆同址四季锚定环景构建与山脊梯度像素锁对齐测尺（`build_anchored_panos` / `measure_ridge_alignment` / `extract_ridge_y`）。
  - `indexer.py`：`vmd_scene_card.v1` 契约校验、`STAGE_META` 交叉核验、L1 沙盒静态安检（`audit_bundle_self_contained`）与确定性 `scene_index.json` 生成。
  - `stage_probe.mjs`：本仓内生 L2 无头 Three.js 空间探针（无需外部主仓，原位检验 `import` 零预载副作用、5 点 `Y=0.000m` 脚底接地射线、`R<=2.8m` 舞池净空、`<=250k` 三角面预算、帧确定性与 `dispose()` 显存完整释放）。
  - `preview_server.py`：零构建本地 3D 试景服务，内置 **1.65m 标准舞者比例尺线框、`R=2.8m` 净空环与 5 点接地十字标尺**。
  - `cli.py`：统一命令行入口（`index` / `list` / `build-pano` / `build-anchored` / `lint` / `preview`）。
- `bundles/<stage_id>/`：8 套零跨包依赖的自包含 3D 自然舞台包：
  - `stage.mjs`：StageHost SDK v1 模块（首屏倒金字塔结构），仅通过 `new URL('./textures/...', import.meta.url).href` 按需引用同包贴图，支持完整几何/材质/贴图 `dispose()` 回收。
  - `scene_card.json`：`vmd_scene_card.v1` 结构化场景卡片。
  - `textures/`（本地生成，**已被 `.gitignore` 忽略**）：4800×640 无缝 `.jpg` 环景贴图。
- `scene_index.json`：由 `python -m stage_foundry index` 生成的确定性全库场景索引（`vmd_scene_index.v1`）。
- `tests/test_stage_foundry.py`：索引契约、贴图规格闭环、沙盒安全拦截、双层几何探针与试景服务单测套件。

## 快速开始（100% 独立运行，无需主仓环境）

```bash
# 安装轻量依赖（仅需 numpy 与 Pillow）
pip install -e .

# 1. 扫描 bundles/ 并重建确定性 scene_index.json
python -m stage_foundry index --json

# 2. 按季节或亮度带检索舞台包
python -m stage_foundry list
python -m stage_foundry list --season winter --json

# 3. 按舞台包 ID 一键生成严格匹配 stage.mjs 命名的无缝环景贴图（自动映射前缀与预设）
python -m stage_foundry build-pano --bundle winter_rime_snow_gorge --src raw_plates/winter.png --json

# 4. 构建非克隆同址四季 4800×640 锚定环景
python -m stage_foundry build-anchored --spring raw_plates/spring.png --out-dir bundles/four_seasons_anchored_valley/textures --json

# 5. 运行本仓独立双层安检（L1 纯 Python 契约沙盒 + L2 内生 Node Three.js 几何探针）
python -m stage_foundry lint --all --strict
# 若 three 安装在自定义 node_modules 目录，可通过 NODE_PATH 指定：
# NODE_PATH=/path/to/node_modules python -m stage_foundry lint --all --strict --require-three --json

# 6. 启动带 1.65m 舞者比例尺的本地浏览器 3D 独立试景台
python -m stage_foundry preview --port 8765
```

## 运行单元测试

同时兼容 `pytest` 与 Python 标准库 `unittest`：

```bash
python -m pytest tests/test_stage_foundry.py -v
# 或在无 pytest 的精简环境中直接执行：
python -m unittest discover -s tests -v
```

## 零二进制与零硬编码路径红线

本仓库 `.gitignore` 全局拦截所有 `.jpg`、`.jpeg`、`.png`、`.webp`、`.glb`、`.mp4`、`.zip` 及 `raw_plates/` 等二进制资产；远端仅追踪 `.py`、`.mjs`、`.json`、`.md`、`.toml` 与 `.gitignore` 纯文本文件，且严禁在源码或文档中写入任何本机盘符绝对路径。提交前请执行 `git status -s` 复核工作区干净度。
