"""纯 Python + NumPy 通用 glTF 2.0（拆分 .gltf+.bin 与单文件 .glb）只读解析器。

器官定位：零 Blender 依赖提取外部 CC0 资产的世界变换三角图元、法线（含 det<0 绕序与逆转置修复）、
UV、原始材质与贴图字节，并对 Draco/Meshopt 压缩与外链/路径穿越执行 Fail-Closed 硬拦截。

流水线：§0 受控规则表 -> §1 load_gltf_or_glb_asset() -> §2 缓冲/图像/矩阵解码算子
"""
from __future__ import annotations

from pathlib import Path
import struct
from typing import Any

import numpy as np

from .primitives import strict_json_loads

# §0 受控规则表 ---------------------------------------------------------------
FORBIDDEN_EXTENSIONS = frozenset({"KHR_draco_mesh_compression", "EXT_meshopt_compression", "KHR_mesh_quantization"})
_COMP_DTYPE = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_TYPE_COMPS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


# §1 公开主干解析函数 ---------------------------------------------------------
def load_gltf_or_glb_asset(asset_path: Path) -> dict[str, Any]:
    """加载拆分 .gltf（含同目录 .bin 与贴图）或单文件 .glb，提取全部世界变换后的图元与原始 PBR 材质。"""
    p = Path(asset_path).resolve()
    raw = p.read_bytes()
    base_dir = p.parent
    bin_chunk: bytes | None = None
    if raw[:4] == b"glTF":
        c0_len = struct.unpack_from("<I", raw, 12)[0]
        gltf = strict_json_loads(raw[20 : 20 + c0_len].decode("utf-8"), label=p.name)
        b_off = 20 + c0_len
        if b_off + 8 <= len(raw):
            c1_len = struct.unpack_from("<I", raw, b_off)[0]
            bin_chunk = raw[b_off + 8 : b_off + 8 + c1_len]
    else:
        gltf = strict_json_loads(raw.decode("utf-8"), label=p.name)

    req_exts = set(gltf.get("extensionsRequired") or [])
    bad_exts = req_exts & FORBIDDEN_EXTENSIONS
    if bad_exts:
        raise ValueError(f"UNSUPPORTED_GLTF_EXTENSION: {p.name} 需先解压 {sorted(bad_exts)}")

    buffers = [_load_buffer_bytes(buf, base_dir, bin_chunk) for buf in (gltf.get("buffers") or [])]
    bviews = gltf.get("bufferViews") or []
    accs = gltf.get("accessors") or []
    images_bytes = [_load_image_bytes(img, base_dir, bviews, buffers) for img in (gltf.get("images") or [])]
    textures = gltf.get("textures") or []
    materials = gltf.get("materials") or []
    meshes = gltf.get("meshes") or []
    nodes = gltf.get("nodes") or []
    scenes = gltf.get("scenes") or []
    roots = scenes[int(gltf.get("scene", 0))].get("nodes", []) if scenes else list(range(len(nodes)))

    prims_out: list[dict[str, Any]] = []

    def _walk(n_idx: int, parent_m: np.ndarray) -> None:
        if not (0 <= n_idx < len(nodes)):
            return
        nd = nodes[n_idx]
        wm = parent_m @ _node_local_matrix(nd)
        m_id = nd.get("mesh")
        if isinstance(m_id, int) and 0 <= m_id < len(meshes):
            det = float(np.linalg.det(wm[:3, :3]))
            inv_t = np.linalg.inv(wm[:3, :3]).T if abs(det) > 1e-12 else np.eye(3)
            for pr in meshes[m_id].get("primitives") or []:
                if int(pr.get("mode", 4)) != 4:
                    continue
                attrs = pr.get("attributes") or {}
                if "POSITION" not in attrs:
                    continue
                pos = _read_accessor(accs[int(attrs["POSITION"])], bviews, buffers).astype(np.float64)
                pos_w = (pos @ wm[:3, :3].T + wm[:3, 3]).astype(np.float32)
                if "NORMAL" in attrs:
                    nrm = _read_accessor(accs[int(attrs["NORMAL"])], bviews, buffers).astype(np.float64)
                    nrm_w = nrm @ inv_t.T
                    ln = np.maximum(1e-8, np.linalg.norm(nrm_w, axis=1, keepdims=True))
                    nrm_w = (nrm_w / ln).astype(np.float32)
                else:
                    nrm_w = np.tile(np.array([0.0, 1.0, 0.0], dtype=np.float32), (pos_w.shape[0], 1))
                if "TEXCOORD_0" in attrs:
                    uv = _read_accessor(accs[int(attrs["TEXCOORD_0"])], bviews, buffers).astype(np.float32)
                else:
                    uv = np.zeros((pos_w.shape[0], 2), dtype=np.float32)
                if "indices" in pr:
                    ind = _read_accessor(accs[int(pr["indices"])], bviews, buffers).reshape(-1).astype(np.uint32)
                else:
                    ind = np.arange(pos_w.shape[0], dtype=np.uint32)
                if det < 0.0 and ind.size >= 3:
                    tri = ind[: (ind.size // 3) * 3].reshape(-1, 3).copy()
                    tri[:, [1, 2]] = tri[:, [2, 1]]
                    ind = tri.reshape(-1)
                prims_out.append({
                    "pos": pos_w, "nrm": nrm_w, "uv": uv, "ind": ind,
                    "mat_idx": int(pr.get("material", -1)),
                })
        for ch in nd.get("children") or []:
            _walk(int(ch), wm)

    eye = np.eye(4, dtype=np.float64)
    for r in roots:
        _walk(int(r), eye)
    if not prims_out:
        raise ValueError(f"EMPTY_GLTF_MESH: {p.name} 未提取到有效三角图元")

    all_p = np.vstack([q["pos"] for q in prims_out])
    return {
        "primitives": prims_out,
        "materials": materials,
        "textures": textures,
        "images_bytes": images_bytes,
        "aabb_min": [float(x) for x in all_p.min(axis=0)],
        "aabb_max": [float(x) for x in all_p.max(axis=0)],
        "triangles": sum(int(q["ind"].size) // 3 for q in prims_out),
    }


# §2 底层缓冲、图像与矩阵解码算子 ---------------------------------------------
def _load_buffer_bytes(buf: dict[str, Any], base_dir: Path, bin_chunk: bytes | None) -> bytes:
    uri = buf.get("uri")
    if uri is None:
        if bin_chunk is None:
            raise ValueError("GLB 缺少 BIN Chunk")
        return bin_chunk
    return _read_local_uri(str(uri), base_dir)


def _load_image_bytes(img: dict[str, Any], base_dir: Path, bviews: list[dict[str, Any]], buffers: list[bytes]) -> tuple[bytes, str]:
    if "bufferView" in img:
        bv = bviews[int(img["bufferView"])]
        off, ln = int(bv.get("byteOffset", 0)), int(bv["byteLength"])
        return buffers[int(bv["buffer"])][off : off + ln], str(img.get("mimeType") or "image/png")
    uri = str(img.get("uri") or "")
    raw = _read_local_uri(uri, base_dir)
    mime = "image/jpeg" if raw[:3] == b"\xff\xd8\xff" else "image/png"
    return raw, mime


def _read_local_uri(uri: str, base_dir: Path) -> bytes:
    if not uri or uri.startswith(("http://", "https://", "data:", "/")) or "\\" in uri or ".." in Path(uri).parts:
        raise ValueError(f"UNSAFE_GLTF_URI: 拦截外链或越界路径 {uri!r}")
    fp = (base_dir / uri).resolve()
    if not fp.is_relative_to(base_dir.resolve()) or not fp.is_file():
        raise FileNotFoundError(f"GLTF_URI_MISSING: {uri!r}")
    return fp.read_bytes()


def _read_accessor(acc: dict[str, Any], bviews: list[dict[str, Any]], buffers: list[bytes]) -> np.ndarray:
    bv = bviews[int(acc["bufferView"])]
    dt = np.dtype(_COMP_DTYPE[int(acc["componentType"])]).newbyteorder("<")
    comps, cnt = _TYPE_COMPS[str(acc["type"])], int(acc["count"])
    base_off = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
    stride = int(bv.get("byteStride") or (dt.itemsize * comps))
    buf = buffers[int(bv["buffer"])]
    if stride == dt.itemsize * comps:
        arr = np.frombuffer(buf, dtype=dt, count=cnt * comps, offset=base_off)
        return arr.reshape((cnt, comps)) if comps > 1 else arr
    out = np.empty((cnt, comps), dtype=dt)
    for i in range(cnt):
        out[i] = np.frombuffer(buf, dtype=dt, count=comps, offset=base_off + i * stride)
    return out if comps > 1 else out.reshape(-1)


def _node_local_matrix(nd: dict[str, Any]) -> np.ndarray:
    if isinstance(nd.get("matrix"), list) and len(nd["matrix"]) == 16:
        return np.array([float(x) for x in nd["matrix"]], dtype=np.float64).reshape((4, 4), order="F")
    tx, ty, tz = (float(x) for x in (nd.get("translation") or (0.0, 0.0, 0.0)))
    qx, qy, qz, qw = (float(x) for x in (nd.get("rotation") or (0.0, 0.0, 0.0, 1.0)))
    sx, sy, sz = (float(x) for x in (nd.get("scale") or (1.0, 1.0, 1.0)))
    xx, yy, zz = qx * qx, qy * qy, qz * qz
    xy, xz, yz = qx * qy, qx * qz, qy * qz
    wx, wy, wz = qw * qx, qw * qy, qw * qz
    return np.array([
        [(1.0 - 2.0 * (yy + zz)) * sx, (2.0 * (xy - wz)) * sy, (2.0 * (xz + wy)) * sz, tx],
        [(2.0 * (xy + wz)) * sx, (1.0 - 2.0 * (xx + zz)) * sy, (2.0 * (yz - wx)) * sz, ty],
        [(2.0 * (xz - wy)) * sx, (2.0 * (yz + wx)) * sy, (1.0 - 2.0 * (xx + yy)) * sz, tz],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float64)
