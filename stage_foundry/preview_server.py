"""stage_foundry 内生零构建 1.65m 舞者比例尺独立试景服务（零主仓依赖）。

流水线索引：
  §0 受控规则表：默认监听地址、CDN 回退 URL、MIME 映射与单页 StageHost 试景器 HTML 母版
  §1 公开主干编排：create_preview_server() / run_preview_server()
  §2 底层纯函数算子：本地 node_modules/three 自动探测与严格防目录穿越静态文件处理
"""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from urllib.parse import unquote, urlparse

from .indexer import load_scene_index

# ==============================================================================
# §0 受控规则表
# ==============================================================================

DEFAULT_THREE_CDN = "https://cdn.jsdelivr.net/npm/three@0.178.0/build/three.module.js"
DEFAULT_ADDONS_CDN = "https://cdn.jsdelivr.net/npm/three@0.178.0/examples/jsm/"

_MIME_MAP: dict[str, str] = {
    ".mjs": "text/javascript; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

_PREVIEW_HTML_TEMPLATE = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>stage_foundry · 独立 3D 试景台 (StageHost SDK v1)</title>
  <script type="importmap">
  {
    "imports": {
      "three": "__THREE_URL__",
      "three/addons/": "__ADDONS_URL__"
    }
  }
  </script>
  <style>
    :root { color-scheme: dark; font-family: system-ui, -apple-system, sans-serif; }
    body { margin: 0; overflow: hidden; background: #0b101b; color: #e7edf6; }
    #hud {
      position: fixed; top: 14px; left: 14px; z-index: 10; width: 320px;
      background: rgba(13, 19, 32, 0.84); backdrop-filter: blur(10px);
      border: 1px solid rgba(148, 173, 212, 0.24); border-radius: 12px;
      padding: 12px 14px; box-shadow: 0 10px 28px rgba(0,0,0,0.45); font-size: 13px;
    }
    .title { font-weight: 600; font-size: 14px; margin-bottom: 10px; color: #9dd2ff; }
    .row { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 7px 0; }
    select, input[type="range"] { flex: 1; }
    select, button {
      background: #172238; color: #e7edf6; border: 1px solid #304468;
      border-radius: 6px; padding: 4px 8px; font-size: 12px;
    }
    button { cursor: pointer; }
    .val { width: 42px; text-align: right; font-variant-numeric: tabular-nums; color: #9fb3d1; }
    #meta { margin-top: 8px; padding-top: 8px; border-top: 1px solid rgba(148,173,212,0.16); color: #9fb3d1; font-size: 12px; line-height: 1.45; }
  </style>
</head>
<body>
  <div id="hud">
    <div class="title">stage_foundry · 独立试景台</div>
    <div class="row"><label>舞台</label><select id="selStage"></select></div>
    <div class="row"><label>主题</label><select id="selTheme"></select></div>
    <div class="row">
      <button id="btnPlay">暂停时钟</button>
      <label><input type="checkbox" id="chkRuler" checked /> 1.65m 舞者/净空尺</label>
    </div>
    <div class="row"><label>Time</label><input id="rngTime" type="range" min="0" max="105" step="0.1" value="0" /><span class="val" id="vTime">0.0s</span></div>
    <div class="row"><label>Climax</label><input id="rngClimax" type="range" min="0" max="1.5" step="0.02" value="0.35" /><span class="val" id="vClimax">0.35</span></div>
    <div class="row"><label>Wind</label><input id="rngWind" type="range" min="0" max="1.6" step="0.02" value="0.52" /><span class="val" id="vWind">0.52</span></div>
    <div id="meta">正在载入 scene_index.json ...</div>
  </div>
  <script type="module">
    import * as THREE from 'three';
    import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

    function makeRng(seed = 2026) {
      let a = (Number(seed) >>> 0) || 1;
      const r = () => {
        a = (a + 0x6D2B79F5) >>> 0;
        let t = Math.imul(a ^ (a >>> 15), 1 | a);
        t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
      };
      r.range = (lo, hi) => lo + (hi - lo) * r();
      return r;
    }

    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(window.innerWidth, window.innerHeight);
    document.body.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(44, window.innerWidth / window.innerHeight, 0.1, 160);
    camera.position.set(0, 1.55, -6.2);
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.target.set(0, 1.1, 0);
    controls.update();

    // 1.65m 标准舞者比例尺包络 + R=2.8m 净空圈 + 5 点 Y=0.000m 接地十字标尺
    const rulerGroup = new THREE.Group();
    const wireMat = new THREE.LineBasicMaterial({ color: 0x56d8ff });
    const warnMat = new THREE.LineBasicMaterial({ color: 0xffb84d });
    const makeRing = (rad, y, mat) => {
      const pts = [];
      for (let i = 0; i <= 72; i++) { const a = (i / 72) * Math.PI * 2; pts.push(new THREE.Vector3(Math.cos(a) * rad, y, Math.sin(a) * rad)); }
      return new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), mat);
    };
    rulerGroup.add(makeRing(2.8, 0.006, warnMat));
    const bodyGeo = new THREE.CylinderGeometry(0.22, 0.26, 1.38, 16, 1, true);
    const bodyWire = new THREE.LineSegments(new THREE.WireframeGeometry(bodyGeo), wireMat);
    bodyWire.position.y = 0.69; rulerGroup.add(bodyWire);
    const headWire = new THREE.LineSegments(new THREE.WireframeGeometry(new THREE.SphereGeometry(0.12, 12, 10)), wireMat);
    headWire.position.y = 1.53; rulerGroup.add(headWire);
    for (const [px, pz] of [[0,0],[1.2,1.2],[-1.2,1.2],[1.2,-1.2],[-1.2,-1.2]]) {
      const g = new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(px - 0.14, 0.008, pz), new THREE.Vector3(px + 0.14, 0.008, pz),
        new THREE.Vector3(px, 0.008, pz - 0.14), new THREE.Vector3(px, 0.008, pz + 0.14)
      ]);
      rulerGroup.add(new THREE.LineSegments(g, wireMat));
    }
    let deckRing = null;
    scene.add(rulerGroup);

    const selStage = document.getElementById('selStage'), selTheme = document.getElementById('selTheme');
    const rngTime = document.getElementById('rngTime'), rngClimax = document.getElementById('rngClimax'), rngWind = document.getElementById('rngWind');
    const metaEl = document.getElementById('meta'), btnPlay = document.getElementById('btnPlay');
    let cards = [], activeStage = null, playing = true, lastMs = performance.now();

    async function mountStage(card) {
      if (activeStage) { scene.remove(activeStage.group); activeStage.dispose(); activeStage = null; }
      if (deckRing) { rulerGroup.remove(deckRing); deckRing.geometry.dispose(); deckRing = null; }
      const mod = await import(`/${card.bundle_path}/${card.entry_mjs}`);
      activeStage = mod.createStage({ THREE, rng: makeRng }, { seed: 2026, theme: card.default_theme });
      scene.add(activeStage.group);
      deckRing = makeRing(card.deck_radius_m, 0.005, wireMat);
      rulerGroup.add(deckRing);
      selTheme.innerHTML = '';
      for (const th of card.themes) {
        const opt = document.createElement('option'); opt.value = th; opt.textContent = th;
        if (th === card.default_theme) opt.selected = true;
        selTheme.appendChild(opt);
      }
      metaEl.textContent = `${card.title} | topology=${card.topology} | deck=${card.deck_radius_m}m | luma=${card.luma_band}`;
    }

    const idx = await (await fetch('/api/scene_index.json')).json();
    cards = idx.cards || [];
    const initId = new URLSearchParams(location.search).get('stage');
    cards.forEach((c, i) => {
      const opt = document.createElement('option'); opt.value = String(i); opt.textContent = c.stage_id;
      if (c.stage_id === initId) opt.selected = true;
      selStage.appendChild(opt);
    });
    if (cards.length) await mountStage(cards[Number(selStage.value) || 0]);

    selStage.onchange = () => mountStage(cards[Number(selStage.value)]);
    selTheme.onchange = () => activeStage && activeStage.setTheme(selTheme.value);
    document.getElementById('chkRuler').onchange = (e) => { rulerGroup.visible = e.target.checked; };
    btnPlay.onclick = () => { playing = !playing; btnPlay.textContent = playing ? '暂停时钟' : '继续播放'; };
    window.onresize = () => { camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight); };

    function tick(now) {
      requestAnimationFrame(tick);
      const dt = Math.min(0.1, (now - lastMs) * 0.001); lastMs = now;
      if (playing) rngTime.value = String((Number(rngTime.value) + dt) % 105);
      const t = Number(rngTime.value), clx = Number(rngClimax.value), wnd = Number(rngWind.value);
      document.getElementById('vTime').textContent = t.toFixed(1) + 's';
      document.getElementById('vClimax').textContent = clx.toFixed(2);
      document.getElementById('vWind').textContent = wnd.toFixed(2);
      if (activeStage) activeStage.update({ time: t, climax: clx, mid: 0.4, wind: wnd });
      controls.update();
      renderer.render(scene, camera);
    }
    requestAnimationFrame(tick);
  </script>
