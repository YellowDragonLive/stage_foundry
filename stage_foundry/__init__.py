"""stage_foundry — 100% 独立运行的 3D 舞台资产工坊与自包含场景包检索库。"""
from __future__ import annotations

from .anchored_pano import (
    build_anchored_panos,
    extract_ridge_y,
    measure_ridge_alignment,
)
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

__all__ = [
    "BUNDLE_PANO_SPECS",
    "NATURE_PRESETS",
    "SCENE_CARD_SCHEMA",
    "SCENE_INDEX_SCHEMA",
    "audit_bundle_self_contained",
    "build_anchored_panos",
    "build_bundle_panoramas",
    "build_nature_panoramas",
    "build_scene_index",
    "create_preview_server",
    "extract_ridge_y",
    "load_scene_index",
    "measure_ridge_alignment",
    "run_preview_server",
    "validate_scene_card",
]
