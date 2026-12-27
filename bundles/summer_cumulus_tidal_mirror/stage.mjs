/**
 * data/stages/js_stages/summer_cumulus_tidal_mirror.mjs
 * 盛夏 · 入道云碧海镜滩（SUMMER · CUMULUS TIDAL MIRROR · StageHost SDK v1.2 · 纯自然零建筑）
 * 融合新海诚《天气之子》巨型入道云（积雨云）与宫崎骏浅海镜滩美学：
 * - 地面 (SummerTidalShoalMirror): Y=0 浅潮镜面珊瑚沙洲（双层动态 Voronoi 水波焦散 + 潮汐蕾丝白沫 + 天空之镜菲涅尔倒影 + 翡翠碧海碎钻波光）
 * - 层 1 (SummerTidalWaveSparks): 7,200 片真 3D 立体潮浪微沫、海风夏瓣与夏夜流萤（InstancedMesh 零 CPU 遮挡）
 * - 层 2 (SummerOceanGlintsAndFireflies): 24,000 颗海面碎钻光点、海雾微尘与暖绿夏夜萤火虫
 */
export const STAGE_META = {
  id: 'summer_cumulus_tidal_mirror', title: '盛夏 · 入道云碧海镜滩 (SUMMER · CUMULUS TIDAL MIRROR)',
  engine: 'vmd_stage_module_v1', topology: 'open_horizon', deck_radius_m: 4.6,
  safe_camera_yaw_deg: [-180, 180], recommended_camera_dist_m: [3.6, 9.4], default_theme: 'nyuudougumo_noon', pmrem_preset: 'lotus'
};
const THEMES = {
  nyuudougumo_noon: {
    skyTop: 0x1e66b8, skyHor: 0xb6dcf0, sandLight: 0xd8cdb8, sandShadow: 0x7b8f8c,
    shallowCol: 0x2eb6b8, deepCol: 0x0d4f78, foamCol: 0xf4fbff, causticCol: 0x9cf4ee,
    sunDir: [0.32, 0.44, 0.84], sunCol: 0xfffaf0, fireflyAmt: 0.14, starAmt: 0.0
  },
  coral_summer_dusk: {
    skyTop: 0x3b4880, skyHor: 0xf0a682, sandLight: 0xd0a894, sandShadow: 0x5c4654,
    shallowCol: 0x4e7a8c, deepCol: 0x1b2b4e, foamCol: 0xffe8da, causticCol: 0xffc494,
    sunDir: [0.22, 0.18, 0.96], sunCol: 0xffc084, fireflyAmt: 0.52, starAmt: 0.16
  },
  starry_firefly_tide: {
    skyTop: 0x07122b, skyHor: 0x1c345c, sandLight: 0x263a52, sandShadow: 0x0c182a,
    shallowCol: 0x103454, deepCol: 0x06142a, foamCol: 0x9ec4e8, causticCol: 0x4ca6d8,
    sunDir: [-0.26, 0.42, 0.87], sunCol: 0xb4d8ff, fireflyAmt: 0.96, starAmt: 0.92
  }
};
const PANO_KEYS = ['nyuudougumo_noon', 'coral_summer_dusk', 'starry_firefly_tide'], _PRELOADED_IMGS = {};
const _hasTheme = (k) => typeof k === 'string' && Object.prototype.hasOwnProperty.call(THEMES, k);
function _resolvePanoUrl(key) {
  const custom = typeof globalThis !== 'undefined' && globalThis.__SUMMER_TIDAL_PANO_URLS;
  if (custom && custom[key]) return custom[key];
  try { return new URL('./textures/summer_tidal_pano_' + key + '.jpg', import.meta.url).href; } catch (_) { return ''; }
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
function _buildOceanNoise(THREE, rng) {
  const N = 128, mask = N - 1, g0 = new Float32Array(N * N), g1 = new Float32Array(N * N); for (let i = 0; i < N * N; i++) { g0[i] = rng(); g1[i] = rng(); }
  const bilerp = (arr, fx, fy, per) => { const x0 = ((Math.floor(fx) % per) + per) % per, y0 = ((Math.floor(fy) % per) + per) % per, x1 = (x0 + 1) % per, y1 = (y0 + 1) % per, tx = fx - Math.floor(fx), ty = fy - Math.floor(fy), u = tx * tx * (3 - 2 * tx), v = ty * ty * (3 - 2 * ty); return (arr[y0 * N + x0] * (1 - u) + arr[y0 * N + x1] * u) * (1 - v) + (arr[y1 * N + x0] * (1 - u) + arr[y1 * N + x1] * u) * v; };
  const hBuf = new Float32Array(N * N), pBuf = new Float32Array(N * N);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const u = x / N, v = y / N, idx = y * N + x; hBuf[idx] = bilerp(g0, u * 4, v * 4, 4) * 0.52 + bilerp(g0, u * 10 + 1.5, v * 10 + 2.3, 10) * 0.30 + bilerp(g1, u * 22, v * 22, 22) * 0.18; pBuf[idx] = bilerp(g1, u * 6 + 1.1, v * 6 + 2.7, 6) * 0.58 + bilerp(g0, u * 14 + 3.2, v * 14 + 0.8, 14) * 0.42; }
  const nData = new Uint8Array(N * N * 4);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const idx = y * N + x, dx = (hBuf[y * N + ((x + 1) & mask)] - hBuf[y * N + ((x - 1) & mask)]) * 2.5, dz = (hBuf[((y + 1) & mask) * N + x] - hBuf[((y - 1) & mask) * N + x]) * 2.5; nData[idx * 4] = Math.max(0, Math.min(255, Math.round(hBuf[idx] * 255))); nData[idx * 4 + 1] = Math.max(0, Math.min(255, Math.round((0.5 + dx * 0.5) * 255))); nData[idx * 4 + 2] = Math.max(0, Math.min(255, Math.round((0.5 + dz * 0.5) * 255))); nData[idx * 4 + 3] = Math.max(0, Math.min(255, Math.round(pBuf[idx] * 255))); }
  const noiseTex = new THREE.DataTexture(nData, N, N, THREE.RGBAFormat); noiseTex.wrapS = noiseTex.wrapT = THREE.RepeatWrapping; noiseTex.generateMipmaps = true; noiseTex.minFilter = THREE.LinearMipmapLinearFilter; noiseTex.magFilter = THREE.LinearFilter; noiseTex.needsUpdate = true;
  const BN = 64, bData = new Uint8Array(BN * BN * 4);
  for (let y = 0; y < BN; y++) for (let x = 0; x < BN; x++) { const ig = (52.9829189 * ((0.06711056 * x + 0.00583715 * y) % 1.0)) % 1.0, v = Math.max(0, Math.min(255, Math.round(((ig + (rng() - 0.5) * 0.16 + 1.0) % 1.0) * 255))), o = (y * BN + x) * 4; bData[o] = v; bData[o + 1] = v; bData[o + 2] = v; bData[o + 3] = 255; }
  const blueTex = new THREE.DataTexture(bData, BN, BN, THREE.RGBAFormat); blueTex.wrapS = blueTex.wrapT = THREE.RepeatWrapping; blueTex.minFilter = THREE.NearestFilter; blueTex.magFilter = THREE.NearestFilter; blueTex.needsUpdate = true;
  return { noiseTex, blueTex };
}
function shoalHeightJS(x, z) {
  const r = Math.hypot(x, z); if (r <= 4.72) return 0.0;
  const t = Math.min(1.0, Math.max(0.0, (r - 4.72) / 3.8));
  return -0.055 * (t * t * (3.0 - 2.0 * t));
}
const GLSL_COMMON = `
  float sat(float v) { return clamp(v, 0.0, 1.0); }
  mat2 rot2(float a) { float c = cos(a), s = sin(a); return mat2(c, s, -s, c); }
  vec2 panoUV(vec3 d) { vec3 n = normalize(d); return vec2(fract(-atan(n.x, n.z) * 0.159154943 + 0.5), clamp((n.y + 0.055) / 0.505, 0.004, 0.996)); }
  vec3 softShoulder(vec3 x) { return x / (vec3(1.0) + 0.22 * x); }
  // 动态双层 Voronoi 水波光学焦散（浅海折射亮网）
  vec2 hash22(vec2 p) { p = vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3))); return fract(sin(p) * 43758.5453); }
  float voronoiCaustic(vec2 uv, float t) {
    vec2 g = floor(uv), f = fract(uv); float md = 8.0, md2 = 8.0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
      vec2 nb = vec2(float(x), float(y)), o = hash22(g + nb);
      o = 0.5 + 0.42 * sin(t * 1.15 + 6.2831 * o);
      float d = length(nb + o - f);
      if (d < md) { md2 = md; md = d; } else if (d < md2) { md2 = d; }
    }
    return pow(sat(1.0 - (md2 - md) * 2.15), 2.8);
  }`;
