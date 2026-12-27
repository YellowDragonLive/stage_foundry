/**
 * data/stages/js_stages/spring_willow_wind_marsh.mjs
 * 春风青苇泽 · 柳浪芦苇水泽与流云穿谷阵风（SPRING · WIND MARSH · StageHost SDK v1.2 · 纯自然零建筑）
 * 远景采用定制 360° 无缝青黛春山与流云湿地环景画卷；前中景由 11,000 簇（55,000 片）GPU 非匀速阵风青苇莎草、
 * 镜面双曲浅滩风纹水波与 32,000 颗三维流场柳绵飞絮构成，零建筑构件、零粗糙树干干扰。
 */
export const STAGE_META = {
  id: 'spring_willow_wind_marsh',
  title: '春风青苇泽 · 柳浪芦苇水泽与流云穿谷阵风 (SPRING · WIND MARSH)',
  engine: 'vmd_stage_module_v1',
  topology: 'arena_360',
  deck_radius_m: 4.6,
  safe_camera_yaw_deg: [-180, 180],
  recommended_camera_dist_m: [3.6, 9.4],
  default_theme: 'celadon_gale',
  pmrem_preset: 'lotus'
}; const THEMES = {
  celadon_gale: {
    skyTop: 0x3d7aa8, skyHor: 0x8aa69c, reedTip: 0xbde08e, reedMid: 0x5c8f62, reedRoot: 0x203c2c,
    sheen: 0xdff2d2, straw: 0xc2c896, waterDeep: 0x2d5866, waterRim: 0xb8dce0, fog: 0x8aa69c,
    catkin: 0xf4f8f0, plume: 0xd2e4be, sunDir: [0.28, 0.42, 0.86], sunCol: 0xfff8e6, starAmt: 0.0
  },
  golden_valley: {
    skyTop: 0x5c668a, skyHor: 0xb88f6b, reedTip: 0xe6be68, reedMid: 0x7e7a3c, reedRoot: 0x2d321c,
    sheen: 0xffe8b4, straw: 0xdca862, waterDeep: 0x454454, waterRim: 0xffd8aa, fog: 0xa68262,
    catkin: 0xfff0d4, plume: 0xe8c47e, sunDir: [0.24, 0.18, 0.95], sunCol: 0xffbe74, starAmt: 0.08
  },
  misty_dawn: {
    skyTop: 0x385c80, skyHor: 0x8ea8b2, reedTip: 0xa4cbb0, reedMid: 0x4a7568, reedRoot: 0x1a3030,
    sheen: 0xd4ece8, straw: 0x9eb4a8, waterDeep: 0x284858, waterRim: 0xc4e0ea, fog: 0x8ea8b2,
    catkin: 0xedf6f8, plume: 0xb8d4cc, sunDir: [-0.26, 0.34, 0.90], sunCol: 0xe4f0ff, starAmt: 0.12
  }
};
const PANO_KEYS = ['celadon_gale', 'golden_valley', 'misty_dawn'], _PRELOADED_IMGS = {};
function _resolvePanoUrl(key) {
  const custom = typeof globalThis !== 'undefined' && globalThis.__SPRING_WIND_PANO_URLS;
  if (custom && custom[key]) return custom[key];
  try { return new URL('./textures/spring_wind_pano_' + key + '.jpg', import.meta.url).href; } catch (_) { return ''; }
}
async function _preloadAllPanos() {
  if (typeof Image === 'undefined') return; await Promise.all(PANO_KEYS.map((k) => new Promise((res) => {
    const url = _resolvePanoUrl(k); if (!url) { res(); return; }
    const img = new Image(); img.crossOrigin = 'anonymous';
    img.onload = () => { _PRELOADED_IMGS[k] = img; if (typeof img.decode === 'function') img.decode().then(res, res); else res(); };
    img.onerror = () => res(); img.src = url; })));
}
_preloadAllPanos(); function _buildWindNoiseTextures(THREE, rng) {
  const N = 128, mask = N - 1, g0 = new Float32Array(N * N), g1 = new Float32Array(N * N), g2 = new Float32Array(N * N);
  for (let i = 0; i < N * N; i++) { g0[i] = rng(); g1[i] = rng(); g2[i] = rng(); }
  const bilerp = (arr, fx, fy, per) => {
    const x0 = ((Math.floor(fx) % per) + per) % per, y0 = ((Math.floor(fy) % per) + per) % per;
    const x1 = (x0 + 1) % per, y1 = (y0 + 1) % per; const tx = fx - Math.floor(fx), ty = fy - Math.floor(fy);
    const u = tx * tx * (3 - 2 * tx), v = ty * ty * (3 - 2 * ty);
    return (arr[y0 * N + x0] * (1 - u) + arr[y0 * N + x1] * u) * (1 - v) + (arr[y1 * N + x0] * (1 - u) + arr[y1 * N + x1] * u) * v;
  };
  const hBuf = new Float32Array(N * N), fBuf = new Float32Array(N * N), pBuf = new Float32Array(N * N);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const u = x / N, v = y / N, idx = y * N + x;
    hBuf[idx] = bilerp(g0, u * 4, v * 4, 4) * 0.54 + bilerp(g0, u * 8 + 1.3, v * 8 + 2.1, 8) * 0.30 + bilerp(g1, u * 16, v * 16, 16) * 0.16;
    fBuf[idx] = bilerp(g1, u * 20, v * 6, 20) * 0.56 + bilerp(g2, u * 44 + 0.5, v * 12 + 1.4, 44) * 0.29 + bilerp(g2, u * 64, v * 32, 64) * 0.15;
    pBuf[idx] = bilerp(g2, u * 6 + 2.9, v * 6 + 1.1, 6) * 0.62 + bilerp(g0, u * 12 + 1.8, v * 12 + 3.9, 12) * 0.38;
  }
  const turfData = new Uint8Array(N * N * 4); for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const idx = y * N + x;
    const dx = (fBuf[y * N + ((x + 1) & mask)] - fBuf[y * N + ((x - 1) & mask)]) * 2.2 + (hBuf[y * N + ((x + 1) & mask)] - hBuf[y * N + ((x - 1) & mask)]) * 1.0;
    const dz = (fBuf[((y + 1) & mask) * N + x] - fBuf[((y - 1) & mask) * N + x]) * 2.2 + (hBuf[((y + 1) & mask) * N + x] - hBuf[((y - 1) & mask) * N + x]) * 1.0;
    turfData[idx * 4] = Math.max(0, Math.min(255, Math.round(hBuf[idx] * 255)));
    turfData[idx * 4 + 1] = Math.max(0, Math.min(255, Math.round((0.5 + dx * 0.5) * 255)));
    turfData[idx * 4 + 2] = Math.max(0, Math.min(255, Math.round((0.5 + dz * 0.5) * 255)));
    turfData[idx * 4 + 3] = Math.max(0, Math.min(255, Math.round(pBuf[idx] * 255)));
  }
  const turfTex = new THREE.DataTexture(turfData, N, N, THREE.RGBAFormat);
  turfTex.wrapS = turfTex.wrapT = THREE.RepeatWrapping; turfTex.generateMipmaps = true;
  turfTex.minFilter = THREE.LinearMipmapLinearFilter; turfTex.magFilter = THREE.LinearFilter; turfTex.needsUpdate = true;
  const BN = 64, blueData = new Uint8Array(BN * BN * 4); for (let y = 0; y < BN; y++) for (let x = 0; x < BN; x++) {
    const ig = (52.9829189 * ((0.06711056 * x + 0.00583715 * y) % 1.0)) % 1.0;
    const v = Math.max(0, Math.min(255, Math.round(((ig + (rng() - 0.5) * 0.16 + 1.0) % 1.0) * 255))), o = (y * BN + x) * 4;
    blueData[o] = v; blueData[o + 1] = v; blueData[o + 2] = v; blueData[o + 3] = 255;
  }
  const blueTex = new THREE.DataTexture(blueData, BN, BN, THREE.RGBAFormat);
  blueTex.wrapS = blueTex.wrapT = THREE.RepeatWrapping; blueTex.minFilter = THREE.NearestFilter; blueTex.magFilter = THREE.NearestFilter; blueTex.needsUpdate = true;
  return { turfTex, blueTex }; }
