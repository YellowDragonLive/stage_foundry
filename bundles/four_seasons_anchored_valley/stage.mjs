/**
 * data/stages/js_stages/four_seasons_anchored_valley.mjs
 * 同址四季山溪谷（ANCHORED FOUR-SEASONS VALLEY · 单一场景连续着色器延时蜕变）
 *
 * §0 STAGE_META / SEASON_PALETTES / TIMELAPSE_SCHEDULE 单一受控表
 * §1 createStage() 主干装配（天空穹顶 -> 恒定山溪地形 -> 三维四季交叉渐隐落英/叶/雪/萤火池 -> update/setTheme/dispose）
 * §2 GLSL 着色器与程序化几何/噪声纯算子（双环景交叉溶变 + 恒定 S 形浅溪结冰蜕变 + SDF 3D 鞍形落瓣/红枫/银杏/雪晶）
 */
// §0 单一受控表 ---------------------------------------------------------------
export const STAGE_META = {
  id: 'four_seasons_anchored_valley', title: '同址四季山溪谷 · 像素锁远山与 S 形浅溪延时蜕变 (ANCHORED FOUR SEASONS)',
  engine: 'vmd_stage_module_v1', topology: 'arena_360', deck_radius_m: 4.4,
  safe_camera_yaw_deg: [-180, 180], recommended_camera_dist_m: [3.6, 8.8], default_theme: 'timelapse', pmrem_preset: 'lotus'
};
const SEASON_KEYS = ['spring', 'summer', 'autumn', 'winter'];
const THEME_TO_SEASON = { spring_dawn: 0.0, summer_noon: 1.0, autumn_dusk: 2.0, winter_moon: 3.0, dawn_return: 3.999 };
// 四季物理调色真源（春晨薄雾 -> 夏晴朗日 -> 秋暮鎏金 -> 冬夜寒月银雪）
const PAL = [
  { skyTop: 0x628ca8, skyHor: 0xd8d6d2, stone: 0x3b4244, stoneWet: 0x5c686a, moss: 0x4b7444, bank: 0x5c8a4a, bankTip: 0x90be6e, waterDeep: 0x2f5f72, waterShal: 0x7cb0b8, caustic: 0x86c8ce, snow: 0xdfe9f4, freeze: 0.0, sunDir: [0.46, 0.34, 0.82], sunCol: 0xfff0dc, moonAmt: 0.0, starAmt: 0.0, fog: 0xbac6c4, firefly: 0.0, leafA: 0xffb8cc, leafB: 0xfff2f6 },
  { skyTop: 0x367cb8, skyHor: 0xbde0ee, stone: 0x4e5454, stoneWet: 0x6e7c7e, moss: 0x367236, bank: 0x387836, bankTip: 0x74b84c, waterDeep: 0x165e84, waterShal: 0x3eb4c4, caustic: 0x92f0f8, snow: 0xdcebf6, freeze: 0.0, sunDir: [0.32, 0.62, 0.72], sunCol: 0xfff8e6, moonAmt: 0.0, starAmt: 0.0, fog: 0x9bc8d8, firefly: 0.38, leafA: 0x76c252, leafB: 0xbce67c },
  { skyTop: 0x3b4a6c, skyHor: 0xdda272, stone: 0x383230, stoneWet: 0x5a4c44, moss: 0x60542c, bank: 0x8a5e28, bankTip: 0xd48e32, waterDeep: 0x2c2b32, waterShal: 0x805e42, caustic: 0xd8a86a, snow: 0xe6ddd4, freeze: 0.0, sunDir: [0.52, 0.22, 0.82], sunCol: 0xffc88a, moonAmt: 0.0, starAmt: 0.14, fog: 0xbc8c6c, firefly: 0.18, leafA: 0xe63b24, leafB: 0xffc83c },
  { skyTop: 0x0e182e, skyHor: 0x324664, stone: 0x242e3c, stoneWet: 0x3e4e62, moss: 0x364a58, bank: 0xa6bcd2, bankTip: 0xeaf2fc, waterDeep: 0x0c1a2e, waterShal: 0x2b4a6c, caustic: 0x8ab8e4, snow: 0xeaf2fc, freeze: 1.0, sunDir: [-0.48, 0.44, 0.76], sunCol: 0xcce2ff, moonAmt: 1.0, starAmt: 0.88, fog: 0x2b3e58, firefly: 0.0, leafA: 0xeef6ff, leafB: 0xc8e0ff }
];
// 严格对齐 101.6s 意大利咏叹调情绪弧：驻留 + 3.0s 连续着色器蜕变
const TIMELAPSE_CURVE = [
  [0.0, 0.0], [45.6, 0.0], [48.6, 1.0], [65.4, 1.0], [68.4, 2.0], [78.6, 2.0], [81.6, 3.0], [95.0, 3.0], [100.8, 3.82]
];
const _PRELOADED = {};
const _hasProp = (o, k) => typeof k === 'string' && Object.prototype.hasOwnProperty.call(o, k);
function _resolvePanoUrl(key) {
  try { return new URL('./textures/anchored_valley_pano_' + key + '.jpg', import.meta.url).href; } catch (_) { return ''; }
}
async function _preloadAllPanos() {
  if (typeof Image === 'undefined') return;
  await Promise.all(SEASON_KEYS.map((k) => new Promise((res) => {
    const url = _resolvePanoUrl(k); if (!url) { res(); return; }
    const img = new Image(); img.crossOrigin = 'anonymous';
    img.onload = () => { _PRELOADED[k] = img; if (typeof img.decode === 'function') img.decode().then(res, res); else res(); };
    img.onerror = () => res(); img.src = url;
  })));
}
_preloadAllPanos();
function _smooth(u) { const c = Math.max(0, Math.min(1, u)); return c * c * (3 - 2 * c); }
function _seasonFromTime(tSec) {
  if (tSec <= TIMELAPSE_CURVE[0][0]) return TIMELAPSE_CURVE[0][1];
  for (let i = 0; i < TIMELAPSE_CURVE.length - 1; i++) {
    const [t0, s0] = TIMELAPSE_CURVE[i], [t1, s1] = TIMELAPSE_CURVE[i + 1];
    if (tSec <= t1) return s0 + (s1 - s0) * _smooth((tSec - t0) / Math.max(1e-4, t1 - t0));
  }
  return TIMELAPSE_CURVE[TIMELAPSE_CURVE.length - 1][1];
}
function _mixHex(THREE, a, b, f) { return new THREE.Color(a).lerp(new THREE.Color(b), f); }
// §2 GLSL 着色器与几何算子 ----------------------------------------------------
// 恒定 S 形浅溪中心线：从前景右侧贴舞坪 (r=4.4m) 蜿蜒绕向远山谷口 (z>0, 略偏左连向古树)
function brookCenterJS(z) { return 3.85 * Math.cos(z * 0.14) - 1.35 * Math.sin(z * 0.08) + 0.55; }
function valleyHeightJS(x, z) {
  const r = Math.hypot(x, z);
  const deckFlat = Math.max(0, Math.min(1, (r - 3.95) / 1.15)), dMask = deckFlat * deckFlat * (3 - 2 * deckFlat);
  const bx = brookCenterJS(z), halfW = 1.65 + 0.55 * Math.sin(z * 0.18 + 0.6);
  const inBrook = Math.exp(-Math.pow((x - bx) / halfW, 2.0) * 1.45) * Math.max(0, Math.min(1, (z + 6.0) / 5.0));
  const riverCut = -0.14 * inBrook * dMask;
  const bankRoll = (0.28 + 0.24 * Math.sin(x * 0.14 + z * 0.11) + 0.18 * Math.cos(x * 0.12 - z * 0.15)) * (1.0 - 0.85 * inBrook) * dMask;
  const rimRise = Math.pow(Math.max(0, r - 15.0) * 0.055, 1.32) * (1.0 - 0.72 * inBrook);
  return Math.max(-0.18, riverCut + bankRoll + rimRise);
}
const GLSL_COMMON = `
  float sat(float v) { return clamp(v, 0.0, 1.0); }
  mat2 rot2(float a) { float c = cos(a), s = sin(a); return mat2(c, s, -s, c); }
  // 居中非克隆环景 UV：hero 中心 (+Z) 精确对准 u=0.50；v = n.y*1.95 + 0.30 让地平线精准落位并完整露出古树树冠与入道云
  vec2 panoUV(vec3 d) { vec3 n = normalize(d); return vec2(fract(-atan(n.x, n.z) * 0.159154943 + 0.5), clamp(n.y * 1.95 + 0.30, 0.004, 0.996)); }
  vec3 softShoulder(vec3 x) { return x / (vec3(1.0) + 0.22 * x); }
  float brookX(float z) { return 3.85 * cos(z * 0.14) - 1.35 * sin(z * 0.08) + 0.55; }
  float brookW(float z) { return 1.65 + 0.55 * sin(z * 0.18 + 0.6); }
  float hash21(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float h31(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
  float voronoiCaustic(vec2 uv, float t) {
    vec2 g = floor(uv), f = fract(uv); float md = 8.0, md2 = 8.0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
      vec2 o = vec2(float(x), float(y)), rnd = vec2(hash21(g + o), hash21(g + o + 19.7));
      vec2 q = o + 0.5 + 0.42 * sin(t + 6.283 * rnd) - f; float dd = dot(q, q);
      if (dd < md) { md2 = md; md = dd; } else if (dd < md2) md2 = dd;
    }
    return pow(sat(1.0 - (md2 - md) * 2.1), 2.6);
  }
  float iceCrackDist(vec2 p) {
    vec2 g = floor(p), f = fract(p); float d1 = 8.0, d2 = 8.0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
      vec2 o = vec2(float(x), float(y)), r = vec2(hash21(g + o), hash21(g + o + 31.4));
      vec2 q = o + 0.18 + 0.64 * r - f; float dd = dot(q, q);
      if (dd < d1) { d2 = d1; d1 = dd; } else if (dd < d2) d2 = dd;
    }
    return sqrt(d2) - sqrt(d1);
  }`;
