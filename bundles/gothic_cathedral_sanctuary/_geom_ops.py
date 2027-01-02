"""哥特大教堂圣殿 UV/PBR 几何算子与无贴图冷启动内存纹理回退核。

器官定位：为 build_stage_glb.py 提供真双心尖拱、带 UV 几何原语及零磁盘依赖内存 PNG PBR 回退，
严格控制在 < 16 KB 且 <= 400 行。
"""
from __future__ import annotations

import math
import struct
from typing import Any
import zlib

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
    "NaveFloorStone": ((0.68, 0.65, 0.61, 1.0), 0.86, 0.03, None, None, False, "stone"),
    "ChancelMarble": ((0.92, 0.89, 0.84, 1.0), 0.56, 0.04, None, None, False, "stone"),
    "PlinthWeatheredStone": ((0.54, 0.52, 0.49, 1.0), 0.94, 0.02, None, None, False, "stone"),
    "NaveLimestone": ((0.88, 0.85, 0.80, 1.0), 0.90, 0.02, None, None, False, "stone"),
    "VaultTrimStone": ((0.96, 0.93, 0.88, 1.0), 0.82, 0.03, None, None, False, "stone"),
    "VaultCeilingDark": ((0.36, 0.38, 0.44, 1.0), 0.94, 0.02, None, None, False, "stone"),
    "AltarCloth": ((0.46, 0.10, 0.12, 1.0), 0.72, 0.02, None, None, False, None),
    "AgedOak": ((0.88, 0.80, 0.72, 1.0), 0.82, 0.04, None, None, False, "oak"),
    "WornOakSeat": ((0.96, 0.88, 0.78, 1.0), 0.62, 0.05, None, None, False, "oak"),
    "GildedBronze": ((0.76, 0.59, 0.24, 1.0), 0.32, 0.82, (0.12, 0.08, 0.02), None, False, None),
    "OrganPipeTin": ((0.64, 0.62, 0.58, 1.0), 0.28, 0.86, None, None, False, None),
    "WroughtIron": ((0.08, 0.085, 0.10, 1.0), 0.50, 0.58, None, None, False, None),
    "StainedGlassPrimary": ((1.00, 0.97, 0.92, 1.0), 0.22, 0.00, (0.98, 0.92, 0.82), None, False, "rose"),
    "StainedGlassSecondary": ((0.96, 0.98, 1.00, 1.0), 0.22, 0.00, (0.88, 0.92, 1.00), None, False, "lancet"),
    "CandleWax": ((0.92, 0.88, 0.78, 1.0), 0.62, 0.00, None, None, False, None),
    "CandleFlame": ((1.00, 0.76, 0.32, 1.0), 0.25, 0.00, (1.00, 0.68, 0.20), None, False, None),
    "SunbeamGlow": ((1.00, 0.82, 0.46, 0.10), 0.95, 0.00, (0.78, 0.54, 0.22), "BLEND", True, None),
    "WeddingIvoryPetal": ((0.95, 0.92, 0.88, 1.0), 0.55, 0.02, (0.10, 0.08, 0.06), None, False, None),
    "WeddingFoliage": ((0.18, 0.34, 0.20, 1.0), 0.70, 0.02, None, None, False, None),
    "AbyssalFlame": ((1.00, 0.26, 0.12, 1.0), 0.35, 0.00, (1.00, 0.22, 0.08), None, False, None),
}

TEX_SPECS: tuple[tuple[str, int], ...] = (
    ("limestone_albedo", WRAP_REPEAT),
    ("limestone_normal", WRAP_REPEAT),
    ("limestone_orm", WRAP_REPEAT),
    ("oak_albedo", WRAP_REPEAT),
    ("oak_normal", WRAP_REPEAT),
    ("oak_orm", WRAP_REPEAT),
    ("rose_glass", WRAP_CLAMP),
    ("lancet_glass", WRAP_CLAMP),
)


