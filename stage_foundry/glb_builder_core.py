"""纯 Python 零依赖 1.0m 真米制 glTF 2.0 (.glb) 几何装配器（无 Blender 环境下直接生成标准可探针舞台）。

器官定位：为 stage-foundry init 新建舞台与竹轩标杆包提供纯标准库 + NumPy 的二进制 glTF 2.0 写入核，
严格保持 PROP_* 节点局部枢轴（零世界原点烘焙），并支持 MOUNT_* / SCREEN_* 子节点层级导出。

流水线索引：
  §0 受控规则表：glTF 2.0 二进制魔数、Accessor 类型常量与默认分段精度
  §1 公开主干编排：GlbSceneBuilder（材质、层级节点、圆柱/方盒/圆环网格装配与 .glb 原子落盘）
  §2 底层几何算子：法线与三角索引缓冲构建、欧拉角转四元数与 4 字节块对齐
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import struct
from typing import Any

import numpy as np

# ==============================================================================
# §0 受控规则表
# ==============================================================================

GLB_MAGIC = b"glTF"
GLB_VERSION = 2
CHUNK_JSON = b"JSON"
CHUNK_BIN = b"BIN\x00"
COMPONENT_FLOAT = 5126
COMPONENT_UINT32 = 5125
TARGET_ARRAY_BUFFER = 34962
TARGET_ELEMENT_ARRAY_BUFFER = 34963


# ==============================================================================
# §1 公开主干编排类
# ==============================================================================

class GlbSceneBuilder:
    """轻量级 1.0m 真米制 glTF 2.0 (Y-up) 场景层级与二进制缓冲装配器。"""

    def __init__(self, generator: str = "stage_foundry.glb_builder_core.v0.2") -> None:
        self.generator = generator
        self.materials: list[dict[str, Any]] = []
        self._mat_index: dict[str, int] = {}
        self.meshes: list[dict[str, Any]] = []
        self.nodes: list[dict[str, Any]] = []
        self.root_nodes: list[int] = []
        self.buffer_views: list[dict[str, Any]] = []
        self.accessors: list[dict[str, Any]] = []
        self._bin = bytearray()

    def add_material(
        self,
        name: str,
        base_rgba: tuple[float, float, float, float],
        *,
        roughness: float = 0.6,
        metallic: float = 0.06,
        emissive_rgb: tuple[float, float, float] | None = None,
        alpha_mode: str | None = None,
        double_sided: bool = False,
    ) -> int:
        if name in self._mat_index:
            return self._mat_index[name]
        mat: dict[str, Any] = {
            "name": name,
            "pbrMetallicRoughness": {
                "baseColorFactor": [round(float(c), 5) for c in base_rgba],
                "roughnessFactor": round(float(roughness), 4),
                "metallicFactor": round(float(metallic), 4),
            },
        }
        if emissive_rgb is not None:
            mat["emissiveFactor"] = [round(float(c), 5) for c in emissive_rgb]
        if alpha_mode in ("OPAQUE", "MASK", "BLEND"):
            mat["alphaMode"] = alpha_mode
        if double_sided:
            mat["doubleSided"] = True
        idx = len(self.materials)
        self.materials.append(mat)
        self._mat_index[name] = idx
        return idx

    def add_node(
        self,
        name: str,
        *,
        translation: tuple[float, float, float] = (0.0, 0.0, 0.0),
        rot_y_deg: float = 0.0,
        scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
        mesh_idx: int | None = None,
        parent_idx: int | None = None,
    ) -> int:
        node: dict[str, Any] = {"name": name}
        if any(abs(v) > 1e-7 for v in translation):
            node["translation"] = [round(float(v), 6) for v in translation]
        if abs(rot_y_deg) > 1e-6:
            half = math.radians(rot_y_deg) * 0.5
            node["rotation"] = [0.0, round(math.sin(half), 7), 0.0, round(math.cos(half), 7)]
        if any(abs(v - 1.0) > 1e-6 for v in scale):
            node["scale"] = [round(float(v), 6) for v in scale]
        if mesh_idx is not None:
            node["mesh"] = mesh_idx
        idx = len(self.nodes)
        self.nodes.append(node)
        if parent_idx is None:
            self.root_nodes.append(idx)
        else:
            self.nodes[parent_idx].setdefault("children", []).append(idx)
        return idx

    def add_box_mesh(
        self,
        name: str,
        size_xyz: tuple[float, float, float],
        mat_idx: int,
        *,
        center_offset: tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> int:
        pos, nrm, ind = _build_box_arrays(size_xyz, center_offset)
        return self._register_mesh(name, pos, nrm, ind, mat_idx)

    def add_cylinder_mesh(
        self,
        name: str,
        radius_top: float,
        radius_bot: float,
        height: float,
        mat_idx: int,
        *,
        radial_segs: int = 32,
        center_offset: tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> int:
        pos, nrm, ind = _build_cylinder_arrays(radius_top, radius_bot, height, radial_segs, center_offset)
        return self._register_mesh(name, pos, nrm, ind, mat_idx)

    def merge_meshes_into_single(
        self,
        name: str,
        parts: list[tuple[np.ndarray, np.ndarray, np.ndarray, int]],
    ) -> int:
        """将同一道具局部坐标系下的多材质子几何组装成单个多 Primitive glTF Mesh（保持局部枢轴零偏移）。"""
        prims: list[dict[str, Any]] = []
        for pos, nrm, ind, mat_idx in parts:
            pos_acc = self._append_vec3_accessor(pos)
            nrm_acc = self._append_vec3_accessor(nrm)
            ind_acc = self._append_index_accessor(ind)
            prims.append({"attributes": {"POSITION": pos_acc, "NORMAL": nrm_acc}, "indices": ind_acc, "material": mat_idx})
        m_idx = len(self.meshes)
        self.meshes.append({"name": name, "primitives": prims})
        return m_idx

    def write_glb(self, out_path: Path) -> dict[str, Any]:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        while len(self._bin) % 4 != 0:
            self._bin.append(0)
        gltf_doc: dict[str, Any] = {
            "asset": {"version": "2.0", "generator": self.generator},
            "scene": 0,
            "scenes": [{"name": "StageScene", "nodes": self.root_nodes}],
            "nodes": self.nodes,
            "materials": self.materials,
            "meshes": self.meshes,
            "buffers": [{"byteLength": len(self._bin)}],
            "bufferViews": self.buffer_views,
            "accessors": self.accessors,
        }
        json_bytes = json.dumps(gltf_doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        pad_json = (4 - (len(json_bytes) % 4)) % 4
        if pad_json:
            json_bytes += b" " * pad_json
        total_len = 12 + 8 + len(json_bytes) + 8 + len(self._bin)
        header = struct.pack("<4sII", GLB_MAGIC, GLB_VERSION, total_len)
        c0 = struct.pack("<I4s", len(json_bytes), CHUNK_JSON)
        c1 = struct.pack("<I4s", len(self._bin), CHUNK_BIN)
        out_path.write_bytes(header + c0 + json_bytes + c1 + bytes(self._bin))
        return {"path": str(out_path), "bytes": total_len, "nodes": len(self.nodes), "meshes": len(self.meshes)}

    def _register_mesh(self, name: str, pos: np.ndarray, nrm: np.ndarray, ind: np.ndarray, mat_idx: int) -> int:
        return self.merge_meshes_into_single(name, [(pos, nrm, ind, mat_idx)])

    def _append_vec3_accessor(self, arr: np.ndarray) -> int:
        f32 = np.ascontiguousarray(arr, dtype="<f4")
        bv_idx = self._append_buffer_view(f32.tobytes(), TARGET_ARRAY_BUFFER)
        mins = [round(float(x), 6) for x in f32.min(axis=0)]
        maxs = [round(float(x), 6) for x in f32.max(axis=0)]
        acc_idx = len(self.accessors)
        self.accessors.append({
            "bufferView": bv_idx,
            "componentType": COMPONENT_FLOAT,
            "count": int(f32.shape[0]),
            "type": "VEC3",
            "min": mins,
            "max": maxs,
        })
        return acc_idx

    def _append_index_accessor(self, arr: np.ndarray) -> int:
        u32 = np.ascontiguousarray(arr, dtype="<u4").reshape(-1)
        bv_idx = self._append_buffer_view(u32.tobytes(), TARGET_ELEMENT_ARRAY_BUFFER)
        acc_idx = len(self.accessors)
        self.accessors.append({
            "bufferView": bv_idx,
            "componentType": COMPONENT_UINT32,
            "count": int(u32.shape[0]),
            "type": "SCALAR",
        })
        return acc_idx

    def _append_buffer_view(self, raw: bytes, target: int) -> int:
        while len(self._bin) % 4 != 0:
            self._bin.append(0)
        off = len(self._bin)
        self._bin.extend(raw)
        bv_idx = len(self.buffer_views)
        self.buffer_views.append({"buffer": 0, "byteOffset": off, "byteLength": len(raw), "target": target})
        return bv_idx


# ==============================================================================
# §2 底层几何算子（Y-up 真米制局部网格构造）
# ==============================================================================

def make_box_part(
    size_xyz: tuple[float, float, float],
    center_offset: tuple[float, float, float],
    mat_idx: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    pos, nrm, ind = _build_box_arrays(size_xyz, center_offset)
    return pos, nrm, ind, mat_idx


def make_cyl_part(
    r_top: float,
    r_bot: float,
    height: float,
    center_offset: tuple[float, float, float],
    mat_idx: int,
    *,
    segs: int = 24,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
    pos, nrm, ind = _build_cylinder_arrays(r_top, r_bot, height, segs, center_offset)
    return pos, nrm, ind, mat_idx


def _build_box_arrays(
    size_xyz: tuple[float, float, float],
    offset: tuple[float, float, float],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    hx, hy, hz = size_xyz[0] * 0.5, size_xyz[1] * 0.5, size_xyz[2] * 0.5
    ox, oy, oz = offset
    faces = (
        ((0, 1, 0), ((-hx, hy, -hz), (-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz))),
        ((0, -1, 0), ((-hx, -hy, hz), (-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz))),
        ((0, 0, 1), ((-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz))),
        ((0, 0, -1), ((hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz))),
        ((1, 0, 0), ((hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz))),
        ((-1, 0, 0), ((-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz))),
    )
    verts, norms, idxs = [], [], []
    for fi, (n, quad) in enumerate(faces):
        base = fi * 4
        for vx, vy, vz in quad:
            verts.append((vx + ox, vy + oy, vz + oz))
            norms.append(n)
        idxs.extend((base, base + 1, base + 2, base, base + 2, base + 3))
    return np.array(verts, dtype=np.float32), np.array(norms, dtype=np.float32), np.array(idxs, dtype=np.uint32)


def _build_cylinder_arrays(
    r_top: float,
    r_bot: float,
    height: float,
    segs: int,
    offset: tuple[float, float, float],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n_seg = max(6, int(segs))
    hy = height * 0.5
    ox, oy, oz = offset
    verts: list[tuple[float, float, float]] = []
    norms: list[tuple[float, float, float]] = []
    idxs: list[int] = []
    slope_y = (r_bot - r_top) / max(1e-6, height)
    inv_len = 1.0 / math.hypot(1.0, slope_y)

    for i in range(n_seg):
        a0 = (2.0 * math.pi * i) / n_seg
        a1 = (2.0 * math.pi * (i + 1)) / n_seg
        for ang in (a0, a1):
            ca, sa = math.cos(ang), math.sin(ang)
            nx, ny, nz = ca * inv_len, slope_y * inv_len, sa * inv_len
            verts.append((r_top * ca + ox, hy + oy, r_top * sa + oz))
            norms.append((nx, ny, nz))
            verts.append((r_bot * ca + ox, -hy + oy, r_bot * sa + oz))
            norms.append((nx, ny, nz))
        b = i * 4
        idxs.extend((b, b + 1, b + 2, b + 2, b + 1, b + 3))

    # Top cap (+Y normal, CCW from above)
    top_center = len(verts)
    verts.append((ox, hy + oy, oz))
    norms.append((0.0, 1.0, 0.0))
    for i in range(n_seg):
        ang = (2.0 * math.pi * i) / n_seg
        verts.append((r_top * math.cos(ang) + ox, hy + oy, r_top * math.sin(ang) + oz))
        norms.append((0.0, 1.0, 0.0))
    for i in range(n_seg):
        i0 = top_center + 1 + i
        i1 = top_center + 1 + ((i + 1) % n_seg)
        idxs.extend((top_center, i1, i0))

    # Bottom cap (-Y normal)
    bot_center = len(verts)
    verts.append((ox, -hy + oy, oz))
    norms.append((0.0, -1.0, 0.0))
    for i in range(n_seg):
        ang = (2.0 * math.pi * i) / n_seg
        verts.append((r_bot * math.cos(ang) + ox, -hy + oy, r_bot * math.sin(ang) + oz))
        norms.append((0.0, -1.0, 0.0))
    for i in range(n_seg):
        i0 = bot_center + 1 + i
        i1 = bot_center + 1 + ((i + 1) % n_seg)
        idxs.extend((bot_center, i0, i1))

    return np.array(verts, dtype=np.float32), np.array(norms, dtype=np.float32), np.array(idxs, dtype=np.uint32)