function channelAJS(z) { return 1.85 * Math.sin(z * 0.13 + 0.4) - 2.1; }
function channelBJS(z) { return 1.45 * Math.cos(z * 0.11 - 0.6) + 2.8; }
function marshHeightJS(x, z) {
  const r = Math.hypot(x, z); if (r <= 3.18) return 0.0;
  const t = Math.min(1.0, Math.max(0.0, (r - 3.18) / 3.8)), mask = t * t * (3.0 - 2.0 * t);
  const wx = x + 1.8 * Math.sin(z * 0.09 + 0.3), wz = z + 1.8 * Math.cos(x * 0.08 - 0.4);
  const bank = Math.sin(wx * 0.15 + wz * 0.10) * 0.34 + Math.cos(wx * 0.11 - wz * 0.16) * 0.28;
  const dA = Math.abs(x - channelAJS(z)), dB = Math.abs(x - channelBJS(z));
  const vA = z > 4.2 ? Math.exp(-Math.pow(dA * 0.32, 2.0)) * Math.min(1.0, (z - 4.2) * 0.22) : 0.0;
  const vB = z > 5.0 ? Math.exp(-Math.pow(dB * 0.36, 2.0)) * Math.min(1.0, (z - 5.0) * 0.20) : 0.0;
  const waterCut = Math.min(1.0, vA + vB);
  const rim = Math.pow(Math.max(0.0, r - 11.5) * 0.036, 1.25) * (1.0 - 0.78 * waterCut);
  return Math.max(-0.18, ((0.14 + bank) * (1.0 - 0.88 * waterCut) - 0.14 * waterCut + rim) * mask);
}
const GLSL_COMMON = `
  float sat(float v) { return clamp(v, 0.0, 1.0); }
  mat2 rot2(float a) { float c = cos(a), s = sin(a); return mat2(c, s, -s, c); }
  vec2 panoUV(vec3 d) { vec3 n = normalize(d); return vec2(fract(-atan(n.x, n.z) * 0.159154943 + 0.5), clamp((n.y + 0.065) / 0.495, 0.004, 0.996)); }
  vec3 softShoulder(vec3 x) { return x / (vec3(1.0) + 0.26 * x); }
  float cloudDapple(sampler2D turf, vec2 p, float t) {
    vec2 drift = vec2(-t * 0.015, -t * 0.008);
    return 0.72 + 0.48 * smoothstep(0.28, 0.74, texture2D(turf, p * 0.014 + drift).r * 0.65 + texture2D(turf, rot2(0.58) * p * 0.032 + drift * 1.4).a * 0.35);
  }
  void gustWave(inout vec3 disp, inout vec3 dx, inout vec3 dz, vec2 anchor, float t, float deg, float wl, float amp, float ph, float chop) {
    float a = deg * 0.01745329, k = 6.2831853 / wl; vec2 dir = vec2(sin(a), cos(a));
    float f = k * dot(dir, anchor) - sqrt(9.81 * k) * 0.78 * t + ph, s = sin(f), c = cos(f);
    vec3 off = vec3(chop * dir.x, 0.0, chop * dir.y), tang = amp * k * (vec3(0.0, c * 0.28, 0.0) - off * s);
    disp += amp * (off * c + vec3(0.0, s * 0.28, 0.0)); dx += tang * dir.x; dz += tang * dir.y;
  }
  void springWindField(vec2 anchor, float t, float w, out vec2 windVec, out float compression) {
    // 非匀速阵风呼吸包络：蓄势缓摆 -> 浪涌压弯 -> 回落余韵
    float gustPulse = 0.48 + 0.52 * pow(0.5 + 0.5 * sin(t * 0.72 - dot(anchor, vec2(0.075, 0.045))), 2.1);
    float s = (0.46 + 0.86 * w) * (0.72 + 0.52 * gustPulse), tt = t * (0.82 + 0.42 * w);
    vec3 disp = vec3(0.26 * s, 0.0, 0.12 * s), dx = vec3(1.0, 0.0, 0.0), dz = vec3(0.0, 0.0, 1.0);
    gustWave(disp, dx, dz, anchor, tt,  28.0, 19.0, 0.30 * s, -1.80, 0.94);
    gustWave(disp, dx, dz, anchor, tt, -12.0, 13.0, 0.22 * s, -0.95, 0.88);
    gustWave(disp, dx, dz, anchor, tt,  44.0,  8.6, 0.16 * s,  1.12, 0.88);
    gustWave(disp, dx, dz, anchor, tt,   8.0,  5.8, 0.11 * s, -3.60, 0.82);
    gustWave(disp, dx, dz, anchor, tt, -36.0,  4.2, 0.08 * s,  2.20, 0.74);
    gustWave(disp, dx, dz, anchor, tt,  56.0,  2.8, 0.055 * s, 0.84, 0.68);
    gustWave(disp, dx, dz, anchor, tt, -20.0,  1.8, 0.036 * s,-0.55, 0.60);
    compression = clamp(1.0 - cross(dz, dx).y, -0.45, 0.92); windVec = disp.xz;
  }`; const GLSL_MARSH_H = `
  float chanAX(float z) { return 1.85 * sin(z * 0.13 + 0.4) - 2.1; }
  float chanBX(float z) { return 1.45 * cos(z * 0.11 - 0.6) + 2.8; }
  float marshH(vec2 p) {
    float r = length(p); if (r <= 3.18) return 0.0;
    float t = clamp((r - 3.18) / 3.8, 0.0, 1.0), mask = t * t * (3.0 - 2.0 * t);
    float wx = p.x + 1.8 * sin(p.y * 0.09 + 0.3), wz = p.y + 1.8 * cos(p.x * 0.08 - 0.4);
    float bank = sin(wx * 0.15 + wz * 0.10) * 0.34 + cos(wx * 0.11 - wz * 0.16) * 0.28;
    float vA = p.y > 4.2 ? exp(-pow((p.x - chanAX(p.y)) * 0.32, 2.0)) * min(1.0, (p.y - 4.2) * 0.22) : 0.0;
    float vB = p.y > 5.0 ? exp(-pow((p.x - chanBX(p.y)) * 0.36, 2.0)) * min(1.0, (p.y - 5.0) * 0.20) : 0.0;
    float wc = min(1.0, vA + vB);
    return max(-0.18, ((0.14 + bank) * (1.0 - 0.88 * wc) - 0.14 * wc + pow(max(0.0, r - 11.5) * 0.036, 1.25) * (1.0 - 0.78 * wc)) * mask);
  }`;
