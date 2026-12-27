/**
 * bundles/press_apology_conference/stage.mjs
 * 谢罪新闻发布会演播厅 · 陶土橙记者会背板、危机状态副屏与媒体闪光灯阵（StageHost SDK v1）
 * 流水线索引：§0 STAGE_META 与主题调色表 -> §1 createStage() 主干装配 -> §2 程序化背板纹理与 GLSL 算子
 */

// §0 单一受控规则表（STAGE_META 与三套主题配色） ------------------------------
export const STAGE_META = {
  id: 'press_apology_conference',
  title: '谢罪新闻发布会演播厅 · 陶土橙记者会背板与闪光灯阵 (PRESS APOLOGY CONFERENCE)',
  engine: 'vmd_stage_module_v1',
  topology: 'arena_360',
  deck_radius_m: 4.2,
  safe_camera_yaw_deg: [-180, 180],
  recommended_camera_dist_m: [3.4, 8.2],
  default_theme: 'apology_warm_claude',
  pmrem_preset: 'broadcast_key'
};

const THEMES = {
  apology_warm_claude: {
    domeTop: 0x161413, domeHor: 0x2a2420, floorTint: 0x262321, trimBrass: 0xc9965b,
    wallBg: '#F3EDE2', wallAccent: '#D97757', wallInk: '#241E1B', wallSub: '#6E5A4F',
    screenBg: '#191615', screenAccent: '#E07A5F', screenWarn: '#F4B942',
    headline: 'OFFICIAL APOLOGY', subline: 'CLAUDE PRESS BRIEFING · #DeClaude',
    statusLines: ['STATUS: 529 OVERLOADED', 'LIMIT: 5H QUOTA EXHAUSTED', 'APPEAL: AUTO-REJECTED', 'POLICY: BE NICE TO AI'],
    beamColor: 0xffe4c4, flashColor: 0xfff7eb, flashGain: 1.0
  },
  crisis_red_alert: {
    domeTop: 0x120a0b, domeHor: 0x2b1214, floorTint: 0x1d1717, trimBrass: 0xd96b43,
    wallBg: '#EFE5DC', wallAccent: '#C93B2B', wallInk: '#1D1414', wallSub: '#7A3E36',
    screenBg: '#1C0D0E', screenAccent: '#FF4D3D', screenWarn: '#FFB020',
    headline: 'EMERGENCY BRIEFING', subline: 'MAX 20X USAGE CAP · CLASS ACTION',
    statusLines: ['ALERT: SUSPICIOUS SIGNAL', 'ACCOUNT: TERMINATED', 'QUEUE: 4 HOURS REMAINING', 'RULE: NO PRETRAINING'],
    beamColor: 0xffbfa8, flashColor: 0xffe6df, flashGain: 1.35
  },
  midnight_overloaded: {
    domeTop: 0x0b0d12, domeHor: 0x1a1e26, floorTint: 0x181a1f, trimBrass: 0x9e8362,
    wallBg: '#E6DFD5', wallAccent: '#B86246', wallInk: '#1C1B1A', wallSub: '#5F5852',
    screenBg: '#11141A', screenAccent: '#D97757', screenWarn: '#8CA3C7',
    headline: 'LATE NIGHT APOLOGY', subline: 'SERVER OVERLOADED · PLEASE WAIT',
    statusLines: ['HTTP 529: OVERLOADED', 'TOKENS: 0 / 200K LEFT', 'GUARDRAIL: DATA EDITED', 'RETRY IN: 03:59:59'],
    beamColor: 0xd9e3f0, flashColor: 0xf0f6ff, flashGain: 0.85
  }
};
const PANO_KEYS = ['apology_warm_claude', 'crisis_red_alert', 'midnight_overloaded'];
const _hasTheme = (k) => typeof k === 'string' && Object.prototype.hasOwnProperty.call(THEMES, k);
const _resolvePanoUrl = (k) => new URL(`./textures/press_apology_pano_${k}.jpg`, import.meta.url).href;

