/**
 * data/stages/js_stages/winter_rime_snow_gorge.mjs
 * 凛冬雾凇雪峡 · 千树雾凇、软雪山谷与钟摆变速鹅毛大雪（WINTER · RIME SNOW GORGE · StageHost SDK v1.2 · 纯自然零建筑）
 * 无满月抢戏，专注表现冬之“雪”的体量与空气阻力呼吸感：定制 360° 雾凇松林峡谷环景 + Oren-Nayar 新雪绒面地形 +
 * 48,000 颗新雪微晶/雾凇晶簇/阵风雪脊烟羽 + 12,000 颗钟摆变速六棱鹅毛飞雪，零建筑构件。
 */
export const STAGE_META = {
  id: 'winter_rime_snow_gorge',
  title: '凛冬雾凇雪峡 · 千树雾凇与变速鹅毛大雪 (WINTER · RIME SNOW GORGE)',
  engine: 'vmd_stage_module_v1',
  topology: 'arena_360',
  deck_radius_m: 4.6,
  safe_camera_yaw_deg: [-180, 180],
  recommended_camera_dist_m: [3.6, 9.4],
  default_theme: 'silver_rime_mist',
  pmrem_preset: 'lotus'
};
const THEMES = {
  silver_rime_mist: {
    skyTop: 0x6b87a3, skyHor: 0xa3b8cc, snowLit: 0xdce6f2, snowShade: 0x7991ad, snowSss: 0xaac8e4,
    glint: 0xf4f9ff, gullyDeep: 0x44607d, gullyRim: 0xb6d0e6, fog: 0x9ab0c4, sunDir: [0.26, 0.36, 0.90]
  },
  twilight_heavy_snow: {
    skyTop: 0x1a3056, skyHor: 0x47668a, snowLit: 0xb2cae2, snowShade: 0x3c587c, snowSss: 0x64a8d2,
    glint: 0xe6f4ff, gullyDeep: 0x182e4c, gullyRim: 0x76aed8, fog: 0x405d80, sunDir: [0.18, 0.34, 0.92]
  },
  amber_first_clear: {
    skyTop: 0x485684, skyHor: 0xad98a4, snowLit: 0xebd6da, snowShade: 0x5c6486, snowSss: 0xebaba2,
    glint: 0xfff6ee, gullyDeep: 0x32385a, gullyRim: 0xe6b4b0, fog: 0x988896, sunDir: [-0.28, 0.24, 0.93]
  }
};
const PANO_KEYS = ['silver_rime_mist', 'twilight_heavy_snow', 'amber_first_clear'], _PRELOADED_IMGS = {};
function _resolvePanoUrl(key) {
  const custom = typeof globalThis !== 'undefined' && globalThis.__WINTER_SNOW_PANO_URLS;
  if (custom && custom[key]) return custom[key];
  try { return new URL('./textures/winter_snow_pano_' + key + '.jpg', import.meta.url).href; } catch (_) { return ''; }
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

function gullyCenterJS(z) { return 1.45 * Math.sin(z * 0.14 - 0.5) - 0.45; }
function gorgeHeightJS(x, z) {
  const r = Math.hypot(x, z);
  if (r <= 3.18) return 0.0;
  const t = Math.min(1.0, Math.max(0.0, (r - 3.18) / 3.4)), mask = t * t * (3.0 - 2.0 * t);
  const wx = x + 2.0 * Math.sin(z * 0.10 + 0.35), wz = z + 2.0 * Math.cos(x * 0.09 - 0.25);
  const drift = Math.sin(wx * 0.19 + wz * 0.14) * 0.56 + Math.cos(wx * 0.14 - wz * 0.21) * 0.44;
  const s1 = Math.sin(wx * 0.27 - wz * 0.18 + 0.5);
  const ridge = Math.pow(Math.max(0.0, 1.06 - Math.sqrt(s1 * s1 + 0.036)), 1.85) * 0.62;
  const gx = gullyCenterJS(z);
  const gully = z > 4.4 ? Math.exp(-Math.pow((x - gx) * 0.30, 2.0)) * Math.min(1.0, (z - 4.4) * 0.24) : 0.0;
  const gorgeWall = Math.pow(Math.max(0.0, r - 8.2) * 0.052, 1.36) * (1.0 - 0.72 * gully);
  return Math.max(-0.26, ((0.22 + drift + ridge) * (1.0 - 0.85 * gully) - 0.22 * gully + gorgeWall) * mask);
}

const GLSL_COMMON = `
  vec2 panoUV(vec3 d) { vec3 n = normalize(d); return vec2(fract(-atan(n.x, n.z) * 0.159154943 + 0.5), clamp((n.y + 0.065) / 0.495, 0.004, 0.996)); }
  vec3 softShoulder(vec3 x) { return x / (vec3(1.0) + 0.24 * x); }
  float h21(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }`;
const GLSL_GORGE_H = `
  float gullyX(float z) { return 1.45 * sin(z * 0.14 - 0.5) - 0.45; }
  float gorgeH(vec2 p) {
    float r = length(p); if (r <= 3.18) return 0.0;
    float t = clamp((r - 3.18) / 3.4, 0.0, 1.0), mask = t * t * (3.0 - 2.0 * t);
    float wx = p.x + 2.0 * sin(p.y * 0.10 + 0.35), wz = p.y + 2.0 * cos(p.x * 0.09 - 0.25);
    float drift = sin(wx * 0.19 + wz * 0.14) * 0.56 + cos(wx * 0.14 - wz * 0.21) * 0.44;
    float s1 = sin(wx * 0.27 - wz * 0.18 + 0.5);
    float ridge = pow(max(0.0, 1.06 - sqrt(s1 * s1 + 0.036)), 1.85) * 0.62;
    float val = p.y > 4.4 ? exp(-pow((p.x - gullyX(p.y)) * 0.30, 2.0)) * min(1.0, (p.y - 4.4) * 0.24) : 0.0;
    float wall = pow(max(0.0, r - 8.2) * 0.052, 1.36) * (1.0 - 0.72 * val);
    return max(-0.26, ((0.22 + drift + ridge) * (1.0 - 0.85 * val) - 0.22 * val + wall) * mask);
  }`;
const SKY_VERT = `varying vec3 vDir; void main() { vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;
const SKY_FRAG = `
  uniform sampler2D uPano; uniform float uHasPano, uTime, uClimax; uniform vec3 uTop, uHor, uLit; varying vec3 vDir;
  ${GLSL_COMMON}
  void main() {
    vec3 d = normalize(vDir);
    vec3 fallbackSky = mix(uHor, uTop, smoothstep(-0.04, 0.54, d.y));
    vec3 panoCol = texture2D(uPano, panoUV(d)).rgb;
    panoCol = mix(panoCol, uTop, smoothstep(0.36, 0.50, d.y));
    panoCol = mix(uHor, panoCol, smoothstep(-0.10, -0.02, d.y));
    vec3 col = mix(fallbackSky, panoCol, uHasPano) * (1.0 + 0.04 * uClimax * smoothstep(0.05, 0.38, d.y));
    gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
  }`;
const TERRAIN_VERT = `varying vec3 vPos, vWorldPos; varying float vCamDist;
  void main() { vPos = position; vec4 wp = modelMatrix * vec4(position, 1.0); vWorldPos = wp.xyz; vec4 mv = viewMatrix * wp; vCamDist = length(mv.xyz) / max(0.001, length(modelMatrix[0].xyz)); gl_Position = projectionMatrix * mv; }`;
const TERRAIN_FRAG = `
  uniform sampler2D uPano; uniform float uHasPano, uTime, uClimax;
  uniform vec3 uLit, uShade, uSss, uGlint, uGullyDeep, uGullyRim, uFog, uHor, uSunDir;
  varying vec3 vPos, vWorldPos; varying float vCamDist;
  ${GLSL_COMMON}
  ${GLSL_GORGE_H}
  void main() {
    vec2 p = vPos.xz; float h0 = gorgeH(p), eps = 0.09, rad = length(p);
    float windStreak = sin(p.x * 3.1 - p.y * 4.8 + sin(p.x * 1.4 + p.y * 0.8) * 1.7) * 0.009 + sin(p.x * 9.0 - p.y * 12.5) * 0.003;
    float hx = (gorgeH(p + vec2(eps, 0.0)) - h0) / eps + windStreak, hz = (gorgeH(p + vec2(0.0, eps)) - h0) / eps - windStreak * 0.7;
    vec3 N = normalize(vec3(-hx, 1.0, -hz)), L = normalize(uSunDir), V = normalize(cameraPosition - vWorldPos);
    float occ = 0.0;
    for (int i = 1; i <= 7; i++) { float dist = float(i) * 0.90; float sh = gorgeH(p + L.xz * dist) - (h0 + L.y * dist * 0.70); occ += clamp(sh / (0.42 + dist * 0.26), 0.0, 1.0) * 0.21; }
    float sunVis = 1.0 - clamp(occ, 0.0, 1.0) * 0.74;
    // Oren-Nayar 新雪绒面漫反射近似，防止高光死白
    float ndl = max(0.0, dot(N, L)), ndv = max(0.0, dot(N, V));
    float oren = ndl * (0.72 + 0.28 * (1.0 - 0.5 * ndv)) * sunVis;
    float sss = pow(clamp(1.0 - N.y, 0.0, 1.0), 1.3) * sunVis * 0.52;
    vec3 snowCol = mix(uShade, uLit, clamp(0.28 + 0.72 * oren, 0.0, 1.0)) + uSss * sss * 0.26;
    float gx = gullyX(p.y), dG = abs(p.x - gx);
    float gMask = p.y > 6.6 ? smoothstep(1.22, 0.62, dG) * smoothstep(6.6, 9.4, p.y) : 0.0;
    vec3 gullyCol = mix(uGullyDeep, uGullyRim, 0.28 + 0.48 * smoothstep(0.55, 1.24, dG));
    vec3 col = mix(snowCol, gullyCol, gMask * 0.80);
    vec2 gp = p * 30.0, gc = floor(gp), gf = fract(gp) - 0.5; float gr = h21(gc);
    float gDot = exp(-dot(gf, gf) * 42.0);
    col += uGlint * step(0.94, gr) * gDot * sunVis * (1.0 - gMask) * pow(0.5 + 0.5 * sin(uTime * 2.4 + gr * 91.0), 5.0) * (0.72 + 0.35 * uClimax);
    vec3 vRay = normalize(vWorldPos - cameraPosition);
    vec3 horizonTarget = mix(uHor, texture2D(uPano, panoUV(vRay)).rgb, uHasPano);
    float rimMelt = smoothstep(15.2, 36.0, rad);
    col = mix(softShoulder(col), horizonTarget, clamp(rimMelt + (1.0 - exp(-0.00045 * vCamDist * vCamDist)) * 0.44, 0.0, 1.0));
    gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
  }`;
const RIME_VERT = `
  attribute float aSeed, aSize, aKind, aSun; uniform float uTime, uClimax, uWind;
  varying float vAlpha, vSpark, vKind, vSun, vCamDist, vPlume;
  ${GLSL_GORGE_H}
  void main() {
    vKind = aKind; vSun = aSun; vPlume = 0.0; vec3 p = position;
    if (aKind > 1.5 && aKind < 2.5) {
      // 阵风呼吸脉冲驱动雪脊吹雪烟羽
      float gustBurst = 0.45 + 0.55 * pow(0.5 + 0.5 * sin(uTime * 0.78 - p.x * 0.09 + aSeed * 3.14), 2.2);
      float spd = (0.85 + 1.55 * uWind * gustBurst) * (0.65 + 0.60 * fract(aSeed * 17.3));
      p.x = mod(p.x + uTime * spd + 25.0, 50.0) - 25.0;
      p.z = mod(p.z + uTime * spd * 0.24 + sin(uTime * 0.55 + aSeed * 11.0) * 0.55 + 12.0, 46.0) - 12.0;
      float hHere = gorgeH(p.xz), hDown = gorgeH(p.xz + vec2(0.95, 0.22));
      float crestLift = clamp((hHere - hDown) * 2.85, 0.0, 1.0) * gustBurst;
      vPlume = crestLift;
      float plumeLift = crestLift * pow(fract(aSeed * 29.1 + uTime * 0.42), 0.80) * (0.38 + 0.65 * uWind);
      p.y = hHere + 0.015 + plumeLift;
    }
    float vRad = length(p.xz);
    vec4 mv = modelViewMatrix * vec4(p, 1.0); float ws = max(0.001, length(modelMatrix[0].xyz));
    vCamDist = length(mv.xyz) / ws;
    vSpark = (aKind > 2.5) ? clamp(0.32 + 0.68 * pow(0.5 + 0.5 * sin(uTime * 2.2 + aSeed * 67.0), 3.0), 0.0, 1.0) * aSun : 0.0;
    float baseA = (aKind > 2.5) ? (0.48 + 0.50 * vSpark) : (0.56 + 0.30 * fract(aSeed * 9.7));
    vAlpha = smoothstep(0.95, 2.3, vCamDist) * (1.0 - smoothstep(18.0, 33.0, vRad)) * clamp(baseA, 0.18, 1.0);
    gl_PointSize = clamp(aSize * (1.0 + vPlume * 1.3) * ws * (340.0 / max(1.5, -mv.z)), 1.6, (aKind > 2.5) ? 13.0 : (5.5 + vPlume * 5.5));
    gl_Position = projectionMatrix * mv;
  }`;
const RIME_FRAG = `
  uniform vec3 uLit, uShade, uGlint, uFog; varying float vAlpha, vSpark, vKind, vSun, vCamDist, vPlume;
  void main() {
    vec2 uv = (gl_PointCoord - 0.5) * 2.0; float r2 = dot(uv, uv); if (r2 > 1.0) discard;
    float r = sqrt(r2), fogF = clamp(1.0 - exp(-0.00050 * vCamDist * vCamDist), 0.0, 1.0);
    if (vKind > 2.5) {
      float ang = atan(uv.y, uv.x);
      float rimeStar = pow(abs(cos(ang * 3.0)), 10.0) * exp(-r * 1.45) + exp(-r2 * 10.0) * 0.72;
      gl_FragColor = vec4(mix(uGlint, uFog, fogF * 0.38), clamp(rimeStar * (1.0 - r2) * vAlpha, 0.0, 0.94));
      return;
    }
    float grain = exp(-r2 * (3.6 - vPlume * 1.4)) * (1.0 - r2) * (1.0 - r2);
    vec3 base = mix(uShade * 1.04, uLit * 1.02, clamp(0.40 + 0.58 * vSun + vPlume * 0.36, 0.0, 1.0));
    gl_FragColor = vec4(mix(base, uFog, fogF * 0.74), clamp(grain * vAlpha * (1.0 - fogF * 0.45), 0.0, 0.88));
  }`;
const FEATHER_VERT = `
  attribute float aSeed, aSize, aLayer; uniform float uTime, uClimax, uWind;
  varying float vAlpha, vLayer, vRot, vCamDist;
  ${GLSL_GORGE_H}
  void main() {
    vLayer = aLayer; vec3 p = position;
    if (aLayer > 1.5) {
      float drift = uTime * (1.65 + 1.45 * uWind) * (0.7 + 0.6 * fract(aSeed * 11.3));
      p.x = mod(p.x + drift + 24.0, 48.0) - 24.0;
      p.z = mod(p.z + sin(uTime * 0.7 + aSeed * 15.0) * 0.65 + 12.0, 44.0) - 12.0;
      p.y = gorgeH(p.xz) + 0.06 + 0.38 * fract(aSeed * 23.1) + sin(uTime * 2.2 + p.x * 0.5 + aSeed * 9.0) * 0.08;
      vAlpha = (0.36 + 0.22 * sin(uTime * 1.8 + aSeed * 23.0)) * (0.80 + 0.55 * uWind + 0.25 * uClimax);
    } else {
      // 钟摆变速鹅毛飞雪：水平摇摆极点伴随垂直减速微滞，打破屏保匀速下落
      float pendPh = uTime * (1.35 + 0.75 * fract(aSeed * 13.7)) + aSeed * 6.283;
      float fallBase = (aLayer < 0.5 ? 0.46 : 0.34) + 0.28 * fract(aSeed * 19.1);
      float yFlow = uTime * fallBase - 0.16 * sin(pendPh * 2.0);
      p.y = mod(p.y - yFlow, 15.0) - 0.3;
      float gust = uTime * (0.45 + 0.82 * uWind) * (0.6 + 0.5 * fract(aSeed * 7.7));
      p.x = mod(p.x + gust + sin(pendPh) * (0.58 + 0.32 * uWind) + 25.0, 50.0) - 25.0;
      p.z = mod(p.z + cos(pendPh * 0.84) * 0.46 + 15.0, 48.0) - 15.0;
      vAlpha = smoothstep(-0.25, 0.55, p.y) * (1.0 - smoothstep(12.8, 15.0, p.y)) * (0.78 + 0.22 * sin(uTime * 1.6 + aSeed * 29.0));
    }
    vRot = uTime * (aSeed - 0.5) * 1.6 + aSeed * 6.283;
    vec4 mv = modelViewMatrix * vec4(p, 1.0); float ws = max(0.001, length(modelMatrix[0].xyz));
    vCamDist = length(mv.xyz) / ws;
    vAlpha *= smoothstep(2.0, 3.8, vCamDist) * (1.0 - smoothstep(28.0, 44.0, vCamDist));
    gl_PointSize = clamp(aSize * ws * (360.0 / max(2.0, -mv.z)), 2.2, (aLayer < 0.5) ? 21.0 : 8.5);
    gl_Position = projectionMatrix * mv;
  }`;
const FEATHER_FRAG = `
  uniform vec3 uLit, uGlint, uFog; varying float vAlpha, vLayer, vRot, vCamDist;
  void main() {
    vec2 uv = (gl_PointCoord - 0.5) * 2.0; float r2 = dot(uv, uv); if (r2 > 1.0) discard;
    float r = sqrt(r2), a = 0.0;
    if (vLayer < 0.5) {
      float c = cos(vRot), s = sin(vRot); vec2 q = vec2(c * uv.x - s * uv.y, s * uv.x + c * uv.y); float ang = atan(q.y, q.x);
      float arms = pow(abs(cos(ang * 3.0)), 11.0) * exp(-r * 1.32), barbs = pow(abs(cos(ang * 6.0)), 7.0) * exp(-abs(r - 0.50) * 6.5) * 0.72;
      a = clamp((exp(-r2 * 9.5) * 0.86 + arms * 0.96 + barbs) * (1.0 - r2) * vAlpha, 0.0, 0.95);
    } else { a = clamp(exp(-r2 * 3.4) * (1.0 - r2) * vAlpha, 0.0, 0.86); }
    float fogF = clamp(1.0 - exp(-0.00042 * vCamDist * vCamDist), 0.0, 1.0);
    gl_FragColor = vec4(mix(mix(uLit, uGlint, 0.80), uFog, fogF * 0.35), a);
  }`;

const _hasTheme = (k) => typeof k === 'string' && Object.prototype.hasOwnProperty.call(THEMES, k);
export function createStage(kit, opts = {}) {
  const { THREE } = kit, rng = kit.rng(opts.seed ?? 2026);
  let themeKey = _hasTheme(opts.theme) ? opts.theme : STAGE_META.default_theme, disposed = false;
  const pal = THEMES[themeKey], group = new THREE.Group(); group.name = 'WinterRimeSnowGorgeWilderness';
  const fallbackTex = new THREE.DataTexture(new Uint8Array([163, 184, 204, 255]), 1, 1, THREE.RGBAFormat); fallbackTex.needsUpdate = true;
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
          if (themeKey === k) { skyUni.uPano.value = tx; skyUni.uHasPano.value = 1.0; terrainUni.uPano.value = tx; terrainUni.uHasPano.value = 1.0; }
        };
        im.onerror = () => {}; im.src = u;
      }
    }
    return panoTextures[k];
  };
  for (const k of PANO_KEYS) ensurePanoTex(k);
  const initTex = panoTextures[themeKey], initHas = panoReady[themeKey] || 0.0;
  const skyUni = { uPano: { value: initTex }, uHasPano: { value: initHas }, uTime: { value: 0 }, uClimax: { value: 0 },
    uTop: { value: new THREE.Color(pal.skyTop) }, uHor: { value: new THREE.Color(pal.skyHor) }, uLit: { value: new THREE.Color(pal.snowLit) } };
  group.add(new THREE.Mesh(new THREE.SphereGeometry(48.5, 56, 32), new THREE.ShaderMaterial({ uniforms: skyUni, vertexShader: SKY_VERT, fragmentShader: SKY_FRAG, side: THREE.BackSide, depthWrite: false })));
  const terrainUni = {
    uPano: { value: initTex }, uHasPano: { value: initHas }, uTime: { value: 0 }, uClimax: { value: 0 },
    uLit: { value: new THREE.Color(pal.snowLit) }, uShade: { value: new THREE.Color(pal.snowShade) }, uSss: { value: new THREE.Color(pal.snowSss) },
    uGlint: { value: new THREE.Color(pal.glint) }, uGullyDeep: { value: new THREE.Color(pal.gullyDeep) }, uGullyRim: { value: new THREE.Color(pal.gullyRim) },
    uFog: { value: new THREE.Color(pal.fog) }, uHor: { value: new THREE.Color(pal.skyHor) }, uSunDir: { value: new THREE.Vector3().fromArray(pal.sunDir) }
  };
  const terGeo = new THREE.PlaneGeometry(80.0, 80.0, 200, 200); terGeo.rotateX(-Math.PI * 0.5);
  const tPos = terGeo.attributes.position;
  for (let i = 0; i < tPos.count; i++) tPos.setY(i, gorgeHeightJS(tPos.getX(i), tPos.getZ(i)));
  terGeo.computeVertexNormals();
  const terrainMesh = new THREE.Mesh(terGeo, new THREE.ShaderMaterial({ uniforms: terrainUni, vertexShader: TERRAIN_VERT, fragmentShader: TERRAIN_FRAG }));
  terrainMesh.name = 'WinterRimeSnowGorgeTerrain'; group.add(terrainMesh);

  const MANTLE_P = 22000, PLUME_P = 20000, RIME_P = 6000, TOT_RIME = MANTLE_P + PLUME_P + RIME_P;
  const cPos = new Float32Array(TOT_RIME * 3), cSeed = new Float32Array(TOT_RIME), cSize = new Float32Array(TOT_RIME), cKind = new Float32Array(TOT_RIME), cSun = new Float32Array(TOT_RIME);
  const sDirN = new THREE.Vector3().fromArray(pal.sunDir).normalize();
  for (let i = 0; i < TOT_RIME; i++) {
    const isPlume = i >= MANTLE_P && i < MANTLE_P + PLUME_P, isRime = i >= MANTLE_P + PLUME_P;
    const minR = isRime ? 3.8 : 0.2;
    const rad = minR + Math.pow(rng(), 1.15) * (33.0 - minR), rawA = rng.range(-Math.PI, Math.PI), ang = rawA - 0.38 * Math.sin(rawA);
    const gx = Math.sin(ang) * rad, gz = Math.cos(ang) * rad, gy = gorgeHeightJS(gx, gz);
    const hs = gorgeHeightJS(gx + sDirN.x * 1.8, gz + sDirN.z * 1.8), sv = Math.max(0.18, Math.min(1.0, 1.0 - Math.max(0.0, hs - (gy + sDirN.y * 1.2)) * 1.15));
    cPos[i * 3] = gx; cPos[i * 3 + 1] = gy + (isRime ? rng.range(0.06, 0.42) : rng.range(0.008, 0.04)); cPos[i * 3 + 2] = gz;
    cSeed[i] = rng(); cSize[i] = isRime ? rng.range(0.055, 0.115) : rng.range(0.022, 0.052);
    cKind[i] = isRime ? 3.0 : (isPlume ? 2.0 : 0.0); cSun[i] = sv;
  }
  const rimeGeo = new THREE.BufferGeometry();
  rimeGeo.setAttribute('position', new THREE.BufferAttribute(cPos, 3)); rimeGeo.setAttribute('aSeed', new THREE.BufferAttribute(cSeed, 1));
  rimeGeo.setAttribute('aSize', new THREE.BufferAttribute(cSize, 1)); rimeGeo.setAttribute('aKind', new THREE.BufferAttribute(cKind, 1));
  rimeGeo.setAttribute('aSun', new THREE.BufferAttribute(cSun, 1));
  const rimeUni = { uTime: { value: 0 }, uClimax: { value: 0 }, uWind: { value: 0.58 },
    uLit: { value: new THREE.Color(pal.snowLit) }, uShade: { value: new THREE.Color(pal.snowShade) }, uGlint: { value: new THREE.Color(pal.glint) }, uFog: { value: new THREE.Color(pal.fog) } };
  const rimePoints = new THREE.Points(rimeGeo, new THREE.ShaderMaterial({ uniforms: rimeUni, vertexShader: RIME_VERT, fragmentShader: RIME_FRAG, transparent: true, depthWrite: false }));
  rimePoints.name = 'RimeFrostCrystalsAndSnowPlumes'; group.add(rimePoints);

  const HERO_N = 2600, MID_N = 6800, SPIN_N = 2600, TOT_FALL = HERO_N + MID_N + SPIN_N;
  const fPos = new Float32Array(TOT_FALL * 3), fSeed = new Float32Array(TOT_FALL), fSize = new Float32Array(TOT_FALL), fLayer = new Float32Array(TOT_FALL);
  for (let k = 0; k < TOT_FALL; k++) {
    const isSpin = k >= HERO_N + MID_N, isHero = k < HERO_N, fx = rng.range(-24.0, 24.0), fz = rng.range(-10.0, 34.0);
    fPos[k * 3] = fx; fPos[k * 3 + 1] = isSpin ? (gorgeHeightJS(fx, fz) + 0.14) : rng.range(0.0, 15.0); fPos[k * 3 + 2] = fz;
    fSeed[k] = rng(); fSize[k] = isSpin ? rng.range(0.052, 0.105) : (isHero ? rng.range(0.125, 0.240) : rng.range(0.055, 0.110));
    fLayer[k] = isSpin ? 2.0 : (isHero ? 0.0 : 1.0);
  }
  const fallGeo = new THREE.BufferGeometry();
  fallGeo.setAttribute('position', new THREE.BufferAttribute(fPos, 3)); fallGeo.setAttribute('aSeed', new THREE.BufferAttribute(fSeed, 1));
  fallGeo.setAttribute('aSize', new THREE.BufferAttribute(fSize, 1)); fallGeo.setAttribute('aLayer', new THREE.BufferAttribute(fLayer, 1));
  const fallUni = { uTime: { value: 0 }, uClimax: { value: 0 }, uWind: { value: 0.58 },
    uLit: { value: new THREE.Color(pal.snowLit) }, uGlint: { value: new THREE.Color(pal.glint) }, uFog: { value: new THREE.Color(pal.fog) } };
  const fallPoints = new THREE.Points(fallGeo, new THREE.ShaderMaterial({ uniforms: fallUni, vertexShader: FEATHER_VERT, fragmentShader: FEATHER_FRAG, transparent: true, depthWrite: false }));
  fallPoints.name = 'PendulumFeatherSnowfall'; group.add(fallPoints);

  function update(bus = {}) {
    const t = Number.isFinite(Number(bus.time)) ? Number(bus.time) : 0;
    const climax = Number.isFinite(Number(bus.climax)) ? Math.max(0, Math.min(2, Number(bus.climax))) : 0;
    const mid = Number.isFinite(Number(bus.mid)) ? Math.max(0, Math.min(2, Number(bus.mid))) : 0.35;
    const rawW = bus.wind !== undefined ? Number(bus.wind) : NaN;
    const wind = Number.isFinite(rawW) ? Math.max(0, Math.min(2, rawW)) : (0.50 + 0.52 * climax + 0.16 * mid);
    for (const uObj of [skyUni, terrainUni, rimeUni, fallUni]) { uObj.uTime.value = t; uObj.uClimax.value = climax; if (uObj.uWind) uObj.uWind.value = wind; }
  }
  function setTheme(nextKey) {
    if (!_hasTheme(nextKey)) return false;
    themeKey = nextKey; const np = THEMES[themeKey], tx = ensurePanoTex(themeKey), has = panoReady[themeKey] || 0.0;
    skyUni.uPano.value = tx; skyUni.uHasPano.value = has; skyUni.uTop.value.setHex(np.skyTop); skyUni.uHor.value.setHex(np.skyHor); skyUni.uLit.value.setHex(np.snowLit);
    terrainUni.uPano.value = tx; terrainUni.uHasPano.value = has; terrainUni.uLit.value.setHex(np.snowLit); terrainUni.uShade.value.setHex(np.snowShade);
    terrainUni.uSss.value.setHex(np.snowSss); terrainUni.uGlint.value.setHex(np.glint); terrainUni.uGullyDeep.value.setHex(np.gullyDeep);
    terrainUni.uGullyRim.value.setHex(np.gullyRim); terrainUni.uFog.value.setHex(np.fog); terrainUni.uHor.value.setHex(np.skyHor); terrainUni.uSunDir.value.fromArray(np.sunDir);
    for (const uni of [rimeUni, fallUni]) { uni.uLit.value.setHex(np.snowLit); uni.uGlint.value.setHex(np.glint); uni.uFog.value.setHex(np.fog); }
    rimeUni.uShade.value.setHex(np.snowShade);
    return true;
  }
  update({});
  return { group, update, setTheme, dispose: () => { disposed = true; for (const tx of ownedTextures) tx.dispose(); ownedTextures.clear(); } };
}
