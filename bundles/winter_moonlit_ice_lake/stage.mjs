/**
 * data/stages/js_stages/winter_moonlit_ice_lake.mjs
 * 寒江孤月玄冰湖 · 极夜玄冰镜湖、三层视差冰裂与碎银月道（WINTER · MOONLIT ICE LAKE · StageHost SDK v1.2 · 纯自然零建筑）
 * 风定云散后的极简寒夜美学：定制 360° 无缝偏轴孤月冰晕环景 + Y=0.000m 无边深墨玄冰镜湖（三层视差冰裂纹 +
 * 菲涅尔真实雪山孤月倒影 + 碎银月光波道）+ 38,000 颗冰面六角霜花 + 10,000 颗悬浮钻石冰尘，零建筑构件。
 */
export const STAGE_META = {
  id: 'winter_moonlit_ice_lake',
  title: '寒江孤月玄冰湖 · 极夜玄冰镜湖与碎银月道 (WINTER · MOONLIT ICE LAKE)',
  engine: 'vmd_stage_module_v1',
  topology: 'open_horizon',
  deck_radius_m: 4.6,
  safe_camera_yaw_deg: [-180, 180],
  recommended_camera_dist_m: [3.6, 9.4],
  default_theme: 'obsidian_silver_moon',
  pmrem_preset: 'lotus'
};
const THEMES = {
  obsidian_silver_moon: {
    skyTop: 0x081022, skyHor: 0x1c2e48, iceDeep: 0x0a1626, iceMid: 0x19314a, crackCol: 0x9ec6e8,
    moonCol: 0xedf4ff, shoreSnow: 0x6f86a2, fog: 0x1a2c44, starAmt: 0.72, moonDir: [-0.23, 0.28, 0.93]
  },
  celestial_star_ice: {
    skyTop: 0x050d24, skyHor: 0x142848, iceDeep: 0x061428, iceMid: 0x123254, crackCol: 0x86d4f4,
    moonCol: 0xdcf0ff, shoreSnow: 0x5c7ea0, fog: 0x132644, starAmt: 0.95, moonDir: [-0.23, 0.30, 0.92]
  },
  pale_frost_moonset: {
    skyTop: 0x14243c, skyHor: 0x3d526b, iceDeep: 0x162436, iceMid: 0x2c425a, crackCol: 0xc2d4e4,
    moonCol: 0xf8efe2, shoreSnow: 0x8ea0b4, fog: 0x3a4f68, starAmt: 0.38, moonDir: [-0.25, 0.21, 0.94]
  }
};
const PANO_KEYS = ['obsidian_silver_moon', 'celestial_star_ice', 'pale_frost_moonset'], _PRELOADED_IMGS = {};
function _resolvePanoUrl(key) {
  const custom = typeof globalThis !== 'undefined' && globalThis.__WINTER_MOON_PANO_URLS;
  if (custom && custom[key]) return custom[key];
  try { return new URL('./textures/winter_moon_pano_' + key + '.jpg', import.meta.url).href; } catch (_) { return ''; }
}
async function _preloadAllPanos() {
  if (typeof Image === 'undefined') return;
  await Promise.all(PANO_KEYS.map((k) => new Promise((res) => {
    const url = _resolvePanoUrl(k); if (!url) { res(); return; }
    const img = new Image(); img.crossOrigin = 'anonymous';
    img.onload = () => { _PRELOADED_IMGS[k] = img; if (typeof img.decode === 'function') img.decode().then(res, res); else res(); };
    img.onerror = () => res(); img.src = url;
  })));
}
_preloadAllPanos();

function lakeHeightJS(x, z) {
  const r = Math.hypot(x, z);
  if (r <= 11.5) return 0.0;
  const t = Math.min(1.0, Math.max(0.0, (r - 11.5) / 10.5)), mask = t * t * (3.0 - 2.0 * t);
  const bank = 0.24 + 0.18 * Math.sin(x * 0.16 + z * 0.12) + 0.14 * Math.cos(x * 0.11 - z * 0.15);
  return Math.max(0.0, (bank + Math.pow(Math.max(0.0, r - 15.0) * 0.038, 1.28)) * mask);
}

