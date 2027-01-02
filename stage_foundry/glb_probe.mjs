/**
 * stage_foundry L2 二进制 glTF 2.0 (.glb) 物理原语与人体工学几何探针核 (glb_probe.mjs)。
 *
 * 严格落实 MELCHIOR-1 与 BALTHASAR-2 锁死条款：
 *   1. 12B glTF v2 魔数头核验与无头 Node GLTFLoader 加载；
 *   2. floor_zone (disc / rect + elevation_m) 内缩系数 alpha=0.65, delta=0.15m 自适应五点测地；
 *   3. PROP_* 非烘焙局部枢轴检查（阻断 Blender export_apply=True 把非原点道具烘焙到 (0,0,0)）；
 *   4. MOUNT_* 开放式 ergo_profile 净座高 h_s = y_m - elevation_m 区间校验；
 *   5. 按净座高 h_s 三段自适应视线 (LOS) Raycast：头/胸硬阻断，膝盖软告警。
 */
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

// §0 受控几何物理常数表 -------------------------------------------------------
const FLOOR_INSET_ALPHA = 0.65;
const FLOOR_MARGIN_DELTA_M = 0.15;
const FLOOR_Y_TOL_M = 0.008;
const MAX_GLB_TRIANGLES = 250000;

const BUILTIN_ERGO_BANDS = {
  floor_cushion: [0.02, 0.18],
  low_lounge: [0.28, 0.40],
  standard_chair: [0.42, 0.54],
  bar_stool: [0.62, 0.82],
  podium_bar: [0.85, 1.15],
  free: null,
};

// §1 公开主干编排 -------------------------------------------------------------
export async function resolveGltfLoader() {
  const dirs = [];
  if (process.env.STAGE_FOUNDRY_THREE_DIR) dirs.push(path.resolve(process.env.STAGE_FOUNDRY_THREE_DIR, '..'));
  if (process.env.NODE_PATH) dirs.push(...process.env.NODE_PATH.split(path.delimiter).filter(Boolean));
  for (const dir of dirs) {
    const cand = path.resolve(dir, 'three', 'examples', 'jsm', 'loaders', 'GLTFLoader.js');
    if (fs.existsSync(cand)) {
      const mod = await import(pathToFileURL(cand).href);
      return mod.GLTFLoader || null;
    }
  }
  try {
    const mod = await import('three/examples/jsm/loaders/GLTFLoader.js');
    return mod.GLTFLoader || null;
  } catch (_) {
    return null;
  }
}

export function computeAdaptiveFloorProbes(floorZone) {
  const [cx, cz] = floorZone?.center_xz_m || [0.0, 0.0];
  const elev = Number(floorZone?.elevation_m || 0.0);
  if (floorZone?.shape === 'rect') {
    const [w, d] = floorZone.size_xz_m || [2.0, 2.0];
    const hx = w * 0.5;
    const hz = d * 0.5;
    const ex = Math.max(0.0, Math.min(FLOOR_INSET_ALPHA * hx, hx - FLOOR_MARGIN_DELTA_M));
    const ez = Math.max(0.0, Math.min(FLOOR_INSET_ALPHA * hz, hz - FLOOR_MARGIN_DELTA_M));
    return { elev, points: [[cx, cz], [cx + ex, cz + ez], [cx - ex, cz + ez], [cx + ex, cz - ez], [cx - ex, cz - ez]] };
  }
  const r = Number(floorZone?.radius_m || 3.2);
  const rs = Math.max(0.0, Math.min(FLOOR_INSET_ALPHA * r, r - FLOOR_MARGIN_DELTA_M));
  const diag = rs / Math.SQRT2;
  return { elev, points: [[cx, cz], [cx + diag, cz + diag], [cx - diag, cz + diag], [cx + diag, cz - diag], [cx - diag, cz - diag]] };
}

