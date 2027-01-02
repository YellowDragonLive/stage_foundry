"""纯 Python 零外部依赖 glTF 2.0 UV 与内嵌 PBR 贴图打包器（1.0m 真米制）。

器官定位：扩展 GlbSceneBuilder，支持 TEXCOORD_0 (VEC2 float32)、PNG/JPEG 二进制贴图内嵌、
标准 PBR 通道（baseColor/normal/metallicRoughness ORM/occlusion/emissive）与世界米制 UV 算子。

流水线索引：
  §0 受控规则表：glTF 采样器常量、MIME 探测规则与默认平铺米数
  §1 公开主干编排：TexturedGlbBuilder（贴图去重内嵌、PBR 材质、UV 网格与原子写盘）
  §2 底层 UV 与几何算子：Box Triplanar、圆柱环绕、圆盘 0..1、尖拱窗 0..1 与带 UV 原语
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import struct
from typing import Any

import numpy as np

from stage_foundry.glb_builder_core import (
    CHUNK_BIN, CHUNK_JSON, COMPONENT_FLOAT, GLB_MAGIC, GLB_VERSION,
    GlbSceneBuilder, TARGET_ARRAY_BUFFER, _build_box_arrays,
)

# §0 受控规则表 ---------------------------------------------------------------
WRAP_REPEAT = 10497
WRAP_CLAMP = 33071
FILTER_LINEAR = 9729
FILTER_LINEAR_MIPMAP_LINEAR = 9987
DEFAULT_TILE_M = 2.0
TEX_SEARCH_EXTS = (".png", ".jpg", ".jpeg")
MIME_BY_SUFFIX = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


# §1 公开主干编排类 -----------------------------------------------------------
class TexturedGlbBuilder(GlbSceneBuilder):
    """支持 TEXCOORD_0 与内嵌 PNG/JPEG PBR 贴图的 glTF 2.0 装配器。"""

    def __init__(self, generator: str = "stage_foundry.glb_uv_pack.v1") -> None:
        super().__init__(generator=generator)
        self.samplers: list[dict[str, int]] = []
        self._sampler_cache: dict[tuple[int, int, int, int], int] = {}
        self.images: list[dict[str, Any]] = []
        self.textures: list[dict[str, Any]] = []
        self._img_cache: dict[bytes, int] = {}
        self._tex_cache: dict[tuple[bytes, int], int] = {}

    def add_sampler(
        self, *, wrap_s: int = WRAP_REPEAT, wrap_t: int = WRAP_REPEAT,
        mag_filter: int = FILTER_LINEAR, min_filter: int = FILTER_LINEAR_MIPMAP_LINEAR,
    ) -> int:
        key = (int(wrap_s), int(wrap_t), int(mag_filter), int(min_filter))
        if key in self._sampler_cache:
            return self._sampler_cache[key]
        idx = len(self.samplers)
        self.samplers.append({"magFilter": key[2], "minFilter": key[3], "wrapS": key[0], "wrapT": key[1]})
        self._sampler_cache[key] = idx
        return idx

    def add_image_bytes(self, raw: bytes, *, mime_type: str | None = None, name: str | None = None) -> int:
        digest = hashlib.sha256(raw).digest()
        if digest in self._img_cache:
            return self._img_cache[digest]
        entry: dict[str, Any] = {"bufferView": self._append_raw_buffer_view(raw), "mimeType": mime_type or _detect_mime(raw)}
        if name:
            entry["name"] = name
        idx = len(self.images)
        self.images.append(entry)
        self._img_cache[digest] = idx
        return idx

    def add_texture(
        self, source: Path | str | bytes, *, wrap_s: int = WRAP_REPEAT, wrap_t: int = WRAP_REPEAT,
        mag_filter: int = FILTER_LINEAR, min_filter: int = FILTER_LINEAR_MIPMAP_LINEAR,
        mime_type: str | None = None, name: str | None = None,
    ) -> int:
        if isinstance(source, (bytes, bytearray)):
            raw, mime, tname = bytes(source), mime_type or _detect_mime(source), name
        else:
            p = Path(source)
            raw = p.read_bytes()
            mime = mime_type or MIME_BY_SUFFIX.get(p.suffix.lower()) or _detect_mime(raw)
            tname = name or p.stem
        digest = hashlib.sha256(raw).digest()
        s_idx = self.add_sampler(wrap_s=wrap_s, wrap_t=wrap_t, mag_filter=mag_filter, min_filter=min_filter)
        if (digest, s_idx) in self._tex_cache:
            return self._tex_cache[(digest, s_idx)]
        img_idx = self.add_image_bytes(raw, mime_type=mime, name=tname)
        entry: dict[str, Any] = {"sampler": s_idx, "source": img_idx}
        if tname:
            entry["name"] = tname
        t_idx = len(self.textures)
        self.textures.append(entry)
        self._tex_cache[(digest, s_idx)] = t_idx
        return t_idx

    def add_material(
        self, name: str, base_rgba: tuple[float, float, float, float], *,
        roughness: float = 0.6, metallic: float = 0.06, emissive_rgb: tuple[float, float, float] | None = None,
        alpha_mode: str | None = None, double_sided: bool = False,
        base_color_tex: int | None = None, normal_tex: int | None = None, normal_scale: float = 1.0,
        metallic_roughness_tex: int | None = None, occlusion_tex: int | None = None,
        occlusion_strength: float = 1.0, emissive_tex: int | None = None,
    ) -> int:
        if name in self._mat_index:
            return self._mat_index[name]
        eff_em = (1.0, 1.0, 1.0) if (emissive_tex is not None and emissive_rgb is None) else emissive_rgb
        idx = super().add_material(
            name, base_rgba, roughness=roughness, metallic=metallic,
            emissive_rgb=eff_em, alpha_mode=alpha_mode, double_sided=double_sided,
        )
        mat = self.materials[idx]
        pbr = mat["pbrMetallicRoughness"]
        if base_color_tex is not None:
            pbr["baseColorTexture"] = {"index": int(base_color_tex)}
        if metallic_roughness_tex is not None:
            pbr["metallicRoughnessTexture"] = {"index": int(metallic_roughness_tex)}
        if normal_tex is not None:
            mat["normalTexture"] = {"index": int(normal_tex), "scale": round(float(normal_scale), 4)}
        if occlusion_tex is not None:
            mat["occlusionTexture"] = {"index": int(occlusion_tex), "strength": round(float(occlusion_strength), 4)}
        if emissive_tex is not None:
            mat["emissiveTexture"] = {"index": int(emissive_tex)}
        return idx

    def add_box_mesh(
        self, name: str, size_xyz: tuple[float, float, float], mat_idx: int,
        *, center_offset: tuple[float, float, float] = (0.0, 0.0, 0.0), tile_m: float = DEFAULT_TILE_M,
    ) -> int:
        return self.merge_meshes_into_single(name, [make_uv_box_part(size_xyz, center_offset, mat_idx, tile_m=tile_m)])

    def add_cylinder_mesh(
        self, name: str, radius_top: float, radius_bot: float, height: float, mat_idx: int,
        *, radial_segs: int = 32, center_offset: tuple[float, float, float] = (0.0, 0.0, 0.0), tile_m: float = DEFAULT_TILE_M,
    ) -> int:
        return self.merge_meshes_into_single(
            name, [make_uv_cyl_part(radius_top, radius_bot, height, center_offset, mat_idx, segs=radial_segs, tile_m=tile_m)]
        )

    def merge_meshes_into_single(
        self, name: str, parts: list[tuple[Any, ...]], *, default_tile_m: float = DEFAULT_TILE_M,
    ) -> int:
        """支持 5 元组 (pos, nrm, uv, ind, mat) 与 4 元组 (pos, nrm, ind, mat) 自动补齐 TEXCOORD_0。"""
        prims: list[dict[str, Any]] = []
        for part in parts:
            if len(part) == 5:
                pos, nrm, uv, ind, mat_idx = part
            else:
                pos, nrm, ind, mat_idx = part
                uv = box_triplanar_uv(pos, nrm, default_tile_m)
            prims.append({
                "attributes": {
                    "POSITION": self._append_vec3_accessor(pos),
                    "NORMAL": self._append_vec3_accessor(nrm),
                    "TEXCOORD_0": self._append_vec2_accessor(uv),
                },
                "indices": self._append_index_accessor(ind),
                "material": int(mat_idx),
            })
        m_idx = len(self.meshes)
        self.meshes.append({"name": name, "primitives": prims})
        return m_idx

    def write_glb(self, out_path: Path) -> dict[str, Any]:
        out_p = Path(out_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        while len(self._bin) % 4 != 0:
            self._bin.append(0)
        doc: dict[str, Any] = {
            "asset": {"version": "2.0", "generator": self.generator},
            "scene": 0, "scenes": [{"name": "StageScene", "nodes": self.root_nodes}],
            "nodes": self.nodes, "materials": self.materials, "meshes": self.meshes,
            "buffers": [{"byteLength": len(self._bin)}], "bufferViews": self.buffer_views, "accessors": self.accessors,
        }
        if self.samplers:
            doc["samplers"] = self.samplers
        if self.images:
            doc["images"] = self.images
        if self.textures:
            doc["textures"] = self.textures
        jb = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        jb += b" " * ((4 - (len(jb) % 4)) % 4)
        total = 12 + 8 + len(jb) + 8 + len(self._bin)
        blob = (
            struct.pack("<4sII", GLB_MAGIC, GLB_VERSION, total)
            + struct.pack("<I4s", len(jb), CHUNK_JSON) + jb
            + struct.pack("<I4s", len(self._bin), CHUNK_BIN) + bytes(self._bin)
        )
        tmp_p = out_p.with_name(f"{out_p.name}.{os.getpid()}.tmp")
        tmp_p.write_bytes(blob)
        os.replace(tmp_p, out_p)
        return {
            "path": str(out_p), "bytes": total, "nodes": len(self.nodes),
            "meshes": len(self.meshes), "images": len(self.images), "textures": len(self.textures),
        }

    def _append_vec2_accessor(self, arr: np.ndarray) -> int:
        f32 = np.ascontiguousarray(arr, dtype="<f4")
        bv_idx = self._append_buffer_view(f32.tobytes(), TARGET_ARRAY_BUFFER)
        idx = len(self.accessors)
        self.accessors.append({
            "bufferView": bv_idx, "componentType": COMPONENT_FLOAT, "count": int(f32.shape[0]), "type": "VEC2",
            "min": [round(float(x), 6) for x in f32.min(axis=0)], "max": [round(float(x), 6) for x in f32.max(axis=0)],
        })
        return idx

    def _append_raw_buffer_view(self, raw: bytes) -> int:
        while len(self._bin) % 4 != 0:
            self._bin.append(0)
        off = len(self._bin)
        self._bin.extend(raw)
        idx = len(self.buffer_views)
        self.buffer_views.append({"buffer": 0, "byteOffset": off, "byteLength": len(raw)})
        return idx


# §2 底层世界米制 UV 与带 UV 几何算子 -----------------------------------------
def _detect_mime(raw: bytes | bytearray) -> str:
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    return "image/jpeg" if raw[:3] == b"\xff\xd8\xff" else "image/png"


def resolve_texture_file(tex_dir: Path | str, stem: str) -> Path | None:
    """按 .png -> .jpg -> .jpeg 顺序自动探测贴图文件。"""
    base = Path(tex_dir)
    for ext in TEX_SEARCH_EXTS:
        cand = base / f"{stem}{ext}"
        if cand.is_file():
            return cand
    return None


def box_triplanar_uv(pos: np.ndarray, nrm: np.ndarray, tile_m: float = DEFAULT_TILE_M) -> np.ndarray:
    """世界米制 Box Triplanar UV（按法线主轴投影，每张贴图覆盖 tile_m 米）。"""
    inv_t = 1.0 / max(1e-4, float(tile_m))
    p, n = np.asarray(pos, dtype=np.float32), np.asarray(nrm, dtype=np.float32)
    an = np.abs(n)
    dx = (an[:, 0] >= an[:, 1]) & (an[:, 0] >= an[:, 2])
    dy = (~dx) & (an[:, 1] >= an[:, 2])
    dz = (~dx) & (~dy)
    uv = np.empty((p.shape[0], 2), dtype=np.float32)
    if np.any(dx):
        uv[dx, 0], uv[dx, 1] = p[dx, 2] * np.where(n[dx, 0] >= 0.0, -1.0, 1.0) * inv_t, -p[dx, 1] * inv_t
    if np.any(dy):
        uv[dy, 0], uv[dy, 1] = p[dy, 0] * inv_t, p[dy, 2] * inv_t
    if np.any(dz):
        uv[dz, 0], uv[dz, 1] = p[dz, 0] * np.where(n[dz, 2] >= 0.0, 1.0, -1.0) * inv_t, -p[dz, 1] * inv_t
    return uv


def cylinder_wrap_uv(
    pos: np.ndarray, nrm: np.ndarray, center_xz: tuple[float, float] = (0.0, 0.0),
    radius: float = 0.4, tile_m: float = DEFAULT_TILE_M,
) -> np.ndarray:
    """圆柱世界米制环绕 UV（侧面按弧长/tile_m 环绕，顶底盖平面投影）。"""
    inv_t = 1.0 / max(1e-4, float(tile_m))
    p, n = np.asarray(pos, dtype=np.float32), np.asarray(nrm, dtype=np.float32)
    dx, dz = p[:, 0] - float(center_xz[0]), p[:, 2] - float(center_xz[1])
    uv = np.empty((p.shape[0], 2), dtype=np.float32)
    cap = np.abs(n[:, 1]) > 0.7
    side = ~cap
    if np.any(side):
        th = np.arctan2(dz[side], dx[side])
        uv[side, 0] = (np.where(th < 0.0, th + 2.0 * math.pi, th) * max(0.05, float(radius))) * inv_t
        uv[side, 1] = -p[side, 1] * inv_t
    if np.any(cap):
        uv[cap, 0], uv[cap, 1] = dx[cap] * inv_t, dz[cap] * inv_t
    return uv


def disc_planar_uv(
    pos: np.ndarray, center_xy: tuple[float, float] = (0.0, 0.0), radius: float = 1.0, *, flip_v: bool = False,
) -> np.ndarray:
    """圆盘 0..1 平面 UV：(0.5 + 0.5*x/R, 0.5 + 0.5*y/R)，与 1:1 玫瑰窗贴图对齐。"""
    p = np.asarray(pos, dtype=np.float32)
    inv_r = 0.5 / max(1e-5, float(radius))
    u = 0.5 + (p[:, 0] - float(center_xy[0])) * inv_r
    v = 0.5 + (p[:, 1] - float(center_xy[1])) * (-inv_r if flip_v else inv_r)
    return np.clip(np.column_stack((u, v)).astype(np.float32), 0.0, 1.0)


def lancet_planar_uv(
    pos: np.ndarray, center_u: float, base_y: float, width: float, height: float, *, axis: str = "z",
) -> np.ndarray:
    """尖拱窗 0..1 平面 UV（Z 朝向圣坛窗 / X 朝向高窗，v=0 对齐拱顶）。"""
    p = np.asarray(pos, dtype=np.float32)
    u = 0.5 + ((p[:, 0] if axis == "z" else p[:, 2]) - float(center_u)) / max(1e-5, float(width))
    v = 1.0 - (p[:, 1] - float(base_y)) / max(1e-5, float(height))
    return np.clip(np.column_stack((u, v)).astype(np.float32), 0.0, 1.0)


def make_uv_box_part(
    size_xyz: tuple[float, float, float], center_offset: tuple[float, float, float], mat_idx: int, *, tile_m: float = DEFAULT_TILE_M,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, int]:
    pos, nrm, ind = _build_box_arrays(size_xyz, center_offset)
    return pos, nrm, box_triplanar_uv(pos, nrm, tile_m), ind, mat_idx


def make_uv_cyl_part(
    r_top: float, r_bot: float, height: float, center_offset: tuple[float, float, float], mat_idx: int,
    *, segs: int = 24, tile_m: float = DEFAULT_TILE_M,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, int]:
    """生成单调无接缝圆柱环绕 UV 的圆柱子部件。"""
    n_seg, hy, (ox, oy, oz) = max(6, int(segs)), height * 0.5, center_offset
    inv_t, r_avg = 1.0 / max(1e-4, float(tile_m)), max(0.05, 0.5 * (r_top + r_bot))
    slope_y = (r_bot - r_top) / max(1e-6, height)
    inv_len = 1.0 / math.hypot(1.0, slope_y)
    verts, norms, uvs, idxs = [], [], [], []
    for i in range(n_seg):
        for ang in ((2.0 * math.pi * i) / n_seg, (2.0 * math.pi * (i + 1)) / n_seg):
            ca, sa = math.cos(ang), math.sin(ang)
            nv, uc = (ca * inv_len, slope_y * inv_len, sa * inv_len), (ang * r_avg) * inv_t
            verts.extend(((r_top * ca + ox, hy + oy, r_top * sa + oz), (r_bot * ca + ox, -hy + oy, r_bot * sa + oz)))
            norms.extend((nv, nv))
            uvs.extend(((uc, -(hy + oy) * inv_t), (uc, -(-hy + oy) * inv_t)))
        b = i * 4
        idxs.extend((b, b + 1, b + 2, b + 2, b + 1, b + 3))
    for is_top, r_c, y_c, ny_c in ((True, r_top, hy + oy, 1.0), (False, r_bot, -hy + oy, -1.0)):
        c_i = len(verts)
        verts.append((ox, y_c, oz)); norms.append((0.0, ny_c, 0.0)); uvs.append((0.0, 0.0))
        for i in range(n_seg):
            ang = (2.0 * math.pi * i) / n_seg
            dx, dz = r_c * math.cos(ang), r_c * math.sin(ang)
            verts.append((dx + ox, y_c, dz + oz)); norms.append((0.0, ny_c, 0.0)); uvs.append((dx * inv_t, dz * inv_t))
        for i in range(n_seg):
            i0, i1 = c_i + 1 + i, c_i + 1 + ((i + 1) % n_seg)
            idxs.extend((c_i, i1, i0) if is_top else (c_i, i0, i1))
    return (
        np.array(verts, dtype=np.float32), np.array(norms, dtype=np.float32),
        np.array(uvs, dtype=np.float32), np.array(idxs, dtype=np.uint32), mat_idx,
    )
