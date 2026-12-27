"""stage_foundry 统一命令行入口（index / list / build-anchored / build-pano / lint / preview）。

流水线索引：
  §0 受控规则表：本仓内生几何探针路径与可选跨仓复核环境变量键
  §1 公开主干编排函数：main() 参数解析与子命令分发
  §2 底层子命令算子：_cmd_index / _cmd_list / _cmd_build_anchored / _cmd_build_pano / _cmd_lint / _cmd_preview
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .anchored_pano import build_anchored_panos
from .indexer import (
    ALLOWED_LUMA_BANDS,
    ALLOWED_SEASONS,
    audit_bundle_self_contained,
    build_scene_index,
    load_scene_index,
)
from .pano_tools import BUNDLE_PANO_SPECS, NATURE_PRESETS, build_bundle_panoramas, build_nature_panoramas
from .preview_server import run_preview_server

# ==============================================================================
# §0 受控规则表（默认 100% 本仓独立运行，零外部主仓路径强耦合）
# ==============================================================================

BUILTIN_PROBE_SCRIPT = Path(__file__).resolve().with_name("stage_probe.mjs")
ENV_VMD_STUDIO_REPO = "VMD_STUDIO_REPO"
EXTERNAL_LINT_REL_PATH = Path("scripts/lint_3d_stage.mjs")


# ==============================================================================
# §1 公开主干编排函数
# ==============================================================================

def main(argv: list[str] | None = None) -> int:
    """Step 1 构建子命令解析器 -> Step 2 解析受控参数 -> Step 3 委派对应子命令并返回退出码。"""
    ap = argparse.ArgumentParser(prog="stage_foundry", description="Standalone 3D Stage Asset Foundry & Scene Library CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_idx = sub.add_parser("index", help="扫描 bundles/ 校验 scene_card.json 并写出 scene_index.json")
    p_idx.add_argument("--root", type=Path, default=Path.cwd(), help="stage_foundry 仓库根目录")
    p_idx.add_argument("--no-write", action="store_true", help="仅校验并输出，不写回 scene_index.json")
    p_idx.add_argument("--json", action="store_true", help="输出结构化 JSON")

    p_ls = sub.add_parser("list", help="列出场景库中已登记的舞台包")
    p_ls.add_argument("--root", type=Path, default=Path.cwd(), help="stage_foundry 仓库根目录")
    p_ls.add_argument("--season", default=None, choices=sorted(ALLOWED_SEASONS), help="按季节过滤")
    p_ls.add_argument("--luma", default=None, choices=sorted(ALLOWED_LUMA_BANDS), help="按亮度带过滤")
    p_ls.add_argument("--json", action="store_true", help="输出结构化 JSON")

    p_anc = sub.add_parser("build-anchored", help="构建非克隆同址四季 4800×640 无缝环景")
    p_anc.add_argument("--spring", required=True, type=Path, help="春季主母板图片路径")
    p_anc.add_argument("--summer", type=Path, default=None, help="夏季对齐母板（可选）")
    p_anc.add_argument("--autumn", type=Path, default=None, help="秋季对齐母板（可选）")
    p_anc.add_argument("--winter", type=Path, default=None, help="冬季对齐母板（可选）")
    p_anc.add_argument("--out-dir", type=Path, default=Path("bundles/four_seasons_anchored_valley/textures"))
    p_anc.add_argument("--prefix", default="anchored_valley")
    p_anc.add_argument("--y0", type=float, default=0.08)
    p_anc.add_argument("--y1", type=float, default=0.82)
    p_anc.add_argument("--blur", type=float, default=1.6)
    p_anc.add_argument("--quality", type=int, default=93)
    p_anc.add_argument("--json", action="store_true")

    p_pano = sub.add_parser("build-pano", help="构建 4 段远景柔焦无缝 360° 环景（支持 --bundle 一键对齐贴图命名）")
    p_pano.add_argument("--src", required=True, type=Path, help="输入 16:9 / 21:9 母板图片路径")
    p_pano.add_argument("--bundle", choices=sorted(BUNDLE_PANO_SPECS), default=None, help="按舞台包 ID 自动推导目录/前缀/预设")
    p_pano.add_argument("--root", type=Path, default=Path.cwd(), help="配合 --bundle 使用的仓库根目录")
    p_pano.add_argument("--out-dir", type=Path, default=None, help="输出贴图目录（未传 --bundle 时必填）")
    p_pano.add_argument("--prefix", default=None, help="输出文件前缀（未传 --bundle 时必填）")
    p_pano.add_argument("--preset", default="autumn", choices=sorted(NATURE_PRESETS))
    p_pano.add_argument("--blur", type=float, default=None)
    p_pano.add_argument("--y0", type=float, default=None)
    p_pano.add_argument("--y1", type=float, default=None)
    p_pano.add_argument("--quality", type=int, default=93)
    p_pano.add_argument("--json", action="store_true")

    p_lint = sub.add_parser("lint", help="运行本仓独立双层安检（L1 纯 Python 契约沙盒 + L2 内置 Node Three.js 几何探针）")
    p_lint.add_argument("target", nargs="?", type=Path, default=None, help="待检 stage.mjs 或 bundle 目录（配合 --all 可省略）")
    p_lint.add_argument("--all", action="store_true", help="批量安检 --root/bundles 下全部舞台包")
    p_lint.add_argument("--root", type=Path, default=Path.cwd(), help="stage_foundry 仓库根目录")
    p_lint.add_argument("--require-three", action="store_true", help="强制要求运行 L2 Node Three.js 几何探针")
    p_lint.add_argument("--vmd-studio-repo", type=Path, default=None, help="可选：额外串联外部主仓 lint_3d_stage.mjs 复核")
    p_lint.add_argument("--strict", action=argparse.BooleanOptionalAction, default=True, help="启用严格模式（默认开启）")
    p_lint.add_argument("--json", action="store_true", help="输出结构化 JSON")

    p_prev = sub.add_parser("preview", help="启动内置 1.65m 舞者比例尺的本地 3D 舞台独立试景服务")
    p_prev.add_argument("--root", type=Path, default=Path.cwd(), help="stage_foundry 仓库根目录")
    p_prev.add_argument("--host", default="127.0.0.1", help="监听主机（默认 127.0.0.1）")
    p_prev.add_argument("--port", type=int, default=8765, help="监听端口（默认 8765）")
    p_prev.add_argument("--three-url", default=None, help="自定义 three.module.js ESM URL")

    args = ap.parse_args(argv)
    dispatch = {
        "index": _cmd_index,
        "list": _cmd_list,
        "build-anchored": _cmd_build_anchored,
        "build-pano": _cmd_build_pano,
        "lint": _cmd_lint,
        "preview": _cmd_preview,
    }
    return dispatch[args.cmd](args)


# ==============================================================================
# §2 底层子命令算子
# ==============================================================================

def _cmd_index(args: argparse.Namespace) -> int:
    payload = build_scene_index(args.root, write=not args.no_write)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"[index] schema={payload['schema_version']} bundles={payload['bundle_count']}")
        for c in payload["cards"]:
            print(f"  - {c['stage_id']} ({','.join(c['seasons'])}) themes={len(c['themes'])} default={c['default_theme']}")
    return 0


def _cmd_list(args: argparse.Namespace) -> int:
    idx = load_scene_index(args.root)
    cards: list[dict[str, Any]] = idx.get("cards", [])
    if args.season and args.season != "any":
        cards = [c for c in cards if args.season in c.get("seasons", []) or "any" in c.get("seasons", [])]
    if args.luma:
        cards = [c for c in cards if c.get("luma_band") == args.luma]
    if args.json:
        print(json.dumps({"bundle_count": len(cards), "cards": cards}, ensure_ascii=False, indent=2))
    else:
        for c in cards:
            print(f"{c['stage_id']:32s} | {c['luma_band']:10s} | {','.join(c['seasons']):26s} | {c['title']}")
    return 0


def _cmd_build_anchored(args: argparse.Namespace) -> int:
    rep = build_anchored_panos(
        spring_src=args.spring, out_dir=args.out_dir, prefix=args.prefix,
        summer_src=args.summer, autumn_src=args.autumn, winter_src=args.winter,
        y0=args.y0, y1=args.y1, blur_r=args.blur, quality=args.quality,
    )
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        for o in rep["outputs"]:
            print(f"[{o['season']:6s}] {Path(o['path']).name} {o['width']}x{o['height']} seam={o['seam_mae']:.3f}")
    return 0


def _cmd_build_pano(args: argparse.Namespace) -> int:
    if args.bundle:
        rep = build_bundle_panoramas(
            args.bundle, args.src, root_dir=args.root, out_dir=args.out_dir,
            blur_override=args.blur, y0_override=args.y0, y1_override=args.y1, quality=args.quality,
        )
    else:
        if args.out_dir is None or not args.prefix:
            raise ValueError("未指定 --bundle 时，必须同时提供 --out-dir 与 --prefix")
        rep = build_nature_panoramas(
            args.src, args.out_dir, args.prefix, args.preset,
            blur_override=args.blur, y0_override=args.y0, y1_override=args.y1, quality=args.quality,
        )
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        for o in rep["outputs"]:
            label = o.get("theme") or o.get("season") or "pano"
            print(f"[{label}] {Path(o['path']).name} {o['width']}x{o['height']} seam={o['seam_mae']:.3f}")
    return 0


def _cmd_lint(args: argparse.Namespace) -> int:
    bundle_dirs = _resolve_lint_bundle_dirs(args)
    l1_reports = [audit_bundle_self_contained(b, repo_root=args.root if args.all else None) for b in bundle_dirs]
    l1_ok = all(r["ok"] for r in l1_reports)

    l2_report: dict[str, Any] = {"executed": False, "ok": True}
    if shutil.which("node") and BUILTIN_PROBE_SCRIPT.is_file():
        cmd = ["node", str(BUILTIN_PROBE_SCRIPT), "--json", *(str(b / "stage.mjs") for b in bundle_dirs)]
        if not args.strict:
            cmd.append("--no-strict")
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode == 3 and not args.require_three:
            l2_report = {"executed": False, "ok": True, "skipped_reason": "node_three_unavailable"}
        else:
            parsed = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {"ok": False, "stderr": proc.stderr}
            l2_report = {"executed": True, **parsed}
    elif args.require_three:
        l2_report = {"executed": False, "ok": False, "error": "未找到 node 运行时或内置 stage_probe.mjs"}

    ext_ok = True
    ext_repo = args.vmd_studio_repo or (Path(os.environ[ENV_VMD_STUDIO_REPO]) if os.environ.get(ENV_VMD_STUDIO_REPO) and args.vmd_studio_repo is not None else None)
    if args.vmd_studio_repo is not None:
        ext_script = (ext_repo / EXTERNAL_LINT_REL_PATH).resolve()  # type: ignore[operator]
        if not ext_script.is_file():
            raise FileNotFoundError(f"未找到外部 lint_3d_stage.mjs: {ext_script}")
        for b in bundle_dirs:
            ecmd = ["node", str(ext_script), str((b / "stage.mjs").resolve())]
            if args.strict:
                ecmd.append("--strict")
            if args.json:
                ecmd.append("--json")
            eproc = subprocess.run(ecmd, capture_output=args.json, text=True, check=False)
            ext_ok = ext_ok and (eproc.returncode == 0)

    overall_ok = bool(l1_ok and l2_report.get("ok", False) and ext_ok)
    payload = {"ok": overall_ok, "bundle_count": len(bundle_dirs), "l1_static": l1_reports, "l2_geometry_probe": l2_report}
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for r in l1_reports:
            st = "PASS" if r["ok"] else "FAIL"
            print(f"[L1:{st}] {r['stage_id']} ({r['lines']}L, {r['bytes']}B)")
            for err in r["errors"]:
                print(f"  ! {err}")
        if l2_report.get("executed"):
            for r in l2_report.get("results", []):
                st = "PASS" if r["ok"] else "FAIL"
                print(f"[L2:{st}] {r['stage_id']} tris={r.get('total_triangles')} ground_err={r.get('max_ground_err_m')}m dispose={r.get('geometries_disposed')}")
                for err in r.get("errors", []):
                    print(f"  ! {err}")
    return 0 if overall_ok else 1


def _cmd_preview(args: argparse.Namespace) -> int:
    return run_preview_server(args.root, host=args.host, port=args.port, three_url=args.three_url)


def _resolve_lint_bundle_dirs(args: argparse.Namespace) -> list[Path]:
    if args.all:
        bundles_root = args.root.resolve() / "bundles"
        if not bundles_root.is_dir():
            raise FileNotFoundError(f"未找到 bundles 目录: {bundles_root}")
        return sorted((p for p in bundles_root.iterdir() if p.is_dir() and (p / "scene_card.json").is_file()), key=lambda p: p.name)
    if args.target is None:
        raise ValueError("请指定待检舞台路径，或传入 --all 扫描全库")
    t = args.target.resolve()
    if t.is_file() and t.suffix == ".mjs":
        return [t.parent]
    if t.is_dir() and (t / "stage.mjs").is_file():
        return [t]
    raise FileNotFoundError(f"未找到待检舞台目录或 stage.mjs: {args.target}")
