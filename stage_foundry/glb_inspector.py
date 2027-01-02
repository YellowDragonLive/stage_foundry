"""纯 Python 二进制 glTF 2.0 (.glb) 节点树世界矩阵探针与冷启动缺失双门禁自愈器。

器官定位：零 Blender/Node 依赖，直接从 .glb 二进制头与 JSON Chunk 提取 PROP_*/MOUNT_*/SCREEN_*
实测三维枢轴、世界包围盒、座位朝向与三角面总数。

流水线索引：
  §0 受控规则表：glTF Chunk 魔数常量与本包源码根路径
  §1 公开主干编排：inspect_glb_hierarchy() / ensure_bundle_glb()
  §2 底层纯函数算子：TRS/Matrix 转 4x4 世界矩阵、子树采集、三角面计数与 AABB 投影
"""
from __future__ import annotations

import hashlib
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
from typing import Any

import numpy as np

from .primitives import strict_json_loads, validate_glb_header

# ==============================================================================
# §0 受控规则表
# ==============================================================================

CHUNK_JSON = b"JSON"
_PKG_SOURCE_PARENT = str(Path(__file__).resolve().parents[1])


# ==============================================================================
# §1 公开主干编排函数
# ==============================================================================

def inspect_glb_hierarchy(glb_path: Path) -> dict[str, Any]:
    """解析二进制 glTF 2.0 节点世界矩阵、三角面数及 PROP_*/MOUNT_*/SCREEN_* 实测坐标。"""
    total_bytes = validate_glb_header(glb_path, ctx=glb_path.parent.name)
    raw = glb_path.read_bytes()
    glb_sha256 = hashlib.sha256(raw).hexdigest()
    c0_len, c0_type = struct.unpack_from("<I4s", raw, 12)
    if c0_type != CHUNK_JSON or 20 + c0_len > total_bytes:
        raise ValueError(f"{glb_path.name}: glTF Chunk 0 必须为合法 JSON 块")
    gltf = strict_json_loads(raw[20 : 20 + c0_len].decode("utf-8"), label=glb_path.name)

    nodes: list[dict[str, Any]] = gltf.get("nodes") or []
    meshes: list[dict[str, Any]] = gltf.get("meshes") or []
    accessors: list[dict[str, Any]] = gltf.get("accessors") or []
    scenes: list[dict[str, Any]] = gltf.get("scenes") or []
    sc_idx = int(gltf.get("scene", 0))
    roots = scenes[sc_idx].get("nodes", []) if 0 <= sc_idx < len(scenes) else list(range(len(nodes)))

    world_mats: dict[int, np.ndarray] = {}

    def _walk(n_idx: int, p_mat: np.ndarray) -> None:
        if n_idx < 0 or n_idx >= len(nodes) or n_idx in world_mats:
            return
        nd = nodes[n_idx]
        w_mat = p_mat @ _node_local_matrix(nd)
        world_mats[n_idx] = w_mat
        for ch in nd.get("children") or []:
            _walk(int(ch), w_mat)

    eye = np.eye(4, dtype=np.float64)
    for r in roots:
        _walk(int(r), eye)

    total_tris = 0
    for n_idx in world_mats:
        m_id = nodes[n_idx].get("mesh")
        if isinstance(m_id, int) and 0 <= m_id < len(meshes):
            total_tris += _mesh_triangles(meshes[m_id], accessors)

    props_found: list[dict[str, Any]] = []
    screens_found: list[dict[str, Any]] = []
    for n_idx, w_mat in sorted(world_mats.items()):
        nm = str(nodes[n_idx].get("name") or "")
        if nm.startswith("PROP_"):
            sub_indices = _collect_subtree(n_idx, nodes)
            aabb_lo, aabb_hi = _subtree_world_aabb(sub_indices, nodes, meshes, accessors, world_mats)
            loc_t = nodes[n_idx].get("translation") or [0.0, 0.0, 0.0]
            piv = [round(float(w_mat[0, 3]), 4), round(float(w_mat[1, 3]), 4), round(float(w_mat[2, 3]), 4)]
            mnt_info = None
            for s_idx in sub_indices:
                snm = str(nodes[s_idx].get("name") or "")
                if snm.startswith("MOUNT_"):
                    mw = world_mats[s_idx]
                    spos = [round(float(mw[0, 3]), 4), round(float(mw[1, 3]), 4), round(float(mw[2, 3]), 4)]
                    fx, fz = float(mw[0, 2]), float(mw[2, 2])
                    norm_xz = max(1e-6, math.hypot(fx, fz))
                    mnt_info = {
                        "mount_id": snm,
                        "seat_pos_m": spos,
                        "seat_height_m": spos[1],
                        "forward_vec": [round(fx / norm_xz, 4), 0.0, round(fz / norm_xz, 4)],
                    }
                    break
            props_found.append({
                "node_name": nm,
                "pivot_m": piv,
                "local_translation_m": [round(float(x), 4) for x in loc_t[:3]],
                "aabb_min_m": aabb_lo,
                "aabb_max_m": aabb_hi,
                "mount": mnt_info,
            })
        elif nm.startswith("SCREEN_"):
            screens_found.append({
                "screen_id": nm,
                "center_pos_m": [round(float(w_mat[0, 3]), 4), round(float(w_mat[1, 3]), 4), round(float(w_mat[2, 3]), 4)],
                "rot_y_deg": round(math.degrees(math.atan2(float(w_mat[0, 2]), float(w_mat[2, 2]))), 3),
            })

    return {
        "glb_bytes": total_bytes,
        "glb_sha256": glb_sha256,
        "total_triangles": total_tris,
        "props": props_found,
        "screens": screens_found,
    }


