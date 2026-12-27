"""自包含舞台包（Stage Bundle）场景卡校验与确定性全库索引生成器。

流水线索引：
  §0 受控规则表：vmd_scene_card.v1 必填字段、合法枚举与路径泄漏黑名单
  §1 公开主干编排函数：validate_scene_card() / build_scene_index() / load_scene_index()
  §2 底层纯函数算子：字段类型校验与 entry_mjs 自包含路径泄漏安检
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

# ==============================================================================
# §0 受控规则表（扩展 scene_card 契约只改本节）
# ==============================================================================

SCENE_CARD_SCHEMA = "vmd_scene_card.v1"
SCENE_INDEX_SCHEMA = "vmd_scene_index.v1"

REQUIRED_CARD_KEYS: tuple[str, ...] = (
    "schema_version",
    "stage_id",
    "title",
    "archetype",
    "seasons",
    "supports_timelapse",
    "mood_tags",
    "luma_band",
    "anchors",
    "topology",
    "deck_radius_m",
    "recommended_aspects",
    "themes",
    "default_theme",
    "entry_mjs",
    "source",
)

ALLOWED_SEASONS = frozenset({"spring", "summer", "autumn", "winter", "any"})
ALLOWED_LUMA_BANDS = frozenset({"dark", "mid", "mid-bright", "bright"})
PARENT_TRAVERSAL_RE = re.compile(r"(?:^|[\"'`(,/\\])\.\.[/\\]")


# ==============================================================================
# §1 公开主干编排函数
# ==============================================================================

def validate_scene_card(card: dict[str, Any], bundle_dir: Path, *, repo_root: Path | None = None) -> dict[str, Any]:
    """Step 1 校验必填键与类型 -> Step 2 校验枚举与主题引用 -> Step 3 校验 entry_mjs 存在且零 ../textures/ 泄漏。"""
    if not isinstance(card, dict):
        raise ValueError(f"{bundle_dir.name}: scene_card.json 必须是 JSON 对象")

    missing = [k for k in REQUIRED_CARD_KEYS if k not in card]
    if missing:
        raise ValueError(f"{bundle_dir.name}: scene_card.json 缺少必填键: {missing}")

    if card["schema_version"] != SCENE_CARD_SCHEMA:
        raise ValueError(f"{bundle_dir.name}: schema_version 须为 {SCENE_CARD_SCHEMA!r}，实际为 {card['schema_version']!r}")

    for key in ("stage_id", "title", "archetype", "luma_band", "topology", "default_theme", "entry_mjs", "source"):
        val = card[key]
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"{bundle_dir.name}: 字段 {key!r} 必须为非空字符串")

    if card["stage_id"] != bundle_dir.name:
        raise ValueError(f"{bundle_dir.name}: stage_id={card['stage_id']!r} 与目录名不一致")

    if not isinstance(card["supports_timelapse"], bool):
        raise ValueError(f"{bundle_dir.name}: supports_timelapse 必须为布尔值")

    radius = card["deck_radius_m"]
    if isinstance(radius, bool) or not isinstance(radius, (int, float)) or not math.isfinite(float(radius)) or float(radius) <= 0.0:
        raise ValueError(f"{bundle_dir.name}: deck_radius_m 必须为正数，实际为 {radius!r}")

    if card["luma_band"] not in ALLOWED_LUMA_BANDS:
        raise ValueError(f"{bundle_dir.name}: luma_band={card['luma_band']!r} 不在允许集合 {sorted(ALLOWED_LUMA_BANDS)}")

    seasons = _check_string_list(card["seasons"], "seasons", bundle_dir.name)
    bad_seasons = [s for s in seasons if s not in ALLOWED_SEASONS]
    if bad_seasons:
        raise ValueError(f"{bundle_dir.name}: 非法季节值 {bad_seasons}，可选 {sorted(ALLOWED_SEASONS)}")

    _check_string_list(card["mood_tags"], "mood_tags", bundle_dir.name)
    _check_string_list(card["anchors"], "anchors", bundle_dir.name)
    _check_string_list(card["recommended_aspects"], "recommended_aspects", bundle_dir.name)
    themes = _check_string_list(card["themes"], "themes", bundle_dir.name)
    if card["default_theme"] not in themes:
        raise ValueError(f"{bundle_dir.name}: default_theme={card['default_theme']!r} 不在 themes={themes} 中")

    _check_entry_mjs(bundle_dir, card["entry_mjs"])

    normalized = dict(card)
    if repo_root is not None:
        normalized["bundle_path"] = bundle_dir.resolve().relative_to(repo_root.resolve()).as_posix()
    else:
        normalized["bundle_path"] = f"bundles/{bundle_dir.name}"
    return normalized


def build_scene_index(root_dir: Path, *, write: bool = True) -> dict[str, Any]:
    """Step 1 扫描 bundles/*/scene_card.json -> Step 2 逐包校验去重 -> Step 3 确定性写出 scene_index.json。"""
    root = root_dir.resolve()
    bundles_dir = root / "bundles"
    if not bundles_dir.is_dir():
        raise FileNotFoundError(f"未找到 bundles 目录: {bundles_dir}")

    card_files: list[Path] = []
    for sub in sorted((p for p in bundles_dir.iterdir() if p.is_dir()), key=lambda p: p.name):
        card_path = sub / "scene_card.json"
        if card_path.is_file():
            card_files.append(card_path)
        elif any(sub.glob("*.mjs")):
            raise ValueError(f"{sub.name}: bundles 子目录含 .mjs 舞台模块但缺少 scene_card.json")

    seen_ids: set[str] = set()
    cards: list[dict[str, Any]] = []
    for cf in card_files:
        raw = json.loads(cf.read_text(encoding="utf-8"))
        validated = validate_scene_card(raw, cf.parent, repo_root=root)
        sid = validated["stage_id"]
        if sid in seen_ids:
            raise ValueError(f"重复 stage_id: {sid!r}")
        seen_ids.add(sid)
        cards.append(validated)

    cards.sort(key=lambda c: c["stage_id"])
    payload: dict[str, Any] = {
        "schema_version": SCENE_INDEX_SCHEMA,
        "bundle_count": len(cards),
        "cards": cards,
    }
    if write:
        index_path = root / "scene_index.json"
        index_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def load_scene_index(root_dir: Path) -> dict[str, Any]:
    """读取已生成的 scene_index.json；若缺失则实时在内存中扫描构建。"""
    index_path = root_dir.resolve() / "scene_index.json"
    if index_path.is_file():
        return json.loads(index_path.read_text(encoding="utf-8"))
    return build_scene_index(root_dir, write=False)


# ==============================================================================
# §2 底层纯函数算子
# ==============================================================================

def _check_string_list(value: Any, field: str, bundle_name: str) -> list[str]:
    if not isinstance(value, list) or not value or not all(isinstance(x, str) and x.strip() for x in value):
        raise ValueError(f"{bundle_name}: 字段 {field!r} 必须为非空字符串列表")
    return list(value)


def _check_entry_mjs(bundle_dir: Path, entry_mjs: str) -> None:
    bundle_root = bundle_dir.resolve()
    entry_path = (bundle_dir / entry_mjs).resolve()
    if not entry_path.is_relative_to(bundle_root):
        raise ValueError(f"{bundle_dir.name}: entry_mjs 越界: {entry_mjs!r}")
    if not entry_path.is_file():
        raise FileNotFoundError(f"{bundle_dir.name}: entry_mjs 文件不存在: {entry_path}")
    src_text = entry_path.read_text(encoding="utf-8")
    leak = PARENT_TRAVERSAL_RE.search(src_text)
    if leak is not None:
        raise ValueError(f"{bundle_dir.name}: {entry_mjs} 存在相对父级目录越界引用 ({leak.group(0)!r})，须保持自包含")
