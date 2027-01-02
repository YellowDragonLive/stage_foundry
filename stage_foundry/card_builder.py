"""造景期卡带静态拍平编译器（build-card）与一键开荒脚手架（init）。

器官定位：在造景期将开放 archetypes/*.json 的 extends 链静态拍平进 scene_card.json，
重扫 .glb 实测几何时无损保留手写 modes{} / ergo_profile，支持无原型自由开荒。

流水线索引：
  §0 受控规则表：舞台 ID 正则、自由无原型默认基线与 StageHost 外观壳/生成脚本模板
  §1 公开主干编排：build_scene_card() / init_stage_bundle()
  §2 底层纯函数算子：外观壳渲染与原子落盘
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import re
from typing import Any

from .archetypes import resolve_archetype
from .glb_inspector import ensure_bundle_glb, inspect_glb_hierarchy
from .indexer import MAX_CARD_BYTES, SCENE_CARD_SCHEMA, validate_scene_card
from .primitives import ALLOWED_SCENE_TRACKS, strict_json_loads

# §0 受控规则表

STAGE_ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,63}$")

FREEFORM_BASE: dict[str, Any] = {
    "archetype_id": "custom_freeform",
    "title": "Custom Freeform 3D Stage",
    "unit_scale_m": 1.0,
    "topology": "arena_360",
    "deck_radius_m": 3.2,
    "luma_band": "mid",
    "seasons": ["any"],
    "mood_tags": ["custom", "glb_stage"],
    "anchors": ["center_deck"],
    "recommended_aspects": ["16:9", "9:16"],
    "spatial_envelope": {
        "enclosure": "semi_open",
        "nav_bounds_m": [[-4.0, 0.0, -4.0], [4.0, 4.0, 4.0]],
        "camera_envelope": {"center_yaw_deg": 0.0, "yaw_bounds_deg": [-60.0, 60.0], "min_dist_m": 1.1, "max_dist_m": 8.0},
    },
    "floor_zone": {"shape": "disc", "center_xz_m": [0.0, 0.0], "radius_m": 3.2, "elevation_m": 0.0},
    "atmosphere": {"lighting_profile": "studio_key", "background_hex": "#121822", "fog_color_hex": "#121822", "fog_density": 0.003},
    "props": [],
    "screens": [],
    "default_mode": "default",
    "modes": {"default": {"label": "默认布局", "hide_props": [], "prop_transforms": {}}},
}

_MJS_SHELL_TPL = """// StageHost SDK v1 自包含外观代理壳（主几何由同包 1.0m 真米制 stage.glb 承载）
export const STAGE_META = {
  id: '__STAGE_ID__',
  title: '__TITLE__',
  engine: 'vmd_stage_module_v1',
  topology: '__TOPOLOGY__',
  deck_radius_m: __DECK_R__,
  default_theme: '__DEF_THEME__',
};

export function createStage(kit, opts = {}) {
  const { THREE } = kit;
  const themes = __THEMES_JSON__;
  let curTheme = themes.includes(opts.theme) ? opts.theme : STAGE_META.default_theme;
  const group = new THREE.Group();
  const r = Math.max(6.5, STAGE_META.deck_radius_m * 2.2);
  const geo = new THREE.CylinderGeometry(r, r, 0.08, 48);
  const mat = new THREE.MeshBasicMaterial({ color: 0x243038 });
  const floor = new THREE.Mesh(geo, mat);
  floor.name = 'FoundryProxyFloor';
  floor.position.y = __ELEV_M__ - 0.04;
  group.add(floor);
  return {
    group,
    update() {},
    setTheme(th) { if (!themes.includes(th)) return false; curTheme = th; mat.color.setHex(curTheme ? 0x243038 : 0x1b242c); return true; },
    dispose() { geo.dispose(); mat.dispose(); },
  };
}

const GLSL_COMMON = '';
void GLSL_COMMON;
"""

_INIT_GLB_PY_TPL = """#!/usr/bin/env python3
\"\"\"1.0m 真米制舞台生成器（由 stage-foundry init 自动生成，可自由增删 PROP_*/MOUNT_*/SCREEN_*）。\"\"\"
from __future__ import annotations
import argparse
import math
from pathlib import Path
from stage_foundry.glb_builder_core import GlbSceneBuilder, make_cyl_part

LAYOUT_SPEC = __SPEC_JSON__


