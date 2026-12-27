/**
 * data/stages/js_stages/spring_blossom_meadow_sea.mjs
 * 春花落英谷 · AAA 双层 InstancedMesh 繁花海（连续弯曲草垫 + 有茎真 3D 杯状 SDF 镂空多物种花冠 + 远坡 LOD / 轻柔花雨）
 */
export const STAGE_META = {
  id: 'spring_blossom_meadow_sea', title: '春花落英谷 · 漫山真3D繁花海与三维涡旋花雨 (SPRING · BLOSSOM SEA)',
  engine: 'vmd_stage_module_v1', topology: 'arena_360', deck_radius_m: 4.6,
  safe_camera_yaw_deg: [-180, 180], recommended_camera_dist_m: [3.6, 9.4], default_theme: 'ivory_sakura', pmrem_preset: 'lotus'
};
const THEMES = {
  ivory_sakura: {
    skyTop: 0x5c90bc, skyHor: 0xb6c4be, turfTip: 0x86b85e, turfMid: 0x4f8242, turfRoot: 0x224420,
    blossomA: 0xfffaf6, blossomB: 0xffa6c4, blossomC: 0xffe47a, blossomD: 0xc6c8ff, petalCol: 0xffe0ea,
    stamenCol: 0xffc838, streamDeep: 0x3b667a, streamRim: 0xd6e8ee, fog: 0x98a8a2,
    sunDir: [0.30, 0.44, 0.85], sunCol: 0xfffaf0, firefly: 0.0, starAmt: 0.0
  },
  apricot_glow: {
    skyTop: 0x6b6f94, skyHor: 0xc89a84, turfTip: 0xbaa058, turfMid: 0x6a6434, turfRoot: 0x2c2816,
    blossomA: 0xfff6ea, blossomB: 0xffb49c, blossomC: 0xffdc7e, blossomD: 0xf2c6dc, petalCol: 0xffe0d0,
    stamenCol: 0xffbe3b, streamDeep: 0x52465c, streamRim: 0xffdcc4, fog: 0xb8907c,
    sunDir: [0.22, 0.20, 0.95], sunCol: 0xffd29c, firefly: 0.16, starAmt: 0.06
  },
  moonlit_blossom: {
    skyTop: 0x102242, skyHor: 0x324868, turfTip: 0x4e7670, turfMid: 0x264446, turfRoot: 0x0e1e24,
    blossomA: 0xf2f4ff, blossomB: 0xebc6dc, blossomC: 0xebe2c0, blossomD: 0xc2d6ff, petalCol: 0xf6ecf8,
    stamenCol: 0xf2d888, streamDeep: 0x12263e, streamRim: 0x96bce0, fog: 0x2e4462,
    sunDir: [-0.28, 0.42, 0.86], sunCol: 0xc8e0ff, firefly: 0.85, starAmt: 0.80
  }
};
const PANO_KEYS = ['ivory_sakura', 'apricot_glow', 'moonlit_blossom'], _PRELOADED_IMGS = {};
const PROBES = [[0, 0], [1.2, 1.2], [-1.2, 1.2], [1.2, -1.2], [-1.2, -1.2]];
const _hasTheme = (k) => typeof k === 'string' && Object.prototype.hasOwnProperty.call(THEMES, k);
function _nearProbe(x, z, pad) { for (let i = 0; i < PROBES.length; i++) if (Math.hypot(x - PROBES[i][0], z - PROBES[i][1]) < pad) return true; return false; }
function _resolvePanoUrl(key) {
  const custom = typeof globalThis !== 'undefined' && globalThis.__SPRING_FLOWER_PANO_URLS;
  if (custom && custom[key]) return custom[key];
  try { return new URL('./textures/spring_flower_pano_' + key + '.jpg', import.meta.url).href; } catch (_) { return ''; }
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
function _buildBlossomNoise(THREE, rng) {
  const N = 128, mask = N - 1, g0 = new Float32Array(N * N), g1 = new Float32Array(N * N); for (let i = 0; i < N * N; i++) { g0[i] = rng(); g1[i] = rng(); }
  const bilerp = (arr, fx, fy, per) => { const x0 = ((Math.floor(fx) % per) + per) % per, y0 = ((Math.floor(fy) % per) + per) % per, x1 = (x0 + 1) % per, y1 = (y0 + 1) % per, tx = fx - Math.floor(fx), ty = fy - Math.floor(fy), u = tx * tx * (3 - 2 * tx), v = ty * ty * (3 - 2 * ty); return (arr[y0 * N + x0] * (1 - u) + arr[y0 * N + x1] * u) * (1 - v) + (arr[y1 * N + x0] * (1 - u) + arr[y1 * N + x1] * u) * v; };
  const hBuf = new Float32Array(N * N), pBuf = new Float32Array(N * N);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const u = x / N, v = y / N, idx = y * N + x; hBuf[idx] = bilerp(g0, u * 4, v * 4, 4) * 0.54 + bilerp(g0, u * 10 + 1.1, v * 10 + 2.4, 10) * 0.30 + bilerp(g1, u * 20, v * 20, 20) * 0.16; pBuf[idx] = bilerp(g1, u * 5 + 1.9, v * 5 + 0.7, 5) * 0.62 + bilerp(g0, u * 12 + 3.1, v * 12 + 2.2, 12) * 0.38; }
  const turfData = new Uint8Array(N * N * 4);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const idx = y * N + x, dx = (hBuf[y * N + ((x + 1) & mask)] - hBuf[y * N + ((x - 1) & mask)]) * 2.2, dz = (hBuf[((y + 1) & mask) * N + x] - hBuf[((y - 1) & mask) * N + x]) * 2.2; turfData[idx * 4] = Math.max(0, Math.min(255, Math.round(hBuf[idx] * 255))); turfData[idx * 4 + 1] = Math.max(0, Math.min(255, Math.round((0.5 + dx * 0.5) * 255))); turfData[idx * 4 + 2] = Math.max(0, Math.min(255, Math.round((0.5 + dz * 0.5) * 255))); turfData[idx * 4 + 3] = Math.max(0, Math.min(255, Math.round(pBuf[idx] * 255))); }
  const turfTex = new THREE.DataTexture(turfData, N, N, THREE.RGBAFormat); turfTex.wrapS = turfTex.wrapT = THREE.RepeatWrapping; turfTex.generateMipmaps = true; turfTex.minFilter = THREE.LinearMipmapLinearFilter; turfTex.magFilter = THREE.LinearFilter; turfTex.needsUpdate = true;
  const BN = 64, blueData = new Uint8Array(BN * BN * 4);
  for (let y = 0; y < BN; y++) for (let x = 0; x < BN; x++) { const ig = (52.9829189 * ((0.06711056 * x + 0.00583715 * y) % 1.0)) % 1.0, v = Math.max(0, Math.min(255, Math.round(((ig + (rng() - 0.5) * 0.16 + 1.0) % 1.0) * 255))), o = (y * BN + x) * 4; blueData[o] = v; blueData[o + 1] = v; blueData[o + 2] = v; blueData[o + 3] = 255; }
  const blueTex = new THREE.DataTexture(blueData, BN, BN, THREE.RGBAFormat); blueTex.wrapS = blueTex.wrapT = THREE.RepeatWrapping; blueTex.minFilter = THREE.NearestFilter; blueTex.magFilter = THREE.NearestFilter; blueTex.needsUpdate = true;
  return { turfTex, blueTex };
}
function brookCenterJS(z) { return 1.65 * Math.sin(z * 0.14 - 0.35) + 0.85; }
function valleyHeightJS(x, z) {
  const r = Math.hypot(x, z); if (r <= 3.18) return 0.0;
  const t = Math.min(1.0, Math.max(0.0, (r - 3.18) / 5.4)), mask = t * t * (3.0 - 2.0 * t);
  const wx = x + 1.6 * Math.sin(z * 0.09 + 0.5), wz = z + 1.6 * Math.cos(x * 0.08 - 0.2);
  const hill = Math.sin(wx * 0.16 + wz * 0.12) * 0.52 + Math.cos(wx * 0.13 - wz * 0.17) * 0.40;
  const bx = brookCenterJS(z), val = z > 4.6 ? Math.exp(-Math.pow((x - bx) * 0.29, 2.0)) * Math.min(1.0, (z - 4.6) * 0.22) : 0.0;
  const flank = Math.pow(Math.max(0.0, r - 9.2) * 0.045, 1.30) * (1.0 - 0.78 * val);
  return Math.max(-0.22, ((0.20 + hill) * (1.0 - 0.85 * val) - 0.18 * val + flank) * mask);
}
function meadowDriftJS(x, z) {
  const wx = x + 2.4 * Math.sin(z * 0.17 + 0.6), wz = z + 2.2 * Math.cos(x * 0.15 - 0.4);
  const macro = 0.5 + 0.5 * Math.sin(wx * 0.34 + Math.cos(wz * 0.26) * 1.45) * Math.cos(wz * 0.28 - wx * 0.14);
  const pocket = 0.5 + 0.5 * Math.sin(x * 0.82 - z * 0.54 + 1.1) * Math.cos(z * 0.74 + x * 0.36);
  return macro * 0.74 + pocket * 0.26;
}
const GLSL_COMMON = `
  float sat(float v) { return clamp(v, 0.0, 1.0); } mat2 rot2(float a) { float c = cos(a), s = sin(a); return mat2(c, s, -s, c); }
  vec2 panoUV(vec3 d) { vec3 n = normalize(d); return vec2(fract(-atan(n.x, n.z) * 0.159154943 + 0.5), clamp((n.y + 0.065) / 0.495, 0.004, 0.996)); }
  vec3 softShoulder(vec3 x) { return x / (vec3(1.0) + 0.22 * x); }
  float cloudDapple(sampler2D turf, vec2 p, float t) { vec2 d = vec2(-t * 0.010, -t * 0.006); return 0.78 + 0.36 * smoothstep(0.28, 0.74, texture2D(turf, p * 0.015 + d).r * 0.65 + texture2D(turf, rot2(0.52) * p * 0.034 + d * 1.3).a * 0.35); }
  vec2 gentleBreeze(vec2 p, float t, float w) { float e = 0.52 + 0.48 * pow(0.5 + 0.5 * sin(t * 0.72 - dot(p, vec2(0.08, 0.05))), 1.7), a = t * (1.55 + 0.65 * w) + dot(p, vec2(0.42, 0.28)); return vec2(cos(a) * 0.24 + 0.20, sin(a * 0.82) * 0.16 + 0.09) * (0.40 + 0.68 * w) * e; }
  vec3 pickBlossomHue(float s, vec3 cA, vec3 cB, vec3 cC, vec3 cD) { if (s < 0.34) return mix(cA, cB, s * 1.45); if (s < 0.66) return mix(cB, cA, (s - 0.34) * 1.55); if (s < 0.84) return mix(cC, cA, (s - 0.66) * 1.30); return mix(cD, cA, (s - 0.84) * 1.55); }`;
