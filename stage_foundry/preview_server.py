"""stage_foundry 1.65m 比例尺与 modes/主题实时试景服务（零主仓依赖）。

流水线：§0 规则表与单页试景器 -> §1 create_preview_server/run_preview_server -> §2 本地 three 探测与安全静态服务
"""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
from urllib.parse import unquote, urlparse

from .indexer import load_scene_index

# §0 受控规则表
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

_PREVIEW_HTML_TEMPLATE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>stage_foundry · 独立 3D 试景台 v0.2</title>
<script type="importmap">{"imports":{"three":"__THREE_URL__","three/addons/":"__ADDONS_URL__"}}</script>
<style>
:root{color-scheme:dark;font-family:system-ui,-apple-system,sans-serif}
body{margin:0;overflow:hidden;background:#0b101b;color:#e7edf6}
#hud{position:fixed;top:14px;left:14px;z-index:10;width:328px;background:rgba(13,19,32,.86);backdrop-filter:blur(10px);border:1px solid rgba(148,173,212,.24);border-radius:12px;padding:12px 14px;box-shadow:0 10px 28px rgba(0,0,0,.45);font-size:13px}
.title{font-weight:600;font-size:14px;margin-bottom:8px;color:#9dd2ff}.row{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:6px 0}
select,input[type="range"]{flex:1}select,button{background:#172238;color:#e7edf6;border:1px solid #304468;border-radius:6px;padding:4px 8px;font-size:12px;cursor:pointer}
button.active{background:#26548c;border-color:#6bb6ff;color:#fff}#modeBar{display:flex;flex-wrap:wrap;gap:6px;margin:7px 0}
.val{width:42px;text-align:right;font-variant-numeric:tabular-nums;color:#9fb3d1}#meta{margin-top:8px;padding-top:8px;border-top:1px solid rgba(148,173,212,.16);color:#9fb3d1;font-size:12px;line-height:1.45}
</style></head><body>
<div id="hud">
<div class="title">stage_foundry · 独立试景台 v0.2</div>
<div class="row"><label>舞台</label><select id="selStage"></select></div>
<div class="row"><label>主题</label><select id="selTheme"></select></div>
<div id="modeBar"></div>
<div class="row"><button id="btnPlay">暂停时钟</button><label><input type="checkbox" id="chkRuler" checked/> 1.65m 舞者/净空尺</label></div>
<div class="row"><label>Time</label><input id="rngTime" type="range" min="0" max="105" step="0.1" value="0"/><span class="val" id="vTime">0.0s</span></div>
<div class="row"><label>Climax</label><input id="rngClimax" type="range" min="0" max="1.5" step="0.02" value="0.35"/><span class="val" id="vClimax">0.35</span></div>
<div class="row"><label>Wind</label><input id="rngWind" type="range" min="0" max="1.6" step="0.02" value="0.52"/><span class="val" id="vWind">0.52</span></div>
<div id="meta">正在载入 scene_index.json ...</div>
</div>
<script type="module">
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
function makeRng(s=2026){let a=(Number(s)>>>0)||1;const r=()=>{a=(a+0x6D2B79F5)>>>0;let t=Math.imul(a^(a>>>15),1|a);t=(t+Math.imul(t^(t>>>7),61|t))^t;return((t^(t>>>14))>>>0)/4294967296};r.range=(l,h)=>l+(h-l)*r();return r}
const renderer=new THREE.WebGLRenderer({antialias:true});
renderer.setPixelRatio(Math.min(devicePixelRatio,2));renderer.setSize(innerWidth,innerHeight);document.body.appendChild(renderer.domElement);
const scene=new THREE.Scene();const hemiL=new THREE.HemisphereLight(0xddeeff,0x24303a,1.35);scene.add(hemiL);
const dirL=new THREE.DirectionalLight(0xfff4e0,1.6);dirL.position.set(3.5,6.2,4.2);scene.add(dirL);
const camera=new THREE.PerspectiveCamera(44,innerWidth/innerHeight,0.1,160);camera.position.set(0,1.55,5.2);
const controls=new OrbitControls(camera,renderer.domElement);controls.target.set(0,1.0,0);controls.update();
const rulerGroup=new THREE.Group(),avatarGroup=new THREE.Group();rulerGroup.add(avatarGroup);
const wireMat=new THREE.LineBasicMaterial({color:0x56d8ff}),warnMat=new THREE.LineBasicMaterial({color:0xffb84d});
const makeRing=(rad,y,mat)=>{const p=[];for(let i=0;i<=72;i++){const a=(i/72)*Math.PI*2;p.push(new THREE.Vector3(Math.cos(a)*rad,y,Math.sin(a)*rad))}return new THREE.Line(new THREE.BufferGeometry().setFromPoints(p),mat)};
rulerGroup.add(makeRing(2.8,0.006,warnMat));
for(const[px,pz]of[[0,0],[1.2,1.2],[-1.2,1.2],[1.2,-1.2],[-1.2,-1.2]]){
  const g=new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(px-0.14,0.008,pz),new THREE.Vector3(px+0.14,0.008,pz),new THREE.Vector3(px,0.008,pz-0.14),new THREE.Vector3(px,0.008,pz+0.14)]);
  rulerGroup.add(new THREE.LineSegments(g,wireMat));
}
let deckRing=null,glbGroup=null,propInit=new Map();scene.add(rulerGroup);
function rebuildAvatar(pose,pos,yaw,hs){
  while(avatarGroup.children.length){const c=avatarGroup.children.pop();c.geometry.dispose()}
  avatarGroup.position.set(pos[0],pos[1],pos[2]);avatarGroup.rotation.set(0,yaw,0);
  const addW=(geo,y,z=0,rx=0)=>{const s=new THREE.LineSegments(new THREE.WireframeGeometry(geo),wireMat);s.position.set(0,y,z);s.rotation.x=rx;geo.dispose();avatarGroup.add(s)};
  if(pose==='standing'){addW(new THREE.CylinderGeometry(0.20,0.24,1.38,14,1,true),0.69);addW(new THREE.SphereGeometry(0.11,10,8),1.53)}
  else{addW(new THREE.CylinderGeometry(0.18,0.20,0.56,12,1,true),0.30);addW(new THREE.SphereGeometry(0.11,10,8),0.72);addW(new THREE.CylinderGeometry(0.08,0.07,0.38,8,1,true),hs<0.20?0.06:0.03,0.20,hs>=0.60?1.18:1.52)}
}
const $=(id)=>document.getElementById(id),selStage=$('selStage'),selTheme=$('selTheme'),modeBar=$('modeBar'),rngTime=$('rngTime'),rngClimax=$('rngClimax'),rngWind=$('rngWind');
let cards=[],activeStage=null,activeMod=null,activeCard=null,mountSeq=0,playing=true,lastMs=performance.now();
function resetLighting(){scene.background=null;scene.fog=null;hemiL.color.setHex(0xddeeff);hemiL.groundColor.setHex(0x24303a);hemiL.intensity=1.35;dirL.color.setHex(0xfff4e0);dirL.intensity=1.6;dirL.position.set(3.5,6.2,4.2)}
function disposeGroup(g){g.traverse((o)=>{o.geometry?.dispose();(Array.isArray(o.material)?o.material:[o.material]).forEach((m)=>m?.dispose())})}
function applyTheme(th){if(glbGroup&&activeMod?.applyGlbTheme)activeMod.applyGlbTheme(glbGroup,th,{THREE,scene,hemiL,dirL});else if(activeStage)activeStage.setTheme(th)}
function applyMode(card,mk){
  const m=card.modes?.[mk]||{hide_props:[],prop_transforms:{}},hide=new Set(m.hide_props||[]);
  for(const[nm,it]of propInit.entries()){
    it.obj.visible=!hide.has(nm);const ov=m.prop_transforms?.[nm],off=ov?.offset_m||[0,0,0],sc=Number(ov?.scale??1.0);
    it.obj.position.set(it.pos.x+off[0],it.pos.y+off[1],it.pos.z+off[2]);
    it.obj.rotation.set(it.rot.x,it.rot.y+((ov?.rot_y_deg||0)*Math.PI/180),it.rot.z);
    it.obj.scale.set(it.scale.x*sc,it.scale.y*sc,it.scale.z*sc);
  }
  for(const b of modeBar.querySelectorAll('button'))b.classList.toggle('active',b.dataset.mode===mk);
  if(m.theme&&card.themes?.includes(m.theme)){selTheme.value=m.theme;applyTheme(m.theme)}
  const elev=Number(card.floor_zone?.elevation_m||0),seat=(card.props||[]).find((p)=>p.mount&&!hide.has(p.node_name));
  if(seat?.mount){const sp=seat.mount.seat_pos_m,fv=seat.mount.forward_vec||[0,0,1];rebuildAvatar('seated',sp,Math.atan2(fv[0],fv[2]),sp[1]-elev)}
  else{const c=card.floor_zone?.center_xz_m||[0,0];rebuildAvatar('standing',[c[0],elev,c[1]],0,0)}
}
async function mountStage(card){
  const seq=++mountSeq;activeCard=card;activeMod=null;resetLighting();
  if(activeStage){scene.remove(activeStage.group);activeStage.dispose();activeStage=null}
  if(glbGroup){scene.remove(glbGroup);disposeGroup(glbGroup);glbGroup=null;propInit.clear()}
  if(deckRing){rulerGroup.remove(deckRing);deckRing.geometry.dispose();deckRing=null}
  if(card.entry_glb){try{
    const vt=card.glb_sha256?`?v=${card.glb_sha256.slice(0,8)}`:'';
    const gltf=await new GLTFLoader().loadAsync(`/${card.bundle_path}/${card.entry_glb}${vt}`);
    if(seq!==mountSeq){disposeGroup(gltf.scene);return}
    glbGroup=gltf.scene;glbGroup.traverse((o)=>{if(o.name?.startsWith('PROP_'))propInit.set(o.name,{obj:o,pos:o.position.clone(),rot:o.rotation.clone(),scale:o.scale.clone()})});
    scene.add(glbGroup);
    if(card.entry_mjs){try{const mod=await import(`/${card.bundle_path}/${card.entry_mjs}`);if(seq!==mountSeq)return;activeMod=mod}catch(e){console.warn('[preview] mjs:',e)}}
  }catch(e){console.warn('[preview] glb:',e)}}
  if(seq!==mountSeq)return;
  if(!glbGroup){const mod=await import(`/${card.bundle_path}/${card.entry_mjs}`);if(seq!==mountSeq)return;activeMod=mod;activeStage=mod.createStage({THREE,rng:makeRng},{seed:2026,theme:card.default_theme});scene.add(activeStage.group)}
  deckRing=makeRing(card.deck_radius_m,Number(card.floor_zone?.elevation_m||0)+0.005,wireMat);rulerGroup.add(deckRing);
  selTheme.innerHTML='';for(const th of card.themes){const o=document.createElement('option');o.value=th;o.textContent=th;if(th===card.default_theme)o.selected=true;selTheme.appendChild(o)}
  modeBar.innerHTML='';
  if(card.modes){for(const[mk,mv]of Object.entries(card.modes)){const b=document.createElement('button');b.dataset.mode=mk;b.textContent=mv.label||mk;b.onclick=()=>applyMode(card,mk);modeBar.appendChild(b)}applyMode(card,card.default_mode||Object.keys(card.modes)[0])}
  else{rebuildAvatar('standing',[0,0,0],0,0);applyTheme(selTheme.value)}
  $('meta').textContent=`${card.title} | arch=${card.archetype} | deck=${card.deck_radius_m}m`;
}
const idx=await(await fetch('/api/scene_index.json')).json();cards=idx.cards||[];
const initId=new URLSearchParams(location.search).get('stage');
cards.forEach((c,i)=>{const o=document.createElement('option');o.value=String(i);o.textContent=c.stage_id;if(c.stage_id===initId)o.selected=true;selStage.appendChild(o)});
if(cards.length)await mountStage(cards[Number(selStage.value)||0]);
selStage.onchange=()=>mountStage(cards[Number(selStage.value)]);selTheme.onchange=()=>applyTheme(selTheme.value);
window.__SF_PREVIEW__={camera,controls,scene,rulerGroup,applyMode:(mk)=>activeCard&&applyMode(activeCard,mk),applyTheme:(th)=>{if(activeCard?.themes?.includes(th)){selTheme.value=th;applyTheme(th)}}};
$('chkRuler').onchange=(e)=>{rulerGroup.visible=e.target.checked};
$('btnPlay').onclick=()=>{playing=!playing;$('btnPlay').textContent=playing?'暂停时钟':'继续播放'};
window.onresize=()=>{camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix();renderer.setSize(innerWidth,innerHeight)};
function tick(now){
  requestAnimationFrame(tick);const dt=Math.min(0.1,(now-lastMs)*0.001);lastMs=now;
  if(playing)rngTime.value=String((Number(rngTime.value)+dt)%105);
  const t=Number(rngTime.value),clx=Number(rngClimax.value),wnd=Number(rngWind.value);
  $('vTime').textContent=t.toFixed(1)+'s';$('vClimax').textContent=clx.toFixed(2);$('vWind').textContent=wnd.toFixed(2);
  if(activeStage)activeStage.update({time:t,climax:clx,mid:0.4,wind:wnd});
  controls.update();renderer.render(scene,camera);
}
requestAnimationFrame(tick);
</script></body></html>
"""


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

    html_bytes = _PREVIEW_HTML_TEMPLATE.replace("__THREE_URL__", eff_three).replace("__ADDONS_URL__", eff_addons).encode("utf-8")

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
                self._serve_jailed_file(local_three_dir, raw_path[len("/vendor/three/") :])
                return
            if raw_path.startswith("/bundles/"):
                self._serve_jailed_file(bundles_root, raw_path[len("/bundles/") :])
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
