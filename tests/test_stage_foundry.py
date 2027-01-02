"""stage_foundry 契约、贴图规格闭环、独立双层安检与试景服务单元测试。"""
from __future__ import annotations

import inspect
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
from typing import Any
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import urlopen

try:
    import pytest  # type: ignore[import-not-found]
except ModuleNotFoundError:  # pragma: no cover
    class _RaisesCtx:
        def __init__(self, exc_type: type[BaseException], match: str | None = None) -> None:
            self.exc_type, self.match = exc_type, match
        def __enter__(self) -> _RaisesCtx: return self
        def __exit__(self, exc_type: Any, exc_val: Any, tb: Any) -> bool:
            if exc_type is None: raise AssertionError(f"未抛出预期异常 {self.exc_type.__name__}")
            if not issubclass(exc_type, self.exc_type): return False
            if self.match and not re.search(self.match, str(exc_val)): raise AssertionError(f"{exc_val!r} 未匹配 {self.match!r}")
            return True
    class _PytestShim:
        _IS_FALLBACK = True
        raises = staticmethod(lambda exc, match=None: _RaisesCtx(exc, match))
    pytest = _PytestShim()  # type: ignore[assignment]

from stage_foundry.cli import main as cli_main
from stage_foundry.indexer import (
    SCENE_CARD_SCHEMA,
    SCENE_INDEX_SCHEMA,
    audit_bundle_self_contained,
    build_scene_index,
    load_scene_index,
    validate_scene_card,
)
from stage_foundry.preview_server import create_preview_server

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_indexer_validates_all_8_bundles_and_zero_texture_leaks() -> None:
    expected_count = len(list((REPO_ROOT / "bundles").glob("*/scene_card.json")))
    payload = build_scene_index(REPO_ROOT, write=False)
    assert payload["schema_version"] == SCENE_INDEX_SCHEMA
    assert expected_count >= 9
    assert payload["bundle_count"] == expected_count
    assert len(payload["cards"]) == expected_count

    ids = [c["stage_id"] for c in payload["cards"]]
    assert ids == sorted(ids)
    assert "four_seasons_anchored_valley" in ids
    assert "volcanic_basalt_caldera" in ids

    anchored = next(c for c in payload["cards"] if c["stage_id"] == "four_seasons_anchored_valley")
    assert anchored["supports_timelapse"] is True
    assert anchored["seasons"] == ["spring", "summer", "autumn", "winter"]
    assert anchored["default_theme"] == "timelapse"

    for mjs_path in sorted((REPO_ROOT / "bundles").glob("*/stage.mjs")):
        text = mjs_path.read_text(encoding="utf-8")
        assert "../textures/" not in text, f"发现跨目录贴图路径泄漏: {mjs_path}"
        assert "..\\textures\\" not in text, f"发现反斜杠路径泄漏: {mjs_path}"


def test_validate_scene_card_rejects_bad_schema_and_texture_leak(tmp_path: Path) -> None:
    bundle = tmp_path / "demo_stage"
    bundle.mkdir()
    stage_mjs = bundle / "stage.mjs"
    stage_mjs.write_text("export const STAGE_META = { id: 'demo_stage' };\n", encoding="utf-8")

    base_card = {
        "schema_version": SCENE_CARD_SCHEMA, "stage_id": "demo_stage", "title": "Demo Stage",
        "archetype": "pure_nature_demo", "seasons": ["spring"], "supports_timelapse": False,
        "mood_tags": ["serene"], "luma_band": "mid", "anchors": ["brook"], "topology": "arena_360",
        "deck_radius_m": 4.6, "recommended_aspects": ["16:9"], "themes": ["daylight"],
        "default_theme": "daylight", "entry_mjs": "stage.mjs", "source": "synthetic",
    }
    assert validate_scene_card(base_card, bundle)["stage_id"] == "demo_stage"

    # 1. 缺少必填键
    missing_key = dict(base_card)
    del missing_key["anchors"]
    with pytest.raises(ValueError, match="缺少必填键"):
        validate_scene_card(missing_key, bundle)

    # 2. 错误 schema_version
    bad_schema = dict(base_card, schema_version="vmd_scene_card.v99")
    with pytest.raises(ValueError, match="schema_version"):
        validate_scene_card(bad_schema, bundle)

    # 3. default_theme 不在 themes 内
    bad_theme = dict(base_card, default_theme="nonexistent")
    with pytest.raises(ValueError, match="default_theme"):
        validate_scene_card(bad_theme, bundle)

    # 4. stage.mjs 含 ../textures/ 或任意相对父级目录越界引用
    stage_mjs.write_text("const u = new URL('../textures/foo.jpg', import.meta.url);\n", encoding="utf-8")
    with pytest.raises(ValueError, match="相对父级目录越界引用"):
        validate_scene_card(base_card, bundle)

    stage_mjs.write_text("const h = new URL('../shared/helper.mjs', import.meta.url);\n", encoding="utf-8")
    with pytest.raises(ValueError, match="相对父级目录越界引用"):
        validate_scene_card(base_card, bundle)


