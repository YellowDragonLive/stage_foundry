"""哥特大教堂圣殿底层几何算子模块（斜梁肋拱、圆盘玫瑰窗、尖拱棱柱与局部网格追加）。

器官定位：为 build_stage_glb.py 提供纯 NumPy 几何构造算子，保持单文件 < 16 KB 且 <= 400 行。
"""
from __future__ import annotations

import math

import numpy as np

from stage_foundry.glb_builder_core import make_box_part, make_cyl_part

# 语义材质表：(base_rgba, roughness, metallic, emissive_rgb, alpha_mode, double_sided)
MATERIAL_TABLE = {
    "NaveFloorStone": ((0.22, 0.21, 0.20, 1.0), 0.78, 0.03, None, None, False),
    "ChancelMarble": ((0.36, 0.34, 0.31, 1.0), 0.48, 0.04, None, None, False),
    "PlinthWeatheredStone": ((0.16, 0.155, 0.15, 1.0), 0.92, 0.02, None, None, False),
    "NaveLimestone": ((0.31, 0.295, 0.27, 1.0), 0.84, 0.02, None, None, False),
    "VaultTrimStone": ((0.40, 0.375, 0.34, 1.0), 0.74, 0.03, None, None, False),
    "VaultCeilingDark": ((0.10, 0.11, 0.14, 1.0), 0.90, 0.02, None, None, False),
    "AltarCloth": ((0.46, 0.10, 0.12, 1.0), 0.72, 0.02, None, None, False),
    "AgedOak": ((0.23, 0.15, 0.10, 1.0), 0.68, 0.04, None, None, False),
    "WornOakSeat": ((0.28, 0.18, 0.11, 1.0), 0.48, 0.05, None, None, False),
    "GildedBronze": ((0.76, 0.59, 0.24, 1.0), 0.32, 0.82, (0.12, 0.08, 0.02), None, False),
    "OrganPipeTin": ((0.64, 0.62, 0.58, 1.0), 0.28, 0.86, None, None, False),
    "WroughtIron": ((0.08, 0.085, 0.10, 1.0), 0.50, 0.58, None, None, False),
    "StainedGlassPrimary": ((0.96, 0.70, 0.26, 1.0), 0.22, 0.00, (0.88, 0.52, 0.14), None, False),
    "StainedGlassSecondary": ((0.24, 0.48, 0.90, 1.0), 0.22, 0.00, (0.16, 0.36, 0.82), None, False),
    "CandleWax": ((0.92, 0.88, 0.78, 1.0), 0.62, 0.00, None, None, False),
    "CandleFlame": ((1.00, 0.76, 0.32, 1.0), 0.25, 0.00, (1.00, 0.68, 0.20), None, False),
    "SunbeamGlow": ((1.00, 0.82, 0.46, 0.10), 0.95, 0.00, (0.78, 0.54, 0.22), "BLEND", True),
    "WeddingIvoryPetal": ((0.95, 0.92, 0.88, 1.0), 0.55, 0.02, (0.10, 0.08, 0.06), None, False),
    "WeddingFoliage": ((0.18, 0.34, 0.20, 1.0), 0.70, 0.02, None, None, False),
    "AbyssalFlame": ((1.00, 0.26, 0.12, 1.0), 0.35, 0.00, (1.00, 0.22, 0.08), None, False),
}


def add_box(parts: list, mat_idx: int, size_xyz, center_xyz) -> None:
    parts.append(make_box_part(tuple(size_xyz), tuple(center_xyz), mat_idx))


def add_cyl(parts: list, mat_idx: int, r_top: float, r_bot: float, height: float, center_xyz, segs: int = 16) -> None:
    parts.append(make_cyl_part(r_top, r_bot, height, tuple(center_xyz), mat_idx, segs=segs))


