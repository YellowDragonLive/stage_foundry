#!/usr/bin/env python3
"""王室白金大理石宫殿 (royal_castle_throne_hall) AI 母板驱动 + 零依赖 PBR 贴图生成器。

器官定位：优先读取 AI 概念母板（白色卡拉卡塔金纹大理石地板 + 奶油白鎏金护墙板）合成 1024px PBR 贴图
（Albedo / Normal / ORM），缺失母板或冷启动无 textures/ 时以纯 NumPy 合成同款白玉金纹大理石回退。

流水线索引：
  §0 受控材质清单（TEXTURE_STEMS）与母板映射表
  §1 公开主干入口：generate_castle_textures(out_dir, size, ref_dir) 与 synthesize_fallback_textures(size)
  §2 底层 AI 母板转 PBR 与纯 NumPy 白金大理石/奶油护墙板/金丝花窗合成算子
"""
from __future__ import annotations

import argparse
import math
import os
from pathlib import Path
import struct
import zlib

import numpy as np

# §0 受控材质参数表 -----------------------------------------------------------
TEXTURE_STEMS: tuple[str, ...] = (
    "ivory_stone_albedo",
    "ivory_stone_normal",
    "ivory_stone_orm",
    "ballroom_parquet_albedo",
    "ballroom_parquet_normal",
    "ballroom_parquet_orm",
    "royal_wood_albedo",
    "royal_wood_normal",
    "royal_wood_orm",
    "heraldic_tapestry",
    "palace_crystal_glass",
)
_DEFAULT_REF_DIR = Path(__file__).resolve().parents[2] / "artifacts" / "royal_castle_throne_hall"


# §1 公开主干入口 -------------------------------------------------------------
def synthesize_castle_arrays(size: int = 512, ref_dir: Path | None = None) -> dict[str, np.ndarray]:
    """生成 11 张 uint8 RGB 数组（优先吸收 AI 白大理石与白金护墙板母板，否则纯 NumPy 合成）。"""
    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    uu, vv = np.meshgrid(u, u)
    s_alb, s_nrm, s_orm = _make_palace_boiserie_marble(uu, vv, size, ref_dir)
    p_alb, p_nrm, p_orm = _make_calacatta_marble_floor(uu, vv, size, ref_dir)
    w_alb, w_nrm, w_orm = _make_ivory_gilded_trim(uu, vv)
    tap = _make_royal_brocade_tapestry(uu, vv)
    glass = _make_palace_crystal_glass(uu, vv)
    return {
        "ivory_stone_albedo": s_alb,
        "ivory_stone_normal": s_nrm,
        "ivory_stone_orm": s_orm,
        "ballroom_parquet_albedo": p_alb,
        "ballroom_parquet_normal": p_nrm,
        "ballroom_parquet_orm": p_orm,
        "royal_wood_albedo": w_alb,
        "royal_wood_normal": w_nrm,
        "royal_wood_orm": w_orm,
        "heraldic_tapestry": tap,
        "palace_crystal_glass": glass,
    }


def synthesize_fallback_textures(size: int = 128) -> dict[str, bytes]:
    """冷启动缺失 textures/ 时的纯内存白金大理石 PNG 字节流回退。"""
    return {k: _encode_png_rgb(arr) for k, arr in synthesize_castle_arrays(size, ref_dir=None).items()}


