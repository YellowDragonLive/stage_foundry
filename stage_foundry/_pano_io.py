"""环景画幅常量、参数校验、越界保护与接缝 MAE 度量共享底层算子。

流水线索引：
  §0 受控规则表：4800×640 标准环景画幅与合法前缀正则
  §1 公开原子算子：validate_pano_params() / safe_out_file() / crop_and_fit() / save_and_measure_seam()
"""
from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
from PIL import Image

# ==============================================================================
# §0 受控规则表
# ==============================================================================

PANO_WIDTH: int = 4800
PANO_HEIGHT: int = 640
_PREFIX_RE = re.compile(r"^[A-Za-z0-9_-]+$")


# ==============================================================================
# §1 公开原子算子
# ==============================================================================

def validate_pano_params(prefix: str, y0: float, y1: float, blur_r: float, quality: int) -> None:
    """校验输出文件名前缀、纵轴比例裁切区间、模糊半径与 JPEG 质量。"""
    if not isinstance(prefix, str) or not _PREFIX_RE.fullmatch(prefix):
        raise ValueError(f"非法文件前缀 {prefix!r}")
    if not (math.isfinite(y0) and math.isfinite(y1) and 0.0 <= y0 < y1 <= 1.0):
        raise ValueError(f"无效裁切区间 y0={y0}, y1={y1}")
    if not (math.isfinite(blur_r) and blur_r >= 0.0):
        raise ValueError(f"无效模糊半径 blur={blur_r}")
    if isinstance(quality, bool) or not (1 <= int(quality) <= 100):
        raise ValueError(f"无效 JPEG 质量 quality={quality}")


def safe_out_file(out_dir: Path, out_root: Path, filename: str) -> Path:
    """解析目标输出路径并阻断任何跨出 out_root 的路径穿越。"""
    out_file = (out_dir / filename).resolve()
    if not out_file.is_relative_to(out_root):
        raise ValueError(f"输出路径越界: {out_file}")
    return out_file


def crop_and_fit(
    img: Image.Image,
    y0: float,
    y1: float,
    out_w: int,
    out_h: int,
    *,
    blur_r: float = 0.0,
) -> np.ndarray:
    """按归一化纵轴区间 [y0, y1] 安全裁切 RGB 图像并 LANCZOS 重采样至目标尺寸。"""
    from PIL import ImageFilter

    rgb = img.convert("RGB")
    w, h = rgb.size
    if w <= 0 or h < 2:
        raise ValueError(f"输入图像尺寸过小或无效: size={(w, h)}")
    top = max(0, min(h - 2, int(round(h * y0))))
    bot = max(top + 2, min(h, int(round(h * y1))))
    cropped = rgb.crop((0, top, w, bot))
    if blur_r > 0.0:
        cropped = cropped.filter(ImageFilter.GaussianBlur(radius=blur_r))
    return np.asarray(cropped.resize((out_w, out_h), Image.Resampling.LANCZOS), dtype=np.float32)


def save_and_measure_seam(arr: np.ndarray, out_file: Path, quality: int) -> tuple[int, int, float]:
    """量化保存 JPEG 环景贴图，并回读实测首尾列 360° 闭合接缝 MAE。"""
    u8 = np.clip(np.rint(arr), 0, 255).astype(np.uint8)
    Image.fromarray(u8).save(out_file, quality=int(quality), optimize=True)
    with Image.open(out_file) as chk_im:
        chk = np.asarray(chk_im.convert("RGB"), dtype=np.float32)
    seam_mae = round(float(np.mean(np.abs(chk[:, 0, :] - chk[:, -1, :]))), 4)
    return int(chk.shape[1]), int(chk.shape[0]), seam_mae
