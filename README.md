# stage_foundry — 3D 舞台资产工坊与场景库

独立拆建的 VMD Studio 3D 舞台资产工坊、360° 无缝环景构建工具与自包含场景包（Stage Bundle）检索库（与 `vmd_studio_repo` 演播厅渲染运行时解耦）。

## 目录结构

- `stage_foundry/`：纯 Python 舞台资产工坊包（倒金字塔 `§0/§1/§2` 结构）：
  - `pano_tools.py`：4 段远景柔焦无缝环景构建（`build_nature_panoramas`）与非克隆同址四季锚定环景构建 + 山脊对齐度量（`build_anchored_panos` / `measure_ridge_alignment`）。
  - `indexer.py`：`vmd_scene_card.v1` 契约校验、零 `../textures/` 路径泄漏安检与确定性 `scene_index.json` 生成。
  - `cli.py`：统一命令行入口（`index` / `list` / `build-anchored` / `build-pano` / `lint`）。
- `bundles/<stage_id>/`：自包含 3D 舞台包，每个目录包含：
  - `stage.mjs`：StageHost SDK v1 模块，仅通过 `new URL('./textures/...', import.meta.url).href` 引用同包贴图（零 `../textures/` 跨目录泄漏）。
  - `scene_card.json`：`vmd_scene_card.v1` 结构化场景卡片（季节、延时支持、氛围标签、亮度带、视觉锚点、主题列表）。
  - `textures/`（本地隔离，**已 `.gitignore` 忽略**）：4800×640 无缝 360° 环景 `.jpg` 贴图，供本地 GPU 渲染挂载。
- `scene_index.json`：由 `python -m stage_foundry index` 生成的确定性全库场景索引（`vmd_scene_index.v1`）。
- `tests/`：索引契约、防路径泄漏与环景无缝拼接单元测试。

## 跨仓几何安检指向（`VMD_STUDIO_REPO`）

`stage_foundry lint` 命令委托调用演播厅仓库的纯 Node 几何与安全安检门（`scripts/lint_3d_stage.mjs`），不硬拷贝渲染引擎源码。运行前可通过环境变量指向本地 `vmd_studio_repo`：

```powershell
$env:VMD_STUDIO_REPO = "X:\ai_tool\vmd_studio_repo"
$PY = "X:\ai_tool\vmd_studio_repo\backend\.venv\Scripts\python.exe"

& $PY -m stage_foundry lint bundles/four_seasons_anchored_valley/stage.mjs --strict --json
```

## CLI 常用命令

复用演播厅虚拟环境即可运行，无需新建 venv：

```powershell
$PY = "X:\ai_tool\vmd_studio_repo\backend\.venv\Scripts\python.exe"

# 1. 扫描 bundles/ 并重建确定性 scene_index.json
& $PY -m stage_foundry index --json

# 2. 按季节/亮度带列出可用舞台
& $PY -m stage_foundry list
& $PY -m stage_foundry list --season spring --json

# 3. 构建非克隆同址四季 4800x640 无缝环景
& $PY -m stage_foundry build-anchored --spring raw_plates/spring.png --out-dir bundles/four_seasons_anchored_valley/textures --json

# 4. 构建纯自然 4 段远景柔焦 360° 环景（3 主题）
& $PY -m stage_foundry build-pano --src raw_plates/autumn.png --prefix autumn_gorge --preset autumn --out-dir bundles/autumn_maple_ginkgo_stream/textures --json

# 5. 运行单个舞台严格几何安检
& $PY -m stage_foundry lint bundles/four_seasons_anchored_valley/stage.mjs --strict --json
```

## 运行单元测试

```powershell
$PY = "X:\ai_tool\vmd_studio_repo\backend\.venv\Scripts\python.exe"
& $PY -m pytest tests/test_stage_foundry.py -v
```

## 零二进制误提红线

本仓库 `.gitignore` 全局拦截所有 `.jpg`、`.jpeg`、`.png`、`.webp`、`.glb`、`.mp4` 及 `raw_plates/` 等大体积二进制资产，GitHub 远端仅追踪 `.py`、`.mjs`、`.json`、`.md`、`.toml` 与 `.gitignore` 纯文本资产。提交前请务必执行 `git status -s` 核验零二进制文件进入暂存区或未追踪列表。
