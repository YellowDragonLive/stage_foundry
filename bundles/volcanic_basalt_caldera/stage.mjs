/**
 * bundles/volcanic_basalt_caldera/stage.mjs
 * 熔岩玄武火山口 · 六棱玄武岩柱、冷却熔岩裂隙台与升腾火星（VOLCANIC · BASALT CALDERA · StageHost SDK v1）
 * 远景 360° 火山口暮色环景 + Poly Haven CC0 玄武岩 PBR 贴图（dark_rock_02）+ 程序化 Voronoi 岩浆裂隙地面
 * + 260 根非对称阶梯状六棱玄武岩柱（R >= 5.2m，中心舞池 Y=0.000m 净空）+ 8,400 颗热上升火星与火山灰。
 * 流水线索引：§0 STAGE_META 与主题调色表 -> §1 createStage() 主干装配 -> §2 贴图/地形/几何与 GLSL 算子
 */
// §0 单一受控规则表（STAGE_META 与主题调色盘） --------------------------------
export const STAGE_META = {
  id: 'volcanic_basalt_caldera',
  title: '熔岩玄武火山口 · 六棱玄武岩柱与炽热岩浆裂谷 (VOLCANIC · BASALT CALDERA)',
  engine: 'vmd_stage_module_v1',
  topology: 'arena_360',
  deck_radius_m: 4.6,
  safe_camera_yaw_deg: [-180, 180],
  recommended_camera_dist_m: [3.6, 9.2],
  default_theme: 'obsidian_lava_dusk',
  pmrem_preset: 'gold'
};
const THEMES = {
  obsidian_lava_dusk: {
    skyTop: 0x0b0e18, skyHor: 0x2b1d22, rockDark: 0x16161a, rockLit: 0x3b3536,
    lavaDeep: 0x8f1808, lavaCore: 0xff6b1a, lavaHot: 0xffd27a, fog: 0x1e1418,
    keyDir: [0.32, 0.36, 0.87], lavaBoost: 1.0, starAmt: 0.28
  },
  ash_ember_night: {
    skyTop: 0x05060b, skyHor: 0x1b1012, rockDark: 0x0e0e12, rockLit: 0x2a2324,
    lavaDeep: 0x7c1004, lavaCore: 0xff5212, lavaHot: 0xffbe62, fog: 0x120b0d,
    keyDir: [0.28, 0.30, 0.91], lavaBoost: 1.22, starAmt: 0.68
  },
  sulfur_dawn_caldera: {
    skyTop: 0x18212e, skyHor: 0x5c4138, rockDark: 0x1d1c1e, rockLit: 0x52463f,
    lavaDeep: 0x78200c, lavaCore: 0xe66424, lavaHot: 0xffc882, fog: 0x3a2a26,
    keyDir: [0.42, 0.24, 0.87], lavaBoost: 0.78, starAmt: 0.08
  }
};
const PANO_KEYS = ['obsidian_lava_dusk', 'ash_ember_night', 'sulfur_dawn_caldera'];
const _hasTheme = (k) => typeof k === 'string' && Object.prototype.hasOwnProperty.call(THEMES, k);
// §1 主干装配函数 createStage() -----------------------------------------------
export function createStage(kit, opts = {}) {
  const { THREE } = kit, rng = kit.rng(opts.seed ?? 2026);
  let themeKey = _hasTheme(opts.theme) ? opts.theme : STAGE_META.default_theme, disposed = false;
  const pal = THEMES[themeKey], group = new THREE.Group(); group.name = 'VolcanicBasaltCalderaStage';
  const fallbackPano = new THREE.DataTexture(new Uint8Array([36, 22, 24, 255]), 1, 1, THREE.RGBAFormat); fallbackPano.needsUpdate = true;
  const fallbackRock = new THREE.DataTexture(new Uint8Array([42, 40, 42, 255]), 1, 1, THREE.RGBAFormat); fallbackRock.needsUpdate = true;
  const fallbackRough = new THREE.DataTexture(new Uint8Array([220, 220, 220, 255]), 1, 1, THREE.RGBAFormat); fallbackRough.needsUpdate = true;
  const ownedTextures = new Set([fallbackPano, fallbackRock, fallbackRough]);
  const panoTextures = {}, panoReady = {};

  const loadTex = (url, wrapRepeat, onReady) => {
    if (typeof Image === 'undefined' || !url) return;
    const im = new Image(); im.crossOrigin = 'anonymous';
    im.onload = () => {
      if (disposed) return;
      const tx = new THREE.Texture(im);
      tx.wrapS = THREE.RepeatWrapping; tx.wrapT = wrapRepeat ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping;
      tx.minFilter = THREE.LinearFilter; tx.magFilter = THREE.LinearFilter; tx.needsUpdate = true;
      ownedTextures.add(tx); onReady(tx);
    };
    im.onerror = () => {}; im.src = url;
  };
  const ensurePanoTex = (k) => {
    if (panoTextures[k]) return panoTextures[k];
    panoTextures[k] = fallbackPano; panoReady[k] = 0.0;
    loadTex(_resolvePanoUrl(k), false, (tx) => {
      panoTextures[k] = tx; panoReady[k] = 1.0;
      if (themeKey === k) {
        skyUni.uPano.value = tx; skyUni.uHasPano.value = 1.0;
        groundUni.uPano.value = tx; groundUni.uHasPano.value = 1.0;
      }
    });
    return panoTextures[k];
  };
  for (const k of PANO_KEYS) ensurePanoTex(k);

  const skyUni = {
    uPano: { value: panoTextures[themeKey] }, uHasPano: { value: panoReady[themeKey] || 0.0 },
    uTime: { value: 0 }, uClimax: { value: 0 }, uStarAmt: { value: pal.starAmt },
    uTop: { value: new THREE.Color(pal.skyTop) }, uHor: { value: new THREE.Color(pal.skyHor) },
    uLavaCore: { value: new THREE.Color(pal.lavaCore) }, uKeyDir: { value: new THREE.Vector3().fromArray(pal.keyDir) }
  };
  group.add(new THREE.Mesh(
    new THREE.SphereGeometry(48.5, 56, 32),
    new THREE.ShaderMaterial({ uniforms: skyUni, vertexShader: SKY_VERT, fragmentShader: SKY_FRAG, side: THREE.BackSide, depthWrite: false })
  ));

  const groundUni = {
    uPano: { value: panoTextures[themeKey] }, uHasPano: { value: panoReady[themeKey] || 0.0 },
    uRockDiff: { value: fallbackRock }, uRockRough: { value: fallbackRough }, uHasRockTex: { value: 0.0 },
    uTime: { value: 0 }, uClimax: { value: 0 }, uLavaBoost: { value: pal.lavaBoost },
    uRockDark: { value: new THREE.Color(pal.rockDark) }, uRockLit: { value: new THREE.Color(pal.rockLit) },
    uLavaDeep: { value: new THREE.Color(pal.lavaDeep) }, uLavaCore: { value: new THREE.Color(pal.lavaCore) },
    uLavaHot: { value: new THREE.Color(pal.lavaHot) }, uHor: { value: new THREE.Color(pal.skyHor) },
    uKeyDir: { value: new THREE.Vector3().fromArray(pal.keyDir) }
  };
  const terGeo = new THREE.PlaneGeometry(80.0, 80.0, 176, 176); terGeo.rotateX(-Math.PI * 0.5);
  const tPos = terGeo.attributes.position;
  for (let i = 0; i < tPos.count; i++) tPos.setY(i, calderaHeightJS(tPos.getX(i), tPos.getZ(i)));
  terGeo.computeVertexNormals();
  const terrainMesh = new THREE.Mesh(terGeo, new THREE.ShaderMaterial({ uniforms: groundUni, vertexShader: GROUND_VERT, fragmentShader: GROUND_FRAG }));
  terrainMesh.name = 'VolcanicBasaltCalderaFloor'; group.add(terrainMesh);

  // 外围非对称六棱玄武岩柱群（仅分布于左右两翼与侧后方，严禁在 +Z 中景砌墙遮挡远景火山锥）
  const PILLAR_N = 180;
  const colGeo = new THREE.CylinderGeometry(0.46, 0.54, 1.0, 6, 1, false);
  const colMat = new THREE.MeshStandardMaterial({
    color: pal.rockDark, roughness: 0.94, metalness: 0.05, flatShading: true,
    envMapIntensity: 0.22, emissive: new THREE.Color(pal.lavaDeep), emissiveIntensity: 0.03
  });
  const pillars = new THREE.InstancedMesh(colGeo, colMat, PILLAR_N);
  pillars.name = 'HexagonalBasaltColumns';
  const dummy = new THREE.Object3D();
  const clusters = [
    { az: 1.18, r0: 6.8, r1: 18.5, hMax: 2.8 },
    { az: -1.12, r0: 6.6, r1: 17.5, hMax: 2.4 },
    { az: 1.92, r0: 7.4, r1: 21.0, hMax: 3.4 },
    { az: -1.96, r0: 7.6, r1: 21.0, hMax: 3.1 },
    { az: 0.78, r0: 11.5, r1: 20.0, hMax: 1.45 }
  ];
  for (let i = 0; i < PILLAR_N; i++) {
    const cl = clusters[i % clusters.length];
    const az = cl.az + rng.range(-0.32, 0.32);
    const rad = rng.range(cl.r0, cl.r1);
    const px = Math.sin(az) * rad, pz = Math.cos(az) * rad;
    const baseY = calderaHeightJS(px, pz);
    const h = rng.range(0.35, cl.hMax) * (0.45 + 0.55 * Math.min(1.0, (rad - 6.0) / 14.0));
    const sx = rng.range(0.55, 1.25), sz = sx * rng.range(0.88, 1.12);
    dummy.position.set(px, baseY + h * 0.42 - 0.14, pz);
    dummy.rotation.set(rng.range(-0.07, 0.07), rng.range(0, Math.PI * 2), rng.range(-0.07, 0.07));
    dummy.scale.set(sx, h, sz);
    dummy.updateMatrix();
    pillars.setMatrixAt(i, dummy.matrix);
  }
  pillars.instanceMatrix.needsUpdate = true;
  group.add(pillars);

  // 加载 Poly Haven CC0 玄武岩 PBR 贴图（dark_rock_02: diff + nor + rough）
  loadTex(_resolveBasaltUrl('diff'), true, (tx) => {
    groundUni.uRockDiff.value = tx; groundUni.uHasRockTex.value = 1.0;
    colMat.map = tx; colMat.needsUpdate = true;
  });
  loadTex(_resolveBasaltUrl('nor'), true, (tx) => { colMat.normalMap = tx; colMat.needsUpdate = true; });
  loadTex(_resolveBasaltUrl('rough'), true, (tx) => {
    groundUni.uRockRough.value = tx; colMat.roughnessMap = tx; colMat.needsUpdate = true;
  });

  // 局部物理单主光 + 熔岩底反光（严禁均匀无源柔光）
  const lavaRimLight = new THREE.PointLight(pal.lavaCore, 2.2, 26.0, 1.8);
  lavaRimLight.position.set(3.8, 1.2, 7.5);
  group.add(lavaRimLight);
  const ashKeyLight = new THREE.DirectionalLight(pal.rockLit, 0.72);
  ashKeyLight.position.set(pal.keyDir[0] * 18.0, pal.keyDir[1] * 18.0 + 4.0, pal.keyDir[2] * 18.0);
  group.add(ashKeyLight);

  // GPU 热上升火星与火山灰（8,400 颗）
  const EMBER_N = 6200, ASH_N = 2200, TOT_PART = EMBER_N + ASH_N;
  const pPos = new Float32Array(TOT_PART * 3), pSeed = new Float32Array(TOT_PART);
  const pSize = new Float32Array(TOT_PART), pKind = new Float32Array(TOT_PART);
  for (let i = 0; i < TOT_PART; i++) {
    const isAsh = i >= EMBER_N;
    const rad = isAsh ? rng.range(2.5, 26.0) : (2.4 + Math.pow(rng(), 0.85) * 22.0);
    const ang = rng.range(-Math.PI, Math.PI);
    const ex = Math.sin(ang) * rad, ez = Math.cos(ang) * rad;
    pPos[i * 3] = ex; pPos[i * 3 + 1] = rng.range(0.15, 11.5); pPos[i * 3 + 2] = ez;
    pSeed[i] = rng(); pSize[i] = isAsh ? rng.range(0.12, 0.28) : rng.range(0.035, 0.088); pKind[i] = isAsh ? 1.0 : 0.0;
  }
  const partGeo = new THREE.BufferGeometry();
  partGeo.setAttribute('position', new THREE.BufferAttribute(pPos, 3));
  partGeo.setAttribute('aSeed', new THREE.BufferAttribute(pSeed, 1));
  partGeo.setAttribute('aSize', new THREE.BufferAttribute(pSize, 1));
  partGeo.setAttribute('aKind', new THREE.BufferAttribute(pKind, 1));
  const partUni = {
    uTime: { value: 0 }, uClimax: { value: 0 }, uLavaBoost: { value: pal.lavaBoost },
    uLavaCore: { value: new THREE.Color(pal.lavaCore) }, uLavaHot: { value: new THREE.Color(pal.lavaHot) },
    uFog: { value: new THREE.Color(pal.fog) }
  };
  const partPoints = new THREE.Points(partGeo, new THREE.ShaderMaterial({
    uniforms: partUni, vertexShader: EMBER_VERT, fragmentShader: EMBER_FRAG, transparent: true, depthWrite: false
  }));
  partPoints.name = 'VolcanicEmbersAndAsh'; group.add(partPoints);

  function update(bus = {}) {
    const t = Number.isFinite(Number(bus.time)) ? Number(bus.time) : 0;
    const climax = Number.isFinite(Number(bus.climax)) ? Math.max(0, Math.min(2, Number(bus.climax))) : 0;
    for (const uObj of [skyUni, groundUni, partUni]) { uObj.uTime.value = t; uObj.uClimax.value = climax; }
    const pulse = 0.88 + 0.14 * Math.sin(t * 2.3) + 0.06 * Math.sin(t * 5.7);
    lavaRimLight.intensity = 2.1 * THEMES[themeKey].lavaBoost * pulse * (1.0 + 0.28 * climax);
  }
  function setTheme(nextKey) {
    if (!_hasTheme(nextKey)) return false;
    themeKey = nextKey; const np = THEMES[themeKey], tx = ensurePanoTex(themeKey), has = panoReady[themeKey] || 0.0;
    skyUni.uPano.value = tx; skyUni.uHasPano.value = has; skyUni.uStarAmt.value = np.starAmt;
    skyUni.uTop.value.setHex(np.skyTop); skyUni.uHor.value.setHex(np.skyHor);
    skyUni.uLavaCore.value.setHex(np.lavaCore); skyUni.uKeyDir.value.fromArray(np.keyDir);
    groundUni.uPano.value = tx; groundUni.uHasPano.value = has; groundUni.uLavaBoost.value = np.lavaBoost;
    groundUni.uRockDark.value.setHex(np.rockDark); groundUni.uRockLit.value.setHex(np.rockLit);
    groundUni.uLavaDeep.value.setHex(np.lavaDeep); groundUni.uLavaCore.value.setHex(np.lavaCore);
    groundUni.uLavaHot.value.setHex(np.lavaHot); groundUni.uHor.value.setHex(np.skyHor);
    groundUni.uKeyDir.value.fromArray(np.keyDir);
    partUni.uLavaBoost.value = np.lavaBoost; partUni.uLavaCore.value.setHex(np.lavaCore);
    partUni.uLavaHot.value.setHex(np.lavaHot); partUni.uFog.value.setHex(np.fog);
    colMat.color.setHex(np.rockDark); colMat.emissive.setHex(np.lavaDeep);
    lavaRimLight.color.setHex(np.lavaCore); ashKeyLight.color.setHex(np.rockLit);
    ashKeyLight.position.set(np.keyDir[0] * 18.0, np.keyDir[1] * 18.0 + 4.0, np.keyDir[2] * 18.0);
    return true;
  }
  update({});
  function dispose() {
    disposed = true;
    group.traverse((o) => {
      if (o.geometry) o.geometry.dispose();
      if (Array.isArray(o.material)) o.material.forEach((m) => m && m.dispose());
      else if (o.material) o.material.dispose();
    });
    for (const tx of ownedTextures) tx.dispose();
    ownedTextures.clear();
  }
  return { group, update, setTheme, dispose };
}
// §2 底层贴图解析、程序化火山地形与 GLSL 着色器算子 --------------------------
function _resolvePanoUrl(key) {
  try { return new URL('./textures/volcanic_caldera_pano_' + key + '.jpg', import.meta.url).href; } catch (_) { return ''; }
}
function _resolveBasaltUrl(kind) {
  try { return new URL('./textures/basalt_' + kind + '.jpg', import.meta.url).href; } catch (_) { return ''; }
}
function calderaHeightJS(x, z) {
  const r = Math.hypot(x, z);
  if (r <= 6.2) return 0.0;
  const t = Math.min(1.0, Math.max(0.0, (r - 6.2) / 14.0)), mask = t * t * (3.0 - 2.0 * t);
  const ridge = 0.42 + 0.36 * Math.sin(x * 0.21 + z * 0.14) + 0.28 * Math.cos(x * 0.13 - z * 0.19);
  const rim = Math.pow(Math.max(0.0, r - 9.5) * 0.075, 1.38);
  const frontCut = z < -4.0 ? Math.max(0.25, 1.0 - Math.min(0.75, (-z - 4.0) / 16.0)) : 1.0;
  return Math.max(0.0, (ridge + rim) * mask * frontCut);
}

