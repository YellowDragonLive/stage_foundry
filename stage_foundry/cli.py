"""stage_foundry 统一命令行入口（index / list / archetypes / init / build-card / save-archetype / build-anchored / build-pano / lint / preview）。

流水线索引：
  §0 受控规则表：本仓内生几何探针路径与可选跨仓复核环境变量键
  §1 公开主干编排函数：main() 参数解析与子命令分发
  §2 底层子命令算子：索引、开放原型检索与反向提炼、脚手架开荒、卡带拍平与双层安检
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from ._cli_assets import register_asset_parsers
from ._cli_lint import (
    BUILTIN_PROBE_SCRIPT,
    ENV_VMD_STUDIO_REPO,
    EXTERNAL_LINT_REL_PATH,
    FORBIDDEN_LINT_EXT_OWNERS,
    CliError,
    default_fix_hint,
    resolve_lint_bundle_dirs,
    run_lint_command,
)
from .anchored_pano import build_anchored_panos
from .archetypes import list_archetypes, save_archetype
from .card_builder import build_scene_card, init_stage_bundle
from .indexer import (
    ALLOWED_LUMA_BANDS,
    ALLOWED_SEASONS,
    build_scene_index,
    load_scene_index,
)
from .pano_tools import BUNDLE_PANO_SPECS, NATURE_PRESETS, build_bundle_panoramas, build_nature_panoramas
from .preview_server import run_preview_server

# ==============================================================================
# §0 受控规则表（默认 100% 本仓独立运行，零外部主仓路径强耦合）
# ==============================================================================

REPO_ROOT = Path(__file__).resolve().parent.parent


def _default_root() -> Path:
    cwd = Path.cwd()
    return cwd if (cwd / "bundles").is_dir() or (cwd / "scene_index.json").is_file() else REPO_ROOT


# ==============================================================================
# §1 公开主干编排函数
# ==============================================================================

def main(argv: list[str] | None = None) -> int:
    """Step 1 构建子命令解析器 -> Step 2 解析受控参数 -> Step 3 委派对应子命令并返回退出码。"""
    ap = argparse.ArgumentParser(prog="stage_foundry", description="Standalone 3D Stage Asset Foundry & Open Archetype CLI v0.2")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_idx = sub.add_parser("index", help="扫描 bundles/ 校验封板 scene_card.json 并写出 scene_index.json")
    p_idx.add_argument("--root", type=Path, default=_default_root())
    p_idx.add_argument("--no-write", action="store_true")
    p_idx.add_argument("--json", action="store_true")

    p_ls = sub.add_parser("list", help="列出场景库中已登记的舞台包")
    p_ls.add_argument("--root", type=Path, default=_default_root())
    p_ls.add_argument("--season", default=None, choices=sorted(ALLOWED_SEASONS))
    p_ls.add_argument("--luma", default=None, choices=sorted(ALLOWED_LUMA_BANDS))
    p_ls.add_argument("--json", action="store_true")

    p_arch = sub.add_parser("archetypes", help="列出 <root>/archetypes/*.json 中所有开放场景原型")
    p_arch.add_argument("--root", type=Path, default=_default_root())
    p_arch.add_argument("--include-abstract", action="store_true", help="同时显示 _base_* 抽象母版")
    p_arch.add_argument("--json", action="store_true")

    p_init = sub.add_parser("init", help="一键开荒新 1.0m 真米制舞台包（可选套用 --archetype 或自由开荒）")
    p_init.add_argument("stage_id", help="新建舞台包 ID（小写字母与下划线）")
    p_init.add_argument("--archetype", default=None, help="可选：继承的开放原型 ID")
    p_init.add_argument("--title", default=None, help="可选：舞台显示标题")
    p_init.add_argument("--root", type=Path, default=_default_root())
    p_init.add_argument("--json", action="store_true")

    p_bc = sub.add_parser("build-card", help="扫描 stage.glb 实测几何、静态拍平 extends 并保留手写 modes{} 写出 scene_card.json")
    p_bc.add_argument("stage_id", help="目标舞台包 ID")
    p_bc.add_argument("--archetype", default=None, help="可选：切换或显式指定原型 ID")
    p_bc.add_argument("--auto-build-glb", action="store_true", help="若 stage.glb 缺失则自动调用同包 build_stage_glb.py 生成")
    p_bc.add_argument("--root", type=Path, default=_default_root())
    p_bc.add_argument("--json", action="store_true")

    p_sa = sub.add_parser("save-archetype", help="将已调优的舞台卡带反向沉淀为 <root>/archetypes/<id>.json 可复用新原型")
    p_sa.add_argument("stage_id", help="源舞台包 ID")
    p_sa.add_argument("--as", dest="as_id", required=True, help="新原型 ID")
    p_sa.add_argument("--extends", default=None, help="可选：记录父级基础母版 ID")
    p_sa.add_argument("--title", default=None, help="可选：新原型标题")
    p_sa.add_argument("--overwrite", action="store_true", help="允许覆盖同名已存在原型")
    p_sa.add_argument("--root", type=Path, default=_default_root())
    p_sa.add_argument("--json", action="store_true")

    p_anc = sub.add_parser("build-anchored", help="构建非克隆同址四季 4800×640 无缝环景")
    p_anc.add_argument("--spring", required=True, type=Path)
    p_anc.add_argument("--summer", type=Path, default=None)
    p_anc.add_argument("--autumn", type=Path, default=None)
    p_anc.add_argument("--winter", type=Path, default=None)
    p_anc.add_argument("--out-dir", type=Path, default=Path("bundles/four_seasons_anchored_valley/textures"))
    p_anc.add_argument("--prefix", default="anchored_valley")
    p_anc.add_argument("--y0", type=float, default=0.08)
    p_anc.add_argument("--y1", type=float, default=0.82)
    p_anc.add_argument("--blur", type=float, default=1.6)
    p_anc.add_argument("--quality", type=int, default=93)
    p_anc.add_argument("--json", action="store_true")

    p_pano = sub.add_parser("build-pano", help="构建 4 段远景柔焦无缝 360° 环景")
    p_pano.add_argument("--src", required=True, type=Path)
    p_pano.add_argument("--bundle", choices=sorted(BUNDLE_PANO_SPECS), default=None)
    p_pano.add_argument("--root", type=Path, default=_default_root())
    p_pano.add_argument("--out-dir", type=Path, default=None)
    p_pano.add_argument("--prefix", default=None)
    p_pano.add_argument("--preset", default="autumn", choices=sorted(NATURE_PRESETS))
    p_pano.add_argument("--blur", type=float, default=None)
    p_pano.add_argument("--y0", type=float, default=None)
    p_pano.add_argument("--y1", type=float, default=None)
    p_pano.add_argument("--quality", type=int, default=93)
    p_pano.add_argument("--json", action="store_true")

    p_lint = sub.add_parser("lint", help="运行本仓独立双层安检（L1 纯 Python 契约沙盒 + L2 内置 Node Three.js/.glb 探针）")
    p_lint.add_argument("target", nargs="?", type=Path, default=None)
    p_lint.add_argument("--all", action="store_true")
    p_lint.add_argument("--root", type=Path, default=_default_root())
    p_lint.add_argument("--require-three", action="store_true")
    p_lint.add_argument("--require-glb", action="store_true", help="强制要求含 entry_glb 的卡带本地已生成 .glb 二进制")
    p_lint.add_argument("--vmd-studio-repo", type=Path, default=None)
    p_lint.add_argument("--strict", action=argparse.BooleanOptionalAction, default=True)
    p_lint.add_argument("--json", action="store_true")

    p_prev = sub.add_parser("preview", help="启动内置 1.65m 比例尺与实时 modes 切换的本地 3D 试景台")
    p_prev.add_argument("--root", type=Path, default=_default_root())
    p_prev.add_argument("--host", default="127.0.0.1")
    p_prev.add_argument("--port", type=int, default=8765)
    p_prev.add_argument("--three-url", default=None)

    asset_dispatch = register_asset_parsers(sub, _default_root)
    args = ap.parse_args(argv)
    dispatch = {
        **asset_dispatch,
        "index": _cmd_index,
        "list": _cmd_list,
        "archetypes": _cmd_archetypes,
        "init": _cmd_init,
        "build-card": _cmd_build_card,
        "save-archetype": _cmd_save_archetype,
        "build-anchored": _cmd_build_anchored,
        "build-pano": _cmd_build_pano,
        "lint": run_lint_command,
        "preview": _cmd_preview,
    }
    try:
        return dispatch[args.cmd](args)
    except Exception as exc:
        if getattr(args, "json", False):
            fix_hint = getattr(exc, "fix_hint", None) or default_fix_hint(exc)
            print(json.dumps({"ok": False, "error": str(exc), "fix_hint": fix_hint}, ensure_ascii=False, indent=2))
            return 1
        raise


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
            print(f"  - {c['stage_id']} ({','.join(c['seasons'])}) arch={c['archetype']}")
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


def _cmd_archetypes(args: argparse.Namespace) -> int:
    items = list_archetypes(args.root, include_abstract=args.include_abstract)
    if args.json:
        print(json.dumps({"count": len(items), "archetypes": items}, ensure_ascii=False, indent=2))
    else:
        for it in items:
            ext = f" (extends {it['extends']})" if it.get("extends") else ""
            print(f"{it['archetype_id']:30s} | {it['title']}{ext}")
    return 0


def _cmd_init(args: argparse.Namespace) -> int:
    rep = init_stage_bundle(args.root, args.stage_id, archetype_id=args.archetype, title=args.title)
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print(f"[init] 已创建 {rep['bundle_dir']} (archetype={rep['archetype']})")
    return 0


def _cmd_build_card(args: argparse.Namespace) -> int:
    card = build_scene_card(args.root, args.stage_id, archetype_id=args.archetype, auto_build_glb=args.auto_build_glb, write=True)
    if args.json:
        print(json.dumps(card, ensure_ascii=False, indent=2))
    else:
        print(f"[build-card] {card['stage_id']} props={len(card.get('props', []))} modes={list(card.get('modes', {}))}")
    return 0


def _cmd_save_archetype(args: argparse.Namespace) -> int:
    rep = save_archetype(args.root, args.stage_id, as_archetype_id=args.as_id, extends=args.extends, title=args.title, overwrite=args.overwrite)
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print(f"[save-archetype] 已沉淀新原型 {rep['archetype_id']} -> {rep['path']} ({rep['bytes']} B)")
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


def _cmd_preview(args: argparse.Namespace) -> int:
    return run_preview_server(args.root, host=args.host, port=args.port, three_url=args.three_url)


_cmd_lint = run_lint_command
_resolve_lint_bundle_dirs = resolve_lint_bundle_dirs