def test_build_scene_index_rejects_orphan_mjs_without_scene_card(tmp_path: Path) -> None:
    orphan = tmp_path / "bundles" / "orphan_stage"
    orphan.mkdir(parents=True)
    (orphan / "stage.mjs").write_text("export const STAGE_META = { id: 'orphan_stage' };\n", encoding="utf-8")
    with pytest.raises(ValueError, match="缺少 scene_card.json"):
        build_scene_index(tmp_path, write=False)


def test_l1_audit_rejects_drive_paths_remote_urls_nondeterminism_and_meta_drift(tmp_path: Path) -> None:
    bundle = tmp_path / "guard_stage"
    bundle.mkdir()
    card = {
        "schema_version": SCENE_CARD_SCHEMA, "stage_id": "guard_stage", "title": "Guard Stage",
        "archetype": "nature_guard", "seasons": ["winter"], "supports_timelapse": False,
        "mood_tags": ["calm"], "luma_band": "dark", "anchors": ["ice"], "topology": "arena_360",
        "deck_radius_m": 4.6, "recommended_aspects": ["16:9"], "themes": ["frost"],
        "default_theme": "frost", "entry_mjs": "stage.mjs", "source": "synthetic",
    }
    (bundle / "scene_card.json").write_text(json.dumps(card), encoding="utf-8")
    mjs = bundle / "stage.mjs"

    for bad_snippet, pattern in (
        ("const p = 'C:/local_assets/pano.jpg';", "绝对路径或外链"),
        ("const u = 'https://example.com/a.jpg';", "绝对路径或外链"),
        ("const u = new URL('./assets/a.jpg', import.meta.url);", "./textures/"),
    ):
        mjs.write_text(f"export const STAGE_META = {{ id: 'guard_stage' }};\n{bad_snippet}\n", encoding="utf-8")
        with pytest.raises(ValueError, match=pattern):
            validate_scene_card(card, bundle)

    mjs.write_text("export const STAGE_META = { id: 'guard_stage', default_theme: 'wrong' };\n", encoding="utf-8")
    with pytest.raises(ValueError, match="STAGE_META.default_theme"):
        validate_scene_card(card, bundle)

    mjs.write_text("export const STAGE_META = { id: 'guard_stage', default_theme: 'frost' };\n", encoding="utf-8")
    with pytest.raises(ValueError, match="重复元素"):
        validate_scene_card(dict(card, themes=["frost", "frost"]), bundle)

    mjs.write_text(
        "export const STAGE_META = { id: 'guard_stage', engine: 'vmd_stage_module_v1', default_theme: 'frost', deck_radius_m: 4.6 };\n"
        "_preloadAllPanos();\nexport function createStage() { return Math.random(); }\n",
        encoding="utf-8",
    )
    rep = audit_bundle_self_contained(bundle)
    assert rep["ok"] is False and any("Math.random()" in e for e in rep["errors"]) and any("_preloadAllPanos()" in e for e in rep["errors"])

    bad_root = tmp_path / "bad_idx_repo"
    bad_root.mkdir()
    (bad_root / "scene_index.json").write_text('{"schema_version": "bad.v0", "bundle_count": 0, "cards": []}', encoding="utf-8")
    with pytest.raises(ValueError, match="schema_version"):
        load_scene_index(bad_root)


