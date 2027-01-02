// StageHost SDK v1 自包含外观代理壳（主几何由同包 1.0m 真米制 stage.glb 承载）
export const STAGE_META = {
  id: 'eastern_bamboo_teahouse',
  title: '东方茶寮·竹影青石庭 · 1.0m 真米制软配置混合 3D 舞台 (EASTERN BAMBOO TEAHOUSE)',
  engine: 'vmd_stage_module_v1',
  topology: 'semi_arc_200',
  deck_radius_m: 3.200,
  default_theme: 'jade_bamboo_moon',
};

export function createStage(kit, opts = {}) {
  const { THREE } = kit;
  const themes = ["jade_bamboo_moon", "morning_celadon_mist", "warm_lantern_night"];
  let curTheme = themes.includes(opts.theme) ? opts.theme : STAGE_META.default_theme;
  const group = new THREE.Group();
  const r = Math.max(6.5, STAGE_META.deck_radius_m * 2.2);
  const geo = new THREE.CylinderGeometry(r, r, 0.08, 48);
  const mat = new THREE.MeshBasicMaterial({ color: 0x243038 });
  const floor = new THREE.Mesh(geo, mat);
  floor.name = 'FoundryProxyFloor';
  floor.position.y = 0.0000 - 0.04;
  group.add(floor);
  return {
    group,
    update() {},
    setTheme(th) { if (!themes.includes(th)) return false; curTheme = th; mat.color.setHex(curTheme ? 0x243038 : 0x1b242c); return true; },
    dispose() { geo.dispose(); mat.dispose(); },
  };
}

const GLSL_COMMON = '';
void GLSL_COMMON;
