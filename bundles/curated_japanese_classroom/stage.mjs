// StageHost SDK v1 藏品少变轨（curated_static）原貌壳
export const STAGE_META = {
  id: "curated_japanese_classroom", title: "日式放学后教室（CC0 藏品少变轨）", engine: 'vmd_stage_module_v1',
  topology: "enclosed_room", deck_radius_m: 2.500, default_theme: 'canonical',
};
const LOOKS = {
  canonical: { hemi: 0.72, dir: 1.15, dirHex: 0xfff4e0, dirPos: [-5.5, 6.2, 2.2], exp: 1.05 },
  sunset_afterschool: { hemi: 0.55, dir: 1.38, dirHex: 0xffa65c, dirPos: [-6.8, 2.8, 1.4], exp: 0.98 },
  evening_dim: { hemi: 0.42, dir: 0.68, dirHex: 0xc8d8ff, dirPos: [-4.8, 5.2, 2.0], exp: 0.82 },
};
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
    setTheme(th) { if (!Object.prototype.hasOwnProperty.call(LOOKS, th)) return false; cur = th; mat.color.setHex(cur === 'canonical' ? 0x302e2c : (cur === 'sunset_afterschool' ? 0x3a2b24 : 0x1c1b1d)); return true; },
    dispose() { geo.dispose(); mat.dispose(); },
  };
}
export function applyGlbTheme(glbRoot, themeKey, env = {}) {
  if (!glbRoot || !Object.prototype.hasOwnProperty.call(LOOKS, themeKey)) return false;
  const lk = LOOKS[themeKey], { hemiL, dirL, renderer } = env || {};
  if (hemiL) hemiL.intensity = lk.hemi;
  if (dirL) {
    dirL.intensity = lk.dir;
    if (lk.dirHex && dirL.color) dirL.color.setHex(lk.dirHex);
    if (lk.dirPos && dirL.position) dirL.position.set(lk.dirPos[0], lk.dirPos[1], lk.dirPos[2]);
  }
  if (renderer && renderer.toneMappingExposure !== undefined) renderer.toneMappingExposure = lk.exp;
  return true;
}
const GLSL_COMMON = ''; void GLSL_COMMON;