const GLSL_COMMON = `
  float sat(float v) { return clamp(v, 0.0, 1.0); }
  vec2 panoUV(vec3 d) { vec3 n = normalize(d); return vec2(fract(-atan(n.x, n.z) * 0.159154943 + 0.5), clamp((n.y + 0.065) / 0.495, 0.004, 0.996)); }
  vec3 softShoulder(vec3 x) { return x / (vec3(1.0) + 0.22 * x); }
  float h21(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float h31(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
  // 轻量 Voronoi 冰裂纹场（返回距细胞边界的最小距离）
  float iceCrackDist(vec2 p) {
    vec2 n = floor(p), f = fract(p);
    float d1 = 8.0, d2 = 8.0;
    for (int j = -1; j <= 1; j++) {
      for (int i = -1; i <= 1; i++) {
        vec2 g = vec2(float(i), float(j));
        vec2 o = vec2(h21(n + g), h21(n + g + vec2(37.2, 17.9)));
        vec2 r = g + o * 0.82 - f;
        float d = dot(r, r);
        if (d < d1) { d2 = d1; d1 = d; } else if (d < d2) { d2 = d; }
      }
    }
    return sqrt(d2) - sqrt(d1);
  }`;
const GLSL_LAKE_H = `
  float lakeH(vec2 p) {
    float r = length(p); if (r <= 11.5) return 0.0;
    float t = clamp((r - 11.5) / 10.5, 0.0, 1.0), mask = t * t * (3.0 - 2.0 * t);
    float bank = 0.24 + 0.18 * sin(p.x * 0.16 + p.y * 0.12) + 0.14 * cos(p.x * 0.11 - p.y * 0.15);
    return max(0.0, (bank + pow(max(0.0, r - 15.0) * 0.038, 1.28)) * mask);
  }`;