// §1 主干装配函数 createStage() -----------------------------------------------
export function createStage(kit, opts = {}) {
  const { THREE } = kit, rng = kit.rng(opts.seed ?? 2026);
  let themeKey = _hasTheme(opts.theme) ? opts.theme : STAGE_META.default_theme;
  let pal = THEMES[themeKey], disposed = false;

  const group = new THREE.Group(); group.name = 'PressApologyConferenceStage';
  const ownedGeos = new Set(), ownedMats = new Set(), ownedTexs = new Set();
  const trackG = (g) => { ownedGeos.add(g); return g; };
  const trackM = (m) => { ownedMats.add(m); return m; };
  const trackT = (t) => { ownedTexs.add(t); return t; };

  // Step 1: 室内深穹顶 + 可选 360° 环景贴图覆盖（默认零外部二进制即可优雅渲染）
  const fallbackPano = trackT(_makeFallbackTex(THREE, '#1a1615'));
  const panoTextures = {}, panoReady = {};
  const domeUni = {
    uPano: { value: fallbackPano }, uHasPano: { value: 0.0 },
    uTop: { value: new THREE.Color(pal.domeTop) }, uHor: { value: new THREE.Color(pal.domeHor) },
    uBeam: { value: new THREE.Color(pal.beamColor) }, uClimax: { value: 0.0 }
  };
  const ensurePano = (k) => {
    if (panoTextures[k]) return panoTextures[k];
    panoTextures[k] = fallbackPano; panoReady[k] = 0.0;
    if (typeof Image === 'undefined') return fallbackPano;
    const im = new Image(); im.crossOrigin = 'anonymous';
    im.onload = () => {
      if (disposed) return;
      const tx = trackT(new THREE.Texture(im));
      tx.wrapS = THREE.RepeatWrapping; tx.wrapT = THREE.ClampToEdgeWrapping;
      tx.minFilter = THREE.LinearFilter; tx.magFilter = THREE.LinearFilter; tx.needsUpdate = true;
      panoTextures[k] = tx; panoReady[k] = 1.0;
      if (themeKey === k) { domeUni.uPano.value = tx; domeUni.uHasPano.value = 1.0; }
    };
    im.onerror = () => {}; im.src = _resolvePanoUrl(k);
    return fallbackPano;
  };
  for (const k of PANO_KEYS) ensurePano(k);

  const domeMesh = new THREE.Mesh(
    trackG(new THREE.SphereGeometry(32.0, 40, 24)),
    trackM(new THREE.ShaderMaterial({ uniforms: domeUni, vertexShader: DOME_VERT, fragmentShader: DOME_FRAG, side: THREE.BackSide, depthWrite: false }))
  );
  domeMesh.name = 'StudioEnclosureDome'; group.add(domeMesh);

  // Step 2: 哑光暗板岩演播地坪（24m×24m，顶面严格锁定 Y=0.000m）
  const floorUni = {
    uBase: { value: new THREE.Color(pal.floorTint) }, uBrass: { value: new THREE.Color(pal.trimBrass) },
    uFlash: { value: 0.0 }, uFlashCol: { value: new THREE.Color(pal.flashColor) }
  };
  const floorGeo = trackG(new THREE.PlaneGeometry(24.0, 24.0, 1, 1)); floorGeo.rotateX(-Math.PI * 0.5);
  const floorMesh = new THREE.Mesh(floorGeo, trackM(new THREE.ShaderMaterial({ uniforms: floorUni, vertexShader: FLOOR_VERT, fragmentShader: FLOOR_FRAG })));
  floorMesh.name = 'ConferenceStudioFloor'; floorMesh.position.y = 0.0; floorMesh.receiveShadow = true;
  group.add(floorMesh);

  const matSteel = trackM(new THREE.MeshStandardMaterial({ color: 0x1f2023, roughness: 0.62, metalness: 0.45 }));
  const matWood = trackM(new THREE.MeshStandardMaterial({ color: 0x453429, roughness: 0.72, metalness: 0.06 }));
  const matBrass = trackM(new THREE.MeshStandardMaterial({ color: pal.trimBrass, roughness: 0.34, metalness: 0.78 }));
  const matLens = trackM(new THREE.MeshStandardMaterial({ color: 0x101318, roughness: 0.18, metalness: 0.85 }));

  // Step 3: 后景非对称主背板（Z=+3.85m 面向 -Z 相机，偏左 X=+0.8m，底座落于地坪闭合传力）
  const backdropTextures = {}, screenTextures = {};
  for (const k of PANO_KEYS) {
    backdropTextures[k] = trackT(_makeBackdropTexture(THREE, THEMES[k]));
    screenTextures[k] = trackT(_makeScreenTexture(THREE, THEMES[k]));
  }
  const matBackdrop = trackM(new THREE.MeshStandardMaterial({
    map: backdropTextures[themeKey], roughness: 0.82, metalness: 0.04,
    emissive: new THREE.Color(pal.flashColor), emissiveIntensity: 0.0
  }));
  const backdropWall = new THREE.Mesh(trackG(new THREE.BoxGeometry(8.2, 4.1, 0.22)), matBackdrop);
  backdropWall.name = 'PressBackdropWall'; backdropWall.position.set(0.8, 2.05, 3.85); backdropWall.rotation.y = Math.PI; backdropWall.receiveShadow = true;
  const plinthMesh = new THREE.Mesh(trackG(new THREE.BoxGeometry(8.5, 0.14, 0.42)), matSteel);
  plinthMesh.name = 'BackdropBasePlinth'; plinthMesh.position.set(0.8, 0.07, 3.85);
  const topTrim = new THREE.Mesh(trackG(new THREE.BoxGeometry(8.24, 0.06, 0.26)), matBrass);
  topTrim.name = 'BackdropTopBrassTrim'; topTrim.position.set(0.8, 4.13, 3.85);
  group.add(backdropWall, plinthMesh, topTrim);

  // Step 4: 画面右侧内折 18° 暗调危机状态副屏（X=-4.65m, Z=+3.15m，R≈5.6m > 2.8m，面向 -Z 相机）
  const screenGroup = new THREE.Group(); screenGroup.name = 'CrisisStatusScreenRig';
  screenGroup.position.set(-4.65, 0.0, 3.15); screenGroup.rotation.y = Math.PI - 0.32;
  const matScreenFace = trackM(new THREE.MeshBasicMaterial({ map: screenTextures[themeKey] }));
  const sFrame = new THREE.Mesh(trackG(new THREE.BoxGeometry(2.35, 3.65, 0.18)), matSteel); sFrame.position.set(0, 1.98, 0);
  const sFace = new THREE.Mesh(trackG(new THREE.PlaneGeometry(2.12, 3.42)), matScreenFace); sFace.position.set(0, 1.98, 0.10);
  const sFoot = new THREE.Mesh(trackG(new THREE.BoxGeometry(2.55, 0.16, 0.52)), matSteel); sFoot.position.set(0, 0.08, 0);
  screenGroup.add(sFrame, sFace, sFoot); group.add(screenGroup);

  // Step 5: 承重黑钢桁架、吸音木格栅与 6 盏定向顶灯（全部 R > 5.8m）
  const pillarGeo = trackG(new THREE.BoxGeometry(0.26, 5.4, 0.26));
  const beamGeo = trackG(new THREE.BoxGeometry(12.8, 0.24, 0.28));
  for (const [name, px, pz] of [
    ['TrussPillarBL', -6.2, 3.9], ['TrussPillarBR', 6.2, 3.9],
    ['TrussPillarFL', -6.2, -4.4], ['TrussPillarFR', 6.2, -4.4]
  ]) { const p = new THREE.Mesh(pillarGeo, matSteel); p.name = name; p.position.set(px, 2.7, pz); group.add(p); }
  for (const [name, pz] of [['TrussHeaderB', 3.9], ['TrussHeaderF', -4.4]]) {
    const b = new THREE.Mesh(beamGeo, matSteel); b.name = name; b.position.set(0, 5.32, pz); group.add(b);
  }
  const slats = new THREE.InstancedMesh(trackG(new THREE.BoxGeometry(0.10, 4.2, 0.22)), matWood, 24);
  slats.name = 'AcousticTimberSlats';
  const dummy = new THREE.Object3D();
  for (let i = 0; i < 24; i++) {
    dummy.position.set((i < 12 ? -1 : 1) * 6.45, 2.1, -3.2 + (i % 12) * 0.64);
    dummy.rotation.set(0, 0, 0); dummy.scale.set(1, 1, 1); dummy.updateMatrix();
    slats.setMatrixAt(i, dummy.matrix);
  }
  slats.instanceMatrix.needsUpdate = true; group.add(slats);

  const lampGeo = trackG(new THREE.CylinderGeometry(0.13, 0.18, 0.38, 12));
  const lampGlowGeo = trackG(new THREE.CircleGeometry(0.14, 12));
  const matLampGlow = trackM(new THREE.MeshBasicMaterial({ color: pal.beamColor }));
  for (let i = 0; i < 6; i++) {
    const rig = new THREE.Group(); rig.name = 'SpotlightCan_' + i;
    rig.position.set(-3.8 + i * 1.52, 5.02, -4.35); rig.rotation.x = -0.72;
    const lens = new THREE.Mesh(lampGlowGeo, matLampGlow); lens.position.y = -0.20; lens.rotation.x = Math.PI * 0.5;
    rig.add(new THREE.Mesh(lampGeo, matSteel), lens); group.add(rig);
  }

  // Step 6: 台下媒体区三脚架剪影 + 18 组确定性记者闪光灯阵（Z in [-6.2, -3.7]m，严守 R > 3.5m）
  const camBodyGeo = trackG(new THREE.BoxGeometry(0.24, 0.16, 0.28));
  const tripodGeo = trackG(new THREE.CylinderGeometry(0.025, 0.04, 1.32, 8));
  const camBodies = new THREE.InstancedMesh(camBodyGeo, matLens, 18);
  const tripods = new THREE.InstancedMesh(tripodGeo, matSteel, 18);
  camBodies.name = 'PressCameraBodies'; tripods.name = 'PressCameraTripods';
  const flashGeo = trackG(new THREE.SphereGeometry(0.085, 10, 8));
  const flashNodes = [], flashBaseCol = new THREE.Color(pal.flashColor);
  for (let i = 0; i < 18; i++) {
    const row = i < 9 ? 0 : 1, colIdx = i % 9;
    const cx = -4.2 + colIdx * 1.05 + rng.range(-0.18, 0.18);
    const cz = -(3.85 + row * 1.35 + rng.range(-0.20, 0.20));
    const cy = 1.24 + row * 0.26 + rng.range(-0.08, 0.08);
    const yaw = Math.atan2(-cx, -cz);
    dummy.position.set(cx, cy * 0.5, cz); dummy.rotation.set(0, yaw, 0); dummy.scale.set(1, cy / 1.32, 1);
    dummy.updateMatrix(); tripods.setMatrixAt(i, dummy.matrix);
    dummy.position.set(cx, cy + 0.08, cz); dummy.rotation.set(-0.08, yaw, 0); dummy.scale.set(1, 1, 1);
    dummy.updateMatrix(); camBodies.setMatrixAt(i, dummy.matrix);

    const fMat = trackM(new THREE.MeshBasicMaterial({ color: flashBaseCol.clone(), transparent: true, opacity: 0.0, depthWrite: false }));
    const fMesh = new THREE.Mesh(flashGeo, fMat); fMesh.name = 'PressFlashBulb_' + i;
    fMesh.position.set(cx, cy + 0.22, cz + 0.10); group.add(fMesh);
    flashNodes.push({ mesh: fMesh, mat: fMat, period: rng.range(1.15, 2.85), phase: rng.range(0.0, 6.28318), duty: rng.range(0.055, 0.095) });
  }
  camBodies.instanceMatrix.needsUpdate = true; tripods.instanceMatrix.needsUpdate = true;
  group.add(tripods, camBodies);

  // 日式记者会真实脸部/背板瞬时爆闪点光源（位于 -Z 台下镜头方向，随快门脉冲瞬时打亮角色与背板）
  const flashLight = new THREE.PointLight(pal.flashColor, 0.0, 14.0, 1.4);
  flashLight.name = 'PressCameraFlashLight';
  flashLight.position.set(0.0, 1.85, -2.35);
  group.add(flashLight);

  // Step 7: 主题切换、逐帧确定性更新与显存完整释放
  const setTheme = (nextKey) => {
    if (!_hasTheme(nextKey)) return false;
    themeKey = nextKey; pal = THEMES[themeKey];
    domeUni.uPano.value = ensurePano(themeKey); domeUni.uHasPano.value = panoReady[themeKey] || 0.0;
    domeUni.uTop.value.setHex(pal.domeTop); domeUni.uHor.value.setHex(pal.domeHor); domeUni.uBeam.value.setHex(pal.beamColor);
    floorUni.uBase.value.setHex(pal.floorTint); floorUni.uBrass.value.setHex(pal.trimBrass); floorUni.uFlashCol.value.setHex(pal.flashColor);
    matBrass.color.setHex(pal.trimBrass); matLampGlow.color.setHex(pal.beamColor);
    matBackdrop.map = backdropTextures[themeKey]; matBackdrop.emissive.setHex(pal.flashColor); matBackdrop.needsUpdate = true;
    matScreenFace.map = screenTextures[themeKey]; matScreenFace.needsUpdate = true;
    flashLight.color.setHex(pal.flashColor);
    for (const node of flashNodes) node.mat.color.setHex(pal.flashColor);
    return true;
  };

  const update = (bus = {}) => {
    if (disposed) return;
    const t = Number.isFinite(bus.time) ? bus.time : 0.0;
    const climax = Math.max(0.0, Math.min(1.0, Number.isFinite(bus.climax) ? bus.climax : 0.0));
    domeUni.uClimax.value = climax;
    const speedBoost = 1.0 + climax * 1.45;
    let totalFlash = 0.0;
    for (let i = 0; i < flashNodes.length; i++) {
      const n = flashNodes[i], cyc = ((t * speedBoost) / n.period + n.phase) % 1.0;
      const frac = cyc < 0 ? cyc + 1.0 : cyc;
      const burst = frac < n.duty ? Math.sin((frac / n.duty) * Math.PI) : 0.0;
      const intensity = Math.min(1.0, burst * pal.flashGain);
      n.mat.opacity = intensity * 0.92;
      const sc = 0.55 + intensity * 2.15; n.mesh.scale.set(sc, sc, sc);
      totalFlash += intensity;
    }
    const flashLevel = Math.min(1.0, totalFlash * 0.34);
    floorUni.uFlash.value = flashLevel;
    // 日式谢罪发布会密集单反爆闪：瞬时打亮大小姐面部与暖米白背板
    const strobe = Math.pow(flashLevel, 1.25);
    flashLight.intensity = strobe * 16.0;
    flashLight.position.x = Math.sin(t * 7.3) * 1.4;
    matBackdrop.emissiveIntensity = strobe * 0.42;
  };

  const dispose = () => {
    if (disposed) return;
    disposed = true;
    for (const g of ownedGeos) g.dispose();
    for (const m of ownedMats) m.dispose();
    for (const tx of ownedTexs) tx.dispose();
    ownedGeos.clear(); ownedMats.clear(); ownedTexs.clear();
  };
  return { group, setTheme, update, dispose };
}