def generate_castle_textures(out_dir: Path, size: int = 1024, ref_dir: Path | None = _DEFAULT_REF_DIR) -> list[Path]:
    """将 11 张高精 PBR 贴图原子写入本地 textures/（.tmp -> os.replace）。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name, arr in synthesize_castle_arrays(size, ref_dir=ref_dir).items():
        fp = out_dir / f"{name}.png"
        tmp_p = fp.with_name(f"{fp.name}.{os.getpid()}.tmp")
        try:
            tmp_p.write_bytes(_encode_png_rgb(arr))
            os.replace(tmp_p, fp)
        finally:
            if tmp_p.exists():
                tmp_p.unlink(missing_ok=True)
        written.append(fp)
    return written


# §2 底层 AI 母板转 PBR 与纯 NumPy 合成算子 -----------------------------------
def _encode_png_rgb(rgb: np.ndarray) -> bytes:
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[y].tobytes() for y in range(h))

    def _chk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _chk(b"IHDR", ihdr) + _chk(b"IDAT", zlib.compress(raw, 6)) + _chk(b"IEND", b"")


def _height_to_normal(hmap: np.ndarray, strength: float = 2.2) -> np.ndarray:
    gx = (np.roll(hmap, -1, axis=1) - np.roll(hmap, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(hmap, -1, axis=0) - np.roll(hmap, 1, axis=0)) * 0.5 * strength
    nz = np.ones_like(hmap, dtype=np.float32)
    ln = np.sqrt(gx * gx + gy * gy + nz * nz)
    rgb = np.stack((-gx / ln * 0.5 + 0.5, gy / ln * 0.5 + 0.5, nz / ln * 0.5 + 0.5), axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def _load_ref_square(ref_dir: Path | None, filename: str, size: int) -> np.ndarray | None:
    if ref_dir is None:
        return None
    fp = Path(ref_dir) / filename
    if not fp.is_file():
        return None
    try:
        from PIL import Image
    except ImportError:
        return None
    with Image.open(fp) as im:
        im = im.convert("RGB")
        side = min(im.size)
        x0, y0 = (im.width - side) // 2, (im.height - side) // 2
        im = im.crop((x0, y0, x0 + side, y0 + side)).resize((size, size), Image.Resampling.LANCZOS)
        return np.asarray(im, dtype=np.float32) / 255.0


def _fbm_periodic(uu: np.ndarray, vv: np.ndarray, seed: float = 0.0) -> np.ndarray:
    tau = 2.0 * math.pi
    acc = np.zeros_like(uu, dtype=np.float32)
    amp = 0.5
    for fx, fy, ph in ((2, 2, 0.3), (3, 5, 1.6), (6, 4, 2.8), (11, 9, 4.1), (19, 17, 5.2)):
        acc += amp * (
            np.sin(uu * fx * tau + vv * fy * tau + ph + seed)
            * np.cos(uu * fy * tau - vv * fx * tau + ph * 0.7 - seed)
        )
        amp *= 0.55
    return acc


def _make_calacatta_marble_floor(
    uu: np.ndarray, vv: np.ndarray, size: int, ref_dir: Path | None
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """抛光卡拉卡塔白色金纹大理石地板（优先吃 AI 原画母板，提取光泽 ORM 与柔和法线）。"""
    ref = _load_ref_square(ref_dir, "tex_calacatta_white_marble.jpg", size)
    if ref is not None:
        luma = 0.299 * ref[..., 0] + 0.587 * ref[..., 1] + 0.114 * ref[..., 2]
        gold_mask = ((ref[..., 0] - ref[..., 2]) > 0.10) & (luma < 0.85)
        hmap = np.clip(0.65 + 0.25 * luma + np.where(gold_mask, 0.08, 0.0), 0.2, 1.0).astype(np.float32)
        ao = np.clip(0.84 + 0.16 * luma, 0.72, 1.0)
        rough = np.where(gold_mask, 0.22, np.clip(0.18 + 0.12 * (1.0 - luma), 0.16, 0.32))
        metal = np.where(gold_mask, 0.78, 0.02)
        orm = np.stack((ao, rough, metal), axis=-1)
        return (
            np.clip(ref * 255.0, 0, 255).astype(np.uint8),
            _height_to_normal(hmap, 1.6),
            np.clip(orm * 255.0, 0, 255).astype(np.uint8),
        )
    # 纯 NumPy 兜底：85% 奶白玉石底 + 斜向淡金/暖灰矿脉 + 24K 黄铜细镶边
    warp = _fbm_periodic(uu, vv, 1.2)
    vein = np.exp(-np.abs(np.sin((uu * 2.0 + vv * 2.0 + warp * 0.55) * math.pi)) * 9.5)
    vein2 = np.exp(-np.abs(np.sin((uu * 3.0 - vv * 2.0 + warp * 0.40) * math.pi)) * 14.0)
    edge = np.minimum(np.minimum(uu, 1.0 - uu), np.minimum(vv, 1.0 - vv))
    brass = (edge > 0.032) & (edge < 0.048)
    r = np.clip(0.955 - 0.09 * vein - 0.05 * vein2, 0.74, 0.98)
    g = np.clip(0.942 - 0.12 * vein - 0.07 * vein2, 0.68, 0.97)
    b = np.clip(0.915 - 0.18 * vein - 0.10 * vein2, 0.58, 0.95)
    alb = np.stack((r, g, b), axis=-1)
    alb[brass] = np.array([0.86, 0.73, 0.42], dtype=np.float32)
    hmap = np.where(brass, 0.84, 0.78 - 0.05 * vein).astype(np.float32)
    orm = np.stack(
        (np.full_like(uu, 0.96), np.where(brass, 0.22, 0.20 + 0.08 * vein), np.where(brass, 0.82, 0.02)), axis=-1
    )
    return (
        np.clip(alb * 255.0, 0, 255).astype(np.uint8),
        _height_to_normal(hmap, 1.5),
        np.clip(orm * 255.0, 0, 255).astype(np.uint8),
    )


def _make_palace_boiserie_marble(
    uu: np.ndarray, vv: np.ndarray, size: int, ref_dir: Path | None
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """皇室奶油白抛光大理石护墙板（优先吃 AI 母板，零深灰砖缝，保留古典金线浮雕）。"""
    ref = _load_ref_square(ref_dir, "tex_palace_boiserie_wall.jpg", size)
    if ref is not None:
        luma = 0.299 * ref[..., 0] + 0.587 * ref[..., 1] + 0.114 * ref[..., 2]
        gold_mask = ((ref[..., 0] - ref[..., 2]) > 0.11) & (luma < 0.86)
        hmap = np.clip(0.55 + 0.30 * luma + np.where(gold_mask, 0.18, 0.0), 0.1, 1.0).astype(np.float32)
        ao = np.clip(0.76 + 0.24 * luma, 0.60, 1.0)
        rough = np.where(gold_mask, 0.24, np.clip(0.36 + 0.12 * (1.0 - luma), 0.32, 0.52))
        metal = np.where(gold_mask, 0.82, 0.02)
        orm = np.stack((ao, rough, metal), axis=-1)
        return (
            np.clip(ref * 255.0, 0, 255).astype(np.uint8),
            _height_to_normal(hmap, 2.2),
            np.clip(orm * 255.0, 0, 255).astype(np.uint8),
        )
    warp = _fbm_periodic(uu, vv, 2.5)
    vein = np.exp(-np.abs(np.sin((uu * 2.0 + vv + warp * 0.45) * math.pi)) * 12.0)
    edge = np.minimum(np.minimum(uu, 1.0 - uu), np.minimum(vv, 1.0 - vv))
    gold_trim = ((edge > 0.045) & (edge < 0.068)) | ((edge > 0.095) & (edge < 0.108))
    r = np.clip(0.95 - 0.04 * vein, 0.84, 0.97)
    g = np.clip(0.93 - 0.05 * vein, 0.80, 0.96)
    b = np.clip(0.89 - 0.06 * vein, 0.74, 0.93)
    alb = np.stack((r, g, b), axis=-1)
    alb[gold_trim] = np.array([0.88, 0.74, 0.40], dtype=np.float32)
    hmap = np.where(gold_trim, 0.92, 0.72 - 0.03 * vein).astype(np.float32)
    orm = np.stack(
        (np.where(gold_trim, 0.94, 0.92), np.where(gold_trim, 0.24, 0.38), np.where(gold_trim, 0.84, 0.02)), axis=-1
    )
    return (
        np.clip(alb * 255.0, 0, 255).astype(np.uint8),
        _height_to_normal(hmap, 2.0),
        np.clip(orm * 255.0, 0, 255).astype(np.uint8),
    )


def _make_ivory_gilded_trim(uu: np.ndarray, vv: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """象牙白法式烤漆与微细描金木饰（用于宫廷沙龙椅、王座底座与白金宴会桌）。"""
    wave = 0.5 + 0.5 * np.sin(uu * 24.0 * math.pi + 1.2 * _fbm_periodic(uu, vv, 3.1))
    edge = np.minimum(np.minimum(uu, 1.0 - uu), np.minimum(vv, 1.0 - vv))
    gold = (edge > 0.03) & (edge < 0.06)
    alb = np.stack((0.92 + 0.03 * wave, 0.89 + 0.03 * wave, 0.82 + 0.03 * wave), axis=-1)
    alb[gold] = np.array([0.90, 0.76, 0.40], dtype=np.float32)
    hmap = np.where(gold, 0.88, 0.72 + 0.05 * wave).astype(np.float32)
    orm = np.stack((np.full_like(uu, 0.92), np.where(gold, 0.22, 0.38), np.where(gold, 0.85, 0.04)), axis=-1)
    return (
        np.clip(alb * 255.0, 0, 255).astype(np.uint8),
        _height_to_normal(hmap, 1.8),
        np.clip(orm * 255.0, 0, 255).astype(np.uint8),
    )


def _make_royal_brocade_tapestry(uu: np.ndarray, vv: np.ndarray) -> np.ndarray:
    """皇室绯红/象牙金线织锦纹章挂毯。"""
    weave = 0.025 * np.sin(uu * 140.0 * math.pi) * np.sin(vv * 140.0 * math.pi)
    border = (uu < 0.085) | (uu > 0.915) | (vv < 0.055) | (vv > 0.945)
    inner = ((np.abs(uu - 0.13) < 0.015) | (np.abs(uu - 0.87) < 0.015)) & (vv > 0.09) & (vv < 0.91)
    dx, dy = (uu - 0.5) * 2.0, (vv - 0.48) * 2.4
    r, ang = np.hypot(dx, dy), np.arctan2(dy, dx)
    star = (r < 0.38 + 0.12 * np.cos(ang * 8.0)) & (r > 0.24 + 0.08 * np.cos(ang * 8.0))
    crest = (r < 0.17) | star
    bg = np.stack((0.56 + weave, 0.12 + weave, 0.16 + weave), axis=-1)
    gold = np.stack((0.95 + weave, 0.80 + weave, 0.42 + weave), axis=-1)
    out = np.where((border | inner | crest)[..., None], gold, bg)
    return np.clip(out * 255.0, 0, 255).astype(np.uint8)


def _make_palace_crystal_glass(uu: np.ndarray, vv: np.ndarray) -> np.ndarray:
    """清透金丝窗格宫廷水晶玻璃。"""
    g1 = np.abs(np.sin(uu * 4.0 * math.pi)) < 0.032
    g2 = np.abs(np.sin(vv * 8.0 * math.pi)) < 0.028
    frame = (uu < 0.04) | (uu > 0.96) | (vv < 0.035) | (vv > 0.965)
    r = 0.92 + 0.06 * (1.0 - vv)
    g = 0.94 + 0.05 * (1.0 - vv)
    b = 0.97 - 0.03 * vv
    out = np.stack((r, g, b), axis=-1)
    out[g1 | g2 | frame] = np.array([0.84, 0.70, 0.38], dtype=np.float32)
    return np.clip(out * 255.0, 0, 255).astype(np.uint8)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", type=Path, default=Path(__file__).resolve().parent / "textures")
    ap.add_argument("--size", type=int, default=1024)
    args = ap.parse_args()
    files = generate_castle_textures(args.out_dir.resolve(), size=args.size)
    print(f"CASTLE_TEXTURES_READY: count={len(files)} size={args.size} dir={args.out_dir.resolve()}")
