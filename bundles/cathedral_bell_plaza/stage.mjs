// StageHost SDK v1 自包含外观代理壳（主几何由同包 1.0m 真米制 stage.glb 承载）
export const STAGE_META = {
  id: 'cathedral_bell_plaza',
  title: '哥特钟楼石阶广场 · 飞扶壁钟楼与高台石阶净台 (GOTHIC BELL TOWER CATHEDRAL PLAZA)',
  engine: 'vmd_stage_module_v1',
  topology: 'arena_360',
  deck_radius_m: 4.500,
  default_theme: 'amber_vesper_bell',
};

export function createStage(kit, opts = {}) {
  const { THREE } = kit;
  const themes = ['daylight_bell_square', 'amber_vesper_bell', 'moonlit_cathedral_blue'];
  const themeColors = {
    daylight_bell_square: 0x8f8a7e,
    amber_vesper_bell: 0x6a5d63,
    moonlit_cathedral_blue: 0x2c3a55,
  };
  let curTheme = themes.includes(opts.theme) ? opts.theme : STAGE_META.default_theme;
  const group = new THREE.Group();
  const r = Math.max(6.5, STAGE_META.deck_radius_m * 2.2);
  const geo = new THREE.CylinderGeometry(r, r, 0.08, 48);
  const mat = new THREE.MeshBasicMaterial({ color: themeColors[curTheme] });
  const floor = new THREE.Mesh(geo, mat);
  floor.name = 'FoundryProxyFloor';
  floor.position.y = 0.3200 - 0.04;
  group.add(floor);
  return {
    group,
    update() {},
    setTheme(th) {
      if (!themes.includes(th)) return false;
      curTheme = th;
      mat.color.setHex(themeColors[curTheme]);
      return true;
    },
    dispose() {
      geo.dispose();
      mat.dispose();
    },
  };
}

const GLSL_COMMON = '';
void GLSL_COMMON;