</body>
</html>
"""


# ==============================================================================
# §1 公开主干编排函数
# ==============================================================================

def create_preview_server(
    root_dir: Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    three_url: str | None = None,
) -> ThreadingHTTPServer:
    """构建线程安全的本地只读 Stage Bundle 试景 HTTP 服务器实例（支持 port=0 动态端口单测）。"""
    repo_root = root_dir.resolve()
    bundles_root = (repo_root / "bundles").resolve()
    local_three_dir = _detect_local_three_dir()

    if three_url:
        eff_three = three_url
        eff_addons = DEFAULT_ADDONS_CDN
    elif local_three_dir is not None:
        eff_three = "/vendor/three/build/three.module.js"
        eff_addons = "/vendor/three/examples/jsm/"
    else:
        eff_three = DEFAULT_THREE_CDN
        eff_addons = DEFAULT_ADDONS_CDN

    html_bytes = (
        _PREVIEW_HTML_TEMPLATE.replace("__THREE_URL__", eff_three)
        .replace("__ADDONS_URL__", eff_addons)
        .encode("utf-8")
    )

    class _Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            raw_path = unquote(urlparse(self.path).path)
            if raw_path in ("/", "/index.html"):
                self._send_bytes(200, "text/html; charset=utf-8", html_bytes)
                return
            if raw_path == "/api/scene_index.json":
                payload = json.dumps(load_scene_index(repo_root), ensure_ascii=False, indent=2).encode("utf-8")
                self._send_bytes(200, "application/json; charset=utf-8", payload)
                return
            if raw_path.startswith("/vendor/three/") and local_three_dir is not None:
                rel = raw_path[len("/vendor/three/") :]
                self._serve_jailed_file(local_three_dir, rel)
                return
            if raw_path.startswith("/bundles/"):
                rel = raw_path[len("/bundles/") :]
                self._serve_jailed_file(bundles_root, rel)
                return
            self._send_bytes(404, "text/plain; charset=utf-8", b"Not Found")

        def _serve_jailed_file(self, jail_root: Path, rel_str: str) -> None:
            if not rel_str or "\\" in rel_str or ".." in Path(rel_str).parts:
                self._send_bytes(403, "text/plain; charset=utf-8", b"Forbidden")
                return
            candidate = (jail_root / rel_str).resolve()
            if not candidate.is_relative_to(jail_root):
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
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt: str, *args: object) -> None:
            return

    return ThreadingHTTPServer((host, int(port)), _Handler)


def run_preview_server(
    root_dir: Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    three_url: str | None = None,
) -> int:
    """启动阻塞式本地 3D 舞台试景服务器，按 Ctrl+C 安全退出。"""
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


# ==============================================================================
# §2 底层纯函数算子
# ==============================================================================

def _detect_local_three_dir() -> Path | None:
    """按环境变量探测本机已安装的 three 包目录（实现离线零联网预览，零硬编码路径）。"""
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
