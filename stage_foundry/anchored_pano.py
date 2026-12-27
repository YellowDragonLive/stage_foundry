"""同址四季非克隆 360° 无缝环景构建与山脊像素锁对齐度量工具（4800×640）。

流水线索引：
  §0 受控规则表：英雄视域宽度、四季枚举与 ANCHORED_HAZE_MAP 季节空气雾参数
  §1 公开主干编排：build_anchored_panos() / measure_ridge_alignment() / extract_ridge_y()
  §2 底层纯函数算子：_non_cloning_wrap_360() 非克隆侧翼镜像延拓与 _proto_grade_season() 四季调色
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageFilter

from ._pano_io import (
    PANO_HEIGHT,
    PANO_WIDTH,
    crop_and_fit,
    safe_out_file,
    save_and_measure_seam,
    validate_pano_params,
)

# ==============================================================================
# §0 受控规则表
# ==============================================================================

ANCHORED_HERO_W: int = 1520   # 1520×640 ≈ 21:9，零水平拉伸，~114° 正向英雄视域
ANCHORED_BLEND_W: int = 240
ANCHORED_REAR_W: int = PANO_WIDTH - ANCHORED_HERO_W
ANCHORED_SEASONS: tuple[str, ...] = ("spring", "summer", "autumn", "winter")

ANCHORED_HAZE_MAP: dict[str, tuple[tuple[float, float, float], float]] = {
    "spring": ((208.0, 218.0, 214.0), 0.22),
    "summer": ((188.0, 224.0, 242.0), 0.14),
    "autumn": ((222.0, 184.0, 138.0), 0.20),
    "winter": ((124.0, 146.0, 180.0), 0.24),
}


# ==============================================================================
# §1 公开主干编排函数
# ==============================================================================

def build_anchored_panos(
    *,
    spring_src: Path,
    out_dir: Path,
    prefix: str = "anchored_valley",
    summer_src: Path | None = None,
    autumn_src: Path | None = None,
    winter_src: Path | None = None,
    y0: float = 0.08,
    y1: float = 0.82,
    blur_r: float = 1.6,
    quality: int = 93,
) -> dict[str, Any]:
    """Step 1 载入春季母板 -> Step 2 校验四季山脊对齐 -> Step 3 非克隆包裹导出 4 张 4800×640 环景。"""
    validate_pano_params(prefix, y0, y1, blur_r, quality)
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
            align = (
                dict(id_align)
                if season == "spring"
                else measure_ridge_alignment(spring_arr, np.asarray(cur_im, dtype=np.float32))
            )
            wrapped = _non_cloning_wrap_360(
                cur_im, y0=y0, y1=y1, blur_r=blur_r, haze_rgb=haze_rgb, haze_strength=haze_s
            )
            if season == "spring" and not all_locked:
                wrapped = _proto_grade_season(wrapped, "spring")
        else:
            base_wrap = _non_cloning_wrap_360(
                spring_im, y0=y0, y1=y1, blur_r=blur_r, haze_rgb=(206.0, 214.0, 212.0), haze_strength=0.14
            )
            wrapped = _proto_grade_season(base_wrap, season)
            align = dict(id_align)

        out_file = safe_out_file(out_dir, out_root, f"{prefix}_pano_{season}.jpg")
        w, h, seam_mae = save_and_measure_seam(wrapped, out_file, quality)
        outputs.append(
            {
                "season": season,
                "path": str(out_file),
                "width": w,
                "height": h,
                "seam_mae": seam_mae,
                "alignment": align,
            }
        )
    return {"ok": True, "mode": "locked_4_plates" if all_locked else "prototype_single_master", "outputs": outputs}


def measure_ridge_alignment(ref_arr: np.ndarray, cand_arr: np.ndarray) -> dict[str, float]:
    """量化春季母板与重绘季节母板之间的机位山脊像素锁定精度。"""
    h_cmp, w_cmp = 270, 640
    ref_u8 = np.clip(ref_arr, 0, 255).astype(np.uint8)
    cnd_u8 = np.clip(cand_arr, 0, 255).astype(np.uint8)
    ref_s = np.asarray(Image.fromarray(ref_u8).resize((w_cmp, h_cmp), Image.Resampling.BILINEAR), dtype=np.float32)
    cnd_s = np.asarray(Image.fromarray(cnd_u8).resize((w_cmp, h_cmp), Image.Resampling.BILINEAR), dtype=np.float32)

    ry, cy = extract_ridge_y(ref_s), extract_ridge_y(cnd_s)
    r_n = np.diff(ry, prepend=ry[0])
    c_n = np.diff(cy, prepend=cy[0])
    r_n, c_n = r_n - r_n.mean(), c_n - c_n.mean()
    denom = float(np.linalg.norm(r_n) * np.linalg.norm(c_n)) + 1e-6
    best_lag, best_corr = max(
        ((lag, float(np.dot(r_n, np.roll(c_n, lag)) / denom)) for lag in range(-18, 19)),
        key=lambda kv: kv[1],
    )
    return {
        "ridge_mae_pct": round(float(np.mean(np.abs(ry - cy)) / h_cmp * 100.0), 3),
        "ridge_p90_pct": round(float(np.percentile(np.abs(ry - cy), 90) / h_cmp * 100.0), 3),
        "lateral_shift_pct": round(best_lag / w_cmp * 100.0, 3),
        "ridge_corr": round(best_corr, 4),
    }


def extract_ridge_y(arr: np.ndarray, *, y_lo: float = 0.25, y_hi: float = 0.85) -> np.ndarray:
    """逐列提取天空-山脊主梯度跃变纵坐标。"""
    gray = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    r0 = max(1, int(gray.shape[0] * y_lo))
    r1 = min(gray.shape[0] - 2, int(gray.shape[0] * y_hi))
    smooth_im = Image.fromarray(np.clip(gray, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=2.0))
    smooth = np.asarray(smooth_im, dtype=np.float32)
    grad = np.abs(smooth[r0 + 1 : r1 + 1, :] - smooth[r0 - 1 : r1 - 1, :])
    return (r0 + np.argmax(grad, axis=0)).astype(np.float32)


# ==============================================================================
# §2 底层纯函数算子
# ==============================================================================

def _non_cloning_wrap_360(
    src_img: Image.Image,
    *,
    y0: float,
    y1: float,
    blur_r: float,
    haze_rgb: tuple[float, float, float],
    haze_strength: float,
) -> np.ndarray:
    """居中保留 21:9 英雄主视域，左右侧翼非克隆镜像柔化延拓至 360° 闭合环景。"""
    hero = crop_and_fit(src_img, y0, y1, ANCHORED_HERO_W, PANO_HEIGHT)
    if blur_r > 0.0:
        hero_im = Image.fromarray(np.clip(hero, 0, 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(radius=blur_r)
        )
        hero = np.asarray(hero_im, dtype=np.float32)

    flank_w = max(120, int(ANCHORED_HERO_W * 0.14))
    half_rear = ANCHORED_REAR_W // 2
    ext_size = (half_rear + ANCHORED_BLEND_W, PANO_HEIGHT)

    r_src = np.clip(hero[:, ANCHORED_HERO_W - flank_w :, :][:, ::-1, :], 0, 255).astype(np.uint8)
    l_src = np.clip(hero[:, :flank_w, :][:, ::-1, :], 0, 255).astype(np.uint8)
    r_ext = np.asarray(Image.fromarray(r_src).resize(ext_size, Image.Resampling.BICUBIC), dtype=np.float32)
    l_ext = np.asarray(Image.fromarray(l_src).resize(ext_size, Image.Resampling.BICUBIC), dtype=np.float32)

    canvas = np.zeros((PANO_HEIGHT, PANO_WIDTH, 3), dtype=np.float32)
    h_start, h_end = half_rear, half_rear + ANCHORED_HERO_W
    canvas[:, h_start:h_end, :] = hero

    r_wing = r_ext[:, :half_rear, :].copy()
    l_wing = l_ext[:, ANCHORED_BLEND_W:, :].copy()
    seam_bridge = 0.5 * (r_wing[:, -1:, :] + l_wing[:, 0:1, :])
    fade_n = min(ANCHORED_BLEND_W, half_rear)
    w_cos = (0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, fade_n, dtype=np.float32)))[None, :, None]
    r_wing[:, -fade_n:, :] = r_wing[:, -fade_n:, :] * (1.0 - w_cos) + seam_bridge * w_cos
    l_wing[:, :fade_n, :] = seam_bridge * (1.0 - w_cos) + l_wing[:, :fade_n, :] * w_cos
    canvas[:, h_end:, :], canvas[:, :h_start, :] = r_wing, l_wing

    jw = 96
    jw_cos = (0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, jw, dtype=np.float32)))[None, :, None]
    sl = canvas[:, h_start - jw // 2 : h_start + jw // 2, :]
    canvas[:, h_start - jw // 2 : h_start + jw // 2, :] = (
        sl * jw_cos + np.repeat(hero[:, :1, :], jw, axis=1) * (1.0 - jw_cos) * 0.15 + sl * 0.85 * (1.0 - jw_cos)
    )
    el = canvas[:, h_end - jw // 2 : h_end + jw // 2, :]
    canvas[:, h_end - jw // 2 : h_end + jw // 2, :] = (
        el * (1.0 - jw_cos) + np.repeat(hero[:, -1:, :], jw, axis=1) * jw_cos * 0.15 + el * 0.85 * jw_cos
    )

    yy = np.linspace(0.0, 1.0, PANO_HEIGHT, dtype=np.float32)[:, None, None]
    band = np.exp(-((yy - 0.72) / 0.22) ** 2) * haze_strength
    return np.clip(canvas * (1.0 - band) + np.array(haze_rgb, dtype=np.float32)[None, None, :] * band, 0.0, 255.0)


def _proto_grade_season(base: np.ndarray, season: str) -> np.ndarray:
    """单春季母板原型模式下的天空/山体分离四季调色算子。"""
    x = base / 255.0
    luma = (0.299 * x[:, :, 0] + 0.587 * x[:, :, 1] + 0.114 * x[:, :, 2])[:, :, None]
    yy = np.linspace(0.0, 1.0, x.shape[0], dtype=np.float32)[:, None]
    raw_mask = np.clip(
        (
            0.55 * np.clip((luma[:, :, 0] - 0.62) * 3.8, 0.0, 1.0)
            + 0.45 * np.clip((x[:, :, 2] - x[:, :, 1] + 0.06) * 4.5, 0.0, 1.0)
        )
        * np.clip((0.68 - yy) / 0.14, 0.0, 1.0)
        + np.clip((0.46 - yy) / 0.10, 0.0, 1.0),
        0.0,
        1.0,
    )
    sky_im = Image.fromarray(np.clip(raw_mask * 255.0, 0, 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(radius=9.0)
    )
    sky = np.asarray(sky_im, dtype=np.float32)[:, :, None] / 255.0

    if season == "spring":
        return np.clip((x * np.array([1.01, 1.02, 1.01]) + np.array([0.02, 0.015, 0.02]) * sky) * 255.0, 0, 255)
    if season == "summer":
        gain = np.array([0.62, 0.88, 1.18]) * sky + np.array([0.74, 1.08, 0.78]) * (1.0 - sky)
        return np.clip(np.power(np.clip(x * gain, 0.0, 1.0), 0.94) * 255.0, 0, 255)
    if season == "autumn":
        s_part = (x * np.array([1.04, 0.84, 0.66])) * 0.72 + np.array([[[0.92, 0.62, 0.42]]]) * luma * 0.28
        l_part = (x * np.array([[[1.14, 0.78, 0.44]]])) * 0.78 + np.array([[[0.86, 0.36, 0.16]]]) * (1.0 - sky) * 0.14
        return np.clip((s_part * sky + l_part * (1.0 - sky)) * 255.0, 0, 255)
    snow = np.power(np.clip(luma * 1.08, 0.0, 1.0), 0.88) * np.array([0.74, 0.84, 1.00])
    night = np.power(np.clip(x, 0.0, 1.0), 1.65) * np.array([0.20, 0.28, 0.54]) + np.array([0.025, 0.04, 0.11])
    return np.clip((night * sky + snow * (1.0 - sky)) * 255.0, 0, 255)
