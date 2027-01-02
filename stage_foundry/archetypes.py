"""开放式场景原型注册表（Open Archetype Registry）、extends 继承拍平与 save-archetype 反向沉淀核。

器官定位：仅在造景期（init / build-card / save-archetype）读取 <repo_root>/archetypes/*.json 并静态拍平；
索引期（indexer.py）与下游主仓物理隔离、绝不回读本注册表。

流水线索引：
  §0 受控规则表：原型 Schema、extends 深度上限（<=4）、体积上限（<=32KB）与可导出原语键表
  §1 公开主干编排：list_archetypes / resolve_archetype / save_archetype
  §2 底层纯函数算子：modes 顶层键替换合并与空间子字典递归合并
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import re
from typing import Any

from .primitives import (
    BUILTIN_ERGO_PROFILES,
    is_finite_num,
    resolve_ergo_band,
    strict_json_loads,
    validate_physical_primitives,
)

# ==============================================================================
# §0 受控规则表
# ==============================================================================

ARCHETYPE_SCHEMA = "vmd_stage_archetype.v1"
MAX_EXTENDS_DEPTH = 4
MAX_ARCHETYPE_BYTES = 32768
ARCHETYPE_ID_RE = re.compile(r"^[a-z_][a-z0-9_]{1,63}$")

ARCHETYPE_EXPORT_KEYS: tuple[str, ...] = (
    "unit_scale_m",
    "topology",
    "deck_radius_m",
    "luma_band",
    "seasons",
    "mood_tags",
    "anchors",
    "recommended_aspects",
    "spatial_envelope",
    "floor_zone",
    "atmosphere",
    "props",
    "screens",
    "default_mode",
    "modes",
)

__all__ = [
    "ARCHETYPE_ID_RE",
    "ARCHETYPE_SCHEMA",
    "BUILTIN_ERGO_PROFILES",
    "MAX_ARCHETYPE_BYTES",
    "MAX_EXTENDS_DEPTH",
    "is_finite_num",
    "list_archetypes",
    "resolve_archetype",
    "resolve_ergo_band",
    "save_archetype",
    "strict_json_loads",
    "validate_physical_primitives",
]


# ==============================================================================
# §1 公开主干编排函数
# ==============================================================================

def list_archetypes(root_dir: Path, *, include_abstract: bool = False) -> list[dict[str, Any]]:
    """扫描 <repo_root>/archetypes/*.json 返回当前已注册的全部场景原型摘要（零代码枚举限制）。"""
    arch_dir = root_dir.resolve() / "archetypes"
    if not arch_dir.is_dir():
        return []
    items: list[dict[str, Any]] = []
    for p in sorted(arch_dir.glob("*.json"), key=lambda x: x.name):
        if p.stat().st_size > MAX_ARCHETYPE_BYTES:
            raise ValueError(f"{p.name}: 原型文件超出 32KB 上限 ({p.stat().st_size} B)")
        raw = strict_json_loads(p.read_text(encoding="utf-8"), label=p.name)
        if not isinstance(raw, dict) or raw.get("schema_version") != ARCHETYPE_SCHEMA:
            raise ValueError(f"{p.name}: schema_version 须为 {ARCHETYPE_SCHEMA!r}")
        aid = raw.get("archetype_id")
        if aid != p.stem or not isinstance(aid, str) or not ARCHETYPE_ID_RE.match(aid):
            raise ValueError(f"{p.name}: archetype_id={aid!r} 须与文件名一致且匹配 {ARCHETYPE_ID_RE.pattern}")
        is_abs = bool(raw.get("abstract", False))
        if is_abs and not include_abstract:
            continue
        items.append({
            "archetype_id": aid,
            "title": str(raw.get("title") or aid),
            "extends": raw.get("extends"),
            "abstract": is_abs,
            "path": p.relative_to(root_dir.resolve()).as_posix(),
        })
    return items


def resolve_archetype(archetype_id: str, root_dir: Path) -> dict[str, Any]:
    """Step 1 沿 extends 回溯（深度<=4 + 环路阻断） -> Step 2 自底向上拍平 -> Step 3 校验原语引用完整性。"""
    if not isinstance(archetype_id, str) or not ARCHETYPE_ID_RE.match(archetype_id):
        raise ValueError(f"非法 archetype_id={archetype_id!r}")
    arch_root = (root_dir.resolve() / "archetypes").resolve()
    visited: list[str] = []
    layers: list[dict[str, Any]] = []
    cur_id: str | None = archetype_id

    while cur_id is not None:
        if cur_id in visited:
            cycle_str = " -> ".join([*visited, cur_id])
            raise ValueError(f"ARCHETYPE_INHERITANCE_CYCLE: 检测到原型继承环路 {cycle_str}")
        if len(visited) > MAX_EXTENDS_DEPTH:
            raise ValueError(f"ARCHETYPE_MAX_DEPTH_EXCEEDED: {archetype_id!r} 继承深度超过上限 {MAX_EXTENDS_DEPTH}")
        if not ARCHETYPE_ID_RE.match(cur_id):
            raise ValueError(f"非法父原型 ID {cur_id!r}")
        cand = (arch_root / f"{cur_id}.json").resolve()
        if not cand.is_relative_to(arch_root) or not cand.is_file():
            raise FileNotFoundError(f"ARCHETYPE_PARENT_NOT_FOUND: 未找到场景原型 {cur_id!r} ({cand})")
        if cand.stat().st_size > MAX_ARCHETYPE_BYTES:
            raise ValueError(f"{cand.name}: 原型文件超出 32KB 上限")
        raw = strict_json_loads(cand.read_text(encoding="utf-8"), label=cand.name)
        if not isinstance(raw, dict) or raw.get("schema_version") != ARCHETYPE_SCHEMA:
            raise ValueError(f"{cand.name}: schema_version 须为 {ARCHETYPE_SCHEMA!r}")
        if raw.get("archetype_id") != cur_id:
            raise ValueError(f"{cand.name}: archetype_id={raw.get('archetype_id')!r} 与文件名不一致")
        visited.append(cur_id)
        layers.append(raw)
        parent = raw.get("extends")
        if parent is not None and (not isinstance(parent, str) or not parent.strip()):
            raise ValueError(f"{cand.name}: extends 须为非空字符串或省略")
        cur_id = parent

    flattened: dict[str, Any] = {}
    for layer in reversed(layers):
        flattened = _merge_archetype_layer(flattened, layer)
    flattened.pop("extends", None)
    flattened.pop("abstract", None)
    flattened["archetype_id"] = archetype_id
    flattened["extends_chain"] = list(reversed(visited))
    validate_physical_primitives(flattened, ctx=f"archetype:{archetype_id}", check_prop_refs=True)
    return flattened


def save_archetype(
    root_dir: Path,
    stage_id: str,
    *,
    as_archetype_id: str,
    extends: str | None = None,
    title: str | None = None,
    overwrite: bool = False,
) -> dict[str, Any]:
    """从已调优封板的 bundles/<stage_id>/scene_card.json 反向提炼并原子落盘为可复用新原型。"""
    if not isinstance(as_archetype_id, str) or not ARCHETYPE_ID_RE.match(as_archetype_id):
        raise ValueError(f"目标原型名 {as_archetype_id!r} 非法，须匹配 {ARCHETYPE_ID_RE.pattern}")
    repo_root = root_dir.resolve()
    bundles_root = (repo_root / "bundles").resolve()
    card_path = (bundles_root / stage_id / "scene_card.json").resolve()
    if not card_path.is_relative_to(bundles_root) or not card_path.is_file():
        raise FileNotFoundError(f"未找到源舞台卡带: {card_path}")

    card = strict_json_loads(card_path.read_text(encoding="utf-8"), label=card_path.name)
    validate_physical_primitives(card, ctx=f"save-archetype:{stage_id}", check_prop_refs=True)

    arch_root = (repo_root / "archetypes").resolve()
    arch_root.mkdir(parents=True, exist_ok=True)
    target = (arch_root / f"{as_archetype_id}.json").resolve()
    if not target.is_relative_to(arch_root):
        raise ValueError(f"目标路径越界: {target}")
    if target.exists() and not overwrite:
        raise FileExistsError(f"原型 {as_archetype_id!r} 已存在 ({target})；如需覆盖请显式传入 --overwrite")

    if extends is not None:
        resolve_archetype(extends, repo_root)

    payload: dict[str, Any] = {"schema_version": ARCHETYPE_SCHEMA, "archetype_id": as_archetype_id}
    if extends:
        payload["extends"] = extends
    payload["title"] = title or f"{card.get('title', stage_id)} 提取原型"
    for k in ARCHETYPE_EXPORT_KEYS:
        if k in card:
            payload[k] = copy.deepcopy(card[k])

    serialized = (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if len(serialized) > MAX_ARCHETYPE_BYTES:
        raise ValueError(f"提取原型体积 ({len(serialized)} B) 超出 32KB 上限")

    tmp_path = target.with_suffix(f".json.tmp.{os.getpid()}")
    try:
        with open(tmp_path, "wb") as fh:
            fh.write(serialized)
            fh.flush()
            os.fsync(fh.fileno())
        if not overwrite and target.exists():
            raise FileExistsError(f"原型 {as_archetype_id!r} 已存在")
        os.replace(tmp_path, target)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    resolve_archetype(as_archetype_id, repo_root)
    return {"ok": True, "archetype_id": as_archetype_id, "path": target.relative_to(repo_root).as_posix(), "bytes": len(serialized)}


# ==============================================================================
# §2 底层纯函数算子
# ==============================================================================

def _merge_archetype_layer(base: dict[str, Any], child: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in child.items():
        if k == "modes" and isinstance(v, dict):
            # BALTHASAR-2 锁死：modes 按顶层 mode 键整块替换，防止父级旧 hide_props 幽灵残留
            merged_modes = copy.deepcopy(out.get("modes")) if isinstance(out.get("modes"), dict) else {}
            for mk, mv in v.items():
                merged_modes[mk] = copy.deepcopy(mv)
            out["modes"] = merged_modes
        elif k in ("spatial_envelope", "floor_zone", "atmosphere") and isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge_dict(out[k], v)
            if k == "floor_zone":
                if out[k].get("shape") == "disc":
                    out[k].pop("size_xz_m", None)
                elif out[k].get("shape") == "rect":
                    out[k].pop("radius_m", None)
        else:
            out[k] = copy.deepcopy(v)
    return out


def _deep_merge_dict(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    res = copy.deepcopy(a)
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(res.get(k), dict):
            res[k] = _deep_merge_dict(res[k], v)
        else:
            res[k] = copy.deepcopy(v)
    return res
