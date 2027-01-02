# Stage Foundry 3D 舞台资产工坊 AI 协作宪章 (`AGENTS.md`)

> **定位**：`stage_foundry`（独立 3D 舞台与空间语义工坊仓）唯一边界守卫卡。向 `vmd_studio_repo` 单向交付只读静态资产包与米制 `scene_card.json`。

## 1. 物理边界与单向交付铁律

1. **`1.0m` 真米制唯一尺度**：全仓几何、家具坐高（如 `0.470m` 圈椅）、挂点（`MOUNT_*`）与包围盒强制锁定 `unit_scale_m == 1.0`（右手系 `+Y` 向上）。**严禁**在本仓乘入演播厅 `12.5` 倍率（`1.0m × 12.5 -> three_world` 仅由下游演播厅 `_foundry_venue_bridge.py` 单向执行）。
2. **零下游反向耦合**：本仓源码严禁 `import` 或路径硬编码 `vmd_studio_repo`、`char_asset_foundry` 或 `cadence-*`。
3. **静态产物白名单隔离**：对外消费仅通过 `bundles/<stage_id>/` 暴露静态产物（`scene_card.json`、`.glb`、`.mjs`、贴图）；生成源码与 `archetypes/*.json` 严禁作为运行时可执行路由暴露。

## 2. 四大正交物理原语与开放原型架构

- **禁止场景枚举写死**：新增舞台原型一律放入 `archetypes/<archetype_id>.json` 数据驱动定义，禁止在编译核硬编码房间名 `if/elif`。
- **四大正交空间原语（零 `"auto"` 哨兵、零 `NaN/Inf`、零 `*` 通配符）**：
  1. `spatial_envelope`（可走动包络与碰撞边界）
  2. `floor_zone`（地面基准与材质反射参数）
  3. `props[]`（具名刚体道具 `PROP_*` 与解剖挂点 `MOUNT_*`，含 `seat_y_m`、`forward_vec`、`pivot_m`）
  4. `screens[]` / `atmosphere` / `modes{}`（屏幕投射面、雾效光影与多模式 `prop_transforms` / `hide_props`）
- **L2 空间质检门禁**：出包前必过自适应测地线可达性探针、分段视线无遮挡（LOS）探针与靠背法线朝向复核。

## 3. 代码洁净室预算

- 单文件严格 `< 16,384 Bytes`（`< 16 KB`）、`<= 400` 行，纯 `UTF-8 (No BOM) + Unix LF`。
- 提交前必跑全套舞台工坊单测（`17/17+` 全绿），严禁删减物理区间断言骗绿灯。
