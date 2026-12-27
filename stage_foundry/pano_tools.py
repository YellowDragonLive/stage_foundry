"""360° 无缝环景构建与山脊像素锁对齐度量工具（4800×640）。

流水线索引：
  §0 受控规则表：画幅常量、NATURE_PRESETS（4 段柔焦预设）与 ANCHORED_HAZE_MAP（四季空气雾）
  §1 公开主干编排：build_nature_panoramas() / build_anchored_panos() / measure_ridge_alignment() / extract_ridge_y()
  §2 底层纯函数算子：4 段柔焦拼接、非克隆同址包裹、四季原型调色与 7 种自然调色算子
"""
from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any, Callable

import numpy as np
from PIL import Image, ImageFilter

# ==============================================================================
# §0 受控规则表（新增子族预设或雾效参数只改本节）
# ==============================================================================

PANO_WIDTH, PANO_HEIGHT = 4800, 640
PANEL_WIDTH, PANEL_OVERLAP = 1400, 200  # 4 * (1400 - 200) == 4800
PANEL_SHIFTS = (0.24, 0.0, 0.50, 0.76)

ANCHORED_HERO_W = 1520   # 1520x640 ≈ 21:9，零水平拉伸，~114° 英雄视域
ANCHORED_BLEND_W = 240
ANCHORED_REAR_W = PANO_WIDTH - ANCHORED_HERO_W
ANCHORED_SEASONS = ("spring", "summer", "autumn", "winter")

ANCHORED_HAZE_MAP: dict[str, tuple[tuple[float, float, float], float]] = {
    "spring": ((208.0, 218.0, 214.0), 0.22),
    "summer": ((188.0, 224.0, 242.0), 0.14),
    "autumn": ((222.0, 184.0, 138.0), 0.20),
    "winter": ((124.0, 146.0, 180.0), 0.24),
}

NATURE_PRESETS: dict[str, dict[str, Any]] = {
    "sakura": {
        "y0": 0.14, "y1": 0.76, "blur": 2.6, "haze_rgb": (208.0, 184.0, 186.0), "haze_strength": 0.36,
        "variants": (("shinkai_twilight", "identity"), ("morning_mist_sakura", "morning_mist"), ("yozakura_lantern", "indigo_night_lantern")),
    },
    "summer": {
        "y0": 0.02, "y1": 0.88, "blur": 1.4, "haze_rgb": (190.0, 224.0, 242.0), "haze_strength": 0.18,
        "variants": (("nyuudougumo_noon", "identity"), ("coral_summer_dusk", "coral_dusk"), ("starry_firefly_tide", "starry_night")),
    },
    "autumn": {
        "y0": 0.06, "y1": 0.84, "blur": 2.4, "haze_rgb": (224.0, 192.0, 152.0), "haze_strength": 0.28,
        "variants": (("komorebi_gold", "identity"), ("crimson_dusk_gorge", "crimson_dusk"), ("autumn_moon_mist", "autumn_moon")),
    },
    "meadow": {
        "y0": 0.05, "y1": 0.85, "blur": 1.8, "haze_rgb": (192.0, 206.0, 198.0), "haze_strength": 0.22,
        "variants": (("daylight", "identity"), ("warm_dusk", "coral_dusk"), ("moonlit", "autumn_moon")),
    },
    "winter": {
        "y0": 0.04, "y1": 0.86, "blur": 2.0, "haze_rgb": (182.0, 202.0, 222.0), "haze_strength": 0.26,
        "variants": (("silver_mist", "identity"), ("twilight_blue", "autumn_moon"), ("starry_frost", "starry_night")),
    },
}

_PREFIX_RE = re.compile(r"^[A-Za-z0-9_-]+$")


# ==============================================================================
# §1 公开主干编排函数
# ==============================================================================

