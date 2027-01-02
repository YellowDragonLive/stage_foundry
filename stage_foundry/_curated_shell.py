"""stage_foundry v0.3 藏品少变轨（curated_static）参数化建筑壳体构建器（box / open_backdrop / japanese_classroom）。

器官定位：为真实 CC0 精模家具提供 1.0m 真米制平坦地板（五点接地误差 0.0000m，严禁隐形假平面）与
轻量建筑特征壳（如日式教室的墨绿黑板、粉笔槽、讲台踏步、左墙镂空推拉窗、右墙走廊拉门与顶棚日光灯）。

流水线：§0 受控规则表 -> §1 build_curated_room_shell() -> §2 日式教室建筑壳体算子
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .asset_search import download_polyhaven_pbr
from .glb_uv_pack import TexturedGlbBuilder, WRAP_REPEAT, make_uv_box_part, make_uv_cyl_part

# §0 受控规则表 ---------------------------------------------------------------
_JP_CLASSROOM_DEFAULTS = {"width_m": 8.4, "height_m": 3.35, "depth_m": 9.2, "tile_m": 2.2}


# §1 公开主干入口 -------------------------------------------------------------
def build_curated_room_shell(
    b: TexturedGlbBuilder,
    shell: dict[str, Any],
    surf_lock: dict[str, Any],
    *,
    res: str,
    cache_dir: Path | None,
    offline: bool,
) -> None:
    """按 shell.preset 构建 1.0m 平坦空间基座（box / open_backdrop / japanese_classroom）。"""
    preset = str(shell.get("preset") or "box")
    tile = float(shell.get("tile_m", 2.2))

    def _pbr_mat(slot: str, default_rgba: tuple[float, float, float, float], rough: float, metal: float = 0.04) -> int:
        aid = shell.get(f"{slot}_pbr")
        if not aid:
            return b.add_material(f"CuratedShell_{slot}", default_rgba, roughness=rough, metallic=metal)
        dl = download_polyhaven_pbr(str(aid), res=res, cache_dir=cache_dir, offline=offline)
        surf_lock[slot] = {
            "asset_id": str(aid), "provider": "polyhaven", "res": res,
            "license": "CC0-1.0", "files_sha256": dl["files_sha256"],
        }
        pths = dl["paths"]
        bc = b.add_texture(Path(pths["albedo"]), wrap_s=WRAP_REPEAT, wrap_t=WRAP_REPEAT, name=f"{slot}_alb")
        nm = b.add_texture(Path(pths["normal"]), wrap_s=WRAP_REPEAT, wrap_t=WRAP_REPEAT, name=f"{slot}_nrm") if "normal" in pths else None
        orm = b.add_texture(Path(pths["orm"]), wrap_s=WRAP_REPEAT, wrap_t=WRAP_REPEAT, name=f"{slot}_orm") if "orm" in pths else None
        return b.add_material(
            f"CuratedShell_{slot}", (1.0, 1.0, 1.0, 1.0), roughness=rough, metallic=metal,
            base_color_tex=bc, normal_tex=nm, normal_scale=1.15, metallic_roughness_tex=orm, occlusion_tex=orm,
        )

    if preset == "japanese_classroom":
        _build_japanese_classroom_shell(b, shell, _pbr_mat, tile)
        return

    w, h, d = float(shell.get("width_m", 11.0)), float(shell.get("height_m", 5.8)), float(shell.get("depth_m", 11.0))
    m_fl = _pbr_mat("floor", (0.86, 0.84, 0.80, 1.0), 0.35)
    parts = [make_uv_box_part((w, 0.24, d), (0.0, -0.12, 0.0), m_fl, tile_m=tile)]
    if not shell.get("open_backdrop", False):
        m_wl = _pbr_mat("wall", (0.88, 0.85, 0.80, 1.0), 0.68)
        m_cl = _pbr_mat("ceiling", (0.90, 0.88, 0.84, 1.0), 0.78)
        parts.extend([
            make_uv_box_part((w, h, 0.30), (0.0, h * 0.5, -d * 0.5), m_wl, tile_m=tile),
            make_uv_box_part((w, h, 0.30), (0.0, h * 0.5, d * 0.5), m_wl, tile_m=tile),
            make_uv_box_part((0.30, h, d), (-w * 0.5, h * 0.5, 0.0), m_wl, tile_m=tile),
            make_uv_box_part((0.30, h, d), (w * 0.5, h * 0.5, 0.0), m_wl, tile_m=tile),
            make_uv_box_part((w, 0.24, d), (0.0, h + 0.12, 0.0), m_cl, tile_m=tile),
        ])
    b.add_node("Curated_Room_Shell", mesh_idx=b.merge_meshes_into_single("CuratedMesh_Room_Shell", parts, default_tile_m=tile))


# §2 日式教室建筑壳体算子（左镂空窗通真实校园全景 + 前墨绿黑板讲台 + 右走廊拉门）
def _build_japanese_classroom_shell(b: TexturedGlbBuilder, shell: dict[str, Any], pbr_mat: Any, tile: float) -> None:
    w = float(shell.get("width_m", _JP_CLASSROOM_DEFAULTS["width_m"]))
    h = float(shell.get("height_m", _JP_CLASSROOM_DEFAULTS["height_m"]))
    d = float(shell.get("depth_m", _JP_CLASSROOM_DEFAULTS["depth_m"]))
    hw, hd = w * 0.5, d * 0.5

    m_fl = pbr_mat("floor", (0.82, 0.72, 0.56, 1.0), 0.34)
    m_wl = pbr_mat("wall", (0.93, 0.91, 0.86, 1.0), 0.74)
    m_wd = pbr_mat("wood", (0.68, 0.52, 0.36, 1.0), 0.55)
    m_cl = b.add_material("JP_Ceiling", (0.94, 0.94, 0.92, 1.0), roughness=0.82)
    m_bb = b.add_material("JP_Blackboard", (0.11, 0.25, 0.18, 1.0), roughness=0.68)
    m_al = b.add_material("JP_Aluminum", (0.76, 0.78, 0.80, 1.0), roughness=0.30, metallic=0.82)
    m_ck = b.add_material("JP_CorkBoard", (0.66, 0.49, 0.31, 1.0), roughness=0.88)
    m_fl_lt = b.add_material("JP_Fluorescent", (0.98, 0.99, 1.0, 1.0), roughness=0.2, emissive_rgb=(0.95, 0.97, 1.0))
    m_gl = b.add_material("JP_GlassPane", (0.88, 0.94, 0.98, 0.22), roughness=0.08, alpha_mode="BLEND", double_sided=True)
    m_ch_w = b.add_material("JP_ChalkWhite", (0.96, 0.96, 0.94, 1.0), roughness=0.85)
    m_ch_y = b.add_material("JP_ChalkYellow", (0.95, 0.86, 0.44, 1.0), roughness=0.85)
    m_er = b.add_material("JP_Eraser", (0.18, 0.20, 0.24, 1.0), roughness=0.85)

    parts: list[Any] = []
    # 1. 1.0m 真米制平坦木地板（顶面严格 Y=0.000m）+ 吸音白顶 + 6 组双管日光灯盘
    parts.append(make_uv_box_part((w, 0.24, d), (0.0, -0.12, 0.0), m_fl, tile_m=tile))
    parts.append(make_uv_box_part((w, 0.20, d), (0.0, h + 0.10, 0.0), m_cl, tile_m=tile))
    for lx in (-1.65, 1.65):
        for lz in (-2.45, 0.0, 2.45):
            parts.append(make_uv_box_part((0.26, 0.04, 1.28), (lx, h - 0.02, lz), m_al, tile_m=tile))
            parts.append(make_uv_box_part((0.16, 0.03, 1.22), (lx, h - 0.055, lz), m_fl_lt, tile_m=tile))

    # 2. 前墙（z=-hd）与后墙（z=+hd）：墨绿黑板 + 铝粉笔槽 + 公告栏 + 贴墙矮木讲台踏步
    parts.append(make_uv_box_part((w, h, 0.24), (0.0, h * 0.5, -hd - 0.12), m_wl, tile_m=tile))
    parts.append(make_uv_box_part((w, 0.90, 0.04), (0.0, 0.45, -hd + 0.02), m_wd, tile_m=tile))
    parts.append(make_uv_box_part((w, h, 0.24), (0.0, h * 0.5, hd + 0.12), m_wl, tile_m=tile))
    parts.append(make_uv_box_part((w, 0.90, 0.04), (0.0, 0.45, hd - 0.02), m_wd, tile_m=tile))
    # 黑板主体 (4.5m x 1.32m) + 木框 + 铝粉笔槽 + 粉笔与板擦 + 两侧软木公告栏
    parts.append(make_uv_box_part((4.66, 1.44, 0.05), (0.0, 1.66, -hd + 0.025), m_wd, tile_m=tile))
    parts.append(make_uv_box_part((4.50, 1.30, 0.04), (0.0, 1.66, -hd + 0.055), m_bb, tile_m=tile))
    parts.append(make_uv_box_part((4.58, 0.045, 0.12), (0.0, 0.97, -hd + 0.09), m_al, tile_m=tile))
    parts.append(make_uv_cyl_part(0.008, 0.008, 0.08, (-0.35, 1.00, -hd + 0.11), m_ch_w, segs=6))
    parts.append(make_uv_cyl_part(0.008, 0.008, 0.08, (-0.18, 1.00, -hd + 0.11), m_ch_y, segs=6))
    parts.append(make_uv_box_part((0.14, 0.045, 0.055), (0.25, 1.015, -hd + 0.11), m_er, tile_m=tile))
    for sx in (-3.15, 3.15):
        parts.append(make_uv_box_part((1.18, 0.96, 0.04), (sx, 1.66, -hd + 0.02), m_wd, tile_m=tile))
        parts.append(make_uv_box_part((1.08, 0.86, 0.03), (sx, 1.66, -hd + 0.04), m_ck, tile_m=tile))
    # 贴墙矮木讲台踏步（仅占 z in [-4.60, -3.55]，远在 r=2.5m 中心 floor_zone 之外）
    parts.append(make_uv_box_part((3.40, 0.12, 1.05), (0.0, 0.06, -hd + 0.525), m_wd, tile_m=tile))

    # 3. 左侧采光窗墙（x=-hw）：0.90m 窗台矮墙 + 3 扇镂空铝合金推拉窗（直见窗外 school_quad 真实校园绿树晴空！）
    parts.append(make_uv_box_part((0.24, 0.90, d), (-hw - 0.12, 0.45, 0.0), m_wl, tile_m=tile))
    parts.append(make_uv_box_part((0.32, 0.05, d), (-hw - 0.04, 0.925, 0.0), m_wd, tile_m=tile))
    parts.append(make_uv_box_part((0.24, h - 2.84, d), (-hw - 0.12, 2.84 + (h - 2.84) * 0.5, 0.0), m_wl, tile_m=tile))
    for pz in (-hd + 0.25, -1.55, 1.55, hd - 0.25):
        parts.append(make_uv_box_part((0.26, 1.94, 0.42), (-hw - 0.11, 1.89, pz), m_wl, tile_m=tile))
    for wz in (-3.05, 0.0, 3.05):
        parts.append(make_uv_box_part((0.06, 1.90, 0.05), (-hw - 0.02, 1.89, wz), m_al, tile_m=tile))
        parts.append(make_uv_box_part((0.06, 0.05, 2.68), (-hw - 0.02, 2.28, wz), m_al, tile_m=tile))

    # 4. 右侧走廊墙（x=+hw）：木质腰壁 + 前后两扇日式木框玻璃推拉门 + 顶部整排走廊气窗
    parts.append(make_uv_box_part((0.24, h, d), (hw + 0.12, h * 0.5, 0.0), m_wl, tile_m=tile))
    parts.append(make_uv_box_part((0.05, 0.92, d), (hw - 0.02, 0.46, 0.0), m_wd, tile_m=tile))
    for dz in (-2.95, 2.95):
        parts.append(make_uv_box_part((0.08, 2.12, 1.38), (hw - 0.03, 1.06, dz), m_wd, tile_m=tile))
        parts.append(make_uv_box_part((0.09, 0.92, 1.02), (hw - 0.04, 1.48, dz), m_gl, tile_m=tile))
        parts.append(make_uv_box_part((0.10, 0.04, 1.42), (hw - 0.04, 2.14, dz), m_al, tile_m=tile))
    for tz in (-1.10, 0.0, 1.10):
        parts.append(make_uv_box_part((0.08, 0.56, 0.96), (hw - 0.03, 2.62, tz), m_wd, tile_m=tile))
        parts.append(make_uv_box_part((0.09, 0.44, 0.84), (hw - 0.04, 2.62, tz), m_gl, tile_m=tile))

    b.add_node("Curated_Room_Shell", mesh_idx=b.merge_meshes_into_single("CuratedMesh_Room_Shell", parts, default_tile_m=tile))