def build_stage_glb(out_path: Path) -> dict:
    b = GlbSceneBuilder(generator="stage_foundry.init_scaffold.v0.2")
    m_floor = b.add_material("FloorMat", (0.24, 0.28, 0.32, 1.0), roughness=0.68)
    m_prop = b.add_material("PropWood", (0.36, 0.24, 0.18, 1.0), roughness=0.52)
    fz = LAYOUT_SPEC["floor_zone"]
    cx, cz = float(fz["center_xz_m"][0]), float(fz["center_xz_m"][1])
    elev = float(fz.get("elevation_m", 0.0))
    if fz["shape"] == "disc":
        r = float(fz["radius_m"])
        fm = b.add_cylinder_mesh("MainFloor", r, r, 0.08, m_floor, radial_segs=48, center_offset=(0.0, -0.04, 0.0))
    else:
        w, d = float(fz["size_xz_m"][0]), float(fz["size_xz_m"][1])
        fm = b.add_box_mesh("MainFloor", (w, 0.08, d), m_floor, center_offset=(0.0, -0.04, 0.0))
    b.add_node("Floor_Main", translation=(cx, elev, cz), mesh_idx=fm)

    for p in LAYOUT_SPEC.get("props", []):
        piv = tuple(float(x) for x in p["pivot_m"])
        mnt = p.get("mount")
        if mnt:
            sh = max(0.06, float(mnt["seat_height_m"]) - piv[1])
            parts = [make_cyl_part(0.24, 0.24, min(0.06, sh), (0.0, sh - min(0.03, sh * 0.5), 0.0), m_prop)]
            if sh > 0.20:
                parts.append(make_cyl_part(0.05, 0.07, sh - 0.06, (0.0, (sh - 0.06) * 0.5, 0.0), m_prop))
            pm = b.merge_meshes_into_single(p["node_name"] + "_Mesh", parts)
            fx, _, fzv = (float(x) for x in mnt.get("forward_vec", [0.0, 0.0, 1.0]))
            p_idx = b.add_node(p["node_name"], translation=piv, rot_y_deg=math.degrees(math.atan2(fx, fzv)), mesh_idx=pm)
            b.add_node(mnt["mount_id"], translation=(0.0, sh, 0.0), parent_idx=p_idx)
        else:
            pm = b.add_box_mesh(p["node_name"] + "_Mesh", (0.7, 0.56, 0.5), m_prop, center_offset=(0.0, 0.28, 0.0))
            b.add_node(p["node_name"], translation=piv, mesh_idx=pm)
    return b.write_glb(out_path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    build_stage_glb(ap.parse_args().out.resolve())
"""


# ==============================================================================
# §1 公开主干编排函数
# ==============================================================================

def build_scene_card(
    root_dir: Path,
    stage_id: str,
    *,
    archetype_id: str | None = None,
    auto_build_glb: bool = False,
    write: bool = True,
) -> dict[str, Any]:
    """打包期静态拍平原型 + 扫描 .glb 实测几何 + 无损保留手写 modes{}/ergo_profile -> 封板写出 scene_card.json。"""
    repo_root = root_dir.resolve()
    bundle_dir = (repo_root / "bundles" / stage_id).resolve()
    if not bundle_dir.is_relative_to((repo_root / "bundles").resolve()) or not bundle_dir.is_dir():
        raise FileNotFoundError(f"未找到舞台目录: {bundle_dir}")

    card_path = bundle_dir / "scene_card.json"
    existing: dict[str, Any] = {}
    if card_path.is_file():
        existing = strict_json_loads(card_path.read_text(encoding="utf-8"), label=f"{stage_id}/scene_card.json")

    eff_arch = str(archetype_id or existing.get("archetype") or "custom_freeform")
    arch_file = repo_root / "archetypes" / f"{eff_arch}.json"
    if archetype_id is not None or arch_file.is_file():
        base_tpl = resolve_archetype(eff_arch, repo_root)
    else:
        base_tpl = copy.deepcopy(FREEFORM_BASE)
        base_tpl["archetype_id"] = eff_arch

    entry_glb = str(existing.get("entry_glb") or "stage.glb")
    glb_path = ensure_bundle_glb(bundle_dir, entry_glb, auto_build_glb=auto_build_glb)
    glb_info = inspect_glb_hierarchy(glb_path)

    prev_props = {p["node_name"]: p for p in (existing.get("props") or []) if isinstance(p, dict) and "node_name" in p}
    arch_props = {p["node_name"]: p for p in (base_tpl.get("props") or []) if isinstance(p, dict) and "node_name" in p}
    merged_props: list[dict[str, Any]] = []
    for gp in glb_info["props"]:
        nm = gp["node_name"]
        meta_p = prev_props.get(nm) or arch_props.get(nm) or {}
        item: dict[str, Any] = {"node_name": nm, "role": str(meta_p.get("role") or "prop"), "pivot_m": gp["pivot_m"]}
        if gp["aabb_min_m"] is not None:
            item["aabb_min_m"] = gp["aabb_min_m"]
            item["aabb_max_m"] = gp["aabb_max_m"]
        if meta_p.get("occluding_props"):
            item["occluding_props"] = list(meta_p["occluding_props"])
        if gp["mount"] is not None:
            prev_m = (meta_p.get("mount") if isinstance(meta_p.get("mount"), dict) else {}) or {}
            item["mount"] = {
                "mount_id": gp["mount"]["mount_id"],
                "kind": str(prev_m.get("kind") or "chair"),
                "ergo_profile": copy.deepcopy(prev_m.get("ergo_profile", "standard_chair")),
                "seat_pos_m": gp["mount"]["seat_pos_m"],
                "seat_height_m": gp["mount"]["seat_height_m"],
                "forward_vec": gp["mount"]["forward_vec"],
            }
        merged_props.append(item)

    themes = list(existing.get("themes") or ["default_look"])
    def_theme = str(existing.get("default_theme") or themes[0])
    fz = copy.deepcopy(existing.get("floor_zone") or base_tpl["floor_zone"])
    deck_r = float(
        existing.get("deck_radius_m")
        or base_tpl.get("deck_radius_m")
        or (fz.get("radius_m") if fz["shape"] == "disc" else min(fz["size_xz_m"]) * 0.5)
    )
    has_user_modes = isinstance(existing.get("modes"), dict) and bool(existing["modes"])
    raw_modes = copy.deepcopy(existing["modes"]) if has_user_modes else copy.deepcopy(base_tpl["modes"])
    declared_names = {p["node_name"] for p in merged_props}
    if not has_user_modes:
        for mv in raw_modes.values():
            mv["hide_props"] = [x for x in mv.get("hide_props", []) if x in declared_names]
            mv["prop_transforms"] = {k: v for k, v in mv.get("prop_transforms", {}).items() if k in declared_names}
    def_mode = str(
        existing.get("default_mode")
        if existing.get("default_mode") in raw_modes
        else (base_tpl.get("default_mode") if base_tpl.get("default_mode") in raw_modes else next(iter(raw_modes)))
    )

    screens = copy.deepcopy(existing["screens"]) if "screens" in existing else copy.deepcopy(base_tpl.get("screens", []))
    if not screens and glb_info["screens"]:
        for sc in glb_info["screens"]:
            screens.append({
                "screen_id": sc["screen_id"],
                "kind": "flat_rect",
                "width_m": 3.2,
                "height_m": 1.8,
                "center_pos_m": sc["center_pos_m"],
                "rot_y_deg": sc["rot_y_deg"],
            })

    scene_track = str(existing.get("scene_track") or base_tpl.get("scene_track") or "procedural_mutable")
    if scene_track not in ALLOWED_SCENE_TRACKS:
        raise ValueError(f"{stage_id}: scene_track={scene_track!r} 不在 {sorted(ALLOWED_SCENE_TRACKS)}")
    card: dict[str, Any] = {
        "schema_version": SCENE_CARD_SCHEMA,
        "stage_id": stage_id,
        "scene_track": scene_track,
        "title": str(existing.get("title") or base_tpl.get("title") or stage_id),
        "archetype": eff_arch,
        "unit_scale_m": 1.0,
        "seasons": list(existing.get("seasons") or base_tpl.get("seasons") or ["any"]),
        "supports_timelapse": bool(existing.get("supports_timelapse", False)),
        "mood_tags": list(existing.get("mood_tags") or base_tpl.get("mood_tags") or ["glb_stage"]),
        "luma_band": str(existing.get("luma_band") or base_tpl.get("luma_band") or "mid"),
        "anchors": list(existing.get("anchors") or base_tpl.get("anchors") or ["center_deck"]),
        "topology": str(existing.get("topology") or base_tpl.get("topology") or "arena_360"),
        "deck_radius_m": deck_r,
        "recommended_aspects": list(existing.get("recommended_aspects") or base_tpl.get("recommended_aspects") or ["16:9", "9:16"]),
        "themes": themes,
        "default_theme": def_theme,
        "entry_mjs": str(existing.get("entry_mjs") or "stage.mjs"),
        "entry_glb": entry_glb,
        "glb_sha256": glb_info["glb_sha256"],
        "glb_triangles": glb_info["total_triangles"],
        "source": str(existing.get("source") or f"stage_foundry/bundles/{stage_id}/{entry_glb}"),
        "spatial_envelope": copy.deepcopy(existing.get("spatial_envelope") or base_tpl["spatial_envelope"]),
        "floor_zone": fz,
        "atmosphere": copy.deepcopy(existing.get("atmosphere") or base_tpl["atmosphere"]),
        "props": merged_props,
        "screens": screens,
        "default_mode": def_mode,
        "modes": raw_modes,
    }

    if not (bundle_dir / card["entry_mjs"]).is_file():
        _write_mjs_shell(bundle_dir / card["entry_mjs"], card)

    validate_scene_card(card, bundle_dir, repo_root=repo_root)
    raw_bytes = (json.dumps(card, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if len(raw_bytes) > MAX_CARD_BYTES:
        raise ValueError(f"{stage_id}: scene_card.json ({len(raw_bytes)} B) 超出 64KB 预算")
    if write:
        _atomic_write(card_path, raw_bytes)
    return card


def init_stage_bundle(
    root_dir: Path,
    stage_id: str,
    *,
    archetype_id: str | None = None,
    title: str | None = None,
) -> dict[str, Any]:
    """一键开荒新 3D 舞台包（支持 --archetype 套用开放原型，或不传参数自由开荒）。"""
    if not STAGE_ID_RE.match(stage_id):
        raise ValueError(f"非法 stage_id={stage_id!r}，须匹配 {STAGE_ID_RE.pattern}")
    repo_root = root_dir.resolve()
    bundles_root = (repo_root / "bundles").resolve()
    bundles_root.mkdir(parents=True, exist_ok=True)
    bundle_dir = (bundles_root / stage_id).resolve()
    if not bundle_dir.is_relative_to(bundles_root):
        raise ValueError(f"舞台目录越界: {bundle_dir}")
    if bundle_dir.exists():
        raise FileExistsError(f"舞台包 {stage_id!r} 已存在: {bundle_dir}")

    tpl = resolve_archetype(archetype_id, repo_root) if archetype_id else copy.deepcopy(FREEFORM_BASE)
    eff_title = title or f"{stage_id} ({tpl.get('title', 'Custom Stage')})"
    bundle_dir.mkdir(parents=True, exist_ok=False)

    layout_spec = {"floor_zone": tpl["floor_zone"], "props": tpl.get("props", [])}
    (bundle_dir / "build_stage_glb.py").write_text(_INIT_GLB_PY_TPL.replace("__SPEC_JSON__", repr(layout_spec)), encoding="utf-8")

    fz = tpl["floor_zone"]
    deck_r = float(tpl.get("deck_radius_m") or (fz.get("radius_m") if fz["shape"] == "disc" else min(fz["size_xz_m"]) * 0.5))
    seed_card = {
        "schema_version": SCENE_CARD_SCHEMA,
        "stage_id": stage_id,
        "title": eff_title,
        "archetype": archetype_id or "custom_freeform",
        "themes": ["default_look"],
        "default_theme": "default_look",
        "topology": tpl.get("topology", "arena_360"),
        "deck_radius_m": deck_r,
        "floor_zone": fz,
    }
    _write_mjs_shell(bundle_dir / "stage.mjs", seed_card)
    (bundle_dir / "scene_card.json").write_text(json.dumps(seed_card, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    card = build_scene_card(repo_root, stage_id, archetype_id=archetype_id, auto_build_glb=True, write=True)
    return {"ok": True, "stage_id": stage_id, "bundle_dir": bundle_dir.relative_to(repo_root).as_posix(), "archetype": card["archetype"]}


# ==============================================================================
# §2 底层纯函数算子
# ==============================================================================

def _write_mjs_shell(mjs_path: Path, card: dict[str, Any]) -> None:
    elev = float((card.get("floor_zone") or {}).get("elevation_m", 0.0))
    txt = (
        _MJS_SHELL_TPL.replace("__STAGE_ID__", card["stage_id"])
        .replace("__TITLE__", card["title"].replace("'", ""))
        .replace("__TOPOLOGY__", card["topology"])
        .replace("__DECK_R__", f"{float(card['deck_radius_m']):.3f}")
        .replace("__DEF_THEME__", card["default_theme"])
        .replace("__THEMES_JSON__", json.dumps(card["themes"]))
        .replace("__ELEV_M__", f"{elev:.4f}")
    )
    mjs_path.write_text(txt, encoding="utf-8")


def _atomic_write(target: Path, data: bytes) -> None:
    tmp = target.with_suffix(f".tmp.{os.getpid()}")
    try:
        with open(tmp, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, target)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
