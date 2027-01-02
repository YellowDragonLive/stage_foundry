"""stage_foundry 环景构建与山脊对齐单元测试。"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from stage_foundry.anchored_pano import ANCHORED_SEASONS
from stage_foundry.indexer import load_scene_index
from stage_foundry.pano_tools import (
    BUNDLE_PANO_SPECS,
    build_anchored_panos,
    build_bundle_panoramas,
    build_nature_panoramas,
    measure_ridge_alignment,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def _make_synthetic_valley_plate(width: int = 1680, height: int = 720, shift_px: int = 0) -> np.ndarray:
    xs = np.linspace(0.0, 2.0 * np.pi, width, dtype=np.float32)
    ridge_y = (height * (0.48 + 0.09 * np.sin(xs * 1.5) + 0.05 * np.cos(xs * 3.0))).astype(np.int32)
    if shift_px:
        ridge_y = np.roll(ridge_y, shift_px)
    img = np.zeros((height, width, 3), dtype=np.uint8)
    for x in range(width):
        ry = int(ridge_y[x])
        img[:ry, x] = (185, 212, 238)
        img[ry:, x] = (52, 94, 66)
    return img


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


def test_bundle_pano_specs_close_loop_with_all_8_bundles(tmp_path: Path) -> None:
    idx = load_scene_index(REPO_ROOT)
    pano_cards = [c for c in idx["cards"] if not c.get("entry_glb")]
    assert set(BUNDLE_PANO_SPECS) == {c["stage_id"] for c in pano_cards}
    plate = tmp_path / "plate.png"
    Image.fromarray(_make_synthetic_valley_plate(width=640, height=280)).save(plate)

    for card in pano_cards:
        sid, spec = card["stage_id"], BUNDLE_PANO_SPECS[card["stage_id"]]
        mjs_src = (REPO_ROOT / card["bundle_path"] / card["entry_mjs"]).read_text(encoding="utf-8")
        assert f"./textures/{spec['prefix']}_pano_" in mjs_src, f"{sid} 贴图前缀不匹配"
        expected_keys = ANCHORED_SEASONS if spec["pipeline"] == "anchored" else tuple(card["themes"])
        assert tuple(spec["pano_keys"]) == expected_keys

    rep = build_bundle_panoramas("winter_rime_snow_gorge", plate, root_dir=REPO_ROOT, out_dir=tmp_path / "wr_tex")
    built_names = sorted(Path(o["path"]).name for o in rep["outputs"])
    assert built_names == [
        "winter_snow_pano_amber_first_clear.jpg",
        "winter_snow_pano_silver_rime_mist.jpg",
        "winter_snow_pano_twilight_heavy_snow.jpg",
    ]