def test_all_repo_modules_respect_16kb_budget_inverted_pyramid_and_zero_drive_paths() -> None:
    drive_re = re.compile(r"[A-Za-z]:[/\\]ai_tool")
    skip_dirs = {".git", "__pycache__", ".pytest_cache"}
    binary_exts = {".jpg", ".jpeg", ".png", ".webp", ".glb", ".gltf", ".mp4", ".mov", ".wav", ".mp3", ".bin"}
    for p in sorted(REPO_ROOT.rglob("*")):
        if p.is_file() and not (skip_dirs & set(p.parts)) and p.suffix.lower() not in binary_exts:
            assert not drive_re.search(p.read_text(encoding="utf-8")), f"{p.relative_to(REPO_ROOT)} 残留本地盘符路径"

    for mod_file in [*sorted((REPO_ROOT / "stage_foundry").iterdir()), *sorted((REPO_ROOT / "tests").iterdir()), *sorted((REPO_ROOT / "bundles").glob("*/*.py"))]:
        if mod_file.is_file() and mod_file.suffix in {".py", ".mjs"}:
            assert mod_file.stat().st_size < 16384, f"{mod_file.name} 超出 16KB 预算"
            assert len(mod_file.read_text(encoding="utf-8").splitlines()) <= 400, f"{mod_file.name} 超出 400 行预算"

    for bundle_dir in sorted((REPO_ROOT / "bundles").iterdir()):
        if bundle_dir.is_dir():
            rep = audit_bundle_self_contained(bundle_dir, repo_root=REPO_ROOT)
            assert rep["ok"] is True and rep["lines"] <= 400
            assert not any("倒金字塔" in w for w in rep["warnings"])


def test_cli_commands_and_standalone_preview_server(tmp_path: Path) -> None:
    idx = load_scene_index(REPO_ROOT)
    expected_count = idx["bundle_count"]
    expected_winter = sum(1 for c in idx["cards"] if "winter" in c["seasons"] or "any" in c["seasons"])
    buf, orig_stdout = io.StringIO(), sys.stdout
    try:
        sys.stdout = buf
        assert cli_main(["list", "--root", str(REPO_ROOT), "--season", "winter", "--json"]) == 0
        assert json.loads(buf.getvalue())["bundle_count"] == expected_winter
        buf.seek(0)
        buf.truncate(0)
        assert cli_main(["lint", "--all", "--root", str(REPO_ROOT), "--strict", "--json"]) == 0
        lint_out = json.loads(buf.getvalue())
        assert lint_out["ok"] is True and lint_out["bundle_count"] == expected_count
    finally:
        sys.stdout = orig_stdout

    srv = create_preview_server(REPO_ROOT, host="127.0.0.1", port=0)
    host, port = srv.server_address[:2]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with urlopen(f"http://{host}:{port}/", timeout=3.0) as r:
            assert r.status == 200 and "1.65m 舞者/净空尺" in r.read().decode("utf-8")
        with urlopen(f"http://{host}:{port}/api/scene_index.json", timeout=3.0) as r:
            assert json.loads(r.read().decode("utf-8"))["bundle_count"] == expected_count
        with urlopen(f"http://{host}:{port}/bundles/winter_moonlit_ice_lake/stage.mjs", timeout=3.0) as r:
            assert r.status == 200 and b"STAGE_META" in r.read()
        with pytest.raises(HTTPError) as err_ctx:
            urlopen(f"http://{host}:{port}/bundles/..%2Fpyproject.toml", timeout=3.0)
        assert getattr(err_ctx, "value", None) is None or err_ctx.value.code in (403, 404)
    finally:
        srv.shutdown()
        srv.server_close()