const SKY_VERT = `varying vec3 vDir; void main() { vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;
const SKY_FRAG = `
  uniform sampler2D uPano, uBlue; uniform float uHasPano, uTime, uClimax, uStarAmt; uniform vec3 uTop, uHor, uSunDir, uSunCol; varying vec3 vDir;
  float h31(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); } ${GLSL_COMMON}
  void main() {
    vec3 d = normalize(vDir), L = normalize(uSunDir); float sunDot = sat(dot(d, L)), h = max(0.0, d.y);
    vec3 fallback = mix(uHor, uTop, 1.0 - exp(-h * 2.8)) + uSunCol * (0.20 * pow(sunDot, 6.0) * exp(-h * 2.8));
    vec3 panoCol = mix(uHor, mix(texture2D(uPano, panoUV(d)).rgb, uTop, smoothstep(0.36, 0.54, d.y)), smoothstep(-0.07, 0.01, d.y));
    // 远海地平线水汽柔雾（让入道云远在海天尽头，无贴图硬边）
    float seaMist = exp(-abs(d.y - 0.015) * 14.0) * 0.28;
    vec3 col = mix(mix(fallback, panoCol, uHasPano), uHor, seaMist) + uSunCol * (0.04 + 0.06 * uClimax) * pow(sunDot, 12.0) * smoothstep(-0.03, 0.42, d.y) * (1.0 - 0.5 * uStarAmt);
    if (uStarAmt > 0.01) {
      vec3 sp = d * 146.0, cell = floor(sp), fr = fract(sp) - 0.5; float rnd = h31(cell);
      col += vec3(0.95, 0.98, 1.0) * step(0.984, rnd) * exp(-dot(fr, fr) * 48.0) * smoothstep(0.14, 0.48, d.y) * (0.55 + 0.45 * sin(uTime * 1.9 + rnd * 85.0)) * uStarAmt;
      // 夏夜微亮银河斜带
      float mw = exp(-pow((d.x * 0.72 - d.y * 0.52 + 0.14) * 3.8, 2.0)) * smoothstep(0.10, 0.44, d.y) * uStarAmt;
      col += vec3(0.16, 0.24, 0.42) * mw * 0.55;
    }
    gl_FragColor = vec4(clamp(col + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`;
const WATER_VERT = `varying vec3 vPos, vWorldPos; varying float vCamDist;
  void main() { vPos = position; vec4 wp = modelMatrix * vec4(position, 1.0); vWorldPos = wp.xyz; vec4 mv = viewMatrix * wp; vCamDist = length(mv.xyz) / max(0.001, length(modelMatrix[0].xyz)); gl_Position = projectionMatrix * mv; }`;
const WATER_FRAG = `
  uniform sampler2D uPano, uNoise, uBlue; uniform float uHasPano, uTime, uClimax, uWind, uStarAmt;
  uniform vec3 uSandLight, uSandShadow, uShallow, uDeep, uFoam, uCaustic, uTop, uHor, uSunDir, uSunCol;
  varying vec3 vPos, vWorldPos; varying float vCamDist; ${GLSL_COMMON}
  void main() {
    vec2 p = vPos.xz; float rad = length(p); vec3 vRay = normalize(vWorldPos - cameraPosition), L = normalize(uSunDir);
    vec4 n0 = texture2D(uNoise, p * 0.14 + vec2(uTime * 0.015, -uTime * 0.012));
    vec4 n1 = texture2D(uNoise, p * 0.48 + vec2(-uTime * 0.025, uTime * 0.020));
    float swellPhase = rad * 1.35 - uTime * (1.25 + 0.45 * uWind) + (n0.r - 0.5) * 2.4;
    float shoalDepth = smoothstep(3.2, 13.5, rad + (n0.a - 0.5) * 1.6);
    // 1. 浅海细浪法线（内圈平滑如天空之镜，外圈生出柔和海风微澜）
    vec2 wFlow1 = p * 0.42 + vec2(uTime * 0.055, -uTime * 0.038), wFlow2 = rot2(0.78) * p * 0.96 + vec2(-uTime * 0.042, -uTime * 0.062);
    vec2 wn = ((texture2D(uNoise, wFlow1).gb - 0.5) * 0.56 + (texture2D(uNoise, wFlow2).gb - 0.5) * 0.44) * mix(0.065, 0.34, shoalDepth) * (0.75 + 0.45 * uWind);
    vec3 N = normalize(vec3(-wn.x, 1.0, -wn.y)), refR = reflect(vRay, N); refR.y = abs(refR.y) + 0.018;
    // 2. 浅潮珊瑚白沙底纹 + 有机波浪域扭曲双层 Voronoi 色散光学焦散网
    float sandRipple = 0.5 + 0.5 * sin(p.x * 4.4 + p.y * 2.9 + n0.r * 5.8 + n1.a * 2.2);
    vec3 sandBase = mix(uSandShadow, uSandLight, 0.44 + 0.38 * sandRipple + 0.18 * n1.r) * (0.68 + 0.38 * sat(dot(vec3(0.0, 1.0, 0.0), L)));
    vec2 warp = (texture2D(uNoise, p * 0.24 + vec2(uTime * 0.04, -uTime * 0.03)).gb - 0.5) * 1.45 + wn * 2.2;
    vec2 cw = p * 1.38 + warp;
    float cR = voronoiCaustic(cw + vec2(0.035, 0.015), uTime * 0.95) * 0.58 + voronoiCaustic(rot2(0.68) * (cw * 1.42) + vec2(0.02, -0.02), -uTime * 0.82) * 0.48;
    float cG = voronoiCaustic(cw, uTime * 0.95) * 0.58 + voronoiCaustic(rot2(0.68) * (cw * 1.42), -uTime * 0.82) * 0.48;
    float cB = voronoiCaustic(cw - vec2(0.035, 0.015), uTime * 0.95) * 0.58 + voronoiCaustic(rot2(0.68) * (cw * 1.42) - vec2(0.02, -0.02), -uTime * 0.82) * 0.48;
    vec3 causticRGB = pow(vec3(cR, cG, cB), vec3(1.35)) * (1.0 - shoalDepth * 0.84) * (1.0 - smoothstep(9.5, 15.5, rad));
    vec3 seabedLit = sandBase + uCaustic * causticRGB * (0.58 + 0.30 * uClimax) * mix(vec3(1.0), uSunCol, 0.58);
    // 3. 浅绿松石 -> 深钴蓝 Beer-Lambert 水色吸收 + 天空之镜入道云倒影
    vec3 waterTint = mix(uShallow, uDeep, smoothstep(0.18, 0.95, shoalDepth));
    vec3 bodyCol = mix(seabedLit, waterTint, smoothstep(0.05, 0.78, shoalDepth));
    float fres = 0.05 + 0.89 * pow(1.0 - sat(dot(-vRay, N)), 3.8);
    vec3 reflSky = mix(mix(uHor, uTop, sat(refR.y * 1.35)), texture2D(uPano, panoUV(refR)).rgb, uHasPano * 0.92);
    vec3 col = mix(bodyCol, reflSky, clamp(fres * mix(0.84, 0.94, shoalDepth) + (1.0 - shoalDepth) * 0.24, 0.0, 0.94));
    // 4. 呼吸潮汐蕾丝白沫（温柔轻拍沙洲外缘 R ∈ [4.4, 7.6]m）
    float tideBand = smoothstep(4.2, 5.1, rad + (n0.r - 0.5) * 0.9) * (1.0 - smoothstep(6.2, 8.6, rad + (n0.a - 0.5) * 1.2));
    float foamWave = pow(sat(0.5 + 0.5 * sin(swellPhase)), 3.2);
    float lace = smoothstep(0.34, 0.72, texture2D(uNoise, p * 1.75 + wn * 2.0).a * 0.62 + n1.r * 0.38);
    float foamMask = tideBand * foamWave * lace * 0.82;
    col = mix(col, uFoam * (0.86 + 0.16 * sat(dot(N, L))) * mix(vec3(1.0), uSunCol, 0.45), foamMask);
    // 5. 盛夏碎钻波光（Kira-Kira 太阳/星河高光道）
    float glit = pow(sat(dot(normalize(refR), L)), 140.0) * (1.45 + 0.65 * uClimax) * fres;
    float microSpark = pow(sat(dot(normalize(refR), L)), 38.0) * smoothstep(0.72, 0.94, n1.a) * 0.75 * shoalDepth;
    col += uSunCol * (glit + microSpark);
    vec3 horizonTarget = mix(uHor, texture2D(uPano, panoUV(vRay)).rgb, uHasPano);
    float airFade = clamp(smoothstep(18.0, 37.0, rad) + (1.0 - exp(-0.00044 * vCamDist * vCamDist)) * 0.40, 0.0, 1.0);
    gl_FragColor = vec4(clamp(mix(softShoulder(col), horizonTarget, airFade) + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`;
const SPARK3D_VERT = `
  attribute vec4 aOffset, aParams; uniform float uTime, uClimax, uWind, uFirefly;
  varying vec2 vUV; varying float vSeed, vKind, vCamDist, vRad, vPulse; varying vec3 vWorldPos, vNormalW; ${GLSL_COMMON}
  mat3 rotAxis(vec3 ax, float a) {
    ax = normalize(ax); float s = sin(a), c = cos(a), oc = 1.0 - c;
    return mat3(oc*ax.x*ax.x+c, oc*ax.x*ax.y-ax.z*s, oc*ax.z*ax.x+ax.y*s, oc*ax.x*ax.y+ax.z*s, oc*ax.y*ax.y+c, oc*ax.y*ax.z-ax.x*s, oc*ax.z*ax.x-ax.y*s, oc*ax.y*ax.z+ax.x*s, oc*ax.z*ax.z+c);
  }
  void main() {
    vUV = uv; vSeed = aParams.x; vKind = aParams.w; float sc = aOffset.w; vec3 baseP = aOffset.xyz;
    float t = uTime * (0.72 + 0.46 * vSeed); vec3 worldCenter = baseP; mat3 rotM = mat3(1.0);
    if (vKind < 0.5) {
      // 仅平贴浅滩与外海浪脊的微细海沫晶簇（彻底净空盛夏蓝天，无空中贴片纸屑）
      float r = length(baseP.xz), ang = atan(baseP.z, baseP.x);
      float drift = sin(r * 1.15 - uTime * (1.1 + 0.4 * uWind) + vSeed * 6.28) * 0.18;
      worldCenter = vec3(cos(ang) * (r + drift), baseP.y + 0.006, sin(ang) * (r + drift));
      rotM = rotAxis(vec3(0.0, 1.0, 0.0), vSeed * 6.283 + uTime * 0.12) * rotAxis(vec3(1.0, 0.0, 0.0), -1.5708);
      vPulse = 0.55 + 0.45 * sin(uTime * 1.6 + vSeed * 21.0);
    } else {
      // 平贴浅潮浪线的真 3D 白色海沫星簇 / 随潮起伏
      float r = length(baseP.xz), ang = atan(baseP.z, baseP.x);
      float tidePush = sin(r * 1.35 - uTime * (1.25 + 0.45 * uWind)) * 0.22;
      worldCenter = vec3(cos(ang) * (r + tidePush), baseP.y + 0.008 + max(0.0, tidePush) * 0.03, sin(ang) * (r + tidePush));
      rotM = rotAxis(vec3(0.0, 1.0, 0.0), vSeed * 6.283 + uTime * 0.15) * rotAxis(vec3(1.0, 0.0, 0.0), -1.5708);
      vPulse = 0.65 + 0.35 * sin(r * 1.35 - uTime * 1.25 + vSeed * 6.28);
    }
    vec3 localV = rotM * (position * sc); vec3 localN = normalize(rotM * normal);
    vec4 wp = modelMatrix * vec4(worldCenter + localV, 1.0); vWorldPos = wp.xyz;
    vNormalW = normalize(mat3(modelMatrix) * localN); vRad = length(worldCenter.xz);
    vec4 mv = viewMatrix * wp; vCamDist = length(mv.xyz) / max(0.001, length(modelMatrix[0].xyz));
    gl_Position = projectionMatrix * mv;
  }`;
const SPARK3D_FRAG = `
  uniform sampler2D uPano, uBlue; uniform float uHasPano, uFirefly;
  uniform vec3 uFoam, uCaustic, uHor, uSunDir, uSunCol;
  varying vec2 vUV; varying float vSeed, vKind, vCamDist, vRad, vPulse; varying vec3 vWorldPos, vNormalW; ${GLSL_COMMON}
  void main() {
    if (vCamDist < 0.85) discard;
    float r = length(vUV); float sdf = r - (vKind < 0.5 ? 0.72 : (0.64 + 0.24 * cos(atan(vUV.y, vUV.x) * 3.0 + vSeed * 6.28)));
    float aa = max(0.025, fwidth(sdf) * 1.2); if (sdf > aa * 0.35) discard;
    vec3 vRay = normalize(vWorldPos - cameraPosition), L = normalize(uSunDir);
    vec3 col;
    if (vKind < 0.5) {
      vec3 N = normalize(gl_FrontFacing ? vNormalW : -vNormalW);
      float ndl = sat(dot(N, L) * 0.55 + 0.45);
      col = mix(uCaustic, uFoam, 0.82) * (0.80 + 0.26 * ndl) * mix(vec3(1.0), uSunCol, 0.45);
    } else {
      vec3 N = normalize(gl_FrontFacing ? vNormalW : -vNormalW);
      float ndl = sat(dot(N, L) * 0.55 + 0.45);
      col = mix(uCaustic, uFoam, 0.76) * (0.82 + 0.28 * ndl) * mix(vec3(1.0), uSunCol, 0.45);
    }
    vec3 horizonTarget = mix(uHor, texture2D(uPano, panoUV(vRay)).rgb, uHasPano);
    float fade = clamp(smoothstep(16.0, 26.0, vRad) + (1.0 - exp(-0.00042 * vCamDist * vCamDist)) * 0.35, 0.0, 1.0);
    gl_FragColor = vec4(clamp(mix(softShoulder(col), horizonTarget, fade) + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`;
const GLINT_VERT = `
  attribute float aSeed, aSize, aKind; uniform float uTime, uClimax, uWind, uFirefly;
  varying float vAlpha, vKind, vSeed, vTwinkle; ${GLSL_COMMON}
  void main() {
    vKind = aKind; vSeed = aSeed; vec3 p = position;
    if (aKind < 0.5) {
      // 海面碎钻高光点（随海浪频闪）
      vTwinkle = pow(0.5 + 0.5 * sin(uTime * (2.6 + 3.2 * aSeed) + p.x * 1.4 + p.z * 0.9), 4.0);
    } else if (aKind < 1.5) {
      // 夏夜暖绿萤火虫低空漫游（白昼隐身不挡入道云，黄昏与夏夜在水面低空柔光闪烁）
      p.y += sin(uTime * (0.85 + 0.75 * aSeed) + aSeed * 25.0) * 0.35;
      p.x += cos(uTime * 0.48 + aSeed * 19.0) * 0.55;
      vTwinkle = (0.35 + 0.65 * sin(uTime * (1.8 + 1.4 * aSeed) + aSeed * 41.0)) * smoothstep(0.20, 0.85, uFirefly);
    } else {
      // 极轻柔海风微雾（不遮蔽澄澈夏空）
      p.x = mod(p.x + uTime * (0.24 + 0.36 * uWind) + 12.0, 24.0) - 12.0;
      vTwinkle = (0.45 + 0.45 * sin(uTime * 1.1 + aSeed * 17.0)) * 0.22;
    }
    vec4 mv = modelViewMatrix * vec4(p, 1.0); float ws = max(0.001, length(modelMatrix[0].xyz)), camD = length(mv.xyz) / ws;
    float nearF = (aKind > 1.5) ? smoothstep(1.2, 2.8, camD) : smoothstep(2.0, 4.2, camD);
    vAlpha = nearF * (1.0 - smoothstep(24.0, 38.0, camD)) * vTwinkle * (aKind > 1.5 ? 0.28 : 0.88);
    gl_PointSize = clamp(aSize * ws * (1150.0 / max(1.8, -mv.z)), 2.0, (aKind > 1.5) ? 38.0 : ((aKind > 0.5) ? 16.0 : 12.0));
    gl_Position = projectionMatrix * mv;
  }`;
const GLINT_FRAG = `
  uniform vec3 uSunCol, uCaustic; uniform float uFirefly; varying float vAlpha, vKind, vSeed, vTwinkle;
  void main() {
    vec2 uv = (gl_PointCoord - 0.5) * 2.0; float r2 = dot(uv, uv); if (r2 > 1.0) discard;
    if (vKind < 0.5) {
      // 四芒星海面碎钻反光
      float star = exp(-abs(uv.x) * 8.0 - abs(uv.y) * 2.2) + exp(-abs(uv.y) * 8.0 - abs(uv.x) * 2.2) + exp(-r2 * 6.5);
      gl_FragColor = vec4(mix(uSunCol, vec3(1.0), 0.55), clamp(star * 0.55 * vAlpha, 0.0, 0.94)); return;
    }
    if (vKind < 1.5) {
      vec3 ff = mix(uCaustic, vec3(0.86, 1.0, 0.52), 0.55 + 0.45 * uFirefly);
      gl_FragColor = vec4(ff, clamp(exp(-r2 * 4.2) * (1.0 - r2) * vAlpha, 0.0, 0.92)); return;
    }
    gl_FragColor = vec4(mix(uSunCol, vec3(0.95, 0.98, 1.0), 0.5), clamp(pow(max(0.0, 1.0 - r2), 1.9) * vAlpha, 0.0, 0.34));
  }`;
function _buildSparkQuadGeo(THREE) {
  const w = 0.022, h = 0.024, cup = 0.005;
  const pts = [[0, 0, 0, 0, 0], [-w, -h, cup, -1, -1], [w, -h, cup, 1, -1], [w, h, -cup * 0.3, 1, 1], [-w, h, -cup * 0.3, -1, 1]];
  const pos = [], uvs = [];
  for (const [a, b, c] of [[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 1]]) for (const i of [a, b, c]) { pos.push(pts[i][0], pts[i][1], pts[i][2]); uvs.push(pts[i][3], pts[i][4]); }
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos), 3));
  geo.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(uvs), 2)); geo.computeVertexNormals(); return geo;
}
export function createStage(kit, opts = {}) {
  const { THREE } = kit, rng = kit.rng(opts.seed ?? 2026);
  let themeKey = _hasTheme(opts.theme) ? opts.theme : STAGE_META.default_theme, disposed = false;
  const pal = THEMES[themeKey], group = new THREE.Group(); group.name = 'SummerCumulusTidalMirrorShoal';
  const { noiseTex, blueTex } = _buildOceanNoise(THREE, kit.rng((opts.seed ?? 2026) ^ 0x4c91));
  const fallbackTex = new THREE.DataTexture(new Uint8Array([154, 198, 224, 255]), 1, 1, THREE.RGBAFormat); fallbackTex.needsUpdate = true;
  const ownedTextures = new Set([noiseTex, blueTex, fallbackTex]), panoTextures = {}, panoReady = {};
  const ensurePanoTex = (k) => {
    if (panoTextures[k]) return panoTextures[k];
    if (_PRELOADED_IMGS[k]) { const tx = new THREE.Texture(_PRELOADED_IMGS[k]); tx.wrapS = THREE.RepeatWrapping; tx.wrapT = THREE.ClampToEdgeWrapping; tx.minFilter = THREE.LinearFilter; tx.magFilter = THREE.LinearFilter; tx.needsUpdate = true; ownedTextures.add(tx); panoTextures[k] = tx; panoReady[k] = 1.0; return tx; }
    panoTextures[k] = fallbackTex; panoReady[k] = 0.0;
    if (typeof Image !== 'undefined') { const u = _resolvePanoUrl(k); if (u) { const im = new Image(); im.crossOrigin = 'anonymous'; im.onload = () => { if (disposed) return; const tx = new THREE.Texture(im); tx.wrapS = THREE.RepeatWrapping; tx.wrapT = THREE.ClampToEdgeWrapping; tx.minFilter = THREE.LinearFilter; tx.magFilter = THREE.LinearFilter; tx.needsUpdate = true; ownedTextures.add(tx); panoTextures[k] = tx; panoReady[k] = 1.0; if (themeKey === k) for (const uObj of [skyUni, watUni, spkUni]) { uObj.uPano.value = tx; uObj.uHasPano.value = 1.0; } }; im.onerror = () => {}; im.src = u; } }
    return panoTextures[k];
  };
  for (const k of PANO_KEYS) ensurePanoTex(k);
  const initTex = panoTextures[themeKey], initHas = panoReady[themeKey] || 0.0;
  const mkBaseUni = () => ({
    uPano: { value: initTex }, uNoise: { value: noiseTex }, uBlue: { value: blueTex }, uHasPano: { value: initHas }, uTime: { value: 0 }, uClimax: { value: 0 }, uWind: { value: 0.48 },
    uSandLight: { value: new THREE.Color(pal.sandLight) }, uSandShadow: { value: new THREE.Color(pal.sandShadow) },
    uShallow: { value: new THREE.Color(pal.shallowCol) }, uDeep: { value: new THREE.Color(pal.deepCol) },
    uFoam: { value: new THREE.Color(pal.foamCol) }, uCaustic: { value: new THREE.Color(pal.causticCol) },
    uTop: { value: new THREE.Color(pal.skyTop) }, uHor: { value: new THREE.Color(pal.skyHor) },
    uSunDir: { value: new THREE.Vector3().fromArray(pal.sunDir) }, uSunCol: { value: new THREE.Color(pal.sunCol) },
    uFirefly: { value: pal.fireflyAmt }, uStarAmt: { value: pal.starAmt }
  });
  const skyUni = mkBaseUni();
  group.add(new THREE.Mesh(new THREE.SphereGeometry(48.5, 40, 22), new THREE.ShaderMaterial({ uniforms: skyUni, vertexShader: SKY_VERT, fragmentShader: SKY_FRAG, side: THREE.BackSide, depthWrite: false })));
  const watUni = mkBaseUni(), terGeo = new THREE.PlaneGeometry(80.0, 80.0, 126, 126); terGeo.rotateX(-Math.PI * 0.5);
  const tPos = terGeo.attributes.position; for (let i = 0; i < tPos.count; i++) tPos.setY(i, shoalHeightJS(tPos.getX(i), tPos.getZ(i)));
  terGeo.computeVertexNormals();
  const waterMesh = new THREE.Mesh(terGeo, new THREE.ShaderMaterial({ uniforms: watUni, vertexShader: WATER_VERT, fragmentShader: WATER_FRAG }));
  waterMesh.name = 'SummerTidalShoalMirror'; group.add(waterMesh);
  const AIR_N = 3600, FOAM_N = 3600, SPK_N = AIR_N + FOAM_N;
  const sGeo = _buildSparkQuadGeo(THREE), aOff = new Float32Array(SPK_N * 4), aPar = new Float32Array(SPK_N * 4);
  for (let i = 0; i < SPK_N; i++) {
    const isAir = i < AIR_N, seed = rng();
    if (isAir) {
      const rad = 5.4 + Math.pow(rng(), 0.82) * 14.5, ang = rng.range(-Math.PI, Math.PI), px = Math.cos(ang) * rad, pz = Math.sin(ang) * rad;
      aOff[i * 4] = px; aOff[i * 4 + 1] = shoalHeightJS(px, pz); aOff[i * 4 + 2] = pz; aOff[i * 4 + 3] = rng.range(0.55, 1.15);
      aPar[i * 4] = seed; aPar[i * 4 + 1] = 0.0; aPar[i * 4 + 2] = 0.0; aPar[i * 4 + 3] = 0.0;
    } else {
      const rad = 4.35 + Math.pow(rng(), 0.72) * 4.4, ang = rng.range(-Math.PI, Math.PI), px = Math.cos(ang) * rad, pz = Math.sin(ang) * rad;
      aOff[i * 4] = px; aOff[i * 4 + 1] = shoalHeightJS(px, pz); aOff[i * 4 + 2] = pz; aOff[i * 4 + 3] = rng.range(0.85, 1.85);
      aPar[i * 4] = seed; aPar[i * 4 + 1] = 0.0; aPar[i * 4 + 2] = 0.0; aPar[i * 4 + 3] = 1.0;
    }
  }
  sGeo.setAttribute('aOffset', new THREE.InstancedBufferAttribute(aOff, 4)); sGeo.setAttribute('aParams', new THREE.InstancedBufferAttribute(aPar, 4));
  const spkUni = mkBaseUni(), spkInst = new THREE.InstancedMesh(sGeo, new THREE.ShaderMaterial({
    uniforms: spkUni, vertexShader: SPARK3D_VERT, fragmentShader: SPARK3D_FRAG, side: THREE.DoubleSide, transparent: false, depthWrite: true, extensions: { derivatives: true }
  }), SPK_N);
  spkInst.name = 'SummerTidalWaveSparks'; spkInst.frustumCulled = false;
  const dummy = new THREE.Object3D();
  for (let i = 0; i < SPK_N; i++) { const a = (i / SPK_N) * Math.PI * 2; dummy.position.set(Math.cos(a) * 3.6, 0.002, Math.sin(a) * 3.6); dummy.scale.setScalar(0.001); dummy.updateMatrix(); spkInst.setMatrixAt(i, dummy.matrix); }
  spkInst.instanceMatrix.needsUpdate = true; group.add(spkInst);
  const GLINT_N = 14000, FF_N = 6000, MIST_N = 4000, TOT_G = GLINT_N + FF_N + MIST_N;
  const gPos = new Float32Array(TOT_G * 3), gSeed = new Float32Array(TOT_G), gSize = new Float32Array(TOT_G), gKind = new Float32Array(TOT_G);
  for (let i = 0; i < TOT_G; i++) {
    if (i < GLINT_N) { const rad = 5.2 + Math.pow(rng(), 0.95) * 24.5, ang = rng.range(-Math.PI, Math.PI), px = Math.sin(ang) * rad, pz = Math.cos(ang) * rad; gPos[i * 3] = px; gPos[i * 3 + 1] = shoalHeightJS(px, pz) + 0.03; gPos[i * 3 + 2] = pz; gSize[i] = rng.range(0.038, 0.088); gKind[i] = 0.0; }
    else if (i < GLINT_N + FF_N) { const rad = 2.6 + Math.pow(rng(), 0.82) * 16.0, ang = rng.range(-Math.PI, Math.PI); gPos[i * 3] = Math.sin(ang) * rad; gPos[i * 3 + 1] = rng.range(0.22, 2.8); gPos[i * 3 + 2] = Math.cos(ang) * rad; gSize[i] = rng.range(0.032, 0.072); gKind[i] = 1.0; }
    else { gPos[i * 3] = rng.range(-12.0, 12.0); gPos[i * 3 + 1] = rng.range(0.4, 5.2); gPos[i * 3 + 2] = rng.range(-4.0, 16.0); gSize[i] = rng.range(0.08, 0.16); gKind[i] = 2.0; }
    gSeed[i] = rng();
  }
  const gGeo = new THREE.BufferGeometry(); gGeo.setAttribute('position', new THREE.BufferAttribute(gPos, 3));
  gGeo.setAttribute('aSeed', new THREE.BufferAttribute(gSeed, 1)); gGeo.setAttribute('aSize', new THREE.BufferAttribute(gSize, 1)); gGeo.setAttribute('aKind', new THREE.BufferAttribute(gKind, 1));
  const gltUni = { uTime: { value: 0 }, uClimax: { value: 0 }, uWind: { value: 0.48 }, uFirefly: { value: pal.fireflyAmt }, uSunCol: { value: new THREE.Color(pal.sunCol) }, uCaustic: { value: new THREE.Color(pal.causticCol) } };
  const gltPts = new THREE.Points(gGeo, new THREE.ShaderMaterial({ uniforms: gltUni, vertexShader: GLINT_VERT, fragmentShader: GLINT_FRAG, transparent: true, depthWrite: false }));
  gltPts.name = 'SummerOceanGlintsAndFireflies'; group.add(gltPts);
  function update(bus = {}) {
    const t = Number.isFinite(Number(bus.time)) ? Number(bus.time) : 0, climax = Number.isFinite(Number(bus.climax)) ? Math.max(0, Math.min(2, Number(bus.climax))) : 0;
    const mid = Number.isFinite(Number(bus.mid)) ? Math.max(0, Math.min(2, Number(bus.mid))) : 0.35, rawW = bus.wind !== undefined ? Number(bus.wind) : NaN;
    const wind = Number.isFinite(rawW) ? Math.max(0, Math.min(2, rawW)) : (0.42 + 0.46 * climax + 0.15 * mid);
    for (const uObj of [skyUni, watUni, spkUni, gltUni]) { uObj.uTime.value = t; uObj.uClimax.value = climax; if (uObj.uWind) uObj.uWind.value = wind; }
  }
  function setTheme(nextKey) {
    if (!_hasTheme(nextKey)) return false;
    themeKey = nextKey; const np = THEMES[themeKey], tx = ensurePanoTex(themeKey), has = panoReady[themeKey] || 0.0;
    for (const uni of [skyUni, watUni, spkUni]) {
      uni.uPano.value = tx; uni.uHasPano.value = has; uni.uSandLight.value.setHex(np.sandLight); uni.uSandShadow.value.setHex(np.sandShadow);
      uni.uShallow.value.setHex(np.shallowCol); uni.uDeep.value.setHex(np.deepCol); uni.uFoam.value.setHex(np.foamCol); uni.uCaustic.value.setHex(np.causticCol);
      uni.uTop.value.setHex(np.skyTop); uni.uHor.value.setHex(np.skyHor); uni.uSunDir.value.fromArray(np.sunDir); uni.uSunCol.value.setHex(np.sunCol);
      uni.uFirefly.value = np.fireflyAmt; uni.uStarAmt.value = np.starAmt;
    }
    gltUni.uFirefly.value = np.fireflyAmt; gltUni.uSunCol.value.setHex(np.sunCol); gltUni.uCaustic.value.setHex(np.causticCol);
    return true;
  }
  update({});
  return { group, update, setTheme, dispose: () => { disposed = true; for (const tx of ownedTextures) tx.dispose(); ownedTextures.clear(); } };
}
