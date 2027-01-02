"""王室白金大理石宫殿 (royal_castle_throne_hall) 13 件非烘焙 PROP_* 道具装配算子。

器官定位：聚焦「24K 黄金装饰 + 白色雕花大理石墩子」皇室美学，装配高背黄金王座、御阶前导
白色大理石鎏金大方墩（PROP_marble_pedestal_L/R）、白金路易十六沙龙椅、白玉金腿晚宴桌、
白玉墩礼仪铠甲、7 枝纯金宫廷烛台与大理石玫瑰金瓮（严格 < 12 KB 且所有网格名 Mesh_*）。

流水线索引：
  §0 受控说明：坐标由 build_stage_glb.py §0 LAYOUT 注入，13 件道具在 default 全显模式下两两零穿模
  §1 add_throne_and_salon_props（黄金王座 + 2 白金沙龙椅，含 3 处 MOUNT_*）
  §2 add_banquet_guards_and_ceremony_props（晚宴桌、宣讲台、白玉墩骑士、7 枝金烛台、御阶大理石方墩与玫瑰金瓮）
"""
from __future__ import annotations

from typing import Any

from _castle_geom import add_box, add_cyl, add_marble_pedestal_block
from stage_foundry.glb_uv_pack import TexturedGlbBuilder

# §0 受控说明：全部道具坐标与旋转由 build_stage_glb.py §0 LAYOUT 注入 -----------


# §1 黄金王座与白金路易十六沙龙椅（含 3 处解剖挂点 MOUNT_*） -----------------
def add_throne_and_salon_props(
    b: TexturedGlbBuilder, m: dict[str, int], layout: dict[str, Any], t: float
) -> None:
    mb, vl, gd = m["DaisIvoryMarble"], m["RoyalVelvet"], m["GildedGold"]
    tp: list = []
    add_box(tp, gd, (1.20, 0.14, 0.94), (0.0, 0.07, 0.0), t)
    add_box(tp, mb, (1.06, 0.28, 0.78), (0.0, 0.28, 0.02), t)
    add_box(tp, vl, (0.94, 0.12, 0.72), (0.0, 0.44, 0.04), t)
    add_box(tp, gd, (1.12, 1.44, 0.14), (0.0, 1.15, -0.36), t)
    add_box(tp, vl, (0.86, 1.14, 0.10), (0.0, 1.12, -0.28), t)
    add_box(tp, gd, (1.24, 0.16, 0.20), (0.0, 1.90, -0.36), t)
    add_cyl(tp, gd, 0.04, 0.18, 0.40, (0.0, 2.16, -0.36), t, 10)
    for sx in (-0.52, 0.52):
        add_box(tp, gd, (0.14, 0.46, 0.78), (sx, 0.65, 0.02), t)
        add_cyl(tp, gd, 0.08, 0.08, 0.16, (sx, 0.92, 0.36), t, 8)
    ti = b.add_node(
        "PROP_royal_throne_01",
        translation=layout["throne"],
        mesh_idx=b.merge_meshes_into_single("Mesh_royal_throne_01", tp, default_tile_m=t),
    )
    b.add_node("MOUNT_throne_01", translation=(0.0, 0.48, 0.08), parent_idx=ti)

    for nm, piv, ry, mid in layout["velvet_chairs"]:
        cp: list = []
        add_box(cp, gd, (0.64, 0.07, 0.58), (0.0, 0.40, 0.02), t)
        add_box(cp, vl, (0.58, 0.08, 0.52), (0.0, 0.45, 0.02), t)
        add_box(cp, gd, (0.64, 0.68, 0.07), (0.0, 0.79, -0.24), t)
        add_box(cp, vl, (0.50, 0.52, 0.06), (0.0, 0.79, -0.20), t)
        add_cyl(cp, gd, 0.04, 0.10, 0.14, (0.0, 1.18, -0.24), t, 8)
        for sx in (-0.27, 0.27):
            for sz in (-0.23, 0.25):
                add_cyl(cp, gd, 0.032, 0.024, 0.40, (sx, 0.20, sz), t, 8)
            add_box(cp, gd, (0.06, 0.05, 0.52), (sx, 0.66, 0.0), t)
        pi = b.add_node(
            nm,
            translation=piv,
            rot_y_deg=ry,
            mesh_idx=b.merge_meshes_into_single(nm.replace("PROP_", "Mesh_"), cp, default_tile_m=t),
        )
        b.add_node(mid, translation=(0.0, 0.47, 0.04), parent_idx=pi)