def test_cli_responsibility_rejected_and_json_error_envelope(tmp_path: Path) -> None:
    expected = {
        ".pmx": "char_asset_foundry",
        ".vrm": "char_asset_foundry",
        ".vmd": "audio2dance",
        ".wav": "cadence-cut",
        ".mp4": "cadence-post",
    }
    for ext, owner in expected.items():
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            rc = cli_main(["lint", str(tmp_path / f"sample{ext}"), "--json"])
        assert rc == 1
        err_out = json.loads(buf.getvalue())
        assert err_out["ok"] is False
        assert f"RESPONSIBILITY_REJECTED [stage_foundry -> {owner}]" in err_out["error"]
        assert isinstance(err_out.get("fix_hint"), str) and err_out["fix_hint"]

    with pytest.raises(ValueError, match=r"RESPONSIBILITY_REJECTED \[stage_foundry -> char_asset_foundry\]"):
        cli_main(["lint", str(tmp_path / "avatar.vrm")])

    buf2 = io.StringIO()
    with patch("sys.stdout", buf2):
        rc2 = cli_main(["list", "--root", str(tmp_path / "missing_repo"), "--json"])
    assert rc2 == 1
    out2 = json.loads(buf2.getvalue())
    assert out2["ok"] is False and out2["error"] and out2["fix_hint"]


def test_cli_lint_degraded_flag_when_l2_probe_unavailable() -> None:
    fake_proc = subprocess.CompletedProcess(args=["node"], returncode=3, stdout="", stderr="")
    buf = io.StringIO()
    with patch("stage_foundry._cli_lint.shutil.which", return_value="node"), patch(
        "stage_foundry._cli_lint.subprocess.run", return_value=fake_proc
    ), patch("sys.stdout", buf):
        rc = cli_main(["lint", "--all", "--root", str(REPO_ROOT), "--json"])
    assert rc == 0
    out = json.loads(buf.getvalue())
    assert out["ok"] is True and out["degraded"] is True
    assert out["l2_geometry_probe"]["executed"] is False
    assert out["l2_geometry_probe"]["skipped_reason"] == "node_three_unavailable"


def test_license_and_dual_platform_launcher_hygiene() -> None:
    lic = (REPO_ROOT / "LICENSE").read_bytes()
    assert not lic.startswith(b"\xef\xbb\xbf") and b"\r\n" not in lic
    lic_txt = lic.decode("utf-8")
    assert "MIT License" in lic_txt and "CC0-1.0" in lic_txt

    cmd_raw = (REPO_ROOT / "bin" / "stage-foundry.cmd").read_bytes()
    assert not cmd_raw.startswith(b"\xef\xbb\xbf") and b"\r\n" in cmd_raw
    assert b"\n" not in cmd_raw.replace(b"\r\n", b"")
    cmd_txt = cmd_raw.decode("ascii")
    assert "STAGE_FOUNDRY_PYTHON" in cmd_txt and ".venv\\Scripts\\python.exe" in cmd_txt and "python" in cmd_txt

    sh_raw = (REPO_ROOT / "bin" / "stage-foundry").read_bytes()
    assert not sh_raw.startswith(b"\xef\xbb\xbf") and b"\r\n" not in sh_raw
    sh_txt = sh_raw.decode("utf-8")
    assert sh_txt.startswith("#!/usr/bin/env sh\n")
    assert "STAGE_FOUNDRY_PYTHON" in sh_txt and ".venv/bin/python" in sh_txt and "stage_foundry" in sh_txt


if getattr(pytest, "_IS_FALLBACK", False):  # pragma: no cover
    class TestStageFoundryUnittestBridge(unittest.TestCase):
        pass
    def _bind_test(fn: Any) -> Any:
        needs_tmp = "tmp_path" in inspect.signature(fn).parameters
        def _method(self: unittest.TestCase) -> None:
            if needs_tmp:
                with tempfile.TemporaryDirectory() as td: fn(Path(td))
            else: fn()
        _method.__name__ = fn.__name__
        return _method
    for _nm, _fn in [kv for kv in globals().items() if kv[0].startswith("test_") and callable(kv[1])]:
        setattr(TestStageFoundryUnittestBridge, _nm, _bind_test(_fn))