const SKY_VERT = `varying vec3 vDir; void main() { vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;
const SKY_FRAG = `
  uniform sampler2D uPano; uniform float uHasPano, uTime, uClimax, uStarAmt; uniform vec3 uTop, uHor, uMoonCol, uMoonDir; varying vec3 vDir;
  ${GLSL_COMMON}
  void main() {
    vec3 d = normalize(vDir), M = normalize(uMoonDir);
    float mDot = sat(dot(d, M));
    vec3 fallbackSky = mix(uHor, uTop, smoothstep(-0.04, 0.52, d.y)) + uMoonCol * (0.20 * pow(mDot, 16.0) + 0.90 * smoothstep(0.9985, 0.9994, mDot));
    vec3 panoCol = texture2D(uPano, panoUV(d)).rgb;
    panoCol = mix(panoCol, uTop, smoothstep(0.36, 0.50, d.y));
    panoCol = mix(uHor, panoCol, smoothstep(-0.10, -0.02, d.y));
    vec3 col = mix(fallbackSky, panoCol, uHasPano);
    if (uStarAmt > 0.01) {
      vec3 sp = d * 144.0, cell = floor(sp), fr = fract(sp) - 0.5; float rnd = h31(cell);
      vec3 jit = (fract(vec3(rnd * 13.7, rnd * 29.3, rnd * 53.1)) - 0.5) * 0.50;
      float star = step(0.982, rnd) * exp(-dot(fr - jit, fr - jit) * 52.0) * smoothstep(0.16, 0.48, d.y) * (0.48 + 0.52 * sin(uTime * 1.5 + rnd * 85.0));
      col += uMoonCol * star * uStarAmt * (0.65 + 0.35 * uClimax);
    }
    gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
  }`;
const ICE_VERT = `varying vec3 vPos, vWorldPos; varying float vCamDist;
  void main() { vPos = position; vec4 wp = modelMatrix * vec4(position, 1.0); vWorldPos = wp.xyz; vec4 mv = viewMatrix * wp; vCamDist = length(mv.xyz) / max(0.001, length(modelMatrix[0].xyz)); gl_Position = projectionMatrix * mv; }`;
const ICE_FRAG = `
  uniform sampler2D uPano; uniform float uHasPano, uTime, uClimax;
  uniform vec3 uIceDeep, uIceMid, uCrackCol, uMoonCol, uShoreSnow, uTop, uHor, uMoonDir;
  varying vec3 vPos, vWorldPos; varying float vCamDist;
  ${GLSL_COMMON}
  ${GLSL_LAKE_H}
  void main() {
    vec2 p = vPos.xz; float rad = length(p);
    vec3 vRay = normalize(vWorldPos - cameraPosition), V = -vRay, M = normalize(uMoonDir);
    // 三层有机域扭曲深浅视差冰裂纹（贝加尔湖蓝冰自然冰裂）
    vec2 warp = vec2(sin(p.y * 0.9 + cos(p.x * 0.6)), cos(p.x * 0.85 - sin(p.y * 0.55))) * 0.36;
    vec2 pw = p + warp;
    vec2 par1 = pw * 0.36 - vRay.xz * (0.14 / max(0.18, abs(vRay.y)));
    vec2 par2 = pw * 0.68 - vRay.xz * (0.30 / max(0.18, abs(vRay.y)));
    float cSurf = 1.0 - smoothstep(0.003, 0.015, iceCrackDist(pw * 0.42));
    float cMid  = 1.0 - smoothstep(0.005, 0.022, iceCrackDist(par1 + vec2(4.7, -2.3)));
    float cDeep = 1.0 - smoothstep(0.007, 0.032, iceCrackDist(par2 + vec2(-3.1, 6.4)));
    float frostPatch = smoothstep(0.32, 0.78, 0.5 + 0.5 * sin(p.x * 0.55 + sin(p.y * 0.42) * 1.6) * cos(p.y * 0.48 - p.x * 0.22));
    // 冰面微凹凸法线（冰裂边缘 + 霜斑微粗糙）
    float microX = sin(p.x * 5.2 + p.y * 3.1) * 0.014 + (cSurf - cMid) * 0.065;
    float microZ = cos(p.y * 4.8 - p.x * 2.9) * 0.014 + (cSurf - cDeep) * 0.055;
    vec3 N = normalize(vec3(-microX, 1.0, -microZ));
    vec3 ref = reflect(vRay, N); ref.y = abs(ref.y) + 0.015;
    float fres = 0.08 + 0.84 * pow(1.0 - sat(dot(V, N)), 3.6);
    vec3 reflSky = mix(mix(uHor, uTop, sat(ref.y * 1.45)), texture2D(uPano, panoUV(ref)).rgb, uHasPano * 0.90);
    // 指向偏轴孤月的碎银月光波道（Moonlight Specular Path）
    float mAlign = sat(dot(normalize(ref), M));
    float silverPath = (0.28 * pow(mAlign, 22.0) + 1.35 * pow(mAlign, 140.0) + 0.85 * pow(mAlign, 420.0)) * (0.45 + 0.55 * fres);
    float shimmer = 0.78 + 0.22 * sin(p.x * 7.5 + p.y * 4.2 + uTime * 1.15);
    vec3 iceBody = mix(uIceDeep, uIceMid, 0.28 + 0.45 * frostPatch + 0.32 * cDeep);
    iceBody += uCrackCol * (cSurf * (0.36 + 0.28 * silverPath) + cMid * 0.22 + cDeep * 0.14);
    vec3 iceCol = mix(iceBody, reflSky, clamp(fres * (0.86 - 0.34 * frostPatch), 0.12, 0.88));
    iceCol += uMoonCol * silverPath * shimmer * (0.78 + 0.24 * uClimax);
    // 外围覆雪冰岸过渡
    float shoreMask = smoothstep(11.2, 16.5, rad);
    vec3 shoreCol = mix(uIceMid * 0.85, uShoreSnow, 0.55 + 0.35 * sat(dot(N, M)));
    vec3 col = mix(iceCol, shoreCol, shoreMask);
    vec3 horizonTarget = mix(uHor, texture2D(uPano, panoUV(vRay)).rgb, uHasPano);
    float rimMelt = clamp(smoothstep(16.0, 36.5, rad) + (1.0 - exp(-0.00040 * vCamDist * vCamDist)) * 0.42, 0.0, 1.0);
    gl_FragColor = vec4(clamp(mix(softShoulder(col), horizonTarget, rimMelt), 0.0, 1.0), 1.0);
  }`;
const FROST_VERT = `
  attribute float aSeed, aSize, aKind; uniform float uTime, uClimax; uniform vec3 uMoonDir;
  varying float vAlpha, vSpark, vKind, vCamDist;
  void main() {
    vKind = aKind; vec3 p = position;
    vec4 mv = modelViewMatrix * vec4(p, 1.0); float ws = max(0.001, length(modelMatrix[0].xyz));
    vCamDist = length(mv.xyz) / ws;
    vec3 vDir = normalize(-mv.xyz);
    vec3 facet = normalize(vec3(sin(aSeed * 41.3) * 0.45, 0.86, cos(aSeed * 29.7) * 0.45));
    float spec = pow(max(0.0, dot(vDir, facet)), 16.0) * pow(0.5 + 0.5 * sin(uTime * 1.9 + aSeed * 71.0), 3.0);
    vSpark = (aKind > 0.5) ? clamp(0.28 + spec * 2.4, 0.0, 1.0) : (spec * 0.55);
    float rad = length(p.xz);
    vAlpha = smoothstep(1.1, 2.5, vCamDist) * (1.0 - smoothstep(17.5, 32.0, rad)) * (0.34 + 0.54 * vSpark + 0.14 * uClimax);
    gl_PointSize = clamp(aSize * ws * (330.0 / max(1.5, -mv.z)) * (1.0 + vSpark * 0.4), 1.5, (aKind > 0.5) ? 11.5 : 6.0);
    gl_Position = projectionMatrix * mv;
  }`;
const FROST_FRAG = `
  uniform vec3 uCrackCol, uMoonCol, uFog; varying float vAlpha, vSpark, vKind, vCamDist;
  void main() {
    vec2 uv = (gl_PointCoord - 0.5) * 2.0; float r2 = dot(uv, uv); if (r2 > 1.0) discard;
    float r = sqrt(r2), fogF = clamp(1.0 - exp(-0.00046 * vCamDist * vCamDist), 0.0, 1.0);
    if (vKind > 0.5) {
      float star = exp(-r2 * 14.0) + exp(-abs(uv.y) * 16.0) * exp(-abs(uv.x) * 2.4) + exp(-abs(uv.x) * 16.0) * exp(-abs(uv.y) * 2.4);
      gl_FragColor = vec4(mix(uMoonCol, uFog, fogF * 0.35), clamp(star * (1.0 - r2) * vAlpha, 0.0, 0.94));
      return;
    }
    float ang = atan(uv.y, uv.x);
    float hex = (0.55 + 0.45 * pow(abs(cos(ang * 3.0)), 6.0)) * exp(-r2 * 3.8);
    gl_FragColor = vec4(mix(mix(uCrackCol, uMoonCol, vSpark), uFog, fogF * 0.65), clamp(hex * (1.0 - r2) * vAlpha, 0.0, 0.82));
  }`;
const DUST_VERT = `
  attribute float aSeed, aSize, aLayer; uniform float uTime, uClimax;
  varying float vAlpha, vLayer, vCamDist;
  ${GLSL_LAKE_H}
  void main() {
    vLayer = aLayer; vec3 p = position;
    if (aLayer > 0.5) {
      // 贴冰薄霜寒雾极缓流转
      p.x = mod(p.x + uTime * (0.28 + 0.20 * fract(aSeed * 11.3)) + 22.0, 44.0) - 22.0;
      p.z = mod(p.z + sin(uTime * 0.35 + aSeed * 17.0) * 0.45 + 12.0, 42.0) - 12.0;
      p.y = lakeH(p.xz) + 0.08 + 0.32 * fract(aSeed * 19.7);
      vAlpha = (0.22 + 0.14 * sin(uTime * 0.9 + aSeed * 21.0)) * (0.85 + 0.25 * uClimax);
    } else {
      // 极夜静悬钻石冰尘（几乎凝滞，万籁俱寂）
      p.x += sin(uTime * 0.42 + aSeed * 31.0) * 0.38;
      p.z += cos(uTime * 0.36 + aSeed * 23.0) * 0.34;
      p.y = mod(p.y - uTime * (0.06 + 0.05 * fract(aSeed * 7.3)), 11.0) + 0.25;
      float twinkle = pow(0.5 + 0.5 * sin(uTime * 2.2 + aSeed * 61.0), 3.0);
      vAlpha = smoothstep(0.2, 1.0, p.y) * (1.0 - smoothstep(9.5, 11.2, p.y)) * (0.26 + 0.68 * twinkle) * (0.82 + 0.28 * uClimax);
    }
    vec4 mv = modelViewMatrix * vec4(p, 1.0); float ws = max(0.001, length(modelMatrix[0].xyz));
    vCamDist = length(mv.xyz) / ws;
    vAlpha *= smoothstep(1.8, 3.6, vCamDist) * (1.0 - smoothstep(24.0, 40.0, vCamDist));
    gl_PointSize = clamp(aSize * ws * (340.0 / max(1.8, -mv.z)), 1.6, (aLayer > 0.5) ? 16.0 : 8.0);
    gl_Position = projectionMatrix * mv;
  }`;
const DUST_FRAG = `
  uniform vec3 uMoonCol, uCrackCol, uFog; varying float vAlpha, vLayer, vCamDist;
  void main() {
    vec2 uv = (gl_PointCoord - 0.5) * 2.0; float r2 = dot(uv, uv); if (r2 > 1.0) discard;
    float fogF = clamp(1.0 - exp(-0.00042 * vCamDist * vCamDist), 0.0, 1.0);
    if (vLayer > 0.5) {
      float mist = exp(-r2 * 2.2) * (1.0 - r2);
      gl_FragColor = vec4(mix(uCrackCol * 0.72, uFog, 0.55), clamp(mist * vAlpha * 0.52, 0.0, 0.45));
      return;
    }
    float spark = exp(-r2 * 10.0) * (1.0 - r2);
    gl_FragColor = vec4(mix(uMoonCol, uFog, fogF * 0.35), clamp(spark * vAlpha, 0.0, 0.92));
  }`;

const _hasTheme = (k) => typeof k === 'string' && Object.prototype.hasOwnProperty.call(THEMES, k);
export function createStage(kit, opts = {}) {
  const { THREE } = kit, rng = kit.rng(opts.seed ?? 2026);
  let themeKey = _hasTheme(opts.theme) ? opts.theme : STAGE_META.default_theme, disposed = false;
  const pal = THEMES[themeKey], group = new THREE.Group(); group.name = 'WinterMoonlitIceLakeWilderness';
  const fallbackTex = new THREE.DataTexture(new Uint8Array([28, 46, 72, 255]), 1, 1, THREE.RGBAFormat); fallbackTex.needsUpdate = true;
  const ownedTextures = new Set([fallbackTex]), panoTextures = {}, panoReady = {};
  const ensurePanoTex = (k) => {
    if (panoTextures[k]) return panoTextures[k];
    if (_PRELOADED_IMGS[k]) {
      const tx = new THREE.Texture(_PRELOADED_IMGS[k]); tx.wrapS = THREE.RepeatWrapping; tx.wrapT = THREE.ClampToEdgeWrapping;
      tx.minFilter = THREE.LinearFilter; tx.magFilter = THREE.LinearFilter; tx.needsUpdate = true; ownedTextures.add(tx); panoTextures[k] = tx; panoReady[k] = 1.0; return tx;
    }
    panoTextures[k] = fallbackTex; panoReady[k] = 0.0;
    if (typeof Image !== 'undefined') {
      const u = _resolvePanoUrl(k);
      if (u) {
        const im = new Image(); im.crossOrigin = 'anonymous';
        im.onload = () => {
          if (disposed) return;
          const tx = new THREE.Texture(im); tx.wrapS = THREE.RepeatWrapping; tx.wrapT = THREE.ClampToEdgeWrapping;
          tx.minFilter = THREE.LinearFilter; tx.magFilter = THREE.LinearFilter; tx.needsUpdate = true;
          ownedTextures.add(tx); panoTextures[k] = tx; panoReady[k] = 1.0;
          if (themeKey === k) { skyUni.uPano.value = tx; skyUni.uHasPano.value = 1.0; iceUni.uPano.value = tx; iceUni.uHasPano.value = 1.0; }
        };
        im.onerror = () => {}; im.src = u;
      }
    }
    return panoTextures[k];
  };
  for (const k of PANO_KEYS) ensurePanoTex(k);
  const initTex = panoTextures[themeKey], initHas = panoReady[themeKey] || 0.0;
  const skyUni = {
    uPano: { value: initTex }, uHasPano: { value: initHas }, uTime: { value: 0 }, uClimax: { value: 0 }, uStarAmt: { value: pal.starAmt },
    uTop: { value: new THREE.Color(pal.skyTop) }, uHor: { value: new THREE.Color(pal.skyHor) },
    uMoonCol: { value: new THREE.Color(pal.moonCol) }, uMoonDir: { value: new THREE.Vector3().fromArray(pal.moonDir) }
  };
  group.add(new THREE.Mesh(new THREE.SphereGeometry(48.5, 56, 32), new THREE.ShaderMaterial({ uniforms: skyUni, vertexShader: SKY_VERT, fragmentShader: SKY_FRAG, side: THREE.BackSide, depthWrite: false })));
  const iceUni = {
    uPano: { value: initTex }, uHasPano: { value: initHas }, uTime: { value: 0 }, uClimax: { value: 0 },
    uIceDeep: { value: new THREE.Color(pal.iceDeep) }, uIceMid: { value: new THREE.Color(pal.iceMid) },
    uCrackCol: { value: new THREE.Color(pal.crackCol) }, uMoonCol: { value: new THREE.Color(pal.moonCol) },
    uShoreSnow: { value: new THREE.Color(pal.shoreSnow) }, uTop: { value: new THREE.Color(pal.skyTop) },
    uHor: { value: new THREE.Color(pal.skyHor) }, uMoonDir: { value: new THREE.Vector3().fromArray(pal.moonDir) }
  };
  const terGeo = new THREE.PlaneGeometry(80.0, 80.0, 180, 180); terGeo.rotateX(-Math.PI * 0.5);
  const tPos = terGeo.attributes.position;
  for (let i = 0; i < tPos.count; i++) tPos.setY(i, lakeHeightJS(tPos.getX(i), tPos.getZ(i)));
  terGeo.computeVertexNormals();
  const lakeMesh = new THREE.Mesh(terGeo, new THREE.ShaderMaterial({ uniforms: iceUni, vertexShader: ICE_VERT, fragmentShader: ICE_FRAG }));
  lakeMesh.name = 'ObsidianMirrorIceLakeTerrain'; group.add(lakeMesh);

  const ROSETTE_N = 32000, GLINT_N = 6000, TOT_FROST = ROSETTE_N + GLINT_N;
  const fPos = new Float32Array(TOT_FROST * 3), fSeed = new Float32Array(TOT_FROST), fSize = new Float32Array(TOT_FROST), fKind = new Float32Array(TOT_FROST);
  for (let i = 0; i < TOT_FROST; i++) {
    const isGlint = i >= ROSETTE_N;
    const rad = 1.6 + Math.pow(rng(), 1.18) * 30.0, rawA = rng.range(-Math.PI, Math.PI), ang = rawA - 0.36 * Math.sin(rawA);
    const gx = Math.sin(ang) * rad, gz = Math.cos(ang) * rad;
    fPos[i * 3] = gx; fPos[i * 3 + 1] = lakeHeightJS(gx, gz) + (isGlint ? 0.022 : 0.012); fPos[i * 3 + 2] = gz;
    fSeed[i] = rng(); fSize[i] = isGlint ? rng.range(0.042, 0.088) : rng.range(0.024, 0.058); fKind[i] = isGlint ? 1.0 : 0.0;
  }
  const frostGeo = new THREE.BufferGeometry();
  frostGeo.setAttribute('position', new THREE.BufferAttribute(fPos, 3)); frostGeo.setAttribute('aSeed', new THREE.BufferAttribute(fSeed, 1));
  frostGeo.setAttribute('aSize', new THREE.BufferAttribute(fSize, 1)); frostGeo.setAttribute('aKind', new THREE.BufferAttribute(fKind, 1));
  const frostUni = { uTime: { value: 0 }, uClimax: { value: 0 }, uMoonDir: { value: new THREE.Vector3().fromArray(pal.moonDir) },
    uCrackCol: { value: new THREE.Color(pal.crackCol) }, uMoonCol: { value: new THREE.Color(pal.moonCol) }, uFog: { value: new THREE.Color(pal.fog) } };
  const frostPoints = new THREE.Points(frostGeo, new THREE.ShaderMaterial({ uniforms: frostUni, vertexShader: FROST_VERT, fragmentShader: FROST_FRAG, transparent: true, depthWrite: false }));
  frostPoints.name = 'IceSurfaceFrostRosettes'; group.add(frostPoints);

  const DIAMOND_N = 7600, MIST_N = 2400, TOT_DUST = DIAMOND_N + MIST_N;
  const dPos = new Float32Array(TOT_DUST * 3), dSeed = new Float32Array(TOT_DUST), dSize = new Float32Array(TOT_DUST), dLayer = new Float32Array(TOT_DUST);
  for (let k = 0; k < TOT_DUST; k++) {
    const isMist = k >= DIAMOND_N, dx = rng.range(-22.0, 22.0), dz = rng.range(-10.0, 32.0);
    dPos[k * 3] = dx; dPos[k * 3 + 1] = isMist ? (lakeHeightJS(dx, dz) + 0.14) : rng.range(0.25, 11.2); dPos[k * 3 + 2] = dz;
    dSeed[k] = rng(); dSize[k] = isMist ? rng.range(0.18, 0.36) : rng.range(0.045, 0.095); dLayer[k] = isMist ? 1.0 : 0.0;
  }
  const dustGeo = new THREE.BufferGeometry();
  dustGeo.setAttribute('position', new THREE.BufferAttribute(dPos, 3)); dustGeo.setAttribute('aSeed', new THREE.BufferAttribute(dSeed, 1));
  dustGeo.setAttribute('aSize', new THREE.BufferAttribute(dSize, 1)); dustGeo.setAttribute('aLayer', new THREE.BufferAttribute(dLayer, 1));
  const dustUni = { uTime: { value: 0 }, uClimax: { value: 0 }, uMoonCol: { value: new THREE.Color(pal.moonCol) }, uCrackCol: { value: new THREE.Color(pal.crackCol) }, uFog: { value: new THREE.Color(pal.fog) } };
  const dustPoints = new THREE.Points(dustGeo, new THREE.ShaderMaterial({ uniforms: dustUni, vertexShader: DUST_VERT, fragmentShader: DUST_FRAG, transparent: true, depthWrite: false }));
  dustPoints.name = 'MoonlitDiamondDustAndMist'; group.add(dustPoints);

  function update(bus = {}) {
    const t = Number.isFinite(Number(bus.time)) ? Number(bus.time) : 0;
    const climax = Number.isFinite(Number(bus.climax)) ? Math.max(0, Math.min(2, Number(bus.climax))) : 0;
    for (const uObj of [skyUni, iceUni, frostUni, dustUni]) { uObj.uTime.value = t; uObj.uClimax.value = climax; }
  }
  function setTheme(nextKey) {
    if (!_hasTheme(nextKey)) return false;
    themeKey = nextKey; const np = THEMES[themeKey], tx = ensurePanoTex(themeKey), has = panoReady[themeKey] || 0.0;
    skyUni.uPano.value = tx; skyUni.uHasPano.value = has; skyUni.uStarAmt.value = np.starAmt;
    skyUni.uTop.value.setHex(np.skyTop); skyUni.uHor.value.setHex(np.skyHor); skyUni.uMoonCol.value.setHex(np.moonCol); skyUni.uMoonDir.value.fromArray(np.moonDir);
    iceUni.uPano.value = tx; iceUni.uHasPano.value = has; iceUni.uIceDeep.value.setHex(np.iceDeep); iceUni.uIceMid.value.setHex(np.iceMid);
    iceUni.uCrackCol.value.setHex(np.crackCol); iceUni.uMoonCol.value.setHex(np.moonCol); iceUni.uShoreSnow.value.setHex(np.shoreSnow);
    iceUni.uTop.value.setHex(np.skyTop); iceUni.uHor.value.setHex(np.skyHor); iceUni.uMoonDir.value.fromArray(np.moonDir);
    frostUni.uMoonDir.value.fromArray(np.moonDir); frostUni.uCrackCol.value.setHex(np.crackCol); frostUni.uMoonCol.value.setHex(np.moonCol); frostUni.uFog.value.setHex(np.fog);
    dustUni.uMoonCol.value.setHex(np.moonCol); dustUni.uCrackCol.value.setHex(np.crackCol); dustUni.uFog.value.setHex(np.fog);
    return true;
  }
  update({});
  return { group, update, setTheme, dispose: () => { disposed = true; for (const tx of ownedTextures) tx.dispose(); ownedTextures.clear(); } };
}