const SKY_VERT = `varying vec3 vDir; void main() { vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;
const SKY_FRAG = `
  uniform sampler2D uPanoA, uPanoB, uBlue; uniform float uHasA, uHasB, uPanoBlend, uTime, uClimax, uMoonAmt, uStarAmt;
  uniform vec3 uTop, uHor, uSunDir, uSunCol; varying vec3 vDir; ${GLSL_COMMON}
  void main() {
    vec3 d = normalize(vDir), L = normalize(uSunDir); float sunDot = sat(dot(d, L)), h = max(0.0, d.y);
    vec3 fallback = mix(uHor, uTop, 1.0 - exp(-h * 2.9)) + uSunCol * (0.14 * pow(sunDot, 6.0) * exp(-h * 3.0));
    vec2 uv = panoUV(d);
    vec3 pA = mix(fallback, mix(uHor, mix(texture2D(uPanoA, uv).rgb, uTop, smoothstep(0.36, 0.54, d.y)), smoothstep(-0.08, -0.01, d.y)), uHasA);
    vec3 pB = mix(fallback, mix(uHor, mix(texture2D(uPanoB, uv).rgb, uTop, smoothstep(0.36, 0.54, d.y)), smoothstep(-0.08, -0.01, d.y)), uHasB);
    vec3 col = mix(pA, pB, uPanoBlend);
    float mist = exp(-abs(d.y - 0.025) * 13.0) * 0.24;
    col = mix(col, uHor, mist) + uSunCol * (0.04 + 0.05 * uClimax) * pow(sunDot, 11.0) * smoothstep(-0.04, 0.40, d.y) * (1.0 - 0.72 * uMoonAmt);
    // 偏右上开阔天际线精巧孤月（避开古树与中央主角头顶）
    if (uMoonAmt > 0.01) {
      vec3 mDir = normalize(vec3(0.06, 0.25, 0.96)); float md = sat(dot(d, mDir));
      float disc = smoothstep(0.99945, 0.99972, md), halo = 0.20 * pow(md, 60.0) + 0.06 * pow(md, 14.0);
      col += vec3(0.90, 0.94, 1.0) * (disc * 1.10 + halo) * uMoonAmt;
    }
    if (uStarAmt > 0.01) {
      vec3 sp = d * 142.0, cell = floor(sp), fr = fract(sp) - 0.5; float rnd = h31(cell);
      col += vec3(0.94, 0.97, 1.0) * step(0.985, rnd) * exp(-dot(fr, fr) * 52.0) * smoothstep(0.18, 0.48, d.y) * (0.5 + 0.5 * sin(uTime * 1.7 + rnd * 80.0)) * uStarAmt;
    }
    gl_FragColor = vec4(clamp(col + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`;
const GROUND_VERT = `varying vec3 vPos, vWorldPos; varying float vCamDist;
  void main() { vPos = position; vec4 wp = modelMatrix * vec4(position, 1.0); vWorldPos = wp.xyz; vec4 mv = viewMatrix * wp; vCamDist = length(mv.xyz) / max(0.001, length(modelMatrix[0].xyz)); gl_Position = projectionMatrix * mv; }`;
const GROUND_FRAG = `
  uniform sampler2D uPanoA, uPanoB, uNoise, uBlue; uniform float uHasA, uHasB, uPanoBlend, uTime, uClimax, uWind, uFreeze, uSnowAmt, uSeasonPos;
  uniform vec3 uStone, uStoneWet, uMoss, uBank, uBankTip, uWaterDeep, uWaterShal, uCaustic, uSnow, uTop, uHor, uSunDir, uSunCol, uLeafA, uLeafB;
  varying vec3 vPos, vWorldPos; varying float vCamDist; ${GLSL_COMMON}
  vec3 sampleEnv(vec3 dir) {
    vec2 uv = panoUV(dir); vec3 fb = mix(uHor, uTop, sat(dir.y * 1.4));
    vec3 a = mix(fb, texture2D(uPanoA, uv).rgb, uHasA * 0.90), b = mix(fb, texture2D(uPanoB, uv).rgb, uHasB * 0.90);
    return mix(a, b, uPanoBlend);
  }
  void main() {
    vec2 p = vPos.xz; float rad = length(p); vec3 vRay = normalize(vWorldPos - cameraPosition), L = normalize(uSunDir);
    vec4 n0 = texture2D(uNoise, p * 0.14), n1 = texture2D(uNoise, p * 0.54), n2 = texture2D(uNoise, p * 1.42);
    // 恒定 S 形浅溪锚点 + 岸边不规则青石舞坪（零穿水）
    float bx = brookX(p.y), hw = brookW(p.y), bDist = abs(p.x - bx) + (n0.r - 0.5) * 0.65;
    float deckMask = smoothstep(4.55, 3.65, rad + (n0.a - 0.5) * 0.55);
    float brookMask = (1.0 - deckMask) * smoothstep(hw + 0.55, hw - 0.35, bDist) * smoothstep(-7.5, -1.5, p.y);
    float shoreBank = (1.0 - deckMask) * (1.0 - brookMask);
    // 1. 岸边自然河石苔坪（有机噪声柔边接缝 + 苔藓斑驳 + 雨洼镜面，告别方形瓷砖线）
    vec2 gRaw = p * 0.62 + (n0.gb - 0.5) * 0.42 + (n1.gb - 0.5) * 0.16; gRaw.x += mod(floor(gRaw.y), 2.0) * 0.46; vec2 cell = abs(fract(gRaw) - 0.5);
    float cornerDist = length(max(cell - vec2(0.32), vec2(0.0)));
    float joint = smoothstep(0.11, 0.18, cornerDist + (n2.r - 0.5) * 0.045);
    float puddle = smoothstep(0.42, 0.72, n0.a * 0.62 + n1.r * 0.38) * (1.0 - joint * 0.88) * (1.0 - uSnowAmt * 0.78);
    vec3 stN = normalize(vec3((n1.g - 0.5) * 0.30 + (n2.g - 0.5) * 0.14, 1.0, (n1.b - 0.5) * 0.30 + (n2.b - 0.5) * 0.14));
    vec3 dN = mix(stN, vec3(0.0, 1.0, 0.0), puddle * 0.86), dRef = reflect(vRay, dN); dRef.y = abs(dRef.y) + 0.025;
    float dFres = 0.04 + 0.80 * pow(1.0 - sat(dot(-vRay, dN)), 4.0);
    vec3 deckBase = mix(mix(uStone, uStoneWet, puddle * 0.65 + n1.a * 0.24), uMoss, clamp(joint * 0.82 + n0.r * 0.18 * (1.0 - puddle), 0.0, 1.0)) * (0.68 + 0.40 * sat(dot(dN, L)));
    float snowRim = smoothstep(0.24, 0.72, n0.r * 0.56 + joint * 0.44 + smoothstep(2.0, 4.2, rad) * 0.44) * uSnowAmt;
    deckBase = mix(deckBase, sampleEnv(dRef), dFres * mix(0.22, 0.72, puddle));
    deckBase = mix(deckBase, uSnow * (0.58 + 0.36 * sat(dot(vec3(0.0, 1.0, 0.0), L))), snowRim * 0.78);
    // 2. 草岸河坡（春青绿 -> 夏浓翠 -> 秋赭金 -> 冬厚雪绒面）
    float bankGrad = smoothstep(0.25, 0.82, n0.r * 0.55 + n1.a * 0.45);
    vec3 bankCol = mix(uBank, uBankTip, bankGrad) * (0.62 + 0.44 * sat(dot(vec3(0.0, 1.0, 0.0), L)));
    float litterBand = (1.0 - uSnowAmt) * smoothstep(0.55, 0.85, n1.r) * (smoothstep(0.2, 0.9, uSeasonPos) * (1.0 - smoothstep(1.1, 1.4, uSeasonPos)) * 0.35 + smoothstep(1.6, 2.3, uSeasonPos) * 0.55);
    bankCol = mix(bankCol, mix(uLeafA, uLeafB, n2.r), litterBand * 0.65);
    float bankSnow = smoothstep(0.18, 0.72, uSnowAmt * 1.25 - (1.0 - n0.a) * 0.35);
    bankCol = mix(bankCol, uSnow * (0.58 + 0.42 * sat(dot(stN, L))), bankSnow * 0.94);
    // 3. 恒定 S 形浅溪（有机域扭曲焦散消六边形网格 + 春浮樱 / 夏碧波 / 秋红叶金镜 / 冬裂纹冰封）
    vec2 wFlow = p * 0.52 + vec2(0.0, -uTime * 0.14);
    vec2 wn = ((texture2D(uNoise, wFlow).gb - 0.5) * 0.55 + (texture2D(uNoise, rot2(0.6) * p * 1.15 - vec2(0.0, uTime * 0.09)).gb - 0.5) * 0.45) * 0.18;
    vec3 wN = normalize(vec3(-wn.x, 1.0, -wn.y)), wRef = reflect(vRay, wN); wRef.y = abs(wRef.y) + 0.02;
    float wDepth = smoothstep(hw + 0.1, hw * 0.18, bDist);
    vec2 cwWarp = (texture2D(uNoise, p * 0.28 + vec2(uTime * 0.04, -uTime * 0.05)).gb - 0.5) * 1.65 + wn * 3.8;
    vec2 cw = p * 1.42 + cwWarp;
    float cR = voronoiCaustic(cw + vec2(0.04, 0.02), uTime * 0.9), cG = voronoiCaustic(cw, uTime * 0.9), cB = voronoiCaustic(cw - vec2(0.04, 0.02), uTime * 0.9);
    vec3 waterBody = mix(uWaterShal, uWaterDeep, wDepth * 0.78) + uCaustic * pow(vec3(cR, cG, cB), vec3(1.55)) * (0.24 + 0.30 * (1.0 - wDepth)) * (1.0 - uFreeze);
    float wFres = 0.08 + 0.84 * pow(1.0 - sat(dot(-vRay, wN)), 3.6);
    vec3 liqCol = mix(waterBody, sampleEnv(wRef), clamp(wFres * 0.90, 0.18, 0.92));
    liqCol += uSunCol * pow(sat(dot(normalize(wRef), L)), 120.0) * (1.1 + 0.4 * uClimax) * wFres;
    // 冰封掩码：岸边先结霜冰，随后迅速封满整个 S 形浅溪
    float edgeIce = smoothstep(0.0, 0.75, uFreeze * 1.45 - wDepth * 0.62 + (n0.r - 0.5) * 0.22);
    vec2 iw = p + vec2(sin(p.y * 0.8), cos(p.x * 0.8)) * 0.28;
    float cSurf = 1.0 - smoothstep(0.004, 0.018, iceCrackDist(iw * 0.52));
    float cDeep = 1.0 - smoothstep(0.007, 0.030, iceCrackDist(iw * 0.88 - vRay.xz * 0.18 + vec2(3.1, -2.4)));
    vec3 iceRef = reflect(vRay, normalize(vec3((cSurf - cDeep) * 0.08, 1.0, (cDeep - cSurf) * 0.06))); iceRef.y = abs(iceRef.y) + 0.02;
    vec3 iceCol = mix(uWaterDeep * 0.92 + vec3(0.14, 0.26, 0.40) * (cSurf * 0.58 + cDeep * 0.30), sampleEnv(iceRef), clamp(0.28 + 0.55 * wFres, 0.22, 0.82));
    iceCol = mix(iceCol, uSnow, smoothstep(0.45, 0.92, (1.0 - wDepth) * uFreeze + n1.a * 0.25) * 0.65);
    vec3 brookCol = mix(liqCol, iceCol, edgeIce);
    vec3 col = deckBase * deckMask + shoreBank * bankCol + brookMask * brookCol;
    vec3 horTarget = sampleEnv(vRay);
    float airFade = clamp(smoothstep(18.0, 38.0, rad) + (1.0 - exp(-0.00042 * vCamDist * vCamDist)) * 0.38, 0.0, 1.0);
    gl_FragColor = vec4(clamp(mix(softShoulder(col), horTarget, airFade) + (texture2D(uBlue, gl_FragCoord.xy / 64.0).r - 0.5) * 0.007, 0.0, 1.0), 1.0);
  }`;
// 3D 鞍形弯曲落瓣/枫叶/银杏/雪晶共享几何与着色器（uMorph: 0=樱瓣, 1=细叶/萤光, 2=鸡爪枫+银杏, 3=六角雪晶）
const PART_VERT = `
  attribute vec4 aOffset, aParams; uniform float uTime, uClimax, uWind, uSeasonPos;
  varying vec2 vUV; varying float vSeed, vKind, vSeason, vCamDist; varying vec3 vNormalW, vWorldPos; ${GLSL_COMMON}
  mat3 rotAxis(vec3 ax, float a) {
    ax = normalize(ax); float s = sin(a), c = cos(a), oc = 1.0 - c;
    return mat3(oc*ax.x*ax.x+c, oc*ax.x*ax.y-ax.z*s, oc*ax.z*ax.x+ax.y*s, oc*ax.x*ax.y+ax.z*s, oc*ax.y*ax.y+c, oc*ax.y*ax.z-ax.x*s, oc*ax.z*ax.x-ax.y*s, oc*ax.y*ax.z+ax.x*s, oc*ax.z*ax.z+c);
  }
  void main() {
    vUV = uv; vSeed = aParams.x; vKind = aParams.w; vSeason = uSeasonPos;
    float sNorm = mod(uSeasonPos, 4.0);
    // 夏昼极稀疏清爽（保留少量翠叶），春樱/秋枫/冬雪丰盈自然
    float wSp = clamp(1.0 - abs(sNorm) * 1.1, 0.0, 1.0) + clamp(1.0 - abs(sNorm - 4.0) * 1.1, 0.0, 1.0);
    float wSu = clamp(1.0 - abs(sNorm - 1.0) * 1.25, 0.0, 1.0);
    float wAu = clamp(1.0 - abs(sNorm - 2.0) * 1.15, 0.0, 1.0);
    float wWi = clamp(1.0 - abs(sNorm - 3.0) * 1.15, 0.0, 1.0);
    float densityKeep = (vKind < 0.5) ? (wSp + wAu + wWi + wSu * 0.22) : (wSp * 0.65 + wAu * 0.85 + wWi * 0.2);
    float sc = aOffset.w * clamp(densityKeep * 1.1, 0.0, 1.0) * (0.72 + 0.35 * wWi);
    vec3 bp = aOffset.xyz; float t = uTime * (0.55 + 0.55 * vSeed);
    vec3 wc = bp; mat3 rm = mat3(1.0);
    if (vKind < 0.5) {
      float fallSpd = mix(0.68, 1.25, wWi) * (0.75 + 0.55 * fract(vSeed * 7.3));
      wc.y = mod(bp.y - uTime * fallSpd + 11.0, 11.0) + 0.12;
      float sway = sin(t * 1.2 + bp.y * 0.45 + vSeed * 6.28) * (0.45 + 0.35 * uWind);
      wc.x = mod(bp.x + uTime * (0.65 * (1.0 - 0.55 * wWi)) + sway + 18.0, 36.0) - 18.0;
      wc.z = mod(bp.z + cos(t * 0.9 + vSeed * 9.1) * 0.45 + 10.0, 32.0) - 10.0;
      rm = rotAxis(vec3(0.0, 1.0, 0.0), t * 0.9 + vSeed * 6.28) * rotAxis(vec3(1.0, 0.3, 0.4), t * 1.3 + vSeed * 12.0);
    } else {
      // 平贴浅溪与岸石（绕 X -π/2 绝不竖插地面）
      float drift = (1.0 - wWi) * mod(uTime * 0.32 + vSeed * 14.0, 14.0) - 7.0;
      wc = vec3(bp.x, bp.y + 0.012, bp.z + (length(bp.xz) > 4.6 ? drift * 0.25 : 0.0));
      rm = rotAxis(vec3(0.0, 1.0, 0.0), vSeed * 6.283 + uTime * 0.08) * rotAxis(vec3(1.0, 0.0, 0.0), -1.5708);
    }
    vec4 wp = modelMatrix * vec4(wc + rm * (position * sc), 1.0);
    vWorldPos = wp.xyz; vNormalW = normalize(mat3(modelMatrix) * normalize(rm * normal));
    vec4 mv = viewMatrix * wp; vCamDist = length(mv.xyz) / max(0.001, length(modelMatrix[0].xyz));
    gl_Position = projectionMatrix * mv;
  }`;
const PART_FRAG = `
  uniform vec3 uLeafA, uLeafB, uSunCol, uFog; uniform float uSeasonPos;
  varying vec2 vUV; varying float vSeed, vKind, vSeason, vCamDist; varying vec3 vNormalW, vWorldPos; ${GLSL_COMMON}
  void main() {
    vec2 p = (vUV - 0.5) * 2.0; float r = length(p), ang = atan(p.x, p.y);
    float sNorm = mod(uSeasonPos, 4.0);
    float wAu = clamp(1.0 - abs(sNorm - 2.0) * 1.25, 0.0, 1.0);
    float wWi = clamp(1.0 - abs(sNorm - 3.0) * 1.25, 0.0, 1.0);
    // 春樱心形缺口花瓣 / 夏细叶 / 秋 5 裂鸡爪红枫 & 扇形银杏 / 冬六角雪晶
    float notch = 0.22 * exp(-abs(p.x) * 9.0) * smoothstep(0.1, 0.85, p.y);
    float sakura = (r - (0.72 - 0.24 * p.y * p.y + 0.20 * smoothstep(-0.9, 0.2, p.y) - notch));
    float tri5 = 1.0 - abs(fract(ang * 0.79577 + 0.5) * 2.0 - 1.0);
    float maple = r - (0.28 + 0.56 * pow(tri5, 1.25) + 0.07 * cos(ang * 25.0)) * smoothstep(-1.05, -0.5, p.y);
    float ginkgo = max(abs(ang) - 1.06, r - (0.78 - 0.14 * exp(-abs(ang) * 14.0) * smoothstep(0.1, 0.7, r) + 0.03 * cos(ang * 22.0)));
    float snowHex = r - (0.55 + 0.24 * pow(abs(cos(ang * 3.0)), 4.0));
    float autShape = (vSeed < 0.62) ? maple : ginkgo;
    float sdf = mix(mix(sakura, autShape, wAu), snowHex, wWi);
    float fw = max(0.015, fwidth(sdf));
    if (sdf > fw * 0.5 || vCamDist < 2.2) discard;
    vec3 col = mix(uLeafA, uLeafB, clamp(0.3 + 0.6 * fract(vSeed * 3.7), 0.0, 1.0));
    vec3 n = normalize(mix(vNormalW, vec3(0.0, 1.0, 0.0), 0.45));
    col *= (0.76 + 0.34 * max(0.0, n.y)) * mix(vec3(1.0), uSunCol, 0.32);
    float fogF = clamp(1.0 - exp(-0.00046 * vCamDist * vCamDist), 0.0, 1.0);
    gl_FragColor = vec4(clamp(mix(col, uFog, fogF * 0.65), 0.0, 1.0), 1.0);
  }`;
const FIREFLY_VERT = `
  attribute float aSeed, aSize; uniform float uTime, uFirefly; varying float vA;
  void main() {
    vec3 p = position; p.x += sin(uTime * 0.6 + aSeed * 19.0) * 0.55; p.y += sin(uTime * 0.9 + aSeed * 27.0) * 0.28; p.z += cos(uTime * 0.5 + aSeed * 13.0) * 0.45;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    vA = uFirefly * (0.35 + 0.65 * pow(0.5 + 0.5 * sin(uTime * 2.2 + aSeed * 43.0), 2.5));
    gl_PointSize = clamp(aSize * (280.0 / max(1.5, -mv.z)), 2.0, 18.0) * step(0.02, uFirefly);
    gl_Position = projectionMatrix * mv;
  }`;
const FIREFLY_FRAG = `
  varying float vA;
  void main() { vec2 uv = (gl_PointCoord - 0.5) * 2.0; float r2 = dot(uv, uv); if (r2 > 1.0) discard; gl_FragColor = vec4(vec3(0.95, 1.0, 0.62), exp(-r2 * 5.2) * vA); }`;
function _buildNoiseTex(THREE, rng) {
  const N = 128, m = N - 1, g0 = new Float32Array(N * N), g1 = new Float32Array(N * N);
  for (let i = 0; i < N * N; i++) { g0[i] = rng(); g1[i] = rng(); }
  const bl = (a, fx, fy, per) => { const x0 = ((Math.floor(fx) % per) + per) % per, y0 = ((Math.floor(fy) % per) + per) % per, x1 = (x0 + 1) % per, y1 = (y0 + 1) % per, u = (fx - Math.floor(fx)), v = (fy - Math.floor(fy)), su = u * u * (3 - 2 * u), sv = v * v * (3 - 2 * v); return (a[y0 * N + x0] * (1 - su) + a[y0 * N + x1] * su) * (1 - sv) + (a[y1 * N + x0] * (1 - su) + a[y1 * N + x1] * su) * sv; };
  const h = new Float32Array(N * N), p = new Float32Array(N * N);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const u = x / N, v = y / N, k = y * N + x; h[k] = bl(g0, u * 4, v * 4, 4) * 0.56 + bl(g0, u * 10 + 1.2, v * 10 + 2.1, 10) * 0.30 + bl(g1, u * 22, v * 22, 22) * 0.14; p[k] = bl(g1, u * 6 + 1.5, v * 6 + 0.7, 6) * 0.62 + bl(g0, u * 14 + 2.4, v * 14 + 1.9, 14) * 0.38; }
  const nd = new Uint8Array(N * N * 4);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const k = y * N + x, dx = (h[y * N + ((x + 1) & m)] - h[y * N + ((x - 1) & m)]) * 2.2, dz = (h[((y + 1) & m) * N + x] - h[((y - 1) & m) * N + x]) * 2.2; nd[k * 4] = Math.round(h[k] * 255); nd[k * 4 + 1] = Math.max(0, Math.min(255, Math.round((0.5 + dx * 0.5) * 255))); nd[k * 4 + 2] = Math.max(0, Math.min(255, Math.round((0.5 + dz * 0.5) * 255))); nd[k * 4 + 3] = Math.round(p[k] * 255); }
  const noiseTex = new THREE.DataTexture(nd, N, N, THREE.RGBAFormat); noiseTex.wrapS = noiseTex.wrapT = THREE.RepeatWrapping; noiseTex.generateMipmaps = true; noiseTex.minFilter = THREE.LinearMipmapLinearFilter; noiseTex.magFilter = THREE.LinearFilter; noiseTex.needsUpdate = true;
  const BN = 64, bd = new Uint8Array(BN * BN * 4);
  for (let y = 0; y < BN; y++) for (let x = 0; x < BN; x++) { const v = Math.max(0, Math.min(255, Math.round((((52.9829189 * ((0.06711056 * x + 0.00583715 * y) % 1)) % 1) + (rng() - 0.5) * 0.16 + 1) % 1 * 255))), o = (y * BN + x) * 4; bd[o] = bd[o + 1] = bd[o + 2] = v; bd[o + 3] = 255; }
  const blueTex = new THREE.DataTexture(bd, BN, BN, THREE.RGBAFormat); blueTex.wrapS = blueTex.wrapT = THREE.RepeatWrapping; blueTex.minFilter = THREE.NearestFilter; blueTex.magFilter = THREE.NearestFilter; blueTex.needsUpdate = true;
  return { noiseTex, blueTex };
}
function _buildCurvedPetalGeo(THREE) {
  const g = new THREE.PlaneGeometry(0.076, 0.088, 2, 2), pos = g.attributes.position;
  for (let i = 0; i < pos.count; i++) { const x = pos.getX(i), y = pos.getY(i); pos.setZ(i, x * x * 1.45 - y * y * 0.72 + y * 0.05); }
  g.computeVertexNormals(); return g;
}
// §1 主干装配函数 createStage() -----------------------------------------------
export function createStage(kit, opts = {}) {
  const { THREE } = kit, rng = kit.rng(opts.seed ?? 2026), group = new THREE.Group(); group.name = 'FourSeasonsAnchoredValley';
  const ownedTextures = new Set(), { noiseTex, blueTex } = _buildNoiseTex(THREE, kit.rng((opts.seed ?? 2026) ^ 0x51a3)); ownedTextures.add(noiseTex); ownedTextures.add(blueTex);
  const blankTex = new THREE.DataTexture(new Uint8Array([140, 150, 160, 255]), 1, 1, THREE.RGBAFormat); blankTex.needsUpdate = true; ownedTextures.add(blankTex);
  const panoTex = {}, panoReady = {}; let disposed = false, mode = (opts.theme && (_hasProp(THEME_TO_SEASON, opts.theme) || opts.theme === 'timelapse')) ? opts.theme : 'timelapse';
  let curSeasonPos = 0.0;
  function ensurePano(k) {
    if (panoTex[k]) return panoTex[k];
    if (_PRELOADED[k]) {
      const tx = new THREE.Texture(_PRELOADED[k]); tx.wrapS = THREE.RepeatWrapping; tx.wrapT = THREE.ClampToEdgeWrapping; tx.minFilter = THREE.LinearFilter; tx.magFilter = THREE.LinearFilter; tx.needsUpdate = true;
      panoTex[k] = tx; panoReady[k] = 1.0; ownedTextures.add(tx); return tx;
    }
    panoTex[k] = blankTex; panoReady[k] = 0.0;
    if (typeof Image !== 'undefined') {
      const url = _resolvePanoUrl(k);
      if (url) {
        const im = new Image(); im.crossOrigin = 'anonymous';
        im.onload = () => {
          if (disposed) return;
          const tx = new THREE.Texture(im); tx.wrapS = THREE.RepeatWrapping; tx.wrapT = THREE.ClampToEdgeWrapping; tx.minFilter = THREE.LinearFilter; tx.magFilter = THREE.LinearFilter; tx.needsUpdate = true;
          ownedTextures.add(tx); panoTex[k] = tx; panoReady[k] = 1.0;
          _applySeason(curSeasonPos, skyUni.uTime.value, skyUni.uClimax.value, skyUni.uWind.value);
        };
        im.onerror = () => {}; im.src = url;
      }
    }
    return panoTex[k];
  }
  SEASON_KEYS.forEach(ensurePano);
  const mkUni = () => ({
    uPanoA: { value: ensurePano('spring') }, uPanoB: { value: ensurePano('summer') }, uHasA: { value: panoReady.spring || 0 }, uHasB: { value: panoReady.summer || 0 },
    uPanoBlend: { value: 0 }, uNoise: { value: noiseTex }, uBlue: { value: blueTex }, uTime: { value: 0 }, uClimax: { value: 0 }, uWind: { value: 0.48 },
    uSeasonPos: { value: 0 }, uFreeze: { value: 0 }, uSnowAmt: { value: 0 }, uMoonAmt: { value: 0 }, uStarAmt: { value: 0 }, uFirefly: { value: 0 },
    uTop: { value: new THREE.Color(PAL[0].skyTop) }, uHor: { value: new THREE.Color(PAL[0].skyHor) },
    uStone: { value: new THREE.Color(PAL[0].stone) }, uStoneWet: { value: new THREE.Color(PAL[0].stoneWet) }, uMoss: { value: new THREE.Color(PAL[0].moss) },
    uBank: { value: new THREE.Color(PAL[0].bank) }, uBankTip: { value: new THREE.Color(PAL[0].bankTip) },
    uWaterDeep: { value: new THREE.Color(PAL[0].waterDeep) }, uWaterShal: { value: new THREE.Color(PAL[0].waterShal) },
    uCaustic: { value: new THREE.Color(PAL[0].caustic) }, uSnow: { value: new THREE.Color(PAL[0].snow) },
    uSunDir: { value: new THREE.Vector3().fromArray(PAL[0].sunDir) }, uSunCol: { value: new THREE.Color(PAL[0].sunCol) },
    uLeafA: { value: new THREE.Color(PAL[0].leafA) }, uLeafB: { value: new THREE.Color(PAL[0].leafB) }, uFog: { value: new THREE.Color(PAL[0].fog) }
  });
  const skyUni = mkUni(), gndUni = mkUni(), partUni = mkUni();
  group.add(new THREE.Mesh(new THREE.SphereGeometry(48.5, 42, 24), new THREE.ShaderMaterial({ uniforms: skyUni, vertexShader: SKY_VERT, fragmentShader: SKY_FRAG, side: THREE.BackSide, depthWrite: false })));
  const terGeo = new THREE.PlaneGeometry(80.0, 80.0, 128, 128); terGeo.rotateX(-Math.PI * 0.5);
  const tp = terGeo.attributes.position; for (let i = 0; i < tp.count; i++) tp.setY(i, valleyHeightJS(tp.getX(i), tp.getZ(i)));
  terGeo.computeVertexNormals();
  const groundMesh = new THREE.Mesh(terGeo, new THREE.ShaderMaterial({ uniforms: gndUni, vertexShader: GROUND_VERT, fragmentShader: GROUND_FRAG }));
  groundMesh.name = 'AnchoredValleyBrookAndSlate'; group.add(groundMesh);
  // 8,800 片真 3D 鞍形四季交叉渐隐落瓣/枫叶/银杏/雪晶（零 2D 贴纸、零 CPU 每帧开销）
  const AIR_N = 6400, REST_N = 2400, PART_N = AIR_N + REST_N, pGeo = _buildCurvedPetalGeo(THREE);
  const aOff = new Float32Array(PART_N * 4), aPar = new Float32Array(PART_N * 4);
  for (let i = 0; i < PART_N; i++) {
    const isAir = i < AIR_N, seed = rng();
    if (isAir) {
      aOff[i * 4] = rng.range(-16, 16); aOff[i * 4 + 1] = rng.range(0.15, 10.5); aOff[i * 4 + 2] = rng.range(-6, 22); aOff[i * 4 + 3] = rng.range(0.75, 1.35);
    } else {
      const z = rng.range(-2.0, 18.0), bx = brookCenterJS(z), spread = rng.range(-2.4, 2.4), px = bx + spread;
      aOff[i * 4] = px; aOff[i * 4 + 1] = valleyHeightJS(px, z) + 0.014; aOff[i * 4 + 2] = z; aOff[i * 4 + 3] = rng.range(0.75, 1.25);
    }
    aPar[i * 4] = seed; aPar[i * 4 + 1] = 0; aPar[i * 4 + 2] = 0; aPar[i * 4 + 3] = isAir ? 0.0 : 1.0;
  }
  pGeo.setAttribute('aOffset', new THREE.InstancedBufferAttribute(aOff, 4)); pGeo.setAttribute('aParams', new THREE.InstancedBufferAttribute(aPar, 4));
  const partInst = new THREE.InstancedMesh(pGeo, new THREE.ShaderMaterial({ uniforms: partUni, vertexShader: PART_VERT, fragmentShader: PART_FRAG, side: THREE.DoubleSide, transparent: false, depthWrite: true, extensions: { derivatives: true } }), PART_N);
  partInst.name = 'AnchoredSeasonal3DFoliage'; partInst.frustumCulled = false;
  const dummy = new THREE.Object3D();
  for (let i = 0; i < PART_N; i++) { const a = (i / PART_N) * Math.PI * 2; dummy.position.set(Math.cos(a) * 3.6, 0.002, Math.sin(a) * 3.6); dummy.scale.setScalar(0.001); dummy.updateMatrix(); partInst.setMatrixAt(i, dummy.matrix); }
  partInst.instanceMatrix.needsUpdate = true; group.add(partInst);
  // 280 点贴溪夏夜柔光流萤（白昼自动隐身）
  const FF_N = 280, ffPos = new Float32Array(FF_N * 3), ffS = new Float32Array(FF_N), ffZ = new Float32Array(FF_N);
  for (let i = 0; i < FF_N; i++) { const z = rng.range(-1, 20), bx = brookCenterJS(z); ffPos[i * 3] = bx + rng.range(-4.5, 4.5); ffPos[i * 3 + 1] = rng.range(0.3, 2.5); ffPos[i * 3 + 2] = z; ffS[i] = rng(); ffZ[i] = rng.range(0.06, 0.14); }
  const ffGeo = new THREE.BufferGeometry(); ffGeo.setAttribute('position', new THREE.BufferAttribute(ffPos, 3)); ffGeo.setAttribute('aSeed', new THREE.BufferAttribute(ffS, 1)); ffGeo.setAttribute('aSize', new THREE.BufferAttribute(ffZ, 1));
  const ffUni = { uTime: { value: 0 }, uFirefly: { value: 0 } };
  const ffPts = new THREE.Points(ffGeo, new THREE.ShaderMaterial({ uniforms: ffUni, vertexShader: FIREFLY_VERT, fragmentShader: FIREFLY_FRAG, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
  ffPts.name = 'BrookSummerFireflies'; group.add(ffPts);
  function _applySeason(sPos, t, climax, wind) {
    curSeasonPos = sPos;
    const sWrapped = ((sPos % 4) + 4) % 4, iA = Math.floor(sWrapped) % 4, iB = (iA + 1) % 4, frac = _smooth(sWrapped - Math.floor(sWrapped));
    const pA = PAL[iA], pB = PAL[iB], kA = SEASON_KEYS[iA], kB = SEASON_KEYS[iB];
    const txA = ensurePano(kA), txB = ensurePano(kB), hA = panoReady[kA] || 0, hB = panoReady[kB] || 0;
    const snowAmt = iA === 3 ? 1.0 - frac : (iB === 3 ? frac : 0.0);
    const freezeAmt = iA === 3 ? 1.0 - frac : (iB === 3 ? frac : 0.0);
    const moonAmt = pA.moonAmt + (pB.moonAmt - pA.moonAmt) * frac, starAmt = pA.starAmt + (pB.starAmt - pA.starAmt) * frac, ffAmt = pA.firefly + (pB.firefly - pA.firefly) * frac;
    for (const u of [skyUni, gndUni, partUni]) {
      u.uPanoA.value = txA; u.uPanoB.value = txB; u.uHasA.value = hA; u.uHasB.value = hB; u.uPanoBlend.value = frac;
      u.uTime.value = t; u.uClimax.value = climax; u.uWind.value = wind; u.uSeasonPos.value = sPos;
      u.uFreeze.value = freezeAmt; u.uSnowAmt.value = snowAmt; u.uMoonAmt.value = moonAmt; u.uStarAmt.value = starAmt; u.uFirefly.value = ffAmt;
      u.uTop.value.copy(_mixHex(THREE, pA.skyTop, pB.skyTop, frac)); u.uHor.value.copy(_mixHex(THREE, pA.skyHor, pB.skyHor, frac));
      u.uStone.value.copy(_mixHex(THREE, pA.stone, pB.stone, frac)); u.uStoneWet.value.copy(_mixHex(THREE, pA.stoneWet, pB.stoneWet, frac));
      u.uMoss.value.copy(_mixHex(THREE, pA.moss, pB.moss, frac)); u.uBank.value.copy(_mixHex(THREE, pA.bank, pB.bank, frac));
      u.uBankTip.value.copy(_mixHex(THREE, pA.bankTip, pB.bankTip, frac)); u.uWaterDeep.value.copy(_mixHex(THREE, pA.waterDeep, pB.waterDeep, frac));
      u.uWaterShal.value.copy(_mixHex(THREE, pA.waterShal, pB.waterShal, frac)); u.uCaustic.value.copy(_mixHex(THREE, pA.caustic, pB.caustic, frac));
      u.uSnow.value.copy(_mixHex(THREE, pA.snow, pB.snow, frac)); u.uFog.value.copy(_mixHex(THREE, pA.fog, pB.fog, frac));
      u.uLeafA.value.copy(_mixHex(THREE, pA.leafA, pB.leafA, frac)); u.uLeafB.value.copy(_mixHex(THREE, pA.leafB, pB.leafB, frac));
      u.uSunCol.value.copy(_mixHex(THREE, pA.sunCol, pB.sunCol, frac));
      u.uSunDir.value.set(pA.sunDir[0] + (pB.sunDir[0] - pA.sunDir[0]) * frac, pA.sunDir[1] + (pB.sunDir[1] - pA.sunDir[1]) * frac, pA.sunDir[2] + (pB.sunDir[2] - pA.sunDir[2]) * frac).normalize();
    }
    ffUni.uTime.value = t; ffUni.uFirefly.value = ffAmt;
  }
  function update(bus = {}) {
    const t = Number.isFinite(Number(bus.time)) ? Number(bus.time) : 0;
    const climax = Number.isFinite(Number(bus.climax)) ? Math.max(0, Math.min(2, Number(bus.climax))) : 0;
    const mid = Number.isFinite(Number(bus.mid)) ? Math.max(0, Math.min(2, Number(bus.mid))) : 0.35;
    const rawW = bus.wind !== undefined ? Number(bus.wind) : NaN;
    const wind = Number.isFinite(rawW) ? Math.max(0, Math.min(2, rawW)) : (0.45 + 0.45 * climax + 0.15 * mid);
    const sPos = mode === 'timelapse' ? _seasonFromTime(t) : (_hasProp(THEME_TO_SEASON, mode) ? THEME_TO_SEASON[mode] : 0.0);
    _applySeason(sPos, t, climax, wind);
  }
  function setTheme(nextKey) {
    if (nextKey !== 'timelapse' && !_hasProp(THEME_TO_SEASON, nextKey)) return false;
    mode = nextKey; update({ time: skyUni.uTime.value, climax: skyUni.uClimax.value, wind: skyUni.uWind.value }); return true;
  }
  update({});
  return { group, update, setTheme, dispose: () => { disposed = true; for (const tx of ownedTextures) tx.dispose(); ownedTextures.clear(); } };
}
