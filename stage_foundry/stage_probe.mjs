#!/usr/bin/env node
/**
 * stage_foundry 内生独立无头 Three.js 空间几何与生命周期安检探针 (L2 Probe)。
 *
 * 零外部仓库依赖（无需 vmd_studio_repo），原位检验：
 *   A. StageHost SDK v1 (.mjs)：零顶层贴图偷跑、5点接地、R<=2.8m 净空、<=250k 面、帧确定性、dispose 完整释放；
 *   B. Open Physical Primitives (.glb)：自适应 disc/rect+elevation 五点测地、PROP_* 非烘焙原点、ergo_profile 座高与分段 LOS 视线。
 */
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

import { probeBundleGlb } from './glb_probe.mjs';

// §0 受控阈值表 ---------------------------------------------------------------
const MAX_TRIANGLES = 250000;
const GROUND_PROBES_XZ = [[0, 0], [1.2, 1.2], [-1.2, 1.2], [1.2, -1.2], [-1.2, -1.2]];
const GROUND_Y_TOL_M = 0.008;
const CLEARANCE_R_M = 2.8;
const CLEARANCE_Y_MIN_M = 0.06;
const CLEARANCE_Y_MAX_M = 2.50;

// §1 主干编排 -----------------------------------------------------------------
async function main() {
  const args = process.argv.slice(2);
  const jsonMode = args.includes('--json');
  const strictMode = !args.includes('--no-strict');
  const requireGlb = args.includes('--require-glb');
  const targets = args.filter((a) => !a.startsWith('--'));
  if (targets.length === 0) {
    console.error('用法: node stage_probe.mjs <stage.mjs|bundle_dir> [...] [--json] [--require-glb]');
    process.exit(2);
  }

  const THREE = await resolveThree();
  if (!THREE) {
    const payload = { ok: false, skipped_no_three: true, error: '当前 Node 环境未安装 three（可通过 NODE_PATH 指定）' };
    if (jsonMode) console.log(JSON.stringify(payload, null, 2));
    else console.error('[probe] ' + payload.error);
    process.exit(3);
  }

  const results = [];
  for (const rawTarget of targets) {
    const abs = path.resolve(rawTarget);
    const mjsPath = fs.existsSync(abs) && fs.statSync(abs).isDirectory() ? path.join(abs, 'stage.mjs') : abs;
    results.push(await probeSingleStage(THREE, mjsPath, strictMode, requireGlb));
  }

  const allOk = results.every((r) => r.ok);
  const summary = { ok: allOk, count: results.length, results };
  if (jsonMode) {
    console.log(JSON.stringify(summary, null, 2));
  } else {
    for (const r of results) {
      const tag = r.ok ? 'PASS' : 'FAIL';
      console.log(`[probe:${tag}] ${r.stage_id} tris=${r.total_triangles} ground_max_err=${r.max_ground_err_m}m`);
      for (const e of r.errors) console.log(`  ! ${e}`);
    }
  }
  process.exit(allOk ? 0 : 1);
}

// §2 底层探针与最小 StageHost Kit 算子 ----------------------------------------
async function resolveThree() {
  try {
    return await import('three');
  } catch (_) {
    const searchDirs = [];
    if (process.env.STAGE_FOUNDRY_THREE_DIR) searchDirs.push(process.env.STAGE_FOUNDRY_THREE_DIR);
    if (process.env.NODE_PATH) searchDirs.push(...process.env.NODE_PATH.split(path.delimiter).filter(Boolean));
    for (const dir of searchDirs) {
      const candidate = path.resolve(dir, 'three', 'build', 'three.module.js');
      if (fs.existsSync(candidate)) return await import(pathToFileURL(candidate).href);
      const pkg = path.resolve(dir, 'three', 'package.json');
      if (fs.existsSync(pkg)) return createRequire(pkg)('three');
    }
    return null;
  }
}

