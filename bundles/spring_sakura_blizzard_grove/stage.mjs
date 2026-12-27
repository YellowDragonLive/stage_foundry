/**
 * data/stages/js_stages/spring_sakura_blizzard_grove.mjs
 * 樱吹雪 · 落樱镜水林（SAKURA BLIZZARD · 5 CM/S · StageHost SDK v1.2 · 纯自然零建筑）
 * 融合《对马岛之魂》GDC 统一阵风/涡旋流场 + 新海诚《秒速五厘米》逆光透射与镜面湿青石美学：
 * - 地面 (SakuraMirrorSlateAndMoat): Y=0 湿润京都青石舞池（雨水镜面倒影 + 石缝积瓣）与外环落樱花筏镜水
 * - 层 1 (SakuraBlizzard3DPetals): 14,000 片真 3D 鞍形弯曲樱瓣（10,500 空中 3D 双轴翻滚樱吹雪 + 3,500 水面花筏/风起落瓣），fwidth() 心形缺口 SDF 镂空 + depthWrite:true + 逆光透射
 * - 层 2 (SakuraCanopyAndBokeh): 18,000 远林 R>12m 落樱 + 暮光浮尘/夜樱流萤 + 柔和前景散景光斑
 */
export const STAGE_META = {
  id: 'spring_sakura_blizzard_grove', title: '樱吹雪 · 落樱镜水林 (SAKURA BLIZZARD · 5 CM/S)',
  engine: 'vmd_stage_module_v1', topology: 'arena_360', deck_radius_m: 4.6,
  safe_camera_yaw_deg: [-180, 180], recommended_camera_dist_m: [3.6, 9.4], default_theme: 'shinkai_twilight', pmrem_preset: 'lotus'
};
const THEMES = {
  shinkai_twilight: {
    skyTop: 0x3b4874, skyHor: 0xd4a498, stoneDark: 0x161c2a, stoneWet: 0x2c3448, mossCol: 0x22362a,
    waterDeep: 0x141b30, waterRim: 0x9c829c, petalTip: 0xfff8fa, petalBase: 0xf7a2bc, petalDeep: 0xe67a9c,
    fog: 0x8e7e8c, sunDir: [0.24, 0.22, 0.94], sunCol: 0xffd2a0, lanternAmt: 0.24, starAmt: 0.14
  },
  morning_mist_sakura: {
    skyTop: 0x6c9cc4, skyHor: 0xd8dce0, stoneDark: 0x222c34, stoneWet: 0x3e4c54, mossCol: 0x2e4a34,
    waterDeep: 0x1c3646, waterRim: 0xc2dce4, petalTip: 0xfffcfc, petalBase: 0xf9b2c8, petalDeep: 0xe88ca8,
    fog: 0xb4c2c8, sunDir: [0.34, 0.42, 0.84], sunCol: 0xfff8ee, lanternAmt: 0.0, starAmt: 0.0
  },
  yozakura_lantern: {
    skyTop: 0x0c1630, skyHor: 0x263458, stoneDark: 0x0b101d, stoneWet: 0x1a243a, mossCol: 0x122224,
    waterDeep: 0x091224, waterRim: 0x6484b4, petalTip: 0xf8f2fc, petalBase: 0xedb0cc, petalDeep: 0xd684aa,
    fog: 0x1e2c48, sunDir: [-0.26, 0.40, 0.88], sunCol: 0xc6dcff, lanternAmt: 0.94, starAmt: 0.86
  }
};
const PANO_KEYS = ['shinkai_twilight', 'morning_mist_sakura', 'yozakura_lantern'], _PRELOADED_IMGS = {};
const _hasTheme = (k) => typeof k === 'string' && Object.prototype.hasOwnProperty.call(THEMES, k);
function _resolvePanoUrl(key) {
  const custom = typeof globalThis !== 'undefined' && globalThis.__SAKURA_BLIZZARD_PANO_URLS;
  if (custom && custom[key]) return custom[key];
  try { return new URL('./textures/sakura_blizzard_pano_' + key + '.jpg', import.meta.url).href; } catch (_) { return ''; }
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
function _buildGroveNoise(THREE, rng) {
  const N = 128, mask = N - 1, g0 = new Float32Array(N * N), g1 = new Float32Array(N * N); for (let i = 0; i < N * N; i++) { g0[i] = rng(); g1[i] = rng(); }
  const bilerp = (arr, fx, fy, per) => { const x0 = ((Math.floor(fx) % per) + per) % per, y0 = ((Math.floor(fy) % per) + per) % per, x1 = (x0 + 1) % per, y1 = (y0 + 1) % per, tx = fx - Math.floor(fx), ty = fy - Math.floor(fy), u = tx * tx * (3 - 2 * tx), v = ty * ty * (3 - 2 * ty); return (arr[y0 * N + x0] * (1 - u) + arr[y0 * N + x1] * u) * (1 - v) + (arr[y1 * N + x0] * (1 - u) + arr[y1 * N + x1] * u) * v; };
  const hBuf = new Float32Array(N * N), pBuf = new Float32Array(N * N);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const u = x / N, v = y / N, idx = y * N + x; hBuf[idx] = bilerp(g0, u * 4, v * 4, 4) * 0.54 + bilerp(g0, u * 10 + 1.3, v * 10 + 2.1, 10) * 0.30 + bilerp(g1, u * 22, v * 22, 22) * 0.16; pBuf[idx] = bilerp(g1, u * 6 + 1.7, v * 6 + 0.9, 6) * 0.60 + bilerp(g0, u * 14 + 2.7, v * 14 + 1.9, 14) * 0.40; }
  const nData = new Uint8Array(N * N * 4);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const idx = y * N + x, dx = (hBuf[y * N + ((x + 1) & mask)] - hBuf[y * N + ((x - 1) & mask)]) * 2.4, dz = (hBuf[((y + 1) & mask) * N + x] - hBuf[((y - 1) & mask) * N + x]) * 2.4; nData[idx * 4] = Math.max(0, Math.min(255, Math.round(hBuf[idx] * 255))); nData[idx * 4 + 1] = Math.max(0, Math.min(255, Math.round((0.5 + dx * 0.5) * 255))); nData[idx * 4 + 2] = Math.max(0, Math.min(255, Math.round((0.5 + dz * 0.5) * 255))); nData[idx * 4 + 3] = Math.max(0, Math.min(255, Math.round(pBuf[idx] * 255))); }
  const noiseTex = new THREE.DataTexture(nData, N, N, THREE.RGBAFormat); noiseTex.wrapS = noiseTex.wrapT = THREE.RepeatWrapping; noiseTex.generateMipmaps = true; noiseTex.minFilter = THREE.LinearMipmapLinearFilter; noiseTex.magFilter = THREE.LinearFilter; noiseTex.needsUpdate = true;
  const BN = 64, bData = new Uint8Array(BN * BN * 4);
  for (let y = 0; y < BN; y++) for (let x = 0; x < BN; x++) { const ig = (52.9829189 * ((0.06711056 * x + 0.00583715 * y) % 1.0)) % 1.0, v = Math.max(0, Math.min(255, Math.round(((ig + (rng() - 0.5) * 0.16 + 1.0) % 1.0) * 255))), o = (y * BN + x) * 4; bData[o] = v; bData[o + 1] = v; bData[o + 2] = v; bData[o + 3] = 255; }
  const blueTex = new THREE.DataTexture(bData, BN, BN, THREE.RGBAFormat); blueTex.wrapS = blueTex.wrapT = THREE.RepeatWrapping; blueTex.minFilter = THREE.NearestFilter; blueTex.magFilter = THREE.NearestFilter; blueTex.needsUpdate = true;
  return { noiseTex, blueTex };
}
function groveHeightJS(x, z) {
  const r = Math.hypot(x, z); if (r <= 4.68) return 0.0;
  const moatIn = Math.min(1.0, Math.max(0.0, (r - 4.68) / 1.25)), moatS = moatIn * moatIn * (3.0 - 2.0 * moatIn);
  const bankOut = Math.min(1.0, Math.max(0.0, (r - 22.0) / 8.0)), bankS = bankOut * bankOut * (3.0 - 2.0 * bankOut);
  const undul = (Math.sin(x * 0.13 + z * 0.10) * 0.34 + Math.cos(x * 0.11 - z * 0.14) * 0.26 + 0.38) * bankS;
  return -0.08 * moatS * (1.0 - bankS) + undul;
}
const GLSL_COMMON = `
  float sat(float v) { return clamp(v, 0.0, 1.0); }
  mat2 rot2(float a) { float c = cos(a), s = sin(a); return mat2(c, s, -s, c); }
  vec2 panoUV(vec3 d) { vec3 n = normalize(d); return vec2(fract(-atan(n.x, n.z) * 0.159154943 + 0.5), clamp((n.y + 0.065) / 0.495, 0.004, 0.996)); }
  vec3 softShoulder(vec3 x) { return x / (vec3(1.0) + 0.22 * x); }
  // 《对马岛之魂》统一呼吸阵风 + 涡旋流场（5 cm/s 静谧慢飘 -> 樱吹雪阵风 -> 缓落）
  float gustEnvelope(vec2 p, float t) {
    float wave = 0.5 + 0.5 * sin(t * 0.62 - dot(p, vec2(0.11, 0.07)));
    return 0.36 + 0.64 * pow(wave, 2.2);
  }
  vec3 sakuraWindField(vec3 p, float t, float w, float clx) {
    float g = gustEnvelope(p.xz, t) * (0.55 + 0.75 * w + 0.45 * clx);
    float swirlA = t * 0.85 + p.y * 0.32 + p.x * 0.16;
    vec2 vort = vec2(cos(swirlA), sin(swirlA * 0.88)) * (0.42 + 0.52 * clx);
    return vec3((0.85 + vort.x) * g, sin(t * 1.15 + p.x * 0.28 + p.z * 0.22) * 0.26 * g, (0.28 + vort.y) * g);
  }`;
