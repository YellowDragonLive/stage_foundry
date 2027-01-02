"""室内王室白金大理石宫殿 (royal_castle_throne_hall) 原型、白金材质、大理石方墩零穿模与六模式 L2 探针测试。"""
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

from stage_foundry.archetypes import resolve_archetype
from stage_foundry.card_builder import build_scene_card
from stage_foundry.indexer import audit_bundle_self_contained, load_scene_index

REPO_ROOT = Path(__file__).resolve().parent.parent
PROBE_MJS = REPO_ROOT / "stage_foundry" / "stage_probe.mjs"
BUNDLE_DIR = REPO_ROOT / "bundles" / "royal_castle_throne_hall"


def _aabb_overlap(a: dict[str, Any], b: dict[str, Any], margin: float = 0.01) -> bool:
    return all(
        a["aabb_min_m"][i] + margin < b["aabb_max_m"][i] and b["aabb_min_m"][i] + margin < a["aabb_max_m"][i]
        for i in range(3)
    )


def test_royal_castle_great_hall_archetype_resolves_cleanly() -> None:
    arch = resolve_archetype("royal_castle_great_hall", REPO_ROOT)
    assert arch["extends_chain"] == ["_base_enclosed", "royal_castle_great_hall"]
    assert arch["unit_scale_m"] == 1.0
    assert arch["spatial_envelope"]["enclosure"] == "enclosed"
    assert arch["floor_zone"]["shape"] == "disc"
    assert arch["floor_zone"]["radius_m"] == 3.6
    assert "size_xz_m" not in arch["floor_zone"]
    assert arch["atmosphere"]["lighting_profile"] == "warm_sunbeam"
    assert arch["default_mode"] == "ballroom_waltz"
    assert set(arch["modes"]) >= {
        "ballroom_waltz",
        "throne_audience",
        "salon_parley",
        "royal_banquet",
        "royal_decree",
        "default",
    }


def test_royal_castle_card_glb_marble_pedestals_zero_overlap_and_budgets() -> None:
    for rel in ("_castle_textures.py", "_castle_geom.py", "_castle_props.py", "build_stage_glb.py", "stage.mjs"):
        fp = BUNDLE_DIR / rel
        assert fp.stat().st_size < 16384, f"{rel} 超出 16KB 预算 ({fp.stat().st_size} B)"
        assert len(fp.read_text(encoding="utf-8").splitlines()) <= 400, f"{rel} 超出 400 行预算"

    card = json.loads((BUNDLE_DIR / "scene_card.json").read_text(encoding="utf-8"))
    assert card["stage_id"] == "royal_castle_throne_hall"
    assert card["unit_scale_m"] == 1.0
    assert "size_xz_m" not in card["floor_zone"]
    assert card["themes"] == ["sunlit_ivory_ballroom", "starlight_crystal_waltz", "rose_coronation_gala"]
    assert card["default_theme"] == "sunlit_ivory_ballroom"
    assert len(card["props"]) == 13

    by_name = {p["node_name"]: p for p in card["props"]}
    assert "PROP_marble_pedestal_L" in by_name and "PROP_marble_pedestal_R" in by_name
    throne = by_name["PROP_royal_throne_01"]
    assert throne["mount"]["mount_id"] == "MOUNT_throne_01"
    assert abs(throne["mount"]["seat_height_m"] - 0.90) < 1e-4
    assert throne["mount"]["forward_vec"][2] > 0.95
    for chair_name, mnt_id in (
        ("PROP_velvet_chair_L", "MOUNT_velvet_chair_L"),
        ("PROP_velvet_chair_R", "MOUNT_velvet_chair_R"),
    ):
        chair = by_name[chair_name]
        assert chair["mount"]["mount_id"] == mnt_id
        assert abs(chair["mount"]["seat_height_m"] - 0.47) < 1e-4
        assert chair["mount"]["forward_vec"][2] > 0.8

    # 6 件第三阶王座平台 (Y=0.42m, z <= -4.15m) 道具全底座必须完全落于平台内，严禁跨阶悬空
    for nm in (
        "PROP_royal_throne_01",
        "PROP_royal_lectern_01",
        "PROP_knight_armor_L",
        "PROP_knight_armor_R",
        "PROP_candelabra_tall_L",
        "PROP_candelabra_tall_R",
    ):
        p = by_name[nm]
        assert abs(p["pivot_m"][1] - 0.42) < 1e-4 and abs(p["aabb_min_m"][1] - 0.42) < 1e-4
        assert p["aabb_max_m"][2] <= -4.15 + 1e-4, f"{nm} 前缘 z={p['aabb_max_m'][2]} 越出第三阶王座平台 (-4.15m)"

    # 全部 13 件 PROP_* 即使在 default 全要素模式下亦严禁任意两件 3D AABB 穿模
    props = card["props"]
    for i in range(len(props)):
        for j in range(i + 1, len(props)):
            assert not _aabb_overlap(props[i], props[j]), f"{props[i]['node_name']} 与 {props[j]['node_name']} 穿模"

    # 校验 stage.glb 内 SunbeamGlow 原生 BLEND + TEXCOORD_0 + 内嵌 normalTexture(scale=1.45)
    raw_glb = (BUNDLE_DIR / "stage.glb").read_bytes()
    c0_len = struct.unpack_from("<I", raw_glb, 12)[0]
    gltf = json.loads(raw_glb[20 : 20 + c0_len].decode("utf-8"))
    sun_mat = next(m for m in gltf["materials"] if m["name"] == "SunbeamGlow")
    assert sun_mat.get("alphaMode") == "BLEND"
    assert sun_mat.get("doubleSided") is True
    assert sun_mat["pbrMetallicRoughness"]["baseColorFactor"][3] <= 0.2
    assert len(gltf.get("images", [])) >= 11 and len(gltf.get("textures", [])) >= 11
    assert all("TEXCOORD_0" in pr["attributes"] for mesh in gltf["meshes"] for pr in mesh["primitives"])
    stone_mat = next(m for m in gltf["materials"] if m["name"] == "IvoryLimestone")
    assert "normalTexture" in stone_mat and abs(stone_mat["normalTexture"].get("scale", 0.0) - 1.45) < 1e-3

    rep = audit_bundle_self_contained(BUNDLE_DIR, repo_root=REPO_ROOT)
    assert rep["ok"] is True and not rep["warnings"]
    assert any(c["stage_id"] == "royal_castle_throne_hall" for c in load_scene_index(REPO_ROOT)["cards"])