def ensure_bundle_glb(bundle_dir: Path, entry_glb: str = "stage.glb", *, auto_build_glb: bool = False) -> Path:
    """冷启动 .glb 缺失双门禁：存在则直接校验 12B 魔数头；缺失且传 --auto-build-glb 则自动执行生成脚本。"""
    b_root = bundle_dir.resolve()
    glb_path = (b_root / entry_glb).resolve()
    if not glb_path.is_relative_to(b_root):
        raise ValueError(f"{b_root.name}: entry_glb 越界 {entry_glb!r}")
    if glb_path.is_file():
        validate_glb_header(glb_path, ctx=b_root.name)
        return glb_path
    build_script = b_root / "build_stage_glb.py"
    if auto_build_glb and build_script.is_file():
        env = dict(os.environ)
        py_entries = [str(b_root.parent.parent), _PKG_SOURCE_PARENT]
        if env.get("PYTHONPATH"):
            py_entries.append(env["PYTHONPATH"])
        env["PYTHONPATH"] = os.pathsep.join(py_entries)
        proc = subprocess.run(
            [sys.executable, str(build_script), "--out", str(glb_path)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0 or not glb_path.is_file():
            raise RuntimeError(f"GLB_AUTO_BUILD_FAILED: {build_script.name} 执行失败: {proc.stderr or proc.stdout}")
        validate_glb_header(glb_path, ctx=b_root.name)
        return glb_path
    raise FileNotFoundError(
        f"GLB_BINARY_MISSING: {b_root.name}/{entry_glb} 未生成；请先执行 build_stage_glb.py 或传入 --auto-build-glb"
    )


# ==============================================================================
# §2 底层纯函数算子
# ==============================================================================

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


def _collect_subtree(root_idx: int, nodes: list[dict[str, Any]]) -> list[int]:
    out = [root_idx]
    for ch in nodes[root_idx].get("children") or []:
        c_i = int(ch)
        if 0 <= c_i < len(nodes) and c_i not in out:
            out.extend(_collect_subtree(c_i, nodes))
    return out


def _mesh_triangles(mesh: dict[str, Any], accessors: list[dict[str, Any]]) -> int:
    tris = 0
    for prim in mesh.get("primitives") or []:
        if "indices" in prim and 0 <= int(prim["indices"]) < len(accessors):
            tris += int(accessors[int(prim["indices"])].get("count", 0)) // 3
        else:
            p_acc = (prim.get("attributes") or {}).get("POSITION")
            if isinstance(p_acc, int) and 0 <= p_acc < len(accessors):
                tris += int(accessors[p_acc].get("count", 0)) // 3
    return tris


def _subtree_world_aabb(
    sub_indices: list[int],
    nodes: list[dict[str, Any]],
    meshes: list[dict[str, Any]],
    accessors: list[dict[str, Any]],
    world_mats: dict[int, np.ndarray],
) -> tuple[list[float] | None, list[float] | None]:
    pts: list[np.ndarray] = []
    for idx in sub_indices:
        m_id = nodes[idx].get("mesh")
        if not isinstance(m_id, int) or not (0 <= m_id < len(meshes)):
            continue
        wm = world_mats[idx]
        for prim in meshes[m_id].get("primitives") or []:
            p_acc = (prim.get("attributes") or {}).get("POSITION")
            if isinstance(p_acc, int) and 0 <= p_acc < len(accessors):
                acc = accessors[p_acc]
                lo, hi = acc.get("min"), acc.get("max")
                if isinstance(lo, list) and isinstance(hi, list) and len(lo) == 3 and len(hi) == 3:
                    for cx in (lo[0], hi[0]):
                        for cy in (lo[1], hi[1]):
                            for cz in (lo[2], hi[2]):
                                pts.append((wm @ np.array([float(cx), float(cy), float(cz), 1.0]))[:3])
    if not pts:
        return None, None
    arr = np.vstack(pts)
    return [round(float(x), 4) for x in arr.min(axis=0)], [round(float(x), 4) for x in arr.max(axis=0)]