def build_nature_panoramas(
    src_path: Path, out_dir: Path, prefix: str, preset: str = "autumn", *,
    blur_override: float | None = None, y0_override: float | None = None,
    y1_override: float | None = None, quality: int = 93,
) -> dict[str, Any]:
    """Step 1 校验参数 -> Step 2 4段远景柔焦无缝拼接 -> Step 3 调色导出 3 主题并核验接缝 MAE。"""
    if preset not in NATURE_PRESETS:
        raise ValueError(f"未知预设 {preset!r}，可选: {sorted(NATURE_PRESETS)}")
    cfg = NATURE_PRESETS[preset]
    y0 = float(cfg["y0"] if y0_override is None else y0_override)
    y1 = float(cfg["y1"] if y1_override is None else y1_override)
    blur_r = float(cfg["blur"] if blur_override is None else blur_override)
    _validate_params(prefix, y0, y1, blur_r, quality)

    with Image.open(src_path) as raw_im:
        src_rgb = raw_im.convert("RGB")
    base = _wrap_4panel_distant_dof(src_rgb, y0, y1, blur_r, cfg["haze_rgb"], float(cfg["haze_strength"]))

    out_dir.mkdir(parents=True, exist_ok=True)
    out_root = out_dir.resolve()
    outputs: list[dict[str, Any]] = []
    for suffix, grade_name in cfg["variants"]:
        out_file = _safe_out_file(out_dir, out_root, f"{prefix}_pano_{suffix}.jpg")
        w, h, seam_mae = _save_and_measure(_GRADERS[grade_name](base), out_file, quality)
        outputs.append({"theme": suffix, "path": str(out_file), "width": w, "height": h, "seam_mae": seam_mae})
    return {"ok": True, "preset": preset, "blur": blur_r, "outputs": outputs}


def build_anchored_panos(
    *, spring_src: Path, out_dir: Path, prefix: str = "anchored_valley",
    summer_src: Path | None = None, autumn_src: Path | None = None, winter_src: Path | None = None,
    y0: float = 0.08, y1: float = 0.82, blur_r: float = 1.6, quality: int = 93,
) -> dict[str, Any]:
    """Step 1 载入春季母板 -> Step 2 校验四季山脊对齐 -> Step 3 非克隆包裹导出 4 张 4800×640 环景。"""
    _validate_params(prefix, y0, y1, blur_r, quality)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_root = out_dir.resolve()
    with Image.open(spring_src) as sp_raw:
        spring_im = sp_raw.convert("RGB")
    spring_arr = np.asarray(spring_im, dtype=np.float32)

    sources = {"spring": spring_src, "summer": summer_src, "autumn": autumn_src, "winter": winter_src}
    all_locked = all(p is not None and p.is_file() for p in sources.values())
    id_align = {"ridge_mae_pct": 0.0, "ridge_p90_pct": 0.0, "lateral_shift_pct": 0.0, "ridge_corr": 1.0}
    outputs: list[dict[str, Any]] = []

    for season in ANCHORED_SEASONS:
        src_p = sources[season]
        haze_rgb, haze_s = ANCHORED_HAZE_MAP[season]
        if src_p is not None and src_p.is_file():
            with Image.open(src_p) as cur_raw:
                cur_im = cur_raw.convert("RGB")
            align = dict(id_align) if season == "spring" else measure_ridge_alignment(spring_arr, np.asarray(cur_im, dtype=np.float32))
            wrapped = _non_cloning_wrap_360(cur_im, y0=y0, y1=y1, blur_r=blur_r, haze_rgb=haze_rgb, haze_strength=haze_s)
            if season == "spring" and not all_locked:
                wrapped = _proto_grade_season(wrapped, "spring")
        else:
            wrapped = _proto_grade_season(
                _non_cloning_wrap_360(spring_im, y0=y0, y1=y1, blur_r=blur_r, haze_rgb=(206.0, 214.0, 212.0), haze_strength=0.14),
                season,
            )
            align = dict(id_align)
        out_file = _safe_out_file(out_dir, out_root, f"{prefix}_pano_{season}.jpg")
        w, h, seam_mae = _save_and_measure(wrapped, out_file, quality)
        outputs.append({"season": season, "path": str(out_file), "width": w, "height": h, "seam_mae": seam_mae, "alignment": align})
    return {"ok": True, "mode": "locked_4_plates" if all_locked else "prototype_single_master", "outputs": outputs}