def test_royal_castle_cold_start_without_textures_dir_self_heals(tmp_path: Path) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("castle_glb_fallback_test", BUNDLE_DIR / "build_stage_glb.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out_glb = tmp_path / "cold_start_castle.glb"
    info = mod.build_stage_glb(out_glb, tex_dir=tmp_path / "nonexistent_textures_dir")
    assert info["used_fallback_textures"] is True and out_glb.is_file()
    raw = out_glb.read_bytes()
    c0_len = struct.unpack_from("<I", raw, 12)[0]
    gltf = json.loads(raw[20 : 20 + c0_len].decode("utf-8"))
    assert len(gltf.get("images", [])) >= 11 and len(gltf.get("textures", [])) >= 11
    assert all("TEXCOORD_0" in pr["attributes"] for mesh in gltf["meshes"] for pr in mesh["primitives"])
    assert any("normalTexture" in m for m in gltf["materials"])


def test_royal_castle_l2_probe_all_modes_and_apply_glb_theme(tmp_path: Path) -> None:
    if not shutil.which("node"):
        raise unittest.SkipTest("当前环境无 node 运行时，跳过 L2 探针")

    card = build_scene_card(REPO_ROOT, "royal_castle_throne_hall", auto_build_glb=True, write=False)
    assert card["glb_triangles"] > 2000

    mjs_url = (BUNDLE_DIR / "stage.mjs").resolve().as_uri()
    theme_js = (
        f"import {{ applyGlbTheme }} from {json.dumps(mjs_url)};"
        "const mat={name:'SunbeamGlow',color:{setHex(v){this.h=v}},emissive:{setHex(v){this.e=v}},roughness:1,opacity:1};"
        "const root={traverse(fn){fn({isMesh:true,material:mat})}};"
        "const ok=['sunlit_ivory_ballroom','starlight_crystal_waltz','rose_coronation_gala'].every(k=>applyGlbTheme(root,k,{}));"
        "const bad=applyGlbTheme(root,'nonexistent',{});"
        "if(!ok||bad||mat.opacity>0.2)process.exit(1);"
    )
    tproc = subprocess.run(["node", "--input-type=module", "-e", theme_js], capture_output=True, text=True, check=False)
    assert tproc.returncode == 0, f"applyGlbTheme 核验失败: {tproc.stderr}"

    env = dict(os.environ)
    proc = subprocess.run(
        ["node", str(PROBE_MJS), "--json", "--require-glb", str(BUNDLE_DIR)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 3:
        raise unittest.SkipTest("当前 Node 环境未安装 three (NODE_PATH)，跳过 L2 几何探针")
    assert proc.returncode == 0, f"L2 探针退出码 {proc.returncode}: {proc.stdout}"
    res = json.loads(proc.stdout)
    assert res["ok"] is True and res["results"][0]["glb_probe"]["prop_count"] == 13
    assert res["results"][0]["max_ground_err_m"] <= 0.008

    for mode_key in card["modes"]:
        tmp_bundle = tmp_path / f"castle_{mode_key}"
        tmp_bundle.mkdir()
        shutil.copy2(BUNDLE_DIR / "stage.glb", tmp_bundle / "stage.glb")
        shutil.copy2(BUNDLE_DIR / "stage.mjs", tmp_bundle / "stage.mjs")
        (tmp_bundle / "scene_card.json").write_text(
            json.dumps(dict(card, default_mode=mode_key), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        mp = subprocess.run(
            ["node", str(PROBE_MJS), "--json", "--require-glb", str(tmp_bundle)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert mp.returncode == 0 and json.loads(mp.stdout)["ok"] is True, f"mode={mode_key} L2 失败: {mp.stdout}"


class TestCastleThroneHallUnittestBridge(unittest.TestCase):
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
    setattr(TestCastleThroneHallUnittestBridge, _k, _bind(_v))
