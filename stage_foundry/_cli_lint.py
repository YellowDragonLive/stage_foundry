"""stage_foundry CLI 双层安检（L1 静态契约 + L2 Node 几何探针）与越权资产拒单门禁。

流水线索引：
  §0 受控规则表：内置探针路径、越权资产扩展名责任路由与默认修复提示
  §1 公开主干编排：run_lint_command() / resolve_lint_bundle_dirs() / CliError
  §2 底层辅助算子：L2 探针调度与外挂脚本复核
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any

from .indexer import audit_bundle_self_contained

# ==============================================================================
# §0 受控规则表
# ==============================================================================

BUILTIN_PROBE_SCRIPT = Path(__file__).resolve().with_name("stage_probe.mjs")
ENV_VMD_STUDIO_REPO = "VMD_STUDIO_REPO"
EXTERNAL_LINT_REL_PATH = Path("scripts/lint_3d_stage.mjs")

FORBIDDEN_LINT_EXT_OWNERS: dict[str, tuple[str, str]] = {
    ".pmx": (
        "char_asset_foundry",
        "请将 .pmx 角色资产交由 char_asset_foundry 体检与出包；stage_foundry lint 仅受理舞台目录、stage.mjs 或 stage.glb。",
    ),
    ".vrm": (
        "char_asset_foundry",
        "请将 .vrm 角色资产交由 char_asset_foundry 体检与出包；stage_foundry lint 仅受理舞台目录、stage.mjs 或 stage.glb。",
    ),
    ".vmd": (
        "audio2dance",
        "请将 .vmd 动作/镜头资产交由 audio2dance 或 cadence-cam 处理；stage_foundry lint 仅受理舞台目录、stage.mjs 或 stage.glb。",
    ),
    ".wav": (
        "cadence-cut",
        "请将 .wav 音频资产交由 cadence-cut 处理；stage_foundry lint 仅受理舞台目录、stage.mjs 或 stage.glb。",
    ),
    ".mp4": (
        "cadence-post",
        "请将 .mp4 视频资产交由 cadence-post 处理；stage_foundry lint 仅受理舞台目录、stage.mjs 或 stage.glb。",
    ),
}


class CliError(ValueError):
    """携带可行动 fix_hint 的受控 CLI 异常。"""

    def __init__(self, message: str, *, fix_hint: str) -> None:
        super().__init__(message)
        self.fix_hint = fix_hint


def default_fix_hint(exc: Exception) -> str:
    """为未显式携带 fix_hint 的 CLI 异常提供统一排查提示。"""
    if isinstance(exc, FileNotFoundError):
        return "请确认目标舞台路径或 --root 指向有效的 stage_foundry 仓库目录，并重新运行命令。"
    return "请检查命令参数与舞台包契约，或运行 stage-foundry <subcommand> --help 查看用法。"


# ==============================================================================
# §1 公开主干编排函数
# ==============================================================================

def resolve_lint_bundle_dirs(args: argparse.Namespace) -> list[Path]:
    """Step 1 拦截越权非舞台后缀 -> Step 2 解析 --all 或单目标舞台目录。"""
    if args.target is not None:
        suffix = args.target.suffix.lower()
        if suffix in FORBIDDEN_LINT_EXT_OWNERS:
            owner, fix_hint = FORBIDDEN_LINT_EXT_OWNERS[suffix]
            raise CliError(
                f"RESPONSIBILITY_REJECTED [stage_foundry -> {owner}]: "
                f"严禁向 stage_foundry 投递 {suffix!r} 资产 ({args.target})",
                fix_hint=fix_hint,
            )
    if args.all:
        bundles_root = args.root.resolve() / "bundles"
        if not bundles_root.is_dir():
            raise FileNotFoundError(f"未找到 bundles 目录: {bundles_root}")
        return sorted(
            (p for p in bundles_root.iterdir() if p.is_dir() and (p / "scene_card.json").is_file()),
            key=lambda p: p.name,
        )
    if args.target is None:
        raise CliError(
            "请指定待检舞台路径，或传入 --all 扫描全库",
            fix_hint="示例: stage-foundry lint --all --json 或 stage-foundry lint bundles/<stage_id> --json",
        )
    t = args.target.resolve()
    if t.is_file() and t.suffix.lower() in {".mjs", ".glb"}:
        return [t.parent]
    if t.is_dir() and (t / "stage.mjs").is_file():
        return [t]
    raise FileNotFoundError(f"未找到待检舞台目录或 stage.mjs: {args.target}")


def run_lint_command(args: argparse.Namespace) -> int:
    """Step 1 解析待检舞台 -> Step 2 运行 L1+L2 安检 -> Step 3 输出含 degraded 标记的报告。"""
    bundle_dirs = resolve_lint_bundle_dirs(args)
    l1_reports = [audit_bundle_self_contained(b, repo_root=args.root if args.all else None) for b in bundle_dirs]
    l1_ok = all(r["ok"] for r in l1_reports)
    l2_report = _run_l2_probe(bundle_dirs, args)
    ext_ok = _run_external_lint(bundle_dirs, args)

    degraded = not bool(l2_report.get("executed", False))
    overall_ok = bool(l1_ok and l2_report.get("ok", False) and ext_ok)
    payload: dict[str, Any] = {
        "ok": overall_ok,
        "degraded": degraded,
        "bundle_count": len(bundle_dirs),
        "l1_static": l1_reports,
        "l2_geometry_probe": l2_report,
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for r in l1_reports:
            print(f"[L1:{'PASS' if r['ok'] else 'FAIL'}] {r['stage_id']} ({r['lines']}L, {r['bytes']}B)")
            for err in r["errors"]:
                print(f"  ! {err}")
        if l2_report.get("executed"):
            for r in l2_report.get("results", []):
                print(f"[L2:{'PASS' if r['ok'] else 'FAIL'}] {r['stage_id']} tris={r.get('total_triangles')} ground_err={r.get('max_ground_err_m')}m")
                for err in r.get("errors", []):
                    print(f"  ! {err}")
        elif degraded:
            print(f"[L2:DEGRADED] skipped ({l2_report.get('skipped_reason') or l2_report.get('error')})")
    return 0 if overall_ok else 1


# ==============================================================================
# §2 底层辅助算子
# ==============================================================================

def _run_l2_probe(bundle_dirs: list[Path], args: argparse.Namespace) -> dict[str, Any]:
    if shutil.which("node") and BUILTIN_PROBE_SCRIPT.is_file():
        cmd = ["node", str(BUILTIN_PROBE_SCRIPT), "--json", *(str(b / "stage.mjs") for b in bundle_dirs)]
        if not args.strict:
            cmd.append("--no-strict")
        if args.require_glb:
            cmd.append("--require-glb")
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode == 3 and not args.require_three:
            return {"executed": False, "ok": True, "skipped_reason": "node_three_unavailable"}
        parsed = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {"ok": False, "stderr": proc.stderr}
        return {"executed": True, **parsed}
    if args.require_three:
        return {"executed": False, "ok": False, "error": "未找到 node 运行时或内置 stage_probe.mjs"}
    return {"executed": False, "ok": True, "skipped_reason": "node_three_unavailable"}


def _run_external_lint(bundle_dirs: list[Path], args: argparse.Namespace) -> bool:
    ext_repo = args.vmd_studio_repo or (
        Path(os.environ[ENV_VMD_STUDIO_REPO]) if os.environ.get(ENV_VMD_STUDIO_REPO) and args.vmd_studio_repo is not None else None
    )
    if args.vmd_studio_repo is None:
        return True
    ext_script = (ext_repo / EXTERNAL_LINT_REL_PATH).resolve()  # type: ignore[operator]
    if not ext_script.is_file():
        raise FileNotFoundError(f"未找到外部 lint_3d_stage.mjs: {ext_script}")
    ext_ok = True
    for b in bundle_dirs:
        ecmd = ["node", str(ext_script), str((b / "stage.mjs").resolve())]
        if args.strict:
            ecmd.append("--strict")
        if args.json:
            ecmd.append("--json")
        eproc = subprocess.run(ecmd, capture_output=args.json, text=True, check=False)
        ext_ok = ext_ok and (eproc.returncode == 0)
    return ext_ok