const SKY_VERT = `varying vec3 vDir; void main() { vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;
const SKY_FRAG = `
  uniform sampler2D uPano, uBlue; uniform float uHasPano, uTime, uClimax, uStarAmt; uniform vec3 uTop, uHor, uSunDir, uSunCol; varying vec3 vDir;
  float h31(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
  ${GLSL_COMMON}
  void main() {
    vec3 d = normalize(vDir), L = normalize(uSunDir); float sunDot = sat(dot(d, L)), h = max(0.0, d.y);
    vec3 fallbackSky = mix(uHor, uTop, 1.0 - exp(-h * 3.0)) + uSunCol * (0.14 * pow(sunDot, 5.0) * exp(-h * 3.5) + 0.16 * pow(sunDot, 22.0));
    vec3 panoCol = mix(uHor, mix(texture2D(uPano, panoUV(d)).rgb, uTop, smoothstep(0.37, 0.52, d.y)), smoothstep(-0.10, -0.02, d.y));
    vec3 col = mix(fallbackSky, panoCol, uHasPano) + uSunCol * (0.03 + 0.05 * uClimax) * pow(sunDot, 8.0) * smoothstep(-0.04, 0.35, d.y);
    if (uStarAmt > 0.01) {
      vec3 sp = d * 134.0, cell = floor(sp), fr = fract(sp) - 0.5; float rnd = h31(cell);
      col += vec3(0.94, 0.98, 1.0) * step(0.986, rnd) * exp(-dot(fr, fr) * 48.0) * smoothstep(0.22, 0.52, d.y) * uStarAmt;
    }
    gl_FragColor = vec4(clamp(col + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`;
const TERRAIN_VERT = `varying vec3 vPos, vWorldPos; varying float vCamDist;
  void main() { vPos = position; vec4 wp = modelMatrix * vec4(position, 1.0); vWorldPos = wp.xyz; vec4 mv = viewMatrix * wp; vCamDist = length(mv.xyz) / max(0.001, length(modelMatrix[0].xyz)); gl_Position = projectionMatrix * mv; }`;
const TERRAIN_FRAG = `
  uniform sampler2D uPano, uTurf, uBlue; uniform float uHasPano, uTime, uClimax, uWind;
  uniform vec3 uTip, uMid, uRoot, uStraw, uSheen, uWaterDeep, uWaterRim, uTop, uHor, uSunDir, uSunCol;
  varying vec3 vPos, vWorldPos; varying float vCamDist; ${GLSL_COMMON}
  ${GLSL_MARSH_H}
  void main() {
    vec2 p = vPos.xz; float h0 = marshH(p), eps = 0.12, rad = length(p);
    vec3 vRay = normalize(vWorldPos - cameraPosition), L = normalize(uSunDir);
    vec3 macroN = normalize(vec3(-(marshH(p + vec2(eps, 0.0)) - h0) / eps, 1.0, -(marshH(p + vec2(0.0, eps)) - h0) / eps));
    vec2 windVec; float compression; springWindField(p, uTime, uWind, windVec, compression);
    vec2 onWind = rot2(-0.54) * (p - windVec * 0.45);
    vec4 t0 = texture2D(uTurf, p * 0.22) - 0.5, t1 = texture2D(uTurf, (onWind + t0.gb * 0.16) * vec2(0.9, 2.8)) - 0.5;
    vec3 N = normalize(macroN - vec3((t0.gb * 0.5 + t1.gb * 0.65).x, 0.0, (t0.gb * 0.5 + t1.gb * 0.65).y) * 0.72);
    float ndl = sat(dot(N, L)), cloud = cloudDapple(uTurf, p, uTime), crest = smoothstep(-0.04, 0.44, compression + t1.r * 0.25);
    vec3 turfLit = mix(uRoot * (0.48 + 0.34 * (t0.r + 0.5)), mix(uMid, uStraw, smoothstep(0.18, 0.50, t0.a) * 0.36), sat(0.32 + 0.72 * ndl * cloud));
    turfLit = mix(turfLit, uTip, crest * 0.46 * cloud);
    float fresnel = 0.03 + 0.68 * pow(1.0 - sat(dot(-vRay, N)), 4.2); vec3 ref = reflect(vRay, N);
    vec3 meadow = mix(turfLit, mix(uHor, uTop, sat(ref.y * 0.7 + 0.2)), (0.04 + 0.18 * fresnel) * smoothstep(5.5, 17.5, rad));
    meadow += uSheen * pow(sat(dot(ref, L)), 36.0) * crest * cloud * 0.35; float dA = abs(p.x - chanAX(p.y)), dB = abs(p.x - chanBX(p.y));
    float mA = p.y > 4.6 ? smoothstep(1.32, 0.48, dA) * smoothstep(4.6, 10.5, p.y) : 0.0;
    float mB = p.y > 5.4 ? smoothstep(1.18, 0.44, dB) * smoothstep(5.4, 11.2, p.y) : 0.0;
    float waterMask = clamp(max(mA, mB), 0.0, 1.0); if (waterMask > 0.002) {
      float gustRipple = 0.32 + 0.68 * smoothstep(-0.08, 0.48, compression);
      vec2 wn = (texture2D(uTurf, p * vec2(2.2, 1.3) + vec2(-uTime * 0.16, -uTime * 0.24)).gb - 0.5) * (0.42 * gustRipple)
              + (texture2D(uTurf, rot2(0.55) * p * 4.4 + vec2(uTime * 0.14, -uTime * 0.32)).gb - 0.5) * (0.28 * gustRipple);
      vec3 wN = normalize(vec3(-wn.x, 1.0, -wn.y)), wRef = reflect(vRay, wN); wRef.y = abs(wRef.y) + 0.03;
      float wFres = 0.03 + 0.88 * pow(1.0 - sat(dot(-vRay, wN)), 4.4), wAlign = sat(dot(normalize(wRef), L));
      vec3 reflSky = mix(mix(uHor, uTop, sat(wRef.y * 1.4)), texture2D(uPano, panoUV(wRef)).rgb, uHasPano * 0.85);
      vec3 waterCol = mix(mix(uWaterDeep, uWaterRim, 0.30 + 0.42 * gustRipple) * (0.68 + 0.32 * cloud), reflSky, 0.28 + 0.66 * wFres)
                    + uSunCol * (0.20 * pow(wAlign, 36.0) + 1.45 * pow(wAlign, 220.0)) * (0.25 + 0.75 * wFres);
      meadow = mix(meadow * (1.0 - 0.18 * waterMask), waterCol, waterMask * 0.94);
    }
    vec3 horizonTarget = mix(uHor, texture2D(uPano, panoUV(vRay)).rgb, uHasPano);
    float airFade = clamp(smoothstep(10.5, 28.0, rad) + (1.0 - exp(-0.00046 * vCamDist * vCamDist)) * 0.42, 0.0, 1.0);
    gl_FragColor = vec4(clamp(mix(softShoulder(meadow), horizonTarget, airFade) + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`; const REED_VERT = `
  attribute vec4 aBladeMeta; uniform sampler2D uTurf; uniform float uTime, uClimax, uWind;
  varying float vH, vCross, vVar, vComp, vCloud, vRad, vCamDist, vPatch; varying vec3 vWorldPos, vFaceN, vSideDir;
  ${GLSL_COMMON}
  void main() {
    vH = aBladeMeta.x; vCross = aBladeMeta.y; vVar = aBladeMeta.z;
    #ifdef USE_INSTANCING
    mat4 iMat = instanceMatrix; vec2 rootXZ = vec2(iMat[3][0], iMat[3][2]);
    float instH = length(vec3(iMat[1][0], iMat[1][1], iMat[1][2])); vec2 col0 = normalize(vec2(iMat[0][0], iMat[0][2]));
    #else
    mat4 iMat = mat4(1.0); vec2 rootXZ = position.xz; float instH = 0.52; vec2 col0 = vec2(1.0, 0.0);
    #endif
    vRad = length(rootXZ); vPatch = texture2D(uTurf, rootXZ * 0.13).a; vec3 localPos = position;
    float patchH = (0.80 + 0.55 * vPatch) * (1.0 - 0.44 * smoothstep(11.5, 22.0, vRad));
    float clearLift = instH < 0.032 ? (mix(0.048, 0.34, pow(smoothstep(1.10, 3.25, vRad), 1.35)) * (0.72 + 0.52 * vVar)) / max(0.010, instH) : patchH;
    localPos.y *= clearLift; vec4 instLocal = iMat * vec4(localPos, 1.0); vec2 localSide = vec2(-sin(aBladeMeta.w), cos(aBladeMeta.w));
    vSideDir = normalize(vec3(col0.x * localSide.x - col0.y * localSide.y, 0.0, col0.y * localSide.x + col0.x * localSide.y));
    vec2 windVec; float compression; springWindField(rootXZ, uTime, uWind, windVec, compression);
    float stiff = mix(0.76, 1.32, fract(vVar * 7.13));
    float flPh = uTime * (5.6 + 2.8 * uWind) + dot(rootXZ, vec2(3.0, 2.5)) + vVar * 17.3;
    vec2 flutter = normalize(vec2(-windVec.y, windVec.x) + vec2(0.001)) * sin(flPh) * (0.024 + 0.034 * uWind);
    float effH = max(0.05, instH * clearLift), bendP = pow(vH, 1.68);
    vec2 bendXZ = (windVec * (0.94 + 0.38 * uClimax) * stiff + flutter) * effH * bendP;
    float maxR = 0.86 * effH * vH, bLen = length(bendXZ); if (bLen > 0.0001) bendXZ *= min(bLen, maxR) / bLen;
    float segL = effH * max(0.001, vH), ySag = segL - sqrt(max(0.0001, segL * segL - dot(bendXZ, bendXZ)));
    instLocal.xz += bendXZ; instLocal.y -= ySag * 0.92;
    vec2 dBend = (1.68 * pow(max(0.04, vH), 0.68)) * (bendXZ / max(0.04, bendP));
    vec3 worldOut = vec3(vSideDir.z, 0.0, -vSideDir.x) * (0.24 * effH);
    vFaceN = normalize(cross(vSideDir, normalize(vec3(dBend.x + worldOut.x, max(0.08, effH - ySag * 1.35), dBend.y + worldOut.z))));
    vComp = compression; vCloud = cloudDapple(uTurf, rootXZ, uTime);
    vec4 wp = modelMatrix * instLocal; vWorldPos = wp.xyz; vec4 mv = viewMatrix * wp;
    vCamDist = length(mv.xyz) / max(0.001, length(modelMatrix[0].xyz)); gl_Position = projectionMatrix * mv;
  }`; const REED_FRAG = `
  uniform sampler2D uPano, uBlue; uniform float uHasPano, uClimax; uniform vec3 uTip, uMid, uRoot, uStraw, uSheen, uTop, uHor, uSunDir, uSunCol;
  varying float vH, vCross, vVar, vComp, vCloud, vRad, vCamDist, vPatch; varying vec3 vWorldPos, vFaceN, vSideDir;
  ${GLSL_COMMON}
  void main() {
    vec3 vRay = normalize(vWorldPos - cameraPosition), L = normalize(uSunDir);
    vec3 baseN = gl_FrontFacing ? normalize(vFaceN) : -normalize(vFaceN); vec3 N = normalize(baseN + vSideDir * (vCross * 0.54));
    float isPlume = (1.0 - smoothstep(0.14, 0.20, vVar)) * smoothstep(0.66, 0.84, vH);
    vec3 lush = mix(mix(uRoot, uMid, smoothstep(0.0, 0.45, vH)), mix(uMid, uTip, 0.55 + 0.45 * vPatch), smoothstep(0.32, 0.95, vH));
    vec3 albedo = mix(lush, mix(uStraw, uSheen, 0.52), isPlume * 0.85);
    float canopyAO = mix(0.30, 1.06, pow(vH, 0.58)) * (1.0 - 0.22 * smoothstep(0.0, 0.36, -vComp));
    vec3 ambient = mix(uRoot * 0.9, mix(uHor, uTop, 0.30), 0.5 + 0.5 * N.y) * canopyAO * 0.72;
    vec3 direct = albedo * uSunCol * sat(dot(N, L) * 0.65 + 0.36) * vCloud * (0.50 + 0.64 * canopyAO);
    vec3 sss = uSheen * uSunCol * pow(sat(dot(vRay, -L) * 0.55 + 0.45), 2.2) * smoothstep(0.16, 0.90, vH) * vCloud * (0.36 + 0.32 * uClimax);
    float fresnel = 0.035 + 0.78 * pow(1.0 - sat(dot(-vRay, N)), 4.2); vec3 ref = reflect(vRay, N);
    float aligned = sat(dot(ref, L)), spec = (0.18 * pow(aligned, 18.0) + 0.86 * pow(aligned, 110.0)) * smoothstep(0.18, 0.86, vH) * vCloud;
    vec3 blade = mix(albedo * ambient + direct + sss, mix(uHor, uTop, sat(ref.y * 0.7 + 0.2)), (0.04 + 0.26 * fresnel) * smoothstep(0.14, 0.92, vH));
    blade += mix(uSunCol, uSheen, 0.45) * spec * (0.65 + 0.65 * smoothstep(0.0, 0.42, vComp)) * (0.24 + 0.76 * fresnel);
    vec3 horizonTarget = mix(uHor, texture2D(uPano, panoUV(vRay)).rgb, uHasPano);
    float fade = clamp(smoothstep(14.5, 22.8, vRad) + (1.0 - exp(-0.00042 * vCamDist * vCamDist)) * 0.38, 0.0, 1.0);
    gl_FragColor = vec4(clamp(mix(softShoulder(blade), horizonTarget, fade) + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`; const CATKIN_VERT = `
  attribute float aSeed, aSize, aKind; uniform sampler2D uTurf; uniform float uTime, uClimax, uWind;
  varying float vAlpha, vKind, vSeed, vCloud; ${GLSL_COMMON}
  ${GLSL_MARSH_H}
  void main() {
    vKind = aKind; vSeed = aSeed; vec3 p = position; if (aKind > 0.5) {
      float gust = 0.65 + 0.75 * pow(0.5 + 0.5 * sin(uTime * 0.72 + aSeed * 6.28), 1.8);
      float drift = uTime * (1.05 + 1.35 * uWind) * (0.65 + 0.55 * fract(aSeed * 13.7));
      p.x = mod(p.x + drift + sin(uTime * 0.9 + aSeed * 19.0) * 1.15 * gust + 23.0, 46.0) - 23.0;
      p.z = mod(p.z + drift * 0.32 + cos(uTime * 0.75 + aSeed * 11.0) * 0.90 + 10.0, 42.0) - 10.0;
      p.y = marshH(p.xz) + 0.25 + mod(p.y + sin(uTime * 1.15 + aSeed * 27.0) * 0.35 + uTime * (0.12 + 0.14 * fract(aSeed * 7.3)), 7.2);
    } else {
      vec2 windVec; float comp; springWindField(p.xz, uTime, uWind, windVec, comp);
      p.xz += windVec * 0.24; p.y -= dot(windVec, windVec) * 0.04; }
    vCloud = cloudDapple(uTurf, p.xz, uTime);
    vec4 mv = modelViewMatrix * vec4(p, 1.0); float ws = max(0.001, length(modelMatrix[0].xyz)), camD = length(mv.xyz) / ws;
    vAlpha = smoothstep(1.1, 2.5, camD) * (1.0 - smoothstep(18.0, 30.0, camD)) * (0.72 + 0.28 * uClimax);
    gl_PointSize = clamp(aSize * ws * (330.0 / max(1.5, -mv.z)), 2.0, (aKind > 0.5) ? 13.0 : 10.0);
    gl_Position = projectionMatrix * mv; }`;
const CATKIN_FRAG = `
  uniform vec3 uPlume, uCatkin, uSheen; varying float vAlpha, vKind, vSeed, vCloud;
  void main() {
    vec2 uv = (gl_PointCoord - 0.5) * 2.0; float r2 = dot(uv, uv); if (r2 > 1.0) discard; float r = sqrt(r2);
    if (vKind < 0.5) {
      vec2 q = vec2(uv.x + uv.y * ((vSeed - 0.5) * 0.5), uv.y);
      float plume = exp(-pow(q.x * 4.4, 2.0)) * smoothstep(1.0, -0.85, q.y);
      gl_FragColor = vec4(mix(uPlume, uSheen, 0.45) * (0.82 + 0.22 * vCloud), clamp(plume * (1.0 - r2 * 0.7) * vAlpha * 0.78, 0.0, 0.85));
      return; }
    float fluff = exp(-r2 * 4.2) * 0.85 + pow(abs(cos(atan(uv.y, uv.x) * 6.0 + vSeed * 6.28)), 7.0) * exp(-r * 1.9) * 0.48;
    gl_FragColor = vec4(mix(uCatkin, vec3(1.0), 0.35 * exp(-r2 * 6.0)), clamp(fluff * (1.0 - r2) * vAlpha, 0.0, 0.92));
  }`;
function _pushReedBlade(bVerts, bMeta, ox, oz, az, hw, hTop, lean, bv, segs) {
  const ca = Math.cos(az), sa = Math.sin(az), px = -sa, pz = ca, ring = [];
  for (let s = 0; s <= segs; s++) {
    const t = s / segs, arch = lean * Math.pow(t, 1.58), twist = 0.16 * t * (bv - 0.5), w = hw * (1.0 - 0.74 * Math.pow(t, 1.25));
    const cx = ox + ca * arch * hTop, cz = oz + sa * arch * hTop, cy = hTop * (t - 0.14 * lean * lean * t * t);
    const lx = px * Math.cos(twist) - ca * Math.sin(twist), lz = pz * Math.cos(twist) - sa * Math.sin(twist);
    ring.push(s === segs ? [[cx + ca * 0.02 * hTop, cy, cz + sa * 0.02 * hTop, t, 0.0]] : [[cx - lx * w, cy, cz - lz * w, t, -1.0], [cx + lx * w, cy, cz + lz * w, t, 1.0]]);
  }
  for (let s = 0; s < segs; s++) {
    const cur = ring[s], nxt = ring[s + 1], tris = nxt.length === 1 ? [[cur[0], cur[1], nxt[0]]] : [[cur[0], cur[1], nxt[0]], [cur[1], nxt[1], nxt[0]]];
    for (const tri of tris) for (const v of tri) { bVerts.push(v[0], v[1], v[2]); bMeta.push(v[3], v[4], bv, az); }
  }
}
const _hasTheme = (k) => typeof k === 'string' && Object.prototype.hasOwnProperty.call(THEMES, k);
export function createStage(kit, opts = {}) {
  const { THREE } = kit, rng = kit.rng(opts.seed ?? 2026);
  let themeKey = _hasTheme(opts.theme) ? opts.theme : STAGE_META.default_theme, disposed = false;
  const pal = THEMES[themeKey], group = new THREE.Group(); group.name = 'SpringWillowWindMarshWilderness';
  const { turfTex, blueTex } = _buildWindNoiseTextures(THREE, kit.rng((opts.seed ?? 2026) ^ 0x4a21));
  const fallbackTex = new THREE.DataTexture(new Uint8Array([138, 166, 156, 255]), 1, 1, THREE.RGBAFormat); fallbackTex.needsUpdate = true;
  const ownedTextures = new Set([turfTex, blueTex, fallbackTex]), panoTextures = {}, panoReady = {}; const ensurePanoTex = (k) => {
    if (panoTextures[k]) return panoTextures[k]; if (_PRELOADED_IMGS[k]) {
      const tx = new THREE.Texture(_PRELOADED_IMGS[k]); tx.wrapS = THREE.RepeatWrapping; tx.wrapT = THREE.ClampToEdgeWrapping;
      tx.minFilter = THREE.LinearFilter; tx.magFilter = THREE.LinearFilter; tx.needsUpdate = true; ownedTextures.add(tx); panoTextures[k] = tx; panoReady[k] = 1.0; return tx;
    }
    panoTextures[k] = fallbackTex; panoReady[k] = 0.0; if (typeof Image !== 'undefined') {
      const u = _resolvePanoUrl(k); if (u) {
        const im = new Image(); im.crossOrigin = 'anonymous'; im.onload = () => {
          if (disposed) return;
          const tx = new THREE.Texture(im); tx.wrapS = THREE.RepeatWrapping; tx.wrapT = THREE.ClampToEdgeWrapping;
          tx.minFilter = THREE.LinearFilter; tx.magFilter = THREE.LinearFilter; tx.needsUpdate = true;
          ownedTextures.add(tx); panoTextures[k] = tx; panoReady[k] = 1.0;
          if (themeKey === k) for (const uObj of [skyUni, terrainUni, reedUni]) { uObj.uPano.value = tx; uObj.uHasPano.value = 1.0; }
        }; im.onerror = () => {}; im.src = u;
      }
    }
    return panoTextures[k]; };
  for (const k of PANO_KEYS) ensurePanoTex(k);
  const initTex = panoTextures[themeKey], initHas = panoReady[themeKey] || 0.0;
  const mkBaseUni = () => ({
    uPano: { value: initTex }, uTurf: { value: turfTex }, uBlue: { value: blueTex }, uHasPano: { value: initHas },
    uTime: { value: 0 }, uClimax: { value: 0 }, uWind: { value: 0.62 },
    uTip: { value: new THREE.Color(pal.reedTip) }, uMid: { value: new THREE.Color(pal.reedMid) },
    uRoot: { value: new THREE.Color(pal.reedRoot) }, uStraw: { value: new THREE.Color(pal.straw) },
    uSheen: { value: new THREE.Color(pal.sheen) }, uTop: { value: new THREE.Color(pal.skyTop) },
    uHor: { value: new THREE.Color(pal.skyHor) }, uSunDir: { value: new THREE.Vector3().fromArray(pal.sunDir) },
    uSunCol: { value: new THREE.Color(pal.sunCol) }
  });
  const skyUni = Object.assign(mkBaseUni(), { uStarAmt: { value: pal.starAmt } });
  group.add(new THREE.Mesh(new THREE.SphereGeometry(48.5, 40, 22), new THREE.ShaderMaterial({ uniforms: skyUni, vertexShader: SKY_VERT, fragmentShader: SKY_FRAG, side: THREE.BackSide, depthWrite: false })));
  const terrainUni = Object.assign(mkBaseUni(), { uWaterDeep: { value: new THREE.Color(pal.waterDeep) }, uWaterRim: { value: new THREE.Color(pal.waterRim) } });
  const terGeo = new THREE.PlaneGeometry(80.0, 80.0, 126, 126); terGeo.rotateX(-Math.PI * 0.5);
  const tPos = terGeo.attributes.position;
  for (let i = 0; i < tPos.count; i++) tPos.setY(i, marshHeightJS(tPos.getX(i), tPos.getZ(i)));
  terGeo.computeVertexNormals();
  const terrainMesh = new THREE.Mesh(terGeo, new THREE.ShaderMaterial({ uniforms: terrainUni, vertexShader: TERRAIN_VERT, fragmentShader: TERRAIN_FRAG }));
  terrainMesh.name = 'SpringMarshWaterTerrain'; group.add(terrainMesh); const TUFT_COUNT = 10200, INNER_TUFTS = 1350, bVerts = [], bMeta = [];
  for (const [az, ro, hw, ht, ln, bv, sg] of [
    [0.14, 0.068, 0.0031, 1.08, 0.34, 0.38, 2], [1.46, 0.072, 0.0052, 0.96, 0.38, 0.66, 2],
    [2.82, 0.066, 0.0032, 0.92, 0.30, 0.24, 2], [4.12, 0.082, 0.0058, 0.68, 0.42, 0.88, 2], [5.38, 0.046, 0.0024, 1.24, 0.20, 0.08, 2]
  ]) { _pushReedBlade(bVerts, bMeta, Math.cos(az) * ro, Math.sin(az) * ro, az, hw, ht, ln, bv, sg); }
  const tuftGeo = new THREE.BufferGeometry();
  tuftGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(bVerts), 3));
  tuftGeo.setAttribute('aBladeMeta', new THREE.BufferAttribute(new Float32Array(bMeta), 4));
  const reedUni = mkBaseUni(), reedInst = new THREE.InstancedMesh(tuftGeo, new THREE.ShaderMaterial({ uniforms: reedUni, vertexShader: REED_VERT, fragmentShader: REED_FRAG, side: THREE.DoubleSide }), TUFT_COUNT);
  reedInst.name = 'SpringReedAndSedgeTufts';
  const dummy = new THREE.Object3D(), probePts = [[0, 0], [1.2, 1.2], [-1.2, 1.2], [1.2, -1.2], [-1.2, -1.2]];
  let placed = 0; while (placed < TUFT_COUNT) {
    const isInner = placed < INNER_TUFTS, u = rng();
    const rad = isInner ? (0.48 + Math.pow(u, 0.78) * 2.22) : (3.48 + ((Math.exp(u * 2.35) - 1.0) / (Math.exp(2.35) - 1.0)) * 18.0);
    const rawA = rng.range(-Math.PI, Math.PI), ang = rawA - (isInner ? 0.20 : 0.44) * Math.sin(rawA), gx = Math.sin(ang) * rad, gz = Math.cos(ang) * rad;
    if (isInner && probePts.some((pt) => Math.hypot(gx - pt[0], gz - pt[1]) < 0.55)) continue;
    if (!isInner && ((gz > 5.2 && Math.abs(gx - channelAJS(gz)) < 1.12) || (gz > 6.0 && Math.abs(gx - channelBJS(gz)) < 1.02))) continue;
    const hScale = isInner ? rng.range(0.015, 0.020) : (rng.range(0.36, 0.78) * (0.76 + 0.24 * Math.min(1.0, (rad - 3.4) / 2.2)));
    const wScale = isInner ? rng.range(0.85, 1.12) : rng.range(0.95, 1.42);
    dummy.position.set(gx, marshHeightJS(gx, gz) - (isInner ? 0.002 : 0.012), gz);
    dummy.rotation.set(0, rng.range(0, Math.PI * 2), 0); dummy.scale.set(wScale, hScale, wScale);
    dummy.updateMatrix(); reedInst.setMatrixAt(placed++, dummy.matrix); }
  reedInst.instanceMatrix.needsUpdate = true; group.add(reedInst); const PLUME_N = 18000, CATKIN_N = 14000, TOT_P = PLUME_N + CATKIN_N;
  const pPos = new Float32Array(TOT_P * 3), pSeed = new Float32Array(TOT_P), pSize = new Float32Array(TOT_P), pKind = new Float32Array(TOT_P);
  for (let i = 0; i < TOT_P; i++) {
    const isCatkin = i >= PLUME_N; if (isCatkin) {
      pPos[i * 3] = rng.range(-23.0, 23.0); pPos[i * 3 + 1] = rng.range(0.0, 7.2); pPos[i * 3 + 2] = rng.range(-10.0, 32.0);
      pSize[i] = rng.range(0.055, 0.130); pKind[i] = 1.0; } else {
      const rad = 3.25 + Math.pow(rng(), 1.12) * 18.5, rawA = rng.range(-Math.PI, Math.PI), ang = rawA - 0.38 * Math.sin(rawA);
      const fx = Math.sin(ang) * rad, fz = Math.cos(ang) * rad;
      const inWater = (fz > 5.2 && Math.abs(fx - channelAJS(fz)) < 1.18) || (fz > 6.0 && Math.abs(fx - channelBJS(fz)) < 1.08);
      pPos[i * 3] = fx; pPos[i * 3 + 1] = marshHeightJS(fx, fz) + rng.range(0.28, 0.62); pPos[i * 3 + 2] = fz;
      pSize[i] = inWater ? 0.0 : rng.range(0.085, 0.155); pKind[i] = 0.0; }
    pSeed[i] = rng(); }
  const pGeo = new THREE.BufferGeometry();
  pGeo.setAttribute('position', new THREE.BufferAttribute(pPos, 3)); pGeo.setAttribute('aSeed', new THREE.BufferAttribute(pSeed, 1));
  pGeo.setAttribute('aSize', new THREE.BufferAttribute(pSize, 1)); pGeo.setAttribute('aKind', new THREE.BufferAttribute(pKind, 1));
  const catkinUni = {
    uTurf: { value: turfTex }, uTime: { value: 0 }, uClimax: { value: 0 }, uWind: { value: 0.62 },
    uPlume: { value: new THREE.Color(pal.plume) }, uCatkin: { value: new THREE.Color(pal.catkin) }, uSheen: { value: new THREE.Color(pal.sheen) }
  };
  const catkinPoints = new THREE.Points(pGeo, new THREE.ShaderMaterial({ uniforms: catkinUni, vertexShader: CATKIN_VERT, fragmentShader: CATKIN_FRAG, transparent: true, depthWrite: false }));
  catkinPoints.name = 'WillowCatkinsAndWindStreamers'; group.add(catkinPoints);
  function update(bus = {}) {
    const t = Number.isFinite(Number(bus.time)) ? Number(bus.time) : 0;
    const climax = Number.isFinite(Number(bus.climax)) ? Math.max(0, Math.min(2, Number(bus.climax))) : 0;
    const mid = Number.isFinite(Number(bus.mid)) ? Math.max(0, Math.min(2, Number(bus.mid))) : 0.35;
    const rawW = bus.wind !== undefined ? Number(bus.wind) : NaN;
    const wind = Number.isFinite(rawW) ? Math.max(0, Math.min(2, rawW)) : (0.54 + 0.52 * climax + 0.18 * mid);
    for (const uObj of [skyUni, terrainUni, reedUni, catkinUni]) { uObj.uTime.value = t; uObj.uClimax.value = climax; if (uObj.uWind) uObj.uWind.value = wind; }
  }
  function setTheme(nextKey) {
    if (!_hasTheme(nextKey)) return false;
    themeKey = nextKey; const np = THEMES[themeKey], tx = ensurePanoTex(themeKey), has = panoReady[themeKey] || 0.0;
    skyUni.uStarAmt.value = np.starAmt; for (const uni of [skyUni, terrainUni, reedUni]) {
      uni.uPano.value = tx; uni.uHasPano.value = has; uni.uTip.value.setHex(np.reedTip); uni.uMid.value.setHex(np.reedMid);
      uni.uRoot.value.setHex(np.reedRoot); uni.uStraw.value.setHex(np.straw); uni.uSheen.value.setHex(np.sheen);
      uni.uTop.value.setHex(np.skyTop); uni.uHor.value.setHex(np.skyHor); uni.uSunDir.value.fromArray(np.sunDir); uni.uSunCol.value.setHex(np.sunCol);
    }
    terrainUni.uWaterDeep.value.setHex(np.waterDeep); terrainUni.uWaterRim.value.setHex(np.waterRim);
    catkinUni.uPlume.value.setHex(np.plume); catkinUni.uCatkin.value.setHex(np.catkin); catkinUni.uSheen.value.setHex(np.sheen);
    return true; }
  update({});
  return { group, update, setTheme, dispose: () => { disposed = true; for (const tx of ownedTextures) tx.dispose(); ownedTextures.clear(); } };
}