const SKY_VERT = `varying vec3 vDir; void main() { vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;
const SKY_FRAG = `
  uniform sampler2D uPano, uBlue; uniform float uHasPano, uTime, uClimax, uStarAmt, uLantern; uniform vec3 uTop, uHor, uSunDir, uSunCol; varying vec3 vDir;
  float h31(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); } ${GLSL_COMMON}
  void main() {
    vec3 d = normalize(vDir), L = normalize(uSunDir); float sunDot = sat(dot(d, L)), h = max(0.0, d.y);
    vec3 fallback = mix(uHor, uTop, 1.0 - exp(-h * 3.0)) + uSunCol * (0.18 * pow(sunDot, 5.0) * exp(-h * 3.2));
    vec3 panoCol = mix(uHor, mix(texture2D(uPano, panoUV(d)).rgb, uTop, smoothstep(0.32, 0.50, d.y)), smoothstep(-0.08, 0.01, d.y));
    // 低空湖面水汽薄雾层（压退远岸樱林，拉开近中景 3D 落瓣与远景的空间纵深）
    float lakeMist = exp(-abs(d.y - 0.035) * 11.5) * 0.34;
    vec3 col = mix(mix(fallback, panoCol, uHasPano), uHor, lakeMist) + uSunCol * (0.04 + 0.06 * uClimax) * pow(sunDot, 10.0) * smoothstep(-0.04, 0.36, d.y) * (1.0 - 0.55 * uStarAmt);
    if (uStarAmt > 0.01) { vec3 sp = d * 142.0, cell = floor(sp), fr = fract(sp) - 0.5; float rnd = h31(cell); col += vec3(0.95, 0.97, 1.0) * step(0.985, rnd) * exp(-dot(fr, fr) * 52.0) * smoothstep(0.20, 0.52, d.y) * (0.5 + 0.5 * sin(uTime * 1.6 + rnd * 80.0)) * uStarAmt; }
    gl_FragColor = vec4(clamp(col + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`;
const GROUND_VERT = `varying vec3 vPos, vWorldPos; varying float vCamDist;
  void main() { vPos = position; vec4 wp = modelMatrix * vec4(position, 1.0); vWorldPos = wp.xyz; vec4 mv = viewMatrix * wp; vCamDist = length(mv.xyz) / max(0.001, length(modelMatrix[0].xyz)); gl_Position = projectionMatrix * mv; }`;
const GROUND_FRAG = `
  uniform sampler2D uPano, uNoise, uBlue; uniform float uHasPano, uTime, uClimax, uWind, uLantern;
  uniform vec3 uStoneDark, uStoneWet, uMoss, uWaterDeep, uWaterRim, uPetalTip, uPetalBase, uTop, uHor, uSunDir, uSunCol;
  varying vec3 vPos, vWorldPos; varying float vCamDist; ${GLSL_COMMON}
  void main() {
    vec2 p = vPos.xz; float rad = length(p); vec3 vRay = normalize(vWorldPos - cameraPosition), L = normalize(uSunDir);
    vec4 n0 = texture2D(uNoise, p * 0.14), n1 = texture2D(uNoise, p * 0.52), n2 = texture2D(uNoise, p * 1.35);
    float deckEdge = smoothstep(4.95, 4.35, rad + (n0.r - 0.5) * 0.55), bankMask = smoothstep(21.5, 29.0, rad + (n0.a - 0.5) * 2.2);
    float waterMask = (1.0 - deckEdge) * (1.0 - bankMask);
    // 1. 湿润京都青石舞池（含石板缝隙青苔 + 雨水浅洼镜面倒影 + 边缘积瓣）
    vec2 gRaw = p * 0.72 + (n0.gb - 0.5) * 0.14; gRaw.x += mod(floor(gRaw.y), 2.0) * 0.5; vec2 cell = abs(fract(gRaw) - 0.5);
    float joint = smoothstep(0.465, 0.496, max(cell.x, cell.y));
    float puddle = smoothstep(0.42, 0.72, n0.a * 0.65 + n1.r * 0.35) * (1.0 - joint * 0.85);
    vec3 stN = normalize(vec3((n1.g - 0.5) * 0.28 + (n2.g - 0.5) * 0.14, 1.0, (n1.b - 0.5) * 0.28 + (n2.b - 0.5) * 0.14));
    vec3 flatN = mix(stN, vec3(0.0, 1.0, 0.0), puddle * 0.88);
    vec3 stRef = reflect(vRay, flatN); stRef.y = abs(stRef.y) + 0.025;
    float stFres = 0.04 + 0.84 * pow(1.0 - sat(dot(-vRay, flatN)), 4.2);
    vec3 reflEnv = mix(mix(uHor, uTop, sat(stRef.y * 1.45)), texture2D(uPano, panoUV(stRef)).rgb, uHasPano * 0.86);
    vec3 slateBase = mix(uStoneDark, uStoneWet, 0.35 + 0.45 * n1.r) * (1.0 - joint * 0.30);
    slateBase = mix(slateBase, uMoss * 0.78, joint * smoothstep(0.32, 0.72, n0.r) * 0.85);
    float ndl = sat(dot(flatN, L) * 0.65 + 0.35);
    vec3 slateLit = slateBase * (0.48 + 0.58 * ndl) * mix(vec3(1.0), uSunCol, 0.55);
    float specS = pow(sat(dot(normalize(stRef), L)), 96.0) * (0.18 + 0.78 * puddle);
    slateLit = mix(slateLit, reflEnv * (0.78 + 0.22 * puddle), sat(stFres * (0.28 + 0.62 * puddle))) + uSunCol * specS;
    float crevicePetals = smoothstep(0.68, 0.86, n2.r * 0.65 + n1.a * 0.35) * (joint * 0.75 + smoothstep(2.6, 4.5, rad) * 0.55);
    slateLit = mix(slateLit, mix(uPetalBase, uPetalTip, n2.a) * (0.74 + 0.26 * ndl), clamp(crevicePetals, 0.0, 0.82));
    // 2. 外环镜面樱水（水波菲涅尔倒影 + 流动粉白花筏 Hanaikada）
    vec2 wFlow = vec2(-uTime * 0.028 * (0.6 + 0.5 * uWind), -uTime * 0.016);
    vec2 wn = ((texture2D(uNoise, p * 0.55 + wFlow).gb - 0.5) * 0.55 + (texture2D(uNoise, rot2(0.7) * p * 1.25 - wFlow * 1.4).gb - 0.5) * 0.45) * 0.24;
    vec3 wN = normalize(vec3(-wn.x, 1.0, -wn.y)), wRef = reflect(vRay, wN); wRef.y = abs(wRef.y) + 0.02;
    float wFres = 0.04 + 0.88 * pow(1.0 - sat(dot(-vRay, wN)), 4.6);
    vec3 wRefCol = mix(mix(uHor, uTop, sat(wRef.y * 1.4)), texture2D(uPano, panoUV(wRef)).rgb, uHasPano * 0.90);
    vec3 waterCol = mix(mix(uWaterDeep, uWaterRim, 0.24), wRefCol, 0.28 + 0.66 * wFres) + uSunCol * (1.45 * pow(sat(dot(normalize(wRef), L)), 160.0) * wFres);
    // 花筏丝带（随水流缓慢蜿蜒漂浮的落樱群带）
    vec2 hUV = p * 0.14 + vec2(-uTime * 0.018, sin(p.x * 0.22 + uTime * 0.15) * 0.18);
    float raftBand = smoothstep(0.46, 0.78, texture2D(uNoise, hUV).a * 0.62 + texture2D(uNoise, rot2(0.6) * hUV * 2.1).r * 0.38);
    float raftSpark = smoothstep(0.36, 0.76, texture2D(uNoise, p * 2.4 + wFlow * 3.0).r);
    float hanaikada = raftBand * (0.34 + 0.66 * raftSpark) * smoothstep(4.7, 6.2, rad) * (1.0 - smoothstep(12.0, 15.5, rad));
    waterCol = mix(waterCol, mix(uPetalBase, uPetalTip, raftSpark) * (0.82 + 0.24 * ndl) * mix(vec3(1.0), uSunCol, 0.45), clamp(hanaikada * 0.88, 0.0, 0.88));
    // 3. 远岸青苔樱林坡
    vec3 bankCol = mix(uStoneDark * 0.85, uMoss * 0.95, 0.55 + 0.35 * n0.r) * (0.52 + 0.52 * ndl);
    bankCol = mix(bankCol, mix(uPetalBase, uPetalTip, n1.a) * 0.84, smoothstep(0.50, 0.82, n1.r) * 0.58);
    vec3 surf = mix(mix(bankCol, waterCol, waterMask), slateLit, deckEdge);
    vec3 horizonTarget = mix(uHor, texture2D(uPano, panoUV(vRay)).rgb, uHasPano);
    float airFade = clamp(smoothstep(18.5, 36.0, rad) + (1.0 - exp(-0.00052 * vCamDist * vCamDist)) * 0.44, 0.0, 1.0);
    gl_FragColor = vec4(clamp(mix(softShoulder(surf), horizonTarget, airFade) + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`;
const PETAL3D_VERT = `
  attribute vec4 aOffset, aParams; uniform float uTime, uClimax, uWind;
  varying vec2 vUV; varying float vSeed, vKind, vCamDist, vRad, vGlint; varying vec3 vWorldPos, vNormalW; ${GLSL_COMMON}
  mat3 rotAxis(vec3 ax, float a) {
    ax = normalize(ax); float s = sin(a), c = cos(a), oc = 1.0 - c;
    return mat3(oc*ax.x*ax.x+c, oc*ax.x*ax.y-ax.z*s, oc*ax.z*ax.x+ax.y*s, oc*ax.x*ax.y+ax.z*s, oc*ax.y*ax.y+c, oc*ax.y*ax.z-ax.x*s, oc*ax.z*ax.x-ax.y*s, oc*ax.y*ax.z+ax.x*s, oc*ax.z*ax.z+c);
  }
  void main() {
    vUV = uv; vSeed = aParams.x; vKind = aParams.w; float sc = aOffset.w; vec3 baseP = aOffset.xyz;
    float t = uTime * (0.78 + 0.44 * vSeed), gust = gustEnvelope(baseP.xz, uTime);
    vec3 worldCenter = baseP; mat3 rotM = mat3(1.0);
    if (vKind < 0.5) {
      // 空中真 3D 翻滚樱吹雪：5 cm/s 慢飘 + 阵风横扫 + 双轴自然翻滚
      float fallH = 10.6, fallRate = aParams.y * (0.72 + 0.35 * uWind);
      float yLoop = mod(baseP.y - t * fallRate, fallH) + 0.08;
      vec3 wf = sakuraWindField(vec3(baseP.x, yLoop, baseP.z), uTime, uWind, uClimax);
      float xLoop = mod(baseP.x + uTime * (0.52 + 0.85 * uWind) + wf.x * 1.45 + sin(t * 1.85 + vSeed * 18.0) * 0.72 + 19.0, 38.0) - 19.0;
      float zLoop = mod(baseP.z + uTime * (0.18 + 0.34 * uWind) + wf.z * 1.25 + cos(t * 1.52 + vSeed * 14.0) * 0.62 + 8.0, 34.0) - 8.0;
      worldCenter = vec3(xLoop, max(0.06, yLoop + wf.y * 0.35), zLoop);
      float rx = t * (1.8 + 2.4 * aParams.z) + vSeed * 6.283, ry = t * (2.2 + 2.8 * fract(vSeed * 7.3)) + vSeed * 12.5;
      rotM = rotAxis(vec3(0.92, 0.35, 0.18), rx) * rotAxis(vec3(0.15, 0.96, 0.24), ry);
    } else {
      // 水面花筏与湿石缘真 3D 落瓣（平贴石面与水面，阵风袭来时偶有轻掀滑移）
      float drift = uTime * (0.14 + 0.16 * uWind); float ang = atan(baseP.z, baseP.x) + drift * (0.045 + 0.03 * vSeed);
      float r = length(baseP.xz); worldCenter = vec3(cos(ang) * r, baseP.y, sin(ang) * r);
      float lift = smoothstep(0.74, 0.98, gust * (0.7 + 0.5 * uClimax) * fract(vSeed * 5.7)) * 0.28;
      worldCenter.y += lift; rotM = rotAxis(vec3(0.0, 1.0, 0.0), vSeed * 6.283 + uTime * 0.18) * rotAxis(vec3(1.0, 0.0, 0.0), -1.5708 + lift * 2.2 + (vSeed - 0.5) * 0.18);
    }
    vec3 localV = rotM * (position * sc); vec3 localN = normalize(rotM * normal);
    vec4 wp = modelMatrix * vec4(worldCenter + localV, 1.0); vWorldPos = wp.xyz;
    vNormalW = normalize(mat3(modelMatrix) * localN); vRad = length(worldCenter.xz);
    vec4 mv = viewMatrix * wp; vCamDist = length(mv.xyz) / max(0.001, length(modelMatrix[0].xyz));
    vGlint = abs(vNormalW.y); gl_Position = projectionMatrix * mv;
  }`;
const PETAL3D_FRAG = `
  uniform sampler2D uPano, uBlue; uniform float uHasPano, uClimax;
  uniform vec3 uPetalTip, uPetalBase, uPetalDeep, uHor, uSunDir, uSunCol;
  varying vec2 vUV; varying float vSeed, vKind, vCamDist, vRad, vGlint; varying vec3 vWorldPos, vNormalW; ${GLSL_COMMON}
  void main() {
    if (vCamDist < 0.72) discard;
    // 染井吉野樱花瓣 SDF：水滴卵形轮廓 + 瓣尖标志性心形 V 缺口
    vec2 q = vUV;
    float taper = mix(0.56, 1.08, smoothstep(-0.95, 0.58, q.y));
    float notch = exp(-pow(q.x * 5.2, 2.0)) * smoothstep(0.26, 0.92, q.y) * 0.34;
    float sdf = length(vec2(q.x / max(0.28, taper) * 1.18, q.y * 0.96)) + notch - 0.88;
    float aa = max(0.022, fwidth(sdf) * 1.15); if (sdf > aa * 0.35) discard;
    vec3 vRay = normalize(vWorldPos - cameraPosition), L = normalize(uSunDir);
    vec3 N = normalize(gl_FrontFacing ? vNormalW : -vNormalW);
    float vein = 0.94 + 0.06 * cos(q.x * 16.0) * smoothstep(-0.6, 0.7, q.y);
    vec3 baseCol = mix(uPetalDeep, uPetalBase, smoothstep(-0.85, 0.10, q.y));
    vec3 albedo = mix(baseCol, uPetalTip, smoothstep(-0.08, 0.78, q.y)) * vein * (0.94 + 0.12 * fract(vSeed * 13.7));
    float ndl = sat(dot(N, L) * 0.58 + 0.42);
    // 新海诚《秒速五厘米》逆光彩窗透射 + 翻滚瞬间高光闪点
    float sss = pow(sat(dot(vRay, -L) * 0.52 + 0.48), 2.1) * (0.38 + 0.28 * uClimax);
    float spec = pow(sat(dot(reflect(vRay, N), L)), 24.0) * (0.28 + 0.22 * vGlint);
    vec3 sunTint = mix(vec3(1.0), uSunCol, 0.58);
    vec3 col = albedo * (0.76 + 0.42 * ndl) * sunTint + mix(uPetalBase, uPetalTip, 0.6) * uSunCol * sss + uSunCol * spec;
    vec3 horizonTarget = mix(uHor, texture2D(uPano, panoUV(vRay)).rgb, uHasPano);
    float fade = clamp(smoothstep(15.5, 25.0, vRad) + (1.0 - exp(-0.00040 * vCamDist * vCamDist)) * 0.34, 0.0, 1.0);
    gl_FragColor = vec4(clamp(mix(softShoulder(col), horizonTarget, fade) + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`;
const BOKEH_VERT = `
  attribute float aSeed, aSize, aKind; uniform float uTime, uClimax, uWind, uLantern;
  varying float vAlpha, vKind, vSeed, vRot; ${GLSL_COMMON}
  void main() {
    vKind = aKind; vSeed = aSeed; vec3 p = position; vRot = uTime * (0.9 + 1.4 * fract(aSeed * 9.7)) + aSeed * 6.283;
    if (aKind < 0.5) {
      // 远林 R>12m 落樱幕
      p.y = mod(p.y - uTime * (0.34 + 0.26 * fract(aSeed * 11.3)), 9.2) + 0.25;
      p.x += sin(uTime * 0.9 + aSeed * 15.0) * 0.65;
    } else if (aKind < 1.5) {
      // 暮光浮尘 / 夜樱暖金流萤
      p.y += sin(uTime * (0.9 + 0.8 * aSeed) + aSeed * 24.0) * 0.35;
      p.x += cos(uTime * 0.55 + aSeed * 19.0) * 0.45;
    } else {
      // 前景柔焦散景樱瓣光斑
      p.y = mod(p.y - uTime * (0.28 + 0.20 * aSeed), 5.6) + 0.25;
      p.x = mod(p.x + uTime * (0.42 + 0.55 * uWind) + 8.0, 16.0) - 8.0;
    }
    vec4 mv = modelViewMatrix * vec4(p, 1.0); float ws = max(0.001, length(modelMatrix[0].xyz)), camD = length(mv.xyz) / ws;
    float pulse = (aKind > 0.5 && aKind < 1.5) ? (0.45 + 0.55 * sin(uTime * 2.4 + aSeed * 43.0)) * (0.22 + 0.85 * uLantern) : 1.0;
    float nearF = (aKind > 1.5) ? smoothstep(0.6, 1.4, camD) * (1.0 - smoothstep(4.2, 7.5, camD)) : smoothstep(2.0, 3.8, camD);
    vAlpha = nearF * (1.0 - smoothstep(24.0, 38.0, camD)) * (aKind > 1.5 ? 0.34 : 0.84) * pulse;
    gl_PointSize = clamp(aSize * ws * (1150.0 / max(1.6, -mv.z)), 2.2, (aKind > 1.5) ? 46.0 : ((aKind > 0.5) ? 14.0 : 18.0));
    gl_Position = projectionMatrix * mv;
  }`;
const BOKEH_FRAG = `
  uniform vec3 uPetalTip, uPetalBase, uSunCol; varying float vAlpha, vKind, vSeed, vRot;
  void main() {
    vec2 uv = (gl_PointCoord - 0.5) * 2.0; float r2 = dot(uv, uv); if (r2 > 1.0) discard;
    if (vKind > 0.5 && vKind < 1.5) {
      vec3 gCol = mix(uSunCol, vec3(1.0, 0.86, 0.52), 0.55);
      gl_FragColor = vec4(gCol, clamp(exp(-r2 * 4.5) * (1.0 - r2) * vAlpha, 0.0, 0.92)); return;
    }
    if (vKind > 1.5) {
      float soft = pow(max(0.0, 1.0 - r2), 1.8);
      gl_FragColor = vec4(mix(uPetalBase, uPetalTip, 0.65), clamp(soft * vAlpha, 0.0, 0.42)); return;
    }
    float c = cos(vRot), s = sin(vRot); vec2 q = vec2(c * uv.x - s * uv.y, s * uv.x + c * uv.y);
    float mask = smoothstep(0.88, 0.44, length(vec2(q.x * 1.32, q.y * 0.94)) + exp(-pow(q.x * 4.6, 2.0)) * smoothstep(0.15, 0.85, q.y) * 0.24);
    gl_FragColor = vec4(mix(uPetalBase, uPetalTip, 0.45 + 0.45 * fract(vSeed * 7.1)), clamp(mask * vAlpha, 0.0, 0.92));
  }`;
function _buildCurvedPetalGeo(THREE) {
  // 5 顶点 4 三角鞍形微弯樱花瓣：具真实三维曲率，翻滚时捕捉高光
  const w = 0.036, h = 0.048, cup = 0.011;
  const pts = [[0, 0, 0, 0, 0], [-w, -h, cup, -1, -1], [w, -h, cup, 1, -1], [w, h, -cup * 0.35, 1, 1], [-w, h, -cup * 0.35, -1, 1]];
  const pos = [], uvs = [];
  for (const [a, b, c] of [[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 1]]) {
    for (const i of [a, b, c]) { pos.push(pts[i][0], pts[i][1], pts[i][2]); uvs.push(pts[i][3], pts[i][4]); }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos), 3));
  geo.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(uvs), 2));
  geo.computeVertexNormals(); return geo;
}
export function createStage(kit, opts = {}) {
  const { THREE } = kit, rng = kit.rng(opts.seed ?? 2026);
  let themeKey = _hasTheme(opts.theme) ? opts.theme : STAGE_META.default_theme, disposed = false;
  const pal = THEMES[themeKey], group = new THREE.Group(); group.name = 'SakuraBlizzardGroveSanctuary';
  const { noiseTex, blueTex } = _buildGroveNoise(THREE, kit.rng((opts.seed ?? 2026) ^ 0x5a7c));
  const fallbackTex = new THREE.DataTexture(new Uint8Array([140, 126, 138, 255]), 1, 1, THREE.RGBAFormat); fallbackTex.needsUpdate = true;
  const ownedTextures = new Set([noiseTex, blueTex, fallbackTex]), panoTextures = {}, panoReady = {};
  const ensurePanoTex = (k) => {
    if (panoTextures[k]) return panoTextures[k];
    if (_PRELOADED_IMGS[k]) { const tx = new THREE.Texture(_PRELOADED_IMGS[k]); tx.wrapS = THREE.RepeatWrapping; tx.wrapT = THREE.ClampToEdgeWrapping; tx.minFilter = THREE.LinearFilter; tx.magFilter = THREE.LinearFilter; tx.needsUpdate = true; ownedTextures.add(tx); panoTextures[k] = tx; panoReady[k] = 1.0; return tx; }
    panoTextures[k] = fallbackTex; panoReady[k] = 0.0;
    if (typeof Image !== 'undefined') { const u = _resolvePanoUrl(k); if (u) { const im = new Image(); im.crossOrigin = 'anonymous'; im.onload = () => { if (disposed) return; const tx = new THREE.Texture(im); tx.wrapS = THREE.RepeatWrapping; tx.wrapT = THREE.ClampToEdgeWrapping; tx.minFilter = THREE.LinearFilter; tx.magFilter = THREE.LinearFilter; tx.needsUpdate = true; ownedTextures.add(tx); panoTextures[k] = tx; panoReady[k] = 1.0; if (themeKey === k) for (const uObj of [skyUni, gndUni, pet3Uni]) { uObj.uPano.value = tx; uObj.uHasPano.value = 1.0; } }; im.onerror = () => {}; im.src = u; } }
    return panoTextures[k];
  };
  for (const k of PANO_KEYS) ensurePanoTex(k);
  const initTex = panoTextures[themeKey], initHas = panoReady[themeKey] || 0.0;
  const mkBaseUni = () => ({
    uPano: { value: initTex }, uNoise: { value: noiseTex }, uBlue: { value: blueTex }, uHasPano: { value: initHas }, uTime: { value: 0 }, uClimax: { value: 0 }, uWind: { value: 0.52 },
    uStoneDark: { value: new THREE.Color(pal.stoneDark) }, uStoneWet: { value: new THREE.Color(pal.stoneWet) }, uMoss: { value: new THREE.Color(pal.mossCol) },
    uWaterDeep: { value: new THREE.Color(pal.waterDeep) }, uWaterRim: { value: new THREE.Color(pal.waterRim) },
    uPetalTip: { value: new THREE.Color(pal.petalTip) }, uPetalBase: { value: new THREE.Color(pal.petalBase) }, uPetalDeep: { value: new THREE.Color(pal.petalDeep) },
    uTop: { value: new THREE.Color(pal.skyTop) }, uHor: { value: new THREE.Color(pal.skyHor) }, uSunDir: { value: new THREE.Vector3().fromArray(pal.sunDir) },
    uSunCol: { value: new THREE.Color(pal.sunCol) }, uLantern: { value: pal.lanternAmt }, uStarAmt: { value: pal.starAmt }
  });
  const skyUni = mkBaseUni();
  group.add(new THREE.Mesh(new THREE.SphereGeometry(48.5, 40, 22), new THREE.ShaderMaterial({ uniforms: skyUni, vertexShader: SKY_VERT, fragmentShader: SKY_FRAG, side: THREE.BackSide, depthWrite: false })));
  const gndUni = mkBaseUni(), terGeo = new THREE.PlaneGeometry(80.0, 80.0, 126, 126); terGeo.rotateX(-Math.PI * 0.5);
  const tPos = terGeo.attributes.position; for (let i = 0; i < tPos.count; i++) tPos.setY(i, groveHeightJS(tPos.getX(i), tPos.getZ(i)));
  terGeo.computeVertexNormals();
  const groundMesh = new THREE.Mesh(terGeo, new THREE.ShaderMaterial({ uniforms: gndUni, vertexShader: GROUND_VERT, fragmentShader: GROUND_FRAG }));
  groundMesh.name = 'SakuraMirrorSlateAndMoat'; group.add(groundMesh);
  // 14,000 片真 3D 鞍形弯曲翻滚樱花瓣（56,000 tris，总三角面 89,432 <= 250,000）
  const AIR_N = 10500, REST_N = 3500, PETAL_N = AIR_N + REST_N;
  const pGeo3 = _buildCurvedPetalGeo(THREE), aOff = new Float32Array(PETAL_N * 4), aPar = new Float32Array(PETAL_N * 4);
  for (let i = 0; i < PETAL_N; i++) {
    const isAir = i < AIR_N, seed = rng();
    if (isAir) {
      const isNear = i < 2800;
      aOff[i * 4] = isNear ? rng.range(-7.5, 7.5) : rng.range(-18.5, 18.5);
      aOff[i * 4 + 1] = rng.range(0.15, isNear ? 6.5 : 10.6);
      aOff[i * 4 + 2] = isNear ? rng.range(-4.5, 11.5) : rng.range(-7.5, 25.5);
      aOff[i * 4 + 3] = rng.range(0.75, 1.42);
      aPar[i * 4] = seed; aPar[i * 4 + 1] = rng.range(0.32, 0.72); aPar[i * 4 + 2] = rng.range(0.55, 1.35); aPar[i * 4 + 3] = 0.0;
    } else {
      const isRim = rng() < 0.35, rad = isRim ? rng.range(2.9, 4.6) : rng.range(5.0, 14.2), ang = rng.range(-Math.PI, Math.PI);
      const px = Math.cos(ang) * rad, pz = Math.sin(ang) * rad;
      aOff[i * 4] = px; aOff[i * 4 + 1] = groveHeightJS(px, pz) + 0.015; aOff[i * 4 + 2] = pz; aOff[i * 4 + 3] = rng.range(0.72, 1.25);
      aPar[i * 4] = seed; aPar[i * 4 + 1] = 0.0; aPar[i * 4 + 2] = 0.0; aPar[i * 4 + 3] = 1.0;
    }
  }
  pGeo3.setAttribute('aOffset', new THREE.InstancedBufferAttribute(aOff, 4));
  pGeo3.setAttribute('aParams', new THREE.InstancedBufferAttribute(aPar, 4));
  const pet3Uni = mkBaseUni(), pet3Inst = new THREE.InstancedMesh(pGeo3, new THREE.ShaderMaterial({
    uniforms: pet3Uni, vertexShader: PETAL3D_VERT, fragmentShader: PETAL3D_FRAG, side: THREE.DoubleSide, transparent: false, depthWrite: true, extensions: { derivatives: true }
  }), PETAL_N);
  pet3Inst.name = 'SakuraBlizzard3DPetals'; pet3Inst.frustumCulled = false;
  const dummy = new THREE.Object3D();
  for (let i = 0; i < PETAL_N; i++) { const a = (i / PETAL_N) * Math.PI * 2; dummy.position.set(Math.cos(a) * 3.6, 0.002, Math.sin(a) * 3.6); dummy.scale.setScalar(0.001); dummy.updateMatrix(); pet3Inst.setMatrixAt(i, dummy.matrix); }
  pet3Inst.instanceMatrix.needsUpdate = true; group.add(pet3Inst);
  // 18,000 远林 R>12m 落樱幕 + 暖金流萤浮尘 + 前景柔焦散景
  const FAR_N = 12000, GLOW_N = 4000, BOK_N = 2000, TOT_B = FAR_N + GLOW_N + BOK_N;
  const bPos = new Float32Array(TOT_B * 3), bSeed = new Float32Array(TOT_B), bSize = new Float32Array(TOT_B), bKind = new Float32Array(TOT_B);
  for (let i = 0; i < TOT_B; i++) {
    if (i < FAR_N) { const rad = 12.2 + Math.pow(rng(), 1.1) * 16.0, ang = rng.range(-Math.PI, Math.PI); bPos[i * 3] = Math.sin(ang) * rad; bPos[i * 3 + 1] = rng.range(0.3, 9.4); bPos[i * 3 + 2] = Math.cos(ang) * rad; bSize[i] = rng.range(0.06, 0.13); bKind[i] = 0.0; }
    else if (i < FAR_N + GLOW_N) { const rad = 2.6 + Math.pow(rng(), 0.85) * 18.0, ang = rng.range(-Math.PI, Math.PI); bPos[i * 3] = Math.sin(ang) * rad; bPos[i * 3 + 1] = rng.range(0.35, 5.4); bPos[i * 3 + 2] = Math.cos(ang) * rad; bSize[i] = rng.range(0.032, 0.068); bKind[i] = 1.0; }
    else { bPos[i * 3] = rng.range(-7.5, 7.5); bPos[i * 3 + 1] = rng.range(0.35, 5.4); bPos[i * 3 + 2] = rng.range(-5.5, 4.5); bSize[i] = rng.range(0.075, 0.155); bKind[i] = 2.0; }
    bSeed[i] = rng();
  }
  const bGeo = new THREE.BufferGeometry(); bGeo.setAttribute('position', new THREE.BufferAttribute(bPos, 3));
  bGeo.setAttribute('aSeed', new THREE.BufferAttribute(bSeed, 1)); bGeo.setAttribute('aSize', new THREE.BufferAttribute(bSize, 1)); bGeo.setAttribute('aKind', new THREE.BufferAttribute(bKind, 1));
  const bokUni = { uTime: { value: 0 }, uClimax: { value: 0 }, uWind: { value: 0.52 }, uLantern: { value: pal.lanternAmt }, uPetalTip: { value: new THREE.Color(pal.petalTip) }, uPetalBase: { value: new THREE.Color(pal.petalBase) }, uSunCol: { value: new THREE.Color(pal.sunCol) } };
  const bokPts = new THREE.Points(bGeo, new THREE.ShaderMaterial({ uniforms: bokUni, vertexShader: BOKEH_VERT, fragmentShader: BOKEH_FRAG, transparent: true, depthWrite: false }));
  bokPts.name = 'SakuraCanopyAndBokeh'; group.add(bokPts);
  function update(bus = {}) {
    const t = Number.isFinite(Number(bus.time)) ? Number(bus.time) : 0, climax = Number.isFinite(Number(bus.climax)) ? Math.max(0, Math.min(2, Number(bus.climax))) : 0;
    const mid = Number.isFinite(Number(bus.mid)) ? Math.max(0, Math.min(2, Number(bus.mid))) : 0.35, rawW = bus.wind !== undefined ? Number(bus.wind) : NaN;
    const wind = Number.isFinite(rawW) ? Math.max(0, Math.min(2, rawW)) : (0.48 + 0.52 * climax + 0.16 * mid);
    for (const uObj of [skyUni, gndUni, pet3Uni, bokUni]) { uObj.uTime.value = t; uObj.uClimax.value = climax; if (uObj.uWind) uObj.uWind.value = wind; }
  }
  function setTheme(nextKey) {
    if (!_hasTheme(nextKey)) return false;
    themeKey = nextKey; const np = THEMES[themeKey], tx = ensurePanoTex(themeKey), has = panoReady[themeKey] || 0.0;
    for (const uni of [skyUni, gndUni, pet3Uni]) {
      uni.uPano.value = tx; uni.uHasPano.value = has; uni.uStoneDark.value.setHex(np.stoneDark); uni.uStoneWet.value.setHex(np.stoneWet);
      uni.uMoss.value.setHex(np.mossCol); uni.uWaterDeep.value.setHex(np.waterDeep); uni.uWaterRim.value.setHex(np.waterRim);
      uni.uPetalTip.value.setHex(np.petalTip); uni.uPetalBase.value.setHex(np.petalBase); uni.uPetalDeep.value.setHex(np.petalDeep);
      uni.uTop.value.setHex(np.skyTop); uni.uHor.value.setHex(np.skyHor); uni.uSunDir.value.fromArray(np.sunDir); uni.uSunCol.value.setHex(np.sunCol);
      uni.uLantern.value = np.lanternAmt; uni.uStarAmt.value = np.starAmt;
    }
    bokUni.uLantern.value = np.lanternAmt; bokUni.uPetalTip.value.setHex(np.petalTip); bokUni.uPetalBase.value.setHex(np.petalBase); bokUni.uSunCol.value.setHex(np.sunCol);
    return true;
  }
  update({});
  return { group, update, setTheme, dispose: () => { disposed = true; for (const tx of ownedTextures) tx.dispose(); ownedTextures.clear(); } };
}
