/**
 * bundles/royal_castle_throne_hall/stage.mjs
 * 室内王室白金大理石宫殿与王座厅 · 同堂三风格（白金大理石晴日 / 星辉水晶夜舞 / 玫瑰金加冕晚宴）
 * 内置能量守恒宫廷 IBL 环境贴图（scene.environment），兼顾 24K 黄金真实金属明暗反差与白大理石纹理零过曝。
 * 流水线索引：§0 STAGE_META 与三风格能量守恒 PBR 规则表 -> §1 createStage() 主干代理 -> §2 applyGlbTheme() 与宫廷 IBL
 */

// §0 单一受控规则表（能量守恒：IBL + hemi + dir 严格控制 <=0.92，白玉石纹清晰、24K 黄金具金属明暗反差）
export const STAGE_META = {
  id: 'royal_castle_throne_hall',
  title: '王室白金大理石宫殿 · 24K 黄金装饰与雕花大理石方墩王座厅 (ROYAL WHITE MARBLE & GOLD PALACE)',
  engine: 'vmd_stage_module_v1',
  topology: 'enclosed_room',
  deck_radius_m: 3.600,
  default_theme: 'sunlit_ivory_ballroom',
};

const THEMES = {
  sunlit_ivory_ballroom: {
    label: '白金大理石·凡尔赛晴日风',
    bgHex: 0xc8bfb0,
    fogHex: 0xd4cbbd,
    fogDensity: 0.005,
    floorProxyHex: 0xdcd6cc,
    hemiSky: 0xfff8eb,
    hemiGround: 0x5c5040,
    hemiIntensity: 0.32,
    dirColor: 0xffecc7,
    dirIntensity: 0.96,
    dirPos: [-6.4, 9.2, 1.0],
    envPalette: { sky: [152, 144, 130], warm: [242, 198, 112], floor: [72, 66, 58], accent: [255, 244, 210] },
    mats: {
      BallroomParquet: { color: 0xd8d3ca, roughness: 0.22, envMapIntensity: 0.42 },
      DaisIvoryMarble: { color: 0xdcd7ce, roughness: 0.26, envMapIntensity: 0.38 },
      PlinthCutStone: { color: 0xd2cdc4, roughness: 0.30, envMapIntensity: 0.35 },
      IvoryLimestone: { color: 0xd4cec4, roughness: 0.44, envMapIntensity: 0.30 },
      ArchTrimStone: { color: 0xdad4ca, roughness: 0.36, envMapIntensity: 0.35 },
      VaultCeilingStone: { color: 0xc2bab0, roughness: 0.50, envMapIntensity: 0.28 },
      GildedGold: { color: 0xd6a63c, roughness: 0.24, metalness: 0.88, envMapIntensity: 0.95, emissive: 0x000000, emissiveIntensity: 0.0 },
      RoyalVelvet: { color: 0x7a121c, roughness: 0.78, envMapIntensity: 0.22 },
      HeraldicTapestry: { color: 0xd8c8c8, roughness: 0.78, envMapIntensity: 0.22 },
      PalaceCrystalGlass: { color: 0xedf2fa, emissive: 0xfff0d4, emissiveIntensity: 0.58 },
      ChandelierCrystal: { color: 0xfff6e0, emissive: 0xffdf99, emissiveIntensity: 0.72 },
      SunbeamGlow: { color: 0xfff0cc, emissive: 0xedd090, emissiveIntensity: 0.42, opacity: 0.075 },
      CandleFlame: { color: 0xffd670, emissive: 0xffb838, emissiveIntensity: 1.15 },
      HearthFire: { color: 0xff7a2e, emissive: 0xff5814, emissiveIntensity: 1.45 },
    },
  },
  starlight_crystal_waltz: {
    label: '星辉水晶·白玉夜舞风',
    bgHex: 0x101a30,
    fogHex: 0x162340,
    fogDensity: 0.011,
    floorProxyHex: 0x5c6882,
    hemiSky: 0xaac4f2,
    hemiGround: 0x262436,
    hemiIntensity: 0.26,
    dirColor: 0xc2d8ff,
    dirIntensity: 0.88,
    dirPos: [-6.6, 8.8, -0.6],
    envPalette: { sky: [96, 122, 168], warm: [235, 190, 108], floor: [42, 50, 70], accent: [195, 220, 255] },
    mats: {
      BallroomParquet: { color: 0xaeb8cc, roughness: 0.20, envMapIntensity: 0.48 },
      DaisIvoryMarble: { color: 0xb8c2d6, roughness: 0.24, envMapIntensity: 0.42 },
      PlinthCutStone: { color: 0x9ca6ba, roughness: 0.30, envMapIntensity: 0.36 },
      IvoryLimestone: { color: 0x9ea9bf, roughness: 0.42, envMapIntensity: 0.32 },
      ArchTrimStone: { color: 0xb0bad0, roughness: 0.34, envMapIntensity: 0.36 },
      VaultCeilingStone: { color: 0x4b5c80, roughness: 0.52, envMapIntensity: 0.28 },
      GildedGold: { color: 0xdcb048, roughness: 0.22, metalness: 0.88, envMapIntensity: 1.05, emissive: 0x000000, emissiveIntensity: 0.0 },
      RoyalVelvet: { color: 0x182c66, roughness: 0.78, envMapIntensity: 0.22 },
      HeraldicTapestry: { color: 0xaec0e2, roughness: 0.78, envMapIntensity: 0.22 },
      PalaceCrystalGlass: { color: 0xb8d4ff, emissive: 0x6ea6ff, emissiveIntensity: 0.85 },
      ChandelierCrystal: { color: 0xfff0c8, emissive: 0xffcf70, emissiveIntensity: 1.05 },
      SunbeamGlow: { color: 0x9ec4ff, emissive: 0x689ef5, emissiveIntensity: 0.46, opacity: 0.075 },
      CandleFlame: { color: 0xffcf66, emissive: 0xffb033, emissiveIntensity: 1.35 },
      HearthFire: { color: 0xff6e24, emissive: 0xff4d12, emissiveIntensity: 1.65 },
    },
  },
  rose_coronation_gala: {
    label: '玫瑰金辉·加冕晚宴风',
    bgHex: 0x3b242f,
    fogHex: 0x4a2e3a,
    fogDensity: 0.008,
    floorProxyHex: 0xa8928a,
    hemiSky: 0xffdcd0,
    hemiGround: 0x4c342e,
    hemiIntensity: 0.28,
    dirColor: 0xffc8a8,
    dirIntensity: 0.92,
    dirPos: [-6.2, 8.9, 0.6],
    envPalette: { sky: [165, 128, 122], warm: [242, 186, 108], floor: [74, 58, 54], accent: [255, 224, 186] },
    mats: {
      BallroomParquet: { color: 0xd6c4bc, roughness: 0.22, envMapIntensity: 0.42 },
      DaisIvoryMarble: { color: 0xdac8c0, roughness: 0.26, envMapIntensity: 0.38 },
      PlinthCutStone: { color: 0xc8b4ac, roughness: 0.30, envMapIntensity: 0.34 },
      IvoryLimestone: { color: 0xcbb6ae, roughness: 0.44, envMapIntensity: 0.30 },
      ArchTrimStone: { color: 0xd4bfb6, roughness: 0.36, envMapIntensity: 0.34 },
      VaultCeilingStone: { color: 0x997c80, roughness: 0.50, envMapIntensity: 0.28 },
      GildedGold: { color: 0xd9a83c, roughness: 0.24, metalness: 0.88, envMapIntensity: 1.00, emissive: 0x000000, emissiveIntensity: 0.0 },
      RoyalVelvet: { color: 0x7c1124, roughness: 0.78, envMapIntensity: 0.22 },
      HeraldicTapestry: { color: 0xdab6bc, roughness: 0.78, envMapIntensity: 0.22 },
      PalaceCrystalGlass: { color: 0xffdfd2, emissive: 0xffb094, emissiveIntensity: 0.68 },
      ChandelierCrystal: { color: 0xfff0d4, emissive: 0xffcc80, emissiveIntensity: 0.88 },
      SunbeamGlow: { color: 0xffd2b0, emissive: 0xe69e70, emissiveIntensity: 0.44, opacity: 0.078 },
      CandleFlame: { color: 0xffcc66, emissive: 0xffae33, emissiveIntensity: 1.25 },
      HearthFire: { color: 0xff6822, emissive: 0xff4810, emissiveIntensity: 1.55 },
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
  group.name = 'RoyalCastleThroneHallProxy';

  const r = Math.max(8.4, STAGE_META.deck_radius_m * 2.4);
  const floorGeo = new THREE.CylinderGeometry(r, r, 0.08, 48);
  const floorMat = new THREE.MeshBasicMaterial({ color: pal.floorProxyHex });
  const floor = new THREE.Mesh(floorGeo, floorMat);
  floor.name = 'FoundryProxyFloor';
  floor.position.y = -0.04;
  group.add(floor);

  const domeGeo = new THREE.SphereGeometry(28.0, 28, 16);
  const domeMat = new THREE.MeshBasicMaterial({ color: pal.bgHex, side: THREE.BackSide, depthWrite: false });
  const dome = new THREE.Mesh(domeGeo, domeMat);
  dome.name = 'CastleAmbientDome';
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

// §2 GLB 实时三风格主题联动与宫廷对比度 IBL 环境反射贴图算子 ------------------
function _buildPalaceEnvTexture(THREE, ep) {
  if (!THREE?.DataTexture || !THREE?.EquirectangularReflectionMapping) return null;
  const w = 128;
  const h = 64;
  const data = new Uint8Array(w * h * 4);
  for (let y = 0; y < h; y += 1) {
    const v = y / (h - 1);
    const band = Math.abs(v - 0.50) < 0.09 ? 0.48 : 1.0;
    for (let x = 0; x < w; x += 1) {
      const u = x / (w - 1);
      const base = v < 0.50 ? ep.sky : ep.floor;
      const winGlow = Math.exp(-Math.pow((u - 0.24) * 7.5, 2)) * Math.exp(-Math.pow((v - 0.34) * 6.0, 2));
      const chandGlow = Math.exp(-Math.pow((v - 0.14) * 9.0, 2)) * (0.45 + 0.55 * Math.max(0, Math.cos(u * Math.PI * 6.0)));
      const g = Math.min(1.0, winGlow * 0.85 + chandGlow * 0.80);
      const idx = (y * w + x) * 4;
      for (let c = 0; c < 3; c += 1) {
        const mix = base[c] * band * (1.0 - g * 0.6) + ep.warm[c] * (g * 0.72) + ep.accent[c] * (winGlow * 0.25);
        data[idx + c] = Math.max(0, Math.min(255, Math.round(mix)));
      }
      data[idx + 3] = 255;
    }
  }
  const tex = new THREE.DataTexture(data, w, h, THREE.RGBAFormat);
  tex.mapping = THREE.EquirectangularReflectionMapping;
  if (THREE.SRGBColorSpace) tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

export function applyGlbTheme(glbRoot, themeKey, env = {}) {
  if (!glbRoot || !_hasTheme(themeKey)) return false;
  const pal = THEMES[themeKey];
  const { THREE, scene, hemiL, dirL } = env;

  if (scene && THREE) {
    scene.background = new THREE.Color(pal.bgHex);
    scene.fog = new THREE.FogExp2(pal.fogHex, pal.fogDensity);
    if (scene.environment && scene.environment.userData?.palaceEnv) scene.environment.dispose?.();
    const envTex = _buildPalaceEnvTexture(THREE, pal.envPalette);
    if (envTex) {
      envTex.userData = { palaceEnv: true };
      scene.environment = envTex;
    }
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
      if (spec.metalness !== undefined) mat.metalness = spec.metalness;
      if (spec.envMapIntensity !== undefined) mat.envMapIntensity = spec.envMapIntensity;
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
