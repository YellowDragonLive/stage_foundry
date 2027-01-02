// StageHost SDK v1 藏品少变轨（curated_static）原貌壳
export const STAGE_META = {
  id: 'curated_imperial_salon', title: 'CC0 藏品古典大理石沙龙厅 (CURATED IMPERIAL MARBLE SALON · CC0)', engine: 'vmd_stage_module_v1',
  topology: 'enclosed_room', deck_radius_m: 3.200, default_theme: 'canonical',
};
const LOOKS = { canonical: { hemi: 0.72, dir: 1.15, exp: 1.05 }, evening_dim: { hemi: 0.42, dir: 0.68, exp: 0.82 } };
export function createStage(kit, opts = {}) {
  const { THREE } = kit;
  let cur = Object.prototype.hasOwnProperty.call(LOOKS, opts.theme) ? opts.theme : 'canonical';
  const group = new THREE.Group(); group.name = 'CuratedStaticProxy';
  const r = Math.max(7.2, STAGE_META.deck_radius_m * 2.2);
  const geo = new THREE.CylinderGeometry(r, r, 0.08, 48);
  const mat = new THREE.MeshBasicMaterial({ color: 0x302e2c });
  const floor = new THREE.Mesh(geo, mat); floor.name = 'FoundryProxyFloor'; floor.position.y = -0.04; group.add(floor);
  return {
    group, update() {},
    setTheme(th) { if (!Object.prototype.hasOwnProperty.call(LOOKS, th)) return false; cur = th; mat.color.setHex(cur === 'canonical' ? 0x302e2c : 0x1c1b1d); return true; },
    dispose() { geo.dispose(); mat.dispose(); },
  };
}
export function applyGlbTheme(glbRoot, themeKey, env = {}) {
  if (!glbRoot || !Object.prototype.hasOwnProperty.call(LOOKS, themeKey)) return false;
  const lk = LOOKS[themeKey], { hemiL, dirL, renderer } = env || {};
  if (hemiL) hemiL.intensity = lk.hemi;
  if (dirL) dirL.intensity = lk.dir;
  if (renderer && renderer.toneMappingExposure !== undefined) renderer.toneMappingExposure = lk.exp;
  return true;
}
const GLSL_COMMON = ''; void GLSL_COMMON;