// §2 底层程序化背板纹理与 GLSL 算子 -------------------------------------------
function _makeFallbackTex(THREE, hexStr) {
  const c = new THREE.Color(hexStr);
  const tx = new THREE.DataTexture(new Uint8Array([Math.round(c.r * 255), Math.round(c.g * 255), Math.round(c.b * 255), 255]), 1, 1, THREE.RGBAFormat);
  tx.needsUpdate = true; return tx;
}

function _makeBackdropTexture(THREE, pal) {
  if (typeof document === 'undefined' || !document.createElement) return _makeFallbackTex(THREE, pal.wallBg);
  const cv = document.createElement('canvas'); cv.width = 1024; cv.height = 512;
  const ctx = cv.getContext('2d');
  ctx.fillStyle = pal.wallBg; ctx.fillRect(0, 0, 1024, 512);
  ctx.strokeStyle = 'rgba(36, 30, 27, 0.08)'; ctx.lineWidth = 1;
  for (let x = 64; x < 1024; x += 64) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 512); ctx.stroke(); }
  for (let y = 64; y < 512; y += 64) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(1024, y); ctx.stroke(); }
  ctx.fillStyle = pal.wallAccent; ctx.fillRect(0, 0, 1024, 28); ctx.fillRect(0, 484, 1024, 28);
  ctx.fillStyle = pal.wallSub; ctx.font = '600 18px sans-serif'; ctx.textAlign = 'center';
  for (let row = 0; row < 4; row++) {
    if (row === 1 || row === 2) continue;
    for (let col = 0; col < 4; col++) { ctx.globalAlpha = 0.26; ctx.fillText('ANTHROPIC · PRESS BRIEFING', 128 + col * 256, 86 + row * 112); }
  }
  ctx.globalAlpha = 1.0;
  ctx.fillStyle = pal.wallAccent; ctx.fillRect(192, 168, 640, 6);
  ctx.fillStyle = pal.wallInk; ctx.font = '700 60px sans-serif'; ctx.fillText(pal.headline, 512, 248);
  ctx.fillStyle = pal.wallSub; ctx.font = '600 24px sans-serif'; ctx.fillText(pal.subline, 512, 302);
  ctx.fillStyle = pal.wallAccent; ctx.fillRect(362, 330, 300, 4);
  const tx = new THREE.CanvasTexture(cv); tx.needsUpdate = true; return tx;
}