const GLSL_VALLEY_H = `
  float brookX(float z) { return 1.65 * sin(z * 0.14 - 0.35) + 0.85; }
  float valleyH(vec2 p) {
    float r = length(p); if (r <= 3.18) return 0.0; float t = clamp((r - 3.18) / 5.4, 0.0, 1.0), mask = t * t * (3.0 - 2.0 * t);
    float wx = p.x + 1.6 * sin(p.y * 0.09 + 0.5), wz = p.y + 1.6 * cos(p.x * 0.08 - 0.2), hill = sin(wx * 0.16 + wz * 0.12) * 0.52 + cos(wx * 0.13 - wz * 0.17) * 0.40;
    float val = p.y > 4.6 ? exp(-pow((p.x - brookX(p.y)) * 0.29, 2.0)) * min(1.0, (p.y - 4.6) * 0.22) : 0.0;
    return max(-0.22, ((0.20 + hill) * (1.0 - 0.85 * val) - 0.18 * val + pow(max(0.0, r - 9.2) * 0.045, 1.30) * (1.0 - 0.78 * val)) * mask);
  }
  float meadowDrift(vec2 p) {
    float wx = p.x + 2.4 * sin(p.y * 0.17 + 0.6), wz = p.y + 2.2 * cos(p.x * 0.15 - 0.4);
    float macro = 0.5 + 0.5 * sin(wx * 0.34 + cos(wz * 0.26) * 1.45) * cos(wz * 0.28 - wx * 0.14);
    float pocket = 0.5 + 0.5 * sin(p.x * 0.82 - p.y * 0.54 + 1.1) * cos(p.y * 0.74 + p.x * 0.36);
    return macro * 0.74 + pocket * 0.26;
  }`;
