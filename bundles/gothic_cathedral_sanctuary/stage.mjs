/**
 * bundles/gothic_cathedral_sanctuary/stage.mjs
 * 室内哥特大教堂圣殿 · 同堂三风格（庄严神圣 / 婚礼庆典 / 暗黑史诗）StageHost SDK v1 与 GLB 实时主题联动核。
 * 流水线索引：§0 STAGE_META 与三风格材质/光影规则表 -> §1 createStage() 主干代理与氛围壳 -> §2 applyGlbTheme() 与 GLSL_COMMON
 */

// §0 单一受控规则表（STAGE_META 与三套主题配色/材质映射） --------------------
export const STAGE_META = {
  id: 'gothic_cathedral_sanctuary',
  title: '哥特大教堂圣殿 · 三风格肋架拱顶与彩绘花窗中殿 (GOTHIC CATHEDRAL SANCTUARY)',
  engine: 'vmd_stage_module_v1',
  topology: 'enclosed_room',
  deck_radius_m: 3.400,
  default_theme: 'sacred_vesper_gold',
};

const THEMES = {
  sacred_vesper_gold: {
    label: '庄严神圣哥特风',
    bgHex: 0x0d1322,
    fogHex: 0x12192b,
    fogDensity: 0.022,
    floorProxyHex: 0x262426,
    hemiSky: 0x627aa6,
    hemiGround: 0x171310,
    hemiIntensity: 0.56,
    dirColor: 0xffd28a,
    dirIntensity: 2.55,
    dirPos: [-6.5, 8.8, -1.2],
    mats: {
      NaveFloorStone: { color: 0x3b3835, roughness: 0.78 },
      ChancelMarble: { color: 0x625d55, roughness: 0.48 },
      PlinthWeatheredStone: { color: 0x292726, roughness: 0.92 },
      NaveLimestone: { color: 0x524e47, roughness: 0.84 },
      VaultTrimStone: { color: 0x6b645a, roughness: 0.74 },
      VaultCeilingDark: { color: 0x161922, roughness: 0.92 },
      AltarCloth: { color: 0x7a1a20, roughness: 0.72 },
      StainedGlassPrimary: { color: 0xf5b242, emissive: 0xe08424, emissiveIntensity: 1.25 },
      StainedGlassSecondary: { color: 0x3d7ae6, emissive: 0x295cd1, emissiveIntensity: 1.15 },
      SunbeamGlow: { color: 0xffd480, emissive: 0xd99438, emissiveIntensity: 0.65, opacity: 0.10 },
      CandleFlame: { color: 0xffc252, emissive: 0xffae33, emissiveIntensity: 1.4 },
      AbyssalFlame: { color: 0xff6e2b, emissive: 0xff5214, emissiveIntensity: 1.5 },
    },
  },
  nuptial_ivory_bloom: {
    label: '婚礼庆典圣堂风',
    bgHex: 0x262b3b,
    fogHex: 0x2e3446,
    fogDensity: 0.015,
    floorProxyHex: 0x6c6864,
    hemiSky: 0xebe4d8,
    hemiGround: 0x3d3630,
    hemiIntensity: 0.66,
    dirColor: 0xffe8c2,
    dirIntensity: 1.48,
    dirPos: [-6.0, 9.4, 1.0],
    mats: {
      NaveFloorStone: { color: 0x767068, roughness: 0.68 },
      ChancelMarble: { color: 0xb2aa9d, roughness: 0.42 },
      PlinthWeatheredStone: { color: 0x5c5750, roughness: 0.80 },
      NaveLimestone: { color: 0x999286, roughness: 0.72 },
      VaultTrimStone: { color: 0xbdb6aa, roughness: 0.62 },
      VaultCeilingDark: { color: 0x3f4350, roughness: 0.84 },
      AltarCloth: { color: 0xc9b493, roughness: 0.58 },
      StainedGlassPrimary: { color: 0xeb9eb3, emissive: 0xc96b86, emissiveIntensity: 0.78 },
      StainedGlassSecondary: { color: 0x78b6eb, emissive: 0x4b8fd4, emissiveIntensity: 0.76 },
      SunbeamGlow: { color: 0xfff0d4, emissive: 0xedd3a6, emissiveIntensity: 0.55, opacity: 0.09 },
      CandleFlame: { color: 0xffd780, emissive: 0xffbe4d, emissiveIntensity: 1.15 },
      AbyssalFlame: { color: 0xffc880, emissive: 0xffa64d, emissiveIntensity: 1.0 },
    },
  },
  abyssal_blood_eclipse: {
    label: '暗黑史诗哥特风',
    bgHex: 0x06070d,
    fogHex: 0x090a14,
    fogDensity: 0.030,
    floorProxyHex: 0x14151c,
    hemiSky: 0x2c3b5e,
    hemiGround: 0x08060a,
    hemiIntensity: 0.34,
    dirColor: 0xff4c3d,
    dirIntensity: 2.35,
    dirPos: [-6.8, 8.2, -1.8],
    mats: {
      NaveFloorStone: { color: 0x191a21, roughness: 0.72 },
      ChancelMarble: { color: 0x25242d, roughness: 0.42 },
      PlinthWeatheredStone: { color: 0x111218, roughness: 0.92 },
      NaveLimestone: { color: 0x1e202b, roughness: 0.84 },
      VaultTrimStone: { color: 0x2c2e3d, roughness: 0.74 },
      VaultCeilingDark: { color: 0x07080e, roughness: 0.95 },
      AltarCloth: { color: 0x4a0812, roughness: 0.78 },
      StainedGlassPrimary: { color: 0xe61e2a, emissive: 0xc91220, emissiveIntensity: 1.55 },
      StainedGlassSecondary: { color: 0x4e288c, emissive: 0x3b187a, emissiveIntensity: 1.35 },
      SunbeamGlow: { color: 0xff3b30, emissive: 0xc91822, emissiveIntensity: 0.80, opacity: 0.11 },
      CandleFlame: { color: 0xff7038, emissive: 0xff4d1f, emissiveIntensity: 1.6 },
      AbyssalFlame: { color: 0xff2a14, emissive: 0xff1e0a, emissiveIntensity: 1.85 },
    },
  },
};