const GLSL_COMMON = `
  float sat(float v) { return clamp(v, 0.0, 1.0); }
  vec2 panoUV(vec3 d) { vec3 n = normalize(d); return vec2(fract(-atan(n.x, n.z) * 0.159154943 + 0.5), clamp((n.y + 0.065) / 0.495, 0.004, 0.996)); }
  vec3 softShoulder(vec3 x) { return x / (vec3(1.0) + 0.24 * x); }
  float h21(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float h31(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
  float basaltCrackDist(vec2 p) {
    vec2 n = floor(p), f = fract(p);
    float d1 = 8.0, d2 = 8.0;
    for (int j = -1; j <= 1; j++) {
      for (int i = -1; i <= 1; i++) {
        vec2 g = vec2(float(i), float(j));
        vec2 o = vec2(h21(n + g), h21(n + g + vec2(37.2, 17.9)));
        vec2 r = g + o * 0.84 - f;
        float d = dot(r, r);
        if (d < d1) { d2 = d1; d1 = d; } else if (d < d2) { d2 = d; }
      }
    }
    return sqrt(d2) - sqrt(d1);
  }`;
const SKY_VERT = `varying vec3 vDir; void main() { vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;
const SKY_FRAG = `
  uniform sampler2D uPano; uniform float uHasPano, uTime, uClimax, uStarAmt;
  uniform vec3 uTop, uHor, uLavaCore, uKeyDir; varying vec3 vDir;
  ${GLSL_COMMON}
  void main() {
    vec3 d = normalize(vDir), K = normalize(uKeyDir);
    float glowBand = exp(-pow((d.y - 0.03) / 0.14, 2.0)) * (0.35 + 0.65 * sat(dot(normalize(vec3(d.x, 0.0, d.z)), normalize(vec3(K.x, 0.0, K.z)))));
    vec3 fallbackSky = mix(uHor, uTop, smoothstep(-0.04, 0.50, d.y)) + uLavaCore * glowBand * 0.24;
    vec3 panoCol = texture2D(uPano, panoUV(d)).rgb;
    panoCol = mix(panoCol, uTop, smoothstep(0.36, 0.50, d.y));
    panoCol = mix(uHor, panoCol, smoothstep(-0.10, -0.02, d.y));
    vec3 col = mix(fallbackSky, panoCol, uHasPano);
    if (uStarAmt > 0.01) {
      vec3 sp = d * 138.0, cell = floor(sp), fr = fract(sp) - 0.5; float rnd = h31(cell);
      vec3 jit = (fract(vec3(rnd * 13.7, rnd * 29.3, rnd * 53.1)) - 0.5) * 0.50;
      float star = step(0.985, rnd) * exp(-dot(fr - jit, fr - jit) * 54.0) * smoothstep(0.22, 0.52, d.y) * (0.55 + 0.45 * sin(uTime * 1.4 + rnd * 73.0));
      col += vec3(0.88, 0.90, 0.96) * star * uStarAmt;
    }
    gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
  }`;
const GROUND_VERT = `varying vec3 vPos, vNorm, vWorldPos; varying float vCamDist;
  void main() {
    vPos = position; vNorm = normalize(normalMatrix * normal);
    vec4 wp = modelMatrix * vec4(position, 1.0); vWorldPos = wp.xyz;
    vec4 mv = viewMatrix * wp; vCamDist = length(mv.xyz) / max(0.001, length(modelMatrix[0].xyz));
    gl_Position = projectionMatrix * mv;
  }`;
const GROUND_FRAG = `
  uniform sampler2D uPano, uRockDiff, uRockRough;
  uniform float uHasPano, uHasRockTex, uTime, uClimax, uLavaBoost;
  uniform vec3 uRockDark, uRockLit, uLavaDeep, uLavaCore, uLavaHot, uHor, uKeyDir;
  varying vec3 vPos, vNorm, vWorldPos; varying float vCamDist;
  ${GLSL_COMMON}
  void main() {
    vec2 p = vPos.xz; float rad = length(p);
    vec3 vRay = normalize(vWorldPos - cameraPosition), K = normalize(uKeyDir), N = normalize(vNorm);
    // 多尺度 CC0 玄武岩贴图采样（近景细腻磨损，远景去重复感）
    vec3 texNear = texture2D(uRockDiff, p * 0.38).rgb;
    vec3 texFar = texture2D(uRockDiff, p * 0.11 + vec2(0.37, 0.61)).rgb;
    float roughVal = mix(0.88, texture2D(uRockRough, p * 0.34).r, uHasRockTex);
    vec3 rockAlbedo = mix(mix(uRockDark, uRockLit, 0.42), (texNear * 0.62 + texFar * 0.38) * uRockLit * 1.65, uHasRockTex);
    float ndl = sat(dot(N, K));
    float shadowContrast = smoothstep(0.08, 0.72, ndl);
    vec3 litRock = rockAlbedo * (0.28 + 0.72 * shadowContrast) * (0.85 + 0.15 * (1.0 - roughVal));
    // 强域扭曲有机冷却熔岩裂隙（避免规则网格感；中心舞池保持沉稳冷却玄武岩，外围展开不均匀熔岩脉）
    vec2 warp1 = vec2(sin(p.y * 0.42 + cos(p.x * 0.31) * 1.4), cos(p.x * 0.39 - sin(p.y * 0.29) * 1.4)) * 1.15;
    vec2 warp2 = vec2(cos(p.x * 1.15 - p.y * 0.85), sin(p.y * 1.05 + p.x * 0.78)) * 0.28;
    vec2 pw = p + warp1 + warp2;
    float dMain = basaltCrackDist(pw * 0.26 + vec2(0.0, uTime * 0.010));
    float dSub = basaltCrackDist((pw * 0.58) + vec2(3.7, -2.1));
    float veinMask = smoothstep(0.18, 0.76, 0.5 + 0.5 * sin(p.x * 0.22 + sin(p.y * 0.19) * 1.8));
    float ringMask = smoothstep(2.4, 5.2, rad) * (1.0 - smoothstep(16.5, 27.0, rad)) * (0.28 + 0.72 * veinMask);
    float centerHint = (1.0 - smoothstep(1.8, 3.0, rad)) * 0.10 * veinMask;
    float pulse = 0.84 + 0.16 * sin(uTime * 1.85 + p.x * 0.45 - p.y * 0.35);
    float crackWide = (1.0 - smoothstep(0.008, 0.075, dMain)) * (ringMask + centerHint);
    float crackHot = (1.0 - smoothstep(0.003, 0.024, dMain)) * ringMask + (1.0 - smoothstep(0.003, 0.018, dSub)) * ringMask * 0.38;
    vec3 lavaCol = mix(uLavaDeep, uLavaCore, sat(crackWide * 1.4)) + uLavaHot * sat(crackHot * 1.35);
    vec3 col = litRock + lavaCol * (crackWide * 0.85 + crackHot * 1.15) * uLavaBoost * pulse * (1.0 + 0.25 * uClimax);
    // 裂隙边缘受热微红泛光（物理接触热辐射，非全局糖水光）
    float heatHalo = (1.0 - smoothstep(0.08, 0.26, dMain)) * ringMask;
    col += uLavaDeep * heatHalo * 0.35 * uLavaBoost;
    vec3 horizonTarget = mix(uHor, texture2D(uPano, panoUV(vRay)).rgb, uHasPano);
    float rimMelt = clamp(smoothstep(18.0, 37.5, rad) + (1.0 - exp(-0.00045 * vCamDist * vCamDist)) * 0.46, 0.0, 1.0);
    gl_FragColor = vec4(clamp(mix(softShoulder(col), horizonTarget, rimMelt), 0.0, 1.0), 1.0);
  }`;
const EMBER_VERT = `
  attribute float aSeed, aSize, aKind; uniform float uTime, uClimax;
  varying float vAlpha, vKind, vHeat, vCamDist;
  void main() {
    vKind = aKind; vec3 p = position;
    float spd = (aKind > 0.5) ? (0.18 + 0.14 * fract(aSeed * 9.7)) : (0.58 + 0.65 * fract(aSeed * 13.3));
    float yLoop = mod(p.y + uTime * spd, 11.4) + 0.12;
    float sway = (aKind > 0.5) ? 0.55 : 0.92;
    p.x += sin(uTime * (0.75 + 0.5 * fract(aSeed * 5.3)) + aSeed * 37.0 + yLoop * 0.45) * sway;
    p.z += cos(uTime * (0.68 + 0.4 * fract(aSeed * 7.1)) + aSeed * 29.0 + yLoop * 0.40) * sway;
    p.y = yLoop;
    vHeat = clamp(1.0 - yLoop / 9.2, 0.0, 1.0);
    float flicker = 0.55 + 0.45 * sin(uTime * 4.2 + aSeed * 83.0);
    vec4 mv = modelViewMatrix * vec4(p, 1.0); float ws = max(0.001, length(modelMatrix[0].xyz));
    vCamDist = length(mv.xyz) / ws;
    vAlpha = smoothstep(0.15, 0.9, yLoop) * (1.0 - smoothstep(8.5, 11.4, yLoop)) * smoothstep(1.6, 3.2, vCamDist)
      * (1.0 - smoothstep(22.0, 38.0, vCamDist)) * ((aKind > 0.5) ? 0.32 : (0.48 + 0.52 * flicker)) * (0.85 + 0.30 * uClimax);
    gl_PointSize = clamp(aSize * ws * (330.0 / max(1.6, -mv.z)), 1.5, (aKind > 0.5) ? 13.0 : 8.5);
    gl_Position = projectionMatrix * mv;
  }`;
const EMBER_FRAG = `
  uniform vec3 uLavaCore, uLavaHot, uFog; uniform float uLavaBoost;
  varying float vAlpha, vKind, vHeat, vCamDist;
  void main() {
    vec2 uv = (gl_PointCoord - 0.5) * 2.0; float r2 = dot(uv, uv); if (r2 > 1.0) discard;
    float fogF = clamp(1.0 - exp(-0.00044 * vCamDist * vCamDist), 0.0, 1.0);
    if (vKind > 0.5) {
      float ash = exp(-r2 * 2.8) * (1.0 - r2);
      gl_FragColor = vec4(mix(vec3(0.24, 0.21, 0.22), uFog, 0.55), clamp(ash * vAlpha * 0.60, 0.0, 0.48));
      return;
    }
    float core = exp(-r2 * 9.5) * (1.0 - r2);
    vec3 col = mix(uLavaCore, uLavaHot, vHeat * 0.85) * min(1.3, uLavaBoost);
    gl_FragColor = vec4(mix(col, uFog, fogF * 0.45), clamp(core * vAlpha, 0.0, 0.95));
  }`;
