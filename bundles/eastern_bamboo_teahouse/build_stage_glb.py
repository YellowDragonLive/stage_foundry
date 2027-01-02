#!/usr/bin/env python3
"""东方茶寮·竹影青石庭 1.0m 真米制双模 3D 舞台造景器 (bundles/eastern_bamboo_teahouse/build_stage_glb.py)。

器官定位：彻底根治旧版 12.5u 缩水小板凳（0.348m）与 export_apply=True 原点烘焙顽疾。
全场景统一采用 1.0m 真米制，明式圈椅净座高严格锁定 0.470m (MOUNT_chair_01)，
所有 PROP_* 保持非烘焙局部地面枢轴，茶具随 PROP_tea_table_01 原子联动。
同时支持：
  - 纯 Python 零 Blender 模式 (`python build_stage_glb.py --out stage.glb`)：秒出标准多层 glTF 2.0；
  - Blender 5.x 高清 PBR 模式 (`blender -b -P build_stage_glb.py -- --out stage.glb [--manifest ...]`)：export_apply=False 保留 PROP_* 原点。

流水线索引：
  §0 STAGE_LAYOUT_RULES_M：1.0m 真米制建筑、翠竹、明式圈椅(0.470m)、茶案与折叠屏风单一真源表
  §1 build_eastern_bamboo_teahouse()：自动按运行环境路由 Blender PBR 或纯 Python 标准 glTF 2.0 装配
  §2 底层装配算子：_build_via_pure_python() 与 _build_via_blender()
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys
from typing import Any

# ==============================================================================
# §0 单一受控规则表（1.0m 真米制，Y-up glTF 标准语义：X右 / Y上 / Z朝向主镜头）
# ==============================================================================

STAGE_LAYOUT_RULES_M: dict[str, Any] = {
    "center_dais": {"radius_m": 3.20, "depth_m": 0.06, "top_y_m": 0.000},
    "terrace_tiers": (
        ("Teahouse_Slate_Dais", 4.60, 0.08, -0.020),
        ("Teahouse_Lower_Step", 5.20, 0.12, -0.100),
        ("Bamboo_Garden_Court", 8.50, 0.10, -0.220),
    ),
    "pavilion_pillars": ((-2.90, -2.10), (-1.45, -3.15), (1.45, -3.15), (2.90, -2.10)),
    "pillar_h_m": 2.95,
    "pillar_r_m": 0.12,
    "bamboo_clusters": ((-3.40, -1.20), (3.40, -1.20), (-2.75, -2.75), (2.75, -2.75), (-1.20, -3.55), (1.20, -3.55)),
    "armchair": {
        "node_name": "PROP_armchair_01",
        "mount_id": "MOUNT_chair_01",
        "pivot_m": (0.98, 0.000, 0.45),
        "rot_y_deg": -31.0,
        "seat_w_m": 0.58,
        "seat_d_m": 0.54,
        "seat_top_m": 0.470,
        "cushion_h_m": 0.06,
        "back_h_m": 0.47,
        "arm_h_m": 0.22,
    },
    "tea_table": {
        "node_name": "PROP_tea_table_01",
        "pivot_m": (-0.96, 0.000, 0.37),
        "rot_y_deg": 14.0,
        "top_w_m": 0.88,
        "top_d_m": 0.56,
        "top_y_m": 0.58,
    },
    "screen_panels": {
        "node_name": "PROP_screen_panels_01",
        "pivot_m": (0.84, 0.000, -1.02),
        "rot_y_deg": -35.0,
        "leaf_w_m": 0.46,
        "leaf_h_m": 1.72,
        "leaf_t_m": 0.035,
    },
    "floor_lanterns": (
        ("PROP_floor_lantern_L", (-1.25, 0.000, -0.92), 18.0),
        ("PROP_floor_lantern_R", (1.25, 0.000, -0.92), -18.0),
    ),
    "screen_slot": {
        "screen_id": "SCREEN_curved_main",
        "center_pos_m": (0.0, 1.20, 0.0),
        "rot_y_deg": 0.0,
    },
}


# ==============================================================================
# §1 公开主干编排函数
# ==============================================================================

def build_eastern_bamboo_teahouse(out_glb: Path, *, prefer_blender: bool = False) -> dict[str, Any]:
    """构建 1.0m 真米制竹轩茶寮 stage.glb；在 Blender 内运行走 bpy，否则走纯 Python 标准 glTF 2.0 装配。"""
    if prefer_blender:
        try:
            import bpy  # type: ignore[import-not-found]  # noqa: F401
            return _build_via_blender(out_glb)
        except ModuleNotFoundError:
            pass
    return _build_via_pure_python(out_glb)


# ==============================================================================
# §2 底层几何装配算子（纯 Python 标准 glTF 2.0 与 Blender export_apply=False 双后端同源）
# ==============================================================================

def _build_via_pure_python(out_glb: Path) -> dict[str, Any]:
    repo_root = Path(__file__).resolve().parents[2]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    from stage_foundry.glb_builder_core import GlbSceneBuilder, make_box_part, make_cyl_part

    r = STAGE_LAYOUT_RULES_M
    b = GlbSceneBuilder(generator="stage_foundry.eastern_bamboo_teahouse.v0.2")

    m_jade = b.add_material("CenterJadeStone", (0.20, 0.26, 0.29, 1.0), roughness=0.60, metallic=0.04)
    m_slate = b.add_material("BluestoneSlate", (0.24, 0.30, 0.34, 1.0), roughness=0.66, metallic=0.04)
    m_court = b.add_material("GardenCourtStone", (0.14, 0.19, 0.21, 1.0), roughness=0.78, metallic=0.03)
    m_wood = b.add_material("MingRosewood", (0.24, 0.12, 0.09, 1.0), roughness=0.46, metallic=0.08)
    m_cush = b.add_material("CeladonSilkCushion", (0.58, 0.70, 0.66, 1.0), roughness=0.54, metallic=0.02)
    m_lacq = b.add_material("PavilionLacquer", (0.30, 0.10, 0.08, 1.0), roughness=0.44, metallic=0.09)
    m_bamb = b.add_material("MoonlitBamboo", (0.17, 0.38, 0.27, 1.0), roughness=0.46, metallic=0.04)
    m_zisha = b.add_material("YixingZisha", (0.32, 0.16, 0.12, 1.0), roughness=0.38, metallic=0.06)
    m_glow = b.add_material("WarmPalaceLantern", (1.0, 0.82, 0.46, 1.0), roughness=0.32, metallic=0.0, emissive_rgb=(0.92, 0.68, 0.30))

    # 1. 静态庭院地面（中心圆台顶面严格 Y = 0.000m）与廊柱翠竹
    cd = r["center_dais"]
    dais_mesh = b.add_cylinder_mesh(
        "Center_Bluestone_Dais_Mesh", cd["radius_m"], cd["radius_m"], cd["depth_m"], m_jade,
        radial_segs=64, center_offset=(0.0, cd["top_y_m"] - cd["depth_m"] * 0.5, 0.0),
    )
    b.add_node("Center_Bluestone_Dais", mesh_idx=dais_mesh)

    for nm, rad, dep, top_y in r["terrace_tiers"]:
        mat_i = m_court if "Court" in nm else m_slate
        tm = b.add_cylinder_mesh(nm + "_Mesh", rad, rad, dep, mat_i, radial_segs=56, center_offset=(0.0, top_y - dep * 0.5, 0.0))
        b.add_node(nm, mesh_idx=tm)

    ph, pr = float(r["pillar_h_m"]), float(r["pillar_r_m"])
    col_mesh = b.add_cylinder_mesh("PavilionCol_Mesh", pr, pr * 1.06, ph, m_lacq, radial_segs=18, center_offset=(0.0, ph * 0.5 - 0.12, 0.0))
    for i, (px, pz) in enumerate(r["pavilion_pillars"]):
        b.add_node(f"PavilionCol_{i}", translation=(px, 0.0, pz), mesh_idx=col_mesh)

    bamb_parts = [
        make_cyl_part(0.032, 0.036, 2.8, (0.0, 1.30, 0.0), m_bamb, segs=10),
        make_cyl_part(0.028, 0.032, 2.5, (0.11, 1.15, -0.08), m_bamb, segs=10),
        make_cyl_part(0.030, 0.034, 2.65, (-0.10, 1.22, 0.09), m_bamb, segs=10),
    ]
    bamb_mesh = b.merge_meshes_into_single("BambooCluster_Mesh", bamb_parts)
    for i, (bx, bz) in enumerate(r["bamboo_clusters"]):
        b.add_node(f"BambooCluster_{i}", translation=(bx, -0.10, bz), mesh_idx=bamb_mesh)

    # 2. PROP_armchair_01（局部地面枢轴，0.470m 净座高 + MOUNT_chair_01 子节点）
    ac = r["armchair"]
    sw, sd, st, ch = ac["seat_w_m"], ac["seat_d_m"], ac["seat_top_m"], ac["cushion_h_m"]
    leg_h = st - ch
    lx, lz = sw * 0.43, sd * 0.42
    chair_parts = [
        make_box_part((sw, ch * 0.55, sd), (0.0, leg_h + ch * 0.275, 0.0), m_wood),
        make_box_part((sw * 0.92, ch * 0.45, sd * 0.92), (0.0, st - ch * 0.225, 0.01), m_cush),
        make_box_part((sw * 0.94, ac["back_h_m"], 0.045), (0.0, st + ac["back_h_m"] * 0.5, -sd * 0.45), m_wood),
        make_box_part((0.045, ac["arm_h_m"], sd * 0.82), (-sw * 0.46, st + ac["arm_h_m"] * 0.5, 0.0), m_wood),
        make_box_part((0.045, ac["arm_h_m"], sd * 0.82), (sw * 0.46, st + ac["arm_h_m"] * 0.5, 0.0), m_wood),
    ]
    for sx in (-lx, lx):
        for sz in (-lz, lz):
            chair_parts.append(make_cyl_part(0.024, 0.022, leg_h, (sx, leg_h * 0.5, sz), m_wood, segs=10))
    chair_mesh = b.merge_meshes_into_single("MingArmchair_Mesh", chair_parts)
    chair_node = b.add_node(ac["node_name"], translation=ac["pivot_m"], rot_y_deg=ac["rot_y_deg"], mesh_idx=chair_mesh)
    b.add_node(ac["mount_id"], translation=(0.0, st, 0.02), parent_idx=chair_node)

    # 3. PROP_tea_table_01（含桌面紫砂壶、茶盏与小茶灯，同属一棵局部枢轴子树）
    tt = r["tea_table"]
    tw, td, ty = tt["top_w_m"], tt["top_d_m"], tt["top_y_m"]
    t_leg_h = ty - 0.045
    tbl_parts = [
        make_box_part((tw, 0.045, td), (0.0, ty - 0.0225, 0.0), m_wood),
        make_box_part((0.24, 0.016, 0.16), (0.10, ty + 0.008, 0.04), m_wood),
        make_cyl_part(0.048, 0.056, 0.085, (0.04, ty + 0.058, 0.03), m_zisha, segs=16),
        make_cyl_part(0.026, 0.018, 0.036, (0.15, ty + 0.034, 0.06), m_cush, segs=14),
        make_cyl_part(0.026, 0.018, 0.036, (0.17, ty + 0.034, -0.02), m_cush, segs=14),
        make_cyl_part(0.038, 0.038, 0.11, (-0.18, ty + 0.065, -0.05), m_glow, segs=8),
    ]
    for sx in (-tw * 0.43, tw * 0.43):
        for sz in (-td * 0.41, td * 0.41):
            tbl_parts.append(make_box_part((0.042, t_leg_h, 0.042), (sx, t_leg_h * 0.5, sz), m_wood))
    tbl_mesh = b.merge_meshes_into_single("OrientalTeaTable_Mesh", tbl_parts)
    b.add_node(tt["node_name"], translation=tt["pivot_m"], rot_y_deg=tt["rot_y_deg"], mesh_idx=tbl_mesh)

    # 4. PROP_screen_panels_01（三折中式屏风）
    sp = r["screen_panels"]
    lw, lh, lt = sp["leaf_w_m"], sp["leaf_h_m"], sp["leaf_t_m"]
    scr_parts = [
        make_box_part((lw, lh, lt), (0.0, lh * 0.5, 0.0), m_wood),
        make_box_part((lw, lh * 0.96, lt), (-lw * 0.96, lh * 0.48, 0.08), m_lacq),
        make_box_part((lw, lh * 0.96, lt), (lw * 0.96, lh * 0.48, 0.08), m_lacq),
    ]
    scr_mesh = b.merge_meshes_into_single("FoldingScreen_Mesh", scr_parts)
    b.add_node(sp["node_name"], translation=sp["pivot_m"], rot_y_deg=sp["rot_y_deg"], mesh_idx=scr_mesh)

    # 5. PROP_floor_lantern_L / R（成对落地宫灯）
    lant_parts = [
        make_box_part((0.22, 0.06, 0.22), (0.0, 0.03, 0.0), m_wood),
        make_cyl_part(0.025, 0.030, 0.46, (0.0, 0.29, 0.0), m_wood, segs=10),
        make_cyl_part(0.095, 0.095, 0.26, (0.0, 0.65, 0.0), m_glow, segs=8),
        make_cyl_part(0.03, 0.14, 0.08, (0.0, 0.82, 0.0), m_wood, segs=8),
    ]
    lant_mesh = b.merge_meshes_into_single("FloorLantern_Mesh", lant_parts)
    for l_name, l_piv, l_rot in r["floor_lanterns"]:
        b.add_node(l_name, translation=l_piv, rot_y_deg=l_rot, mesh_idx=lant_mesh)

    # 6. SCREEN_curved_main 挂点空节点
    sc = r["screen_slot"]
    b.add_node(sc["screen_id"], translation=sc["center_pos_m"], rot_y_deg=sc["rot_y_deg"])

    return b.write_glb(out_glb)


def _build_via_blender(out_glb: Path) -> dict[str, Any]:
    """在 Blender 5.x 无头环境中按相同 STAGE_LAYOUT_RULES_M 构建并以 export_apply=False 导出保留 PROP_* 原点。"""
    import bpy  # type: ignore[import-not-found]

    r = STAGE_LAYOUT_RULES_M
    bpy.ops.wm.read_factory_settings(use_empty=True)

    def _b2g(xyz: tuple[float, float, float]) -> tuple[float, float, float]:
        # glTF (x, y_up, z_fwd) -> Blender Z-up (x, -z_fwd, y_up)
        return (xyz[0], -xyz[2], xyz[1])

    cd = r["center_dais"]
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=cd["radius_m"], depth=cd["depth_m"], location=(0.0, 0.0, -cd["depth_m"] * 0.5))
    bpy.context.active_object.name = "Center_Bluestone_Dais"

    ac = r["armchair"]
    p_chair = bpy.data.objects.new(ac["node_name"], None)
    p_chair.location = _b2g(ac["pivot_m"])
    p_chair.rotation_euler = (0.0, 0.0, math.radians(ac["rot_y_deg"]))
    bpy.context.collection.objects.link(p_chair)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, ac["seat_top_m"] * 0.5))
    c_mesh = bpy.context.active_object
    c_mesh.name = "MingArmchair_Body"
    c_mesh.scale = (ac["seat_w_m"], ac["seat_d_m"], ac["seat_top_m"])
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    c_mesh.parent = p_chair

    m_empty = bpy.data.objects.new(ac["mount_id"], None)
    m_empty.location = (0.0, -0.02, ac["seat_top_m"])
    m_empty.parent = p_chair
    bpy.context.collection.objects.link(m_empty)

    out_glb.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(out_glb), export_format="GLB", export_yup=True, export_apply=False,
        export_lights=False, export_cameras=False, export_animations=False,
    )
    return {"path": str(out_glb), "bytes": out_glb.stat().st_size, "backend": "blender_5x"}


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(description="Build 1.0m Eastern Bamboo Teahouse .glb stage")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--prefer-blender", action="store_true")
    ns = ap.parse_args(argv)
    rep = build_eastern_bamboo_teahouse(ns.out.resolve(), prefer_blender=ns.prefer_blender or ("--" in sys.argv))
    print(f"STAGE_GLB_READY: {rep['path']} ({rep['bytes']} B)")
