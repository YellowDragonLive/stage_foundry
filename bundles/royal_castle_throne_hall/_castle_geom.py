"""王室白金大理石宫殿 (royal_castle_throne_hall) UV/PBR 几何与建筑原语核。

器官定位：提供白金大理石材质规则表、方形雕花白玉鎏金柱墩（大理石墩子）、凹槽科林斯立柱、
14 段描金双心尖拱、三层帝国水晶吊灯与右侧白玉鎏金壁炉原语（严格 < 16 KB 且 <= 400 行）。

流水线索引：
  §0 受控材质规则表（MATERIAL_TABLE）与贴图采样清单（TEX_SPECS）
  §1 基础 UV 原语、大理石方墩（add_marble_pedestal_block）、双心尖拱与白金科林斯柱
  §2 宫殿特征建筑算子：三层帝国水晶吊灯、白玉鎏金壁炉、织锦壁挂与玫瑰圆窗
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

from stage_foundry.glb_uv_pack import (
    WRAP_CLAMP,
    WRAP_REPEAT,
    box_triplanar_uv,
    disc_planar_uv,
    lancet_planar_uv,
    make_uv_box_part,
    make_uv_cyl_part,
)

# §0 语义材质规则表：(base_rgba, roughness, metallic, emissive_rgb, alpha_mode, double_sided, tex_group)
MATERIAL_TABLE: dict[str, tuple[Any, ...]] = {
    "BallroomParquet": ((0.97, 0.96, 0.94, 1.0), 0.20, 0.04, None, None, False, "parquet"),
    "DaisIvoryMarble": ((0.98, 0.97, 0.95, 1.0), 0.22, 0.04, None, None, False, "parquet"),
    "PlinthCutStone": ((0.96, 0.95, 0.93, 1.0), 0.26, 0.04, None, None, False, "parquet"),
    "IvoryLimestone": ((0.96, 0.94, 0.91, 1.0), 0.36, 0.03, None, None, False, "stone"),
    "ArchTrimStone": ((0.98, 0.96, 0.92, 1.0), 0.30, 0.04, None, None, False, "stone"),
    "VaultCeilingStone": ((0.93, 0.91, 0.87, 1.0), 0.44, 0.03, None, None, False, "stone"),
    "GildedGold": ((0.96, 0.80, 0.34, 1.0), 0.20, 0.88, (0.14, 0.10, 0.02), None, False, None),
    "RoyalVelvet": ((0.56, 0.09, 0.13, 1.0), 0.72, 0.02, None, None, False, None),
    "RoyalWalnut": ((0.95, 0.92, 0.86, 1.0), 0.36, 0.05, None, None, False, "wood"),
    "HeraldicTapestry": ((0.96, 0.94, 0.94, 1.0), 0.74, 0.06, None, None, True, "tapestry"),
    "PolishedSteel": ((0.84, 0.86, 0.90, 1.0), 0.18, 0.90, None, None, False, None),
    "PalaceCrystalGlass": ((0.98, 0.99, 1.00, 1.0), 0.14, 0.00, (0.94, 0.95, 0.98), None, False, "glass"),
    "ChandelierCrystal": ((1.00, 0.98, 0.93, 1.0), 0.08, 0.20, (0.96, 0.90, 0.72), None, False, None),
    "CandleWax": ((0.97, 0.95, 0.88, 1.0), 0.54, 0.00, None, None, False, None),
    "CandleFlame": ((1.00, 0.86, 0.46, 1.0), 0.20, 0.00, (1.00, 0.78, 0.30), None, False, None),
    "HearthFire": ((1.00, 0.48, 0.16, 1.0), 0.28, 0.00, (1.00, 0.42, 0.12), None, False, None),
    "HearthSoot": ((0.18, 0.16, 0.15, 1.0), 0.92, 0.02, None, None, False, None),
    "SunbeamGlow": ((1.00, 0.93, 0.72, 0.10), 0.95, 0.00, (0.90, 0.78, 0.48), "BLEND", True, None),
    "BanquetLinen": ((0.98, 0.97, 0.94, 1.0), 0.66, 0.01, None, None, False, None),
    "RosePetal": ((0.84, 0.18, 0.26, 1.0), 0.52, 0.02, (0.14, 0.03, 0.04), None, False, None),
    "FoliageGreen": ((0.18, 0.38, 0.22, 1.0), 0.64, 0.02, None, None, False, None),
}

TEX_SPECS: tuple[tuple[str, int], ...] = (
    ("ivory_stone_albedo", WRAP_REPEAT),
    ("ivory_stone_normal", WRAP_REPEAT),
    ("ivory_stone_orm", WRAP_REPEAT),
    ("ballroom_parquet_albedo", WRAP_REPEAT),
    ("ballroom_parquet_normal", WRAP_REPEAT),
    ("ballroom_parquet_orm", WRAP_REPEAT),
    ("royal_wood_albedo", WRAP_REPEAT),
    ("royal_wood_normal", WRAP_REPEAT),
    ("royal_wood_orm", WRAP_REPEAT),
    ("heraldic_tapestry", WRAP_CLAMP),
    ("palace_crystal_glass", WRAP_CLAMP),
)


# §1 基础 UV 原语、大理石方墩、双心尖拱与白金科林斯柱 -------------------------
def add_box(parts: list, mat_idx: int, size_xyz, center_xyz, tile_m: float = 2.2) -> None:
    parts.append(make_uv_box_part(tuple(size_xyz), tuple(center_xyz), mat_idx, tile_m=tile_m))


def add_cyl(
    parts: list, mat_idx: int, r_top: float, r_bot: float, height: float, center_xyz, tile_m: float = 2.2, segs: int = 16
) -> None:
    parts.append(make_uv_cyl_part(r_top, r_bot, height, tuple(center_xyz), mat_idx, segs=segs, tile_m=tile_m))


def add_marble_pedestal_block(
    parts: list, cx: float, base_y: float, cz: float, w: float, h: float, m: dict[str, int], t: float
) -> None:
    """经典欧式白色大理石鎏金雕花方墩（多层线脚底台 + 四面黄金镶框芯板 + 挑檐顶帽）。"""
    mb, gd = m["DaisIvoryMarble"], m["GildedGold"]
    bh, ch = h * 0.17, h * 0.14
    dh = h - bh - ch
    add_box(parts, mb, (w * 1.18, bh * 0.55, w * 1.18), (cx, base_y + bh * 0.275, cz), t)
    add_box(parts, mb, (w * 1.08, bh * 0.45, w * 1.08), (cx, base_y + bh * 0.775, cz), t)
    add_box(parts, gd, (w * 1.04, 0.035, w * 1.04), (cx, base_y + bh + 0.015, cz), t)
    die_y = base_y + bh + dh * 0.5
    add_box(parts, mb, (w * 0.90, dh, w * 0.90), (cx, die_y, cz), t)
    # 四面黄金嵌框浮雕线条（外金框 + 内白玉芯，呈现真大理石方墩立体层级）
    add_box(parts, gd, (w * 0.93, dh * 0.72, w * 0.66), (cx, die_y, cz), t)
    add_box(parts, mb, (w * 0.945, dh * 0.60, w * 0.54), (cx, die_y, cz), t)
    add_box(parts, gd, (w * 0.66, dh * 0.72, w * 0.93), (cx, die_y, cz), t)
    add_box(parts, mb, (w * 0.54, dh * 0.60, w * 0.945), (cx, die_y, cz), t)
    add_box(parts, gd, (w * 1.04, 0.04, w * 1.04), (cx, base_y + bh + dh - 0.01, cz), t)
    add_box(parts, mb, (w * 1.14, ch * 0.65, w * 1.14), (cx, base_y + h - ch * 0.675, cz), t)
    add_box(parts, mb, (w * 1.20, ch * 0.35, w * 1.20), (cx, base_y + h - ch * 0.175, cz), t)


def beam_part(p0, p1, thick_y: float, width_z: float, mat_idx: int, tile_m: float = 2.2, pad: float = 0.08):
    v0, v1 = np.array(p0, dtype=np.float64), np.array(p1, dtype=np.float64)
    d = v1 - v0
    length = float(np.linalg.norm(d))
    if length < 1e-5:
        return make_uv_box_part((0.1, thick_y, width_z), tuple(v0), mat_idx, tile_m=tile_m)
    ux = d / length
    ref = np.array([0.0, 1.0, 0.0]) if abs(ux[1]) < 0.95 else np.array([0.0, 0.0, 1.0])
    uz = np.cross(ux, ref)
    uz /= np.linalg.norm(uz)
    rot = np.column_stack((ux, np.cross(uz, ux), uz)).astype(np.float32)
    pos, nrm, _, ind, _ = make_uv_box_part((length + pad, float(thick_y), float(width_z)), (0.0, 0.0, 0.0), mat_idx, tile_m=tile_m)
    wp = (pos @ rot.T + ((v0 + v1) * 0.5).astype(np.float32)).astype(np.float32)
    wn = (nrm @ rot.T).astype(np.float32)
    return wp, wn, box_triplanar_uv(wp, wn, tile_m), ind, mat_idx


def ogive_pts(p0, p1, segs: int = 14) -> list[tuple[float, float, float]]:
    v0, v1 = np.array(p0, dtype=np.float64), np.array(p1, dtype=np.float64)
    dh = np.array([v1[0] - v0[0], 0.0, v1[2] - v0[2]], dtype=np.float64)
    span, rise = float(np.linalg.norm(dh)), float(v1[1] - v0[1])
    if segs <= 1 or span < 1e-4 or rise < 1e-4:
        return [tuple(v0), tuple(v1)]
    uh, ch = dh / span, math.hypot(span, rise)
    r = 1.15 * ch
    ds = math.sqrt(max(1e-6, r * r - 0.25 * ch * ch))
    cx, cy = 0.5 * span + ds * (rise / ch), 0.5 * rise - ds * (span / ch)
    a0, a1 = math.atan2(-cy, -cx), math.atan2(rise - cy, span - cx)
    return [
        tuple(float(c) for c in (v0 + uh * (cx + r * math.cos(a)) + np.array([0.0, cy + r * math.sin(a), 0.0])))
        for a in (a0 + (a1 - a0) * (i / segs) for i in range(segs + 1))
    ]


def add_ogive_rib(
    parts: list, p0, p1, tk: float, wd: float, mat_idx: int, tile_m: float = 2.2, segs: int = 14, soffit_mat: int | None = None
) -> None:
    pts = ogive_pts(p0, p1, segs)
    for a, b in zip(pts[:-1], pts[1:]):
        parts.append(beam_part(a, b, tk, wd, mat_idx, tile_m, pad=0.06))
        if soffit_mat is not None:
            parts.append(beam_part((a[0], a[1] - tk * 0.48, a[2]), (b[0], b[1] - tk * 0.48, b[2]), tk * 0.42, wd * 0.62, soffit_mat, tile_m, pad=0.05))


def add_ring(parts: list, rad: float, tw: float, dz: float, ctr, mat_idx: int, tile_m: float = 2.2, segs: int = 24) -> None:
    cx, cy, cz = ctr
    for i in range(segs):
        a0, a1 = 2.0 * math.pi * i / segs, 2.0 * math.pi * (i + 1) / segs
        parts.append(beam_part((cx + rad * math.cos(a0), cy + rad * math.sin(a0), cz), (cx + rad * math.cos(a1), cy + rad * math.sin(a1), cz), tw, dz, mat_idx, tile_m, pad=0.03))


def add_royal_pier(parts: list, x: float, z: float, m: dict[str, int], t: float) -> None:
    """白色大理石柱墩（1.28m 方墩）+ 双层 24K 黄金柱础环 + 凹槽白大理石科林斯柱 + 黄金双层柱头。"""
    mb, tr, gd = m["DaisIvoryMarble"], m["ArchTrimStone"], m["GildedGold"]
    add_marble_pedestal_block(parts, x, 0.0, z, 1.06, 1.28, m, t)
    for mk, rt, rb, h, y, sg in (
        (gd, 0.50, 0.54, 0.12, 1.34, 20), (mb, 0.44, 0.48, 0.10, 1.45, 20), (gd, 0.44, 0.46, 0.08, 1.54, 20),
        (mb, 0.37, 0.40, 4.74, 3.95, 20),
        (gd, 0.44, 0.39, 0.12, 6.38, 16), (gd, 0.58, 0.44, 0.30, 6.59, 12), (tr, 0.66, 0.62, 0.12, 6.80, 4),
    ):
        add_cyl(parts, mk, rt, rb, h, (x, y, z), t, sg)
    for k in range(8):
        a = k * math.pi * 0.25
        add_cyl(parts, tr, 0.072, 0.078, 4.72, (x + 0.37 * math.cos(a), 3.95, z + 0.37 * math.sin(a)), t, 8)


# §2 宫殿特征建筑算子：三层帝国水晶吊灯、白玉鎏金壁炉与花窗 -------------------
def add_crystal_chandelier(parts: list, cx: float, cz: float, m: dict[str, int], t: float) -> None:
    """三层皇家帝国 24K 黄金与水晶大吊灯（自 Y=10.55m 悬垂至 Y=6.85m，画面上方璀璨可见）。"""
    gd, cr, wx, fl = m["GildedGold"], m["ChandelierCrystal"], m["CandleWax"], m["CandleFlame"]
    add_cyl(parts, gd, 0.05, 0.05, 2.25, (cx, 9.42, cz), t, 8)
    add_cyl(parts, gd, 0.24, 0.14, 0.28, (cx, 8.28, cz), t, 12)
    add_cyl(parts, cr, 0.38, 0.06, 0.58, (cx, 7.14, cz), t, 12)
    for tier_y, rad, n_arms in ((8.45, 0.62, 6), (7.95, 1.05, 10), (7.48, 1.42, 12)):
        for i in range(n_arms):
            a0, a1 = 2.0 * math.pi * i / n_arms, 2.0 * math.pi * (i + 1) / n_arms
            p0 = (cx + rad * math.cos(a0), tier_y, cz + rad * math.sin(a0))
            p1 = (cx + rad * math.cos(a1), tier_y, cz + rad * math.sin(a1))
            parts.append(beam_part(p0, p1, 0.055, 0.055, gd, t, pad=0.02))
            parts.append(beam_part((cx, tier_y + 0.14, cz), p0, 0.038, 0.038, gd, t, pad=0.02))
            add_cyl(parts, cr, 0.025, 0.06, 0.22, (p0[0], tier_y - 0.14, p0[2]), t, 6)
            add_cyl(parts, wx, 0.022, 0.024, 0.18, (p0[0], tier_y + 0.11, p0[2]), t, 6)
            add_cyl(parts, fl, 0.006, 0.020, 0.08, (p0[0], tier_y + 0.24, p0[2]), t, 6)


def add_grand_fireplace(parts: list, wall_x: float, m: dict[str, int], t: float) -> None:
    """右侧墙面不对称白色卡拉拉大理石 + 24K 黄金浮雕大壁炉与拱顶金框大镜。"""
    mb, gd, soot, fire = m["DaisIvoryMarble"], m["GildedGold"], m["HearthSoot"], m["HearthFire"]
    fx = wall_x - 0.54
    add_box(parts, mb, (1.30, 0.18, 3.65), (fx - 0.08, 0.09, 0.0), t)
    add_box(parts, gd, (1.32, 0.03, 3.68), (fx - 0.08, 0.19, 0.0), t)
    for sz in (-1.34, 1.34):
        add_box(parts, mb, (0.94, 2.30, 0.68), (fx, 1.34, sz), t)
        add_cyl(parts, gd, 0.12, 0.14, 2.16, (fx - 0.44, 1.32, sz * 0.86), t, 10)
    add_box(parts, soot, (0.28, 2.10, 2.08), (wall_x - 0.24, 1.24, 0.0), t)
    add_box(parts, gd, (0.14, 2.14, 0.14), (fx - 0.36, 1.24, -1.02), t)
    add_box(parts, gd, (0.14, 2.14, 0.14), (fx - 0.36, 1.24, 1.02), t)
    add_box(parts, gd, (0.14, 0.14, 2.18), (fx - 0.36, 2.24, 0.0), t)
    for fz, fh, fr in ((-0.50, 0.58, 0.22), (0.0, 0.82, 0.28), (0.50, 0.60, 0.22)):
        add_cyl(parts, fire, 0.03, fr, fh, (fx + 0.04, 0.30 + fh * 0.5, fz), t, 8)
    add_box(parts, mb, (1.26, 0.26, 3.74), (fx - 0.08, 2.60, 0.0), t)
    add_box(parts, gd, (1.30, 0.08, 3.80), (fx - 0.08, 2.77, 0.0), t)
    add_box(parts, mb, (0.82, 4.45, 2.95), (fx + 0.06, 5.05, 0.0), t)
    add_box(parts, gd, (0.88, 0.16, 3.08), (fx + 0.03, 7.35, 0.0), t)
    # 炉楣上方 24K 黄金边框皇家大镜与金钟摆件
    add_box(parts, gd, (0.14, 3.20, 2.05), (fx - 0.34, 4.55, 0.0), t)
    add_box(parts, m["PalaceCrystalGlass"], (0.16, 2.92, 1.78), (fx - 0.36, 4.55, 0.0), t)
    add_cyl(parts, gd, 0.16, 0.20, 0.44, (fx - 0.36, 3.02, 0.0), t, 10)


def add_wall_banner(parts: list, x: float, z: float, m: dict[str, int], t: float) -> None:
    gd, tap = m["GildedGold"], m["HeraldicTapestry"]
    add_box(parts, gd, (0.12, 4.05, 1.84), (x + 0.02, 4.30, z), t)
    bp, bn, _, bi, _ = make_uv_box_part((0.06, 3.80, 1.58), (x - 0.02, 4.30, z), tap, tile_m=t)
    parts.append((bp, bn, lancet_planar_uv(bp, z, 2.40, 1.58, 3.80, axis="x"), bi, tap))


def z_disc_part(radius: float, thickness: float, center_xyz, mat_idx: int, segs: int = 36, planar_uv: bool = False, tile_m: float = 2.2):
    cx, cy, cz = center_xyz
    hz, v, n, ix = thickness * 0.5, [], [], []
    for s in (1.0, -1.0):
        c, z, nv = len(v), cz + s * hz, (0.0, 0.0, s)
        v.append((cx, cy, z)); n.append(nv)
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            v.append((cx + radius * math.cos(a), cy + radius * math.sin(a), z)); n.append(nv)
        for i in range(segs):
            j = (i + 1) % segs
            ix.extend((c, c + 1 + i, c + 1 + j) if s > 0 else (c, c + 1 + j, c + 1 + i))
    pa, na = np.array(v, dtype=np.float32), np.array(n, dtype=np.float32)
    uv = disc_planar_uv(pa, (cx, cy), radius, flip_v=True) if planar_uv else box_triplanar_uv(pa, na, tile_m)
    return pa, na, uv, np.array(ix, dtype=np.uint32), mat_idx


def lancet_parts(w: float, h_total: float, peak_h: float, depth: float, cx: float, by: float, z: float, mat_idx: int, segs: int = 14):
    rh = max(0.05, h_total - peak_h)
    bp, bn, _, bi, _ = make_uv_box_part((w, rh, depth), (cx, by + rh * 0.5, z), mat_idx)
    out = [(bp, bn, lancet_planar_uv(bp, cx, by, w, h_total, axis="z"), bi, mat_idx)]
    lp = ogive_pts((cx - w * 0.5, by + rh, z), (cx, by + h_total, z), max(1, int(segs)))
    rp = ogive_pts((cx + w * 0.5, by + rh, z), (cx, by + h_total, z), max(1, int(segs)))
    ring = [(q[0], q[1]) for q in lp] + [(q[0], q[1]) for q in reversed(rp[:-1])]
    hz, v, n, ix = depth * 0.5, [], [], []
    for s in (1.0, -1.0):
        c, zz, nv = len(v), z + s * hz, (0.0, 0.0, s)
        v.append((cx, by + rh, zz)); n.append(nv)
        for px, py in ring:
            v.append((px, py, zz)); n.append(nv)
        for k in range(len(ring) - 1):
            ix.extend((c, c + 1 + k, c + 2 + k) if s > 0 else (c, c + 2 + k, c + 1 + k))
    pa, na = np.array(v, dtype=np.float32), np.array(n, dtype=np.float32)
    out.append((pa, na, lancet_planar_uv(pa, cx, by, w, h_total, axis="z"), np.array(ix, dtype=np.uint32), mat_idx))
    return out
