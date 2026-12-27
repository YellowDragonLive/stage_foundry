"""4 段远景柔焦无缝环景构建、8 套舞台包贴图规格映射与自然调色工具（4800×640）。

流水线索引：
  §0 受控规则表：4 段拼接常量、NATURE_PRESETS（兼容旧键并覆盖全部单季包）与 BUNDLE_PANO_SPECS
  §1 公开主干编排：build_nature_panoramas() / build_bundle_panoramas()（并向后兼容重导出 anchored_pano 符号）
  §2 底层纯函数算子：_wrap_4panel_distant_dof() 与 7 种自然光影调色算子
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import numpy as np
from PIL import Image

from ._pano_io import (
    PANO_HEIGHT,
    PANO_WIDTH,
    crop_and_fit,
    safe_out_file,
    save_and_measure_seam,
    validate_pano_params,
)
from .anchored_pano import (
    ANCHORED_BLEND_W,
    ANCHORED_HAZE_MAP,
    ANCHORED_HERO_W,
    ANCHORED_REAR_W,
    ANCHORED_SEASONS,
    build_anchored_panos,
    extract_ridge_y,
    measure_ridge_alignment,
)

# ==============================================================================
# §0 受控规则表（新增子族预设或舞台包贴图绑定只改本节）
# ==============================================================================

PANEL_WIDTH, PANEL_OVERLAP = 1400, 200  # 4 * (1400 - 200) == 4800
PANEL_SHIFTS: tuple[float, ...] = (0.24, 0.0, 0.50, 0.76)

NATURE_PRESETS: dict[str, dict[str, Any]] = {
    # 与真实单季 Stage Bundle 1:1 对应的 7 套受控预设
    "sakura": {
        "y0": 0.14, "y1": 0.76, "blur": 2.6, "haze_rgb": (208.0, 184.0, 186.0), "haze_strength": 0.36,
        "variants": (
            ("shinkai_twilight", "identity"),
            ("morning_mist_sakura", "morning_mist"),
            ("yozakura_lantern", "indigo_night_lantern"),
        ),
    },
    "blossom_meadow": {
        "y0": 0.05, "y1": 0.85, "blur": 1.8, "haze_rgb": (196.0, 210.0, 202.0), "haze_strength": 0.22,
        "variants": (
            ("ivory_sakura", "identity"),
            ("apricot_glow", "coral_dusk"),
            ("moonlit_blossom", "autumn_moon"),
        ),
    },
    "wind_marsh": {
        "y0": 0.05, "y1": 0.85, "blur": 1.8, "haze_rgb": (182.0, 204.0, 196.0), "haze_strength": 0.24,
        "variants": (
            ("celadon_gale", "identity"),
            ("golden_valley", "coral_dusk"),
            ("misty_dawn", "morning_mist"),
        ),
    },
    "summer": {
        "y0": 0.02, "y1": 0.88, "blur": 1.4, "haze_rgb": (190.0, 224.0, 242.0), "haze_strength": 0.18,
        "variants": (
            ("nyuudougumo_noon", "identity"),
            ("coral_summer_dusk", "coral_dusk"),
            ("starry_firefly_tide", "starry_night"),
        ),
    },
    "autumn": {
        "y0": 0.06, "y1": 0.84, "blur": 2.4, "haze_rgb": (224.0, 192.0, 152.0), "haze_strength": 0.28,
        "variants": (
            ("komorebi_gold", "identity"),
            ("crimson_dusk_gorge", "crimson_dusk"),
            ("autumn_moon_mist", "autumn_moon"),
        ),
    },
    "winter_moon": {
        "y0": 0.04, "y1": 0.86, "blur": 1.8, "haze_rgb": (146.0, 174.0, 206.0), "haze_strength": 0.22,
        "variants": (
            ("obsidian_silver_moon", "autumn_moon"),
            ("celestial_star_ice", "starry_night"),
            ("pale_frost_moonset", "morning_mist"),
        ),
    },
    "winter_rime": {
        "y0": 0.04, "y1": 0.86, "blur": 2.0, "haze_rgb": (182.0, 202.0, 222.0), "haze_strength": 0.26,
        "variants": (
            ("silver_rime_mist", "identity"),
            ("twilight_heavy_snow", "autumn_moon"),
            ("amber_first_clear", "coral_dusk"),
        ),
    },
    "volcanic_caldera": {
        "y0": 0.06, "y1": 0.84, "blur": 1.6, "haze_rgb": (42.0, 24.0, 26.0), "haze_strength": 0.24,
        "variants": (
            ("obsidian_lava_dusk", "identity"),
            ("ash_ember_night", "starry_night"),
            ("sulfur_dawn_caldera", "coral_dusk"),
        ),
    },
    "press_apology": {
        "y0": 0.08, "y1": 0.86, "blur": 1.2, "haze_rgb": (44.0, 38.0, 35.0), "haze_strength": 0.16,
        "variants": (
            ("apology_warm_claude", "identity"),
            ("crisis_red_alert", "crimson_dusk"),
            ("midnight_overloaded", "autumn_moon"),
        ),
    },
    # 向后兼容保留的通用预设键
    "meadow": {
        "y0": 0.05, "y1": 0.85, "blur": 1.8, "haze_rgb": (192.0, 206.0, 198.0), "haze_strength": 0.22,
        "variants": (("daylight", "identity"), ("warm_dusk", "coral_dusk"), ("moonlit", "autumn_moon")),
    },
    "winter": {
        "y0": 0.04, "y1": 0.86, "blur": 2.0, "haze_rgb": (182.0, 202.0, 222.0), "haze_strength": 0.26,
        "variants": (("silver_mist", "identity"), ("twilight_blue", "autumn_moon"), ("starry_frost", "starry_night")),
    },
}

BUNDLE_PANO_SPECS: dict[str, dict[str, Any]] = {
    "autumn_maple_ginkgo_stream": {
        "pipeline": "nature", "prefix": "autumn_gorge", "preset": "autumn",
        "pano_keys": ("komorebi_gold", "crimson_dusk_gorge", "autumn_moon_mist"),
    },
    "four_seasons_anchored_valley": {
        "pipeline": "anchored", "prefix": "anchored_valley", "preset": None,
        "pano_keys": ANCHORED_SEASONS,
    },
    "spring_blossom_meadow_sea": {
        "pipeline": "nature", "prefix": "spring_flower", "preset": "blossom_meadow",
        "pano_keys": ("ivory_sakura", "apricot_glow", "moonlit_blossom"),
    },
    "spring_sakura_blizzard_grove": {
        "pipeline": "nature", "prefix": "sakura_blizzard", "preset": "sakura",
        "pano_keys": ("shinkai_twilight", "morning_mist_sakura", "yozakura_lantern"),
    },
    "spring_willow_wind_marsh": {
        "pipeline": "nature", "prefix": "spring_wind", "preset": "wind_marsh",
        "pano_keys": ("celadon_gale", "golden_valley", "misty_dawn"),
    },
    "summer_cumulus_tidal_mirror": {
        "pipeline": "nature", "prefix": "summer_tidal", "preset": "summer",
        "pano_keys": ("nyuudougumo_noon", "coral_summer_dusk", "starry_firefly_tide"),
    },
    "winter_moonlit_ice_lake": {
        "pipeline": "nature", "prefix": "winter_moon", "preset": "winter_moon",
        "pano_keys": ("obsidian_silver_moon", "celestial_star_ice", "pale_frost_moonset"),
    },
    "winter_rime_snow_gorge": {
        "pipeline": "nature", "prefix": "winter_snow", "preset": "winter_rime",
        "pano_keys": ("silver_rime_mist", "twilight_heavy_snow", "amber_first_clear"),
    },
    "volcanic_basalt_caldera": {
        "pipeline": "nature", "prefix": "volcanic_caldera", "preset": "volcanic_caldera",
        "pano_keys": ("obsidian_lava_dusk", "ash_ember_night", "sulfur_dawn_caldera"),
    },
    "press_apology_conference": {
        "pipeline": "nature", "prefix": "press_apology", "preset": "press_apology",
        "pano_keys": ("apology_warm_claude", "crisis_red_alert", "midnight_overloaded"),
    },
}


# ==============================================================================
# §1 公开主干编排函数
# ==============================================================================

def build_nature_panoramas(
    src_path: Path,
    out_dir: Path,
    prefix: str,
    preset: str = "autumn",
    *,
    blur_override: float | None = None,
    y0_override: float | None = None,
    y1_override: float | None = None,
    quality: int = 93,
) -> dict[str, Any]:
    """Step 1 校验参数 -> Step 2 4段远景柔焦无缝拼接 -> Step 3 调色导出 3 主题并核验接缝 MAE。"""
    if preset not in NATURE_PRESETS:
        raise ValueError(f"未知预设 {preset!r}，可选: {sorted(NATURE_PRESETS)}")
    cfg = NATURE_PRESETS[preset]
    y0 = float(cfg["y0"] if y0_override is None else y0_override)
    y1 = float(cfg["y1"] if y1_override is None else y1_override)
    blur_r = float(cfg["blur"] if blur_override is None else blur_override)
    validate_pano_params(prefix, y0, y1, blur_r, quality)

    with Image.open(src_path) as raw_im:
        src_rgb = raw_im.convert("RGB")
    base = _wrap_4panel_distant_dof(src_rgb, y0, y1, blur_r, cfg["haze_rgb"], float(cfg["haze_strength"]))

    out_dir.mkdir(parents=True, exist_ok=True)
    out_root = out_dir.resolve()
    outputs: list[dict[str, Any]] = []
    for suffix, grade_name in cfg["variants"]:
        out_file = safe_out_file(out_dir, out_root, f"{prefix}_pano_{suffix}.jpg")
        w, h, seam_mae = save_and_measure_seam(_GRADERS[grade_name](base), out_file, quality)
        outputs.append({"theme": suffix, "path": str(out_file), "width": w, "height": h, "seam_mae": seam_mae})
    return {"ok": True, "preset": preset, "blur": blur_r, "outputs": outputs}


def build_bundle_panoramas(
    stage_id: str,
    src_path: Path,
    *,
    root_dir: Path,
    out_dir: Path | None = None,
    blur_override: float | None = None,
    y0_override: float | None = None,
    y1_override: float | None = None,
    quality: int = 93,
) -> dict[str, Any]:
    """按 stage_id 自动解析 BUNDLE_PANO_SPECS 的前缀、预设与目标 textures/ 目录一键生成环景。"""
    if stage_id not in BUNDLE_PANO_SPECS:
        raise ValueError(f"未知舞台包 {stage_id!r}，已登记规格: {sorted(BUNDLE_PANO_SPECS)}")
    spec = BUNDLE_PANO_SPECS[stage_id]
    target_dir = out_dir if out_dir is not None else (root_dir.resolve() / "bundles" / stage_id / "textures")
    if spec["pipeline"] == "anchored":
        kwargs: dict[str, Any] = {"spring_src": src_path, "out_dir": target_dir, "prefix": spec["prefix"], "quality": quality}
        if y0_override is not None:
            kwargs["y0"] = y0_override
        if y1_override is not None:
            kwargs["y1"] = y1_override
        if blur_override is not None:
            kwargs["blur_r"] = blur_override
        return build_anchored_panos(**kwargs)
    return build_nature_panoramas(
        src_path,
        target_dir,
        spec["prefix"],
        spec["preset"],
        blur_override=blur_override,
        y0_override=y0_override,
        y1_override=y1_override,
        quality=quality,
    )


# ==============================================================================
# §2 底层纯函数算子
# ==============================================================================

def _wrap_4panel_distant_dof(
    img: Image.Image,
    y0_frac: float,
    y1_frac: float,
    blur_r: float,
    haze_rgb: tuple[float, float, float],
    haze_strength: float,
) -> np.ndarray:
    base = crop_and_fit(img, y0_frac, y1_frac, PANEL_WIDTH, PANO_HEIGHT, blur_r=blur_r)
    step = PANEL_WIDTH - PANEL_OVERLAP
    canvas = np.zeros((PANO_HEIGHT, PANO_WIDTH, 3), dtype=np.float32)
    weight = np.zeros((PANO_HEIGHT, PANO_WIDTH, 1), dtype=np.float32)
    ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, PANEL_OVERLAP, dtype=np.float32))
    w_mask = np.ones((1, PANEL_WIDTH, 1), dtype=np.float32)
    w_mask[0, :PANEL_OVERLAP, 0], w_mask[0, -PANEL_OVERLAP:, 0] = ramp, ramp[::-1]
    for idx, shift in enumerate(PANEL_SHIFTS):
        pan = np.roll(base, shift=int(PANEL_WIDTH * shift), axis=1) if shift > 0 else base
        xs = (idx * step + np.arange(PANEL_WIDTH)) % PANO_WIDTH
        canvas[:, xs, :] += pan * w_mask
        weight[:, xs, :] += w_mask
    arr = np.roll(canvas / np.maximum(weight, 1e-6), shift=PANO_WIDTH // 2 - (step + PANEL_WIDTH // 2), axis=1)
    y_norm = np.linspace(0.0, 1.0, PANO_HEIGHT, dtype=np.float32)[:, None, None]
    haze_band = np.exp(-((y_norm - 0.70) / 0.30) ** 2) * haze_strength + haze_strength * 0.25
    arr = arr * (1.0 - haze_band) + np.array([[list(haze_rgb)]], dtype=np.float32) * haze_band
    s = 24
    edge_blend = (0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, s, dtype=np.float32)))[None, :, None]
    seam_avg = 0.5 * (arr[:, 0:1, :] + arr[:, -1:, :])
    arr[:, :s, :] = seam_avg * (1.0 - edge_blend) + arr[:, :s, :] * edge_blend
    arr[:, -s:, :] = arr[:, -s:, :] * (1.0 - edge_blend) + seam_avg * edge_blend
    return np.clip(arr, 0.0, 255.0)


def _grade_identity(arr: np.ndarray) -> np.ndarray:
    return arr.copy()


def _grade_morning_mist(arr: np.ndarray) -> np.ndarray:
    x = arr / 255.0
    y = np.linspace(0.0, 1.0, x.shape[0], dtype=np.float32)[:, None, None]
    out = np.stack(
        [
            np.clip(x[:, :, 0] * 0.96 + 0.07, 0.0, 1.0),
            np.clip(x[:, :, 1] * 1.03 + 0.09, 0.0, 1.0),
            np.clip(x[:, :, 2] * 1.14 + 0.12, 0.0, 1.0),
        ],
        axis=-1,
    )
    mist = np.exp(-((y - 0.62) / 0.24) ** 2) * 0.22
    return np.clip((out * (1.0 - mist) + np.array([[[0.84, 0.90, 0.94]]], dtype=np.float32) * mist) * 255.0, 0.0, 255.0)


def _grade_indigo_night_lantern(arr: np.ndarray) -> np.ndarray:
    x = arr / 255.0
    h, w, _ = x.shape
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    u = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :, None]
    hi = np.clip((0.299 * x[:, :, 0:1] + 0.587 * x[:, :, 1:2] + 0.114 * x[:, :, 2:3] - 0.52) * 2.4, 0.0, 1.0)
    night = np.stack(
        [
            x[:, :, 0] * 0.34 + hi[:, :, 0] * 0.28,
            x[:, :, 1] * 0.40 + hi[:, :, 0] * 0.20,
            x[:, :, 2] * 0.68 + 0.05 + hi[:, :, 0] * 0.24,
        ],
        axis=-1,
    )
    glow = np.exp(-((y - 0.66) / 0.14) ** 2) * (0.5 + 0.5 * np.sin(u * np.pi * 12.0)) ** 3
    return np.clip(
        (night + np.array([[[0.98, 0.66, 0.32]]], dtype=np.float32) * glow * 0.16 * (0.4 + 0.6 * hi)) * 255.0,
        0.0,
        255.0,
    )


def _grade_coral_dusk(arr: np.ndarray) -> np.ndarray:
    x, y = arr / 255.0, np.linspace(0.0, 1.0, arr.shape[0], dtype=np.float32)[:, None]
    lum = 0.299 * x[:, :, 0] + 0.587 * x[:, :, 1] + 0.114 * x[:, :, 2]
    return np.clip(
        np.stack(
            [
                np.clip(x[:, :, 0] * 1.18 + 0.24 * y + lum * 0.16, 0.0, 1.0),
                np.clip(x[:, :, 1] * 0.80 + 0.10 * y, 0.0, 1.0),
                np.clip(x[:, :, 2] * 0.72 + 0.08 * (1.0 - y), 0.0, 1.0),
            ],
            axis=-1,
        )
        * 255.0,
        0.0,
        255.0,
    )


def _grade_starry_night(arr: np.ndarray) -> np.ndarray:
    x = arr / 255.0
    rim = np.clip((0.299 * x[:, :, 0] + 0.587 * x[:, :, 1] + 0.114 * x[:, :, 2] - 0.62) * 2.2, 0.0, 1.0)
    return np.clip(
        np.stack([x[:, :, 0] * 0.14 + rim * 0.14, x[:, :, 1] * 0.22 + rim * 0.18, x[:, :, 2] * 0.42 + 0.04 + rim * 0.24], axis=-1)
        * 255.0,
        0.0,
        255.0,
    )


def _grade_crimson_dusk(arr: np.ndarray) -> np.ndarray:
    x = arr / 255.0
    return np.clip(
        np.stack([np.clip(x[:, :, 0] * 1.14 + 0.04, 0.0, 1.0), np.clip(x[:, :, 1] * 0.78, 0.0, 1.0), np.clip(x[:, :, 2] * 0.72 + 0.04, 0.0, 1.0)], axis=-1)
        * 255.0,
        0.0,
        255.0,
    )


def _grade_autumn_moon(arr: np.ndarray) -> np.ndarray:
    x = arr / 255.0
    lum = 0.299 * x[:, :, 0] + 0.587 * x[:, :, 1] + 0.114 * x[:, :, 2]
    warm = np.clip((x[:, :, 0] - x[:, :, 2]) * 1.4, 0.0, 1.0)
    return np.clip(
        np.stack([x[:, :, 0] * 0.28 + warm * 0.14, x[:, :, 1] * 0.34 + lum * 0.08, x[:, :, 2] * 0.58 + 0.06], axis=-1)
        * 255.0,
        0.0,
        255.0,
    )


_GRADERS: dict[str, Callable[[np.ndarray], np.ndarray]] = {
    "identity": _grade_identity,
    "morning_mist": _grade_morning_mist,
    "indigo_night_lantern": _grade_indigo_night_lantern,
    "coral_dusk": _grade_coral_dusk,
    "starry_night": _grade_starry_night,
    "crimson_dusk": _grade_crimson_dusk,
    "autumn_moon": _grade_autumn_moon,
}