# §2 白玉晚宴桌、宣讲台、大理石墩铠甲、7 枝金烛台、御阶大理石方墩与花瓮 -----
def add_banquet_guards_and_ceremony_props(
    b: TexturedGlbBuilder, m: dict[str, int], layout: dict[str, Any], t: float
) -> None:
    mb, gd, ln, st = m["DaisIvoryMarble"], m["GildedGold"], m["BanquetLinen"], m["PolishedSteel"]
    wx, fl = m["CandleWax"], m["CandleFlame"]

    for nm, piv in layout["banquet_tables"]:
        bp: list = []
        add_box(bp, mb, (1.06, 0.08, 2.40), (0.0, 0.74, 0.0), t)
        add_box(bp, gd, (1.10, 0.04, 2.44), (0.0, 0.69, 0.0), t)
        add_box(bp, ln, (0.76, 0.02, 2.34), (0.0, 0.79, 0.0), t)
        add_box(bp, gd, (0.22, 0.015, 2.36), (0.0, 0.805, 0.0), t)
        for sz in (-0.96, 0.96):
            add_box(bp, mb, (0.74, 0.66, 0.14), (0.0, 0.33, sz), t)
            for sx in (-0.34, 0.34):
                add_cyl(bp, gd, 0.045, 0.055, 0.66, (sx, 0.33, sz), t, 8)
        for cz in (-0.72, 0.0, 0.72):
            add_cyl(bp, gd, 0.05, 0.08, 0.24, (0.0, 0.93, cz), t, 8)
            add_cyl(bp, wx, 0.02, 0.02, 0.16, (0.0, 1.12, cz), t, 6)
            add_cyl(bp, fl, 0.005, 0.015, 0.05, (0.0, 1.22, cz), t, 6)
        b.add_node(nm, translation=piv, mesh_idx=b.merge_meshes_into_single(nm.replace("PROP_", "Mesh_"), bp, default_tile_m=t))

    lp: list = []
    add_marble_pedestal_block(lp, 0.0, 0.0, 0.0, 0.56, 0.96, m, t)
    add_box(lp, gd, (0.64, 0.08, 0.46), (0.0, 1.04, 0.04), t)
    add_box(lp, m["RoyalVelvet"], (0.50, 0.04, 0.34), (0.0, 1.10, 0.04), t)
    b.add_node(
        "PROP_royal_lectern_01",
        translation=layout["lectern"][0],
        rot_y_deg=layout["lectern"][1],
        mesh_idx=b.merge_meshes_into_single("Mesh_royal_lectern_01", lp, default_tile_m=t),
    )

    for nm, piv, ry in layout["knights"]:
        kp: list = []
        add_marble_pedestal_block(kp, 0.0, 0.0, 0.0, 0.58, 0.42, m, t)
        for sx in (-0.11, 0.11):
            add_cyl(kp, st, 0.075, 0.085, 0.80, (sx, 0.82, 0.0), t, 8)
        add_cyl(kp, st, 0.22, 0.17, 0.54, (0.0, 1.48, 0.0), t, 10)
        add_cyl(kp, gd, 0.24, 0.24, 0.08, (0.0, 1.24, 0.0), t, 10)
        add_cyl(kp, gd, 0.23, 0.23, 0.07, (0.0, 1.66, 0.0), t, 10)
        add_cyl(kp, st, 0.13, 0.14, 0.28, (0.0, 1.90, 0.0), t, 10)
        add_cyl(kp, m["RosePetal"], 0.03, 0.09, 0.24, (0.0, 2.12, -0.02), t, 8)
        add_cyl(kp, gd, 0.022, 0.022, 2.15, (0.28, 1.48, 0.08), t, 6)
        b.add_node(nm, translation=piv, rot_y_deg=ry, mesh_idx=b.merge_meshes_into_single(nm.replace("PROP_", "Mesh_"), kp, default_tile_m=t))

    for nm, piv in layout["candelabras"]:
        cp: list = []
        add_marble_pedestal_block(cp, 0.0, 0.0, 0.0, 0.42, 0.36, m, t)
        add_cyl(cp, gd, 0.04, 0.07, 1.28, (0.0, 1.00, 0.0), t, 10)
        add_box(cp, gd, (0.84, 0.045, 0.055), (0.0, 1.64, 0.0), t)
        for cx in (-0.38, -0.24, -0.12, 0.0, 0.12, 0.24, 0.38):
            ch = 0.28 if cx == 0.0 else (0.24 if abs(cx) < 0.2 else 0.20)
            add_cyl(cp, wx, 0.020, 0.022, ch, (cx, 1.66 + ch * 0.5, 0.0), t, 8)
            add_cyl(cp, fl, 0.005, 0.018, 0.07, (cx, 1.68 + ch + 0.02, 0.0), t, 6)
        b.add_node(nm, translation=piv, mesh_idx=b.merge_meshes_into_single(nm.replace("PROP_", "Mesh_"), cp, default_tile_m=t))

    # 御阶前导白色雕花大理石大方墩 + 24K 黄金双耳皇家宝瓶（全模式常驻凸显贵气）
    for nm, piv in layout["marble_pedestals"]:
        pp: list = []
        add_marble_pedestal_block(pp, 0.0, 0.0, 0.0, 0.62, 1.12, m, t)
        add_cyl(pp, gd, 0.14, 0.22, 0.12, (0.0, 1.18, 0.0), t, 12)
        add_cyl(pp, gd, 0.10, 0.12, 0.14, (0.0, 1.31, 0.0), t, 12)
        add_cyl(pp, gd, 0.26, 0.14, 0.36, (0.0, 1.56, 0.0), t, 14)
        add_cyl(pp, gd, 0.30, 0.24, 0.12, (0.0, 1.80, 0.0), t, 14)
        for sx in (-0.28, 0.28):
            add_box(pp, gd, (0.07, 0.26, 0.06), (sx, 1.64, 0.0), t)
        b.add_node(nm, translation=piv, mesh_idx=b.merge_meshes_into_single(nm.replace("PROP_", "Mesh_"), pp, default_tile_m=t))

    up: list = []
    add_marble_pedestal_block(up, 0.0, 0.0, 0.0, 0.50, 0.96, m, t)
    for mk, rt, rb, h, y in (
        (gd, 0.22, 0.13, 0.22, 1.07),
        (m["FoliageGreen"], 0.30, 0.16, 0.20, 1.26),
        (m["RosePetal"], 0.24, 0.28, 0.24, 1.44),
    ):
        add_cyl(up, mk, rt, rb, h, (0.0, y, 0.0), t, 10)
    b.add_node("PROP_rose_urn_center_R", translation=layout["rose_urn"], mesh_idx=b.merge_meshes_into_single("Mesh_rose_urn_center_R", up, default_tile_m=t))
