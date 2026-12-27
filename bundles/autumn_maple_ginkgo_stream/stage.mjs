/**
 * data/stages/js_stages/autumn_maple_ginkgo_stream.mjs
 * 金秋 · 红枫银杏流霞涧（AUTUMN · KOMOREBI MAPLE & GINKGO STREAM · StageHost SDK v1.2 · 纯自然零建筑）
 * 融合《对马岛之魂》GDC 统一阵风/涡旋流场与木漏れ日（Komorebi）动态斑驳树影美学：
 * - 地面 (AutumnKomorebiSlateAndStream): Y=0 错缝青苔湿河石舞池（动态木漏れ日流动日斑 + 雨洼镜面）与外环深镜秋溪及红叶流し浮叶带
 * - 层 1 (AutumnMapleGinkgo3DLeaves): 14,000 片真 3D 鞍形弯曲双树种落叶（7 裂鸡爪红枫 + 扇形缺口金黄银杏），fwidth() SDF 镂空 + depthWrite:true + 10k 空中涡旋翻滚 + 4k 平贴溪岸落叶毯
 * - 层 2 (AutumnKomorebiMotesAndCanopy): 18,000 远峡 R>12m 落叶幕 + 金秋光柱微尘 + 柔焦前景散景
 */
export const STAGE_META = {
  id: 'autumn_maple_ginkgo_stream', title: '金秋 · 红枫银杏流霞涧 (AUTUMN · KOMOREBI MAPLE & GINKGO)',
  engine: 'vmd_stage_module_v1', topology: 'arena_360', deck_radius_m: 4.6,
  safe_camera_yaw_deg: [-180, 180], recommended_camera_dist_m: [3.6, 9.4], default_theme: 'komorebi_gold', pmrem_preset: 'lotus'
};
const THEMES = {
  komorebi_gold: {
    skyTop: 0x4e6c94, skyHor: 0xe2ba8c, stoneDark: 0x1a1816, stoneWet: 0x36302a, mossCol: 0x2c3e24,
    waterDeep: 0x1a1e24, waterRim: 0xb88c66, mapleTip: 0xe63b24, mapleBase: 0x8e1912, ginkgoTip: 0xffd23f, ginkgoBase: 0xd48c1c,
    fog: 0xb89678, sunDir: [0.34, 0.28, 0.90], sunCol: 0xffd89e, moteAmt: 0.26, starAmt: 0.0
  },
  crimson_dusk_gorge: {
    skyTop: 0x3c2c4a, skyHor: 0xd87a58, stoneDark: 0x181316, stoneWet: 0x342428, mossCol: 0x2a2e20,
    waterDeep: 0x1c141c, waterRim: 0xc26e58, mapleTip: 0xf44428, mapleBase: 0x7c1210, ginkgoTip: 0xffb838, ginkgoBase: 0xc46e18,
    fog: 0xa46658, sunDir: [0.22, 0.16, 0.96], sunCol: 0xffb278, moteAmt: 0.34, starAmt: 0.12
  },
  autumn_moon_mist: {
    skyTop: 0x0e182e, skyHor: 0x2c3c58, stoneDark: 0x0e121a, stoneWet: 0x1e2634, mossCol: 0x162420,
    waterDeep: 0x0a1220, waterRim: 0x6c88a8, mapleTip: 0xd45a4a, mapleBase: 0x6a2220, ginkgoTip: 0xecc46c, ginkgoBase: 0xa67c34,
    fog: 0x24344c, sunDir: [-0.28, 0.42, 0.86], sunCol: 0xc4dcff, moteAmt: 0.56, starAmt: 0.86
  }
};
const PANO_KEYS = ['komorebi_gold', 'crimson_dusk_gorge', 'autumn_moon_mist'], _PRELOADED_IMGS = {};
const _hasTheme = (k) => typeof k === 'string' && Object.prototype.hasOwnProperty.call(THEMES, k);
function _resolvePanoUrl(key) {
  const custom = typeof globalThis !== 'undefined' && globalThis.__AUTUMN_GORGE_PANO_URLS;
  if (custom && custom[key]) return custom[key];
  try { return new URL('./textures/autumn_gorge_pano_' + key + '.jpg', import.meta.url).href; } catch (_) { return ''; }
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
function _buildGorgeNoise(THREE, rng) {
  const N = 128, mask = N - 1, g0 = new Float32Array(N * N), g1 = new Float32Array(N * N); for (let i = 0; i < N * N; i++) { g0[i] = rng(); g1[i] = rng(); }
  const bilerp = (arr, fx, fy, per) => { const x0 = ((Math.floor(fx) % per) + per) % per, y0 = ((Math.floor(fy) % per) + per) % per, x1 = (x0 + 1) % per, y1 = (y0 + 1) % per, tx = fx - Math.floor(fx), ty = fy - Math.floor(fy), u = tx * tx * (3 - 2 * tx), v = ty * ty * (3 - 2 * ty); return (arr[y0 * N + x0] * (1 - u) + arr[y0 * N + x1] * u) * (1 - v) + (arr[y1 * N + x0] * (1 - u) + arr[y1 * N + x1] * u) * v; };
  const hBuf = new Float32Array(N * N), pBuf = new Float32Array(N * N);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const u = x / N, v = y / N, idx = y * N + x; hBuf[idx] = bilerp(g0, u * 4, v * 4, 4) * 0.54 + bilerp(g0, u * 10 + 1.4, v * 10 + 2.2, 10) * 0.30 + bilerp(g1, u * 22, v * 22, 22) * 0.16; pBuf[idx] = bilerp(g1, u * 6 + 1.8, v * 6 + 0.6, 6) * 0.60 + bilerp(g0, u * 14 + 2.5, v * 14 + 2.1, 14) * 0.40; }
  const nData = new Uint8Array(N * N * 4);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const idx = y * N + x, dx = (hBuf[y * N + ((x + 1) & mask)] - hBuf[y * N + ((x - 1) & mask)]) * 2.4, dz = (hBuf[((y + 1) & mask) * N + x] - hBuf[((y - 1) & mask) * N + x]) * 2.4; nData[idx * 4] = Math.max(0, Math.min(255, Math.round(hBuf[idx] * 255))); nData[idx * 4 + 1] = Math.max(0, Math.min(255, Math.round((0.5 + dx * 0.5) * 255))); nData[idx * 4 + 2] = Math.max(0, Math.min(255, Math.round((0.5 + dz * 0.5) * 255))); nData[idx * 4 + 3] = Math.max(0, Math.min(255, Math.round(pBuf[idx] * 255))); }
  const noiseTex = new THREE.DataTexture(nData, N, N, THREE.RGBAFormat); noiseTex.wrapS = noiseTex.wrapT = THREE.RepeatWrapping; noiseTex.generateMipmaps = true; noiseTex.minFilter = THREE.LinearMipmapLinearFilter; noiseTex.magFilter = THREE.LinearFilter; noiseTex.needsUpdate = true;
  const BN = 64, bData = new Uint8Array(BN * BN * 4);
  for (let y = 0; y < BN; y++) for (let x = 0; x < BN; x++) { const ig = (52.9829189 * ((0.06711056 * x + 0.00583715 * y) % 1.0)) % 1.0, v = Math.max(0, Math.min(255, Math.round(((ig + (rng() - 0.5) * 0.16 + 1.0) % 1.0) * 255))), o = (y * BN + x) * 4; bData[o] = v; bData[o + 1] = v; bData[o + 2] = v; bData[o + 3] = 255; }
  const blueTex = new THREE.DataTexture(bData, BN, BN, THREE.RGBAFormat); blueTex.wrapS = blueTex.wrapT = THREE.RepeatWrapping; blueTex.minFilter = THREE.NearestFilter; blueTex.magFilter = THREE.NearestFilter; blueTex.needsUpdate = true;
  return { noiseTex, blueTex };
}
function gorgeHeightJS(x, z) {
  const r = Math.hypot(x, z); if (r <= 4.68) return 0.0;
  const creekIn = Math.min(1.0, Math.max(0.0, (r - 4.68) / 1.25)), creekS = creekIn * creekIn * (3.0 - 2.0 * creekIn);
  const bankOut = Math.min(1.0, Math.max(0.0, (r - 22.0) / 8.0)), bankS = bankOut * bankOut * (3.0 - 2.0 * bankOut);
  const undul = (Math.sin(x * 0.13 + z * 0.10) * 0.36 + Math.cos(x * 0.11 - z * 0.14) * 0.28 + 0.42) * bankS;
  return -0.08 * creekS * (1.0 - bankS) + undul;
}
const GLSL_COMMON = `
  float sat(float v) { return clamp(v, 0.0, 1.0); }
  mat2 rot2(float a) { float c = cos(a), s = sin(a); return mat2(c, s, -s, c); }
  vec2 panoUV(vec3 d) { vec3 n = normalize(d); return vec2(fract(-atan(n.x, n.z) * 0.159154943 + 0.5), clamp((n.y + 0.065) / 0.495, 0.004, 0.996)); }
  vec3 softShoulder(vec3 x) { return x / (vec3(1.0) + 0.22 * x); }
  // 《对马岛之魂》木漏れ日 (Komorebi) 动态流动斑驳日影 + 统一秋风涡旋流场
  float komorebiLight(sampler2D ns, vec2 p, float t) {
    vec2 sway = vec2(sin(t * 0.55) * 0.14, cos(t * 0.42) * 0.10);
    float d0 = texture2D(ns, p * 0.11 + sway).r, d1 = texture2D(ns, rot2(0.62) * p * 0.24 - sway * 1.3).a;
    return 0.52 + 0.72 * smoothstep(0.32, 0.72, d0 * 0.60 + d1 * 0.40);
  }
  float gustEnvelope(vec2 p, float t) {
    float wave = 0.5 + 0.5 * sin(t * 0.58 - dot(p, vec2(0.10, 0.08)));
    return 0.34 + 0.66 * pow(wave, 2.0);
  }
  vec3 autumnWindField(vec3 p, float t, float w, float clx) {
    float g = gustEnvelope(p.xz, t) * (0.55 + 0.78 * w + 0.46 * clx);
    float swirlA = t * 0.88 + p.y * 0.34 + p.x * 0.15;
    vec2 vort = vec2(cos(swirlA), sin(swirlA * 0.86)) * (0.48 + 0.56 * clx);
    return vec3((0.88 + vort.x) * g, sin(t * 1.18 + p.x * 0.26 + p.z * 0.24) * 0.28 * g, (0.26 + vort.y) * g);
  }`;