function makeMulberry32(seed = 2026) {
  let a = (Number(seed) >>> 0) || 1;
  const rng = () => {
    a = (a + 0x6D2B79F5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  rng.range = (lo, hi) => lo + (hi - lo) * rng();
  rng.int = (lo, hi) => Math.floor(rng.range(lo, hi + 1));
  rng.pick = (arr) => arr[Math.floor(rng() * arr.length)];
  return rng;
}

function installMockImage() {
  const stats = { loads: 0, pending: [] };
  globalThis.Image = class MockImage {
    constructor() { this.width = 8; this.height = 4; this.crossOrigin = ''; this.onload = null; this.onerror = null; }
    set src(v) { this._src = v; stats.loads += 1; stats.pending.push(this); }
    get src() { return this._src || ''; }
    decode() { return Promise.resolve(); }
  };
  return stats;
}

function countGeoTris(geo) {
  if (!geo || !geo.attributes || !geo.attributes.position) return 0;
  return geo.index ? Math.floor(geo.index.count / 3) : Math.floor(geo.attributes.position.count / 3);
}

function digestStageState(group) {
  const nums = [];
  group.traverse((obj) => {
    for (const v of obj.matrixWorld.elements) nums.push(Number(v.toFixed(6)));
    const mats = Array.isArray(obj.material) ? obj.material : (obj.material ? [obj.material] : []);
    for (const m of mats) {
      if (!m || !m.uniforms) continue;
      for (const k of Object.keys(m.uniforms).sort()) {
        const val = m.uniforms[k]?.value;
        if (typeof val === 'number') nums.push(Number(val.toFixed(6)));
        else if (val && typeof val.r === 'number') nums.push(Number(val.r.toFixed(5)), Number(val.g.toFixed(5)), Number(val.b.toFixed(5)));
        else if (val && typeof val.x === 'number') nums.push(Number(val.x.toFixed(5)), Number(val.y.toFixed(5)), Number(val.z.toFixed(5)));
      }
    }
  });
  return { hasNaN: nums.some((n) => !Number.isFinite(n)), signature: nums.slice(0, 160).join(',') + `|len=${nums.length}` };
}

async function probeSingleStage(THREE, mjsPath, strictMode, requireGlb) {
  const errors = [];
  const warnings = [];
  const bundleDir = path.dirname(mjsPath);
  if (!fs.existsSync(mjsPath)) {
    return { ok: false, stage_id: path.basename(bundleDir), errors: [`文件不存在: ${mjsPath}`] };
  }
  const cardPath = path.join(bundleDir, 'scene_card.json');
  const card = fs.existsSync(cardPath) ? JSON.parse(fs.readFileSync(cardPath, 'utf8')) : null;
  const elevM = Number(card?.floor_zone?.elevation_m || 0.0);

  const imgStats = installMockImage();
  const mod = await import(pathToFileURL(mjsPath).href + `?t=${process.hrtime.bigint()}`);
  const importLoads = imgStats.loads;
  if (strictMode && importLoads > 0) {
    errors.push(`import 顶层触发了 ${importLoads} 次贴图预载副作用，须推迟至 createStage() 内按需加载`);
  }

  const meta = mod.STAGE_META || {};
  const stageId = meta.id || card?.stage_id || path.basename(bundleDir);
  if (typeof mod.createStage !== 'function') {
    return { ok: false, stage_id: stageId, errors: ['缺少 createStage(kit, opts) 导出函数'] };
  }
  if (meta.engine !== 'vmd_stage_module_v1') {
    errors.push(`STAGE_META.engine=${meta.engine} 须为 'vmd_stage_module_v1'`);
  }

  const kit = { THREE, rng: makeMulberry32 };
  const instA = mod.createStage(kit, { seed: 2026 });
  for (const im of imgStats.pending.splice(0)) { if (typeof im.onload === 'function') im.onload(); }

  if (!instA || !instA.group || typeof instA.update !== 'function' || typeof instA.setTheme !== 'function' || typeof instA.dispose !== 'function') {
    return { ok: false, stage_id: stageId, errors: ['createStage 返回对象缺少 group / update / setTheme / dispose'] };
  }

  instA.group.updateMatrixWorld(true);
  let totalTris = 0;
  const terrainMeshes = [];
  const trackedGeos = new Set();
  const trackedMats = new Set();

  instA.group.traverse((obj) => {
    if (obj.geometry) trackedGeos.add(obj.geometry);
    const mats = Array.isArray(obj.material) ? obj.material : (obj.material ? [obj.material] : []);
    mats.forEach((m) => { if (m) trackedMats.add(m); });

    if (obj.isInstancedMesh) {
      totalTris += countGeoTris(obj.geometry) * (obj.count || 0);
    } else if (obj.isMesh) {
      totalTris += countGeoTris(obj.geometry);
      const isSky = mats.some((m) => m && m.side === THREE.BackSide);
      if (!isSky) {
        obj.geometry.computeBoundingBox();
        const bb = obj.geometry.boundingBox.clone().applyMatrix4(obj.matrixWorld);
        const spanXZ = Math.max(bb.max.x - bb.min.x, bb.max.z - bb.min.z);
        if (spanXZ >= 12.0) {
          terrainMeshes.push(obj);
        } else {
          const nearR = Math.hypot(Math.max(0, Math.max(bb.min.x, -bb.max.x)), Math.max(0, Math.max(bb.min.z, -bb.max.z)));
          if (nearR < CLEARANCE_R_M && bb.max.y > elevM + CLEARANCE_Y_MIN_M && bb.min.y < elevM + CLEARANCE_Y_MAX_M) {
            errors.push(`舞池净空 R<=${CLEARANCE_R_M}m 被实体网格侵入: ${obj.name || 'UnnamedMesh'}`);
          }
        }
      }
    }
  });

  if (totalTris > MAX_TRIANGLES) errors.push(`三角面总数 ${totalTris} 超出预算上限 ${MAX_TRIANGLES}`);

  const raycaster = new THREE.Raycaster();
  const down = new THREE.Vector3(0, -1, 0);
  let maxGroundErr = 0;
  if (terrainMeshes.length === 0) {
    errors.push('未检测到主地面/水面地形 Mesh');
  } else {
    for (const [px, pz] of GROUND_PROBES_XZ) {
      raycaster.set(new THREE.Vector3(px, elevM + 5.0, pz), down);
      const hits = raycaster.intersectObjects(terrainMeshes, false);
      if (hits.length === 0) {
        errors.push(`接地探针 (${px}, ${pz}) 未命中地面`);
      } else {
        const err = Math.abs(hits[0].point.y - elevM);
        maxGroundErr = Math.max(maxGroundErr, err);
        if (err > GROUND_Y_TOL_M) errors.push(`接地探针 (${px}, ${pz}) 高度 Y=${hits[0].point.y.toFixed(4)}m 偏离标高 ${elevM}m 超出 ±${GROUND_Y_TOL_M}m`);
      }
    }
  }

  const expectedThemes = card?.themes || [meta.default_theme].filter(Boolean);
  for (const th of expectedThemes) {
    if (instA.setTheme(th) !== true) errors.push(`setTheme(${JSON.stringify(th)}) 应返回 true`);
  }
  if (instA.setTheme('__nonexistent_probe_theme__') !== false) errors.push('setTheme(未知主题) 应返回 false');
  if (expectedThemes[0]) instA.setTheme(expectedThemes[0]);

  const busSample = { time: 16.5, climax: 0.85, mid: 0.5, wind: 0.72 };
  instA.update(busSample);
  instA.group.updateMatrixWorld(true);
  const sigA = digestStageState(instA.group);

  const instB = mod.createStage(kit, { seed: 2026 });
  for (const im of imgStats.pending.splice(0)) { if (typeof im.onload === 'function') im.onload(); }
  if (expectedThemes[0]) instB.setTheme(expectedThemes[0]);
  instB.update(busSample);
  instB.group.updateMatrixWorld(true);
  const sigB = digestStageState(instB.group);
  instB.dispose();

  if (sigA.hasNaN || sigB.hasNaN) errors.push('update() 后矩阵或 Uniform 出现 NaN/Infinity');
  if (sigA.signature !== sigB.signature) errors.push('相同 seed 与帧输入下双实例状态不一致（违反帧确定性契约）');

  let disposedGeos = 0;
  let disposedMats = 0;
  for (const g of trackedGeos) { const orig = g.dispose.bind(g); g.dispose = () => { disposedGeos += 1; orig(); }; }
  for (const m of trackedMats) { const orig = m.dispose.bind(m); m.dispose = () => { disposedMats += 1; orig(); }; }
  instA.dispose();
  if (strictMode && disposedGeos < trackedGeos.size) errors.push(`dispose() 漏释放 BufferGeometry: ${disposedGeos}/${trackedGeos.size}`);
  if (strictMode && disposedMats < trackedMats.size) errors.push(`dispose() 漏释放 Material: ${disposedMats}/${trackedMats.size}`);

  let glbReport = null;
  if (card?.entry_glb) {
    glbReport = await probeBundleGlb(THREE, path.join(bundleDir, card.entry_glb), card, { requireGlb });
    errors.push(...(glbReport.errors || []));
    warnings.push(...(glbReport.warnings || []));
  }

  return {
    ok: errors.length === 0,
    stage_id: stageId,
    import_eager_loads: importLoads,
    total_triangles: glbReport?.glb_triangles ?? totalTris,
    max_ground_err_m: Number((glbReport?.glb_max_floor_err_m ?? maxGroundErr).toFixed(5)),
    geometries_disposed: `${disposedGeos}/${trackedGeos.size}`,
    materials_disposed: `${disposedMats}/${trackedMats.size}`,
    glb_probe: glbReport,
    warnings,
    errors,
  };
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
