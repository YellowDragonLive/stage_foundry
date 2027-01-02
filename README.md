# stage_foundry v0.3 — 双轨独立 3D 舞台资产工坊（代码多变轨 + CC0 藏品少变轨）

100% 独立运行的 3D 舞台资产工坊，采用 **`procedural_mutable`（代码构建·高可变轨）** 与 **`curated_static`（CC0 免费 3D 资源搜集·少变写实轨）** 双轨物种分治架构。统一锁定 **`1.0m` 真米制**，通过静态拍平的只读卡带契约（`vmd_scene_card.v1` / `vmd_scene_index.v1`）向演播厅单向交付资产。

## 核心架构与目录结构

- `archetypes/*.json`：**开放式场景原型注册表（零代码枚举写死，无限可增）**。支持 `extends` 原型继承（深度 `<= 4` + 循环继承阻断）；在仓库根目录下放入任意新 `.json` 或从调好的场景运行 `save-archetype` 即可扩展新范式（如榻榻米茶室、狭长地铁车厢、高脚吧台、石阶广场、太空舱）。`extends` 仅在造景打包期（`init` / `build-card`）静态拍平进 `scene_card.json`，`index` 与下游主仓永不回读 `archetypes/`。
- `stage_foundry/`：高内聚 Python 资产工坊与内生空间探针（单文件均严格 `< 16 KB` 且 `<= 400 行`，遵循 `§0 规则表 -> §1 主干编排 -> §2 底层算子` 首屏倒金字塔）：
  - `primitives.py`：4 大正交物理原语（`spatial_envelope` / `floor_zone` / `props` / `screens + modes`）纯数学校验核、开放 `ergo_profile` 座高区间解析、Python `bool` 伪装 `1.0` 拦截与 `.glb` 12B 魔数头检验。
  - `archetypes.py`：开放原型扫描、`extends` 继承链拍平与 `save_archetype` 原子防覆盖反向沉淀。
  - `glb_builder_core.py` & `glb_inspector.py`：纯 Python `1.0m` 二进制 glTF 2.0 几何装配器、节点树世界矩阵探针与冷启动 `.glb` 缺失双门禁延迟自愈。
  - `card_builder.py`：`init` 一键开荒脚手架与 `build-card` 无损增量拍平编译器（重扫 `.glb` 几何时自动保留手写 `modes{}` 与 `ergo_profile`）。
  - `indexer.py`：`vmd_scene_card.v1` 契约校验、拍平后 `PROP_*` 引用完整性核验、L1 沙盒静态安检与确定性 `scene_index.json` 生成。
  - `stage_probe.mjs` & `glb_probe.mjs`：本仓内生 L2 无头 Three.js 空间探针（自适应 `disc/rect + elevation_m` 五点测地、`PROP_*` 非烘焙局部枢轴检查、分段高度自适应头/胸/膝视线 LOS 射线、帧确定性与 `dispose()` 显存释放）。
  - `preview_server.py`：零构建本地 3D 试景台，支持 `.mjs` 与 `.glb` 舞台、**顶部 `modes` 实时按钮切换与坐/跪/高脚/1.65m 站姿自适应线框小人**。
  - `pano_tools.py` & `anchored_pano.py` & `_pano_io.py`：4800×640 四段柔焦与非克隆同址四季无缝 360° 环景构建器。
  - `asset_search.py` & `glb_calibrator.py` & `_cli_assets.py`：**v0.3 藏品少变轨核心**——免密钥检索 Poly Haven `CC0` 3D 精模/实拍 HDRI/扫描 PBR 材质、生成可视化选款画册 HTML、将拆分 `.gltf+.bin` 标定为 `1.0m` 真米制非烘焙 `PROP_*/MOUNT_*` 单文件 `stage.glb` 并写出纯文本 `cc0_lock.json` 锁单。
  - `cli.py`：统一命令行入口（`search` / `curate` / `archetypes` / `init` / `build-card` / `save-archetype` / `index` / `list` / `build-pano` / `build-anchored` / `lint` / `preview`）。
- `bundles/<stage_id>/`：自包含舞台包（含 10 套全景自然/演播舞台包，以及 `eastern_bamboo_teahouse`、`cathedral_bell_plaza`、三风格室内大教堂 `gothic_cathedral_sanctuary` 与三风格王室城堡大厅 `royal_castle_throne_hall` 1.0m 真米制软配置标杆包）。

## 快速开始（100% 独立运行，无需主仓环境）

```bash
# 0. 【v0.3 藏品少变轨】搜索 CC0 精模/HDRI 生成可视化选款画册，并一键标定上架
python -m stage_foundry search "chandelier" --kind models --sheet artifacts/search_sheets/chandeliers.html
python -m stage_foundry curate curated_imperial_salon --from-lock

# 1. 查看当前开放场景原型库（含基础母版）
python -m stage_foundry archetypes --include-abstract

# 2. 一键开荒新 1.0m 真米制舞台包（可套用任意开放原型，也可不传 --archetype 自由开荒）
python -m stage_foundry init my_tatami_stage --archetype tatami_low_teahouse

# 3. 调整 Blender/Python 生成脚本后，重扫 .glb 几何并静态拍平写出 scene_card.json（保留手写 modes{}）
python -m stage_foundry build-card eastern_bamboo_teahouse --auto-build-glb --json

# 4. 将调好的舞台反向沉淀为新的可复用原型（无限扩充 archetypes/*.json）
python -m stage_foundry save-archetype eastern_bamboo_teahouse --as my_courtyard_v2

# 5. 重建全库确定性索引并运行 L1 + L2 双层空间/视线探针
python -m stage_foundry index
NODE_PATH=/path/to/node_modules python -m stage_foundry lint --all --strict --require-three --require-glb

# 6. 启动本地浏览器 3D 试景台（点按顶部按钮 1 秒切换 seated_chat / dance_clear 等模式）
python -m stage_foundry preview --port 8765
```

## 运行单元测试

同时兼容 `pytest` 与 Python 标准库 `unittest`：

```bash
python -m pytest -v
# 或零第三方测试框架环境直接运行：
python -m unittest discover -s tests -v
```

## 零二进制与零硬编码路径红线

`.gitignore` 全局拦截 `*.glb`、`*.jpg`、`*.png`、`*.webp`、`*.mp4`、`*.zip` 等二进制资产；远端仅追踪纯文本代码与元数据（`.py`/`.mjs`/`.json`/`.md`/`.toml`），严禁写入任何本机盘符绝对路径。
