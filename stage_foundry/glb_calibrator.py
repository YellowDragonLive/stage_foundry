"""stage_foundry v0.3 藏品少变轨（curated_static）1.0m 非侵入物理标定与单文件 .glb 合成器。

流水线：§0 受控规则表 -> §1 append_calibrated_prop / curate_static_bundle / curate_from_lock -> §2 空间壳与落盘
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
from pathlib import Path
from typing import Any

import numpy as np

from ._curated_shell import build_curated_room_shell
from ._gltf_reader import FORBIDDEN_EXTENSIONS, load_gltf_or_glb_asset
from ._preview_tpl import render_curated_stage_mjs
from .asset_search import download_polyhaven_hdri_to_png, download_polyhaven_model
from .card_builder import STAGE_ID_RE, build_scene_card
from .glb_uv_pack import TexturedGlbBuilder, WRAP_REPEAT
from .primitives import strict_json_loads

# §0 受控规则表 ---------------------------------------------------------------
MAX_CURATED_TRIANGLES = 250000


# §1 公开主干编排函数 ---------------------------------------------------------
def append_calibrated_prop(
    builder: TexturedGlbBuilder,
    loaded: dict[str, Any],
    *,
    prop_name: str,
    asset_prefix: str,
    pivot_m: tuple[float, float, float],
    rot_y_deg: float = 0.0,
    target_height_m: float | None = None,
    scale: float | None = None,
    pitch_x_deg: float = 0.0,
    yaw_offset_deg: float = 0.0,
    mount: dict[str, Any] | None = None,
    shared_mesh_idx: int | None = None,
) -> dict[str, Any]:
    """将已加载的外源模型等比缩放、底面中心归零 (0,0,0)、支持三轴对齐与网格实例复用，挂为非烘焙 PROP_*。"""
    px_rad = math.radians(float(pitch_x_deg))
    cp, sp = math.cos(px_rad), math.sin(px_rad)
    rx_m = np.array([[1.0, 0.0, 0.0], [0.0, cp, -sp], [0.0, sp, cp]], dtype=np.float32)
    ry_rad = math.radians(float(yaw_offset_deg))
    cy, sy = math.cos(ry_rad), math.sin(ry_rad)
    ry_m = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=np.float32)
    rot_m = (ry_m @ rx_m).astype(np.float32)

    all_rot = np.vstack([(pr["pos"].astype(np.float32) @ rot_m.T) for pr in loaded["primitives"]])
    lo, hi = all_rot.min(axis=0).astype(np.float64), all_rot.max(axis=0).astype(np.float64)
    raw_h = max(1e-4, float(hi[1] - lo[1]))
    s = float(scale) if scale is not None else (float(target_height_m) / raw_h if target_height_m is not None else 1.0)
    cx, cz, by = 0.5 * (lo[0] + hi[0]), 0.5 * (lo[2] + hi[2]), lo[1]

    if shared_mesh_idx is not None:
        m_idx = shared_mesh_idx
    else:
        img_to_tex: dict[int, int] = {}
        for t_i, t_def in enumerate(loaded["textures"]):
            src = t_def.get("source")
            if isinstance(src, int) and 0 <= src < len(loaded["images_bytes"]):
                raw_img, mime = loaded["images_bytes"][src]
                img_to_tex[t_i] = builder.add_texture(raw_img, wrap_s=WRAP_REPEAT, wrap_t=WRAP_REPEAT, mime_type=mime, name=f"{asset_prefix}_t{t_i}")

        mat_map: dict[int, int] = {}
        for m_i, m_def in enumerate(loaded["materials"]):
            pbr = m_def.get("pbrMetallicRoughness") or {}
            rgba = tuple(float(x) for x in (pbr.get("baseColorFactor") or (1.0, 1.0, 1.0, 1.0)))[:4]
            em = tuple(float(x) for x in m_def["emissiveFactor"])[:3] if "emissiveFactor" in m_def else None
            bc_i = (pbr.get("baseColorTexture") or {}).get("index")
            mr_i = (pbr.get("metallicRoughnessTexture") or {}).get("index")
            nm_d = m_def.get("normalTexture") or {}
            oc_d = m_def.get("occlusionTexture") or {}
            em_i = (m_def.get("emissiveTexture") or {}).get("index")
            mat_map[m_i] = builder.add_material(
                f"{asset_prefix}__{m_def.get('name') or f'mat_{m_i}'}",
                rgba,
                roughness=float(pbr.get("roughnessFactor", 0.8)),
                metallic=float(pbr.get("metallicFactor", 0.0)),
                emissive_rgb=em,
                alpha_mode=m_def.get("alphaMode"),
                double_sided=bool(m_def.get("doubleSided", False)),
                base_color_tex=img_to_tex.get(bc_i) if isinstance(bc_i, int) else None,
                metallic_roughness_tex=img_to_tex.get(mr_i) if isinstance(mr_i, int) else None,
                normal_tex=img_to_tex.get(nm_d.get("index")) if isinstance(nm_d.get("index"), int) else None,
                normal_scale=float(nm_d.get("scale", 1.0)),
                occlusion_tex=img_to_tex.get(oc_d.get("index")) if isinstance(oc_d.get("index"), int) else None,
                emissive_tex=img_to_tex.get(em_i) if isinstance(em_i, int) else None,
            )
        fallback_mat = builder.add_material(f"{asset_prefix}__default", (0.85, 0.84, 0.82, 1.0), roughness=0.65)
        parts = []
        for pr in loaded["primitives"]:
            p_rot = (pr["pos"].astype(np.float32) @ rot_m.T).astype(np.float64)
            p_cal = ((p_rot - np.array([cx, by, cz])) * s).astype(np.float32)
            n_cal = (pr["nrm"].astype(np.float32) @ rot_m.T).astype(np.float32)
            parts.append((p_cal, n_cal, pr["uv"], pr["ind"], mat_map.get(pr["mat_idx"], fallback_mat)))
        mesh_name = prop_name.replace("PROP_", "CuratedMesh_") if prop_name.startswith("PROP_") else f"CuratedMesh_{prop_name}"
        m_idx = builder.merge_meshes_into_single(mesh_name, parts)

    p_node = builder.add_node(prop_name, translation=pivot_m, rot_y_deg=rot_y_deg, mesh_idx=m_idx)
    if mount:
        loc = tuple(float(x) for x in mount["local_seat_m"])
        builder.add_node(str(mount["mount_id"]), translation=loc, parent_idx=p_node)
    return {"scale_applied": round(s, 6), "triangles": loaded["triangles"], "mesh_idx": m_idx}


def curate_static_bundle(
    root_dir: Path,
    stage_id: str,
    spec: dict[str, Any],
    *,
    cache_dir: Path | None = None,
    offline: bool = False,
) -> dict[str, Any]:
    """按藏品规格书拉取 CC0 资产 -> 1.0m 物理标定合并为 stage.glb + env_ibl.png + cc0_lock.json + scene_card.json。"""
    if not isinstance(stage_id, str) or not STAGE_ID_RE.match(stage_id):
        raise ValueError(f"UNSAFE_STAGE_ID: 非法 stage_id={stage_id!r}")
    repo_root = root_dir.resolve()
    bundles_root = (repo_root / "bundles").resolve()
    b_dir = (bundles_root / stage_id).resolve()
    if b_dir == bundles_root or not b_dir.is_relative_to(bundles_root):
        raise ValueError(f"舞台目录越界: {b_dir}")
    b_dir.mkdir(parents=True, exist_ok=True)

    res = str(spec.get("res") or "1k")
    b = TexturedGlbBuilder(generator=f"stage_foundry.curated_static.v0.3.{stage_id}")
    lock_assets: dict[str, Any] = {"ibl": None, "surfaces": {}, "props": []}

    # 1. 拉取实拍 CC0 HDRI -> ./textures/env_ibl.png
    ibl_id = spec.get("ibl_hdri")
    if ibl_id:
        lock_assets["ibl"] = download_polyhaven_hdri_to_png(
            str(ibl_id), b_dir / "textures" / "env_ibl.png", res=res, cache_dir=cache_dir, offline=offline
        )

    # 2. 真实平坦 1.0m 空间基座（采用 CC0 真扫描大理石/石材 PBR 贴图，严禁隐形假地板作弊）
    shell = spec.get("room_shell") or {}
    if shell:
        build_curated_room_shell(b, shell, lock_assets["surfaces"], res=res, cache_dir=cache_dir, offline=offline)

    # 3. 逐件拉取并标定 CC0 3D 精模 PROP_*（同规格自动复用 mesh_idx 避免重复顶点与贴图膨胀）
    total_tris = 0
    loaded_cache: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    mesh_cache: dict[tuple[Any, ...], int] = {}
    for ps in spec.get("props") or []:
        aid = str(ps["asset_id"])
        if aid not in loaded_cache:
            dl = download_polyhaven_model(aid, res=res, cache_dir=cache_dir, offline=offline)
            loaded_cache[aid] = (dl, load_gltf_or_glb_asset(Path(dl["gltf_path"])))
        dl, loaded = loaded_cache[aid]
        total_tris += int(loaded["triangles"])
        if total_tris > MAX_CURATED_TRIANGLES:
            raise ValueError(f"TRIANGLE_BUDGET_EXCEEDED: 累计 {total_tris} 面超出 {MAX_CURATED_TRIANGLES}")
        mkey = (aid, ps.get("target_height_m"), ps.get("scale"), float(ps.get("pitch_x_deg", 0.0)), float(ps.get("yaw_offset_deg", 0.0)))
        cal = append_calibrated_prop(
            b, loaded, prop_name=str(ps["node_name"]), asset_prefix=f"cc0_{aid}",
            pivot_m=tuple(float(x) for x in ps["pivot_m"]), rot_y_deg=float(ps.get("rot_y_deg", 0.0)),
            target_height_m=ps.get("target_height_m"), scale=ps.get("scale"),
            pitch_x_deg=float(ps.get("pitch_x_deg", 0.0)), yaw_offset_deg=float(ps.get("yaw_offset_deg", 0.0)),
            mount=ps.get("mount"), shared_mesh_idx=mesh_cache.get(mkey),
        )
        mesh_cache.setdefault(mkey, cal["mesh_idx"])
        lock_assets["props"].append({
            "node_name": ps["node_name"],
            "asset_id": aid,
            "provider": "polyhaven",
            "res": res,
            "license": "CC0-1.0",
            "files_sha256": dl["files_sha256"],
            "scale_applied": cal["scale_applied"],
            "triangles": cal["triangles"],
        })

    info = b.write_glb(b_dir / "stage.glb")
    glb_sha = hashlib.sha256((b_dir / "stage.glb").read_bytes()).hexdigest()

    deck_r = float(spec.get("deck_radius_m", 3.4))
    title = str(spec.get("title") or stage_id)
    topo = str(spec.get("topology") or "enclosed_room")
    _atomic_write(b_dir / "stage.mjs", render_curated_stage_mjs(stage_id, title, topo, deck_r))

    seed = _build_seed_card(stage_id, title, topo, deck_r, spec)
    _atomic_write(b_dir / "scene_card.json", (json.dumps(seed, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    card = build_scene_card(repo_root, stage_id, write=True)

    # 4. 写出纯文本 cc0_lock.json（零本机盘符路径，与 scene_card.json 全量三角面口径严格对齐）
    lock_doc = {
        "schema_version": "stage_foundry_cc0_lock.v1",
        "stage_id": stage_id,
        "scene_track": "curated_static",
        "glb_sha256": card["glb_sha256"],
        "glb_triangles": card["glb_triangles"],
        "spec": copy.deepcopy(spec),
        "locked_assets": lock_assets,
    }
    _atomic_write(b_dir / "cc0_lock.json", (json.dumps(lock_doc, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return {"ok": True, "stage_id": stage_id, "glb_bytes": info["bytes"], "glb_sha256": card["glb_sha256"], "glb_triangles": card["glb_triangles"]}


def curate_from_lock(root_dir: Path, stage_id: str, *, cache_dir: Path | None = None, offline: bool = False) -> dict[str, Any]:
    """从已提交的纯文本 cc0_lock.json 确定性重建 stage.glb（缺失缓存时 Fail-Closed 绝不覆写正式卡带）。"""
    if not isinstance(stage_id, str) or not STAGE_ID_RE.match(stage_id):
        raise ValueError(f"UNSAFE_STAGE_ID: 非法 stage_id={stage_id!r}")
    bundles_root = (root_dir.resolve() / "bundles").resolve()
    lock_p = (bundles_root / stage_id / "cc0_lock.json").resolve()
    if not lock_p.is_relative_to(bundles_root):
        raise ValueError(f"UNSAFE_STAGE_ID: 锁文件路径越界 {stage_id!r}")
    if not lock_p.is_file():
        raise FileNotFoundError(f"CC0_LOCK_MISSING: 未找到 {lock_p}")
    lock_doc = strict_json_loads(lock_p.read_text(encoding="utf-8"), label=lock_p.name)
    return curate_static_bundle(root_dir, stage_id, lock_doc["spec"], cache_dir=cache_dir, offline=offline)


# §2 底层种子卡构造与原子落盘 -------------------------------------------------
def _build_seed_card(stage_id: str, title: str, topo: str, deck_r: float, spec: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": "vmd_scene_card.v1", "stage_id": stage_id, "scene_track": "curated_static",
        "title": title, "archetype": str(spec.get("archetype") or "curated_static_room"), "unit_scale_m": 1.0,
        "seasons": list(spec.get("seasons") or ["any"]), "supports_timelapse": False,
        "mood_tags": list(spec.get("mood_tags") or ["curated", "cc0", "realistic"]),
        "luma_band": str(spec.get("luma_band") or "mid"), "anchors": list(spec.get("anchors") or ["curated_centerpiece"]),
        "topology": topo, "deck_radius_m": deck_r, "recommended_aspects": list(spec.get("recommended_aspects") or ["16:9", "21:9", "9:16"]),
        "themes": list(spec.get("themes") or ["canonical", "sunset_afterschool", "evening_dim"]), "default_theme": "canonical",
        "entry_mjs": "stage.mjs", "entry_glb": "stage.glb", "source": f"stage_foundry/bundles/{stage_id}/stage.glb",
        "spatial_envelope": spec.get("spatial_envelope") or {
            "enclosure": "enclosed", "nav_bounds_m": [[-4.2, 0.0, -5.0], [4.2, 6.0, 5.0]],
            "camera_envelope": {"center_yaw_deg": 0.0, "yaw_bounds_deg": [-68.0, 68.0], "min_dist_m": 1.25, "max_dist_m": 8.5},
        },
        "floor_zone": spec.get("floor_zone") or {"shape": "disc", "center_xz_m": [0.0, 0.0], "radius_m": deck_r, "elevation_m": 0.0},
        "atmosphere": spec.get("atmosphere") or {"lighting_profile": "warm_sunbeam", "background_hex": "#2a2520", "fog_color_hex": "#2a2520", "fog_density": 0.002},
        "props": [
            {"node_name": ps["node_name"], "role": str(ps.get("role") or "curated_prop"), "pivot_m": list(ps["pivot_m"]),
             **({"mount": {k: v for k, v in ps["mount"].items() if k != "local_seat_m"}} if ps.get("mount") else {})}
            for ps in (spec.get("props") or [])
        ],
        "screens": [], "default_mode": str(spec.get("default_mode") or "canonical_salon"),
        "modes": spec.get("modes") or {"canonical_salon": {"label": "原貌藏品厅", "theme": "canonical", "hide_props": [], "prop_transforms": {}}, "default": {"label": "全要素巡检", "hide_props": [], "prop_transforms": {}}},
    }


def _atomic_write(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f"{target.name}.{os.getpid()}.tmp")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, target)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
