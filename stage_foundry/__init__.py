"""stage_foundry — 独立 3D 舞台资产工坊与场景库。"""
from __future__ import annotations

from .indexer import (
    SCENE_CARD_SCHEMA,
    SCENE_INDEX_SCHEMA,
    build_scene_index,
    load_scene_index,
    validate_scene_card,
)
from .pano_tools import (
    NATURE_PRESETS,
    build_anchored_panos,
    build_nature_panoramas,
    extract_ridge_y,
    measure_ridge_alignment,
)

__all__ = [
    "NATURE_PRESETS",
    "SCENE_CARD_SCHEMA",
    "SCENE_INDEX_SCHEMA",
    "build_anchored_panos",
    "build_nature_panoramas",
    "build_scene_index",
    "extract_ridge_y",
    "load_scene_index",
    "measure_ridge_alignment",
    "validate_scene_card",
]