export async function probeBundleGlb(THREE, glbPath, card, { requireGlb = false } = {}) {
  const errors = [];
  const warnings = [];
  if (!fs.existsSync(glbPath)) {
    if (requireGlb) return { executed: true, ok: false, errors: [`GLB_BINARY_MISSING: 未找到 ${glbPath}`], warnings };
    return { executed: false, ok: true, skipped_reason: 'glb_not_built', errors, warnings };
  }

  const raw = fs.readFileSync(glbPath);
  if (raw.length < 20 || raw.toString('ascii', 0, 4) !== 'glTF' || raw.readUInt32LE(4) !== 2 || raw.readUInt32LE(8) !== raw.length) {
    return { executed: true, ok: false, errors: [`GLB_BAD_HEADER: ${path.basename(glbPath)} 非法 glTF 2.0 二进制头`], warnings };
  }

  const GLTFLoader = await resolveGltfLoader();
  if (!GLTFLoader) {
    if (requireGlb) return { executed: true, ok: false, errors: ['未找到 three GLTFLoader.js'], warnings };
    return { executed: false, ok: true, skipped_reason: 'gltf_loader_unavailable', errors, warnings };
  }

  installHeadlessTextureShims();
  const loader = new GLTFLoader();
  const ab = raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength);
  const gltf = await loader.parseAsync(ab, '');
  const root = gltf.scene;
  root.updateMatrixWorld(true);

  const propRoots = new Map();
  const staticFloorMeshes = [];
  let glbTris = 0;

  root.traverse((obj) => {
    if (typeof obj.name === 'string' && obj.name.startsWith('PROP_')) propRoots.set(obj.name, obj);
  });

  const propOwnedMeshes = new Map();
  for (const [pName, pObj] of propRoots.entries()) {
    const sub = [];
    pObj.traverse((c) => { if (c.isMesh) sub.push(c); });
    propOwnedMeshes.set(pName, sub);
  }
  const allPropMeshSet = new Set([...propOwnedMeshes.values()].flat());

  root.traverse((obj) => {
    if (!obj.isMesh || !obj.geometry?.attributes?.position) return;
    const g = obj.geometry;
    glbTris += g.index ? Math.floor(g.index.count / 3) : Math.floor(g.attributes.position.count / 3);
    if (!allPropMeshSet.has(obj)) staticFloorMeshes.push(obj);
  });

  if (glbTris > MAX_GLB_TRIANGLES) {
    errors.push(`GLB 三角面数 ${glbTris} 超出上限 ${MAX_GLB_TRIANGLES}`);
  }

  // 1. 自适应五点地面测地 (disc / rect + elevation_m)
  const { elev, points: floorPts } = computeAdaptiveFloorProbes(card.floor_zone || {});
  const ray = new THREE.Raycaster();
  const down = new THREE.Vector3(0, -1, 0);
  let maxFloorErr = 0;
  if (staticFloorMeshes.length === 0) {
    errors.push('GLB 未检测到非 PROP 静态地面网格');
  } else {
    for (const [px, pz] of floorPts) {
      ray.set(new THREE.Vector3(px, elev + 0.50, pz), down);
      const hits = ray.intersectObjects(staticFloorMeshes, false);
      if (hits.length === 0) {
        errors.push(`GLB 自适应接地探针 (${px.toFixed(3)}, ${pz.toFixed(3)}) 未命中地面`);
      } else {
        const err = Math.abs(hits[0].point.y - elev);
        maxFloorErr = Math.max(maxFloorErr, err);
        if (err > FLOOR_Y_TOL_M) {
          errors.push(`GLB 接地探针 (${px.toFixed(3)}, ${pz.toFixed(3)}) Y=${hits[0].point.y.toFixed(4)}m 偏离标高 ${elev}m 超出 ±${FLOOR_Y_TOL_M}m`);
        }
      }
    }
  }

  // 2. PROP_* 局部枢轴非烘焙核验 + MOUNT_* 座高与分段自适应 LOS 视线探针
  const defMode = (card.modes && card.modes[card.default_mode]) || { hide_props: [] };
  const hiddenProps = new Set(defMode.hide_props || []);
  const camMinDist = Number(card.spatial_envelope?.camera_envelope?.min_dist_m || 1.2);

  for (const p of card.props || []) {
    const pObj = propRoots.get(p.node_name);
    if (!pObj) {
      errors.push(`GLB 缺少契约声明的道具节点 ${p.node_name}`);
      continue;
    }
    const wp = new THREE.Vector3();
    pObj.getWorldPosition(wp);
    const pivDist = Math.hypot(wp.x - p.pivot_m[0], wp.y - p.pivot_m[1], wp.z - p.pivot_m[2]);
    if (pivDist > 0.025) {
      errors.push(`${p.node_name} 实测枢轴 (${wp.x.toFixed(3)},${wp.y.toFixed(3)},${wp.z.toFixed(3)}) 与卡片 pivot_m 偏差 ${pivDist.toFixed(3)}m`);
    }
    if (Math.hypot(p.pivot_m[0], p.pivot_m[2]) > 0.08 && Math.hypot(pObj.position.x, pObj.position.z) < 0.02) {
      errors.push(`PROP_ORIGIN_BAKED: ${p.node_name} 局部坐标被烘焙至 (0,0,0)，须使用非烘焙局部原点导出`);
    }

    if (!p.mount) continue;
    const mObj = pObj.getObjectByName(p.mount.mount_id) || root.getObjectByName(p.mount.mount_id);
    if (!mObj) {
      errors.push(`GLB 缺少挂载点节点 ${p.mount.mount_id}`);
      continue;
    }
    const sp = new THREE.Vector3();
    mObj.getWorldPosition(sp);
    const hs = sp.y - elev;
    const band = resolveBand(p.mount.ergo_profile);
    if (band && (hs < band[0] - 1e-3 || hs > band[1] + 1e-3)) {
      errors.push(`${p.mount.mount_id} 实测净座高 ${hs.toFixed(3)}m 超出 ergo_profile 区间 [${band[0]}, ${band[1]}]m`);
    }

    if (hiddenProps.has(p.node_name)) continue;
    const obstacles = [];
    for (const [oName, oMeshes] of propOwnedMeshes.entries()) {
      if (oName !== p.node_name && !hiddenProps.has(oName)) obstacles.push(...oMeshes);
    }
    if (obstacles.length === 0) continue;

    const fv = p.mount.forward_vec || [0, 0, 1];
    const flen = Math.max(1e-6, Math.hypot(fv[0], fv[2]));
    const fHat = new THREE.Vector3(fv[0] / flen, 0, fv[2] / flen);
    const camDist = Math.max(1.8, Math.min(3.2, camMinDist * 2.0));
    const camEye = sp.clone().addScaledVector(fHat, camDist).add(new THREE.Vector3(0, Math.max(0.55, 0.72), 0));

    const targets = buildLosTargets(THREE, sp, fHat, hs, p.mount.kind);
    for (const tgt of targets) {
      const dir = camEye.clone().sub(tgt.pos);
      const maxD = dir.length();
      ray.set(tgt.pos, dir.normalize());
      ray.far = maxD;
      const hits = ray.intersectObjects(obstacles, false);
      if (hits.length > 0) {
        const msg = `${p.mount.mount_id} 视线 ${tgt.tag} 被 ${hits[0].object.name || 'PropMesh'} 遮挡 (d=${hits[0].distance.toFixed(2)}m)`;
        if (tgt.hard) errors.push(`LOS_${tgt.tag}_BLOCKED: ${msg}`);
        else warnings.push(`LOS_${tgt.tag}_OCCLUDED: ${msg}`);
      }
    }
  }

  return {
    executed: true,
    ok: errors.length === 0,
    glb_triangles: glbTris,
    glb_max_floor_err_m: Number(maxFloorErr.toFixed(5)),
    prop_count: propRoots.size,
    errors,
    warnings,
  };
}