# §1 带 UV 几何原语与真双心尖拱算子 -----------------------------------------
def add_box(parts: list, mat_idx: int, size_xyz, center_xyz, tile_m: float = 3.6) -> None:
    parts.append(make_uv_box_part(tuple(size_xyz), tuple(center_xyz), mat_idx, tile_m=tile_m))


def add_cyl(
    parts: list, mat_idx: int, r_top: float, r_bot: float, height: float, center_xyz, tile_m: float = 3.6, segs: int = 16
) -> None:
    parts.append(make_uv_cyl_part(r_top, r_bot, height, tuple(center_xyz), mat_idx, segs=segs, tile_m=tile_m))


def beam_part(p0, p1, thick_y: float, width_z: float, mat_idx: int, tile_m: float = 3.6, pad: float = 0.08):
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


def ogive_pts(p0, p1, segs: int = 8) -> list[tuple[float, float, float]]:
    """真双心尖拱圆弧采样（R = 1.15 * 弦长，起拱陡峭、拱顶成尖）。"""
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
    parts: list, p0, p1, tk: float, wd: float, mat_idx: int, tile_m: float = 1.1, segs: int = 14, soffit: bool = False
) -> None:
    pts = ogive_pts(p0, p1, segs)
    for a, b in zip(pts[:-1], pts[1:]):
        parts.append(beam_part(a, b, tk, wd, mat_idx, tile_m, pad=0.06))
        if soffit:
            parts.append(beam_part((a[0], a[1] - tk * 0.48, a[2]), (b[0], b[1] - tk * 0.48, b[2]), tk * 0.36, wd * 0.46, mat_idx, tile_m, pad=0.05))


def add_ring(parts: list, rad: float, tw: float, dz: float, ctr, mat_idx: int, tile_m: float = 1.1, segs: int = 24) -> None:
    cx, cy, cz = ctr
    for i in range(segs):
        a0, a1 = 2.0 * math.pi * i / segs, 2.0 * math.pi * (i + 1) / segs
        parts.append(beam_part((cx + rad * math.cos(a0), cy + rad * math.sin(a0), cz), (cx + rad * math.cos(a1), cy + rad * math.sin(a1), cz), tw, dz, mat_idx, tile_m, pad=0.03))


def add_fluted_pier(parts: list, x: float, z: float, pl: int, st: int, tr: int, t: float) -> None:
    for mk, rt, rb, h, y, sg in (
        (pl, 0.64, 0.68, 0.26, 0.13, 8), (pl, 0.55, 0.61, 0.22, 0.37, 12), (tr, 0.48, 0.53, 0.12, 0.54, 16),
        (st, 0.36, 0.38, 5.74, 3.47, 16), (tr, 0.50, 0.42, 0.14, 6.41, 16), (tr, 0.62, 0.49, 0.24, 6.60, 12),
        (tr, 0.68, 0.64, 0.12, 6.78, 8),
    ):
        add_cyl(parts, mk, rt, rb, h, (x, y, z), t, sg)
    for ox, oz in ((0.35, 0.0), (-0.35, 0.0), (0.0, 0.35), (0.0, -0.35)):
        add_cyl(parts, tr, 0.115, 0.125, 5.74, (x + ox, 3.47, z + oz), t, 10)
    for deg in (45.0, 135.0, 225.0, 315.0):
        ca, sa = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        add_cyl(parts, st, 0.08, 0.085, 5.74, (x + 0.33 * ca, 3.47, z + 0.33 * sa), t, 8)
    add_cyl(parts, tr, 0.46, 0.46, 0.08, (x, 3.45, z), t, 16)


def add_rose_tracery(parts: list, ry: float, az: float, tr: int, t: float) -> None:
    add_ring(parts, 1.62, 0.12, 0.20, (0.0, ry, az + 0.19), tr, t, 32)
    add_ring(parts, 0.96, 0.075, 0.16, (0.0, ry, az + 0.19), tr, t, 24)
    for k in range(12):
        a = math.radians(k * 30.0 + 15.0)
        add_ring(parts, 0.24, 0.05, 0.14, (1.28 * math.cos(a), ry + 1.28 * math.sin(a), az + 0.20), tr, t, 10)
    for k in range(6):
        a = math.radians(k * 60.0)
        add_ring(parts, 0.22, 0.045, 0.14, (0.62 * math.cos(a), ry + 0.62 * math.sin(a), az + 0.20), tr, t, 10)