const _hasTheme = (k) => typeof k === 'string' && Object.prototype.hasOwnProperty.call(THEMES, k);

// §1 主干装配函数 createStage() -----------------------------------------------
export function createStage(kit, opts = {}) {
  const { THREE } = kit;
  let curTheme = _hasTheme(opts.theme) ? opts.theme : STAGE_META.default_theme;
  let pal = THEMES[curTheme];
  const group = new THREE.Group();
  group.name = 'GothicCathedralSanctuaryProxy';

  const r = Math.max(8.0, STAGE_META.deck_radius_m * 2.4);
  const floorGeo = new THREE.CylinderGeometry(r, r, 0.08, 48);
  const floorMat = new THREE.MeshBasicMaterial({ color: pal.floorProxyHex });
  const floor = new THREE.Mesh(floorGeo, floorMat);
  floor.name = 'FoundryProxyFloor';
  floor.position.y = -0.04;
  group.add(floor);

  const domeGeo = new THREE.SphereGeometry(28.0, 28, 16);
  const domeMat = new THREE.MeshBasicMaterial({ color: pal.bgHex, side: THREE.BackSide, depthWrite: false });
  const dome = new THREE.Mesh(domeGeo, domeMat);
  dome.name = 'SanctuaryAmbientDome';
  group.add(dome);

  return {
    group,
    update(bus = {}) {
      const t = Number.isFinite(bus.time) ? bus.time : 0.0;
      dome.rotation.y = (t * 0.004) % (Math.PI * 2);
    },
    setTheme(th) {
      if (!_hasTheme(th)) return false;
      curTheme = th;
      pal = THEMES[curTheme];
      floorMat.color.setHex(pal.floorProxyHex);
      domeMat.color.setHex(pal.bgHex);
      return true;
    },
    dispose() {
      floorGeo.dispose();
      floorMat.dispose();
      domeGeo.dispose();
      domeMat.dispose();
    },
  };
}

// §2 GLB 实时三风格主题联动算子与 GLSL 占位 -----------------------------------
export function applyGlbTheme(glbRoot, themeKey, env = {}) {
  if (!glbRoot || !_hasTheme(themeKey)) return false;
  const pal = THEMES[themeKey];
  const { THREE, scene, hemiL, dirL } = env;

  if (scene && THREE) {
    scene.background = new THREE.Color(pal.bgHex);
    scene.fog = new THREE.FogExp2(pal.fogHex, pal.fogDensity);
  }
  if (hemiL) {
    hemiL.color.setHex(pal.hemiSky);
    hemiL.groundColor.setHex(pal.hemiGround);
    hemiL.intensity = pal.hemiIntensity;
  }
  if (dirL) {
    dirL.color.setHex(pal.dirColor);
    dirL.intensity = pal.dirIntensity;
    dirL.position.set(pal.dirPos[0], pal.dirPos[1], pal.dirPos[2]);
  }

  glbRoot.traverse((obj) => {
    if (!obj.isMesh || !obj.material) return;
    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
    for (const mat of mats) {
      const spec = pal.mats[mat.name];
      if (!spec) continue;
      if (spec.color !== undefined && mat.color) mat.color.setHex(spec.color);
      if (spec.roughness !== undefined) mat.roughness = spec.roughness;
      if (spec.emissive !== undefined && mat.emissive) mat.emissive.setHex(spec.emissive);
      if (spec.emissiveIntensity !== undefined) mat.emissiveIntensity = spec.emissiveIntensity;
      if (spec.opacity !== undefined) {
        mat.transparent = true;
        mat.opacity = spec.opacity;
        mat.depthWrite = false;
        if (THREE) {
          mat.side = THREE.DoubleSide;
          mat.blending = THREE.AdditiveBlending;
        }
      }
      mat.needsUpdate = true;
    }
  });
  return true;
}

const GLSL_COMMON = '';
void GLSL_COMMON;