def beam_part(p0, p1, thick_y: float, width_z: float, mat_idx: int):
    """两点间任意三维取向斜梁（用于肋架拱顶与斜射体积光束）。"""
    v0, v1 = np.array(p0, dtype=np.float64), np.array(p1, dtype=np.float64)
    d = v1 - v0
    length = float(np.linalg.norm(d))
    if length < 1e-5:
        return make_box_part((0.1, thick_y, width_z), tuple(v0), mat_idx)
    ux = d / length
    ref = np.array([0.0, 1.0, 0.0]) if abs(ux[1]) < 0.95 else np.array([0.0, 0.0, 1.0])
    uz = np.cross(ux, ref)
    uz /= np.linalg.norm(uz)
    uy = np.cross(uz, ux)
    rot = np.column_stack((ux, uy, uz)).astype(np.float32)
    pos, nrm, ind, _ = make_box_part((length + 0.08, float(thick_y), float(width_z)), (0.0, 0.0, 0.0), mat_idx)
    mid = ((v0 + v1) * 0.5).astype(np.float32)
    return (pos @ rot.T + mid).astype(np.float32), (nrm @ rot.T).astype(np.float32), ind, mat_idx


def z_disc_part(radius: float, thickness: float, center_xyz, mat_idx: int, segs: int = 24):
    cx, cy, cz = center_xyz
    hz, n = thickness * 0.5, max(6, int(segs))
    verts, norms, idxs = [], [], []
    for s in (1.0, -1.0):
        c, z, nrm = len(verts), cz + s * hz, (0.0, 0.0, s)
        verts.append((cx, cy, z))
        norms.append(nrm)
        for i in range(n):
            a = 2.0 * math.pi * i / n
            verts.append((cx + radius * math.cos(a), cy + radius * math.sin(a), z))
            norms.append(nrm)
        for i in range(n):
            j = (i + 1) % n
            idxs.extend((c, c + 1 + i, c + 1 + j) if s > 0 else (c, c + 1 + j, c + 1 + i))
    return np.array(verts, dtype=np.float32), np.array(norms, dtype=np.float32), np.array(idxs, dtype=np.uint32), mat_idx


def rot_z_box_part(size_xy, depth_z: float, center_xyz, rot_deg: float, mat_idx: int):
    pos, nrm, ind, _ = make_box_part((float(size_xy[0]), float(size_xy[1]), float(depth_z)), (0.0, 0.0, 0.0), mat_idx)
    a = math.radians(float(rot_deg))
    ca, sa = math.cos(a), math.sin(a)
    rot = np.array([[ca, -sa, 0.0], [sa, ca, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)
    shift = np.array([float(center_xyz[0]), float(center_xyz[1]), float(center_xyz[2])], dtype=np.float32)
    return (pos @ rot.T + shift).astype(np.float32), (nrm @ rot.T).astype(np.float32), ind, mat_idx


def lancet_parts(w: float, h_total: float, peak_h: float, depth: float, cx: float, base_y: float, z: float, mat_idx: int):
    rect_h = max(0.05, h_total - peak_h)
    return [
        make_box_part((w, rect_h, depth), (cx, base_y + rect_h * 0.5, z), mat_idx),
        tri_prism_z_part(w, peak_h, depth, (cx, base_y + rect_h, z), mat_idx),
    ]


def tri_prism_z_part(base_w: float, peak_h: float, thickness: float, base_center_xyz, mat_idx: int):
    cx, by, cz = base_center_xyz
    hw, hz = base_w * 0.5, thickness * 0.5
    verts, norms, idxs = [], [], []
    for s in (1.0, -1.0):
        b, z = len(verts), cz + s * hz
        verts += [(cx - hw, by, z), (cx + hw, by, z), (cx, by + peak_h, z)]
        norms += [(0.0, 0.0, s)] * 3
        idxs += [b, b + 1, b + 2] if s > 0 else [b + 2, b + 1, b]
    ln = max(1e-6, math.hypot(hw, peak_h))
    for (x0, y0), (x1, y1), nrm_xy, flip in (
        ((cx - hw, by), (cx, by + peak_h), (-peak_h / ln, hw / ln, 0.0), False),
        ((cx + hw, by), (cx, by + peak_h), (peak_h / ln, hw / ln, 0.0), True),
    ):
        b = len(verts)
        verts += [(x0, y0, cz + hz), (x0, y0, cz - hz), (x1, y1, cz - hz), (x1, y1, cz + hz)]
        norms += [nrm_xy] * 4
        idxs += [b, b + 1, b + 2, b, b + 2, b + 3] if flip else [b, b + 2, b + 1, b, b + 3, b + 2]
    return np.array(verts, dtype=np.float32), np.array(norms, dtype=np.float32), np.array(idxs, dtype=np.uint32), mat_idx
