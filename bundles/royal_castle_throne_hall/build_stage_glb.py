#!/usr/bin/env python3
"""王室白金大理石宫殿与王座厅 (royal_castle_throne_hall) 1.0m 真米制 UV+PBR stage.glb 生成器。

首屏索引：
  §0 受控布局规则表（基于 AI 宫殿概念原画提尺：白金大理石地板 + 24K 黄金装饰 + 大理石方墩）
  §1 顶层公开入口：build_stage_glb(out_path, tex_dir=None) 自动加载本地 textures/ 或内存自愈回退
  §2 底层建筑（白玉地板与黄金罗盘、白玉柱墩柱廊、金框花窗与白玉壁炉、白金凯旋华盖）与 13 件 PROP_*
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys
from typing import Any

_HERE = Path(__file__).resolve().parent
_REPO_ROOT = _HERE.parents[1]
for _p in (str(_REPO_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from _castle_geom import (  # noqa: E402
    MATERIAL_TABLE,
    TEX_SPECS,
    add_box,
    add_crystal_chandelier,
    add_cyl,
    add_grand_fireplace,
    add_marble_pedestal_block,
    add_ogive_rib,
    add_ring,
    add_royal_pier,
    add_wall_banner,
    beam_part,
    lancet_parts,
    z_disc_part,
)
from _castle_props import (  # noqa: E402
    add_banquet_guards_and_ceremony_props,
    add_throne_and_salon_props,
)
from _castle_textures import synthesize_fallback_textures  # noqa: E402
from stage_foundry.glb_uv_pack import (  # noqa: E402
    TexturedGlbBuilder,
    lancet_planar_uv,
    make_uv_box_part,
    resolve_texture_file,
)

# §0 受控布局规则表（AI 概念原画白金大理石与方墩比例） -----------------------
WINNING_RECIPE = {"arch_geom": "ogive_14seg_tracery", "ogive_segs": 14, "normal_strength": 1.45, "texel_tile_m": 2.2}
LAYOUT = {
    "bay_z": (-6.0, -2.0, 2.0, 6.0),
    "window_z": (-4.0, 0.0, 4.0),
    "pier_x": 4.65,
    "wall_x": 7.10,
    "rear_z": -8.80,
    "steps": ((-3.35, 0.14, 5.45), (-3.75, 0.28, 5.05), (-4.15, 0.42, 4.65)),
    "throne": (0.0, 0.42, -5.85),
    "velvet_chairs": (
        ("PROP_velvet_chair_L", (-1.85, 0.0, -0.45), 24.0, "MOUNT_velvet_chair_L"),
        ("PROP_velvet_chair_R", (1.85, 0.0, -0.45), -24.0, "MOUNT_velvet_chair_R"),
    ),
    "banquet_tables": (("PROP_banquet_table_L", (-2.95, 0.0, 1.15)), ("PROP_banquet_table_R", (2.95, 0.0, 1.15))),
    "lectern": ((-1.55, 0.42, -4.85), 16.0),
    "knights": (("PROP_knight_armor_L", (-3.55, 0.42, -5.75), 12.0), ("PROP_knight_armor_R", (3.55, 0.42, -5.75), -12.0)),
    "candelabras": (("PROP_candelabra_tall_L", (-2.50, 0.42, -4.70)), ("PROP_candelabra_tall_R", (2.50, 0.42, -4.70))),
    "marble_pedestals": (("PROP_marble_pedestal_L", (-3.35, 0.0, -2.75)), ("PROP_marble_pedestal_R", (3.35, 0.0, -2.75))),
    "rose_urn": (3.55, 0.0, -1.55),
}


# §1 顶层公开入口 -------------------------------------------------------------
def build_stage_glb(out_path: Path, *, tex_dir: Path | None = None) -> dict[str, Any]:
    """装配 1.0m 真米制白金大理石宫殿 stage.glb（缺失 textures/ 自动内存回退）。"""
    tile = float(WINNING_RECIPE["texel_tile_m"])
    n_scale = float(WINNING_RECIPE["normal_strength"])
    segs = int(WINNING_RECIPE["ogive_segs"])
    tdir = Path(tex_dir) if tex_dir is not None else (_HERE / "textures")

    b = TexturedGlbBuilder(generator="stage_foundry.royal_castle_throne_hall.v2_marble_gold")
    fb: dict[str, bytes] | None = None
    tex_ids: dict[str, int] = {}
    used_fallback = False
    for stem, wrap in TEX_SPECS:
        fp = resolve_texture_file(tdir, stem) if tdir.is_dir() else None
        if fp is not None:
            tex_ids[stem] = b.add_texture(fp, wrap_s=wrap, wrap_t=wrap, name=stem)
        else:
            if fb is None:
                fb = synthesize_fallback_textures()
            used_fallback = True
            tex_ids[stem] = b.add_texture(fb[stem], wrap_s=wrap, wrap_t=wrap, mime_type="image/png", name=stem)

    m = _register_materials(b, tex_ids, n_scale)
    _add_ballroom_floor_and_dais(b, m, tile)
    _add_colonnade_vaults_and_chandeliers(b, m, tile, segs)
    _add_asymmetric_side_walls_and_sunbeams(b, m, tile)
    _add_rear_royal_wall_and_baldachin(b, m, tile, segs)
    add_throne_and_salon_props(b, m, LAYOUT, tile)
    add_banquet_guards_and_ceremony_props(b, m, LAYOUT, tile)
    info = b.write_glb(Path(out_path))
    info["used_fallback_textures"] = used_fallback
    return info


# §2 底层建筑装配算子 ---------------------------------------------------------
def _register_materials(b: TexturedGlbBuilder, tex: dict[str, int], ns: float) -> dict[str, int]:
    out: dict[str, int] = {}
    px_map = {"stone": "ivory_stone", "parquet": "ballroom_parquet", "wood": "royal_wood"}
    for k, (rgba, rg, mt, em, al, db, grp) in MATERIAL_TABLE.items():
        kw: dict[str, Any] = {"roughness": rg, "metallic": mt, "emissive_rgb": em, "alpha_mode": al, "double_sided": db}
        if grp in px_map:
            px = px_map[grp]
            kw.update(
                base_color_tex=tex.get(f"{px}_albedo"),
                normal_tex=tex.get(f"{px}_normal"),
                normal_scale=ns,
                metallic_roughness_tex=tex.get(f"{px}_orm"),
                occlusion_tex=tex.get(f"{px}_orm"),
            )
        elif grp == "tapestry":
            kw.update(base_color_tex=tex.get("heraldic_tapestry"))
        elif grp == "glass":
            tid = tex.get("palace_crystal_glass")
            kw.update(base_color_tex=tid, emissive_tex=tid)
        out[k] = b.add_material(k, rgba, **kw)
    return out


def _add_ballroom_floor_and_dais(b: TexturedGlbBuilder, m: dict[str, int], t: float) -> None:
    p: list = []
    gd, mb, vl = m["GildedGold"], m["DaisIvoryMarble"], m["RoyalVelvet"]
    # 抛光白大理石地面 + 24K 黄金罗盘镶边圆盘（微阶差 -0.002 / -0.0005 / +0.0005 / +0.0015m，零 Z-fighting）
    add_box(p, m["BallroomParquet"], (15.4, 0.24, 18.6), (0.0, -0.122, 0.15), t)
    add_cyl(p, gd, 3.60, 3.60, 0.04, (0.0, -0.0205, 0.0), t, 36)
    add_cyl(p, mb, 3.42, 3.42, 0.04, (0.0, -0.0195, 0.0), t, 36)
    add_cyl(p, gd, 2.25, 2.25, 0.04, (0.0, -0.0190, 0.0), t, 32)
    add_cyl(p, m["BallroomParquet"], 2.10, 2.10, 0.04, (0.0, -0.0185, 0.0), t, 32)
    # 两侧柱廊前的 24K 黄金回纹边界长镶条
    for sx in (-1.0, 1.0):
        add_box(p, gd, (0.14, 0.004, 12.2), (sx * 3.88, -0.0005, 2.65), t)
    # 三阶纯白大理石御台 + 黄金踏步包边 + 绯红金边御道绒毯 + 两侧白玉鎏金护栏望柱墩
    for zf, ty, d in LAYOUT["steps"]:
        add_box(p, mb, (9.5, ty + 0.04, d), (0.0, (ty - 0.04) * 0.5, zf - d * 0.5), t)
        add_box(p, gd, (9.52, 0.024, 0.055), (0.0, ty - 0.006, zf - 0.02), t)
        add_box(p, gd, (2.78, 0.010, d - 0.10), (0.0, ty + 0.005, zf - d * 0.5 - 0.02), t)
        add_box(p, vl, (2.48, 0.014, d - 0.12), (0.0, ty + 0.007, zf - d * 0.5 - 0.02), t)
    for sx in (-4.42, 4.42):
        add_marble_pedestal_block(p, sx, 0.42, -4.45, 0.52, 0.88, m, t)
    b.add_node("Ballroom_Floor_And_Dais", mesh_idx=b.merge_meshes_into_single("Mesh_Ballroom_Floor_And_Dais", p, default_tile_m=t))


def _add_colonnade_vaults_and_chandeliers(b: TexturedGlbBuilder, m: dict[str, int], t: float, segs: int) -> None:
    p: list = []
    px, bays = LAYOUT["pier_x"], LAYOUT["bay_z"]
    tr, gd = m["ArchTrimStone"], m["GildedGold"]
    for z in bays:
        for sx in (-1.0, 1.0):
            x = sx * px
            add_royal_pier(p, x, z, m, t)
            add_ogive_rib(p, (x, 6.84, z), (0.0, 10.65, z), 0.28, 0.34, tr, t, segs, soffit_mat=gd)
        add_cyl(p, gd, 0.32, 0.32, 0.20, (0.0, 10.58, z), t, 12)
    for z0, z1 in zip(bays[:-1], bays[1:]):
        zm = (z0 + z1) * 0.5
        for sx in (-1.0, 1.0):
            x = sx * px
            add_ogive_rib(p, (x, 6.84, z0), (x, 8.50, zm), 0.26, 0.30, tr, t, segs, soffit_mat=gd)
            add_ogive_rib(p, (x, 6.84, z1), (x, 8.50, zm), 0.26, 0.30, tr, t, segs, soffit_mat=gd)
            add_ogive_rib(p, (x, 6.84, z0), (0.0, 10.65, zm), 0.18, 0.24, gd, t, segs)
            add_ogive_rib(p, (x, 6.84, z1), (0.0, 10.65, zm), 0.18, 0.24, gd, t, segs)
        add_cyl(p, gd, 0.32, 0.32, 0.20, (0.0, 10.58, zm), t, 12)
    # 沿柱廊顶部的连续 24K 黄金古典檐口线脚（Entablature Frieze）
    for sx in (-1.0, 1.0):
        add_box(p, gd, (0.42, 0.24, 17.8), (sx * px, 6.96, 0.1), t)
    p.append(beam_part((0.0, 10.68, -8.8), (0.0, 10.68, 9.0), 0.24, 0.28, gd, t))
    for sx in (-1.0, 1.0):
        p.append(beam_part((sx * 7.2, 7.65, 0.1), (0.0, 11.15, 0.1), 0.28, 18.2, m["VaultCeilingStone"], t))
    for cz in (-2.0, 2.0):
        add_crystal_chandelier(p, 0.0, cz, m, t)
    b.add_node("Palace_Vaults_And_Chandeliers", mesh_idx=b.merge_meshes_into_single("Mesh_Palace_Vaults_And_Chandeliers", p, default_tile_m=t))


def _add_asymmetric_side_walls_and_sunbeams(b: TexturedGlbBuilder, m: dict[str, int], t: float) -> None:
    p: list = []
    wx, st, tr, gd, gl = LAYOUT["wall_x"], m["IvoryLimestone"], m["ArchTrimStone"], m["GildedGold"], m["PalaceCrystalGlass"]
    for sx in (-1.0, 1.0):
        x = sx * wx
        add_box(p, st, (0.44, 9.0, 18.4), (x, 4.5, 0.1), t)
        add_box(p, m["DaisIvoryMarble"], (0.60, 0.92, 18.4), (x - sx * 0.08, 0.46, 0.1), t)
        add_box(p, gd, (0.64, 0.08, 18.4), (x - sx * 0.08, 0.94, 0.1), t)
        add_box(p, gd, (0.56, 0.20, 18.4), (x - sx * 0.06, 6.72, 0.1), t)
        for bz in LAYOUT["bay_z"]:
            add_box(p, tr, (0.60, 8.8, 0.64), (x - sx * 0.22, 4.4, bz), t)
            add_box(p, gd, (0.64, 0.16, 0.70), (x - sx * 0.22, 6.72, bz), t)
    lx = -wx + 0.24
    for wz in LAYOUT["window_z"]:
        add_box(p, gd, (0.16, 5.20, 2.08), (lx, 4.45, wz), t)
        gp, gn, _, gi, _ = make_uv_box_part((0.16, 4.80, 1.72), (lx + 0.03, 4.48, wz), gl, tile_m=t)
        p.append((gp, gn, lancet_planar_uv(gp, wz, 2.08, 1.72, 4.80, axis="x"), gi, gl))
        add_box(p, gd, (0.18, 4.82, 0.09), (lx + 0.05, 4.48, wz), t)
        add_box(p, gd, (0.18, 0.09, 1.76), (lx + 0.05, 5.42, wz), t)
    add_grand_fireplace(p, wx, m, t)
    for bz in (-4.0, 4.0):
        add_wall_banner(p, wx - 0.30, bz, m, t)
    add_box(p, st, (14.6, 11.4, 0.45), (0.0, 5.7, 9.15), t)
    b.add_node("Palace_Side_Walls", mesh_idx=b.merge_meshes_into_single("Mesh_Palace_Side_Walls", p, default_tile_m=t))
    beams = [beam_part((-6.55, 6.20, wz), (-0.75, 0.92, wz + 0.40), 0.06, 1.32, m["SunbeamGlow"], t) for wz in LAYOUT["window_z"]]
    b.add_node("Sunbeam_Shafts", mesh_idx=b.merge_meshes_into_single("Mesh_Sunbeam_Shafts", beams, default_tile_m=t))


def _add_rear_royal_wall_and_baldachin(b: TexturedGlbBuilder, m: dict[str, int], t: float, segs: int) -> None:
    p: list = []
    rz, tr, gd, mb = LAYOUT["rear_z"], m["ArchTrimStone"], m["GildedGold"], m["DaisIvoryMarble"]
    add_box(p, m["IvoryLimestone"], (14.6, 11.6, 0.50), (0.0, 5.8, rz - 0.25), t)
    add_box(p, gd, (14.2, 0.22, 0.24), (0.0, 6.72, rz + 0.12), t)
    for sx in (-1.0, 1.0):
        cx = sx * 3.25
        p.extend(lancet_parts(1.48, 4.75, 1.00, 0.16, cx, 1.65, rz + 0.06, gd, segs))
        p.extend(lancet_parts(1.16, 4.35, 0.85, 0.14, cx, 1.85, rz + 0.10, m["PalaceCrystalGlass"], segs))
        add_box(p, gd, (0.06, 3.80, 0.16), (cx, 3.75, rz + 0.14), t)
        add_box(p, gd, (1.16, 0.07, 0.16), (cx, 4.55, rz + 0.14), t)
    # 白大理石 + 24K 黄金凯旋门式王座华盖（Baldachin）
    add_box(p, mb, (3.45, 5.05, 0.36), (0.0, 2.94, rz + 0.22), t)
    add_box(p, m["RoyalVelvet"], (2.52, 4.35, 0.18), (0.0, 2.75, rz + 0.38), t)
    add_box(p, gd, (3.65, 0.26, 0.82), (0.0, 5.45, rz + 0.48), t)
    add_cyl(p, gd, 0.10, 0.42, 0.65, (0.0, 5.90, rz + 0.56), t, 12)
    for sx in (-1.52, 1.52):
        add_marble_pedestal_block(p, sx, 0.42, rz + 0.48, 0.52, 0.92, m, t)
        add_cyl(p, mb, 0.16, 0.18, 3.85, (sx, 3.28, rz + 0.48), t, 14)
        add_cyl(p, gd, 0.26, 0.18, 0.26, (sx, 5.22, rz + 0.48), t, 12)
    ry = 8.18
    p.append(z_disc_part(1.70, 0.20, (0.0, ry, rz + 0.06), gd, 36, False, t))
    p.append(z_disc_part(1.46, 0.16, (0.0, ry, rz + 0.11), m["PalaceCrystalGlass"], 36, True, t))
    add_ring(p, 1.46, 0.12, 0.20, (0.0, ry, rz + 0.19), gd, t, 32)
    add_ring(p, 0.82, 0.07, 0.16, (0.0, ry, rz + 0.19), gd, t, 24)
    for deg in (0.0, 45.0, 90.0, 135.0):
        a = math.radians(deg)
        p.append(beam_part((-1.46 * math.cos(a), ry - 1.46 * math.sin(a), rz + 0.19), (1.46 * math.cos(a), ry + 1.46 * math.sin(a), rz + 0.19), 0.07, 0.14, gd, t, pad=0.0))
    b.add_node("Rear_Royal_Wall", mesh_idx=b.merge_meshes_into_single("Mesh_Rear_Royal_Wall", p, default_tile_m=t))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    info = build_stage_glb(ap.parse_args().out.resolve())
    print(f"STAGE_GLB_READY: {info['path']} bytes={info['bytes']} nodes={info['nodes']} meshes={info['meshes']} fallback={info['used_fallback_textures']}")
