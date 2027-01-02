"""4 大正交物理原语（spatial_envelope / floor_zone / props / screens+modes）纯数学契约校验核。

器官定位：无任何场景枚举耦合的底层几何与数值门卫；独立于 archetypes 注册表供 build-card 与 index 复用，
确保已封板卡带在索引期零外部原型回读依赖。

流水线索引：
  §0 受控规则表：节点正则、结构根黑名单、开放式人体工学净座高档位与二进制 glTF 2.0 魔数常量
  §1 公开主干编排：strict_json_loads / is_finite_num / resolve_ergo_band / validate_glb_header / validate_physical_primitives
  §2 底层纯函数算子：向量校验与 MOUNT_* 净座高区间核验
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import re
import struct
from typing import Any

# ==============================================================================
# §0 受控规则表
# ==============================================================================

PROP_NODE_NAME_RE = re.compile(r"^PROP_[A-Za-z0-9_.-]{1,96}$")
MOUNT_NODE_NAME_RE = re.compile(r"^MOUNT_[A-Za-z0-9_.-]{1,96}$")
SCREEN_NODE_NAME_RE = re.compile(r"^SCREEN_[A-Za-z0-9_.-]{1,96}$")
MODE_ID_RE = re.compile(r"^[a-z][a-z0-9_]{0,47}$")

ALLOWED_ENCLOSURES = frozenset({"enclosed", "semi_open", "open_air"})
ALLOWED_FLOOR_SHAPES = frozenset({"disc", "rect"})
ALLOWED_MOUNT_KINDS = frozenset({"chair", "standing", "podium", "ledge"})
ALLOWED_SCREEN_KINDS = frozenset({"flat_rect", "curved_arc"})
ALLOWED_SCENE_TRACKS = frozenset({"procedural_mutable", "curated_static"})
FORBIDDEN_STRUCTURAL_NODES = frozenset({"scene", "root", "floor", "ground", "camera", "light"})

BUILTIN_ERGO_PROFILES: dict[str, tuple[float, float] | None] = {
    "floor_cushion": (0.02, 0.18),
    "low_lounge": (0.28, 0.40),
    "standard_chair": (0.42, 0.54),
    "bar_stool": (0.62, 0.82),
    "podium_bar": (0.85, 1.15),
    "free": None,
}

GLB_MAGIC = b"glTF"
GLB_VERSION = 2
MIN_GLB_BYTES = 20


# ==============================================================================
# §1 公开主干编排函数
# ==============================================================================

def strict_json_loads(raw_text: str, *, label: str = "json") -> Any:
    """解析 JSON 并硬阻断 NaN / Infinity / -Infinity 非标准数值常量。"""
    def _bad_const(tok: str) -> Any:
        raise ValueError(f"{label}: 禁止非有限 JSON 常量 {tok!r}")

    return json.loads(raw_text, parse_constant=_bad_const)


def is_finite_num(val: Any) -> bool:
    """严格有限数值判定：显式排除 Python bool（Python 中 isinstance(True, int) 且 True == 1.0）。"""
    return (not isinstance(val, bool)) and isinstance(val, (int, float)) and math.isfinite(float(val))


def resolve_ergo_band(ergo_profile: Any, *, ctx: str) -> tuple[float, float] | None:
    """解析开放式座高护栏：支持内置档位、'free' 免检档，或任意自定义 [min_m, max_m] 米制区间。"""
    if isinstance(ergo_profile, str):
        if ergo_profile not in BUILTIN_ERGO_PROFILES:
            raise ValueError(
                f"{ctx}: 未知 ergo_profile={ergo_profile!r}；可选 {sorted(BUILTIN_ERGO_PROFILES)} 或自定义 [min_m, max_m]"
            )
        return BUILTIN_ERGO_PROFILES[ergo_profile]
    if isinstance(ergo_profile, list) and len(ergo_profile) == 2:
        lo, hi = ergo_profile[0], ergo_profile[1]
        if not (is_finite_num(lo) and is_finite_num(hi)) or float(lo) < 0.0 or float(lo) > float(hi) or float(hi) > 3.0:
            raise ValueError(f"{ctx}: 自定义 ergo_profile 须满足 0.0 <= min_m <= max_m <= 3.0，实际为 {ergo_profile!r}")
        return (float(lo), float(hi))
    raise ValueError(f"{ctx}: ergo_profile 格式非法: {ergo_profile!r}")


def validate_glb_header(glb_path: Path, *, ctx: str) -> int:
    """核验二进制 glTF 2.0 (.glb) 12 字节魔数头（magic='glTF', version=2, length>=20 且与文件字节一致）。"""
    size = glb_path.stat().st_size
    if size < MIN_GLB_BYTES:
        raise ValueError(f"{ctx}: {glb_path.name} 体积过小 ({size} B < 20 B)，非合法 glTF 2.0 二进制")
    with open(glb_path, "rb") as fh:
        hdr = fh.read(12)
    magic, version, declared_len = struct.unpack("<4sII", hdr)
    if magic != GLB_MAGIC or version != GLB_VERSION or declared_len < MIN_GLB_BYTES or declared_len != size:
        raise ValueError(
            f"{ctx}: {glb_path.name} glTF 2.0 头部非法 (magic={magic!r}, version={version}, len={declared_len}/{size})"
        )
    return size


def validate_physical_primitives(data: dict[str, Any], *, ctx: str, check_prop_refs: bool = True) -> None:
    """校验 4 大正交物理原语（unit_scale_m=1.0 / spatial_envelope / floor_zone / props / screens+modes）。"""
    if "scene_track" in data and (not isinstance(data["scene_track"], str) or data["scene_track"] not in ALLOWED_SCENE_TRACKS):
        raise ValueError(f"{ctx}: scene_track={data['scene_track']!r} 须属于 {sorted(ALLOWED_SCENE_TRACKS)}")
    u = data.get("unit_scale_m")
    if not is_finite_num(u) or not math.isclose(float(u), 1.0, abs_tol=1e-6):
        raise ValueError(f"{ctx}: unit_scale_m 必须严格为数值 1.0（真米制），实际为 {u!r}")

    env = data.get("spatial_envelope")
    if not isinstance(env, dict) or env.get("enclosure") not in ALLOWED_ENCLOSURES:
        raise ValueError(f"{ctx}: spatial_envelope.enclosure 须属于 {sorted(ALLOWED_ENCLOSURES)}")
    nav = env.get("nav_bounds_m")
    if not isinstance(nav, list) or len(nav) != 2:
        raise ValueError(f"{ctx}: spatial_envelope.nav_bounds_m 须为 [[x0,y0,z0],[x1,y1,z1]]")
    lo_b, hi_b = check_vec(nav[0], 3, "nav_bounds_m[0]", ctx), check_vec(nav[1], 3, "nav_bounds_m[1]", ctx)
    if not (lo_b[0] < hi_b[0] and lo_b[1] < hi_b[1] and lo_b[2] < hi_b[2]):
        raise ValueError(f"{ctx}: nav_bounds_m 下界须严格小于上界: {nav!r}")
    if "camera_envelope" in env:
        cam = env["camera_envelope"]
        if not isinstance(cam, dict) or not is_finite_num(cam.get("center_yaw_deg", 0.0)):
            raise ValueError(f"{ctx}: camera_envelope 格式非法")
        yb = check_vec(cam.get("yaw_bounds_deg"), 2, "yaw_bounds_deg", ctx)
        if not (-180.0 <= yb[0] < yb[1] <= 180.0):
            raise ValueError(f"{ctx}: yaw_bounds_deg 须在 [-180, 180] 且 min < max: {yb!r}")
        if not (is_finite_num(cam.get("min_dist_m")) and is_finite_num(cam.get("max_dist_m")) and 0.2 <= float(cam["min_dist_m"]) < float(cam["max_dist_m"])):
            raise ValueError(f"{ctx}: camera_envelope 距离区间非法")

    fz = data.get("floor_zone")
    if not isinstance(fz, dict) or fz.get("shape") not in ALLOWED_FLOOR_SHAPES:
        raise ValueError(f"{ctx}: floor_zone.shape 须属于 {sorted(ALLOWED_FLOOR_SHAPES)}")
    check_vec(fz.get("center_xz_m"), 2, "floor_zone.center_xz_m", ctx)
    elev_m = fz.get("elevation_m", 0.0)
    if not is_finite_num(elev_m):
        raise ValueError(f"{ctx}: floor_zone.elevation_m 须为有限数值")
    if fz["shape"] == "disc":
        if not is_finite_num(fz.get("radius_m")) or float(fz["radius_m"]) < 0.3:
            raise ValueError(f"{ctx}: disc floor_zone.radius_m 须 >= 0.3m")
    else:
        sz = check_vec(fz.get("size_xz_m"), 2, "floor_zone.size_xz_m", ctx)
        if sz[0] < 0.6 or sz[1] < 0.6:
            raise ValueError(f"{ctx}: rect floor_zone.size_xz_m 宽高均须 >= 0.6m")

    props = data.get("props")
    if not isinstance(props, list):
        raise ValueError(f"{ctx}: props 须为列表")
    prop_names: set[str] = set()
    mount_ids: set[str] = set()
    occ_refs: list[str] = []
    for idx, p in enumerate(props):
        if not isinstance(p, dict):
            raise ValueError(f"{ctx}: props[{idx}] 须为对象")
        nm = p.get("node_name")
        if not isinstance(nm, str) or "*" in nm or not PROP_NODE_NAME_RE.match(nm):
            raise ValueError(f"{ctx}: props[{idx}].node_name={nm!r} 须匹配 {PROP_NODE_NAME_RE.pattern} 且严禁 * 通配符")
        if nm.lower() in FORBIDDEN_STRUCTURAL_NODES or nm[5:].lower() in FORBIDDEN_STRUCTURAL_NODES:
            raise ValueError(f"{ctx}: props[{idx}].node_name={nm!r} 命中结构根黑名单")
        if nm in prop_names:
            raise ValueError(f"{ctx}: 重复的 prop node_name={nm!r}")
        prop_names.add(nm)
        check_vec(p.get("pivot_m"), 3, f"{nm}.pivot_m", ctx)
        for occ in p.get("occluding_props", []) or []:
            if not isinstance(occ, str) or "*" in occ:
                raise ValueError(f"{ctx}: {nm}.occluding_props 含非法引用 {occ!r}")
            occ_refs.append(occ)
        if p.get("mount") is not None:
            _validate_mount(p["mount"], nm, float(elev_m), mount_ids, ctx)

    screens = data.get("screens", [])
    if not isinstance(screens, list):
        raise ValueError(f"{ctx}: screens 须为列表")
    seen_scr: set[str] = set()
    for sc in screens:
        if not isinstance(sc, dict):
            raise ValueError(f"{ctx}: screen 项须为对象")
        sid = sc.get("screen_id")
        if not isinstance(sid, str) or not SCREEN_NODE_NAME_RE.match(sid) or sid in seen_scr:
            raise ValueError(f"{ctx}: screen_id={sid!r} 非法或重复")
        seen_scr.add(sid)
        if sc.get("kind") not in ALLOWED_SCREEN_KINDS:
            raise ValueError(f"{ctx}: {sid}.kind 须属于 {sorted(ALLOWED_SCREEN_KINDS)}")
        if not (is_finite_num(sc.get("width_m")) and is_finite_num(sc.get("height_m")) and float(sc["width_m"]) > 0 and float(sc["height_m"]) > 0):
            raise ValueError(f"{ctx}: {sid} 宽高须为正数")
        check_vec(sc.get("center_pos_m"), 3, f"{sid}.center_pos_m", ctx)

    modes = data.get("modes")
    if not isinstance(modes, dict) or not modes:
        raise ValueError(f"{ctx}: modes 须为非空预设字典")
    def_mode = data.get("default_mode")
    if def_mode is not None and (not isinstance(def_mode, str) or def_mode not in modes):
        raise ValueError(f"{ctx}: default_mode={def_mode!r} 不在 modes={sorted(modes)} 中")
    for mk, mv in modes.items():
        if not isinstance(mk, str) or not MODE_ID_RE.match(mk) or not isinstance(mv, dict):
            raise ValueError(f"{ctx}: mode={mk!r} 键名或结构非法")
        hide = mv.get("hide_props", [])
        if not isinstance(hide, list) or len(set(hide)) != len(hide) or not all(isinstance(x, str) and "*" not in x for x in hide):
            raise ValueError(f"{ctx}: modes.{mk}.hide_props 须为无重复精确节点名列表（严禁 * 通配符）")
        xforms = mv.get("prop_transforms", {})
        if not isinstance(xforms, dict):
            raise ValueError(f"{ctx}: modes.{mk}.prop_transforms 须为字典")
        for tk, tv in xforms.items():
            if not isinstance(tk, str) or "*" in tk or not isinstance(tv, dict):
                raise ValueError(f"{ctx}: modes.{mk}.prop_transforms[{tk!r}] 非法")
            check_vec(tv.get("offset_m", [0.0, 0.0, 0.0]), 3, f"modes.{mk}.{tk}.offset_m", ctx)
            if not is_finite_num(tv.get("rot_y_deg", 0.0)):
                raise ValueError(f"{ctx}: modes.{mk}.{tk}.rot_y_deg 须为有限数值")
            sc_val = tv.get("scale", 1.0)
            if not is_finite_num(sc_val) or not (0.2 <= float(sc_val) <= 5.0):
                raise ValueError(f"{ctx}: modes.{mk}.{tk}.scale={sc_val!r} 超出 [0.2, 5.0]")
        if check_prop_refs:
            for ref in (*hide, *xforms.keys()):
                if ref not in prop_names:
                    raise ValueError(f"{ctx}: modes.{mk} 引用了未声明的 PROP 节点 {ref!r}")
    if check_prop_refs:
        for ref in occ_refs:
            if ref not in prop_names:
                raise ValueError(f"{ctx}: occluding_props 引用了未声明的 PROP 节点 {ref!r}")


# ==============================================================================
# §2 底层纯函数算子
# ==============================================================================

def check_vec(val: Any, dim: int, field: str, ctx: str) -> list[float]:
    if not isinstance(val, list) or len(val) != dim or not all(is_finite_num(x) for x in val):
        raise ValueError(f"{ctx}: {field} 须为长度为 {dim} 的有限数值数组，实际为 {val!r}")
    return [float(x) for x in val]


def _validate_mount(m: Any, prop_name: str, elev_m: float, mount_ids: set[str], ctx: str) -> None:
    if not isinstance(m, dict):
        raise ValueError(f"{ctx}: {prop_name}.mount 须为对象")
    mid = m.get("mount_id")
    if not isinstance(mid, str) or not MOUNT_NODE_NAME_RE.match(mid) or mid in mount_ids:
        raise ValueError(f"{ctx}: {prop_name}.mount_id={mid!r} 非法或重复")
    mount_ids.add(mid)
    if m.get("kind") not in ALLOWED_MOUNT_KINDS:
        raise ValueError(f"{ctx}: {mid}.kind 须属于 {sorted(ALLOWED_MOUNT_KINDS)}")
    band = resolve_ergo_band(m.get("ergo_profile", "standard_chair"), ctx=f"{ctx}:{mid}")
    spos = check_vec(m.get("seat_pos_m"), 3, f"{mid}.seat_pos_m", ctx)
    sh = m.get("seat_height_m", spos[1])
    if not is_finite_num(sh):
        raise ValueError(f"{ctx}: {mid}.seat_height_m 须为有限数值")
    net_h = float(sh) - elev_m
    if band is not None and not (band[0] - 1e-4 <= net_h <= band[1] + 1e-4):
        raise ValueError(
            f"{ctx}: {mid} 净座高 {net_h:.3f}m 超出 ergo_profile={m.get('ergo_profile')!r} 区间 [{band[0]:.2f}, {band[1]:.2f}]m"
        )
    fwd = check_vec(m.get("forward_vec"), 3, f"{mid}.forward_vec", ctx)
    if math.hypot(fwd[0], fwd[2]) < 1e-4:
        raise ValueError(f"{ctx}: {mid}.forward_vec 水平投影长度不能为 0")