const SKY_VERT = `varying vec3 vDir; void main() { vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;
const SKY_FRAG = `
  uniform sampler2D uPano, uBlue; uniform float uHasPano, uTime, uClimax, uStarAmt; uniform vec3 uTop, uHor, uSunDir, uSunCol; varying vec3 vDir;
  float h31(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); } ${GLSL_COMMON}
  void main() {
    vec3 d = normalize(vDir), L = normalize(uSunDir); float sunDot = sat(dot(d, L)), h = max(0.0, d.y);
    vec3 fallback = mix(uHor, uTop, 1.0 - exp(-h * 3.0)) + uSunCol * (0.18 * pow(sunDot, 5.0) * exp(-h * 3.0));
    vec3 panoCol = mix(uHor, mix(texture2D(uPano, panoUV(d)).rgb, uTop, smoothstep(0.32, 0.50, d.y)), smoothstep(-0.08, 0.01, d.y));
    float valleyMist = exp(-abs(d.y - 0.032) * 11.5) * 0.32;
    vec3 col = mix(mix(fallback, panoCol, uHasPano), uHor, valleyMist) + uSunCol * (0.04 + 0.06 * uClimax) * pow(sunDot, 10.0) * smoothstep(-0.04, 0.38, d.y) * (1.0 - 0.55 * uStarAmt);
    if (uStarAmt > 0.01) { vec3 sp = d * 140.0, cell = floor(sp), fr = fract(sp) - 0.5; float rnd = h31(cell); col += vec3(0.95, 0.97, 1.0) * step(0.985, rnd) * exp(-dot(fr, fr) * 52.0) * smoothstep(0.18, 0.50, d.y) * (0.5 + 0.5 * sin(uTime * 1.6 + rnd * 80.0)) * uStarAmt; }
    gl_FragColor = vec4(clamp(col + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`;
const GROUND_VERT = `varying vec3 vPos, vWorldPos; varying float vCamDist;
  void main() { vPos = position; vec4 wp = modelMatrix * vec4(position, 1.0); vWorldPos = wp.xyz; vec4 mv = viewMatrix * wp; vCamDist = length(mv.xyz) / max(0.001, length(modelMatrix[0].xyz)); gl_Position = projectionMatrix * mv; }`;
const GROUND_FRAG = `
  uniform sampler2D uPano, uNoise, uBlue; uniform float uHasPano, uTime, uClimax, uWind;
  uniform vec3 uStoneDark, uStoneWet, uMoss, uWaterDeep, uWaterRim, uMapleTip, uGinkgoTip, uTop, uHor, uSunDir, uSunCol;
  varying vec3 vPos, vWorldPos; varying float vCamDist; ${GLSL_COMMON}
  void main() {
    vec2 p = vPos.xz; float rad = length(p); vec3 vRay = normalize(vWorldPos - cameraPosition), L = normalize(uSunDir);
    vec4 n0 = texture2D(uNoise, p * 0.14), n1 = texture2D(uNoise, p * 0.52), n2 = texture2D(uNoise, p * 1.38);
    float deckEdge = smoothstep(4.95, 4.35, rad + (n0.r - 0.5) * 0.55), bankMask = smoothstep(21.5, 29.0, rad + (n0.a - 0.5) * 2.2);
    float waterMask = (1.0 - deckEdge) * (1.0 - bankMask), komo = komorebiLight(uNoise, p, uTime);
    // 1. 错缝青苔湿河石舞池（动态木漏れ日流动日斑 + 雨洼镜面 + 石缝红枫金杏积叶）
    vec2 gRaw = p * 0.72 + (n0.gb - 0.5) * 0.15; gRaw.x += mod(floor(gRaw.y), 2.0) * 0.5; vec2 cell = abs(fract(gRaw) - 0.5);
    float joint = smoothstep(0.464, 0.496, max(cell.x, cell.y));
    float puddle = smoothstep(0.44, 0.74, n0.a * 0.65 + n1.r * 0.35) * (1.0 - joint * 0.85);
    vec3 stN = normalize(vec3((n1.g - 0.5) * 0.28 + (n2.g - 0.5) * 0.14, 1.0, (n1.b - 0.5) * 0.28 + (n2.b - 0.5) * 0.14));
    vec3 flatN = mix(stN, vec3(0.0, 1.0, 0.0), puddle * 0.86), stRef = reflect(vRay, flatN); stRef.y = abs(stRef.y) + 0.025;
    float stFres = 0.04 + 0.84 * pow(1.0 - sat(dot(-vRay, flatN)), 4.2);
    vec3 reflEnv = mix(mix(uHor, uTop, sat(stRef.y * 1.45)), texture2D(uPano, panoUV(stRef)).rgb, uHasPano * 0.86);
    vec3 slateBase = mix(uStoneDark, uStoneWet, 0.35 + 0.45 * n1.r) * (1.0 - joint * 0.32);
    slateBase = mix(slateBase, uMoss * 0.86, joint * smoothstep(0.28, 0.68, n0.r) * 0.90);
    float ndl = sat(dot(flatN, L) * 0.62 + 0.38);
    vec3 slateLit = slateBase * (0.44 + 0.64 * ndl * komo) * mix(vec3(1.0), uSunCol, 0.58);
    slateLit = mix(slateLit, reflEnv * (0.76 + 0.24 * puddle), sat(stFres * (0.26 + 0.62 * puddle))) + uSunCol * pow(sat(dot(normalize(stRef), L)), 92.0) * (0.18 + 0.76 * puddle);
    vec3 autumnLeafMix = mix(uMapleTip, uGinkgoTip, smoothstep(0.32, 0.68, n1.a));
    float creviceLeaves = smoothstep(0.66, 0.86, n2.r * 0.62 + n1.a * 0.38) * (joint * 0.75 + smoothstep(2.6, 4.5, rad) * 0.58);
    slateLit = mix(slateLit, autumnLeafMix * (0.64 + 0.38 * ndl * komo), clamp(creviceLeaves, 0.0, 0.84));
    // 2. 外环深镜秋溪（山林倒影 + 紅葉流し漂浮红金秋叶带）
    vec2 wFlow = vec2(-uTime * 0.032 * (0.6 + 0.5 * uWind), -uTime * 0.018);
    vec2 wn = ((texture2D(uNoise, p * 0.52 + wFlow).gb - 0.5) * 0.56 + (texture2D(uNoise, rot2(0.7) * p * 1.22 - wFlow * 1.4).gb - 0.5) * 0.44) * 0.22;
    vec3 wN = normalize(vec3(-wn.x, 1.0, -wn.y)), wRef = reflect(vRay, wN); wRef.y = abs(wRef.y) + 0.02;
    float wFres = 0.04 + 0.88 * pow(1.0 - sat(dot(-vRay, wN)), 4.5);
    vec3 wRefCol = mix(mix(uHor, uTop, sat(wRef.y * 1.4)), texture2D(uPano, panoUV(wRef)).rgb, uHasPano * 0.90);
    vec3 waterCol = mix(mix(uWaterDeep, uWaterRim, 0.22), wRefCol, 0.30 + 0.66 * wFres) + uSunCol * (1.40 * pow(sat(dot(normalize(wRef), L)), 150.0) * wFres);
    vec2 hUV = p * 0.14 + vec2(-uTime * 0.020, sin(p.x * 0.20 + uTime * 0.16) * 0.18);
    float raftBand = smoothstep(0.48, 0.78, texture2D(uNoise, hUV).a * 0.62 + texture2D(uNoise, rot2(0.6) * hUV * 2.1).r * 0.38);
    float raftSpark = smoothstep(0.38, 0.78, texture2D(uNoise, p * 2.3 + wFlow * 3.0).r);
    float momijiDrift = raftBand * (0.32 + 0.68 * raftSpark) * smoothstep(4.7, 6.4, rad) * (1.0 - smoothstep(13.0, 18.0, rad));
    waterCol = mix(waterCol, mix(uMapleTip, uGinkgoTip, raftSpark) * (0.76 + 0.26 * ndl) * mix(vec3(1.0), uSunCol, 0.48), clamp(momijiDrift * 0.86, 0.0, 0.86));
    vec3 bankCol = mix(uStoneDark * 0.85, uMoss * 0.92, 0.50 + 0.35 * n0.r) * (0.50 + 0.54 * ndl * komo);
    bankCol = mix(bankCol, autumnLeafMix * 0.78, smoothstep(0.46, 0.80, n1.r) * 0.66);
    vec3 surf = mix(mix(bankCol, waterCol, waterMask), slateLit, deckEdge);
    vec3 horizonTarget = mix(uHor, texture2D(uPano, panoUV(vRay)).rgb, uHasPano);
    float airFade = clamp(smoothstep(18.5, 36.0, rad) + (1.0 - exp(-0.00050 * vCamDist * vCamDist)) * 0.42, 0.0, 1.0);
    gl_FragColor = vec4(clamp(mix(softShoulder(surf), horizonTarget, airFade) + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`;
const LEAF3D_VERT = `
  attribute vec4 aOffset, aParams; uniform float uTime, uClimax, uWind;
  varying vec2 vUV; varying float vSeed, vKind, vSpecies, vCamDist, vRad, vGlint; varying vec3 vWorldPos, vNormalW; ${GLSL_COMMON}
  mat3 rotAxis(vec3 ax, float a) {
    ax = normalize(ax); float s = sin(a), c = cos(a), oc = 1.0 - c;
    return mat3(oc*ax.x*ax.x+c, oc*ax.x*ax.y-ax.z*s, oc*ax.z*ax.x+ax.y*s, oc*ax.x*ax.y+ax.z*s, oc*ax.y*ax.y+c, oc*ax.y*ax.z-ax.x*s, oc*ax.z*ax.x-ax.y*s, oc*ax.y*ax.z+ax.x*s, oc*ax.z*ax.z+c);
  }
  void main() {
    vUV = uv; vSeed = aParams.x; vKind = aParams.w; vSpecies = fract(vSeed * 13.37); float sc = aOffset.w; vec3 baseP = aOffset.xyz;
    float t = uTime * (0.76 + 0.44 * vSeed), gust = gustEnvelope(baseP.xz, uTime);
    vec3 worldCenter = baseP; mat3 rotM = mat3(1.0);
    if (vKind < 0.5) {
      float fallH = 10.8, fallRate = aParams.y * (0.74 + 0.36 * uWind);
      float yLoop = mod(baseP.y - t * fallRate, fallH) + 0.08;
      vec3 wf = autumnWindField(vec3(baseP.x, yLoop, baseP.z), uTime, uWind, uClimax);
      float xLoop = mod(baseP.x + uTime * (0.54 + 0.88 * uWind) + wf.x * 1.48 + sin(t * 1.75 + vSeed * 17.0) * 0.78 + 19.0, 38.0) - 19.0;
      float zLoop = mod(baseP.z + uTime * (0.18 + 0.34 * uWind) + wf.z * 1.28 + cos(t * 1.45 + vSeed * 13.0) * 0.66 + 8.0, 34.0) - 8.0;
      worldCenter = vec3(xLoop, max(0.06, yLoop + wf.y * 0.36), zLoop);
      float rx = t * (1.7 + 2.3 * aParams.z) + vSeed * 6.283, ry = t * (2.1 + 2.6 * fract(vSeed * 7.3)) + vSeed * 12.5;
      rotM = rotAxis(vec3(0.90, 0.38, 0.20), rx) * rotAxis(vec3(0.18, 0.95, 0.25), ry);
    } else {
      float drift = uTime * (0.15 + 0.16 * uWind), ang = atan(baseP.z, baseP.x) + drift * (0.042 + 0.03 * vSeed), r = length(baseP.xz);
      worldCenter = vec3(cos(ang) * r, baseP.y, sin(ang) * r);
      float lift = smoothstep(0.75, 0.98, gust * (0.7 + 0.5 * uClimax) * fract(vSeed * 5.7)) * 0.30;
      worldCenter.y += lift; rotM = rotAxis(vec3(0.0, 1.0, 0.0), vSeed * 6.283 + uTime * 0.16) * rotAxis(vec3(1.0, 0.0, 0.0), -1.5708 + lift * 2.1 + (vSeed - 0.5) * 0.16);
    }
    vec3 localV = rotM * (position * sc); vec3 localN = normalize(rotM * normal);
    vec4 wp = modelMatrix * vec4(worldCenter + localV, 1.0); vWorldPos = wp.xyz;
    vNormalW = normalize(mat3(modelMatrix) * localN); vRad = length(worldCenter.xz);
    vec4 mv = viewMatrix * wp; vCamDist = length(mv.xyz) / max(0.001, length(modelMatrix[0].xyz));
    vGlint = abs(vNormalW.y); gl_Position = projectionMatrix * mv;
  }`;
const LEAF3D_FRAG = `
  uniform sampler2D uPano, uBlue; uniform float uHasPano, uClimax;
  uniform vec3 uMapleTip, uMapleBase, uGinkgoTip, uGinkgoBase, uHor, uSunDir, uSunCol;
  varying vec2 vUV; varying float vSeed, vKind, vSpecies, vCamDist, vRad, vGlint; varying vec3 vWorldPos, vNormalW; ${GLSL_COMMON}
  void main() {
    if (vCamDist < 0.72) discard;
    vec2 q = vUV; float sdf = 1.0; vec3 albedo;
    if (vSpecies < 0.56) {
      // 树种 1：真 5~7 裂尖齿鸡爪红枫 (Japanese Maple Momiji，含锯齿尖叶瓣与细短叶柄)
      vec2 m = vec2(q.x, q.y + 0.14); float r = length(m), ang = atan(m.x, m.y), aa0 = abs(ang);
      float tri5 = 1.0 - abs(fract(ang * 0.79577 + 0.5) * 2.0 - 1.0); // 5 尖星形主裂 (0°, ±72°, ±144°)
      float serr = 0.045 * cos(ang * 25.0) * smoothstep(0.25, 0.85, tri5);
      float scaleDir = mix(0.96, 0.64, smoothstep(1.15, 2.35, aa0)) * smoothstep(2.72, 2.28, aa0);
      float lobe = (0.30 + 0.62 * pow(tri5, 1.35) + serr) * scaleDir;
      float stem = (abs(q.x) < 0.032 && q.y < -0.22 && q.y > -0.78) ? -0.06 : 1.0;
      sdf = min(r - lobe, stem);
      float vein = 0.86 + 0.14 * smoothstep(0.18, 0.88, tri5);
      albedo = mix(uMapleBase, uMapleTip, smoothstep(0.10, 0.84, r)) * vein * (0.90 + 0.20 * fract(vSeed * 11.3));
    } else {
      // 树种 2：扇形中心缺口金黄银杏 (Golden Ginkgo)
      vec2 g = vec2(q.x, q.y + 0.72); float r = length(g), ang = atan(g.x, g.y);
      float sector = abs(ang) - 1.08;
      float cleft = exp(-pow(ang * 6.5, 2.0)) * 0.24;
      float outerArc = r - (1.42 - cleft - 0.04 * cos(ang * 14.0));
      float blade = max(outerArc, max(sector * 0.75, 0.28 - r));
      float stem = (abs(q.x) < 0.055 && q.y < -0.40 && q.y > -0.94) ? -0.10 : 1.0;
      sdf = min(blade, stem);
      float vein = 0.92 + 0.08 * cos(ang * 22.0);
      albedo = mix(uGinkgoBase, uGinkgoTip, smoothstep(0.32, 1.28, r)) * vein * (0.92 + 0.16 * fract(vSeed * 17.1));
    }
    float aa = max(0.022, fwidth(sdf) * 1.15); if (sdf > aa * 0.35) discard;
    vec3 vRay = normalize(vWorldPos - cameraPosition), L = normalize(uSunDir);
    vec3 N = normalize(gl_FrontFacing ? vNormalW : -vNormalW);
    float ndl = sat(dot(N, L) * 0.58 + 0.42);
    float sss = pow(sat(dot(vRay, -L) * 0.52 + 0.48), 2.1) * (0.42 + 0.30 * uClimax);
    float spec = pow(sat(dot(reflect(vRay, N), L)), 22.0) * (0.24 + 0.20 * vGlint);
    vec3 sunTint = mix(vec3(1.0), uSunCol, 0.55);
    vec3 col = albedo * (0.72 + 0.44 * ndl) * sunTint + albedo * uSunCol * sss + uSunCol * spec;
    vec3 horizonTarget = mix(uHor, texture2D(uPano, panoUV(vRay)).rgb, uHasPano);
    float fade = clamp(smoothstep(15.5, 25.0, vRad) + (1.0 - exp(-0.00040 * vCamDist * vCamDist)) * 0.34, 0.0, 1.0);
    gl_FragColor = vec4(clamp(mix(softShoulder(col), horizonTarget, fade) + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`;
const MOTE_VERT = `
  attribute float aSeed, aSize, aKind; uniform float uTime, uClimax, uWind, uMoteAmt;
  varying float vAlpha, vKind, vSeed, vRot; ${GLSL_COMMON}
  void main() {
    vKind = aKind; vSeed = aSeed; vec3 p = position; vRot = uTime * (0.9 + 1.4 * fract(aSeed * 9.7)) + aSeed * 6.283;
    if (aKind < 0.5) { p.y = mod(p.y - uTime * (0.36 + 0.28 * fract(aSeed * 11.3)), 9.2) + 0.25; p.x += sin(uTime * 0.9 + aSeed * 15.0) * 0.72; }
    else if (aKind < 1.5) { p.y += sin(uTime * (0.8 + 0.7 * aSeed) + aSeed * 24.0) * 0.35; p.x += cos(uTime * 0.50 + aSeed * 19.0) * 0.48; }
    else { p.y = mod(p.y - uTime * (0.30 + 0.20 * aSeed), 5.6) + 0.25; p.x = mod(p.x + uTime * (0.44 + 0.55 * uWind) + 8.0, 16.0) - 8.0; }
    vec4 mv = modelViewMatrix * vec4(p, 1.0); float ws = max(0.001, length(modelMatrix[0].xyz)), camD = length(mv.xyz) / ws;
    float pulse = (aKind > 0.5 && aKind < 1.5) ? (0.45 + 0.55 * sin(uTime * 2.2 + aSeed * 43.0)) * uMoteAmt : 1.0;
    float nearF = (aKind > 1.5) ? smoothstep(0.8, 1.8, camD) * (1.0 - smoothstep(4.2, 7.2, camD)) : smoothstep(3.2, 6.0, camD);
    vAlpha = nearF * (1.0 - smoothstep(22.0, 36.0, camD)) * (aKind > 1.5 ? 0.24 : (aKind < 0.5 ? 0.58 : 0.72)) * pulse;
    gl_PointSize = clamp(aSize * ws * (1150.0 / max(1.8, -mv.z)), 1.8, (aKind > 1.5) ? 38.0 : ((aKind > 0.5) ? 10.0 : 12.0));
    gl_Position = projectionMatrix * mv;
  }`;
const MOTE_FRAG = `
  uniform vec3 uMapleTip, uGinkgoTip, uSunCol; varying float vAlpha, vKind, vSeed, vRot;
  void main() {
    vec2 uv = (gl_PointCoord - 0.5) * 2.0; float r2 = dot(uv, uv); if (r2 > 1.0) discard;
    if (vKind > 0.5 && vKind < 1.5) { gl_FragColor = vec4(mix(uSunCol, vec3(1.0, 0.84, 0.45), 0.55), clamp(exp(-r2 * 4.5) * (1.0 - r2) * vAlpha, 0.0, 0.90)); return; }
    vec3 lc = mix(uMapleTip, uGinkgoTip, step(0.52, fract(vSeed * 9.3)));
    if (vKind > 1.5) { gl_FragColor = vec4(lc, clamp(pow(max(0.0, 1.0 - r2), 1.8) * vAlpha, 0.0, 0.38)); return; }
    float c = cos(vRot), s = sin(vRot); vec2 q = vec2(c * uv.x - s * uv.y, s * uv.x + c * uv.y);
    float mask = smoothstep(0.86, 0.40, length(vec2(q.x * 2.1, q.y * 0.92)));
    gl_FragColor = vec4(lc, clamp(mask * vAlpha, 0.0, 0.76));
  }`;
function _buildCurvedLeafGeo(THREE) {
  const w = 0.048, h = 0.052, cup = 0.013;
  const pts = [[0, 0, 0, 0, 0], [-w, -h, cup, -1, -1], [w, -h, cup, 1, -1], [w, h, -cup * 0.4, 1, 1], [-w, h, -cup * 0.4, -1, 1]];
  const pos = [], uvs = [];
  for (const [a, b, c] of [[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 1]]) for (const i of [a, b, c]) { pos.push(pts[i][0], pts[i][1], pts[i][2]); uvs.push(pts[i][3], pts[i][4]); }
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos), 3));
  geo.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(uvs), 2)); geo.computeVertexNormals(); return geo;
}
export function createStage(kit, opts = {}) {
  const { THREE } = kit, rng = kit.rng(opts.seed ?? 2026);
  let themeKey = _hasTheme(opts.theme) ? opts.theme : STAGE_META.default_theme, disposed = false;
  const pal = THEMES[themeKey], group = new THREE.Group(); group.name = 'AutumnMapleGinkgoStreamGorge';
  const { noiseTex, blueTex } = _buildGorgeNoise(THREE, kit.rng((opts.seed ?? 2026) ^ 0x7e21));
  const fallbackTex = new THREE.DataTexture(new Uint8Array([162, 128, 102, 255]), 1, 1, THREE.RGBAFormat); fallbackTex.needsUpdate = true;
  const ownedTextures = new Set([noiseTex, blueTex, fallbackTex]), panoTextures = {}, panoReady = {};
  const ensurePanoTex = (k) => {
    if (panoTextures[k]) return panoTextures[k];
    if (_PRELOADED_IMGS[k]) { const tx = new THREE.Texture(_PRELOADED_IMGS[k]); tx.wrapS = THREE.RepeatWrapping; tx.wrapT = THREE.ClampToEdgeWrapping; tx.minFilter = THREE.LinearFilter; tx.magFilter = THREE.LinearFilter; tx.needsUpdate = true; ownedTextures.add(tx); panoTextures[k] = tx; panoReady[k] = 1.0; return tx; }
    panoTextures[k] = fallbackTex; panoReady[k] = 0.0;
    if (typeof Image !== 'undefined') { const u = _resolvePanoUrl(k); if (u) { const im = new Image(); im.crossOrigin = 'anonymous'; im.onload = () => { if (disposed) return; const tx = new THREE.Texture(im); tx.wrapS = THREE.RepeatWrapping; tx.wrapT = THREE.ClampToEdgeWrapping; tx.minFilter = THREE.LinearFilter; tx.magFilter = THREE.LinearFilter; tx.needsUpdate = true; ownedTextures.add(tx); panoTextures[k] = tx; panoReady[k] = 1.0; if (themeKey === k) for (const uObj of [skyUni, gndUni, lf3Uni]) { uObj.uPano.value = tx; uObj.uHasPano.value = 1.0; } }; im.onerror = () => {}; im.src = u; } }
    return panoTextures[k];
  };
  for (const k of PANO_KEYS) ensurePanoTex(k);
  const initTex = panoTextures[themeKey], initHas = panoReady[themeKey] || 0.0;
  const mkBaseUni = () => ({
    uPano: { value: initTex }, uNoise: { value: noiseTex }, uBlue: { value: blueTex }, uHasPano: { value: initHas }, uTime: { value: 0 }, uClimax: { value: 0 }, uWind: { value: 0.52 },
    uStoneDark: { value: new THREE.Color(pal.stoneDark) }, uStoneWet: { value: new THREE.Color(pal.stoneWet) }, uMoss: { value: new THREE.Color(pal.mossCol) },
    uWaterDeep: { value: new THREE.Color(pal.waterDeep) }, uWaterRim: { value: new THREE.Color(pal.waterRim) },
    uMapleTip: { value: new THREE.Color(pal.mapleTip) }, uMapleBase: { value: new THREE.Color(pal.mapleBase) },
    uGinkgoTip: { value: new THREE.Color(pal.ginkgoTip) }, uGinkgoBase: { value: new THREE.Color(pal.ginkgoBase) },
    uTop: { value: new THREE.Color(pal.skyTop) }, uHor: { value: new THREE.Color(pal.skyHor) },
    uSunDir: { value: new THREE.Vector3().fromArray(pal.sunDir) }, uSunCol: { value: new THREE.Color(pal.sunCol) }, uStarAmt: { value: pal.starAmt }
  });
  const skyUni = mkBaseUni();
  group.add(new THREE.Mesh(new THREE.SphereGeometry(48.5, 40, 22), new THREE.ShaderMaterial({ uniforms: skyUni, vertexShader: SKY_VERT, fragmentShader: SKY_FRAG, side: THREE.BackSide, depthWrite: false })));
  const gndUni = mkBaseUni(), terGeo = new THREE.PlaneGeometry(80.0, 80.0, 126, 126); terGeo.rotateX(-Math.PI * 0.5);
  const tPos = terGeo.attributes.position; for (let i = 0; i < tPos.count; i++) tPos.setY(i, gorgeHeightJS(tPos.getX(i), tPos.getZ(i)));
  terGeo.computeVertexNormals();
  const groundMesh = new THREE.Mesh(terGeo, new THREE.ShaderMaterial({ uniforms: gndUni, vertexShader: GROUND_VERT, fragmentShader: GROUND_FRAG }));
  groundMesh.name = 'AutumnKomorebiSlateAndStream'; group.add(groundMesh);
  const AIR_N = 10000, REST_N = 4000, LEAF_N = AIR_N + REST_N;
  const lGeo3 = _buildCurvedLeafGeo(THREE), aOff = new Float32Array(LEAF_N * 4), aPar = new Float32Array(LEAF_N * 4);
  for (let i = 0; i < LEAF_N; i++) {
    const isAir = i < AIR_N, seed = rng();
    if (isAir) {
      const isNear = i < 2800;
      aOff[i * 4] = isNear ? rng.range(-7.5, 7.5) : rng.range(-18.5, 18.5);
      aOff[i * 4 + 1] = rng.range(0.15, isNear ? 6.5 : 10.8);
      aOff[i * 4 + 2] = isNear ? rng.range(-4.5, 11.5) : rng.range(-7.5, 25.5);
      aOff[i * 4 + 3] = rng.range(0.76, 1.38);
      aPar[i * 4] = seed; aPar[i * 4 + 1] = rng.range(0.36, 0.78); aPar[i * 4 + 2] = rng.range(0.55, 1.32); aPar[i * 4 + 3] = 0.0;
    } else {
      const isRim = rng() < 0.36, rad = isRim ? rng.range(2.9, 4.6) : rng.range(5.0, 15.2), ang = rng.range(-Math.PI, Math.PI);
      const px = Math.cos(ang) * rad, pz = Math.sin(ang) * rad;
      aOff[i * 4] = px; aOff[i * 4 + 1] = gorgeHeightJS(px, pz) + 0.015; aOff[i * 4 + 2] = pz; aOff[i * 4 + 3] = rng.range(0.75, 1.28);
      aPar[i * 4] = seed; aPar[i * 4 + 1] = 0.0; aPar[i * 4 + 2] = 0.0; aPar[i * 4 + 3] = 1.0;
    }
  }
  lGeo3.setAttribute('aOffset', new THREE.InstancedBufferAttribute(aOff, 4)); lGeo3.setAttribute('aParams', new THREE.InstancedBufferAttribute(aPar, 4));
  const lf3Uni = mkBaseUni(), lf3Inst = new THREE.InstancedMesh(lGeo3, new THREE.ShaderMaterial({
    uniforms: lf3Uni, vertexShader: LEAF3D_VERT, fragmentShader: LEAF3D_FRAG, side: THREE.DoubleSide, transparent: false, depthWrite: true, extensions: { derivatives: true }
  }), LEAF_N);
  lf3Inst.name = 'AutumnMapleGinkgo3DLeaves'; lf3Inst.frustumCulled = false;
  const dummy = new THREE.Object3D();
  for (let i = 0; i < LEAF_N; i++) { const a = (i / LEAF_N) * Math.PI * 2; dummy.position.set(Math.cos(a) * 3.6, 0.002, Math.sin(a) * 3.6); dummy.scale.setScalar(0.001); dummy.updateMatrix(); lf3Inst.setMatrixAt(i, dummy.matrix); }
  lf3Inst.instanceMatrix.needsUpdate = true; group.add(lf3Inst);
  const FAR_N = 12000, MOTE_N = 4000, BOK_N = 2000, TOT_M = FAR_N + MOTE_N + BOK_N;
  const mPos = new Float32Array(TOT_M * 3), mSeed = new Float32Array(TOT_M), mSize = new Float32Array(TOT_M), mKind = new Float32Array(TOT_M);
  for (let i = 0; i < TOT_M; i++) {
    if (i < FAR_N) { const rad = 16.0 + Math.pow(rng(), 1.1) * 14.0, ang = rng.range(-Math.PI, Math.PI); mPos[i * 3] = Math.sin(ang) * rad; mPos[i * 3 + 1] = rng.range(0.3, 6.2); mPos[i * 3 + 2] = Math.cos(ang) * rad; mSize[i] = rng.range(0.055, 0.11); mKind[i] = 0.0; }
    else if (i < FAR_N + MOTE_N) { const rad = 2.6 + Math.pow(rng(), 0.85) * 18.0, ang = rng.range(-Math.PI, Math.PI); mPos[i * 3] = Math.sin(ang) * rad; mPos[i * 3 + 1] = rng.range(0.35, 5.4); mPos[i * 3 + 2] = Math.cos(ang) * rad; mSize[i] = rng.range(0.032, 0.068); mKind[i] = 1.0; }
    else { mPos[i * 3] = rng.range(-7.5, 7.5); mPos[i * 3 + 1] = rng.range(0.35, 5.4); mPos[i * 3 + 2] = rng.range(-5.5, 4.5); mSize[i] = rng.range(0.075, 0.155); mKind[i] = 2.0; }
    mSeed[i] = rng();
  }
  const mGeo = new THREE.BufferGeometry(); mGeo.setAttribute('position', new THREE.BufferAttribute(mPos, 3));
  mGeo.setAttribute('aSeed', new THREE.BufferAttribute(mSeed, 1)); mGeo.setAttribute('aSize', new THREE.BufferAttribute(mSize, 1)); mGeo.setAttribute('aKind', new THREE.BufferAttribute(mKind, 1));
  const mtUni = { uTime: { value: 0 }, uClimax: { value: 0 }, uWind: { value: 0.52 }, uMoteAmt: { value: pal.moteAmt }, uMapleTip: { value: new THREE.Color(pal.mapleTip) }, uGinkgoTip: { value: new THREE.Color(pal.ginkgoTip) }, uSunCol: { value: new THREE.Color(pal.sunCol) } };
  const mtPts = new THREE.Points(mGeo, new THREE.ShaderMaterial({ uniforms: mtUni, vertexShader: MOTE_VERT, fragmentShader: MOTE_FRAG, transparent: true, depthWrite: false }));
  mtPts.name = 'AutumnKomorebiMotesAndCanopy'; group.add(mtPts);
  function update(bus = {}) {
    const t = Number.isFinite(Number(bus.time)) ? Number(bus.time) : 0, climax = Number.isFinite(Number(bus.climax)) ? Math.max(0, Math.min(2, Number(bus.climax))) : 0;
    const mid = Number.isFinite(Number(bus.mid)) ? Math.max(0, Math.min(2, Number(bus.mid))) : 0.35, rawW = bus.wind !== undefined ? Number(bus.wind) : NaN;
    const wind = Number.isFinite(rawW) ? Math.max(0, Math.min(2, rawW)) : (0.48 + 0.52 * climax + 0.16 * mid);
    for (const uObj of [skyUni, gndUni, lf3Uni, mtUni]) { uObj.uTime.value = t; uObj.uClimax.value = climax; if (uObj.uWind) uObj.uWind.value = wind; }
  }
  function setTheme(nextKey) {
    if (!_hasTheme(nextKey)) return false;
    themeKey = nextKey; const np = THEMES[themeKey], tx = ensurePanoTex(themeKey), has = panoReady[themeKey] || 0.0;
    for (const uni of [skyUni, gndUni, lf3Uni]) {
      uni.uPano.value = tx; uni.uHasPano.value = has; uni.uStoneDark.value.setHex(np.stoneDark); uni.uStoneWet.value.setHex(np.stoneWet);
      uni.uMoss.value.setHex(np.mossCol); uni.uWaterDeep.value.setHex(np.waterDeep); uni.uWaterRim.value.setHex(np.waterRim);
      uni.uMapleTip.value.setHex(np.mapleTip); uni.uMapleBase.value.setHex(np.mapleBase); uni.uGinkgoTip.value.setHex(np.ginkgoTip); uni.uGinkgoBase.value.setHex(np.ginkgoBase);
      uni.uTop.value.setHex(np.skyTop); uni.uHor.value.setHex(np.skyHor); uni.uSunDir.value.fromArray(np.sunDir); uni.uSunCol.value.setHex(np.sunCol); uni.uStarAmt.value = np.starAmt;
    }
    mtUni.uMoteAmt.value = np.moteAmt; mtUni.uMapleTip.value.setHex(np.mapleTip); mtUni.uGinkgoTip.value.setHex(np.ginkgoTip); mtUni.uSunCol.value.setHex(np.sunCol);
    return true;
  }
  update({});
  return { group, update, setTheme, dispose: () => { disposed = true; for (const tx of ownedTextures) tx.dispose(); ownedTextures.clear(); } };
}