def z_disc_part(radius: float, thickness: float, center_xyz, mat_idx: int, segs: int = 36, rose_uv: bool = False, tile_m: float = 3.6):
    cx, cy, cz = center_xyz
    hz, v, n, ix = thickness * 0.5, [], [], []
    for s in (1.0, -1.0):
        c, z, nv = len(v), cz + s * hz, (0.0, 0.0, s)
        v.append((cx, cy, z))
        n.append(nv)
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            v.append((cx + radius * math.cos(a), cy + radius * math.sin(a), z))
            n.append(nv)
        for i in range(segs):
            j = (i + 1) % segs
            ix.extend((c, c + 1 + i, c + 1 + j) if s > 0 else (c, c + 1 + j, c + 1 + i))
    pa, na = np.array(v, dtype=np.float32), np.array(n, dtype=np.float32)
    uv = disc_planar_uv(pa, (cx, cy), radius) if rose_uv else box_triplanar_uv(pa, na, tile_m)
    return pa, na, uv, np.array(ix, dtype=np.uint32), mat_idx


def lancet_parts(w: float, h_total: float, peak_h: float, depth: float, cx: float, by: float, z: float, mat_idx: int, segs: int = 8):
    rh = max(0.05, h_total - peak_h)
    bp, bn, _, bi, _ = make_uv_box_part((w, rh, depth), (cx, by + rh * 0.5, z), mat_idx)
    out = [(bp, bn, lancet_planar_uv(bp, cx, by, w, h_total, axis="z"), bi, mat_idx)]
    lp = ogive_pts((cx - w * 0.5, by + rh, z), (cx, by + h_total, z), max(1, int(segs)))
    rp = ogive_pts((cx + w * 0.5, by + rh, z), (cx, by + h_total, z), max(1, int(segs)))
    ring = [(q[0], q[1]) for q in lp] + [(q[0], q[1]) for q in reversed(rp[:-1])]
    hz, v, n, ix = depth * 0.5, [], [], []
    for s in (1.0, -1.0):
        c, zz, nv = len(v), z + s * hz, (0.0, 0.0, s)
        v.append((cx, by + rh, zz))
        n.append(nv)
        for px, py in ring:
            v.append((px, py, zz))
            n.append(nv)
        for k in range(len(ring) - 1):
            ix.extend((c, c + 1 + k, c + 2 + k) if s > 0 else (c, c + 2 + k, c + 1 + k))
    pa, na = np.array(v, dtype=np.float32), np.array(n, dtype=np.float32)
    out.append((pa, na, lancet_planar_uv(pa, cx, by, w, h_total, axis="z"), np.array(ix, dtype=np.uint32), mat_idx))
    return out


# §2 零外部依赖内存 PNG 程序化 PBR 回退（冷启动缺失 textures/ 自动自愈） ----
def _encode_png_rgb(rgb: np.ndarray) -> bytes:
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[y].tobytes() for y in range(h))
    def _chk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _chk(b"IHDR", ihdr) + _chk(b"IDAT", zlib.compress(raw, 6)) + _chk(b"IEND", b"")


