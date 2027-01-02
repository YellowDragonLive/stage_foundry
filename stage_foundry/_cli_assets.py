"""stage_foundry v0.3 藏品少变轨 CLI 子命令（search 检索画册 / curate 标定上架）。

流水线：§0 受控规则表 -> §1 register_asset_parsers() -> §2 run_search_command / run_curate_command
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Callable

from .asset_search import ALLOWED_KINDS, search_polyhaven, write_contact_sheet_html
from .glb_calibrator import curate_from_lock, curate_static_bundle
from .primitives import strict_json_loads

# §0 受控规则表 ---------------------------------------------------------------
DEFAULT_SEARCH_LIMIT = 12


# §1 公开子命令注册入口 -------------------------------------------------------
def register_asset_parsers(sub: Any, default_root_fn: Callable[[], Path]) -> dict[str, Callable[[argparse.Namespace], int]]:
    """向主 CLI 挂载 search 与 curate 子命令并返回路由映射。"""
    p_s = sub.add_parser("search", help="检索 Poly Haven CC0 3D 精模/HDRI/材质，可选生成可视化选款画册 HTML")
    p_s.add_argument("query", nargs="?", default="", help="检索关键词（如 'chandelier chair'）")
    p_s.add_argument("--kind", default="models", choices=sorted(ALLOWED_KINDS))
    p_s.add_argument("--limit", type=int, default=DEFAULT_SEARCH_LIMIT)
    p_s.add_argument("--sheet", type=Path, default=None, help="可选：输出可视化选款画册 HTML 路径")
    p_s.add_argument("--refresh", action="store_true", help="忽略本地目录缓存强制刷新")
    p_s.add_argument("--json", action="store_true")

    p_c = sub.add_parser("curate", help="藏品少变轨（curated_static）标定上架：拉取 CC0 资产 -> 1.0m 校准 -> 封板")
    p_c.add_argument("stage_id", help="目标藏品舞台包 ID")
    p_c.add_argument("--spec", type=Path, default=None, help="藏品规格 JSON 路径")
    p_c.add_argument("--from-lock", action="store_true", help="从已提交的 bundles/<id>/cc0_lock.json 确定性重建")
    p_c.add_argument("--offline", action="store_true", help="仅使用本地缓存，缺失则 Fail-Closed 报错")
    p_c.add_argument("--root", type=Path, default=default_root_fn())
    p_c.add_argument("--json", action="store_true")

    return {"search": run_search_command, "curate": run_curate_command}


# §2 底层子命令执行算子 -------------------------------------------------------
def run_search_command(args: argparse.Namespace) -> int:
    items = search_polyhaven(args.query, kind=args.kind, limit=args.limit, refresh=args.refresh)
    sheet_out: str | None = None
    if args.sheet is not None:
        write_contact_sheet_html(args.query, items, args.sheet)
        sheet_out = args.sheet.name
    if args.json:
        print(json.dumps({"ok": True, "kind": args.kind, "count": len(items), "sheet": sheet_out, "items": items}, ensure_ascii=False, indent=2))
    else:
        print(f"[search] kind={args.kind} query={args.query!r} hits={len(items)}" + (f" sheet={args.sheet}" if args.sheet else ""))
        for it in items:
            cats = ",".join(it.get("categories") or [])[:28]
            print(f"  - {it['asset_id']:30s} | {it['license']} | {cats:28s} | {it['name']}")
    return 0


def run_curate_command(args: argparse.Namespace) -> int:
    if args.from_lock:
        rep = curate_from_lock(args.root, args.stage_id, offline=args.offline)
    else:
        if args.spec is None or not args.spec.is_file():
            raise ValueError("请提供 --spec <spec.json> 或传 --from-lock 从 cc0_lock.json 重建")
        spec = strict_json_loads(args.spec.read_text(encoding="utf-8"), label=args.spec.name)
        rep = curate_static_bundle(args.root, args.stage_id, spec, offline=args.offline)
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print(f"[curate] {rep['stage_id']} track=curated_static tris={rep['glb_triangles']} bytes={rep['glb_bytes']} sha={rep['glb_sha256'][:12]}")
    return 0
