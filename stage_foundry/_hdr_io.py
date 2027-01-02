"""Radiance .hdr (RGBE) 游程解码、自适应色调映射与纯 NumPy PNG 编码器。

流水线：§0 常量 -> §1 decode_radiance_hdr() / tonemap_hdr_to_png() -> §2 _encode_png_rgb()
"""
from __future__ import annotations

import struct
import zlib

import numpy as np

# §0 常量 ---------------------------------------------------------------------
_PNG_SIG = b"\x89PNG\r\n\x1a\n"


# §1 公开解码与色调映射入口 ---------------------------------------------------
def decode_radiance_hdr(raw: bytes) -> np.ndarray:
    """纯 Python + NumPy 解码 Radiance .hdr（支持标准 RLE 与非压缩 RGBE 扫描线）。"""
    pos = raw.find(b"\n\n")
    if pos < 0:
        raise ValueError("HDR_BAD_HEADER: 缺少 Radiance 头部空行分隔")
    pos += 2
    nl = raw.find(b"\n", pos)
    if nl < 0:
        raise ValueError("HDR_BAD_HEADER: 缺少分辨率行换行符")
    res_line = raw[pos:nl].decode("ascii").strip().split()
    if len(res_line) != 4 or res_line[0] not in ("-Y", "+Y") or res_line[2] not in ("+X", "-X"):
        raise ValueError(f"HDR_BAD_RESOLUTION: {res_line!r}")
    h, w = int(res_line[1]), int(res_line[3])
    if not (0 < h <= 8192 and 0 < w <= 8192):
        raise ValueError(f"HDR_BAD_RESOLUTION: 超出安全尺寸 ({w}x{h})")
    idx = nl + 1
    rgbe = np.empty((h, w, 4), dtype=np.uint8)
    for y in range(h):
        if idx + 4 <= len(raw) and raw[idx] == 2 and raw[idx + 1] == 2 and ((raw[idx + 2] << 8) | raw[idx + 3]) == w:
            idx += 4
            for ch in range(4):
                x = 0
                while x < w:
                    if idx >= len(raw):
                        raise ValueError("HDR_TRUNCATED: RLE 扫描线越界")
                    code = raw[idx]
                    idx += 1
                    if code == 0:
                        raise ValueError("HDR_MALFORMED_RLE: RLE 计数为 0")
                    if code > 128:
                        cnt = code - 128
                        if x + cnt > w or idx >= len(raw):
                            raise ValueError("HDR_MALFORMED_RLE: 重复段越界")
                        rgbe[y, x : x + cnt, ch] = raw[idx]
                        idx += 1
                    else:
                        cnt = code
                        if x + cnt > w or idx + cnt > len(raw):
                            raise ValueError("HDR_MALFORMED_RLE: 字面段越界")
                        rgbe[y, x : x + cnt, ch] = np.frombuffer(raw, dtype=np.uint8, count=cnt, offset=idx)
                        idx += cnt
                    x += cnt
        else:
            row = np.frombuffer(raw, dtype=np.uint8, count=w * 4, offset=idx).reshape((w, 4))
            rgbe[y] = row
            idx += w * 4
    exp = rgbe[..., 3].astype(np.int32)
    scale = np.where(exp > 0, np.ldexp(1.0, exp - 136), 0.0).astype(np.float32)
    return rgbe[..., :3].astype(np.float32) * scale[..., None]


def tonemap_hdr_to_png(rgb_lin: np.ndarray, *, target_w: int = 1024) -> bytes:
    """将线性 HDR 辐射度图按 P90 自适应 Reinhard + sRGB Gamma 压缩并编码为 PNG 字节。"""
    luma = 0.2126 * rgb_lin[..., 0] + 0.7152 * rgb_lin[..., 1] + 0.0722 * rgb_lin[..., 2]
    p90 = float(np.percentile(luma, 90)) if luma.size else 1.0
    exposure = 0.85 / max(0.15, p90)
    mapped = (rgb_lin * exposure) / (1.0 + rgb_lin * exposure)
    srgb = np.clip(np.power(np.clip(mapped, 0.0, 1.0), 1.0 / 2.2) * 255.0, 0, 255).astype(np.uint8)
    h, w, _ = srgb.shape
    if w != target_w:
        th = max(2, int(round(h * target_w / w)))
        yi = np.linspace(0, h - 1, th).astype(np.int32)
        xi = np.linspace(0, w - 1, target_w).astype(np.int32)
        srgb = srgb[yi][:, xi]
    return _encode_png_rgb(srgb)


# §2 底层 PNG 编码算子 --------------------------------------------------------
def _encode_png_rgb(rgb: np.ndarray) -> bytes:
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[y].tobytes() for y in range(h))

    def _chk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return _PNG_SIG + _chk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + _chk(b"IDAT", zlib.compress(raw, 6)) + _chk(b"IEND", b"")
