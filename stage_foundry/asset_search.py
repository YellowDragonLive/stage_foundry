"""stage_foundry v0.3 CC0 资产检索引擎、Radiance .hdr 解码器与可视化选款画册生成器。

器官定位：仅在造景构建期联网访问受控 CC0 白名单源（Poly Haven），本地内容寻址缓存落于仓库外
`~/.cache/stage_foundry/`，产出零本地盘符路径的缩略图选款画册与 1024x512 实拍 env_ibl.png。

流水线索引：
  §0 受控规则表：CC0 HTTPS 域名白名单、体积上限、缓存路径与 HTTP 请求头
  §1 公开主干编排：search_polyhaven / download_polyhaven_model / download_polyhaven_hdri_to_png / download_polyhaven_pbr / write_contact_sheet_html
  §2 底层纯函数算子：域名安检、原子下载缓存、Radiance RGBE .hdr 游程解码与 PNG 编码
"""
from __future__ import annotations

import hashlib
import html
import json
import os
from pathlib import Path
import re
import time
from typing import Any
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from ._hdr_io import decode_radiance_hdr, tonemap_hdr_to_png

# §0 受控规则表（严格 CC0 净室白名单，严禁越界域名或超 35MB 单文件） --------
ALLOWED_HOSTS = frozenset({"api.polyhaven.com", "dl.polyhaven.org", "cdn.polyhaven.com"})
ALLOWED_KINDS = frozenset({"models", "hdris", "textures"})
_ASSET_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,95}$")
_RES_RE = re.compile(r"^[0-9]{1,2}k$")
MAX_ASSET_BYTES = 35 * 1024 * 1024
CATALOG_TTL_SEC = 86400
USER_AGENT = "stage_foundry/0.3 (+https://polyhaven.com)"


def default_cache_dir() -> Path:
    env_p = os.environ.get("STAGE_FOUNDRY_CACHE_DIR")
    return Path(env_p).expanduser().resolve() if env_p else (Path.home() / ".cache" / "stage_foundry").resolve()


# §1 公开主干编排函数 ---------------------------------------------------------
def search_polyhaven(
    query: str,
    *,
    kind: str = "models",
    limit: int = 12,
    cache_dir: Path | None = None,
    refresh: bool = False,
) -> list[dict[str, Any]]:
    """检索 Poly Haven CC0 目录（支持 models / hdris / textures，24h 本地缓存秒级复用）。"""
    if kind not in ALLOWED_KINDS:
        raise ValueError(f"kind={kind!r} 须属于 {sorted(ALLOWED_KINDS)}")
    cdir = cache_dir or default_cache_dir()
    cat_path = cdir / f"polyhaven_{kind}.json"
    if not refresh and cat_path.is_file() and (time.time() - cat_path.stat().st_mtime) < CATALOG_TTL_SEC:
        catalog = json.loads(cat_path.read_text(encoding="utf-8"))
    else:
        raw = _http_get_bytes(f"https://api.polyhaven.com/assets?t={kind}", timeout=30)
        catalog = json.loads(raw.decode("utf-8"))
        _atomic_write(cat_path, raw)

    tokens = [t.strip().lower() for t in query.replace(",", " ").split() if t.strip()]
    scored: list[tuple[int, str, dict[str, Any]]] = []
    for aid, meta in catalog.items():
        if not isinstance(meta, dict):
            continue
        name = str(meta.get("name") or aid)
        cats = [str(c).lower() for c in (meta.get("categories") or [])]
        tags = [str(t).lower() for t in (meta.get("tags") or [])]
        hay_id, hay_name = aid.lower(), name.lower()
        if not tokens:
            score = int(meta.get("download_count", 0))
        else:
            score = 0
            for tok in tokens:
                if tok == hay_id:
                    score += 40
                elif tok in hay_id:
                    score += 20
                if tok in hay_name:
                    score += 16
                if any(tok in c for c in cats):
                    score += 10
                if any(tok in t for t in tags):
                    score += 8
            if score <= 0:
                continue
        scored.append((score, aid, {
            "provider": "polyhaven",
            "asset_id": aid,
            "name": name,
            "kind": kind,
            "license": "CC0-1.0",
            "categories": list(meta.get("categories") or []),
            "tags": list(meta.get("tags") or [])[:8],
            "downloads": int(meta.get("download_count", 0)),
            "thumb_url": f"https://cdn.polyhaven.com/asset_img/thumbs/{aid}.png?width=256",
            "source_url": f"https://polyhaven.com/a/{aid}",
        }))
    scored.sort(key=lambda it: (-it[0], -it[2]["downloads"], it[1]))
    return [it[2] for it in scored[: max(1, int(limit))]]