def measure_ridge_alignment(ref_arr: np.ndarray, cand_arr: np.ndarray) -> dict[str, float]:
    """量化春季母板与重绘季节母板之间的机位山脊像素锁定精度。"""
    h_cmp, w_cmp = 270, 640
    ref_s = np.asarray(Image.fromarray(np.clip(ref_arr, 0, 255).astype(np.uint8)).resize((w_cmp, h_cmp), Image.Resampling.BILINEAR), dtype=np.float32)
    cnd_s = np.asarray(Image.fromarray(np.clip(cand_arr, 0, 255).astype(np.uint8)).resize((w_cmp, h_cmp), Image.Resampling.BILINEAR), dtype=np.float32)
    ry, cy = extract_ridge_y(ref_s), extract_ridge_y(cnd_s)
    r_n = np.diff(ry, prepend=ry[0])
    c_n = np.diff(cy, prepend=cy[0])
    r_n, c_n = r_n - r_n.mean(), c_n - c_n.mean()
    denom = float(np.linalg.norm(r_n) * np.linalg.norm(c_n)) + 1e-6
    best_lag, best_corr = max(((lag, float(np.dot(r_n, np.roll(c_n, lag)) / denom)) for lag in range(-18, 19)), key=lambda kv: kv[1])
    return {
        "ridge_mae_pct": round(float(np.mean(np.abs(ry - cy)) / h_cmp * 100.0), 3),
        "ridge_p90_pct": round(float(np.percentile(np.abs(ry - cy), 90) / h_cmp * 100.0), 3),
        "lateral_shift_pct": round(best_lag / w_cmp * 100.0, 3),
        "ridge_corr": round(best_corr, 4),
    }


def extract_ridge_y(arr: np.ndarray, *, y_lo: float = 0.25, y_hi: float = 0.85) -> np.ndarray:
    """逐列提取天空-山脊主梯度跃变纵坐标。"""
    gray = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    r0, r1 = max(1, int(gray.shape[0] * y_lo)), min(gray.shape[0] - 2, int(gray.shape[0] * y_hi))
    smooth = np.asarray(Image.fromarray(np.clip(gray, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=2.0)), dtype=np.float32)
    return (r0 + np.argmax(np.abs(smooth[r0 + 1 : r1 + 1, :] - smooth[r0 - 1 : r1 - 1, :]), axis=0)).astype(np.float32)


# ==============================================================================
# §2 底层纯函数算子
# ==============================================================================

def _validate_params(prefix: str, y0: float, y1: float, blur_r: float, quality: int) -> None:
    if not _PREFIX_RE.fullmatch(prefix):
        raise ValueError(f"非法文件前缀 {prefix!r}")
    if not (math.isfinite(y0) and math.isfinite(y1) and 0.0 <= y0 < y1 <= 1.0):
        raise ValueError(f"无效裁切区间 y0={y0}, y1={y1}")
    if not (math.isfinite(blur_r) and blur_r >= 0.0):
        raise ValueError(f"无效模糊半径 blur={blur_r}")
    if not (1 <= int(quality) <= 100):
        raise ValueError(f"无效 JPEG 质量 quality={quality}")


def _safe_out_file(out_dir: Path, out_root: Path, filename: str) -> Path:
    out_file = (out_dir / filename).resolve()
    if not out_file.is_relative_to(out_root):
        raise ValueError(f"输出路径越界: {out_file}")
    return out_file


def _save_and_measure(arr: np.ndarray, out_file: Path, quality: int) -> tuple[int, int, float]:
    Image.fromarray(np.clip(np.rint(arr), 0, 255).astype(np.uint8)).save(out_file, quality=int(quality), optimize=True)
    with Image.open(out_file) as chk_im:
        chk = np.asarray(chk_im, dtype=np.float32)
    return int(chk.shape[1]), int(chk.shape[0]), round(float(np.mean(np.abs(chk[:, 0, :] - chk[:, -1, :]))), 4)


