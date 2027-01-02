#!/usr/bin/env python3
"""室内哥特大教堂圣殿 (gothic_cathedral_sanctuary) 1.0m 真米制 stage.glb 生成器。

首屏索引：
  §0 受控布局规则表与语义材质表（与 stage.mjs 三风格主题表同名联动）
  §1 顶层公开入口：build_stage_glb(out_path) 装配中殿/圣坛/肋架拱顶/花窗管风琴与 13 个非烘焙 PROP_*
  §2 底层建筑与道具装配算子（几何原语由同目录 _geom_ops.py 提供）
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

_HERE = Path(__file__).resolve().parent
_REPO_ROOT = _HERE.parents[1]
for _p in (str(_REPO_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from _geom_ops import MATERIAL_TABLE, add_box, add_cyl, beam_part, lancet_parts, rot_z_box_part, tri_prism_z_part, z_disc_part  # noqa: E402
from stage_foundry.glb_builder_core import GlbSceneBuilder  # noqa: E402

# §0 受控布局规则表（1.0m 真米制，Y-up；主镜头 +Z 看向 -Z 圣坛，第三阶圣坛平台 z∈[-8.65, -3.85]m, Y=0.36m）
STAGE_LAYOUT_RULES_M = {
    "bay_z": (-6.0, -2.0, 2.0, 6.0),
    "window_z": (-4.0, 0.0, 4.0),
    "pier_x": 4.50,
    "wall_x": 6.85,
    "apse_z": -8.65,
    "chancel_steps": (
        (-3.05, 0.12, 5.60),
        (-3.45, 0.24, 5.20),
        (-3.85, 0.36, 4.80),
    ),
    "pews": (
        ("PROP_oak_pew_front_L", (-2.05, 0.0, -0.15), 26.0, "MOUNT_pew_front_L"),
        ("PROP_oak_pew_front_R", (2.05, 0.0, -0.15), -26.0, "MOUNT_pew_front_R"),
        ("PROP_oak_pew_back_L", (-2.55, 0.0, -1.65), 18.0, None),
        ("PROP_oak_pew_back_R", (2.55, 0.0, -1.65), -18.0, None),
    ),
    "pulpit": {"pivot_m": (-1.90, 0.36, -4.55), "rot_y_deg": 16.0},
    "candelabras": (("PROP_candelabra_L", (-3.10, 0.36, -4.25)), ("PROP_candelabra_R", (2.65, 0.36, -4.25))),
    "votive_rack": {"pivot_m": (3.35, 0.0, 0.85), "rot_y_deg": -72.0},
    "wedding_arch": {"pivot_m": (0.0, 0.36, -4.25)},
    "floral_stands": (("PROP_floral_stand_L", (-2.85, 0.0, 1.15)), ("PROP_floral_stand_R", (2.85, 0.0, 1.15))),
    "abyssal_braziers": (("PROP_abyssal_brazier_L", (-2.70, 0.0, -1.95)), ("PROP_abyssal_brazier_R", (2.70, 0.0, -1.95))),
}


# §1 顶层公开入口 -------------------------------------------------------------

def build_stage_glb(out_path: Path) -> dict:
    """装配 1.0m 真米制室内哥特大教堂圣殿 stage.glb（完整承重传力链 + 13 个非烘焙道具）。"""
    b = GlbSceneBuilder(generator="stage_foundry.gothic_cathedral_sanctuary.v1")
    m = {
        k: b.add_material(k, s[0], roughness=s[1], metallic=s[2], emissive_rgb=s[3], alpha_mode=s[4], double_sided=s[5])
        for k, s in MATERIAL_TABLE.items()
    }
    _add_nave_floor_and_chancel(b, m)
    _add_colonnade_and_rib_vaults(b, m)
    _add_clerestory_walls_and_sunbeams(b, m)
    _add_apse_organ_and_rose_window(b, m)
    _add_pews(b, m)
    _add_pulpit(b, m)
    _add_candelabras_and_votive(b, m)
    _add_wedding_props(b, m)
    _add_abyssal_braziers(b, m)
    return b.write_glb(out_path)


# §2 底层建筑与道具装配算子 ---------------------------------------------------

def _add_nave_floor_and_chancel(b: GlbSceneBuilder, m: dict[str, int]) -> None:
    parts: list = []
    add_box(parts, m["NaveFloorStone"], (15.0, 0.24, 18.2), (0.0, -0.122, 0.15))
    add_cyl(parts, m["ChancelMarble"], 3.35, 3.35, 0.04, (0.0, -0.020, 0.0), segs=8)
    add_cyl(parts, m["NaveFloorStone"], 2.85, 2.85, 0.04, (0.0, -0.0185, 0.0), segs=8)
    for z_front, top_y, depth in STAGE_LAYOUT_RULES_M["chancel_steps"]:
        add_box(parts, m["ChancelMarble"], (9.2, top_y + 0.04, depth), (0.0, (top_y - 0.04) * 0.5, z_front - depth * 0.5))
    add_box(parts, m["ChancelMarble"], (4.2, 0.18, 2.1), (0.0, 0.45, -5.85))
    add_box(parts, m["NaveLimestone"], (2.55, 0.96, 1.02), (0.0, 1.02, -5.85))
    add_box(parts, m["VaultTrimStone"], (2.78, 0.10, 1.18), (0.0, 1.55, -5.85))
    add_box(parts, m["AltarCloth"], (1.68, 0.88, 1.06), (0.0, 1.08, -5.85))
    add_box(parts, m["GildedBronze"], (0.34, 0.08, 0.24), (0.0, 1.64, -5.92))
    add_box(parts, m["GildedBronze"], (0.08, 1.05, 0.08), (0.0, 2.18, -5.92))
    add_box(parts, m["GildedBronze"], (0.62, 0.08, 0.08), (0.0, 2.42, -5.92))
    for cx in (-1.05, -0.78, 0.78, 1.05):
        add_cyl(parts, m["GildedBronze"], 0.03, 0.05, 0.26, (cx, 1.73, -5.85), segs=8)
        add_cyl(parts, m["CandleWax"], 0.025, 0.025, 0.24, (cx, 1.98, -5.85), segs=8)
        add_cyl(parts, m["CandleFlame"], 0.005, 0.02, 0.08, (cx, 2.14, -5.85), segs=6)
    b.add_node("Nave_And_Chancel", mesh_idx=b.merge_meshes_into_single("Nave_And_Chancel_Mesh", parts))


def _add_colonnade_and_rib_vaults(b: GlbSceneBuilder, m: dict[str, int]) -> None:
    parts: list = []
    px, plinth, stone, trim = STAGE_LAYOUT_RULES_M["pier_x"], m["PlinthWeatheredStone"], m["NaveLimestone"], m["VaultTrimStone"]
    bays = STAGE_LAYOUT_RULES_M["bay_z"]
    for z in bays:
        for sx in (-1.0, 1.0):
            x = sx * px
            add_cyl(parts, plinth, 0.56, 0.62, 0.55, (x, 0.275, z), segs=8)
            add_cyl(parts, stone, 0.38, 0.40, 5.85, (x, 3.475, z), segs=12)
            for ox, oz in ((0.34, 0.0), (-0.34, 0.0), (0.0, 0.34), (0.0, -0.34)):
                add_cyl(parts, trim, 0.11, 0.12, 5.85, (x + ox, 3.475, z + oz), segs=8)
            add_cyl(parts, trim, 0.62, 0.46, 0.45, (x, 6.625, z), segs=8)
            parts.append(beam_part((x, 6.80, z), (sx * 1.9, 9.55, z), 0.26, 0.32, trim))
            parts.append(beam_part((sx * 1.9, 9.55, z), (0.0, 10.65, z), 0.24, 0.30, trim))
        add_cyl(parts, m["GildedBronze"], 0.24, 0.24, 0.18, (0.0, 10.58, z), segs=8)
    for i in range(len(bays) - 1):
        z0, z1 = bays[i], bays[i + 1]
        zm = (z0 + z1) * 0.5
        for sx in (-1.0, 1.0):
            x = sx * px
            parts.append(beam_part((x, 6.80, z0), (x, 8.45, zm), 0.28, 0.28, trim))
            parts.append(beam_part((x, 8.45, zm), (x, 6.80, z1), 0.28, 0.28, trim))
            parts.append(beam_part((x, 6.80, z0), (0.0, 10.65, zm), 0.18, 0.22, trim))
            parts.append(beam_part((x, 6.80, z1), (0.0, 10.65, zm), 0.18, 0.22, trim))
        add_cyl(parts, m["GildedBronze"], 0.26, 0.26, 0.18, (0.0, 10.58, zm), segs=8)
    parts.append(beam_part((0.0, 10.68, -8.6), (0.0, 10.68, 8.8), 0.24, 0.26, trim))
    for sx in (-1.0, 1.0):
        parts.append(beam_part((sx * 6.9, 7.6, 0.1), (0.0, 11.15, 0.1), 0.28, 17.8, m["VaultCeilingDark"]))
    b.add_node("Nave_Colonnade_Rib_Vaults", mesh_idx=b.merge_meshes_into_single("Nave_Colonnade_Rib_Vaults_Mesh", parts))


def _add_clerestory_walls_and_sunbeams(b: GlbSceneBuilder, m: dict[str, int]) -> None:
    parts: list = []
    wx, stone, trim = STAGE_LAYOUT_RULES_M["wall_x"], m["NaveLimestone"], m["VaultTrimStone"]
    g1, g2 = m["StainedGlassPrimary"], m["StainedGlassSecondary"]
    for sx in (-1.0, 1.0):
        x = sx * wx
        add_box(parts, stone, (0.42, 8.8, 18.0), (x, 4.4, 0.1))
        add_box(parts, m["PlinthWeatheredStone"], (0.56, 0.65, 18.0), (x - sx * 0.08, 0.325, 0.1))
        add_box(parts, trim, (0.52, 0.22, 18.0), (x - sx * 0.06, 5.15, 0.1))
        for bz in STAGE_LAYOUT_RULES_M["bay_z"]:
            add_box(parts, trim, (0.58, 8.6, 0.62), (x - sx * 0.22, 4.3, bz))
        for idx, wz in enumerate(STAGE_LAYOUT_RULES_M["window_z"]):
            win_x = x - sx * 0.24
            add_box(parts, trim, (0.14, 4.8, 1.85), (win_x, 4.65, wz))
            add_box(parts, g1 if idx % 2 == 0 else g2, (0.16, 4.35, 1.48), (win_x - sx * 0.03, 4.68, wz))
            add_box(parts, trim, (0.18, 4.40, 0.11), (win_x - sx * 0.05, 4.68, wz))
            add_box(parts, trim, (0.18, 0.11, 1.52), (win_x - sx * 0.05, 5.55, wz))
    add_box(parts, stone, (14.2, 11.4, 0.45), (0.0, 5.7, 8.95))
    b.add_node("Clerestory_Walls", mesh_idx=b.merge_meshes_into_single("Clerestory_Walls_Mesh", parts))

    beam_parts = [beam_part((-6.35, 6.25, wz), (-0.85, 0.85, wz + 0.35), 0.06, 1.25, m["SunbeamGlow"]) for wz in (-4.0, 0.0, 4.0)]
    b.add_node("Sunbeam_Shafts", mesh_idx=b.merge_meshes_into_single("Sunbeam_Shafts_Mesh", beam_parts))


def _add_apse_organ_and_rose_window(b: GlbSceneBuilder, m: dict[str, int]) -> None:
    parts: list = []
    az, stone, trim = STAGE_LAYOUT_RULES_M["apse_z"], m["NaveLimestone"], m["VaultTrimStone"]
    add_box(parts, stone, (14.2, 11.6, 0.50), (0.0, 5.8, az - 0.25))
    for sx in (-1.0, 1.0):
        parts.extend(lancet_parts(1.36, 4.5, 0.95, 0.16, sx * 3.10, 1.60, az + 0.06, trim))
        parts.extend(lancet_parts(1.06, 4.1, 0.80, 0.14, sx * 3.10, 1.80, az + 0.10, m["StainedGlassSecondary"]))
    add_box(parts, m["AgedOak"], (4.60, 1.90, 0.72), (0.0, 1.32, az + 0.42))
    add_box(parts, trim, (4.84, 0.18, 0.82), (0.0, 2.34, az + 0.44))
    add_box(parts, m["AgedOak"], (4.50, 3.25, 0.42), (0.0, 4.02, az + 0.26))
    for i in range(26):
        u = (i / 25.0) * 2.0 - 1.0
        h = 1.85 + 1.45 * (1.0 - abs(abs(u) - 0.45) * 1.15)
        r = 0.042 if abs(u) > 0.65 else 0.032
        add_cyl(parts, m["OrganPipeTin"], r, r, h, (u * 2.02, 2.43 + h * 0.5, az + 0.56), segs=8)
    ry = 8.15
    parts.append(z_disc_part(1.86, 0.20, (0.0, ry, az + 0.06), trim, segs=32))
    parts.append(z_disc_part(1.62, 0.16, (0.0, ry, az + 0.11), m["StainedGlassPrimary"], segs=32))
    parts.append(z_disc_part(0.86, 0.16, (0.0, ry, az + 0.14), m["StainedGlassSecondary"], segs=24))
    parts.append(z_disc_part(0.32, 0.20, (0.0, ry, az + 0.17), trim, segs=16))
    for deg in (0.0, 30.0, 60.0, 90.0, 120.0, 150.0):
        parts.append(rot_z_box_part((3.30, 0.09), 0.14, (0.0, ry, az + 0.19), deg, trim))
    b.add_node("Apse_Organ_And_Rose", mesh_idx=b.merge_meshes_into_single("Apse_Organ_And_Rose_Mesh", parts))


def _add_pews(b: GlbSceneBuilder, m: dict[str, int]) -> None:
    oak, seat_oak = m["AgedOak"], m["WornOakSeat"]
    for name, piv, rot_y, mnt_id in STAGE_LAYOUT_RULES_M["pews"]:
        parts: list = []
        add_box(parts, seat_oak, (1.52, 0.05, 0.44), (0.0, 0.435, 0.02))
        add_box(parts, oak, (1.52, 0.50, 0.05), (0.0, 0.71, -0.22))
        add_box(parts, oak, (1.54, 0.07, 0.08), (0.0, 0.96, -0.22))
        add_box(parts, oak, (1.44, 0.05, 0.14), (0.0, 0.14, -0.34))
        for sx in (-0.76, 0.76):
            add_box(parts, oak, (0.07, 0.92, 0.54), (sx, 0.46, 0.0))
            parts.append(tri_prism_z_part(0.08, 0.18, 0.16, (sx, 0.92, -0.18), oak))
        p_idx = b.add_node(name, translation=piv, rot_y_deg=rot_y, mesh_idx=b.merge_meshes_into_single(name.replace("PROP_", "Mesh_"), parts))
        if mnt_id:
            b.add_node(mnt_id, translation=(0.0, 0.46, 0.04), parent_idx=p_idx)


def _add_pulpit(b: GlbSceneBuilder, m: dict[str, int]) -> None:
    cfg = STAGE_LAYOUT_RULES_M["pulpit"]
    parts: list = []
    add_cyl(parts, m["VaultTrimStone"], 0.42, 0.48, 0.14, (0.0, 0.07, 0.0), segs=8)
    add_cyl(parts, m["AgedOak"], 0.34, 0.30, 0.94, (0.0, 0.61, 0.0), segs=8)
    add_box(parts, m["AgedOak"], (0.64, 0.08, 0.46), (0.0, 1.12, 0.04))
    add_box(parts, m["GildedBronze"], (0.46, 0.05, 0.32), (0.0, 1.185, 0.04))
    b.add_node("PROP_pulpit_lectern_01", translation=cfg["pivot_m"], rot_y_deg=cfg["rot_y_deg"], mesh_idx=b.merge_meshes_into_single("PulpitLectern_Mesh", parts))


def _add_candelabras_and_votive(b: GlbSceneBuilder, m: dict[str, int]) -> None:
    gold, iron, wax, flame = m["GildedBronze"], m["WroughtIron"], m["CandleWax"], m["CandleFlame"]
    for name, piv in STAGE_LAYOUT_RULES_M["candelabras"]:
        parts: list = []
        add_cyl(parts, gold, 0.14, 0.24, 0.18, (0.0, 0.09, 0.0), segs=8)
        add_cyl(parts, gold, 0.035, 0.055, 1.28, (0.0, 0.82, 0.0), segs=10)
        add_box(parts, gold, (0.76, 0.04, 0.05), (0.0, 1.46, 0.0))
        for cx in (-0.34, -0.17, 0.0, 0.17, 0.34):
            ch = 0.28 if cx == 0.0 else 0.22
            add_cyl(parts, wax, 0.022, 0.024, ch, (cx, 1.48 + ch * 0.5, 0.0), segs=8)
            add_cyl(parts, flame, 0.005, 0.018, 0.07, (cx, 1.50 + ch + 0.02, 0.0), segs=6)
        b.add_node(name, translation=piv, mesh_idx=b.merge_meshes_into_single(name.replace("PROP_", "Mesh_"), parts))

    vr = STAGE_LAYOUT_RULES_M["votive_rack"]
    vp: list = []
    for sx in (-0.52, 0.52):
        add_box(vp, iron, (0.05, 1.05, 0.42), (sx, 0.525, 0.0))
    for ry, rz in ((0.76, 0.12), (0.94, 0.0), (1.10, -0.12)):
        add_box(vp, iron, (1.12, 0.04, 0.10), (0.0, ry, rz))
        for cx in (-0.40, -0.20, 0.0, 0.20, 0.40):
            add_cyl(vp, wax, 0.018, 0.018, 0.09, (cx, ry + 0.065, rz), segs=6)
            add_cyl(vp, flame, 0.004, 0.014, 0.045, (cx, ry + 0.13, rz), segs=6)
    b.add_node("PROP_votive_rack_R", translation=vr["pivot_m"], rot_y_deg=vr["rot_y_deg"], mesh_idx=b.merge_meshes_into_single("VotiveRack_R_Mesh", vp))


def _add_wedding_props(b: GlbSceneBuilder, m: dict[str, int]) -> None:
    ivory, leaf, gold = m["WeddingIvoryPetal"], m["WeddingFoliage"], m["GildedBronze"]
    arch_parts: list = []
    for sx in (-1.0, 1.0):
        add_cyl(arch_parts, ivory, 0.14, 0.18, 0.26, (sx * 1.65, 0.13, 0.0), segs=10)
        add_cyl(arch_parts, gold, 0.055, 0.065, 2.55, (sx * 1.65, 1.53, 0.0), segs=10)
        arch_parts.append(beam_part((sx * 1.65, 2.78, 0.0), (0.0, 3.92, 0.0), 0.14, 0.16, leaf))
        for t in (0.25, 0.55, 0.82):
            add_cyl(arch_parts, ivory, 0.18, 0.14, 0.22, (sx * (1.65 * (1.0 - t)), 2.78 + t * 1.14, 0.04), segs=8)
    add_cyl(arch_parts, ivory, 0.26, 0.22, 0.24, (0.0, 3.96, 0.06), segs=10)
    b.add_node("PROP_wedding_arch_01", translation=STAGE_LAYOUT_RULES_M["wedding_arch"]["pivot_m"], mesh_idx=b.merge_meshes_into_single("WeddingArch_Mesh", arch_parts))

    for name, piv in STAGE_LAYOUT_RULES_M["floral_stands"]:
        fp: list = []
        add_cyl(fp, ivory, 0.18, 0.22, 0.14, (0.0, 0.07, 0.0), segs=10)
        add_cyl(fp, ivory, 0.11, 0.13, 0.92, (0.0, 0.60, 0.0), segs=10)
        add_cyl(fp, leaf, 0.26, 0.14, 0.20, (0.0, 1.14, 0.0), segs=10)
        add_cyl(fp, ivory, 0.22, 0.24, 0.22, (0.0, 1.32, 0.0), segs=10)
        b.add_node(name, translation=piv, mesh_idx=b.merge_meshes_into_single(name.replace("PROP_", "Mesh_"), fp))


def _add_abyssal_braziers(b: GlbSceneBuilder, m: dict[str, int]) -> None:
    iron, flame = m["WroughtIron"], m["AbyssalFlame"]
    for name, piv in STAGE_LAYOUT_RULES_M["abyssal_braziers"]:
        bp: list = []
        add_cyl(bp, iron, 0.22, 0.30, 0.18, (0.0, 0.09, 0.0), segs=8)
        add_cyl(bp, iron, 0.11, 0.16, 0.86, (0.0, 0.61, 0.0), segs=8)
        add_cyl(bp, iron, 0.38, 0.20, 0.28, (0.0, 1.16, 0.0), segs=8)
        add_cyl(bp, flame, 0.04, 0.24, 0.56, (0.0, 1.54, 0.0), segs=8)
        b.add_node(name, translation=piv, mesh_idx=b.merge_meshes_into_single(name.replace("PROP_", "Mesh_"), bp))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    info = build_stage_glb(ap.parse_args().out.resolve())
    print(f"STAGE_GLB_READY: {info['path']} bytes={info['bytes']} nodes={info['nodes']} meshes={info['meshes']}")
