"""stage_foundry v0.2 — 100% 独立运行的 3D 舞台资产工坊、开放原型注册表与自包含场景包检索库。"""
from __future__ import annotations

from .anchored_pano import (
    build_anchored_panos,
    extract_ridge_y,
    measure_ridge_alignment,
)
from .archetypes import (
    ARCHETYPE_SCHEMA,
    list_archetypes,
    resolve_archetype,
    save_archetype,
)
from .card_builder import build_scene_card, init_stage_bundle
from .glb_inspector import ensure_bundle_glb, inspect_glb_hierarchy
from .indexer import (
    SCENE_CARD_SCHEMA,
    SCENE_INDEX_SCHEMA,
    audit_bundle_self_contained,
    build_scene_index,
    load_scene_index,
    validate_scene_card,
)
from .pano_tools import (
    BUNDLE_PANO_SPECS,
    NATURE_PRESETS,
    build_bundle_panoramas,
    build_nature_panoramas,
)
from .preview_server import create_preview_server, run_preview_server
from .primitives import (
    BUILTIN_ERGO_PROFILES,
    is_finite_num,
    resolve_ergo_band,
    strict_json_loads,
    validate_glb_header,
    validate_physical_primitives,
)

__version__ = "0.2.0"

__all__ = [
    "ARCHETYPE_SCHEMA",
    "BUILTIN_ERGO_PROFILES",
    "BUNDLE_PANO_SPECS",
    "NATURE_PRESETS",
    "SCENE_CARD_SCHEMA",
    "SCENE_INDEX_SCHEMA",
    "__version__",
    "audit_bundle_self_contained",
    "build_anchored_panos",
    "build_bundle_panoramas",
    "build_nature_panoramas",
    "build_scene_card",
    "build_scene_index",
    "create_preview_server",
    "ensure_bundle_glb",
    "extract_ridge_y",
    "init_stage_bundle",
    "inspect_glb_hierarchy",
    "is_finite_num",
    "list_archetypes",
    "load_scene_index",
    "measure_ridge_alignment",
    "resolve_archetype",
    "resolve_ergo_band",
    "run_preview_server",
    "save_archetype",
    "strict_json_loads",
    "validate_glb_header",
    "validate_physical_primitives",
    "validate_scene_card",
]