// §2 底层辅助算子 -------------------------------------------------------------
function resolveBand(ep) {
  if (Array.isArray(ep) && ep.length === 2) return [Number(ep[0]), Number(ep[1])];
  return Object.prototype.hasOwnProperty.call(BUILTIN_ERGO_BANDS, ep) ? BUILTIN_ERGO_BANDS[ep] : null;
}

function buildLosTargets(THREE, sp, fHat, hs, kind) {
  if (kind !== 'chair') {
    return [
      { tag: 'HEAD', hard: true, pos: sp.clone().add(new THREE.Vector3(0, 1.52, 0)) },
      { tag: 'CHEST', hard: true, pos: sp.clone().add(new THREE.Vector3(0, 1.22, 0)) },
      { tag: 'KNEE', hard: false, pos: sp.clone().add(new THREE.Vector3(0, 0.46, 0)).addScaledVector(fHat, 0.08) },
    ];
  }
  let dyK = 0.03;
  let dk = 0.42;
  if (hs < 0.20) { dyK = 0.03; dk = 0.34; }
  else if (hs >= 0.60) { dyK = -0.12; dk = 0.36; }
  return [
    { tag: 'HEAD', hard: true, pos: sp.clone().add(new THREE.Vector3(0, 0.74, 0)) },
    { tag: 'CHEST', hard: true, pos: sp.clone().add(new THREE.Vector3(0, 0.42, 0)).addScaledVector(fHat, 0.05) },
    { tag: 'KNEE', hard: false, pos: sp.clone().add(new THREE.Vector3(0, dyK, 0)).addScaledVector(fHat, dk) },
  ];
}

function installHeadlessTextureShims() {
  if (typeof globalThis.self === 'undefined') globalThis.self = globalThis;
  if (typeof globalThis.createImageBitmap !== 'function') {
    globalThis.createImageBitmap = async () => ({ width: 2, height: 2, close() {} });
  }
}
