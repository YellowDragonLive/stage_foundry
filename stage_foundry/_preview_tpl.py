"""stage_foundry 独立 3D 试景台 HTML/JS 前端模板（支持双轨 procedural_mutable 与 curated_static）。

流水线：§0 前端模板常量 -> §1 render_preview_html()
"""
from __future__ import annotations

import json

# §0 独立试景台单页模板（零外部构建依赖；藏品轨自动启用 ACESFilmic + env_ibl.png 并折叠动态滑块）
_PREVIEW_HTML_TEMPLATE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>stage_foundry · 独立 3D 试景台 v0.3</title>
<script type="importmap">{"imports":{"three":__THREE_URL__,"three/addons/":__ADDONS_URL__}}</script>
<style>
:root{color-scheme:dark;font-family:system-ui,-apple-system,sans-serif}
body{margin:0;overflow:hidden;background:#0b101b;color:#e7edf6}
#hud{position:fixed;top:14px;left:14px;z-index:10;width:332px;background:rgba(13,19,32,.86);backdrop-filter:blur(10px);border:1px solid rgba(148,173,212,.24);border-radius:12px;padding:12px 14px;box-shadow:0 10px 28px rgba(0,0,0,.45);font-size:13px}
.title{font-weight:600;font-size:14px;margin-bottom:8px;color:#9dd2ff}.row{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:6px 0}
select,input[type="range"]{flex:1}select,button{background:#172238;color:#e7edf6;border:1px solid #304468;border-radius:6px;padding:4px 8px;font-size:12px;cursor:pointer}
button.active{background:#26548c;border-color:#6bb6ff;color:#fff}#modeBar{display:flex;flex-wrap:wrap;gap:6px;margin:7px 0}
.val{width:42px;text-align:right;font-variant-numeric:tabular-nums;color:#9fb3d1}#meta{margin-top:8px;padding-top:8px;border-top:1px solid rgba(148,173,212,.16);color:#9fb3d1;font-size:12px;line-height:1.45}
.err{color:#ff8a8a;font-weight:600}
</style></head><body>
<div id="hud">
<div class="title">stage_foundry · 独立试景台 v0.3</div>
<div class="row"><label>舞台</label><select id="selStage"></select></div>
<div class="row"><label>主题</label><select id="selTheme"></select></div>
<div id="modeBar"></div>
<div class="row"><label><input type="checkbox" id="chkRuler" checked/> 1.65m 舞者/净空尺</label></div>
<div id="dynBox">
<div class="row"><button id="btnPlay">暂停时钟</button></div>
<div class="row"><label>Time</label><input id="rngTime" type="range" min="0" max="105" step="0.1" value="0"/><span class="val" id="vTime">0.0s</span></div>
<div class="row"><label>Climax</label><input id="rngClimax" type="range" min="0" max="1.5" step="0.02" value="0.35"/><span class="val" id="vClimax">0.35</span></div>
<div class="row"><label>Wind</label><input id="rngWind" type="range" min="0" max="1.6" step="0.02" value="0.52"/><span class="val" id="vWind">0.52</span></div>
</div>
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
const $=(id)=>document.getElementById(id),selStage=$('selStage'),selTheme=$('selTheme'),modeBar=$('modeBar'),rngTime=$('rngTime'),rngClimax=$('rngClimax'),rngWind=$('rngWind'),dynBox=$('dynBox');
let cards=[],activeStage=null,activeMod=null,activeCard=null,mountSeq=0,playing=true,lastMs=performance.now();
function resetLighting(){
  scene.background=null;scene.fog=null;
  if(scene.environment&&(scene.environment.userData?.foundryOwnedEnv||scene.environment.userData?.palaceEnv)){scene.environment.dispose?.();scene.environment=null}
  renderer.toneMapping=THREE.NoToneMapping;renderer.toneMappingExposure=1.0;
  hemiL.color.setHex(0xddeeff);hemiL.groundColor.setHex(0x24303a);hemiL.intensity=1.35;
  dirL.color.setHex(0xfff4e0);dirL.intensity=1.6;dirL.position.set(3.5,6.2,4.2);
}
function disposeGroup(g){g.traverse((o)=>{o.geometry?.dispose();(Array.isArray(o.material)?o.material:[o.material]).forEach((m)=>{if(!m)return;for(const k of['map','normalMap','roughnessMap','metalnessMap','aoMap','emissiveMap'])m[k]?.dispose?.();m.dispose()})})}
function applyTheme(th){if(glbGroup&&activeMod?.applyGlbTheme)activeMod.applyGlbTheme(glbGroup,th,{THREE,scene,hemiL,dirL,renderer});else if(activeStage)activeStage.setTheme(th)}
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
  const track=card.scene_track||'procedural_mutable';
  dynBox.style.display=track==='curated_static'?'none':'block';
  if(activeStage){scene.remove(activeStage.group);activeStage.dispose();activeStage=null}
  if(glbGroup){scene.remove(glbGroup);disposeGroup(glbGroup);glbGroup=null;propInit.clear()}
  if(deckRing){rulerGroup.remove(deckRing);deckRing.geometry.dispose();deckRing=null}
  let glbErr=null;
  if(card.entry_glb){try{
    const vt=card.glb_sha256?`?v=${card.glb_sha256.slice(0,8)}`:'';
    const gltf=await new GLTFLoader().loadAsync(`/${card.bundle_path}/${card.entry_glb}${vt}`);
    if(seq!==mountSeq){disposeGroup(gltf.scene);return}
    glbGroup=gltf.scene;glbGroup.traverse((o)=>{if(o.name?.startsWith('PROP_'))propInit.set(o.name,{obj:o,pos:o.position.clone(),rot:o.rotation.clone(),scale:o.scale.clone()})});
    scene.add(glbGroup);
    if(card.entry_mjs){try{const mod=await import(`/${card.bundle_path}/${card.entry_mjs}`);if(seq!==mountSeq)return;activeMod=mod}catch(e){console.warn('[preview] mjs:',e)}}
  }catch(e){glbErr=String(e?.message||e);console.error('[preview] glb:',e)}}
  if(seq!==mountSeq)return;
  if(track==='curated_static'){
    renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.05;
    try{
      const tex=await new THREE.TextureLoader().loadAsync(`/${card.bundle_path}/textures/env_ibl.png`);
      if(seq!==mountSeq){tex.dispose();return}
      tex.mapping=THREE.EquirectangularReflectionMapping;tex.colorSpace=THREE.SRGBColorSpace;tex.userData={foundryOwnedEnv:true};
      scene.environment=tex;scene.background=tex;
    }catch(_){}
  }
  if(!glbGroup&&!card.entry_glb){const mod=await import(`/${card.bundle_path}/${card.entry_mjs}`);if(seq!==mountSeq)return;activeMod=mod;activeStage=mod.createStage({THREE,rng:makeRng},{seed:2026,theme:card.default_theme});scene.add(activeStage.group)}
  deckRing=makeRing(card.deck_radius_m,Number(card.floor_zone?.elevation_m||0)+0.005,wireMat);rulerGroup.add(deckRing);
  selTheme.innerHTML='';for(const th of card.themes){const o=document.createElement('option');o.value=th;o.textContent=th;if(th===card.default_theme)o.selected=true;selTheme.appendChild(o)}
  modeBar.innerHTML='';
  if(card.modes){for(const[mk,mv]of Object.entries(card.modes)){const b=document.createElement('button');b.dataset.mode=mk;b.textContent=mv.label||mk;b.onclick=()=>applyMode(card,mk);modeBar.appendChild(b)}applyMode(card,card.default_mode||Object.keys(card.modes)[0])}
  else{rebuildAvatar('standing',[0,0,0],0,0);applyTheme(selTheme.value)}
  if(glbErr){const m=$('meta');m.className='err';m.textContent=`[GLB_LOAD_ERROR] ${glbErr}`}
  else{const m=$('meta');m.className='';m.textContent=`[${track}] ${card.title} | arch=${card.archetype} | deck=${card.deck_radius_m}m`}
}
const idx=await(await fetch('/api/scene_index.json')).json();cards=idx.cards||[];
const initId=new URLSearchParams(location.search).get('stage');
cards.forEach((c,i)=>{const o=document.createElement('option');o.value=String(i);o.textContent=c.stage_id;if(c.stage_id===initId)o.selected=true;selStage.appendChild(o)});
if(cards.length)await mountStage(cards[Number(selStage.value)||0]);
selStage.onchange=()=>mountStage(cards[Number(selStage.value)]);selTheme.onchange=()=>applyTheme(selTheme.value);
window.__SF_PREVIEW__={camera,controls,scene,renderer,rulerGroup,applyMode:(mk)=>activeCard&&applyMode(activeCard,mk),applyTheme:(th)=>{if(activeCard?.themes?.includes(th)){selTheme.value=th;applyTheme(th)}}};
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


_CURATED_MJS_TPL = """// StageHost SDK v1 藏品少变轨（curated_static）原貌壳
export const STAGE_META = {
  id: __STAGE_ID__, title: __TITLE__, engine: 'vmd_stage_module_v1',
  topology: __TOPOLOGY__, deck_radius_m: __DECK_R__, default_theme: 'canonical',
};
const LOOKS = {
  canonical: { hemi: 0.72, dir: 1.15, dirHex: 0xfff4e0, dirPos: [-5.5, 6.2, 2.2], exp: 1.05 },
  sunset_afterschool: { hemi: 0.55, dir: 1.38, dirHex: 0xffa65c, dirPos: [-6.8, 2.8, 1.4], exp: 0.98 },
  evening_dim: { hemi: 0.42, dir: 0.68, dirHex: 0xc8d8ff, dirPos: [-4.8, 5.2, 2.0], exp: 0.82 },
};
export function createStage(kit, opts = {}) {
  const { THREE } = kit;
  let cur = Object.prototype.hasOwnProperty.call(LOOKS, opts.theme) ? opts.theme : 'canonical';
  const group = new THREE.Group(); group.name = 'CuratedStaticProxy';
  const r = Math.max(7.2, STAGE_META.deck_radius_m * 2.2);
  const geo = new THREE.CylinderGeometry(r, r, 0.08, 48);
  const mat = new THREE.MeshBasicMaterial({ color: 0x302e2c });
  const floor = new THREE.Mesh(geo, mat); floor.name = 'FoundryProxyFloor'; floor.position.y = -0.04; group.add(floor);
  return {
    group, update() {},
    setTheme(th) { if (!Object.prototype.hasOwnProperty.call(LOOKS, th)) return false; cur = th; mat.color.setHex(cur === 'canonical' ? 0x302e2c : (cur === 'sunset_afterschool' ? 0x3a2b24 : 0x1c1b1d)); return true; },
    dispose() { geo.dispose(); mat.dispose(); },
  };
}
export function applyGlbTheme(glbRoot, themeKey, env = {}) {
  if (!glbRoot || !Object.prototype.hasOwnProperty.call(LOOKS, themeKey)) return false;
  const lk = LOOKS[themeKey], { hemiL, dirL, renderer } = env || {};
  if (hemiL) hemiL.intensity = lk.hemi;
  if (dirL) {
    dirL.intensity = lk.dir;
    if (lk.dirHex && dirL.color) dirL.color.setHex(lk.dirHex);
    if (lk.dirPos && dirL.position) dirL.position.set(lk.dirPos[0], lk.dirPos[1], lk.dirPos[2]);
  }
  if (renderer && renderer.toneMappingExposure !== undefined) renderer.toneMappingExposure = lk.exp;
  return true;
}
const GLSL_COMMON = ''; void GLSL_COMMON;
"""


# §1 公开模板渲染入口 ---------------------------------------------------------
def render_curated_stage_mjs(stage_id: str, title: str, topology: str, deck_r: float) -> bytes:
    """渲染藏品少变轨（curated_static）零改色原貌 stage.mjs。"""
    js = lambda s: json.dumps(str(s), ensure_ascii=False)
    txt = (
        _CURATED_MJS_TPL.replace("__STAGE_ID__", js(stage_id))
        .replace("__TITLE__", js(title))
        .replace("__TOPOLOGY__", js(topology))
        .replace("__DECK_R__", f"{deck_r:.3f}")
    )
    return txt.encode("utf-8")


def render_preview_html(three_url: str, addons_url: str) -> bytes:
    """将 Three.js 与 Addons 路径安全转义后注入单页试景台 HTML 并返回 UTF-8 字节。"""
    esc = lambda u: json.dumps(str(u)).replace("<", "\\u003c")
    return _PREVIEW_HTML_TEMPLATE.replace("__THREE_URL__", esc(three_url)).replace("__ADDONS_URL__", esc(addons_url)).encode("utf-8")
