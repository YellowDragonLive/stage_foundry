"""stage_foundry v0.2 开放场景原型注册表、extends 拍平、1.0m GLB 物理原语与 L2 自适应空间探针单元测试。"""
from __future__ import annotations

import inspect
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
from typing import Any
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

from stage_foundry.archetypes import list_archetypes, resolve_archetype, save_archetype
from stage_foundry.card_builder import build_scene_card, init_stage_bundle
from stage_foundry.cli import main as cli_main
from stage_foundry.glb_builder_core import GlbSceneBuilder, make_box_part, make_cyl_part
from stage_foundry.indexer import audit_bundle_self_contained, build_scene_index, load_scene_index
from stage_foundry.preview_server import create_preview_server
from stage_foundry.primitives import (
    is_finite_num,
    resolve_ergo_band,
    strict_json_loads,
    validate_glb_header,
    validate_physical_primitives,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
PROBE_MJS = REPO_ROOT / "stage_foundry" / "stage_probe.mjs"


def _copy_archetypes_to(tmp_repo: Path) -> Path:
    dst = tmp_repo / "archetypes"
    shutil.copytree(REPO_ROOT / "archetypes", dst)
    (tmp_repo / "bundles").mkdir(parents=True, exist_ok=True)
    return dst


def test_open_archetype_hot_drop_extensibility_without_code_enum(tmp_path: Path) -> None:
    arch_dir = _copy_archetypes_to(tmp_path)
    base_count = len(list_archetypes(tmp_path, include_abstract=False))
    assert base_count >= 6

    # 往 archetypes/ 热丢入一个全新的机甲驾驶舱高座场景（自定义座高区间 [1.05, 1.28]m，零代码枚举改动）
    mech_pod = {
        "schema_version": "vmd_stage_archetype.v1",
        "archetype_id": "mech_cockpit_hangar",
        "extends": "_base_enclosed",
        "title": "机甲整备舱高架驾驶座原型",
        "deck_radius_m": 2.8,
        "props": [
            {
                "node_name": "PROP_pilot_seat_01",
                "role": "cockpit_seat",
                "pivot_m": [0.0, 0.0, -0.4],
                "mount": {
                    "mount_id": "MOUNT_pilot_01",
                    "kind": "chair",
                    "ergo_profile": [1.05, 1.28],
                    "seat_pos_m": [0.0, 1.16, -0.4],
                    "seat_height_m": 1.16,
                    "forward_vec": [0.0, 0.0, 1.0],
                },
            }
        ],
        "default_mode": "cockpit_talk",
        "modes": {
            "cockpit_talk": {"label": "驾驶舱通讯", "hide_props": [], "prop_transforms": {}},
            "hangar_walk": {"label": "整备甲板漫步", "hide_props": ["PROP_pilot_seat_01"], "prop_transforms": {}},
        },
    }
    (arch_dir / "mech_cockpit_hangar.json").write_text(json.dumps(mech_pod, ensure_ascii=False, indent=2), encoding="utf-8")

    after = list_archetypes(tmp_path, include_abstract=False)
    assert len(after) == base_count + 1
    resolved = resolve_archetype("mech_cockpit_hangar", tmp_path)
    assert resolved["extends_chain"] == ["_base_enclosed", "mech_cockpit_hangar"]
    assert resolved["spatial_envelope"]["enclosure"] == "enclosed"

    rep = init_stage_bundle(tmp_path, "eva_bay_01", archetype_id="mech_cockpit_hangar")
    assert rep["ok"] is True
    card = json.loads((tmp_path / "bundles" / "eva_bay_01" / "scene_card.json").read_text(encoding="utf-8"))
    assert "extends" not in card
    assert card["props"][0]["mount"]["seat_height_m"] == 1.16


def test_extends_cycle_max_depth_missing_parent_and_mode_key_replacement(tmp_path: Path) -> None:
    arch_dir = _copy_archetypes_to(tmp_path)

    # 1. 循环继承 A -> B -> A
    for aid, ext in (("cyc_a", "cyc_b"), ("cyc_b", "cyc_a")):
        (arch_dir / f"{aid}.json").write_text(
            json.dumps({"schema_version": "vmd_stage_archetype.v1", "archetype_id": aid, "extends": ext}),
            encoding="utf-8",
        )
    try:
        resolve_archetype("cyc_a", tmp_path)
        raise AssertionError("应阻断原型循环继承")
    except ValueError as exc:
        assert "ARCHETYPE_INHERITANCE_CYCLE" in str(exc)

    # 2. 超过最大深度 4 (_base_enclosed -> d1 -> d2 -> d3 -> d4 -> d5)
    prev = "_base_enclosed"
    for i in range(1, 6):
        cur = f"depth_{i}"
        (arch_dir / f"{cur}.json").write_text(
            json.dumps({"schema_version": "vmd_stage_archetype.v1", "archetype_id": cur, "extends": prev}),
            encoding="utf-8",
        )
        prev = cur
    assert resolve_archetype("depth_4", tmp_path)["archetype_id"] == "depth_4"
    try:
        resolve_archetype("depth_5", tmp_path)
        raise AssertionError("应阻断超过深度 4 的继承链")
    except ValueError as exc:
        assert "ARCHETYPE_MAX_DEPTH_EXCEEDED" in str(exc)

    # 3. 父原型缺失硬报错
    (arch_dir / "orphan_child.json").write_text(
        json.dumps({"schema_version": "vmd_stage_archetype.v1", "archetype_id": "orphan_child", "extends": "ghost_parent"}),
        encoding="utf-8",
    )
    try:
        resolve_archetype("orphan_child", tmp_path)
        raise AssertionError("缺失父原型应抛出 FileNotFoundError")
    except FileNotFoundError as exc:
        assert "ARCHETYPE_PARENT_NOT_FOUND" in str(exc)

    # 4. 子原型同键 mode 整块替换父级（不残留父级旧 hide_props）
    sub_arch = {
        "schema_version": "vmd_stage_archetype.v1",
        "archetype_id": "bamboo_minimal_override",
        "extends": "oriental_courtyard_teahouse",
        "modes": {"dance_clear": {"label": "仅撤椅子保留茶案", "hide_props": ["PROP_armchair_01"], "prop_transforms": {}}},
    }
    (arch_dir / "bamboo_minimal_override.json").write_text(json.dumps(sub_arch, ensure_ascii=False), encoding="utf-8")
    flat = resolve_archetype("bamboo_minimal_override", tmp_path)
    assert flat["modes"]["dance_clear"]["hide_props"] == ["PROP_armchair_01"]


def test_index_is_physically_decoupled_from_archetypes_directory(tmp_path: Path) -> None:
    arch_dir = _copy_archetypes_to(tmp_path)
    init_stage_bundle(tmp_path, "decoupled_study", archetype_id="lecture_study_room")
    shutil.rmtree(arch_dir)  # 彻底删除 archetypes/ 目录，模拟未来原型重构或归档
    assert not arch_dir.exists()

    idx = build_scene_index(tmp_path, write=True)
    assert idx["bundle_count"] == 1
    assert load_scene_index(tmp_path)["cards"][0]["stage_id"] == "decoupled_study"
    assert audit_bundle_self_contained(tmp_path / "bundles" / "decoupled_study")["ok"] is True


def test_strict_bool_nan_wildcard_structural_and_dangling_ref_guards(tmp_path: Path) -> None:
    assert is_finite_num(1.0) is True
    assert is_finite_num(True) is False
    assert is_finite_num(False) is False

    for bad_json in ('{"x": NaN}', '{"x": Infinity}', '{"x": -Infinity}'):
        try:
            strict_json_loads(bad_json)
            raise AssertionError("应拒绝 NaN/Infinity")
        except ValueError:
            pass

    base_prim = resolve_archetype("oriental_courtyard_teahouse", REPO_ROOT)

    # Python True == 1.0 伪装陷阱必须被拦截
    bad_bool_scale = dict(base_prim, unit_scale_m=True)
    try:
        validate_physical_primitives(bad_bool_scale, ctx="test")
        raise AssertionError("unit_scale_m=True 必须被拒绝")
    except ValueError as exc:
        assert "unit_scale_m" in str(exc)

    # 禁用 * 通配符与结构黑名单节点
    for bad_node in ("PROP_chair_*", "PROP_root", "PROP_floor"):
        mutated = json.loads(json.dumps(base_prim))
        mutated["props"][0]["node_name"] = bad_node
        try:
            validate_physical_primitives(mutated, ctx="test", check_prop_refs=False)
            raise AssertionError(f"应拒绝非法节点名 {bad_node}")
        except ValueError:
            pass

    # modes 引用不存在的 PROP 节点必须报错
    dangling = json.loads(json.dumps(base_prim))
    dangling["modes"]["seated_chat"]["hide_props"] = ["PROP_typo_missing"]
    try:
        validate_physical_primitives(dangling, ctx="test", check_prop_refs=True)
        raise AssertionError("悬空 PROP 引用必须报错")
    except ValueError as exc:
        assert "PROP_typo_missing" in str(exc)

    # 损坏的 .glb 魔数头必须报错
    fake_glb = tmp_path / "corrupt.glb"
    fake_glb.write_bytes(b"NOT_GLTF_HEADER_00000000")
    try:
        validate_glb_header(fake_glb, ctx="test")
        raise AssertionError("损坏 GLB 头必须报错")
    except ValueError:
        pass
    assert resolve_ergo_band("free", ctx="t") is None


def test_cli_init_preserves_hand_modes_and_save_archetype_atomic_guard(tmp_path: Path) -> None:
    _copy_archetypes_to(tmp_path)
    buf, orig = io.StringIO(), sys.stdout
    try:
        sys.stdout = buf
        assert cli_main(["init", "kyoto_tatami", "--archetype", "tatami_low_teahouse", "--root", str(tmp_path), "--json"]) == 0
        assert cli_main(["init", "free_arena", "--root", str(tmp_path), "--json"]) == 0
    finally:
        sys.stdout = orig

    card_p = tmp_path / "bundles" / "kyoto_tatami" / "scene_card.json"
    c_data = json.loads(card_p.read_text(encoding="utf-8"))
    c_data["modes"]["custom_closeup"] = {"label": "手写特写机位净席", "hide_props": ["PROP_low_chabudai_01"], "prop_transforms": {}}
    card_p.write_text(json.dumps(c_data, ensure_ascii=False, indent=2), encoding="utf-8")

    # 删除 stage.glb 测试冷启动缺失门禁 + --auto-build-glb 延迟自愈 + 手写 modes 无损保留
    glb_p = tmp_path / "bundles" / "kyoto_tatami" / "stage.glb"
    glb_p.unlink()
    try:
        build_scene_card(tmp_path, "kyoto_tatami", auto_build_glb=False)
        raise AssertionError("缺失 .glb 且未开 auto_build_glb 应报错")
    except FileNotFoundError as exc:
        assert "GLB_BINARY_MISSING" in str(exc)

    rebuilt = build_scene_card(tmp_path, "kyoto_tatami", auto_build_glb=True)
    assert "custom_closeup" in rebuilt["modes"]
    assert glb_p.is_file()

    # save-archetype 默认防覆盖 + --overwrite 放行
    rep = save_archetype(tmp_path, "kyoto_tatami", as_archetype_id="saved_kyoto_tatami", extends="_base_enclosed")
    assert rep["ok"] is True
    try:
        save_archetype(tmp_path, "kyoto_tatami", as_archetype_id="saved_kyoto_tatami")
        raise AssertionError("未传 overwrite 应拒绝覆盖已有原型")
    except FileExistsError:
        pass
    assert save_archetype(tmp_path, "kyoto_tatami", as_archetype_id="saved_kyoto_tatami", overwrite=True)["ok"] is True


def test_eastern_bamboo_benchmark_and_l2_glb_probe_positive_and_adversarial(tmp_path: Path) -> None:
    bamboo_dir = REPO_ROOT / "bundles" / "eastern_bamboo_teahouse"
    card = json.loads((bamboo_dir / "scene_card.json").read_text(encoding="utf-8"))
    chair = next(p for p in card["props"] if p["node_name"] == "PROP_armchair_01")
    assert chair["mount"]["seat_height_m"] == 0.47
    assert set(card["modes"]) >= {"seated_chat", "tea_side_table", "stand_lecture", "dance_clear"}

    if not shutil.which("node"):
        return

    env = dict(**__import__("os").environ)
    if Path("/opt/react-compiler/node_modules/three").is_dir() and not env.get("NODE_PATH"):
        env["NODE_PATH"] = "/opt/react-compiler/node_modules"

    proc = subprocess.run(
        ["node", str(PROBE_MJS), "--json", "--require-glb", str(bamboo_dir)],
        env=env, capture_output=True, text=True, check=False,
    )
    if proc.returncode == 3:
        return  # 当前环境无 three 时优雅跳过 L2
    res = json.loads(proc.stdout)
    assert res["ok"] is True, f"竹轩标杆包 L2 探针未通过: {res}"
    assert res["results"][0]["glb_probe"]["prop_count"] == 5

    # 验证狭长地铁车厢 (2.2m x 8.0m) + 教堂高台 (elevation_m=0.32m) + 高脚吧台 (0.74m) L2 全部绿灯
    _copy_archetypes_to(tmp_path)
    for sid, aid in (("sub_car", "narrow_transit_car"), ("plaza_hi", "church_plaza_open"), ("bar_hi", "bar_high_counter")):
        init_stage_bundle(tmp_path, sid, archetype_id=aid)
        p_ok = subprocess.run(
            ["node", str(PROBE_MJS), "--json", "--require-glb", str(tmp_path / "bundles" / sid)],
            env=env, capture_output=True, text=True, check=False,
        )
        assert p_ok.returncode == 0, f"{sid} ({aid}) L2 探针失败: {p_ok.stdout}"

    # 构造蓄意挡住胸口视线 + 局部原点被烘焙到 (0,0,0) 的违规 GLB，验证 L2 探针精准抓获
    bad_dir = tmp_path / "bundles" / "sub_car"
    b = GlbSceneBuilder()
    m0 = b.add_material("M", (0.3, 0.3, 0.3, 1.0))
    fm = b.add_box_mesh("F", (2.2, 0.08, 8.0), m0, center_offset=(0.0, -0.04, 0.0))
    b.add_node("Floor", mesh_idx=fm)
    # 故意将非原点椅子局部 translation 设为 (0,0,0) 模拟 export_apply=True 原点烘焙，且放一堵胸前挡板
    cm = b.merge_meshes_into_single("C", [make_cyl_part(0.2, 0.2, 0.43, (0.76, 0.215, -0.4), m0)])
    cn = b.add_node("PROP_bench_right_01", translation=(0.0, 0.0, 0.0), mesh_idx=cm)
    b.add_node("MOUNT_bench_01", translation=(0.68, 0.43, -0.4), parent_idx=cn)
    wm = b.merge_meshes_into_single("W", [make_box_part((1.2, 1.4, 0.3), (0.0, 0.7, 0.0), m0)])
    b.add_node("PROP_blocker_wall", translation=(-0.18, 0.0, 0.10), mesh_idx=wm)
    b.write_glb(bad_dir / "stage.glb")

    bad_card = json.loads((bad_dir / "scene_card.json").read_text(encoding="utf-8"))
    bad_card["props"].append({"node_name": "PROP_blocker_wall", "role": "wall", "pivot_m": [-0.18, 0.0, 0.10]})
    (bad_dir / "scene_card.json").write_text(json.dumps(bad_card), encoding="utf-8")

    p_bad = subprocess.run(
        ["node", str(PROBE_MJS), "--json", "--require-glb", str(bad_dir)],
        env=env, capture_output=True, text=True, check=False,
    )
    bad_out = json.loads(p_bad.stdout)
    assert bad_out["ok"] is False
    joined_errs = "\n".join(bad_out["results"][0]["errors"])
    assert "PROP_ORIGIN_BAKED" in joined_errs
    assert "LOS_CHEST_BLOCKED" in joined_errs or "LOS_HEAD_BLOCKED" in joined_errs


def test_preview_server_serves_glb_nosniff_and_blocks_encoded_traversal() -> None:
    srv = create_preview_server(REPO_ROOT, host="127.0.0.1", port=0)
    host, port = srv.server_address[:2]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with urlopen(f"http://{host}:{port}/bundles/eastern_bamboo_teahouse/stage.glb", timeout=3.0) as r:
            assert r.status == 200
            assert r.headers.get("Content-Type") == "model/gltf-binary"
            assert r.headers.get("X-Content-Type-Options") == "nosniff"
            assert r.read(4) == b"glTF"
        for attack in ("/bundles/%2e%2e/pyproject.toml", "/bundles/eastern_bamboo_teahouse%5c..%5cREADME.md"):
            try:
                urlopen(f"http://{host}:{port}{attack}", timeout=3.0)
                raise AssertionError(f"编码穿越请求未被拦截: {attack}")
            except HTTPError as err:
                assert err.code in (403, 404)
    finally:
        srv.shutdown()
        srv.server_close()


class TestArchetypesAndGlbUnittestBridge(unittest.TestCase):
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
    setattr(TestArchetypesAndGlbUnittestBridge, _k, _bind(_v))
