"""stage_foundry 统一命令行入口（index / list / build-anchored / build-pano / lint）。

流水线索引：
  §0 受控规则表：跨仓默认路径与环境变量键
  §1 公开主干编排函数：main() 参数解析与子命令分发
  §2 底层子命令算子：_cmd_index / _cmd_list / _cmd_build_anchored / _cmd_build_pano / _cmd_lint
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path
from typing import Any

from .indexer import build_scene_index, load_scene_index
from .pano_tools import NATURE_PRESETS, build_anchored_panos, build_nature_panoramas

# ==============================================================================
# §0 受控规则表
# ==============================================================================

ENV_VMD_STUDIO_REPO = "VMD_STUDIO_REPO"
DEFAULT_VMD_STUDIO_REPO = Path(__file__).resolve().parents[2] / "vmd_studio_repo"
LINT_REL_PATH = Path("scripts/lint_3d_stage.mjs")


# ==============================================================================
# §1 公开主干编排函数
# ==============================================================================

def main(argv: list[str] | None = None) -> int:
    """Step 1 构建子命令解析器 -> Step 2 解析参数 -> Step 3 委派对应子命令并返回退出码。"""
    ap = argparse.ArgumentParser(prog="stage_foundry", description="VMD Studio 3D Stage Asset Foundry CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_idx = sub.add_parser("index", help="扫描 bundles/ 校验 scene_card.json 并写出 scene_index.json")
    p_idx.add_argument("--root", type=Path, default=Path.cwd(), help="stage_foundry 仓库根目录")
    p_idx.add_argument("--no-write", action="store_true", help="仅校验并输出，不写回 scene_index.json")
    p_idx.add_argument("--json", action="store_true", help="输出结构化 JSON")

    p_ls = sub.add_parser("list", help="列出场景库中已登记的舞台包")
    p_ls.add_argument("--root", type=Path, default=Path.cwd(), help="stage_foundry 仓库根目录")
    p_ls.add_argument("--season", default=None, help="按季节过滤（spring/summer/autumn/winter）")
    p_ls.add_argument("--luma", default=None, help="按亮度带过滤（dark/mid/mid-bright/bright）")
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
    p_anc.add_argument("--json", action="store_true")

    p_pano = sub.add_parser("build-pano", help="构建 4 段远景柔焦无缝 360° 环景（3 主题）")
    p_pano.add_argument("--src", required=True, type=Path, help="输入 16:9 / 21:9 母板图片路径")
    p_pano.add_argument("--out-dir", type=Path, required=True, help="输出贴图目录")
    p_pano.add_argument("--prefix", required=True, help="输出文件前缀")
    p_pano.add_argument("--preset", default="autumn", choices=sorted(NATURE_PRESETS))
    p_pano.add_argument("--blur", type=float, default=None)
    p_pano.add_argument("--y0", type=float, default=None)
    p_pano.add_argument("--y1", type=float, default=None)
    p_pano.add_argument("--json", action="store_true")

    p_lint = sub.add_parser("lint", help="委托 $VMD_STUDIO_REPO/scripts/lint_3d_stage.mjs 执行几何与安全安检")
    p_lint.add_argument("target", type=Path, help="待检 stage.mjs 路径或 bundle 目录")
    p_lint.add_argument("--vmd-studio-repo", type=Path, default=None, help="覆盖 VMD_STUDIO_REPO 路径")
    p_lint.add_argument("--strict", action=argparse.BooleanOptionalAction, default=True, help="启用严格模式（默认开启）")
    p_lint.add_argument("--json", action="store_true", help="透传 --json 输出")

    args = ap.parse_args(argv)
    dispatch = {
        "index": _cmd_index,
        "list": _cmd_list,
        "build-anchored": _cmd_build_anchored,
        "build-pano": _cmd_build_pano,
        "lint": _cmd_lint,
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
    if args.season:
        cards = [c for c in cards if args.season in c.get("seasons", [])]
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
        y0=args.y0, y1=args.y1, blur_r=args.blur,
    )
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        for o in rep["outputs"]:
            print(f"[{o['season']:6s}] {Path(o['path']).name} {o['width']}x{o['height']} seam={o['seam_mae']:.3f}")
    return 0


def _cmd_build_pano(args: argparse.Namespace) -> int:
    rep = build_nature_panoramas(
        args.src, args.out_dir, args.prefix, args.preset,
        blur_override=args.blur, y0_override=args.y0, y1_override=args.y1,
    )
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        for o in rep["outputs"]:
            print(f"[pano] {Path(o['path']).name} {o['width']}x{o['height']} seam={o['seam_mae']:.3f}")
    return 0


def _cmd_lint(args: argparse.Namespace) -> int:
    lint_script = _resolve_lint_script(args.vmd_studio_repo)
    target = args.target
    if target.is_dir():
        target = target / "stage.mjs"
    if not target.is_file():
        raise FileNotFoundError(f"未找到待检舞台文件: {target}")
    cmd = ["node", str(lint_script), str(target.resolve())]
    if args.strict:
        cmd.append("--strict")
    if args.json:
        cmd.append("--json")
    proc = subprocess.run(cmd, check=False)
    return int(proc.returncode)


def _resolve_lint_script(override_repo: Path | None) -> Path:
    if override_repo is not None:
        repo = override_repo
    elif os.environ.get(ENV_VMD_STUDIO_REPO):
        repo = Path(os.environ[ENV_VMD_STUDIO_REPO])
    else:
        repo = DEFAULT_VMD_STUDIO_REPO
    script = (repo / LINT_REL_PATH).resolve()
    if not script.is_file():
        raise FileNotFoundError(f"未找到 lint_3d_stage.mjs: {script}（请设置环境变量 {ENV_VMD_STUDIO_REPO}）")
    return script
