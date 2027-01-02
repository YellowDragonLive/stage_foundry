"""stage_foundry 1.65m 比例尺与双轨 modes/主题实时试景服务（零主仓依赖）。

流水线：§0 受控规则表 -> §1 create_preview_server/run_preview_server -> §2 本地 three 探测与安全静态服务
"""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
from urllib.parse import unquote, urlparse

from ._preview_tpl import render_preview_html
from .indexer import load_scene_index

# §0 受控规则表（严格限制 /bundles/ 静态暴露后缀白名单）
DEFAULT_THREE_CDN = "https://cdn.jsdelivr.net/npm/three@0.178.0/build/three.module.js"
DEFAULT_ADDONS_CDN = "https://cdn.jsdelivr.net/npm/three@0.178.0/examples/jsm/"
_ENCODED_TRAVERSAL_RE = re.compile(r"%(?:00|2e|2f|5c)", re.IGNORECASE)

_MIME_MAP: dict[str, str] = {
    ".mjs": "text/javascript; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".glb": "model/gltf-binary",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}
_BUNDLE_ALLOWED_EXTS = frozenset({".mjs", ".js", ".json", ".glb", ".jpg", ".jpeg", ".png", ".webp"})


# §1 公开主干编排函数
def create_preview_server(
    root_dir: Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    three_url: str | None = None,
) -> ThreadingHTTPServer:
    """构建线程安全的本地只读 Stage Bundle 试景 HTTP 服务器实例。"""
    repo_root = root_dir.resolve()
    bundles_root = (repo_root / "bundles").resolve()
    local_three_dir = _detect_local_three_dir()

    if three_url:
        eff_three, eff_addons = three_url, DEFAULT_ADDONS_CDN
    elif local_three_dir is not None:
        eff_three, eff_addons = "/vendor/three/build/three.module.js", "/vendor/three/examples/jsm/"
    else:
        eff_three, eff_addons = DEFAULT_THREE_CDN, DEFAULT_ADDONS_CDN

    html_bytes = render_preview_html(eff_three, eff_addons)

    class _Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            raw_uri_path = urlparse(self.path).path
            if _ENCODED_TRAVERSAL_RE.search(raw_uri_path):
                self._send_bytes(403, "text/plain; charset=utf-8", b"Forbidden")
                return
            raw_path = unquote(raw_uri_path)
            if raw_path in ("/", "/index.html"):
                self._send_bytes(200, "text/html; charset=utf-8", html_bytes)
                return
            if raw_path == "/api/scene_index.json":
                payload = json.dumps(load_scene_index(repo_root), ensure_ascii=False, indent=2).encode("utf-8")
                self._send_bytes(200, "application/json; charset=utf-8", payload)
                return
            if raw_path.startswith("/vendor/three/") and local_three_dir is not None:
                self._serve_jailed_file(local_three_dir, raw_path[len("/vendor/three/") :], allow_exts=None)
                return
            if raw_path.startswith("/bundles/"):
                self._serve_jailed_file(bundles_root, raw_path[len("/bundles/") :], allow_exts=_BUNDLE_ALLOWED_EXTS)
                return
            self._send_bytes(404, "text/plain; charset=utf-8", b"Not Found")

        def _serve_jailed_file(self, jail_root: Path, rel_str: str, *, allow_exts: frozenset[str] | None) -> None:
            if not rel_str or "\\" in rel_str or ".." in Path(rel_str).parts:
                self._send_bytes(403, "text/plain; charset=utf-8", b"Forbidden")
                return
            candidate = (jail_root / rel_str).resolve()
            if not candidate.is_relative_to(jail_root):
                self._send_bytes(403, "text/plain; charset=utf-8", b"Forbidden")
                return
            if allow_exts is not None and candidate.suffix.lower() not in allow_exts:
                self._send_bytes(403, "text/plain; charset=utf-8", b"Forbidden")
                return
            if not candidate.is_file():
                self._send_bytes(404, "text/plain; charset=utf-8", b"Not Found")
                return
            mime = _MIME_MAP.get(candidate.suffix.lower(), "application/octet-stream")
            self._send_bytes(200, mime, candidate.read_bytes())

        def _send_bytes(self, status: int, content_type: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt: str, *args: object) -> None:
            return

    return ThreadingHTTPServer((host, int(port)), _Handler)


def run_preview_server(root_dir: Path, *, host: str = "127.0.0.1", port: int = 8765, three_url: str | None = None) -> int:
    """启动阻塞式本地 3D 舞台试景服务器。"""
    srv = create_preview_server(root_dir, host=host, port=port, three_url=three_url)
    actual_host, actual_port = srv.server_address[:2]
    print(f"[preview] 独立 3D 试景台已启动: http://{actual_host}:{actual_port}/ (Ctrl+C 停止)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


# §2 底层纯函数算子
def _detect_local_three_dir() -> Path | None:
    candidates: list[Path] = []
    if os.environ.get("STAGE_FOUNDRY_THREE_DIR"):
        candidates.append(Path(os.environ["STAGE_FOUNDRY_THREE_DIR"]))
    if os.environ.get("NODE_PATH"):
        for entry in os.environ["NODE_PATH"].split(os.pathsep):
            if entry.strip():
                candidates.append(Path(entry.strip()) / "three")
    for cand in candidates:
        resolved = cand.resolve()
        if (resolved / "build" / "three.module.js").is_file():
            return resolved
    return None
