"""stage_foundry v0.3 方案 A 双轨架构（procedural_mutable + curated_static）与 CC0 标定器单元测试。"""
from __future__ import annotations

import inspect
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
from typing import Any
import unittest

import numpy as np

from stage_foundry._gltf_reader import load_gltf_or_glb_asset
from stage_foundry._hdr_io import decode_radiance_hdr, tonemap_hdr_to_png
from stage_foundry.asset_search import _SafeRedirectHandler, _assert_allowed_url, _validate_id_res, write_contact_sheet_html
from stage_foundry.glb_calibrator import append_calibrated_prop, curate_from_lock, curate_static_bundle
from stage_foundry.glb_uv_pack import TexturedGlbBuilder
from stage_foundry.indexer import SCENE_CARD_SCHEMA, audit_bundle_self_contained, validate_scene_card
from stage_foundry.primitives import ALLOWED_SCENE_TRACKS, validate_physical_primitives

REPO_ROOT = Path(__file__).resolve().parent.parent
PROBE_MJS = REPO_ROOT / "stage_foundry" / "stage_probe.mjs"
PILOT_DIR = REPO_ROOT / "bundles" / "curated_imperial_salon"


def _make_synthetic_gltf_cube(out_dir: Path, *, scale_factor: float = 100.0, mirror_x: bool = False) -> Path:
    """离线构造 100% 确定性的拆分 .gltf + .bin + PNG 测试夹具（模拟厘米单位与负行列式镜像节点）。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    # 单位立方体 [0..1] * scale_factor（模拟 100cm 高外部模型）
    verts = np.array([
        [0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0],
        [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1],
    ], dtype="<f4") * np.float32(scale_factor)
    norms = np.tile(np.array([[0.0, 1.0, 0.0]], dtype="<f4"), (8, 1))
    uvs = np.zeros((8, 2), dtype="<f4")
    idx = np.array([0, 1, 2, 0, 2, 3, 4, 6, 5, 4, 7, 6], dtype="<u2")
    bin_bytes = verts.tobytes() + norms.tobytes() + uvs.tobytes() + idx.tobytes()
    (out_dir / "cube.bin").write_bytes(bin_bytes)

    off_v = 0
    off_n = len(verts.tobytes())
    off_u = off_n + len(norms.tobytes())
    off_i = off_u + len(uvs.tobytes())
    gltf = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": "PROP_BadExternalName", "mesh": 0, "scale": [-1.0, 1.0, 1.0] if mirror_x else [1.0, 1.0, 1.0]}],
        "meshes": [{"name": "PROP_InnerMesh", "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2}, "indices": 3, "material": 0}]}],
        "materials": [{"name": "BakedGold", "pbrMetallicRoughness": {"baseColorFactor": [0.9, 0.7, 0.3, 1.0], "metallicFactor": 0.85, "roughnessFactor": 0.25}}],
        "buffers": [{"uri": "cube.bin", "byteLength": len(bin_bytes)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": off_v, "byteLength": len(verts.tobytes())},
            {"buffer": 0, "byteOffset": off_n, "byteLength": len(norms.tobytes())},
            {"buffer": 0, "byteOffset": off_u, "byteLength": len(uvs.tobytes())},
            {"buffer": 0, "byteOffset": off_i, "byteLength": len(idx.tobytes())},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 8, "type": "VEC3"},
            {"bufferView": 1, "componentType": 5126, "count": 8, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": 8, "type": "VEC2"},
            {"bufferView": 3, "componentType": 5123, "count": 12, "type": "SCALAR"},
        ],
    }
    gp = out_dir / "cube.gltf"
    gp.write_text(json.dumps(gltf), encoding="utf-8")
    return gp


def test_scene_track_validation_and_cc0_security_guards(tmp_path: Path) -> None:
    assert ALLOWED_SCENE_TRACKS == {"procedural_mutable", "curated_static"}
    bundle = tmp_path / "trk_stage"
    bundle.mkdir()
    (bundle / "stage.mjs").write_text("export const STAGE_META = { id: 'trk_stage' };\n", encoding="utf-8")
    base = {
        "schema_version": SCENE_CARD_SCHEMA, "stage_id": "trk_stage", "title": "Track Test",
        "archetype": "curated_static_test", "seasons": ["any"], "supports_timelapse": False,
        "mood_tags": ["curated"], "luma_band": "mid", "anchors": ["a"], "topology": "enclosed_room",
        "deck_radius_m": 3.2, "recommended_aspects": ["16:9"], "themes": ["canonical"],
        "default_theme": "canonical", "entry_mjs": "stage.mjs", "source": "cc0",
        "scene_track": "curated_static",
    }
    assert validate_scene_card(base, bundle)["scene_track"] == "curated_static"

    bad = dict(base, scene_track="unknown_track")
    try:
        validate_scene_card(bad, bundle)
        raise AssertionError("应拦截非法 scene_track")
    except ValueError as exc:
        assert "scene_track" in str(exc)

    # CC0 HTTPS 域名白名单守卫
    assert _assert_allowed_url("https://api.polyhaven.com/assets?t=models").startswith("https://")
    for bad_url in ("http://api.polyhaven.com/x", "https://evil.example.com/a.glb", "file:///C:/secret"):
        try:
            _assert_allowed_url(bad_url)
            raise AssertionError(f"应拦截非法 URL: {bad_url}")
        except ValueError as exc:
            assert "URL_BLOCKED" in str(exc)

    # HTTP 重定向跳转非白名单与 asset_id/res/stage_id 穿越拦截
    try:
        _SafeRedirectHandler().redirect_request(None, None, 302, "Found", {}, "https://evil.example.com/pwn")
        raise AssertionError("应拦截非白名单重定向")
    except ValueError as exc:
        assert "URL_BLOCKED" in str(exc)
    for bad_aid, bad_res in (("../escape", "1k"), ("ok_id", "../1k"), ("bad/id", "1k")):
        try:
            _validate_id_res(bad_aid, bad_res)
            raise AssertionError("应拦截非法 asset_id/res")
        except ValueError as exc:
            assert "UNSAFE_ASSET_" in str(exc)
    try:
        curate_from_lock(tmp_path, "../escape", offline=True)
        raise AssertionError("应拦截非法 stage_id")
    except ValueError as exc:
        assert "UNSAFE_STAGE_ID" in str(exc)
    try:
        validate_scene_card(dict(base, scene_track=["bad"]), bundle)
        raise AssertionError("应拦截非字符串 scene_track")
    except ValueError as exc:
        assert "scene_track" in str(exc)


def test_offline_gltf_calibration_security_and_hdr_decoder(tmp_path: Path) -> None:
    # 1. 正常拆分 .gltf + .bin（100cm + 镜像 det<0）-> 归一化为 1.0m 底面归零、网格名消毒、挂 MOUNT_*
    gp = _make_synthetic_gltf_cube(tmp_path / "cm_cube", scale_factor=100.0, mirror_x=True)
    loaded = load_gltf_or_glb_asset(gp)
    assert loaded["triangles"] == 4
    b = TexturedGlbBuilder()
    cal = append_calibrated_prop(
        b, loaded, prop_name="PROP_test_chair", asset_prefix="cube",
        pivot_m=(1.5, 0.0, -1.0), target_height_m=0.90,
        mount={"mount_id": "MOUNT_test_chair", "local_seat_m": [0.0, 0.46, 0.04]},
    )
    assert abs(cal["scale_applied"] - 0.009) < 1e-6
    out_glb = tmp_path / "out.glb"
    b.write_glb(out_glb)
    raw = out_glb.read_bytes()
    c0_len = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + c0_len].decode("utf-8"))
    assert all(not m["name"].startswith("PROP_") for m in doc["meshes"])
    pos_acc = doc["accessors"][doc["meshes"][0]["primitives"][0]["attributes"]["POSITION"]]
    assert abs(pos_acc["min"][1]) < 1e-4 and abs(pos_acc["max"][1] - 0.90) < 1e-4

    # 2. Fail-Closed 拦截 Draco 压缩与外链/路径穿越 URI
    draco_p = tmp_path / "draco.gltf"
    draco_p.write_text(json.dumps({"asset": {"version": "2.0"}, "extensionsRequired": ["KHR_draco_mesh_compression"]}), encoding="utf-8")
    try:
        load_gltf_or_glb_asset(draco_p)
        raise AssertionError("应拦截 Draco 压缩")
    except ValueError as exc:
        assert "UNSUPPORTED_GLTF_EXTENSION" in str(exc)

    trav_p = tmp_path / "trav.gltf"
    trav_p.write_text(json.dumps({"asset": {"version": "2.0"}, "buffers": [{"uri": "../secret.bin", "byteLength": 4}]}), encoding="utf-8")
    try:
        load_gltf_or_glb_asset(trav_p)
        raise AssertionError("应拦截路径穿越 URI")
    except ValueError as exc:
        assert "UNSAFE_GLTF_URI" in str(exc)

    # 3. 纯 NumPy Radiance .hdr 解码器 + 选款画册 HTML 离线验证
    hdr_raw = b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 2 +X 2\n" + bytes([128, 128, 128, 128] * 4)
    lin = decode_radiance_hdr(hdr_raw)
    assert lin.shape == (2, 2, 3)
    png = tonemap_hdr_to_png(lin, target_w=8)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    sheet = write_contact_sheet_html("chandelier", [{"asset_id": "Chandelier_03", "name": "Chandelier 03", "kind": "models", "categories": ["lighting"]}], tmp_path / "sheet.html")
    assert "Chandelier_03" in sheet.read_text(encoding="utf-8")


def test_offline_curate_from_lock_fail_closed_never_corrupts_card(tmp_path: Path) -> None:
    b_dir = tmp_path / "bundles" / "offline_lock_stage"
    b_dir.mkdir(parents=True)
    orig_card = '{"glb_sha256": "deadbeef"}\n'
    (b_dir / "scene_card.json").write_text(orig_card, encoding="utf-8")
    (b_dir / "cc0_lock.json").write_text(json.dumps({
        "schema_version": "stage_foundry_cc0_lock.v1",
        "stage_id": "offline_lock_stage",
        "spec": {"ibl_hdri": "nonexistent_hdr_id", "props": []},
    }), encoding="utf-8")
    try:
        curate_from_lock(tmp_path, "offline_lock_stage", cache_dir=tmp_path / "empty_cache", offline=True)
        raise AssertionError("离线缺缓存应 Fail-Closed 抛错")
    except FileNotFoundError as exc:
        assert "OFFLINE_CACHE_MISS" in str(exc)
    assert (b_dir / "scene_card.json").read_text(encoding="utf-8") == orig_card


def test_curated_imperial_salon_pilot_bundle_and_l2_probe() -> None:
    assert PILOT_DIR.is_dir(), "缺少实装样板包 curated_imperial_salon"
    card = json.loads((PILOT_DIR / "scene_card.json").read_text(encoding="utf-8"))
    lock = json.loads((PILOT_DIR / "cc0_lock.json").read_text(encoding="utf-8"))
    assert card["scene_track"] == "curated_static"
    assert card["themes"] == ["canonical", "evening_dim"]
    assert lock["glb_sha256"] == card["glb_sha256"]
    assert (PILOT_DIR / "textures" / "env_ibl.png").is_file()
    rep = audit_bundle_self_contained(PILOT_DIR, repo_root=REPO_ROOT)
    assert rep["ok"] is True

    if not shutil.which("node"):
        raise unittest.SkipTest("当前环境无 node 运行时，跳过 L2 探针")
    proc = subprocess.run(
        ["node", str(PROBE_MJS), "--json", "--require-glb", str(PILOT_DIR)],
        env=dict(os.environ),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 3:
        raise unittest.SkipTest("当前 Node 环境未安装 three (NODE_PATH)，跳过 L2 几何探针")
    assert proc.returncode == 0, f"curated_imperial_salon L2 探针失败: {proc.stdout}"
    res = json.loads(proc.stdout)
    assert res["ok"] is True and res["results"][0]["max_ground_err_m"] <= 0.008


def test_curated_japanese_classroom_bundle_instancing_and_all_modes_l2() -> None:
    cls_dir = REPO_ROOT / "bundles" / "curated_japanese_classroom"
    assert cls_dir.is_dir(), "缺少实装样板包 curated_japanese_classroom"
    card = json.loads((cls_dir / "scene_card.json").read_text(encoding="utf-8"))
    lock = json.loads((cls_dir / "cc0_lock.json").read_text(encoding="utf-8"))
    assert card["scene_track"] == "curated_static"
    assert set(card["themes"]) >= {"canonical", "sunset_afterschool", "evening_dim"}
    assert lock["glb_sha256"] == card["glb_sha256"]
    assert lock["glb_triangles"] == card["glb_triangles"]
    assert (cls_dir / "textures" / "env_ibl.png").is_file()
    assert audit_bundle_self_contained(cls_dir, repo_root=REPO_ROOT)["ok"] is True

    # 验证 6 张课桌与 6 把椅子通过 glTF mesh 索引共享实现真零拷贝实例化
    raw = (cls_dir / "stage.glb").read_bytes()
    doc = json.loads(raw[20 : 20 + struct.unpack_from("<I", raw, 12)[0]].decode("utf-8"))
    desk_meshes = {n["mesh"] for n in doc["nodes"] if str(n.get("name", "")).startswith("PROP_desk_")}
    chair_meshes = {n["mesh"] for n in doc["nodes"] if str(n.get("name", "")).startswith("PROP_chair_")}
    assert len(desk_meshes) == 1 and len(chair_meshes) == 1

    # 验证默认态所有 PROP_* 节点两两 3D AABB 零穿透
    boxes = [(p["node_name"], p["aabb_min_m"], p["aabb_max_m"]) for p in card["props"]]
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            n1, lo1, hi1 = boxes[i]
            n2, lo2, hi2 = boxes[j]
            ov = all(min(hi1[k], hi2[k]) - max(lo1[k], lo2[k]) > 1e-3 for k in range(3))
            assert not ov, f"道具 3D AABB 发生穿插: {n1} <-> {n2}"

    if not shutil.which("node"):
        raise unittest.SkipTest("当前环境无 node 运行时，跳过 L2 探针")
    proc = subprocess.run(
        ["node", str(PROBE_MJS), "--json", "--require-glb", str(cls_dir)],
        env=dict(os.environ),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 3:
        raise unittest.SkipTest("当前 Node 环境未安装 three (NODE_PATH)，跳过 L2 几何探针")
    assert proc.returncode == 0, f"curated_japanese_classroom L2 探针失败: {proc.stdout}"
    res = json.loads(proc.stdout)
    assert res["ok"] is True and res["results"][0]["max_ground_err_m"] <= 0.008


class TestDualTrackCuratedUnittestBridge(unittest.TestCase):
    pass


def _bind(fn: Any) -> Any:
    needs_tmp = "tmp_path" in inspect.signature(fn).parameters

    def _run(self: unittest.TestCase) -> None:
        if needs_tmp:
            with tempfile.TemporaryDirectory() as td:
                fn(Path(td))
        else:
            fn()

    _run.__name__ = fn.__name__
    return _run


for _k, _v in [kv for kv in globals().items() if kv[0].startswith("test_") and callable(kv[1])]:
    setattr(TestDualTrackCuratedUnittestBridge, _k, _bind(_v))