def _crop_and_fit(img: Image.Image, y0: float, y1: float, out_w: int, out_h: int) -> np.ndarray:
    rgb = img.convert("RGB")
    w, h = rgb.size
    top = max(0, min(h - 2, int(round(h * y0))))
    bot = max(top + 2, min(h, int(round(h * y1))))
    return np.asarray(rgb.crop((0, top, w, bot)).resize((out_w, out_h), Image.Resampling.LANCZOS), dtype=np.float32)


def _wrap_4panel_distant_dof(
    img: Image.Image, y0_frac: float, y1_frac: float, blur_r: float,
    haze_rgb: tuple[float, float, float], haze_strength: float,
) -> np.ndarray:
    w, h = img.size
    y0_px, y1_px = int(h * y0_frac), int(h * y1_frac)
    if w <= 0 or h <= 0 or y1_px <= y0_px:
        raise ValueError(f"裁切高度无效: size={(w, h)}, y_px=({y0_px}, {y1_px})")
    crop = img.crop((0, y0_px, w, y1_px))
    if blur_r > 0.0:
        crop = crop.filter(ImageFilter.GaussianBlur(radius=blur_r))
    base = np.asarray(crop.resize((PANEL_WIDTH, PANO_HEIGHT), Image.Resampling.LANCZOS), dtype=np.float32)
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