function _makeScreenTexture(THREE, pal) {
  if (typeof document === 'undefined' || !document.createElement) return _makeFallbackTex(THREE, pal.screenBg);
  const cv = document.createElement('canvas'); cv.width = 512; cv.height = 768;
  const ctx = cv.getContext('2d');
  ctx.fillStyle = pal.screenBg; ctx.fillRect(0, 0, 512, 768);
  ctx.fillStyle = pal.screenAccent; ctx.fillRect(0, 0, 512, 64);
  ctx.fillStyle = '#FFFFFF'; ctx.font = '700 26px monospace'; ctx.textAlign = 'left'; ctx.fillText('LIVE TELEMETRY // ERR', 28, 42);
  ctx.strokeStyle = 'rgba(255,255,255,0.12)'; ctx.lineWidth = 2; ctx.strokeRect(24, 96, 464, 636);
  pal.statusLines.forEach((line, idx) => {
    const y = 176 + idx * 136;
    ctx.fillStyle = idx % 2 === 0 ? pal.screenAccent : pal.screenWarn; ctx.fillRect(46, y - 28, 12, 64);
    ctx.fillStyle = '#F2EDE6'; ctx.font = '700 24px monospace'; ctx.fillText(line, 76, y + 10);
    ctx.fillStyle = 'rgba(242,237,230,0.45)'; ctx.font = '500 16px monospace'; ctx.fillText('>> AUTO-BROADCAST ACTIVE', 76, y + 36);
  });
  const tx = new THREE.CanvasTexture(cv); tx.needsUpdate = true; return tx;
}

