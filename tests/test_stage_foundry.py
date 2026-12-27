"""stage_foundry 契约与环景算子单元测试。

覆盖：
  1. 全库 8 个自包含舞台包索引构建与零 ../textures/ 路径泄漏校验
  2. scene_card.json 非法契约与泄漏路径拒绝测试
  3. build_anchored_panos 非克隆包裹（4800x640、seam_mae <= 1.2）
  4. measure_ridge_alignment 同址锁定与横向偏移检出
  5. build_nature_panoramas 4 段远景柔焦无缝环景输出校验
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from stage_foundry.indexer import SCENE_CARD_SCHEMA, SCENE_INDEX_SCHEMA, build_scene_index, validate_scene_card
from stage_foundry.pano_tools import build_anchored_panos, build_nature_panoramas, measure_ridge_alignment

REPO_ROOT = Path(__file__).resolve().parent.parent


def _make_synthetic_valley_plate(width: int = 1680, height: int = 720, shift_px: int = 0) -> np.ndarray:
    """构造含清晰山脊线与中央地标树的合成 21:9 远景母板。"""
    xs = np.linspace(0.0, 2.0 * np.pi, width, dtype=np.float32)
    ridge_y = (height * (0.48 + 0.09 * np.sin(xs * 1.5) + 0.05 * np.cos(xs * 3.0))).astype(np.int32)
    if shift_px:
        ridge_y = np.roll(ridge_y, shift_px)

    img = np.zeros((height, width, 3), dtype=np.uint8)
    for x in range(width):
        ry = int(ridge_y[x])
        # 明亮蓝白天穹
        img[:ry, x, 0] = 185
        img[:ry, x, 1] = 212
        img[:ry, x, 2] = 238
        # 深色青绿山体与草谷
        img[ry:, x, 0] = 52
        img[ry:, x, 1] = 94
        img[ry:, x, 2] = 66
    return img


def test_indexer_validates_all_8_bundles_and_zero_texture_leaks() -> None:
    payload = build_scene_index(REPO_ROOT, write=False)
    assert payload["schema_version"] == SCENE_INDEX_SCHEMA
    assert payload["bundle_count"] == 8
    assert len(payload["cards"]) == 8

    ids = [c["stage_id"] for c in payload["cards"]]
    assert ids == sorted(ids)
    assert "four_seasons_anchored_valley" in ids

    anchored = next(c for c in payload["cards"] if c["stage_id"] == "four_seasons_anchored_valley")
    assert anchored["supports_timelapse"] is True
    assert anchored["seasons"] == ["spring", "summer", "autumn", "winter"]
    assert anchored["default_theme"] == "timelapse"

    for mjs_path in sorted((REPO_ROOT / "bundles").glob("*/stage.mjs")):
        text = mjs_path.read_text(encoding="utf-8")
        assert "../textures/" not in text, f"发现跨目录贴图路径泄漏: {mjs_path}"
        assert "..\\textures\\" not in text, f"发现反斜杠路径泄漏: {mjs_path}"


def test_validate_scene_card_rejects_bad_schema_and_texture_leak(tmp_path: Path) -> None:
    bundle = tmp_path / "demo_stage"
    bundle.mkdir()
    stage_mjs = bundle / "stage.mjs"
    stage_mjs.write_text("export const STAGE_META = { id: 'demo_stage' };\n", encoding="utf-8")

    base_card = {
        "schema_version": SCENE_CARD_SCHEMA,
        "stage_id": "demo_stage",
        "title": "Demo Stage",
        "archetype": "pure_nature_demo",
        "seasons": ["spring"],
        "supports_timelapse": False,
        "mood_tags": ["serene"],
        "luma_band": "mid",
        "anchors": ["brook"],
        "topology": "arena_360",
        "deck_radius_m": 4.6,
        "recommended_aspects": ["16:9"],
        "themes": ["daylight"],
        "default_theme": "daylight",
        "entry_mjs": "stage.mjs",
        "source": "synthetic",
    }
    assert validate_scene_card(base_card, bundle)["stage_id"] == "demo_stage"

    # 1. 缺少必填键
    missing_key = dict(base_card)
    del missing_key["anchors"]
    with pytest.raises(ValueError, match="缺少必填键"):
        validate_scene_card(missing_key, bundle)

    # 2. 错误 schema_version
    bad_schema = dict(base_card, schema_version="vmd_scene_card.v99")
    with pytest.raises(ValueError, match="schema_version"):
        validate_scene_card(bad_schema, bundle)

    # 3. default_theme 不在 themes 内
    bad_theme = dict(base_card, default_theme="nonexistent")
    with pytest.raises(ValueError, match="default_theme"):
        validate_scene_card(bad_theme, bundle)

    # 4. stage.mjs 含 ../textures/ 或任意相对父级目录越界引用
    stage_mjs.write_text("const u = new URL('../textures/foo.jpg', import.meta.url);\n", encoding="utf-8")
    with pytest.raises(ValueError, match="相对父级目录越界引用"):
        validate_scene_card(base_card, bundle)

    stage_mjs.write_text("const h = new URL('../shared/helper.mjs', import.meta.url);\n", encoding="utf-8")
    with pytest.raises(ValueError, match="相对父级目录越界引用"):
        validate_scene_card(base_card, bundle)


def test_build_scene_index_rejects_orphan_mjs_without_scene_card(tmp_path: Path) -> None:
    orphan = tmp_path / "bundles" / "orphan_stage"
    orphan.mkdir(parents=True)
    (orphan / "stage.mjs").write_text("export const STAGE_META = { id: 'orphan_stage' };\n", encoding="utf-8")
    with pytest.raises(ValueError, match="缺少 scene_card.json"):
        build_scene_index(tmp_path, write=False)


def test_build_anchored_panos_non_cloning_wrap_seam_and_size(tmp_path: Path) -> None:
    spring_path = tmp_path / "spring_plate.png"
    Image.fromarray(_make_synthetic_valley_plate()).save(spring_path)

    out_dir = tmp_path / "textures"
    rep = build_anchored_panos(spring_src=spring_path, out_dir=out_dir, prefix="test_valley", blur_r=1.0)
    assert rep["ok"] is True
    assert rep["mode"] == "prototype_single_master"
    assert len(rep["outputs"]) == 4

    for item in rep["outputs"]:
        assert item["width"] == 4800
        assert item["height"] == 640
        assert item["seam_mae"] <= 1.2, f"{item['season']} 接缝误差超标: {item['seam_mae']}"
        assert Path(item["path"]).is_file()


def test_measure_ridge_alignment_identical_and_shifted() -> None:
    ref = _make_synthetic_valley_plate(shift_px=0).astype(np.float32)
    same = measure_ridge_alignment(ref, ref.copy())
    assert same["ridge_mae_pct"] == 0.0
    assert same["lateral_shift_pct"] == 0.0
    assert same["ridge_corr"] >= 0.99

    shifted_plate = _make_synthetic_valley_plate(shift_px=21).astype(np.float32)
    shifted = measure_ridge_alignment(ref, shifted_plate)
    assert abs(shifted["lateral_shift_pct"]) > 0.5
    assert shifted["ridge_mae_pct"] > 0.0
    assert shifted["ridge_corr"] >= 0.75


def test_build_nature_panoramas_smoke(tmp_path: Path) -> None:
    src = tmp_path / "autumn_plate.png"
    Image.fromarray(_make_synthetic_valley_plate()).save(src)
    rep = build_nature_panoramas(src, tmp_path / "out", prefix="test_autumn", preset="autumn")
    assert rep["ok"] is True
    assert len(rep["outputs"]) == 3
    for item in rep["outputs"]:
        assert (item["width"], item["height"]) == (4800, 640)
        assert item["seam_mae"] <= 1.5
        assert Path(item["path"]).is_file()
