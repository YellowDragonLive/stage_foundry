#!/usr/bin/env python3
"""室内哥特大教堂圣殿 (gothic_cathedral_sanctuary) 1.0m 真米制 UV+PBR stage.glb 生成器。

首屏索引：
  §0 受控布局规则表与 L9 田口优胜配方（T_best=T5: blender_baked / ogive_8seg / norm=1.45 / tile=3.6m）
  §1 顶层公开入口：build_stage_glb(out_path, tex_dir=None) 自动加载本地贴图或内存回退
  §2 底层建筑与 13 个非烘焙 PROP_* 装配算子（几何与内存回退算子见 _geom_ops.py）
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any

_HERE = Path(__file__).resolve().parent
_REPO_ROOT = _HERE.parents[1]
for _p in (str(_REPO_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from _geom_ops import (  # noqa: E402
    MATERIAL_TABLE,
    TEX_SPECS,
    add_box,
    add_cyl,
    add_fluted_pier,
    add_ogive_rib,
    add_rose_tracery,
    beam_part,
    lancet_parts,
    synthesize_fallback_textures,
    z_disc_part,
)
from stage_foundry.glb_uv_pack import (  # noqa: E402
    TexturedGlbBuilder,
    lancet_planar_uv,
    make_uv_box_part,
    resolve_texture_file,
)

# §0 受控布局规则表与双盲优胜参数（T3/候选γ: proc_synth + ogive_14seg_tracery + norm=1.45 + tile=1.1m）
WINNING_RECIPE = {"arch_geom": "ogive_14seg_tracery", "ogive_segs": 14, "normal_strength": 1.45, "texel_tile_m": 1.1}
LAYOUT = {
    "bay_z": (-6.0, -2.0, 2.0, 6.0),
    "window_z": (-4.0, 0.0, 4.0),
    "pier_x": 4.50,
    "wall_x": 6.85,
    "apse_z": -8.65,
    "steps": ((-3.05, 0.12, 5.60), (-3.45, 0.24, 5.20), (-3.85, 0.36, 4.80)),
    "pews": (
        ("PROP_oak_pew_front_L", (-2.05, 0.0, -0.15), 26.0, "MOUNT_pew_front_L"),
        ("PROP_oak_pew_front_R", (2.05, 0.0, -0.15), -26.0, "MOUNT_pew_front_R"),
        ("PROP_oak_pew_back_L", (-2.55, 0.0, -1.65), 18.0, None),
        ("PROP_oak_pew_back_R", (2.55, 0.0, -1.65), -18.0, None),
    ),
    "pulpit": ((-1.90, 0.36, -4.55), 16.0),
    "candelabras": (("PROP_candelabra_L", (-3.10, 0.36, -4.25)), ("PROP_candelabra_R", (2.65, 0.36, -4.25))),
    "votive": ((3.35, 0.0, 0.85), -72.0),
    "wedding_arch": (0.0, 0.36, -4.25),
    "floral_stands": (("PROP_floral_stand_L", (-2.85, 0.0, 1.15)), ("PROP_floral_stand_R", (2.85, 0.0, 1.15))),
    "braziers": (("PROP_abyssal_brazier_L", (-2.70, 0.0, -1.95)), ("PROP_abyssal_brazier_R", (2.70, 0.0, -1.95))),
}


# §1 顶层公开入口 -------------------------------------------------------------
def build_stage_glb(out_path: Path, *, tex_dir: Path | None = None) -> dict[str, Any]:
    """装配 1.0m 真米制带内嵌 UV+PBR 贴图的哥特大教堂 stage.glb（缺失 textures/ 自动内存回退）。"""
    tile = float(WINNING_RECIPE["texel_tile_m"])
    n_scale = float(WINNING_RECIPE["normal_strength"])
    segs = int(WINNING_RECIPE["ogive_segs"])
    tdir = Path(tex_dir) if tex_dir is not None else (_HERE / "textures")

    b = TexturedGlbBuilder(generator="stage_foundry.gothic_cathedral_sanctuary.v2_pbr")
    fallback_bytes: dict[str, bytes] | None = None
    tex_ids: dict[str, int] = {}
    used_fallback = False
    for stem, wrap in TEX_SPECS:
        fp = resolve_texture_file(tdir, stem) if tdir.is_dir() else None
        if fp is not None:
            tex_ids[stem] = b.add_texture(fp, wrap_s=wrap, wrap_t=wrap, name=stem)
        else:
            if fallback_bytes is None:
                fallback_bytes = synthesize_fallback_textures()
            used_fallback = True
            tex_ids[stem] = b.add_texture(fallback_bytes[stem], wrap_s=wrap, wrap_t=wrap, mime_type="image/png", name=stem)

    m = _register_materials(b, tex_ids, n_scale)
    _add_nave_floor_and_chancel(b, m, tile)
    _add_colonnade_and_rib_vaults(b, m, tile, segs)
    _add_clerestory_walls_and_sunbeams(b, m, tile)
    _add_apse_organ_and_rose_window(b, m, tile, segs)
    _add_pews_and_sanctuary_props(b, m, tile)
    _add_ceremony_and_abyssal_props(b, m, tile)
    info = b.write_glb(Path(out_path))
    info["used_fallback_textures"] = used_fallback
    return info


# §2 底层建筑与道具装配算子 ---------------------------------------------------
def _register_materials(b: TexturedGlbBuilder, tex: dict[str, int], ns: float) -> dict[str, int]:
    out: dict[str, int] = {}
    for k, (rgba, rg, mt, em, al, db, grp) in MATERIAL_TABLE.items():
        kw: dict[str, Any] = {"roughness": rg, "metallic": mt, "emissive_rgb": em, "alpha_mode": al, "double_sided": db}
        if grp in ("stone", "oak"):
            px = "limestone" if grp == "stone" else "oak"
            kw.update(
                base_color_tex=tex.get(f"{px}_albedo"),
                normal_tex=tex.get(f"{px}_normal"),
                normal_scale=ns,
                metallic_roughness_tex=tex.get(f"{px}_orm"),
                occlusion_tex=tex.get(f"{px}_orm"),
            )
        elif grp in ("rose", "lancet"):
            tid = tex.get("rose_glass" if grp == "rose" else "lancet_glass")
            kw.update(base_color_tex=tid, emissive_tex=tid)
        out[k] = b.add_material(k, rgba, **kw)
    return out


def _add_nave_floor_and_chancel(b: TexturedGlbBuilder, m: dict[str, int], t: float) -> None:
    p: list = []
    add_box(p, m["NaveFloorStone"], (15.0, 0.24, 18.2), (0.0, -0.122, 0.15), t)
    add_cyl(p, m["ChancelMarble"], 3.35, 3.35, 0.04, (0.0, -0.020, 0.0), t, 8)
    add_cyl(p, m["NaveFloorStone"], 2.85, 2.85, 0.04, (0.0, -0.0185, 0.0), t, 8)
    for zf, ty, d in LAYOUT["steps"]:
        add_box(p, m["ChancelMarble"], (9.2, ty + 0.04, d), (0.0, (ty - 0.04) * 0.5, zf - d * 0.5), t)
    for mk, sz, ct in (
        ("ChancelMarble", (4.2, 0.18, 2.1), (0.0, 0.45, -5.85)),
        ("NaveLimestone", (2.55, 0.96, 1.02), (0.0, 1.02, -5.85)),
        ("VaultTrimStone", (2.78, 0.10, 1.18), (0.0, 1.55, -5.85)),
        ("AltarCloth", (1.68, 0.88, 1.06), (0.0, 1.08, -5.85)),
        ("GildedBronze", (0.34, 0.08, 0.24), (0.0, 1.64, -5.92)),
        ("GildedBronze", (0.08, 1.05, 0.08), (0.0, 2.18, -5.92)),
        ("GildedBronze", (0.62, 0.08, 0.08), (0.0, 2.42, -5.92)),
    ):
        add_box(p, m[mk], sz, ct, t)
    for cx in (-1.05, -0.78, 0.78, 1.05):
        add_cyl(p, m["GildedBronze"], 0.03, 0.05, 0.26, (cx, 1.73, -5.85), t, 8)
        add_cyl(p, m["CandleWax"], 0.025, 0.025, 0.24, (cx, 1.98, -5.85), t, 8)
        add_cyl(p, m["CandleFlame"], 0.005, 0.02, 0.08, (cx, 2.14, -5.85), t, 6)
    b.add_node("Nave_And_Chancel", mesh_idx=b.merge_meshes_into_single("Nave_And_Chancel_Mesh", p, default_tile_m=t))


def _add_colonnade_and_rib_vaults(b: TexturedGlbBuilder, m: dict[str, int], t: float, segs: int) -> None:
    p: list = []
    px, bays = LAYOUT["pier_x"], LAYOUT["bay_z"]
    pl, st, tr = m["PlinthWeatheredStone"], m["NaveLimestone"], m["VaultTrimStone"]
    for z in bays:
        for sx in (-1.0, 1.0):
            x = sx * px
            add_fluted_pier(p, x, z, pl, st, tr, t)
            add_ogive_rib(p, (x, 6.80, z), (0.0, 10.65, z), 0.26, 0.32, tr, t, segs, True)
        add_cyl(p, m["GildedBronze"], 0.24, 0.24, 0.18, (0.0, 10.58, z), t, 12)
    for z0, z1 in zip(bays[:-1], bays[1:]):
        zm = (z0 + z1) * 0.5
        for sx in (-1.0, 1.0):
            x = sx * px
            add_ogive_rib(p, (x, 6.80, z0), (x, 8.45, zm), 0.28, 0.28, tr, t, segs, True)
            add_ogive_rib(p, (x, 6.80, z1), (x, 8.45, zm), 0.28, 0.28, tr, t, segs, True)
            add_ogive_rib(p, (x, 6.80, z0), (0.0, 10.65, zm), 0.18, 0.22, tr, t, segs)
            add_ogive_rib(p, (x, 6.80, z1), (0.0, 10.65, zm), 0.18, 0.22, tr, t, segs)
        add_cyl(p, m["GildedBronze"], 0.26, 0.26, 0.18, (0.0, 10.58, zm), t, 12)
    p.append(beam_part((0.0, 10.68, -8.6), (0.0, 10.68, 8.8), 0.24, 0.26, tr, t))
    for sx in (-1.0, 1.0):
        p.append(beam_part((sx * 6.9, 7.6, 0.1), (0.0, 11.15, 0.1), 0.28, 17.8, m["VaultCeilingDark"], t))
    b.add_node("Nave_Colonnade_Rib_Vaults", mesh_idx=b.merge_meshes_into_single("Nave_Colonnade_Rib_Vaults_Mesh", p, default_tile_m=t))


def _add_clerestory_walls_and_sunbeams(b: TexturedGlbBuilder, m: dict[str, int], t: float) -> None:
    p: list = []
    wx, st, tr, gl = LAYOUT["wall_x"], m["NaveLimestone"], m["VaultTrimStone"], m["StainedGlassSecondary"]
    for sx in (-1.0, 1.0):
        x = sx * wx
        add_box(p, st, (0.42, 8.8, 18.0), (x, 4.4, 0.1), t)
        add_box(p, m["PlinthWeatheredStone"], (0.56, 0.65, 18.0), (x - sx * 0.08, 0.325, 0.1), t)
        add_box(p, tr, (0.52, 0.22, 18.0), (x - sx * 0.06, 5.15, 0.1), t)
        for bz in LAYOUT["bay_z"]:
            add_box(p, tr, (0.58, 8.6, 0.62), (x - sx * 0.22, 4.3, bz), t)
        for wz in LAYOUT["window_z"]:
            win_x = x - sx * 0.24
            add_box(p, tr, (0.14, 4.8, 1.85), (win_x, 4.65, wz), t)
            gp, gn, _, gi, _ = make_uv_box_part((0.16, 4.35, 1.48), (win_x - sx * 0.03, 4.68, wz), gl, tile_m=t)
            p.append((gp, gn, lancet_planar_uv(gp, wz, 2.505, 1.48, 4.35, axis="x"), gi, gl))
            add_box(p, tr, (0.18, 4.40, 0.11), (win_x - sx * 0.05, 4.68, wz), t)
            add_box(p, tr, (0.18, 0.11, 1.52), (win_x - sx * 0.05, 5.55, wz), t)
            for dz in (-0.38, 0.38):
                add_box(p, tr, (0.18, 4.35, 0.06), (win_x - sx * 0.05, 4.68, wz + dz), t)
    add_box(p, st, (14.2, 11.4, 0.45), (0.0, 5.7, 8.95), t)
    b.add_node("Clerestory_Walls", mesh_idx=b.merge_meshes_into_single("Clerestory_Walls_Mesh", p, default_tile_m=t))
    beams = [beam_part((-6.35, 6.25, wz), (-0.85, 0.85, wz + 0.35), 0.06, 1.25, m["SunbeamGlow"], t) for wz in (-4.0, 0.0, 4.0)]
    b.add_node("Sunbeam_Shafts", mesh_idx=b.merge_meshes_into_single("Sunbeam_Shafts_Mesh", beams, default_tile_m=t))


def _add_apse_organ_and_rose_window(b: TexturedGlbBuilder, m: dict[str, int], t: float, segs: int) -> None:
    import math
    p: list = []
    az, tr = LAYOUT["apse_z"], m["VaultTrimStone"]
    add_box(p, m["NaveLimestone"], (14.2, 11.6, 0.50), (0.0, 5.8, az - 0.25), t)
    for sx in (-1.0, 1.0):
        cx = sx * 3.10
        p.extend(lancet_parts(1.36, 4.5, 0.95, 0.16, cx, 1.60, az + 0.06, tr, segs))
        p.extend(lancet_parts(1.06, 4.1, 0.80, 0.14, cx, 1.80, az + 0.10, m["StainedGlassSecondary"], segs))
        add_box(p, tr, (0.06, 3.6, 0.16), (cx, 3.65, az + 0.14), t)
        add_box(p, tr, (1.06, 0.07, 0.16), (cx, 4.45, az + 0.14), t)
    add_box(p, m["AgedOak"], (4.60, 1.90, 0.72), (0.0, 1.32, az + 0.42), t)
    add_box(p, tr, (4.84, 0.18, 0.82), (0.0, 2.34, az + 0.44), t)
    add_box(p, m["AgedOak"], (4.50, 3.25, 0.42), (0.0, 4.02, az + 0.26), t)
    for i in range(26):
        u = (i / 25.0) * 2.0 - 1.0
        h = 1.85 + 1.45 * (1.0 - abs(abs(u) - 0.45) * 1.15)
        r = 0.042 if abs(u) > 0.65 else 0.032
        add_cyl(p, m["OrganPipeTin"], r, r, h, (u * 2.02, 2.43 + h * 0.5, az + 0.56), t, 8)
    ry = 8.15
    p.append(z_disc_part(1.86, 0.20, (0.0, ry, az + 0.06), tr, 36, False, t))
    p.append(z_disc_part(1.62, 0.16, (0.0, ry, az + 0.11), m["StainedGlassPrimary"], 36, True, t))
    p.append(z_disc_part(0.28, 0.20, (0.0, ry, az + 0.17), tr, 18, False, t))
    for deg in (0.0, 30.0, 60.0, 90.0, 120.0, 150.0):
        a = math.radians(deg)
        p.append(beam_part((-1.62 * math.cos(a), ry - 1.62 * math.sin(a), az + 0.19), (1.62 * math.cos(a), ry + 1.62 * math.sin(a), az + 0.19), 0.08, 0.14, tr, t, pad=0.0))
    add_rose_tracery(p, ry, az, tr, t)
    b.add_node("Apse_Organ_And_Rose", mesh_idx=b.merge_meshes_into_single("Apse_Organ_And_Rose_Mesh", p, default_tile_m=t))


def _add_pews_and_sanctuary_props(b: TexturedGlbBuilder, m: dict[str, int], t: float) -> None:
    oak, seat, gd, ir, wx, fl = m["AgedOak"], m["WornOakSeat"], m["GildedBronze"], m["WroughtIron"], m["CandleWax"], m["CandleFlame"]
    for nm, piv, ry, mid in LAYOUT["pews"]:
        p: list = []
        for mk, sz, ct in ((seat, (1.52, 0.05, 0.44), (0.0, 0.435, 0.02)), (oak, (1.52, 0.50, 0.05), (0.0, 0.71, -0.22)),
                           (oak, (1.54, 0.07, 0.08), (0.0, 0.96, -0.22)), (oak, (1.44, 0.05, 0.14), (0.0, 0.14, -0.34))):
            add_box(p, mk, sz, ct, t)
        for sx in (-0.76, 0.76):
            add_box(p, oak, (0.07, 0.92, 0.54), (sx, 0.46, 0.0), t); add_box(p, oak, (0.08, 0.16, 0.14), (sx, 1.00, -0.18), t)
        pi = b.add_node(nm, translation=piv, rot_y_deg=ry, mesh_idx=b.merge_meshes_into_single(nm.replace("PROP_", "Mesh_"), p, default_tile_m=t))
        if mid:
            b.add_node(mid, translation=(0.0, 0.46, 0.04), parent_idx=pi)

    pp: list = []
    add_cyl(pp, m["VaultTrimStone"], 0.42, 0.48, 0.14, (0.0, 0.07, 0.0), t, 8); add_cyl(pp, oak, 0.34, 0.30, 0.94, (0.0, 0.61, 0.0), t, 8)
    add_box(pp, oak, (0.64, 0.08, 0.46), (0.0, 1.12, 0.04), t); add_box(pp, gd, (0.46, 0.05, 0.32), (0.0, 1.185, 0.04), t)
    b.add_node("PROP_pulpit_lectern_01", translation=LAYOUT["pulpit"][0], rot_y_deg=LAYOUT["pulpit"][1], mesh_idx=b.merge_meshes_into_single("PulpitLectern_Mesh", pp, default_tile_m=t))

    for nm, piv in LAYOUT["candelabras"]:
        cp: list = []
        add_cyl(cp, gd, 0.14, 0.24, 0.18, (0.0, 0.09, 0.0), t, 8); add_cyl(cp, gd, 0.035, 0.055, 1.28, (0.0, 0.82, 0.0), t, 10)
        add_box(cp, gd, (0.76, 0.04, 0.05), (0.0, 1.46, 0.0), t)
        for cx in (-0.34, -0.17, 0.0, 0.17, 0.34):
            ch = 0.28 if cx == 0.0 else 0.22
            add_cyl(cp, wx, 0.022, 0.024, ch, (cx, 1.48 + ch * 0.5, 0.0), t, 8); add_cyl(cp, fl, 0.005, 0.018, 0.07, (cx, 1.50 + ch + 0.02, 0.0), t, 6)
        b.add_node(nm, translation=piv, mesh_idx=b.merge_meshes_into_single(nm.replace("PROP_", "Mesh_"), cp, default_tile_m=t))

    vp: list = []
    for sx in (-0.52, 0.52):
        add_box(vp, ir, (0.05, 1.05, 0.42), (sx, 0.525, 0.0), t)
    for ry, rz in ((0.76, 0.12), (0.94, 0.0), (1.10, -0.12)):
        add_box(vp, ir, (1.12, 0.04, 0.10), (0.0, ry, rz), t)
        for cx in (-0.40, -0.20, 0.0, 0.20, 0.40):
            add_cyl(vp, wx, 0.018, 0.018, 0.09, (cx, ry + 0.065, rz), t, 6); add_cyl(vp, fl, 0.004, 0.014, 0.045, (cx, ry + 0.13, rz), t, 6)
    b.add_node("PROP_votive_rack_R", translation=LAYOUT["votive"][0], rot_y_deg=LAYOUT["votive"][1], mesh_idx=b.merge_meshes_into_single("VotiveRack_R_Mesh", vp, default_tile_m=t))


def _add_ceremony_and_abyssal_props(b: TexturedGlbBuilder, m: dict[str, int], t: float) -> None:
    iv, lf, gd, ir = m["WeddingIvoryPetal"], m["WeddingFoliage"], m["GildedBronze"], m["WroughtIron"]
    ap: list = []
    for sx in (-1.0, 1.0):
        add_cyl(ap, iv, 0.14, 0.18, 0.26, (sx * 1.65, 0.13, 0.0), t, 10); add_cyl(ap, gd, 0.055, 0.065, 2.55, (sx * 1.65, 1.53, 0.0), t, 10)
        ap.append(beam_part((sx * 1.65, 2.78, 0.0), (0.0, 3.92, 0.0), 0.14, 0.16, lf, t))
        for u in (0.25, 0.55, 0.82):
            add_cyl(ap, iv, 0.18, 0.14, 0.22, (sx * (1.65 * (1.0 - u)), 2.78 + u * 1.14, 0.04), t, 8)
    add_cyl(ap, iv, 0.26, 0.22, 0.24, (0.0, 3.96, 0.06), t, 10)
    b.add_node("PROP_wedding_arch_01", translation=LAYOUT["wedding_arch"], mesh_idx=b.merge_meshes_into_single("WeddingArch_Mesh", ap, default_tile_m=t))

    for nm, piv in LAYOUT["floral_stands"]:
        fp: list = []
        for mk, rt, rb, h, y in ((iv, 0.18, 0.22, 0.14, 0.07), (iv, 0.11, 0.13, 0.92, 0.60), (lf, 0.26, 0.14, 0.20, 1.14), (iv, 0.22, 0.24, 0.22, 1.32)):
            add_cyl(fp, mk, rt, rb, h, (0.0, y, 0.0), t, 10)
        b.add_node(nm, translation=piv, mesh_idx=b.merge_meshes_into_single(nm.replace("PROP_", "Mesh_"), fp, default_tile_m=t))

    for nm, piv in LAYOUT["braziers"]:
        bp: list = []
        for mk, rt, rb, h, y in ((ir, 0.22, 0.30, 0.18, 0.09), (ir, 0.11, 0.16, 0.86, 0.61), (ir, 0.38, 0.20, 0.28, 1.16), (m["AbyssalFlame"], 0.04, 0.24, 0.56, 1.54)):
            add_cyl(bp, mk, rt, rb, h, (0.0, y, 0.0), t, 8)
        b.add_node(nm, translation=piv, mesh_idx=b.merge_meshes_into_single(nm.replace("PROP_", "Mesh_"), bp, default_tile_m=t))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    info = build_stage_glb(ap.parse_args().out.resolve())
    print(f"STAGE_GLB_READY: {info['path']} bytes={info['bytes']} nodes={info['nodes']} meshes={info['meshes']} fallback={info['used_fallback_textures']}")