def _height_to_normal(hmap: np.ndarray, strength: float = 3.0) -> np.ndarray:
    gx = (np.roll(hmap, -1, axis=1) - np.roll(hmap, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(hmap, -1, axis=0) - np.roll(hmap, 1, axis=0)) * 0.5 * strength
    nz = np.ones_like(hmap)
    ln = np.sqrt(gx * gx + gy * gy + nz * nz)
    return np.clip(np.stack((-gx / ln * 0.5 + 0.5, gy / ln * 0.5 + 0.5, nz / ln * 0.5 + 0.5), axis=-1) * 255.0, 0, 255).astype(np.uint8)


def synthesize_fallback_textures(size: int = 128) -> dict[str, bytes]:
    """当本地 textures/ 缺失时，纯 NumPy 内存合成 8 张无缝 PBR PNG 字节流。"""
    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    uu, vv = np.meshgrid(u, u)
    # 1) 石材切石砖缝 + 漫斑
    row = np.floor(vv * 6.0)
    off_u = (uu * 3.0 + (row % 2.0) * 0.5) % 1.0
    off_v = (vv * 6.0) % 1.0
    mortar = np.minimum(np.minimum(off_u, 1.0 - off_u) * 2.0, np.minimum(off_v, 1.0 - off_v)) < 0.055
    grain = 0.05 * np.sin(uu * 24.0 * math.pi) * np.cos(vv * 18.0 * math.pi) + 0.03 * np.sin((uu + vv) * 40.0 * math.pi)
    sh = np.where(mortar, 0.25, 0.78 + grain).astype(np.float32)
    s_alb = np.clip(np.stack((sh * 0.96, sh * 0.93, sh * 0.88), axis=-1) * 255.0, 0, 255).astype(np.uint8)
    s_orm = np.clip(np.stack((np.where(mortar, 0.45, 0.95), np.where(mortar, 0.95, 0.78), np.zeros_like(sh)), axis=-1) * 255.0, 0, 255).astype(np.uint8)
    # 2) 橡木直纹
    w_wave = 0.5 + 0.5 * np.sin(uu * 36.0 * math.pi + 1.8 * np.sin(vv * 6.0 * math.pi))
    wh = (0.58 + 0.16 * w_wave).astype(np.float32)
    o_alb = np.clip(np.stack((wh * 1.05, wh * 0.80, wh * 0.58), axis=-1) * 255.0, 0, 255).astype(np.uint8)
    o_orm = np.clip(np.stack((0.75 + 0.2 * w_wave, 0.65 - 0.15 * w_wave, np.zeros_like(wh)), axis=-1) * 255.0, 0, 255).astype(np.uint8)
    # 3) 玫瑰窗与尖拱彩绘玻璃
    dx, dy = uu - 0.5, vv - 0.5
    rad, ang = np.hypot(dx, dy) * 2.0, np.arctan2(dy, dx)
    lead_r = (np.abs(np.sin(ang * 6.0)) < 0.08) | (np.abs(rad - 0.52) < 0.04) | (rad > 0.94)
    rose = np.stack((0.88 - 0.35 * np.cos(ang * 3.0), 0.48 + 0.32 * np.sin(rad * 6.0), 0.35 + 0.55 * np.sin(ang * 6.0) ** 2), axis=-1)
    rose[lead_r] = 0.04
    lead_l = (np.abs(np.sin(uu * 6.0 * math.pi)) < 0.08) | (np.abs(np.sin(vv * 10.0 * math.pi)) < 0.08)
    lanc = np.stack((0.28 + 0.45 * vv, 0.42 + 0.32 * np.sin(uu * math.pi), 0.88 - 0.25 * vv), axis=-1)
    lanc[lead_l] = 0.04
    return {
        "limestone_albedo": _encode_png_rgb(s_alb),
        "limestone_normal": _encode_png_rgb(_height_to_normal(sh, 3.2)),
        "limestone_orm": _encode_png_rgb(s_orm),
        "oak_albedo": _encode_png_rgb(o_alb),
        "oak_normal": _encode_png_rgb(_height_to_normal(wh, 2.4)),
        "oak_orm": _encode_png_rgb(o_orm),
        "rose_glass": _encode_png_rgb(np.clip(rose * 255.0, 0, 255).astype(np.uint8)),
        "lancet_glass": _encode_png_rgb(np.clip(lanc * 255.0, 0, 255).astype(np.uint8)),
    }
