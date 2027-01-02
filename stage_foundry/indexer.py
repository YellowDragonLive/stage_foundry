"""自包含舞台包（Stage Bundle）场景卡校验、L1 沙盒静态安检与确定性全库索引生成器。

流水线索引：
  §0 受控规则表：vmd_scene_card.v1 必填字段、合法枚举、路径泄漏与非确定性 API 黑名单
  §1 公开主干编排：validate_scene_card() / audit_bundle_self_contained() / build_scene_index() / load_scene_index()
  §2 底层纯函数算子：字段去重校验、JS 注释剥离、STAGE_META 交叉一致性与 ./textures/ 沙盒检查
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import re
from typing import Any

from .primitives import (
    ALLOWED_SCENE_TRACKS,
    is_finite_num,
    strict_json_loads,
    validate_glb_header,
    validate_physical_primitives,
)

# §0 受控规则表（索引期只读封板 scene_card.json，绝不回读 <repo_root>/archetypes/）

SCENE_CARD_SCHEMA = "vmd_scene_card.v1"
SCENE_INDEX_SCHEMA = "vmd_scene_index.v1"
STAGE_ENGINE_SCHEMA = "vmd_stage_module_v1"
MAX_CARD_BYTES = 65536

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

PHYSICAL_PRIMITIVE_KEYS = frozenset({"entry_glb", "unit_scale_m", "spatial_envelope", "floor_zone", "props", "screens", "modes"})
ALLOWED_SEASONS = frozenset({"spring", "summer", "autumn", "winter", "any"})
ALLOWED_LUMA_BANDS = frozenset({"dark", "mid", "mid-bright", "bright"})

PARENT_TRAVERSAL_RE = re.compile(r"(?:^|[\"'`(,/\\])\.\.[/\\]")
ABS_DRIVE_OR_SCHEME_RE = re.compile(r"""(?:['"`])(?:[A-Za-z]:[/\\]|file://|https?://)""")
ESM_EXTERNAL_IMPORT_RE = re.compile(r"""(?:^|\n)\s*import\s+(?:[^'"`\n]+from\s+)?['"`]([^'"`]+)['"`]""")
NEW_URL_ARG_RE = re.compile(r"""new\s+URL\(\s*(['"`])([^'"`]+)\1""")

FORBIDDEN_SANDBOX_APIS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Math.random()", re.compile(r"\bMath\.random\s*\(")),
    ("Date.now()", re.compile(r"\bDate\.now\s*\(")),
    ("performance.now()", re.compile(r"\bperformance\.now\s*\(")),
    ("fetch()", re.compile(r"\bfetch\s*\(")),
    ("XMLHttpRequest", re.compile(r"\bXMLHttpRequest\b")),
    ("WebSocket", re.compile(r"\bWebSocket\b")),
    ("eval()", re.compile(r"\beval\s*\(")),
    ("new Function()", re.compile(r"\bnew\s+Function\s*\(")),
)


# ==============================================================================
# §1 公开主干编排函数
# ==============================================================================

def validate_scene_card(card: dict[str, Any], bundle_dir: Path, *, repo_root: Path | None = None) -> dict[str, Any]:
    """Step 1 校验必填键与类型 -> Step 2 校验开放物理原语（若含 GLB/原语） -> Step 3 校验 entry_mjs 自包含。"""
    if not isinstance(card, dict):
        raise ValueError(f"{bundle_dir.name}: scene_card.json 必须是 JSON 对象")

    missing = [k for k in REQUIRED_CARD_KEYS if k not in card]
    if missing:
        raise ValueError(f"{bundle_dir.name}: scene_card.json 缺少必填键: {missing}")

    if card["schema_version"] != SCENE_CARD_SCHEMA:
        raise ValueError(f"{bundle_dir.name}: schema_version 须为 {SCENE_CARD_SCHEMA!r}，实际为 {card['schema_version']!r}")
    if "extends" in card:
        raise ValueError(f"{bundle_dir.name}: scene_card.json 必须在打包期静态拍平，禁止残留未展开的 extends 字段")

    for key in ("stage_id", "title", "archetype", "luma_band", "topology", "default_theme", "entry_mjs", "source"):
        val = card[key]
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"{bundle_dir.name}: 字段 {key!r} 必须为非空字符串")

    if card["stage_id"] != bundle_dir.name:
        raise ValueError(f"{bundle_dir.name}: stage_id={card['stage_id']!r} 与目录名不一致")
    if not isinstance(card["supports_timelapse"], bool):
        raise ValueError(f"{bundle_dir.name}: supports_timelapse 必须为布尔值")

    radius = card["deck_radius_m"]
    if not is_finite_num(radius) or float(radius) <= 0.0:
        raise ValueError(f"{bundle_dir.name}: deck_radius_m 必须为正数，实际为 {radius!r}")
    if card["luma_band"] not in ALLOWED_LUMA_BANDS:
        raise ValueError(f"{bundle_dir.name}: luma_band={card['luma_band']!r} 不在允许集合 {sorted(ALLOWED_LUMA_BANDS)}")
    if "scene_track" in card and (not isinstance(card["scene_track"], str) or card["scene_track"] not in ALLOWED_SCENE_TRACKS):
        raise ValueError(f"{bundle_dir.name}: scene_track={card['scene_track']!r} 不在 {sorted(ALLOWED_SCENE_TRACKS)}")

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

    if PHYSICAL_PRIMITIVE_KEYS & set(card.keys()):
        _check_entry_glb_and_primitives(bundle_dir, card)

    _check_entry_mjs(bundle_dir, card["entry_mjs"], card=card)

    normalized = dict(card)
    if repo_root is not None:
        normalized["bundle_path"] = bundle_dir.resolve().relative_to(repo_root.resolve()).as_posix()
    else:
        normalized["bundle_path"] = f"bundles/{bundle_dir.name}"
    return normalized


def audit_bundle_self_contained(bundle_dir: Path, *, repo_root: Path | None = None) -> dict[str, Any]:
    """执行纯 Python L1 舞台包深度静态安检（零 Node/外部仓依赖）：契约 + 沙盒禁令 + 首屏倒金字塔 + 顶层零预载。"""
    b_dir = bundle_dir.resolve()
    card_path = b_dir / "scene_card.json"
    if not card_path.is_file():
        raise FileNotFoundError(f"{b_dir.name}: 未找到 scene_card.json: {card_path}")
    if card_path.stat().st_size > MAX_CARD_BYTES:
        raise ValueError(f"{b_dir.name}: scene_card.json 超出 64KB 体积上限")

    raw_card = strict_json_loads(card_path.read_text(encoding="utf-8"), label=f"{b_dir.name}/scene_card.json")
    card = validate_scene_card(raw_card, b_dir, repo_root=repo_root)
    entry_path = (b_dir / card["entry_mjs"]).resolve()
    raw_src = entry_path.read_text(encoding="utf-8")
    code_only = _strip_js_comments(raw_src)

    errors: list[str] = []
    warnings: list[str] = []

    if not re.search(r"\bexport\s+const\s+STAGE_META\s*=", code_only):
        errors.append("缺少 `export const STAGE_META` 导出声明")
    if not re.search(r"\bexport\s+function\s+createStage\s*\(", code_only):
        errors.append("缺少 `export function createStage(kit, opts)` 导出函数")

    meta = _extract_stage_meta_fields(code_only)
    if meta.get("engine") != STAGE_ENGINE_SCHEMA:
        errors.append(f"STAGE_META.engine={meta.get('engine')!r} 须为 {STAGE_ENGINE_SCHEMA!r}")
    if meta.get("id") != card["stage_id"]:
        errors.append(f"STAGE_META.id={meta.get('id')!r} 与 scene_card.stage_id={card['stage_id']!r} 不一致")
    if meta.get("default_theme") != card["default_theme"]:
        errors.append(f"STAGE_META.default_theme={meta.get('default_theme')!r} 与 scene_card.default_theme={card['default_theme']!r} 不一致")
    if "deck_radius_m" not in meta or not math.isclose(float(meta["deck_radius_m"]), float(card["deck_radius_m"]), abs_tol=1e-4):
        errors.append(f"STAGE_META.deck_radius_m={meta.get('deck_radius_m')!r} 与 scene_card.deck_radius_m={card['deck_radius_m']!r} 不一致")
    if meta.get("topology") and meta["topology"] != card["topology"]:
        warnings.append(f"STAGE_META.topology={meta['topology']!r} 与检索卡 scene_card.topology={card['topology']!r} 存在运行时子拓扑映射")

    for label, pat in FORBIDDEN_SANDBOX_APIS:
        if pat.search(code_only):
            errors.append(f"检测到非确定性或越权沙盒调用: {label}")
    if re.search(r"(?:^|\n)\s*_preloadAllPanos\s*\(\s*\)", code_only):
        errors.append("检测到模块 import 顶层 _preloadAllPanos() 副作用调用")

    pos_meta, pos_create, pos_glsl = code_only.find("export const STAGE_META"), code_only.find("export function createStage"), code_only.find("GLSL_COMMON")
    if pos_meta >= 0 and pos_create >= 0 and pos_glsl >= 0 and not (pos_meta < pos_create < pos_glsl):
        warnings.append("未满足 §0 STAGE_META -> §1 createStage -> §2 GLSL_COMMON 首屏倒金字塔顺序")

    urls = [m.group(2) for m in NEW_URL_ARG_RE.finditer(code_only)]
    return {
        "ok": len(errors) == 0,
        "stage_id": card["stage_id"],
        "entry_mjs": card["entry_mjs"],
        "entry_glb": card.get("entry_glb"),
        "lines": len(raw_src.splitlines()),
        "bytes": len(raw_src.encode("utf-8")),
        "texture_url_prefixes": urls,
        "errors": errors,
        "warnings": warnings,
    }


def build_scene_index(root_dir: Path, *, write: bool = True) -> dict[str, Any]:
    """Step 1 扫描 bundles/*/scene_card.json（绝不回读 archetypes/） -> Step 2 逐包校验去重 -> Step 3 写出索引。"""
    root = root_dir.resolve()
    bundles_dir = root / "bundles"
    if not bundles_dir.is_dir():
        raise FileNotFoundError(f"未找到 bundles 目录: {bundles_dir}")

    card_files: list[Path] = []
    for sub in sorted((p for p in bundles_dir.iterdir() if p.is_dir()), key=lambda p: p.name):
        card_path = sub / "scene_card.json"
        if card_path.is_file():
            card_files.append(card_path)
        elif any(sub.glob("*.mjs")) or any(sub.glob("*.glb")):
            raise ValueError(f"{sub.name}: bundles 子目录含舞台资产但缺少 scene_card.json")

    seen_ids: set[str] = set()
    cards: list[dict[str, Any]] = []
    for cf in card_files:
        if cf.stat().st_size > MAX_CARD_BYTES:
            raise ValueError(f"{cf.parent.name}: scene_card.json 超出 64KB 上限")
        raw = strict_json_loads(cf.read_text(encoding="utf-8"), label=f"{cf.parent.name}/scene_card.json")
        validated = validate_scene_card(raw, cf.parent, repo_root=root)
        sid = validated["stage_id"]
        if sid in seen_ids:
            raise ValueError(f"重复 stage_id: {sid!r}")
        seen_ids.add(sid)
        cards.append(validated)

    cards.sort(key=lambda c: c["stage_id"])
    payload: dict[str, Any] = {"schema_version": SCENE_INDEX_SCHEMA, "bundle_count": len(cards), "cards": cards}
    if write:
        (root / "scene_index.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return payload


def load_scene_index(root_dir: Path) -> dict[str, Any]:
    """读取并校验已生成的 scene_index.json；若缺失则实时在内存中扫描构建。"""
    index_path = root_dir.resolve() / "scene_index.json"
    if index_path.is_file():
        payload = strict_json_loads(index_path.read_text(encoding="utf-8"), label="scene_index.json")
        if not isinstance(payload, dict) or payload.get("schema_version") != SCENE_INDEX_SCHEMA:
            raise ValueError(f"scene_index.json schema_version 非法: {payload.get('schema_version')!r}")
        cards = payload.get("cards")
        if not isinstance(cards, list) or payload.get("bundle_count") != len(cards):
            raise ValueError("scene_index.json bundle_count 与 cards 长度不一致")
        return payload
    return build_scene_index(root_dir, write=False)


# ==============================================================================
# §2 底层纯函数算子
# ==============================================================================

def _check_entry_glb_and_primitives(bundle_dir: Path, card: dict[str, Any]) -> None:
    eg = card.get("entry_glb")
    if not isinstance(eg, str) or not eg.strip() or "\\" in eg or eg.startswith("/") or not eg.lower().endswith(".glb"):
        raise ValueError(f"{bundle_dir.name}: entry_glb={eg!r} 必须为同包相对 .glb 文件名")
    bundle_root = bundle_dir.resolve()
    glb_path = (bundle_dir / eg).resolve()
    if not glb_path.is_relative_to(bundle_root) or ".." in Path(eg).parts:
        raise ValueError(f"{bundle_dir.name}: entry_glb 越界: {eg!r}")
    if glb_path.is_file():
        validate_glb_header(glb_path, ctx=bundle_dir.name)
    validate_physical_primitives(card, ctx=bundle_dir.name, check_prop_refs=True)


def _check_string_list(value: Any, field: str, bundle_name: str) -> list[str]:
    if not isinstance(value, list) or not value or not all(isinstance(x, str) and x.strip() for x in value):
        raise ValueError(f"{bundle_name}: 字段 {field!r} 必须为非空字符串列表")
    if len(set(value)) != len(value):
        raise ValueError(f"{bundle_name}: 字段 {field!r} 包含重复元素: {value}")
    return list(value)


def _strip_js_comments(src: str) -> str:
    no_block = re.sub(r"/\*[\s\S]*?\*/", "", src)
    return re.sub(r"(^|[^:])//[^\n]*", r"\1", no_block)


def _extract_stage_meta_fields(code_only: str) -> dict[str, Any]:
    m = re.search(r"\bexport\s+const\s+STAGE_META\s*=\s*\{([^}]*)\}", code_only)
    if not m:
        return {}
    body = m.group(1)
    out: dict[str, Any] = {}
    for key in ("id", "title", "engine", "topology", "default_theme"):
        km = re.search(rf"\b{key}\s*:\s*(['\"])(.*?)\1", body)
        if km:
            out[key] = km.group(2)
    rm = re.search(r"\bdeck_radius_m\s*:\s*([+-]?\d+(?:\.\d+)?)", body)
    if rm:
        out["deck_radius_m"] = float(rm.group(1))
    return out


def _check_entry_mjs(bundle_dir: Path, entry_mjs: str, *, card: dict[str, Any]) -> None:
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

    code_only = _strip_js_comments(src_text)
    abs_hit = ABS_DRIVE_OR_SCHEME_RE.search(code_only)
    if abs_hit is not None:
        raise ValueError(f"{bundle_dir.name}: {entry_mjs} 存在绝对路径或外链引用 ({abs_hit.group(0)!r})，须保持自包含")

    for imp in ESM_EXTERNAL_IMPORT_RE.finditer(code_only):
        spec = imp.group(1)
        if not spec.startswith("./") or ".." in spec:
            raise ValueError(f"{bundle_dir.name}: {entry_mjs} 存在非同包模块导入 ({spec!r})，须保持零跨包依赖")

    for url_m in NEW_URL_ARG_RE.finditer(code_only):
        rel_url = url_m.group(2)
        if not rel_url.startswith("./textures/") or ".." in rel_url:
            raise ValueError(f"{bundle_dir.name}: {entry_mjs} new URL({rel_url!r}) 必须仅指向同包 ./textures/ 目录")

    meta = _extract_stage_meta_fields(code_only)
    if "id" in meta and meta["id"] != card["stage_id"]:
        raise ValueError(f"{bundle_dir.name}: STAGE_META.id={meta['id']!r} 与 stage_id={card['stage_id']!r} 不一致")
    if "default_theme" in meta and meta["default_theme"] != card["default_theme"]:
        raise ValueError(f"{bundle_dir.name}: STAGE_META.default_theme={meta['default_theme']!r} 与 default_theme={card['default_theme']!r} 不一致")
    if "deck_radius_m" in meta and not math.isclose(float(meta["deck_radius_m"]), float(card["deck_radius_m"]), abs_tol=1e-4):
        raise ValueError(f"{bundle_dir.name}: STAGE_META.deck_radius_m={meta['deck_radius_m']!r} 与 deck_radius_m={card['deck_radius_m']!r} 不一致")