def _non_cloning_wrap_360(
    src_img: Image.Image, *, y0: float, y1: float, blur_r: float,
    haze_rgb: tuple[float, float, float], haze_strength: float,
) -> np.ndarray:
    hero = _crop_and_fit(src_img, y0, y1, ANCHORED_HERO_W, PANO_HEIGHT)
    if blur_r > 0.0:
        hero = np.asarray(Image.fromarray(np.clip(hero, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=blur_r)), dtype=np.float32)
    flank_w, half_rear = max(120, int(ANCHORED_HERO_W * 0.14)), ANCHORED_REAR_W // 2
    r_ext = np.asarray(Image.fromarray(np.clip(hero[:, ANCHORED_HERO_W - flank_w :, :][:, ::-1, :], 0, 255).astype(np.uint8)).resize((half_rear + ANCHORED_BLEND_W, PANO_HEIGHT), Image.Resampling.BICUBIC), dtype=np.float32)
    l_ext = np.asarray(Image.fromarray(np.clip(hero[:, :flank_w, :][:, ::-1, :], 0, 255).astype(np.uint8)).resize((half_rear + ANCHORED_BLEND_W, PANO_HEIGHT), Image.Resampling.BICUBIC), dtype=np.float32)

    canvas = np.zeros((PANO_HEIGHT, PANO_WIDTH, 3), dtype=np.float32)
    h_start, h_end = half_rear, half_rear + ANCHORED_HERO_W
    canvas[:, h_start:h_end, :] = hero
    r_wing, l_wing = r_ext[:, :half_rear, :].copy(), l_ext[:, ANCHORED_BLEND_W:, :].copy()
    seam_bridge = 0.5 * (r_wing[:, -1:, :] + l_wing[:, 0:1, :])
    fade_n = min(ANCHORED_BLEND_W, half_rear)
    w_cos = (0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, fade_n, dtype=np.float32)))[None, :, None]
    r_wing[:, -fade_n:, :] = r_wing[:, -fade_n:, :] * (1.0 - w_cos) + seam_bridge * w_cos
    l_wing[:, :fade_n, :] = seam_bridge * (1.0 - w_cos) + l_wing[:, :fade_n, :] * w_cos
    canvas[:, h_end:, :], canvas[:, :h_start, :] = r_wing, l_wing

    jw = 96
    jw_cos = (0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, jw, dtype=np.float32)))[None, :, None]
    sl = canvas[:, h_start - jw // 2 : h_start + jw // 2, :]
    canvas[:, h_start - jw // 2 : h_start + jw // 2, :] = sl * jw_cos + np.repeat(hero[:, :1, :], jw, axis=1) * (1.0 - jw_cos) * 0.15 + sl * 0.85 * (1.0 - jw_cos)
    el = canvas[:, h_end - jw // 2 : h_end + jw // 2, :]
    canvas[:, h_end - jw // 2 : h_end + jw // 2, :] = el * (1.0 - jw_cos) + np.repeat(hero[:, -1:, :], jw, axis=1) * jw_cos * 0.15 + el * 0.85 * jw_cos

    yy = np.linspace(0.0, 1.0, PANO_HEIGHT, dtype=np.float32)[:, None, None]
    band = np.exp(-((yy - 0.72) / 0.22) ** 2) * haze_strength
    return np.clip(canvas * (1.0 - band) + np.array(haze_rgb, dtype=np.float32)[None, None, :] * band, 0.0, 255.0)


def _proto_grade_season(base: np.ndarray, season: str) -> np.ndarray:
    x = base / 255.0
    luma = (0.299 * x[:, :, 0] + 0.587 * x[:, :, 1] + 0.114 * x[:, :, 2])[:, :, None]
    yy = np.linspace(0.0, 1.0, x.shape[0], dtype=np.float32)[:, None]
    raw_mask = np.clip((0.55 * np.clip((luma[:, :, 0] - 0.62) * 3.8, 0.0, 1.0) + 0.45 * np.clip((x[:, :, 2] - x[:, :, 1] + 0.06) * 4.5, 0.0, 1.0)) * np.clip((0.68 - yy) / 0.14, 0.0, 1.0) + np.clip((0.46 - yy) / 0.10, 0.0, 1.0), 0.0, 1.0)
    sky = np.asarray(Image.fromarray(np.clip(raw_mask * 255.0, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=9.0)), dtype=np.float32)[:, :, None] / 255.0
    if season == "spring":
        return np.clip((x * np.array([1.01, 1.02, 1.01]) + np.array([0.02, 0.015, 0.02]) * sky) * 255.0, 0, 255)
    if season == "summer":
        return np.clip(np.power(np.clip(x * (np.array([0.62, 0.88, 1.18]) * sky + np.array([0.74, 1.08, 0.78]) * (1.0 - sky)), 0.0, 1.0), 0.94) * 255.0, 0, 255)
    if season == "autumn":
        s_part = (x * np.array([1.04, 0.84, 0.66])) * 0.72 + np.array([[[0.92, 0.62, 0.42]]]) * luma * 0.28
        l_part = (x * np.array([[[1.14, 0.78, 0.44]]])) * 0.78 + np.array([[[0.86, 0.36, 0.16]]]) * (1.0 - sky) * 0.14
        return np.clip((s_part * sky + l_part * (1.0 - sky)) * 255.0, 0, 255)
    snow = np.power(np.clip(luma * 1.08, 0.0, 1.0), 0.88) * np.array([0.74, 0.84, 1.00])
    night = np.power(np.clip(x, 0.0, 1.0), 1.65) * np.array([0.20, 0.28, 0.54]) + np.array([0.025, 0.04, 0.11])
    return np.clip((night * sky + snow * (1.0 - sky)) * 255.0, 0, 255)


def _grade_identity(arr: np.ndarray) -> np.ndarray:
    return arr.copy()


def _grade_morning_mist(arr: np.ndarray) -> np.ndarray:
    x = arr / 255.0
    y = np.linspace(0.0, 1.0, x.shape[0], dtype=np.float32)[:, None, None]
    out = np.stack([np.clip(x[:, :, 0] * 0.96 + 0.07, 0.0, 1.0), np.clip(x[:, :, 1] * 1.03 + 0.09, 0.0, 1.0), np.clip(x[:, :, 2] * 1.14 + 0.12, 0.0, 1.0)], axis=-1)
    mist = np.exp(-((y - 0.62) / 0.24) ** 2) * 0.22
    return np.clip((out * (1.0 - mist) + np.array([[[0.84, 0.90, 0.94]]], dtype=np.float32) * mist) * 255.0, 0.0, 255.0)


def _grade_indigo_night_lantern(arr: np.ndarray) -> np.ndarray:
    x = arr / 255.0
    h, w, _ = x.shape
    y, u = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None], np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :, None]
    hi = np.clip((0.299 * x[:, :, 0:1] + 0.587 * x[:, :, 1:2] + 0.114 * x[:, :, 2:3] - 0.52) * 2.4, 0.0, 1.0)
    night = np.stack([x[:, :, 0] * 0.34 + hi[:, :, 0] * 0.28, x[:, :, 1] * 0.40 + hi[:, :, 0] * 0.20, x[:, :, 2] * 0.68 + 0.05 + hi[:, :, 0] * 0.24], axis=-1)
    glow = np.exp(-((y - 0.66) / 0.14) ** 2) * (0.5 + 0.5 * np.sin(u * np.pi * 12.0)) ** 3
    return np.clip((night + np.array([[[0.98, 0.66, 0.32]]], dtype=np.float32) * glow * 0.16 * (0.4 + 0.6 * hi)) * 255.0, 0.0, 255.0)


def _grade_coral_dusk(arr: np.ndarray) -> np.ndarray:
    x, y = arr / 255.0, np.linspace(0.0, 1.0, arr.shape[0], dtype=np.float32)[:, None]
    lum = 0.299 * x[:, :, 0] + 0.587 * x[:, :, 1] + 0.114 * x[:, :, 2]
    return np.clip(np.stack([np.clip(x[:, :, 0] * 1.18 + 0.24 * y + lum * 0.16, 0.0, 1.0), np.clip(x[:, :, 1] * 0.80 + 0.10 * y, 0.0, 1.0), np.clip(x[:, :, 2] * 0.72 + 0.08 * (1.0 - y), 0.0, 1.0)], axis=-1) * 255.0, 0.0, 255.0)


def _grade_starry_night(arr: np.ndarray) -> np.ndarray:
    x = arr / 255.0
    rim = np.clip((0.299 * x[:, :, 0] + 0.587 * x[:, :, 1] + 0.114 * x[:, :, 2] - 0.62) * 2.2, 0.0, 1.0)
    return np.clip(np.stack([x[:, :, 0] * 0.14 + rim * 0.14, x[:, :, 1] * 0.22 + rim * 0.18, x[:, :, 2] * 0.42 + 0.04 + rim * 0.24], axis=-1) * 255.0, 0.0, 255.0)


def _grade_crimson_dusk(arr: np.ndarray) -> np.ndarray:
    x = arr / 255.0
    return np.clip(np.stack([np.clip(x[:, :, 0] * 1.14 + 0.04, 0.0, 1.0), np.clip(x[:, :, 1] * 0.78, 0.0, 1.0), np.clip(x[:, :, 2] * 0.72 + 0.04, 0.0, 1.0)], axis=-1) * 255.0, 0.0, 255.0)


def _grade_autumn_moon(arr: np.ndarray) -> np.ndarray:
    x = arr / 255.0
    lum = 0.299 * x[:, :, 0] + 0.587 * x[:, :, 1] + 0.114 * x[:, :, 2]
    warm = np.clip((x[:, :, 0] - x[:, :, 2]) * 1.4, 0.0, 1.0)
    return np.clip(np.stack([x[:, :, 0] * 0.28 + warm * 0.14, x[:, :, 1] * 0.34 + lum * 0.08, x[:, :, 2] * 0.58 + 0.06], axis=-1) * 255.0, 0.0, 255.0)


_GRADERS: dict[str, Callable[[np.ndarray], np.ndarray]] = {
    "identity": _grade_identity, "morning_mist": _grade_morning_mist,
    "indigo_night_lantern": _grade_indigo_night_lantern, "coral_dusk": _grade_coral_dusk,
    "starry_night": _grade_starry_night, "crimson_dusk": _grade_crimson_dusk, "autumn_moon": _grade_autumn_moon,
}