def download_polyhaven_model(
    asset_id: str,
    *,
    res: str = "1k",
    cache_dir: Path | None = None,
    offline: bool = False,
) -> dict[str, Any]:
    """下载 Poly Haven CC0 3D 模型的拆分 .gltf + .bin + textures/* 至仓库外本地缓存并返回哈希清单。"""
    _validate_id_res(asset_id, res)
    cdir = cache_dir or default_cache_dir()
    dest = (cdir / "vault" / "models" / f"{asset_id}_{res}").resolve()
    manifest_p = dest / "_manifest.json"
    if manifest_p.is_file():
        return json.loads(manifest_p.read_text(encoding="utf-8"))
    if offline:
        raise FileNotFoundError(f"OFFLINE_CACHE_MISS: 本地缓存未找到 {asset_id} ({res})，请联网拉取后重试")

    files_json = json.loads(_http_get_bytes(f"https://api.polyhaven.com/files/{asset_id}", timeout=25).decode("utf-8"))
    gltf_res = (files_json.get("gltf") or {}).get(res)
    if not isinstance(gltf_res, dict) or "gltf" not in gltf_res:
        avail = sorted((files_json.get("gltf") or {}).keys())
        raise ValueError(f"Poly Haven 模型 {asset_id!r} 无 {res!r} 档 glTF（可用 {avail}）")
    entry = gltf_res["gltf"]
    main_url = _assert_allowed_url(str(entry["url"]))
    main_name = Path(urlparse(main_url).path).name
    _assert_safe_rel(main_name)

    files_sha: dict[str, str] = {}
    urls_map: dict[str, str] = {main_name: main_url}
    main_path = dest / main_name
    files_sha[main_name] = _ensure_cached_file(main_url, main_path, expected_size=entry.get("size"))

    for rel_key, inc in (entry.get("include") or {}).items():
        _assert_safe_rel(rel_key)
        inc_target = (dest / rel_key).resolve()
        if not inc_target.is_relative_to(dest):
            raise ValueError(f"UNSAFE_ASSET_PATH: 越界缓存目标 {rel_key!r}")
        inc_url = _assert_allowed_url(str(inc["url"]))
        urls_map[rel_key] = inc_url
        files_sha[rel_key] = _ensure_cached_file(inc_url, inc_target, expected_size=inc.get("size"))

    rep = {
        "provider": "polyhaven",
        "asset_id": asset_id,
        "res": res,
        "license": "CC0-1.0",
        "gltf_path": str(main_path),
        "main_file": main_name,
        "urls": urls_map,
        "files_sha256": files_sha,
    }
    _atomic_write(manifest_p, (json.dumps(rep, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return rep


def download_polyhaven_hdri_to_png(
    asset_id: str,
    out_png: Path,
    *,
    res: str = "1k",
    width: int = 1024,
    cache_dir: Path | None = None,
    offline: bool = False,
) -> dict[str, Any]:
    """下载 Poly Haven CC0 实拍 .hdr，纯 NumPy RGBE 解码并色调映射写出 1024x512 env_ibl.png。"""
    _validate_id_res(asset_id, res)
    cdir = cache_dir or default_cache_dir()
    hdr_path = cdir / "vault" / "hdris" / f"{asset_id}_{res}.hdr"
    hdr_url = f"https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/{res}/{asset_id}_{res}.hdr"
    if not offline:
        files_json = json.loads(_http_get_bytes(f"https://api.polyhaven.com/files/{asset_id}", timeout=25).decode("utf-8"))
        hdr_meta = ((files_json.get("hdri") or {}).get(res) or {}).get("hdr")
        if not isinstance(hdr_meta, dict) or not hdr_meta.get("url"):
            raise ValueError(f"Poly Haven HDRI {asset_id!r} 无 {res!r} 档 .hdr")
        hdr_url = _assert_allowed_url(str(hdr_meta["url"]))
        hdr_sha = _ensure_cached_file(hdr_url, hdr_path, expected_size=hdr_meta.get("size"))
    else:
        if not hdr_path.is_file():
            raise FileNotFoundError(f"OFFLINE_CACHE_MISS: 本地缓存未找到 HDRI {asset_id} ({res})")
        hdr_sha = hashlib.sha256(hdr_path.read_bytes()).hexdigest()

    rgb_lin = decode_radiance_hdr(hdr_path.read_bytes())
    png_bytes = tonemap_hdr_to_png(rgb_lin, target_w=width)
    _atomic_write(out_png, png_bytes)
    return {
        "provider": "polyhaven",
        "asset_id": asset_id,
        "res": res,
        "license": "CC0-1.0",
        "url": hdr_url,
        "hdr_sha256": hdr_sha,
        "env_png_sha256": hashlib.sha256(png_bytes).hexdigest(),
    }


def download_polyhaven_pbr(
    asset_id: str,
    *,
    res: str = "1k",
    cache_dir: Path | None = None,
    offline: bool = False,
) -> dict[str, Any]:
    """下载 Poly Haven CC0 扫描 PBR 材质包（Diffuse + nor_gl + arm），天然契合 glTF ORM。"""
    _validate_id_res(asset_id, res)
    cdir = cache_dir or default_cache_dir()
    dest = cdir / "vault" / "textures" / f"{asset_id}_{res}"
    manifest_p = dest / "_manifest.json"
    if manifest_p.is_file():
        return json.loads(manifest_p.read_text(encoding="utf-8"))
    if offline:
        raise FileNotFoundError(f"OFFLINE_CACHE_MISS: 本地缓存未找到 PBR 材质 {asset_id} ({res})")

    files_json = json.loads(_http_get_bytes(f"https://api.polyhaven.com/files/{asset_id}", timeout=25).decode("utf-8"))
    paths: dict[str, str] = {}
    shas: dict[str, str] = {}
    urls: dict[str, str] = {}
    for ch_key, out_key in (("Diffuse", "albedo"), ("nor_gl", "normal"), ("arm", "orm")):
        res_node = (files_json.get(ch_key) or {}).get(res) or {}
        fmt = "jpg" if "jpg" in res_node else ("png" if "png" in res_node else None)
        if not fmt:
            continue
        u = _assert_allowed_url(str(res_node[fmt]["url"]))
        fn = f"{out_key}.{fmt}"
        shas[out_key] = _ensure_cached_file(u, dest / fn, expected_size=res_node[fmt].get("size"))
        paths[out_key] = str(dest / fn)
        urls[out_key] = u
    if "albedo" not in paths:
        raise ValueError(f"Poly Haven 材质 {asset_id!r} 缺少 Diffuse 通道")
    rep = {"provider": "polyhaven", "asset_id": asset_id, "res": res, "license": "CC0-1.0", "paths": paths, "urls": urls, "files_sha256": shas}
    _atomic_write(manifest_p, (json.dumps(rep, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return rep


def write_contact_sheet_html(query: str, items: list[dict[str, Any]], out_html: Path) -> Path:
    """输出离线可读的深色可视化 CC0 资产选款画册 HTML（零本地盘符路径）。"""
    cards_html = []
    for it in items:
        aid = html.escape(str(it["asset_id"]))
        nm = html.escape(str(it.get("name") or aid))
        thumb = html.escape(str(it.get("thumb_url") or ""))
        cats = html.escape(" · ".join(it.get("categories") or [])[:48])
        kind = html.escape(str(it.get("kind") or "models"))
        cards_html.append(
            f"<div class='card'><img src='{thumb}' alt='{aid}' loading='lazy'/>"
            f"<div class='body'><div class='id'>{aid}</div><div class='name'>{nm}</div>"
            f"<div class='meta'><span class='badge'>CC0-1.0</span><span>{kind}</span><span>{cats}</span></div>"
            f"</div></div>"
        )
    doc = (
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'/>"
        f"<title>stage_foundry CC0 选款画册 · {html.escape(query)}</title>"
        "<style>body{margin:0;padding:24px;background:#0c111b;color:#e8eef7;font-family:system-ui,sans-serif}"
        "h1{margin:0 0 8px;font-size:20px;color:#ffd98a}p{margin:0 0 20px;color:#93a6c4;font-size:13px}"
        ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:16px}"
        ".card{background:#151d2e;border:1px solid #263450;border-radius:12px;overflow:hidden}"
        ".card img{width:100%;aspect-ratio:4/3;object-fit:cover;background:#0a0e17;display:block}"
        ".body{padding:10px 12px}.id{font-family:monospace;font-size:13px;color:#7cc4ff;font-weight:600}"
        ".name{font-size:13px;margin:4px 0 8px;color:#eef3fa}.meta{display:flex;flex-wrap:wrap;gap:6px;font-size:11px;color:#90a4c2}"
        ".badge{background:#1e4620;color:#8df598;padding:1px 6px;border-radius:4px;font-weight:600}</style></head><body>"
        f"<h1>stage_foundry v0.3 · CC0 资产选款画册</h1><p>检索词：{html.escape(query or '(全部)')} ｜ 共 {len(items)} 项（100% CC0-1.0 免署名可商用）</p>"
        f"<div class='grid'>{''.join(cards_html)}</div></body></html>\n"
    )
    _atomic_write(out_html, doc.encode("utf-8"))
    return out_html


# §2 底层纯函数算子：域名安检、原子下载、Radiance .hdr 解码与 PNG 编码 -----
class _SafeRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        _assert_allowed_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _validate_id_res(asset_id: str, res: str) -> None:
    if not isinstance(asset_id, str) or not _ASSET_ID_RE.match(asset_id):
        raise ValueError(f"UNSAFE_ASSET_ID: 非法资产 ID {asset_id!r}")
    if not isinstance(res, str) or not _RES_RE.match(res):
        raise ValueError(f"UNSAFE_ASSET_RES: 非法分辨率档位 {res!r}")


def _assert_allowed_url(url: str) -> str:
    p = urlparse(url)
    if p.scheme != "https" or (p.hostname or "").lower() not in ALLOWED_HOSTS:
        raise ValueError(f"URL_BLOCKED: 非白名单 CC0 源地址 {url!r}")
    return url


def _assert_safe_rel(rel: str) -> None:
    if not rel or "\x00" in rel or rel.startswith("/") or "\\" in rel or ".." in Path(rel).parts or ":" in rel:
        raise ValueError(f"UNSAFE_ASSET_PATH: 拦截非法相对路径 {rel!r}")


def _http_get_bytes(url: str, *, timeout: int = 30) -> bytes:
    _assert_allowed_url(url)
    opener = build_opener(_SafeRedirectHandler())
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with opener.open(req, timeout=timeout) as resp:
        _assert_allowed_url(resp.geturl())
        data = resp.read(MAX_ASSET_BYTES + 1)
    if len(data) > MAX_ASSET_BYTES:
        raise ValueError(f"ASSET_TOO_LARGE: {url} 超过 {MAX_ASSET_BYTES} B 上限")
    return data


def _ensure_cached_file(url: str, target: Path, *, expected_size: int | None = None) -> str:
    if target.is_file() and (expected_size is None or target.stat().st_size == int(expected_size)):
        return hashlib.sha256(target.read_bytes()).hexdigest()
    last_err: Exception | None = None
    for _ in range(2):
        try:
            raw = _http_get_bytes(url, timeout=90)
            _atomic_write(target, raw)
            return hashlib.sha256(raw).hexdigest()
        except TimeoutError as exc:
            last_err = exc
    raise last_err  # type: ignore[misc]


def _atomic_write(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f"{target.name}.{os.getpid()}.tmp")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, target)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
