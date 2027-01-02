#!/usr/bin/env python3
"""哥特钟楼石阶广场（cathedral_bell_plaza）1.0m 真米制 stage.glb 生成器。

首屏索引：
  §0 受控布局规则表：主净台 / 石阶 / 钟楼 / 长椅与火盆 / 材质表
  §1 顶层公开入口：build_stage_glb(out_path) 装配各几何域并单次 write_glb 落盘
  §2 底层几何算子：Z 轴圆盘、XY 旋转方梁、尖拱窗三角棱柱、part 追加器
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np

from stage_foundry.glb_builder_core import GlbSceneBuilder, make_box_part, make_cyl_part

# §0 受控布局规则表（1.0m 真米制，Y-up；地面 Y=0，净台顶面 Y=0.32）
STAGE_LAYOUT_RULES_M = {
    "dais": {"radius_top": 4.50, "radius_bot": 4.56, "top_y": 0.32, "height": 0.80},
    "steps": [
        {"radius": 4.90, "top_y": 0.24, "bottom_y": -0.48},
        {"radius": 5.30, "top_y": 0.16, "bottom_y": -0.48},
        {"radius": 5.70, "top_y": 0.08, "bottom_y": -0.48},
    ],
    "ground": {"radius": 24.0, "top_y": 0.0, "thickness": 0.24},
    "paving_apron_m": {"radius": 7.20, "top_y": 0.012},
    "tower_center_xz": [0.0, 9.60],
    "tower_rot_y_deg": 180.0,
    "bench": {"pivot_m": [1.65, 0.32, -0.55], "rot_y_deg": -30.0, "mount_local_m": [0.0, 0.46, 0.0]},
    "braziers": {"PROP_brazier_L": [-4.05, 0.08, 3.55], "PROP_brazier_R": [4.05, 0.08, 3.55]},
    "lamps_xz": [[-7.20, 4.90], [7.20, 4.90]],
}

# 暮色哥特石材质感：低反照率防过曝，彩窗/鎏金/火光走 emissive
MATERIAL_TABLE = {
    "PlazaLimestone": ((0.24, 0.23, 0.22, 1.0), 0.88, 0.02, None),
    "StepStone": ((0.31, 0.30, 0.28, 1.0), 0.84, 0.02, None),
    "DaisMarble": ((0.40, 0.38, 0.35, 1.0), 0.56, 0.03, None),
    "TowerAshlar": ((0.28, 0.265, 0.245, 1.0), 0.90, 0.02, None),
    "TowerTrim": ((0.42, 0.395, 0.35, 1.0), 0.74, 0.03, None),
    "SlateRoof": ((0.085, 0.105, 0.16, 1.0), 0.50, 0.10, None),
    "BelfryShadow": ((0.020, 0.024, 0.035, 1.0), 0.95, 0.00, None),
    "BronzeBell": ((0.42, 0.30, 0.13, 1.0), 0.35, 0.80, None),
    "GildedGold": ((0.72, 0.56, 0.22, 1.0), 0.30, 0.85, (0.18, 0.12, 0.03)),
    "StainedGlassGold": ((0.95, 0.68, 0.24, 1.0), 0.25, 0.00, (0.80, 0.46, 0.12)),
    "StainedGlassBlue": ((0.25, 0.45, 0.85, 1.0), 0.25, 0.00, (0.12, 0.30, 0.75)),
    "BrazierFlame": ((1.00, 0.50, 0.15, 1.0), 0.40, 0.00, (1.00, 0.42, 0.08)),
    "LampIron": ((0.070, 0.075, 0.090, 1.0), 0.48, 0.50, None),
    "LampGlass": ((1.00, 0.82, 0.50, 1.0), 0.30, 0.00, (0.95, 0.68, 0.26)),
    "StoneBench": ((0.33, 0.31, 0.28, 1.0), 0.78, 0.02, None),
}

# §1 顶层公开入口 -------------------------------------------------------------

def build_stage_glb(out_path: Path) -> dict:
    b = GlbSceneBuilder(generator="stage_foundry.cathedral_bell_plaza.v1")
    mats = {
        k: b.add_material(k, s[0], roughness=s[1], metallic=s[2], emissive_rgb=s[3])
        for k, s in MATERIAL_TABLE.items()
    }
    _add_terrace(b, mats)
    _add_bell_tower(b, mats)
    _add_lamps(b, mats)
    _add_bench(b, mats)
    _add_braziers(b, mats)
    return b.write_glb(out_path)


def _add_terrace(b: GlbSceneBuilder, m: dict[str, int]) -> None:
    parts: list = []
    step = m["StepStone"]
    d = STAGE_LAYOUT_RULES_M["dais"]
    _cyl(parts, m["DaisMarble"], d["radius_top"], d["radius_bot"], d["height"],
         (0.0, d["top_y"] - d["height"] * 0.5, 0.0), segs=64)
    _cyl(parts, step, 4.60, 4.66, 0.10, (0.0, -0.43, 0.0), segs=64)
    for st in STAGE_LAYOUT_RULES_M["steps"]:
        h = st["top_y"] - st["bottom_y"]
        _cyl(parts, step, st["radius"], st["radius"] + 0.04, h, (0.0, st["top_y"] - h * 0.5, 0.0), segs=64)
    g = STAGE_LAYOUT_RULES_M["ground"]
    _cyl(parts, m["PlazaLimestone"], g["radius"], g["radius"], g["thickness"],
         (0.0, g["top_y"] - g["thickness"] * 0.5, 0.0), segs=64)
    ap = STAGE_LAYOUT_RULES_M["paving_apron_m"]
    _cyl(parts, step, ap["radius"], ap["radius"], 0.02, (0.0, ap["top_y"] - 0.01, 0.0), segs=64)
    mesh = b.merge_meshes_into_single("Plaza_Dais_Steps_Mesh", parts)
    b.add_node("Plaza_Dais_Steps", mesh_idx=mesh)


def _add_bell_tower(b: GlbSceneBuilder, m: dict[str, int]) -> None:
    parts: list = []
    trim, ashlar, slate, gold = m["TowerTrim"], m["TowerAshlar"], m["SlateRoof"], m["GildedGold"]
    shadow, blue = m["BelfryShadow"], m["StainedGlassBlue"]
    # 基座、主塔身与腰线
    _box(parts, trim, (4.50, 0.90, 4.50), (0.0, 0.45, 0.0))
    _box(parts, trim, (4.10, 0.25, 4.10), (0.0, 1.025, 0.0))
    _box(parts, ashlar, (3.20, 8.80, 3.20), (0.0, 5.55, 0.0))
    for sc_y in (3.98, 6.80, 9.80):
        _box(parts, trim, (3.46, 0.22, 3.46), (0.0, sc_y, 0.0))
    # 八道收分扶壁（压顶 + 小尖塔）
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            for bw, bd, bx, bz in ((0.52, 0.50, sx * 1.42, sz * 1.85), (0.50, 0.52, sx * 1.85, sz * 1.42)):
                _box(parts, trim, (bw, 7.55, bd), (bx, 4.925, bz))
                _box(parts, trim, (bw + 0.10, 0.30, bd + 0.10), (bx, 8.85, bz))
                _cyl(parts, trim, 0.02, 0.24, 1.15, (bx, 9.575, bz), segs=6)
    # 正立面入口尖拱门
    _box(parts, shadow, (1.20, 2.00, 0.16), (0.0, 2.15, 1.66))
    for sx in (-1.0, 1.0):
        _box(parts, trim, (0.20, 2.10, 0.24), (sx * 0.70, 2.20, 1.68))
    for sz_xyz, cy in (((1.70, 0.24, 0.28), 3.37), ((1.24, 0.20, 0.26), 3.59), ((0.68, 0.18, 0.24), 3.78)):
        _box(parts, trim, sz_xyz, (0.0, cy, 1.68))
    # 正立面双联尖拱彩窗与中柱
    for sx in (-1.0, 1.0):
        parts.extend(_lancet_parts(1.04, 2.30, 0.62, 0.16, sx * 0.62, 4.25, 1.60, trim))
        parts.extend(_lancet_parts(0.76, 1.95, 0.48, 0.14, sx * 0.62, 4.42, 1.65, blue))
    _box(parts, trim, (0.32, 2.30, 0.20), (0.0, 5.40, 1.66))
    # 正立面玫瑰窗
    rose_y = 8.35
    parts.append(_z_disc_part(1.00, 0.16, (0.0, rose_y, 1.60), trim, segs=28))
    parts.append(_z_disc_part(0.82, 0.14, (0.0, rose_y, 1.65), m["StainedGlassGold"], segs=28))
    parts.append(_z_disc_part(0.22, 0.16, (0.0, rose_y, 1.70), trim, segs=14))
    for ang in (0.0, 45.0, 90.0, 135.0):
        parts.append(_rot_z_box_part((1.66, 0.085), 0.10, (0.0, rose_y, 1.72), ang, trim))
    # 两侧立面高窗
    for sx in (-1.0, 1.0):
        _box(parts, trim, (0.12, 2.10, 0.90), (sx * 1.60, 5.35, 0.0))
        _box(parts, blue, (0.09, 1.78, 0.64), (sx * 1.63, 5.35, 0.0))
    # 钟室与铜钟
    _box(parts, trim, (3.90, 0.30, 3.90), (0.0, 10.10, 0.0))
    _box(parts, ashlar, (3.60, 2.30, 3.60), (0.0, 11.40, 0.0))
    for sz in (-1.0, 1.0):
        _box(parts, shadow, (2.20, 1.75, 0.14), (0.0, 11.40, sz * 1.79))
        for by in (10.87, 11.40, 11.93):
            _box(parts, trim, (2.20, 0.09, 0.16), (0.0, by, sz * 1.87))
        for sx in (-1.0, 1.0):
            _box(parts, trim, (0.16, 1.95, 0.16), (sx * 1.16, 11.40, sz * 1.86))
    for sx in (-1.0, 1.0):
        _box(parts, shadow, (0.14, 1.75, 2.20), (sx * 1.79, 11.40, 0.0))
        for by in (10.87, 11.40, 11.93):
            _box(parts, trim, (0.16, 0.09, 2.20), (sx * 1.87, by, 0.0))
        for sz in (-1.0, 1.0):
            _box(parts, trim, (0.16, 1.95, 0.16), (sx * 1.86, 11.40, sz * 1.16))
    _cyl(parts, m["BronzeBell"], 0.22, 0.40, 0.66, (0.0, 11.28, 1.99), segs=14)
    _box(parts, trim, (0.14, 0.30, 0.14), (0.0, 11.76, 1.99))
    # 檐口、四角小尖塔、八角尖顶与鎏金十字架
    _box(parts, trim, (4.10, 0.42, 4.10), (0.0, 12.76, 0.0))
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            _cyl(parts, trim, 0.02, 0.24, 0.95, (sx * 1.82, 13.445, sz * 1.82), segs=6)
    _cyl(parts, slate, 2.25, 2.62, 0.28, (0.0, 13.11, 0.0), segs=8)
    _cyl(parts, slate, 0.05, 2.45, 5.40, (0.0, 15.67, 0.0), segs=8)
    _cyl(parts, gold, 0.10, 0.28, 0.46, (0.0, 18.60, 0.0), segs=10)
    _box(parts, gold, (0.12, 1.30, 0.12), (0.0, 19.48, 0.0))
    _box(parts, gold, (0.72, 0.12, 0.12), (0.0, 19.75, 0.0))
    # 两侧八角角塔与飞券梁
    for sx in (-1.0, 1.0):
        tx = sx * 3.35
        _cyl(parts, ashlar, 0.94, 1.04, 8.80, (tx, 4.40, 0.0), segs=8)
        _cyl(parts, trim, 1.08, 1.08, 0.32, (tx, 8.96, 0.0), segs=8)
        _cyl(parts, slate, 0.04, 1.14, 3.30, (tx, 10.77, 0.0), segs=8)
        _cyl(parts, gold, 0.05, 0.13, 0.40, (tx, 12.62, 0.0), segs=6)
        for y0, y1, th, dp in ((6.30, 7.10, 0.30, 0.55), (8.05, 8.45, 0.26, 0.45)):
            x0, x1 = sx * 1.70, sx * 2.95
            dx, dy = x1 - x0, y1 - y0
            parts.append(_rot_z_box_part(
                (math.hypot(dx, dy) + 0.10, th), dp, ((x0 + x1) * 0.5, (y0 + y1) * 0.5, 0.0),
                math.degrees(math.atan2(dy, dx)), trim))
    cx, cz = STAGE_LAYOUT_RULES_M["tower_center_xz"]
    mesh = b.merge_meshes_into_single("Cathedral_Bell_Tower_Mesh", parts)
    b.add_node("Cathedral_Bell_Tower", translation=(cx, 0.0, cz),
               rot_y_deg=float(STAGE_LAYOUT_RULES_M["tower_rot_y_deg"]), mesh_idx=mesh)


def _add_lamps(b: GlbSceneBuilder, m: dict[str, int]) -> None:
    parts: list = []
    iron = m["LampIron"]
    for x, z in STAGE_LAYOUT_RULES_M["lamps_xz"]:
        _cyl(parts, iron, 0.24, 0.32, 0.34, (x, 0.17, z), segs=12)
        _cyl(parts, iron, 0.055, 0.075, 3.30, (x, 1.99, z), segs=10)
        _cyl(parts, iron, 0.12, 0.12, 0.10, (x, 3.69, z), segs=10)
        _cyl(parts, m["LampGlass"], 0.15, 0.22, 0.44, (x, 3.96, z), segs=6)
        _cyl(parts, iron, 0.02, 0.27, 0.24, (x, 4.30, z), segs=6)
    mesh = b.merge_meshes_into_single("Plaza_Lamps_Mesh", parts)
    b.add_node("Plaza_Lamps", mesh_idx=mesh)


def _add_bench(b: GlbSceneBuilder, m: dict[str, int]) -> None:
    cfg = STAGE_LAYOUT_RULES_M["bench"]
    parts: list = []
    stone = m["StoneBench"]
    for sx in (-1.0, 1.0):
        _box(parts, stone, (0.14, 0.32, 0.36), (sx * 0.44, 0.16, 0.0))
    _box(parts, stone, (1.12, 0.10, 0.44), (0.0, 0.37, 0.0))
    _box(parts, m["DaisMarble"], (1.16, 0.04, 0.46), (0.0, 0.44, 0.0))
    _box(parts, stone, (0.74, 0.08, 0.16), (0.0, 0.10, 0.0))
    mesh = b.merge_meshes_into_single("PROP_stone_bench_01_Mesh", parts)
    p_idx = b.add_node(
        "PROP_stone_bench_01",
        translation=tuple(float(x) for x in cfg["pivot_m"]),
        rot_y_deg=float(cfg["rot_y_deg"]),
        mesh_idx=mesh,
    )
    b.add_node("MOUNT_stone_bench_01", translation=tuple(float(x) for x in cfg["mount_local_m"]), parent_idx=p_idx)


def _add_braziers(b: GlbSceneBuilder, m: dict[str, int]) -> None:
    iron = m["LampIron"]
    for name, xyz in STAGE_LAYOUT_RULES_M["braziers"].items():
        parts: list = []
        _cyl(parts, iron, 0.11, 0.20, 0.70, (0.0, 0.35, 0.0), segs=10)
        _cyl(parts, iron, 0.34, 0.19, 0.26, (0.0, 0.83, 0.0), segs=12)
        _cyl(parts, m["BrazierFlame"], 0.03, 0.20, 0.42, (0.0, 1.17, 0.0), segs=8)
        mesh = b.merge_meshes_into_single(name + "_Mesh", parts)
        b.add_node(name, translation=(float(xyz[0]), float(xyz[1]), float(xyz[2])), mesh_idx=mesh)


# §2 底层几何算子 -------------------------------------------------------------

def _box(parts: list, mat_idx: int, size_xyz, center_xyz) -> None:
    parts.append(make_box_part(tuple(size_xyz), tuple(center_xyz), mat_idx))


def _cyl(parts: list, mat_idx: int, r_top: float, r_bot: float, height: float, center_xyz, segs: int = 16) -> None:
    parts.append(make_cyl_part(r_top, r_bot, height, tuple(center_xyz), mat_idx, segs=segs))


def _z_disc_part(radius: float, thickness: float, center_xyz, mat_idx: int, segs: int = 24):
    """沿 Z 轴双面圆盘（玫瑰窗与圆形石饰）。"""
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
    return (
        np.array(verts, dtype=np.float32),
        np.array(norms, dtype=np.float32),
        np.array(idxs, dtype=np.uint32),
        mat_idx,
    )


def _rot_z_box_part(size_xy, depth_z: float, center_xyz, rot_deg: float, mat_idx: int):
    """XY 平面绕 Z 轴旋转方盒（石棂与飞券梁）。"""
    pos, nrm, ind, _ = make_box_part((float(size_xy[0]), float(size_xy[1]), float(depth_z)), (0.0, 0.0, 0.0), mat_idx)
    a = math.radians(float(rot_deg))
    ca, sa = math.cos(a), math.sin(a)
    rot = np.array([[ca, -sa, 0.0], [sa, ca, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)
    shift = np.array([float(center_xyz[0]), float(center_xyz[1]), float(center_xyz[2])], dtype=np.float32)
    return (pos @ rot.T + shift).astype(np.float32), (nrm @ rot.T).astype(np.float32), ind, mat_idx


def _lancet_parts(w: float, h_total: float, peak_h: float, depth: float, cx: float, base_y: float, z: float, mat_idx: int):
    """哥特尖拱窗：矩形窗身 + 等腰三角尖顶。"""
    rect_h = max(0.05, h_total - peak_h)
    rect = make_box_part((w, rect_h, depth), (cx, base_y + rect_h * 0.5, z), mat_idx)
    return [rect, _tri_prism_z_part(w, peak_h, depth, (cx, base_y + rect_h, z), mat_idx)]


def _tri_prism_z_part(base_w: float, peak_h: float, thickness: float, base_center_xyz, mat_idx: int):
    cx, by, cz = base_center_xyz
    hw, hz = base_w * 0.5, thickness * 0.5
    verts, norms, idxs = [], [], []
    for s in (1.0, -1.0):
        b, z = len(verts), cz + s * hz
        verts += [(cx - hw, by, z), (cx + hw, by, z), (cx, by + peak_h, z)]
        norms += [(0.0, 0.0, s)] * 3
        idxs += [b, b + 1, b + 2] if s > 0 else [b + 2, b + 1, b]
    ln = max(1e-6, math.hypot(hw, peak_h))
    sides = (
        ((cx - hw, by), (cx, by + peak_h), (-peak_h / ln, hw / ln, 0.0), False),
        ((cx + hw, by), (cx, by + peak_h), (peak_h / ln, hw / ln, 0.0), True),
    )
    for (x0, y0), (x1, y1), nrm_xy, flip in sides:
        b = len(verts)
        verts += [(x0, y0, cz + hz), (x0, y0, cz - hz), (x1, y1, cz - hz), (x1, y1, cz + hz)]
        norms += [nrm_xy] * 4
        idxs += [b, b + 1, b + 2, b, b + 2, b + 3] if flip else [b, b + 2, b + 1, b, b + 3, b + 2]
    return (
        np.array(verts, dtype=np.float32),
        np.array(norms, dtype=np.float32),
        np.array(idxs, dtype=np.uint32),
        mat_idx,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    info = build_stage_glb(ap.parse_args().out.resolve())
    print(f"STAGE_GLB_READY: {info['path']} bytes={info['bytes']} nodes={info['nodes']} meshes={info['meshes']}")