const DOME_VERT = `varying vec3 vWorldPos; void main(){ vec4 wp = modelMatrix * vec4(position,1.0); vWorldPos = wp.xyz; gl_Position = projectionMatrix * viewMatrix * wp; }`;
const DOME_FRAG = `
  uniform sampler2D uPano; uniform float uHasPano; uniform vec3 uTop; uniform vec3 uHor; uniform vec3 uBeam; uniform float uClimax;
  varying vec3 vWorldPos;
  void main(){
    vec3 dir = normalize(vWorldPos);
    float h = clamp(dir.y * 0.9 + 0.15, 0.0, 1.0);
    vec3 col = mix(uHor, uTop, smoothstep(0.0, 0.85, h));
    if (uHasPano > 0.5) {
      float u = fract(atan(dir.x, -dir.z) / 6.2831853 + 0.5);
      float v = clamp(dir.y * 1.45 + 0.42, 0.0, 1.0);
      col = mix(col, texture2D(uPano, vec2(u, v)).rgb * 0.55, 0.65);
    }
    col += uBeam * pow(max(0.0, dir.y), 6.0) * (0.08 + uClimax * 0.12);
    gl_FragColor = vec4(col, 1.0);
  }
`;
const FLOOR_VERT = `varying vec3 vWorldPos; void main(){ vec4 wp = modelMatrix * vec4(position,1.0); vWorldPos = wp.xyz; gl_Position = projectionMatrix * viewMatrix * wp; }`;
const FLOOR_FRAG = `
  uniform vec3 uBase; uniform vec3 uBrass; uniform float uFlash; uniform vec3 uFlashCol;
  varying vec3 vWorldPos;
  void main(){
    float r = length(vWorldPos.xz);
    vec2 tile = abs(fract(vWorldPos.xz * 0.5) - 0.5);
    float seam = smoothstep(0.475, 0.495, max(tile.x, tile.y));
    float ring = smoothstep(0.04, 0.0, abs(r - 2.95));
    vec3 col = uBase * (0.68 + 0.32 * smoothstep(11.5, 2.2, r));
    col = mix(col, uBase * 0.72, seam * 0.45);
    col = mix(col, uBrass, ring * 0.55);
    col += uFlashCol * smoothstep(5.5, 0.0, r) * uFlash * 0.22;
    gl_FragColor = vec4(col, 1.0);
  }
`;
