/**
 * bundles/gothic_cathedral_sanctuary/stage.mjs
 * 室内哥特大教堂圣殿 · 同堂三风格（庄严神圣 / 婚礼庆典 / 暗黑史诗）StageHost SDK v1 与 PBR GLB 实时主题联动核。
 * 流水线索引：§0 STAGE_META 与三风格 PBR 乘色/发光规则表 -> §1 createStage() 主干代理 -> §2 applyGlbTheme()
 */

// §0 单一受控规则表（适配 map/normalMap/emissiveMap 相乘规则，三风格零过曝且保留石雕浮雕层次）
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
    fogDensity: 0.020,
    floorProxyHex: 0x262426,
    hemiSky: 0x738cb8,
    hemiGround: 0x1e1915,
    hemiIntensity: 0.68,
    dirColor: 0xffd694,
    dirIntensity: 2.65,
    dirPos: [-6.5, 8.8, -1.2],
    mats: {
      NaveFloorStone: { color: 0x6e6860, roughness: 0.84 },
      ChancelMarble: { color: 0x9c9589, roughness: 0.56 },
      PlinthWeatheredStone: { color: 0x4f4b46, roughness: 0.94 },
      NaveLimestone: { color: 0x867f75, roughness: 0.88 },
      VaultTrimStone: { color: 0xa1998c, roughness: 0.78 },
      VaultCeilingDark: { color: 0x282d3a, roughness: 0.94 },
      AgedOak: { color: 0xc2aa94, roughness: 0.80 },
      WornOakSeat: { color: 0xd6bfa6, roughness: 0.62 },
      AltarCloth: { color: 0x7a1a20, roughness: 0.72 },
      StainedGlassPrimary: { color: 0xfff0d4, emissive: 0xffe0a8, emissiveIntensity: 1.45 },
      StainedGlassSecondary: { color: 0xc8deff, emissive: 0x98c2ff, emissiveIntensity: 1.30 },
      SunbeamGlow: { color: 0xffd480, emissive: 0xd99438, emissiveIntensity: 0.62, opacity: 0.095 },
      CandleFlame: { color: 0xffc252, emissive: 0xffae33, emissiveIntensity: 1.4 },
      AbyssalFlame: { color: 0xff6e2b, emissive: 0xff5214, emissiveIntensity: 1.5 },
    },
  },
  nuptial_ivory_bloom: {
    label: '婚礼庆典圣堂风',
    bgHex: 0x2a3040,
    fogHex: 0x343a4d,
    fogDensity: 0.013,
    floorProxyHex: 0x76716c,
    hemiSky: 0xf2ece2,
    hemiGround: 0x4d453d,
    hemiIntensity: 0.78,
    dirColor: 0xffecc9,
    dirIntensity: 1.55,
    dirPos: [-6.0, 9.4, 1.0],
    mats: {
      NaveFloorStone: { color: 0xb3aca2, roughness: 0.74 },
      ChancelMarble: { color: 0xdcd5ca, roughness: 0.48 },
      PlinthWeatheredStone: { color: 0x8f887e, roughness: 0.84 },
      NaveLimestone: { color: 0xd0c9bc, roughness: 0.78 },
      VaultTrimStone: { color: 0xe3dcd0, roughness: 0.68 },
      VaultCeilingDark: { color: 0x5c6273, roughness: 0.86 },
      AgedOak: { color: 0xd4c2ae, roughness: 0.74 },
      WornOakSeat: { color: 0xe2d0bc, roughness: 0.58 },
      AltarCloth: { color: 0xc9b493, roughness: 0.58 },
      StainedGlassPrimary: { color: 0xffdce8, emissive: 0xffb8cf, emissiveIntensity: 1.05 },
      StainedGlassSecondary: { color: 0xd6ecff, emissive: 0x9cd0ff, emissiveIntensity: 1.02 },
      SunbeamGlow: { color: 0xfff0d4, emissive: 0xedd3a6, emissiveIntensity: 0.52, opacity: 0.085 },
      CandleFlame: { color: 0xffd780, emissive: 0xffbe4d, emissiveIntensity: 1.15 },
      AbyssalFlame: { color: 0xffc880, emissive: 0xffa64d, emissiveIntensity: 1.0 },
    },
  },
  abyssal_blood_eclipse: {
    label: '暗黑史诗哥特风',
    bgHex: 0x06070d,
    fogHex: 0x0a0b15,
    fogDensity: 0.028,
    floorProxyHex: 0x161720,
    hemiSky: 0x3b4d78,
    hemiGround: 0x100c14,
    hemiIntensity: 0.46,
    dirColor: 0xff5a4a,
    dirIntensity: 2.55,
    dirPos: [-6.8, 8.2, -1.8],
    mats: {
      NaveFloorStone: { color: 0x383a48, roughness: 0.78 },
      ChancelMarble: { color: 0x4b4a59, roughness: 0.48 },
      PlinthWeatheredStone: { color: 0x262834, roughness: 0.92 },
      NaveLimestone: { color: 0x3e4254, roughness: 0.86 },
      VaultTrimStone: { color: 0x565a70, roughness: 0.76 },
      VaultCeilingDark: { color: 0x131520, roughness: 0.95 },
      AgedOak: { color: 0x6b534c, roughness: 0.82 },
      WornOakSeat: { color: 0x7d6158, roughness: 0.66 },
      AltarCloth: { color: 0x5c0c18, roughness: 0.78 },
      StainedGlassPrimary: { color: 0xff5c68, emissive: 0xe62434, emissiveIntensity: 1.65 },
      StainedGlassSecondary: { color: 0x9c6eff, emissive: 0x703cd9, emissiveIntensity: 1.45 },
      SunbeamGlow: { color: 0xff3b30, emissive: 0xc91822, emissiveIntensity: 0.76, opacity: 0.105 },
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