const SKY_VERT = `varying vec3 vDir; void main() { vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;
const SKY_FRAG = `
  uniform sampler2D uPano, uBlue; uniform float uHasPano, uTime, uClimax, uStarAmt; uniform vec3 uTop, uHor, uSunDir, uSunCol; varying vec3 vDir;
  float h31(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); } ${GLSL_COMMON}
  void main() {
    vec3 d = normalize(vDir), L = normalize(uSunDir); float sunDot = sat(dot(d, L)), h = max(0.0, d.y);
    vec3 fallbackSky = mix(uHor, uTop, 1.0 - exp(-h * 3.0)) + uSunCol * (0.14 * pow(sunDot, 5.0) * exp(-h * 3.5));
    vec3 panoCol = mix(uHor, mix(texture2D(uPano, panoUV(d)).rgb, uTop, smoothstep(0.37, 0.52, d.y)), smoothstep(-0.10, -0.02, d.y));
    vec3 col = mix(fallbackSky, panoCol, uHasPano) + uSunCol * (0.03 + 0.05 * uClimax) * pow(sunDot, 9.0) * smoothstep(-0.04, 0.35, d.y) * (1.0 - 0.6 * uStarAmt);
    if (uStarAmt > 0.01) { vec3 sp = d * 136.0, cell = floor(sp), fr = fract(sp) - 0.5; float rnd = h31(cell); col += vec3(0.95, 0.97, 1.0) * step(0.985, rnd) * exp(-dot(fr, fr) * 50.0) * smoothstep(0.20, 0.50, d.y) * (0.5 + 0.5 * sin(uTime * 1.7 + rnd * 80.0)) * uStarAmt; }
    gl_FragColor = vec4(clamp(col + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`;
const TERRAIN_VERT = `varying vec3 vPos, vWorldPos; varying float vCamDist;
  void main() { vPos = position; vec4 wp = modelMatrix * vec4(position, 1.0); vWorldPos = wp.xyz; vec4 mv = viewMatrix * wp; vCamDist = length(mv.xyz) / max(0.001, length(modelMatrix[0].xyz)); gl_Position = projectionMatrix * mv; }`;
const TERRAIN_FRAG = `
  uniform sampler2D uPano, uTurf, uBlue; uniform float uHasPano, uTime, uClimax, uWind;
  uniform vec3 uTip, uMid, uRoot, uBlossomA, uBlossomB, uBlossomC, uBlossomD, uStreamDeep, uStreamRim, uTop, uHor, uSunDir, uSunCol;
  varying vec3 vPos, vWorldPos; varying float vCamDist; ${GLSL_COMMON} ${GLSL_VALLEY_H}
  void main() {
    vec2 p = vPos.xz; float h0 = valleyH(p), eps = 0.12, rad = length(p); vec3 vRay = normalize(vWorldPos - cameraPosition), L = normalize(uSunDir);
    vec3 macroN = normalize(vec3(-(valleyH(p + vec2(eps, 0.0)) - h0) / eps, 1.0, -(valleyH(p + vec2(0.0, eps)) - h0) / eps));
    vec4 t0 = texture2D(uTurf, p * 0.16) - 0.5, t1 = texture2D(uTurf, p * 0.58) - 0.5;
    vec3 N = normalize(macroN - vec3((t0.gb * 0.55 + t1.gb * 0.45).x, 0.0, (t0.gb * 0.55 + t1.gb * 0.45).y) * 0.65);
    float ndl = sat(dot(N, L)), cloud = cloudDapple(uTurf, p, uTime);
    vec3 turfLit = mix(uRoot * (0.50 + 0.34 * (t0.r + 0.5)), mix(uMid, uTip, smoothstep(0.14, 0.76, t0.a + 0.50)), sat(0.36 + 0.70 * ndl * cloud));
    vec2 wp = p * 0.095 + vec2(t0.r * 0.35, t0.a * 0.35);
    float driftA = texture2D(uTurf, wp).a, driftB = texture2D(uTurf, rot2(0.75) * wp * 1.45 + vec2(0.3, 0.7)).r;
    float driftZone = smoothstep(0.48, 0.76, meadowDrift(p));
    float sparkle = smoothstep(0.42, 0.82, texture2D(uTurf, p * 1.65).r * 0.65 + texture2D(uTurf, p * 3.4).a * 0.35);
    vec3 carpetCol = pickBlossomHue(fract(driftA * 1.35 + driftB * 0.65), uBlossomA, uBlossomB, uBlossomC, uBlossomD) * (0.76 + 0.28 * ndl * cloud);
    turfLit = mix(turfLit, carpetCol, clamp(smoothstep(5.5, 13.5, rad) * driftZone * (0.24 + 0.44 * sparkle), 0.0, 0.58));
    float bx = brookX(p.y), dB = abs(p.x - bx), streamMask = p.y > 6.4 ? smoothstep(1.22, 0.54, dB) * smoothstep(6.4, 9.6, p.y) : 0.0;
    if (streamMask > 0.002) {
      vec2 wn = (texture2D(uTurf, p * vec2(2.0, 1.2) + vec2(0.0, -uTime * 0.20)).gb - 0.5) * 0.42;
      vec3 wN = normalize(vec3(-wn.x, 1.0, -wn.y)), wRef = reflect(vRay, wN); wRef.y = abs(wRef.y) + 0.03;
      float wFres = 0.03 + 0.86 * pow(1.0 - sat(dot(-vRay, wN)), 4.5), wAlign = sat(dot(normalize(wRef), L));
      vec3 reflSky = mix(mix(uHor, uTop, sat(wRef.y * 1.4)), texture2D(uPano, panoUV(wRef)).rgb, uHasPano * 0.82);
      turfLit = mix(turfLit, mix(mix(uStreamDeep, uStreamRim, 0.34) * (0.68 + 0.32 * cloud), reflSky, 0.26 + 0.66 * wFres) + uSunCol * 1.25 * pow(wAlign, 180.0) * wFres, streamMask * 0.94);
    }
    vec3 horizonTarget = mix(uHor, texture2D(uPano, panoUV(vRay)).rgb, uHasPano);
    float airFade = clamp(smoothstep(14.5, 34.0, rad) + (1.0 - exp(-0.00044 * vCamDist * vCamDist)) * 0.42, 0.0, 1.0);
    gl_FragColor = vec4(clamp(mix(softShoulder(turfLit), horizonTarget, airFade) + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`;
const GRASS_VERT = `
  attribute vec4 aBladeMeta; uniform sampler2D uTurf; uniform float uTime, uClimax, uWind;
  varying float vH, vCross, vVar, vCloud, vRad, vCamDist; varying vec3 vWorldPos, vFaceN, vSideDir; ${GLSL_COMMON}
  void main() {
    vH = aBladeMeta.x; vCross = aBladeMeta.y; vVar = aBladeMeta.z;
    #ifdef USE_INSTANCING
    mat4 iMat = instanceMatrix; vec2 rootXZ = vec2(iMat[3][0], iMat[3][2]);
    float instH = length(vec3(iMat[1][0], iMat[1][1], iMat[1][2])); vec2 col0 = normalize(vec2(iMat[0][0], iMat[0][2]));
    #else
    mat4 iMat = mat4(1.0); vec2 rootXZ = position.xz; float instH = 0.28; vec2 col0 = vec2(1.0, 0.0);
    #endif
    vRad = length(rootXZ); float patchS = texture2D(uTurf, rootXZ * 0.11).a; vec3 localPos = position;
    float clearLift = instH < 0.032 ? (mix(0.085, 0.28, smoothstep(0.35, 3.30, vRad)) * (0.78 + 0.46 * vVar)) / max(0.010, instH) : (0.82 + 0.42 * patchS);
    localPos.y *= clearLift; vec4 instLocal = iMat * vec4(localPos, 1.0);
    vec2 localSide = vec2(-sin(aBladeMeta.w), cos(aBladeMeta.w));
    vSideDir = normalize(vec3(col0.x * localSide.x - col0.y * localSide.y, 0.0, col0.y * localSide.x + col0.x * localSide.y));
    vec2 windVec = gentleBreeze(rootXZ, uTime, uWind); float effH = max(0.05, instH * clearLift), bendP = pow(clamp(vH, 0.0, 1.0), 1.55);
    vec2 bendXZ = windVec * (0.64 + 0.30 * uClimax) * effH * bendP; instLocal.xz += bendXZ; instLocal.y -= dot(bendXZ, bendXZ) * 0.26 / max(0.08, effH);
    vFaceN = normalize(vec3(-bendXZ.x * 0.55, max(0.32, effH), -bendXZ.y * 0.55)); vCloud = cloudDapple(uTurf, rootXZ, uTime);
    vec4 wp = modelMatrix * instLocal; vWorldPos = wp.xyz; vec4 mv = viewMatrix * wp;
    vCamDist = length(mv.xyz) / max(0.001, length(modelMatrix[0].xyz)); gl_Position = projectionMatrix * mv;
  }`;
const GRASS_FRAG = `
  uniform sampler2D uPano, uBlue; uniform float uHasPano, uClimax; uniform vec3 uTip, uMid, uRoot, uTop, uHor, uSunDir, uSunCol;
  varying float vH, vCross, vVar, vCloud, vRad, vCamDist; varying vec3 vWorldPos, vFaceN, vSideDir; ${GLSL_COMMON}
  void main() {
    vec3 vRay = normalize(vWorldPos - cameraPosition), L = normalize(uSunDir);
    vec3 N = normalize(mix(vec3(0.0, 1.0, 0.0), (gl_FrontFacing ? vFaceN : -vFaceN) + vSideDir * (vCross * 0.28), 0.50));
    vec3 albedo = mix(mix(uRoot, uMid, smoothstep(0.0, 0.45, vH)), uTip * (0.94 + 0.16 * vVar), smoothstep(0.35, 0.96, vH));
    float ao = mix(0.50, 1.0, smoothstep(0.0, 0.60, vH)), lit = 0.46 + 0.66 * sat(dot(N, L) * 0.62 + 0.38) * vCloud;
    float sss = pow(sat(dot(vRay, -L) * 0.5 + 0.5), 2.2) * vH * (0.22 + 0.16 * uClimax);
    vec3 col = albedo * ao * lit * mix(vec3(1.0), uSunCol, 0.62) + uTip * uSunCol * sss;
    vec3 horizonTarget = mix(uHor, texture2D(uPano, panoUV(vRay)).rgb, uHasPano);
    float fade = clamp(smoothstep(14.5, 22.8, vRad) + (1.0 - exp(-0.00042 * vCamDist * vCamDist)) * 0.36, 0.0, 1.0);
    gl_FragColor = vec4(clamp(mix(softShoulder(col), horizonTarget, fade) + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`;
const FLOWER_VERT = `
  attribute vec4 aFlowerMeta; uniform sampler2D uTurf; uniform float uTime, uClimax, uWind;
  varying vec2 vUV; varying float vKind, vH, vCloud, vRad, vCamDist, vSpecies, vSpin; varying vec3 vWorldPos, vDomeN; ${GLSL_COMMON}
  void main() {
    vUV = aFlowerMeta.xy; vKind = aFlowerMeta.z; vH = aFlowerMeta.w;
    #ifdef USE_INSTANCING
    mat4 iMat = instanceMatrix; vec2 rootXZ = vec2(iMat[3][0], iMat[3][2]); float instH = length(vec3(iMat[1][0], iMat[1][1], iMat[1][2]));
    #else
    mat4 iMat = mat4(1.0); vec2 rootXZ = position.xz; float instH = 0.42;
    #endif
    vRad = length(rootXZ); float patchS = texture2D(uTurf, rootXZ * 0.085).a * 0.72 + texture2D(uTurf, rootXZ * 0.21).r * 0.28;
    float seedH = fract(sin(dot(rootXZ, vec2(12.9898, 78.233))) * 43758.5453);
    vSpecies = fract(patchS * 1.40 + seedH * 0.22 + (vKind > 1.5 ? 0.07 : 0.0)); vSpin = seedH * 6.283185 + (vKind > 1.5 ? 1.85 : 0.0);
    vec3 localPos = position;
    float clearLift = instH < 0.032 ? (mix(0.09, 0.34, smoothstep(0.85, 3.16, vRad)) * (0.82 + 0.36 * seedH)) / max(0.010, instH) : (0.84 + 0.36 * patchS);
    localPos.y *= clearLift; vec4 instLocal = iMat * vec4(localPos, 1.0);
    vec2 windVec = gentleBreeze(rootXZ, uTime, uWind); float effH = max(0.06, instH * clearLift), bendP = pow(clamp(vH, 0.0, 1.0), 1.40);
    vec2 bendXZ = windVec * (0.58 + 0.28 * uClimax) * effH * bendP; instLocal.xz += bendXZ; instLocal.y -= dot(bendXZ, bendXZ) * 0.24 / max(0.10, effH);
    vDomeN = normalize(vec3(vUV.x * 0.38 - bendXZ.x * 0.45, 1.0, vUV.y * 0.38 - bendXZ.y * 0.45)); vCloud = cloudDapple(uTurf, rootXZ, uTime);
    vec4 wp = modelMatrix * instLocal; vWorldPos = wp.xyz; vec4 mv = viewMatrix * wp;
    vCamDist = length(mv.xyz) / max(0.001, length(modelMatrix[0].xyz)); gl_Position = projectionMatrix * mv;
  }`;
const FLOWER_FRAG = `
  uniform sampler2D uPano, uBlue; uniform float uHasPano, uClimax;
  uniform vec3 uTip, uMid, uRoot, uBlossomA, uBlossomB, uBlossomC, uBlossomD, uStamen, uTop, uHor, uSunDir, uSunCol;
  varying vec2 vUV; varying float vKind, vH, vCloud, vRad, vCamDist, vSpecies, vSpin; varying vec3 vWorldPos, vDomeN; ${GLSL_COMMON}
  void main() {
    vec3 vRay = normalize(vWorldPos - cameraPosition), L = normalize(uSunDir), sunTint = mix(vec3(1.0), uSunCol, 0.56); vec3 col;
    if (vKind < 0.5) {
      vec3 stemAlb = mix(uRoot * 1.08, mix(uMid, uTip, 0.40), smoothstep(0.0, 0.92, vH));
      col = stemAlb * (0.48 + 0.62 * sat(dot(normalize(vDomeN), L) * 0.6 + 0.4) * vCloud) * sunTint;
    } else {
      float r = length(vUV); if (r > 1.02) discard; float ang = atan(vUV.y, vUV.x) + vSpin;
      float lobe = 0.85, discR = 0.22, vein = 1.0;
      vec3 petalHue = pickBlossomHue(vSpecies, uBlossomA, uBlossomB, uBlossomC, uBlossomD), discCol = uStamen;
      if (vSpecies < 0.44) {
        float c5 = cos(ang * 5.0); lobe = 0.56 + 0.36 * pow(0.5 + 0.5 * c5, 0.72) - 0.13 * pow(max(0.0, c5), 5.0);
        vein = 0.93 + 0.07 * cos(ang * 15.0) * smoothstep(0.18, 0.88, r); discR = 0.21;
      } else if (vSpecies < 0.76) {
        lobe = 0.46 + 0.48 * pow(0.5 + 0.5 * cos(ang * 11.0), 0.78); vein = 0.94 + 0.06 * cos(ang * 11.0);
        petalHue = mix(uBlossomA, petalHue, 0.40); discR = 0.29; discCol = uStamen * (0.92 + 0.20 * sin(vUV.x * 46.0) * sin(vUV.y * 46.0));
      } else {
        lobe = 0.72 + 0.21 * cos(ang * 4.0) + 0.04 * cos(ang * 8.0); vein = 0.95 + 0.05 * cos(ang * 12.0);
        discR = 0.22; discCol = mix(uStamen * 0.52, uStamen * 1.18, smoothstep(0.07, 0.20, r));
      }
      float sdf = r - lobe, aa = max(0.018, fwidth(sdf) * 1.15); if (sdf > aa * 0.35) discard;
      vec3 N = normalize(mix(vec3(0.0, 1.0, 0.0), vDomeN, 0.45));
      float ndl = sat(dot(N, L) * 0.60 + 0.40), lit = 0.78 + 0.38 * ndl * vCloud;
      float sss = pow(sat(dot(vRay, -L) * 0.52 + 0.48), 2.1) * smoothstep(0.20, 0.94, r) * (0.30 + 0.24 * uClimax);
      vec3 throat = mix(discCol, petalHue * 0.82, smoothstep(discR * 0.62, discR * 1.25, r));
      vec3 frontAlb = mix(throat, petalHue * vein * (1.02 + 0.08 * smoothstep(0.45, 0.95, r)), smoothstep(discR * 0.85, discR * 1.45, r));
      if (!gl_FrontFacing) {
        float calyx = smoothstep(0.38 + 0.10 * cos(ang * 5.0), 0.24, r);
        col = mix(petalHue * 0.88, mix(uRoot, uMid, 0.60), calyx) * (0.64 + 0.36 * ndl * vCloud) * sunTint + petalHue * sunTint * sss * (1.0 - calyx);
      } else { col = frontAlb * lit * sunTint + petalHue * sunTint * sss; }
    }
    vec3 horizonTarget = mix(uHor, texture2D(uPano, panoUV(vRay)).rgb, uHasPano);
    float fade = clamp(smoothstep(14.5, 22.8, vRad) + (1.0 - exp(-0.00042 * vCamDist * vCamDist)) * 0.36, 0.0, 1.0);
    gl_FragColor = vec4(clamp(mix(softShoulder(col), horizonTarget, fade) + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`;
const PETAL_VERT = `
  attribute float aSeed, aSize, aKind; uniform sampler2D uTurf; uniform float uTime, uClimax, uWind, uFirefly;
  varying float vAlpha, vKind, vSeed, vRot, vTilt, vCloud, vSpecies; ${GLSL_COMMON} ${GLSL_VALLEY_H}
  void main() {
    vKind = aKind; vSeed = aSeed; vec3 p = position; vRot = uTime * (1.1 + 1.6 * fract(aSeed * 11.3)) + aSeed * 6.283;
    vTilt = 0.48 + 0.52 * abs(cos(uTime * (1.5 + 2.0 * fract(aSeed * 7.7)) + aSeed * 19.0));
    if (aKind > 1.5) {
      float swirl = (0.36 + 0.82 * uClimax) * (0.55 + 0.45 * sin(uTime * 0.65 + aSeed * 6.28));
      float ang = aSeed * 6.283 + uTime * (0.36 + 0.42 * swirl), fall = 0.32 + 0.28 * fract(aSeed * 13.1);
      p.y = mod(p.y - uTime * fall, 8.2) + 0.35; p.x = mod(p.x + uTime * (0.48 + 0.70 * uWind) + cos(ang) * (0.85 + 1.05 * swirl) + 22.0, 44.0) - 22.0;
      p.z = mod(p.z + uTime * (0.18 + 0.30 * uWind) + sin(ang) * (0.65 + 0.85 * swirl) + 10.0, 42.0) - 10.0; p.y = max(valleyH(p.xz) + 0.22, p.y);
    } else if (aKind > 0.5) {
      p.z = mod(p.z - uTime * (0.28 + 0.24 * fract(aSeed * 9.3)) - 6.0, 26.0) + 6.0; p.x = brookX(p.z) + (aSeed - 0.5) * 1.45; p.y = valleyH(p.xz) + 0.04;
    } else { p.xz += gentleBreeze(p.xz, uTime, uWind) * 0.18; }
    vCloud = cloudDapple(uTurf, p.xz, uTime); vSpecies = fract(texture2D(uTurf, p.xz * 0.085).a * 1.45 + aSeed * 0.26);
    vec4 mv = modelViewMatrix * vec4(p, 1.0); float ws = max(0.001, length(modelMatrix[0].xyz)), camD = length(mv.xyz) / ws;
    float fPulse = (aKind > 1.5 && uFirefly > 0.5 && aSeed > 0.86) ? (0.55 + 0.45 * sin(uTime * 2.8 + aSeed * 41.0)) : 1.0;
    vAlpha = ((aKind > 1.5) ? smoothstep(2.2, 3.6, camD) : smoothstep(1.8, 3.2, camD)) * (1.0 - smoothstep(22.0, 35.0, camD)) * (0.82 + 0.16 * uClimax) * fPulse;
    gl_PointSize = clamp(aSize * ws * (1150.0 / max(2.2, -mv.z)), 2.6, (aKind > 1.5) ? 26.0 : ((aKind > 0.5) ? 18.0 : 22.0));
    gl_Position = projectionMatrix * mv;
  }`;
const PETAL_FRAG = `
  uniform vec3 uBlossomA, uBlossomB, uBlossomC, uBlossomD, uPetalCol, uStamen; uniform float uFirefly;
  varying float vAlpha, vKind, vSeed, vRot, vTilt, vCloud, vSpecies; ${GLSL_COMMON}
  void main() {
    vec2 uv = (gl_PointCoord - 0.5) * 2.0; float r2 = dot(uv, uv); if (r2 > 1.0) discard; float r = sqrt(r2);
    if (vKind < 0.5) {
      float ang = atan(uv.y, uv.x) + vSeed * 6.283, lobe = 0.62 + 0.30 * cos(ang * 5.0), petals = smoothstep(0.95, 0.58, r / lobe), stamen = exp(-r2 * 18.0);
      vec3 c = mix(pickBlossomHue(vSpecies, uBlossomA, uBlossomB, uBlossomC, uBlossomD), uStamen * 1.08, stamen) * (0.86 + 0.20 * vCloud);
      gl_FragColor = vec4(c, clamp(max(petals, stamen) * (1.0 - r2 * 0.30) * vAlpha, 0.0, 0.94)); return;
    }
    if (vKind > 1.5 && uFirefly > 0.5 && vSeed > 0.86) { gl_FragColor = vec4(vec3(0.96, 0.90, 0.62), clamp(exp(-r2 * 4.2) * (1.0 - r2) * vAlpha, 0.0, 0.90)); return; }
    float c = cos(vRot), s = sin(vRot); vec2 q = vec2(c * uv.x - s * uv.y, (s * uv.x + c * uv.y) / max(0.38, vTilt));
    float mask = smoothstep(0.90, 0.48, length(vec2(q.x * 1.32, q.y * 0.94)) + exp(-pow(q.x * 4.8, 2.0)) * smoothstep(0.12, 0.86, q.y) * 0.24);
    gl_FragColor = vec4(mix(uPetalCol, uBlossomB, 0.30 + 0.40 * fract(vSeed * 7.3)) * (0.88 + 0.16 * vCloud), clamp(mask * vAlpha * 0.92, 0.0, 0.94));
  }`;
function _pushGrassBlade(verts, meta, ox, oz, az, hw, hTop, lean, bv) {
  const ca = Math.cos(az), sa = Math.sin(az), px = -sa, pz = ca;
  const mx = ox + ca * lean * 0.42 * hTop, mz = oz + sa * lean * 0.42 * hTop, my = hTop * 0.54;
  const tx = ox + ca * lean * hTop, tz = oz + sa * lean * hTop, ty = hTop * (1.0 - 0.16 * lean * lean);
  const v0 = [ox - px * hw, 0, oz - pz * hw, 0.0, -1.0], v1 = [ox + px * hw, 0, oz + pz * hw, 0.0, 1.0];
  const v2 = [mx - px * hw * 0.56, my, mz - pz * hw * 0.56, 0.54, -1.0], v3 = [mx + px * hw * 0.56, my, mz + pz * hw * 0.56, 0.54, 1.0], v4 = [tx, ty, tz, 1.0, 0.0];
  for (const tri of [[v0, v1, v2], [v1, v3, v2], [v2, v3, v4]]) for (const v of tri) { verts.push(v[0], v[1], v[2]); meta.push(v[3], v[4], bv, az); }
}
function _pushStemAndBowls(verts, meta) {
  const hw0 = 0.0055, hw1 = 0.0032, sTipX = 0.032, sTipY = 0.95, sTipZ = 0.016;
  const s0 = [-hw0, 0, 0, 0, -1, 0, 0], s1 = [hw0, 0, 0, 0, 1, 0, 0], s2 = [sTipX - hw1, sTipY, sTipZ, 1, -1, 0, 1], s3 = [sTipX + hw1, sTipY, sTipZ, 1, 1, 0, 1];
  for (const tri of [[s0, s1, s2], [s1, s3, s2]]) for (const v of tri) { verts.push(v[0], v[1], v[2]); meta.push(v[3], v[4], v[5], v[6]); }
  const addBowl = (cx, cy, cz, rad, cupLift, tx, tz, kindFlag, hNorm) => {
    const pt = (u, v) => { const dx = u * rad, dz = v * rad; return [cx + dx, cy + (u === 0 && v === 0 ? 0 : cupLift) + dx * tx + dz * tz, cz + dz, u, v, kindFlag, hNorm]; };
    const c = pt(0, 0), nw = pt(-1, -1), ne = pt(1, -1), se = pt(1, 1), sw = pt(-1, 1);
    // CCW 向上 (+Y) 绕序：确保俯视与平视为正面 (gl_FrontFacing=true) 呈现明艳花瓣与金黄花蕊，仅仰拍背面现绿萼
    for (const tri of [[c, ne, nw], [c, se, ne], [c, sw, se], [c, nw, sw]]) for (const v of tri) { verts.push(v[0], v[1], v[2]); meta.push(v[3], v[4], v[5], v[6]); }
  };
  addBowl(sTipX, sTipY, sTipZ, 0.064, 0.022, 0.18, -0.36, 1.0, 0.96);
  addBowl(sTipX * 0.58 - 0.026, 0.68, sTipZ * 0.58 + 0.018, 0.044, 0.015, -0.28, -0.32, 2.0, 0.70);
}
export function createStage(kit, opts = {}) {
  const { THREE } = kit, rng = kit.rng(opts.seed ?? 2026);
  let themeKey = _hasTheme(opts.theme) ? opts.theme : STAGE_META.default_theme, disposed = false;
  const pal = THEMES[themeKey], group = new THREE.Group(); group.name = 'SpringBlossomMeadowSeaWilderness';
  const { turfTex, blueTex } = _buildBlossomNoise(THREE, kit.rng((opts.seed ?? 2026) ^ 0x6b13));
  const fallbackTex = new THREE.DataTexture(new Uint8Array([168, 180, 174, 255]), 1, 1, THREE.RGBAFormat); fallbackTex.needsUpdate = true;
  const ownedTextures = new Set([turfTex, blueTex, fallbackTex]), panoTextures = {}, panoReady = {};
  const ensurePanoTex = (k) => {
    if (panoTextures[k]) return panoTextures[k];
    if (_PRELOADED_IMGS[k]) { const tx = new THREE.Texture(_PRELOADED_IMGS[k]); tx.wrapS = THREE.RepeatWrapping; tx.wrapT = THREE.ClampToEdgeWrapping; tx.minFilter = THREE.LinearFilter; tx.magFilter = THREE.LinearFilter; tx.needsUpdate = true; ownedTextures.add(tx); panoTextures[k] = tx; panoReady[k] = 1.0; return tx; }
    panoTextures[k] = fallbackTex; panoReady[k] = 0.0;
    if (typeof Image !== 'undefined') { const u = _resolvePanoUrl(k); if (u) { const im = new Image(); im.crossOrigin = 'anonymous'; im.onload = () => { if (disposed) return; const tx = new THREE.Texture(im); tx.wrapS = THREE.RepeatWrapping; tx.wrapT = THREE.ClampToEdgeWrapping; tx.minFilter = THREE.LinearFilter; tx.magFilter = THREE.LinearFilter; tx.needsUpdate = true; ownedTextures.add(tx); panoTextures[k] = tx; panoReady[k] = 1.0; if (themeKey === k) for (const uObj of [skyUni, terrainUni, grassUni, flowerUni]) { uObj.uPano.value = tx; uObj.uHasPano.value = 1.0; } }; im.onerror = () => {}; im.src = u; } }
    return panoTextures[k];
  };
  for (const k of PANO_KEYS) ensurePanoTex(k);
  const initTex = panoTextures[themeKey], initHas = panoReady[themeKey] || 0.0;
  const mkBaseUni = () => ({
    uPano: { value: initTex }, uTurf: { value: turfTex }, uBlue: { value: blueTex }, uHasPano: { value: initHas }, uTime: { value: 0 }, uClimax: { value: 0 }, uWind: { value: 0.48 },
    uTip: { value: new THREE.Color(pal.turfTip) }, uMid: { value: new THREE.Color(pal.turfMid) }, uRoot: { value: new THREE.Color(pal.turfRoot) },
    uBlossomA: { value: new THREE.Color(pal.blossomA) }, uBlossomB: { value: new THREE.Color(pal.blossomB) }, uBlossomC: { value: new THREE.Color(pal.blossomC) },
    uBlossomD: { value: new THREE.Color(pal.blossomD) }, uStamen: { value: new THREE.Color(pal.stamenCol) }, uTop: { value: new THREE.Color(pal.skyTop) },
    uHor: { value: new THREE.Color(pal.skyHor) }, uSunDir: { value: new THREE.Vector3().fromArray(pal.sunDir) }, uSunCol: { value: new THREE.Color(pal.sunCol) }
  });
  const skyUni = Object.assign(mkBaseUni(), { uStarAmt: { value: pal.starAmt } });
  group.add(new THREE.Mesh(new THREE.SphereGeometry(48.5, 40, 22), new THREE.ShaderMaterial({ uniforms: skyUni, vertexShader: SKY_VERT, fragmentShader: SKY_FRAG, side: THREE.BackSide, depthWrite: false })));
  const terrainUni = Object.assign(mkBaseUni(), { uStreamDeep: { value: new THREE.Color(pal.streamDeep) }, uStreamRim: { value: new THREE.Color(pal.streamRim) } });
  const terGeo = new THREE.PlaneGeometry(80.0, 80.0, 126, 126); terGeo.rotateX(-Math.PI * 0.5);
  const tPos = terGeo.attributes.position; for (let i = 0; i < tPos.count; i++) tPos.setY(i, valleyHeightJS(tPos.getX(i), tPos.getZ(i)));
  terGeo.computeVertexNormals();
  const terrainMesh = new THREE.Mesh(terGeo, new THREE.ShaderMaterial({ uniforms: terrainUni, vertexShader: TERRAIN_VERT, fragmentShader: TERRAIN_FRAG }));
  terrainMesh.name = 'SpringBlossomValleyTerrain'; group.add(terrainMesh);
  const GRASS_COUNT = 9200, gVerts = [], gMeta = [];
  _pushGrassBlade(gVerts, gMeta, 0.03, 0.02, 0.35, 0.0064, 0.96, 0.34, 0.18); _pushGrassBlade(gVerts, gMeta, -0.04, 0.03, 1.95, 0.0060, 0.88, 0.40, 0.46);
  _pushGrassBlade(gVerts, gMeta, -0.02, -0.04, 3.65, 0.0062, 0.92, 0.36, 0.72); _pushGrassBlade(gVerts, gMeta, 0.04, -0.02, 5.20, 0.0058, 0.82, 0.44, 0.91);
  const grassGeo = new THREE.BufferGeometry(); grassGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(gVerts), 3)); grassGeo.setAttribute('aBladeMeta', new THREE.BufferAttribute(new Float32Array(gMeta), 4));
  const grassUni = mkBaseUni(), grassInst = new THREE.InstancedMesh(grassGeo, new THREE.ShaderMaterial({ uniforms: grassUni, vertexShader: GRASS_VERT, fragmentShader: GRASS_FRAG, side: THREE.DoubleSide }), GRASS_COUNT);
  grassInst.name = 'BlossomValleyTurfTufts'; const dummy = new THREE.Object3D(); let placed = 0;
  while (placed < GRASS_COUNT) {
    const isInner = placed < 2200, rad = isInner ? (0.28 + Math.pow(rng(), 0.68) * 3.00) : (3.34 + ((Math.exp(rng() * 2.35) - 1.0) / (Math.exp(2.35) - 1.0)) * 18.4);
    const rawA = rng.range(-Math.PI, Math.PI), ang = rawA - (isInner ? 0.12 : 0.44) * Math.sin(rawA), gx = Math.sin(ang) * rad, gz = Math.cos(ang) * rad;
    if (isInner && _nearProbe(gx, gz, 0.38)) continue;
    if (gz > 6.2 && Math.abs(gx - brookCenterJS(gz)) < 1.16) continue;
    const hScale = isInner ? rng.range(0.015, 0.021) : (rad < 7.2 ? rng.range(0.24, 0.38) : rng.range(0.30, 0.50)), wScale = rng.range(0.92, 1.40);
    dummy.position.set(gx, valleyHeightJS(gx, gz) - 0.008, gz); dummy.rotation.set(0, rng.range(0, Math.PI * 2), 0); dummy.scale.set(wScale, hScale, wScale);
    dummy.updateMatrix(); grassInst.setMatrixAt(placed++, dummy.matrix);
  }
  grassInst.instanceMatrix.needsUpdate = true; group.add(grassInst);
  const FLOWER_COUNT = 9600, fVerts = [], fMeta = []; _pushStemAndBowls(fVerts, fMeta);
  const flowerGeo = new THREE.BufferGeometry(); flowerGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(fVerts), 3)); flowerGeo.setAttribute('aFlowerMeta', new THREE.BufferAttribute(new Float32Array(fMeta), 4));
  const flowerUni = mkBaseUni(), flowerInst = new THREE.InstancedMesh(flowerGeo, new THREE.ShaderMaterial({
    uniforms: flowerUni, vertexShader: FLOWER_VERT, fragmentShader: FLOWER_FRAG, side: THREE.DoubleSide, transparent: false, depthWrite: true, extensions: { derivatives: true }
  }), FLOWER_COUNT);
  flowerInst.name = 'BlossomSea3DFlowerHeads'; placed = 0;
  // 自然生态三档密疏交替（42% 绿草呼吸带仅零星单花 / 33% 稀疏散花过渡 / 25% 繁茂花岛丝带，消除密集恐惧）
  while (placed < FLOWER_COUNT) {
    const isRim = placed < 420, u = rng(), rad = isRim ? (1.05 + Math.pow(u, 0.62) * 2.08) : (3.16 + Math.pow(u, 0.95) * 20.6);
    const rawA = rng.range(-Math.PI, Math.PI), ang = rawA - (isRim ? 0.18 : 0.44) * Math.sin(rawA), fx = Math.sin(ang) * rad, fz = Math.cos(ang) * rad;
    if (isRim && _nearProbe(fx, fz, 0.44)) continue;
    if (fz > 6.2 && Math.abs(fx - brookCenterJS(fz)) < 1.18) continue;
    const drift = meadowDriftJS(fx, fz);
    if (drift < 0.44) { if (rng() < 0.95) continue; } else if (drift < 0.64) { if (rng() < 0.68) continue; }
    const hScale = isRim ? rng.range(0.015, 0.020) : (rad < 7.2 ? rng.range(0.30, 0.52) : rng.range(0.38, 0.68)), wScale = isRim ? rng.range(0.62, 0.88) : rng.range(0.68, 1.16);
    dummy.position.set(fx, valleyHeightJS(fx, fz) - 0.008, fz); dummy.rotation.set(0, rng.range(0, Math.PI * 2), 0); dummy.scale.set(wScale, hScale, wScale);
    dummy.updateMatrix(); flowerInst.setMatrixAt(placed++, dummy.matrix);
  }
  flowerInst.instanceMatrix.needsUpdate = true; group.add(flowerInst);
  const FAR_LOD_N = 10000, BROOK_N = 3600, VORTEX_N = 2400, TOT_P = FAR_LOD_N + BROOK_N + VORTEX_N;
  const pPos = new Float32Array(TOT_P * 3), pSeed = new Float32Array(TOT_P), pSize = new Float32Array(TOT_P), pKind = new Float32Array(TOT_P);
  for (let i = 0; i < TOT_P; i++) {
    const isVortex = i >= FAR_LOD_N + BROOK_N, isBrook = !isVortex && i >= FAR_LOD_N;
    if (isVortex) { pPos[i * 3] = rng.range(-18.0, 18.0); pPos[i * 3 + 1] = rng.range(0.45, 8.2); pPos[i * 3 + 2] = rng.range(-4.0, 28.0); pSize[i] = rng.range(0.048, 0.095); pKind[i] = 2.0; }
    else if (isBrook) { const bz = rng.range(6.4, 32.0), bx = brookCenterJS(bz) + rng.range(-0.75, 0.75); pPos[i * 3] = bx; pPos[i * 3 + 1] = valleyHeightJS(bx, bz) + 0.04; pPos[i * 3 + 2] = bz; pSize[i] = rng.range(0.045, 0.088); pKind[i] = 1.0; }
    else { let fx = 0, fz = 0, tries = 0; do { const rad = 12.2 + Math.pow(rng(), 1.10) * 14.5, rawA = rng.range(-Math.PI, Math.PI), ang = rawA - 0.42 * Math.sin(rawA); fx = Math.sin(ang) * rad; fz = Math.cos(ang) * rad; tries++; } while (meadowDriftJS(fx, fz) < 0.54 && tries < 6); const inBrook = fz > 6.2 && Math.abs(fx - brookCenterJS(fz)) < 1.22; pPos[i * 3] = fx; pPos[i * 3 + 1] = valleyHeightJS(fx, fz) + rng.range(0.28, 0.62); pPos[i * 3 + 2] = fz; pSize[i] = inBrook ? 0.0 : rng.range(0.10, 0.19); pKind[i] = 0.0; }
    pSeed[i] = rng();
  }
  const pGeo = new THREE.BufferGeometry(); pGeo.setAttribute('position', new THREE.BufferAttribute(pPos, 3));
  pGeo.setAttribute('aSeed', new THREE.BufferAttribute(pSeed, 1)); pGeo.setAttribute('aSize', new THREE.BufferAttribute(pSize, 1)); pGeo.setAttribute('aKind', new THREE.BufferAttribute(pKind, 1));
  const petalUni = {
    uTurf: { value: turfTex }, uTime: { value: 0 }, uClimax: { value: 0 }, uWind: { value: 0.48 }, uFirefly: { value: pal.firefly },
    uBlossomA: { value: new THREE.Color(pal.blossomA) }, uBlossomB: { value: new THREE.Color(pal.blossomB) }, uBlossomC: { value: new THREE.Color(pal.blossomC) },
    uBlossomD: { value: new THREE.Color(pal.blossomD) }, uPetalCol: { value: new THREE.Color(pal.petalCol) }, uStamen: { value: new THREE.Color(pal.stamenCol) }
  };
  const petalPoints = new THREE.Points(pGeo, new THREE.ShaderMaterial({ uniforms: petalUni, vertexShader: PETAL_VERT, fragmentShader: PETAL_FRAG, transparent: true, depthWrite: false }));
  petalPoints.name = 'WildflowerClustersAndVortexPetals'; group.add(petalPoints);
  function update(bus = {}) {
    const t = Number.isFinite(Number(bus.time)) ? Number(bus.time) : 0, climax = Number.isFinite(Number(bus.climax)) ? Math.max(0, Math.min(2, Number(bus.climax))) : 0;
    const mid = Number.isFinite(Number(bus.mid)) ? Math.max(0, Math.min(2, Number(bus.mid))) : 0.35, rawW = bus.wind !== undefined ? Number(bus.wind) : NaN;
    const wind = Number.isFinite(rawW) ? Math.max(0, Math.min(2, rawW)) : (0.44 + 0.48 * climax + 0.15 * mid);
    for (const uObj of [skyUni, terrainUni, grassUni, flowerUni, petalUni]) { uObj.uTime.value = t; uObj.uClimax.value = climax; if (uObj.uWind) uObj.uWind.value = wind; }
  }
  function setTheme(nextKey) {
    if (!_hasTheme(nextKey)) return false;
    themeKey = nextKey; const np = THEMES[themeKey], tx = ensurePanoTex(themeKey), has = panoReady[themeKey] || 0.0; skyUni.uStarAmt.value = np.starAmt;
    for (const uni of [skyUni, terrainUni, grassUni, flowerUni]) {
      uni.uPano.value = tx; uni.uHasPano.value = has; uni.uTip.value.setHex(np.turfTip); uni.uMid.value.setHex(np.turfMid); uni.uRoot.value.setHex(np.turfRoot);
      uni.uBlossomA.value.setHex(np.blossomA); uni.uBlossomB.value.setHex(np.blossomB); uni.uBlossomC.value.setHex(np.blossomC); uni.uBlossomD.value.setHex(np.blossomD);
      uni.uStamen.value.setHex(np.stamenCol); uni.uTop.value.setHex(np.skyTop); uni.uHor.value.setHex(np.skyHor); uni.uSunDir.value.fromArray(np.sunDir); uni.uSunCol.value.setHex(np.sunCol);
    }
    terrainUni.uStreamDeep.value.setHex(np.streamDeep); terrainUni.uStreamRim.value.setHex(np.streamRim);
    petalUni.uFirefly.value = np.firefly; petalUni.uBlossomA.value.setHex(np.blossomA); petalUni.uBlossomB.value.setHex(np.blossomB);
    petalUni.uBlossomC.value.setHex(np.blossomC); petalUni.uBlossomD.value.setHex(np.blossomD); petalUni.uPetalCol.value.setHex(np.petalCol); petalUni.uStamen.value.setHex(np.stamenCol);
    return true;
  }
  update({});
  return { group, update, setTheme, dispose: () => { disposed = true; for (const tx of ownedTextures) tx.dispose(); ownedTextures.clear(); } };
}
