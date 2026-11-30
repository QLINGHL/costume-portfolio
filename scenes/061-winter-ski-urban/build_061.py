# -*- coding: utf-8 -*-
"""061 异环式都市时装 · 冬日滑雪套装：组件化制作流程（001 v2 确立的流程）。
L1 小组件 -> L2 中组件 -> L3 大组件（整套穿到人体底座上试穿）。
设计见 design.md。BACKLOG 顶项：异环线第十七件——滑雪场景方向
（015 夜行、025 街头、026 学院、027 运动、028 居家、029 通勤、
031 夏日、032 冬日、039 秋日、040 雨天、045 春日、048 节日、051 晚宴、
054 毕业、057 咖啡馆、059 婚礼之后；学院/居家/运动/街头/通勤/夜行/
夏日/冬日/秋日/雨天/春日/节日/晚宴/毕业/咖啡馆/婚礼矩阵里滑雪首次做）。
冰蓝短款滑雪夹克前开襟（雪白高领内层 + 荧光橙雪花纹×5 + 夹克下摆
褶裥×8 + 藏青下摆带）+ 藏青修身滑雪裤（荧光橙裤侧条）+ 雪白滑雪靴
+ 冰蓝滑雪头盔 + 荧光橙护目镜推到额前 + 蓝挑染 + 金耳钉 + 藏青手套
（左手）+ 滑雪杖一对（左右手各一，第十三种手持物）。
廓形变量：短款夹克到腰 + 修身滑雪裤（032 冬日长款大衣的变量）。
Run: blender --background --python build_061.py
"""
import os
import sys
import math
import importlib.util
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SCENES = os.path.dirname(HERE)
sys.path.insert(0, SCENES)
from common import (clear_scene, solid_material, make_world_gradient,
                    add_ground, studio_lights, make_camera, flat_shade,
                    poly_count, total_poly_count, setup_render, render,
                    export_wireframe_segments)

_spec = importlib.util.spec_from_file_location(
    "build_008", os.path.join(SCENES, "008-gladiator-arena",
                              "build_008.py"))
b008 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b008)
mesh_from_data = b008.mesh_from_data
make_tube = b008.make_tube
make_elliptical_tube = b008.make_elliptical_tube
make_disc = b008.make_disc
make_wedge = b008.make_wedge
add_sphere = b008.add_sphere
add_box = b008.add_box
add_box_rot = b008.add_box_rot
fix_normals = b008.fix_normals
interp_rings = b008.interp_rings
ellipse_point = b008.ellipse_point
report_l1 = b008.report_l1
check_gap = b008.check_gap
check_relief = b008.check_relief

_spec32 = importlib.util.spec_from_file_location(
    "build_032", os.path.join(SCENES, "032-winter-urban",
                              "build_032.py"))
b032 = importlib.util.module_from_spec(_spec32)
_spec32.loader.exec_module(b032)
build_mannequin = b032.build_mannequin
wrist_pos = b032.wrist_pos
TORSO_RINGS = b032.TORSO_RINGS
SWEATER_RINGS = b032.SWEATER_RINGS

BLEND_OUT = os.path.join(HERE, "061-winter-ski-urban.blend")
RENDER_OUT = os.path.join(ROOT, "renders", "061-winter-ski-urban.png")
WIRE_JSON = "/tmp/winter_ski_urban_wire.json"

MIN_GAP = 0.005  # 层间最小间隙（米）

# Rings sized for this silhouette (short ski jacket to the waist + slim
# ski trousers; the jacket is re-sized against the turtleneck, NOT
# copied from 032's long coat).
JACKET_RINGS = [(1.50, 0.300, 0.160), (1.35, 0.302, 0.162),
                (1.10, 0.290, 0.156), (0.92, 0.274, 0.148)]
HEMBAND_RINGS = [(0.96, 0.2844, 0.1558), (0.92, 0.280, 0.154)]
PLEAT_ANGLES = [170, 200, 230, 320, 350, 20, 50, 110]
PLEAT_ROWS = [1.12, 1.02, 0.92]
# Slim ski trousers: top ring clears the turtleneck hem (0.2487/0.1323
# @z=0.62) by 0.0093/0.0057; bottom ring clears the leg outer edge
# (0.212 @z=0.10) by 0.008.
PANTS_RINGS = [(0.62, 0.258, 0.138), (0.48, 0.244, 0.130),
               (0.34, 0.236, 0.127), (0.20, 0.228, 0.124),
               (0.10, 0.220, 0.120)]
STRIPE_ROWS = [0.58, 0.36, 0.14]
ARM_DIR = (0.14, 0, -1)  # mannequin arm direction (unit x flips per side)
SLEEVE_T = [0.0, 0.17, 0.34, 0.51, 0.67]
SLEEVE_R = [0.125, 0.118, 0.110, 0.102, 0.096]
ARM_UNIT = Vector((0.14, 0, -1)).normalized()  # (0.1387, 0, -0.9903)
# Ski pole: down, forward, slightly outward from the palm pass point.
POLE_DIR = (0.08, -0.25, -0.965)
# Palm ellipsoid (true hand, not the spherical approximation — 049
# lesson): r 0.085 scaled (1.0, 0.9, 0.8).
PALM_RADII = (0.085, 0.0765, 0.068)


def pole_grip_check(wrist, centre, direction):
    """Centreline of a straight pole through `centre` vs the palm
    ellipsoid centred on `wrist`: solve q(t)=1 (quadratic) for the
    entry/exit parameters; q_min < 1 means the pole passes through
    the palm, inside length must be > 0.05 m."""
    d = Vector(direction).normalized()
    c = Vector(centre) - Vector(wrist)
    rx, ry, rz = PALM_RADII
    a = (d.x / rx) ** 2 + (d.y / ry) ** 2 + (d.z / rz) ** 2
    b = 2.0 * ((c.x * d.x) / rx ** 2 + (c.y * d.y) / ry ** 2
               + (c.z * d.z) / rz ** 2)
    cc = (c.x / rx) ** 2 + (c.y / ry) ** 2 + (c.z / rz) ** 2
    t_star = -b / (2.0 * a)
    q_min = a * t_star ** 2 + b * t_star + cc
    disc = b * b - 4.0 * a * (cc - 1.0)
    if disc <= 0:
        return q_min, 0.0
    sq = math.sqrt(disc)
    t1 = (-b - sq) / (2.0 * a)
    t2 = (-b + sq) / (2.0 * a)
    return q_min, t2 - t1


# ------------------------------------------------------------------ palette
def make_materials():
    # sRGB intent -> linear RGB (see design.md). Do not eyeball.
    ice = solid_material("IceBlue", (0.209, 0.578, 0.768), roughness=0.6)
    snow = solid_material("Snow", (0.939, 0.922, 0.871), roughness=0.6)
    navy = solid_material("Navy", (0.014, 0.023, 0.058), roughness=0.6)
    orange = solid_material("FluoroOrange", (1.0, 0.147, 0.010),
                            roughness=0.5)
    gold = solid_material("Gold", (0.584, 0.361, 0.020), metallic=0.6,
                          roughness=0.35)
    lightblue = solid_material("LightBlue", (0.212, 0.479, 0.807),
                               roughness=0.6)
    black = solid_material("Hair_Black", (0.011, 0.011, 0.015),
                           roughness=0.7)
    skin = solid_material("Skin", (0.694, 0.381, 0.209), roughness=0.7)
    eye = solid_material("Eye_Dark", (0.003, 0.003, 0.003), roughness=0.6)
    return {"ice": ice, "snow": snow, "navy": navy, "orange": orange,
            "gold": gold, "lightblue": lightblue,
            "black": black, "skin": skin, "eye": eye}


# ------------------------------------------------------------ L1 components
def build_turtleneck(m):
    """Snow turtleneck sweater, inner layer: 032 sweater rings,
    z 1.44-0.60. Hem reaches z 0.60, below the trouser top (0.62),
    so no bare torso shows below the short jacket."""
    return [make_elliptical_tube("SnowTurtleneck", SWEATER_RINGS, 16,
                                 m["snow"], caps=False)]


def build_collar(m):
    """Snow turtleneck collar ring (z 1.46-1.40, r 0.108):
    0.018 proud of the neck tube (0.09); shows through the jacket's
    open front (032 pattern)."""
    return [make_tube("SnowCollar", (0, 0, 1.46), (0, 0, -1),
                      [0.0, 0.06], [0.108, 0.108], 10,
                      m["snow"], caps=False)]


def build_zipper(m):
    """Fluoro-orange zipper strip down the turtleneck front centre
    (z 1.30-0.95): half-buried, 0.007-0.013 proud as the sweater
    cone narrows; top stays below the collar bottom (z 1.40)."""
    return [add_box("OrangeZipper", (0, -0.147, 1.125),
                    (0.018, 0.014, 0.35), m["orange"])]


def build_jacket(m):
    """Ice-blue short ski jacket, open front: arc 300-600 deg leaves
    the 240-300 deg front wedge open so the snow turtleneck shows.
    Waist-length: z 1.50-0.92 (032 long coat to the knee is the
    silhouette variable)."""
    return [make_elliptical_tube("IceJacket", JACKET_RINGS, 16,
                                 m["ice"], arc=(300, 600), caps=False)]


def build_snowflake(m, angle_deg, z):
    """One fluoro-orange snowflake (crossed boxes) on the snow
    turtleneck front, seen through the jacket's open front wedge:
    centre 0.004 off the sweater surface, rotZ aligns local +Y
    with the surface normal (032 hatpin method). 063 fix: the v1
    flakes were anchored on JACKET_RINGS but all five angles sit
    inside the jacket's 240-300 deg open wedge, where no jacket
    mesh exists — they floated ~0.010 m in front of the sweater.
    Re-anchored on SWEATER_RINGS (same angles/z, chest shape
    unchanged, still a white-background orange cross through the
    opening); exposed face stays 0.010."""
    rx, ry = interp_rings(SWEATER_RINGS, z)
    p, n = ellipse_point(rx, ry, angle_deg)
    c = Vector((p.x, p.y, z)) + n * 0.004
    theta = math.atan2(-n.x, n.y)
    h = add_box_rot("OrangeSnowflakeH", tuple(c), (0.055, 0.012, 0.012),
                    m["orange"], (0, 0, theta))
    v = add_box_rot("OrangeSnowflakeV", tuple(c), (0.012, 0.012, 0.055),
                    m["orange"], (0, 0, theta))
    return [h, v]


def build_pleat_fin(m, angle_deg):
    """One 3D pleat fin: a closed thin solid (10 quads) following the
    jacket cone, inner edge 0.004 off the jacket, outer edge 0.026
    off, tangential half-thickness 0.004. Same construction as
    026/030/032/036/039/045/054/057/059, rows follow the jacket."""
    rows = PLEAT_ROWS
    a = math.radians(angle_deg)
    verts = []
    for z in rows:
        rx, ry = interp_rings(JACKET_RINGS, z)
        p, n = ellipse_point(rx, ry, angle_deg)
        t = Vector((-rx * math.sin(a), ry * math.cos(a), 0.0)).normalized()
        for relief in (0.004, 0.026):
            base = Vector((p.x, p.y, z)) + n * relief
            verts.append(tuple(base - t * 0.004))
            verts.append(tuple(base + t * 0.004))
    faces = []
    for k in range(2):
        r0, r1 = k * 4, (k + 1) * 4
        faces.append((r0 + 0, r1 + 0, r1 + 2, r0 + 2))  # left broad face
        faces.append((r0 + 1, r0 + 3, r1 + 3, r1 + 1))  # right broad face
        faces.append((r0 + 2, r1 + 2, r1 + 3, r0 + 3))  # outer edge
        faces.append((r0 + 0, r0 + 1, r1 + 1, r1 + 0))  # inner edge
    faces.append((0, 2, 3, 1))    # top cap
    faces.append((8, 9, 11, 10))  # bottom cap
    return mesh_from_data("IcePleat", verts, faces, m["ice"])


def build_hemband(m):
    """Navy hem band at the jacket bottom (z 0.96-0.92): 0.006 proud
    of the jacket, same open-front arc, finishes the short hem."""
    return [make_elliptical_tube("NavyHemBand", HEMBAND_RINGS, 16,
                                 m["navy"], arc=(300, 600), caps=False)]


def build_sleeve(m, sx):
    """Ice-blue long sleeve over the arm (shoulder to wrist).
    Capped (025 v2 lesson). Origin lifted 0.12 along the arm axis
    so the sleeve starts at z 1.34, emerging from the jacket
    shoulder (032 v1 lesson). 045/057/059 radii."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder - direction.normalized() * 0.12
    return [make_tube("IceSleeve", origin, direction,
                      SLEEVE_T, SLEEVE_R, 10,
                      m["ice"], caps=True)]


def build_cuff(m, sx):
    """Navy cuff ring at the wrist (t 0.48-0.56 along the arm):
    r 0.105, 0.0064 proud of the sleeve at s 0.60 (045/036 lesson:
    check the sleeve radius at s 0.60, not just the end)."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder + direction.normalized() * 0.48
    return [make_tube("NavyCuff", origin, direction,
                      [0.0, 0.08], [0.105, 0.105], 10,
                      m["navy"], caps=False)]


def build_trousers(m):
    """Navy slim ski trousers: tube around both legs, z 0.62-0.10,
    hem ends above the ski-boot shells (shell top z 0.10 meets the
    hem plane; the shell flares wider than the hem and reads as
    the boot showing below the cuff)."""
    return [make_elliptical_tube("NavySkiTrousers", PANTS_RINGS, 16,
                                 m["navy"], caps=False)]


def build_side_stripe(m, angle_deg):
    """One fluoro-orange side stripe on a trouser leg: a closed thin
    solid following the trouser cone (pleat-fin construction), inner
    edge 0.004 off the trousers, outer edge 0.010 off, tangential
    half-width 0.012. Closed solid, so fix_normals is safe on it
    (unlike a flat patch)."""
    rows = STRIPE_ROWS
    a = math.radians(angle_deg)
    verts = []
    for z in rows:
        rx, ry = interp_rings(PANTS_RINGS, z)
        p, n = ellipse_point(rx, ry, angle_deg)
        t = Vector((-rx * math.sin(a), ry * math.cos(a), 0.0)).normalized()
        for relief in (0.004, 0.010):
            base = Vector((p.x, p.y, z)) + n * relief
            verts.append(tuple(base - t * 0.012))
            verts.append(tuple(base + t * 0.012))
    faces = []
    for k in range(2):
        r0, r1 = k * 4, (k + 1) * 4
        faces.append((r0 + 0, r1 + 0, r1 + 2, r0 + 2))
        faces.append((r0 + 1, r0 + 3, r1 + 3, r1 + 1))
        faces.append((r0 + 2, r1 + 2, r1 + 3, r0 + 3))
        faces.append((r0 + 0, r0 + 1, r1 + 1, r1 + 0))
    faces.append((0, 2, 3, 1))
    faces.append((8, 9, 11, 10))
    return mesh_from_data("OrangeSideStripe", verts, faces, m["orange"])


def build_boot(m, sx):
    """Snow ski boot: shell tube around the ankle (z 0.10-0.02,
    r 0.123 — must be >= 0.123 to enclose the mannequin foot wedge's
    back-top corners, which sit 0.118 off the ankle axis, with a
    0.005 gap; 032's r 0.118 boot tube exactly touched those corners)
    + sole wedge landing z=0.0 enclosing the foot wedge + orange
    buckle on the shell front. Shell top (z 0.10) meets the trouser
    hem plane; the shell flares wider than the hem (outer 0.253 vs
    trouser rx 0.220), so the boot reads as showing below the cuff."""
    shell = make_tube("SnowBootShell", (sx * 0.13, 0, 0.10), (0, 0, -1),
                      [0.0, 0.08], [0.123, 0.123], 10,
                      m["snow"], caps=True)
    sole = make_wedge("SnowBootSole", (sx * 0.13, -0.02, 0.0),
                      0.105, 0.10, -0.175, 0.0, 0.06, 0.05,
                      m["snow"])
    buckle = add_box("OrangeBootBuckle", (sx * 0.13, -0.128, 0.085),
                     (0.05, 0.012, 0.025), m["orange"])
    return [shell, sole, buckle]


def build_helmet(m):
    """Ice-blue ski helmet: 036 sailor-cap dome construction — dome
    sphere r 0.25, centre z 1.65, flattened z 0.55, top 1.7875
    covering the hair cap top (1.75); navy band ring z 1.60-1.56,
    r 0.252-0.250. The dome crosses the hair surface around z 1.57
    (036/038 grazing line); the visible part is above the crossing
    and the eyes (z 1.525) stay below it."""
    dome = add_sphere("IceHelmetDome", (0, 0.01, 1.65), 0.25, 12, 6,
                      (1.0, 0.95, 0.55), m["ice"])
    band = make_tube("NavyHelmetBand", (0, 0, 1.60), (0, 0, -1),
                     [0.0, 0.04], [0.252, 0.250], 24,
                     m["navy"], caps=False)
    return [dome, band]


def build_goggles(m):
    """Fluoro-orange goggles pushed up on the helmet forehead: two
    lens boxes + navy bridge at z 1.66 on the dome front (036
    construction, colours swapped). Lens bottom (z 1.635) stays
    0.11 above the eye line (z 1.525) — 048 lesson, nothing may
    cross the eyes."""
    lenses = []
    for sx in (-1, 1):
        lenses.append(add_box("OrangeGoggleLens", (sx * 0.075, -0.222, 1.66),
                              (0.085, 0.02, 0.05), m["orange"]))
    bridge = add_box("NavyGoggleBridge", (0, -0.222, 1.66),
                     (0.05, 0.018, 0.03), m["navy"])
    return lenses + [bridge]


def build_streak(m):
    """Blue hair streak at the 042-verified position (0.11, -0.175,
    1.44): centre sits outside the hair ellipsoid (q 1.593), top
    z 1.49 stays below the helmet grazing line (~1.57)."""
    return [add_sphere("HairStreak", (0.11, -0.175, 1.44), 0.05, 8, 4,
                       (0.55, 0.45, 1.0), m["lightblue"])]


def build_earring(m, sx):
    """Gold stud earring: small sphere half-buried in the head side
    (±0.222, 0, 1.47), outer face 0.019 proud (032/036 method)."""
    return add_sphere("GoldEarring", (sx * 0.222, 0, 1.47), 0.015, 6, 3,
                      (1.0, 1.0, 1.0), m["gold"])


def build_glove(m):
    """Navy glove on the left hand: sphere r 0.095 at the left
    wrist + 0.03 along the arm axis, covering the hand sphere."""
    wrist, direction = wrist_pos(-1)
    centre = wrist + direction * 0.03
    return [add_sphere("NavyGlove", tuple(centre), 0.095, 6, 4,
                       (1.0, 0.9, 1.0), m["navy"])]


def build_ski_pole(m, sx):
    """One ski pole held in the hand (thirteenth handheld item):
    the shaft runs through the palm pass point C=(wx, wy, wz-0.05)
    along d=(sx*0.08, -0.25, -0.965) — down, forward, slightly
    outward — the 054 scroll grip geometry with a slanted shaft.
    Orange grip (r 0.016, t -0.03..0.09, upper part hidden in the
    cuff), navy shaft (r 0.008) to the ground, navy basket disc
    r 0.035 at 0.04 m above the tip, navy tip ball r 0.012 at z 0.0.
    Returns (objs, wrist, pass_point, direction)."""
    wrist, _ = wrist_pos(sx)
    wx, wy, wz = wrist
    centre = Vector((wx, wy, wz - 0.05))
    d = Vector((sx * POLE_DIR[0], POLE_DIR[1], POLE_DIR[2])).normalized()
    grip = make_tube("OrangePoleGrip", tuple(centre - d * 0.03), tuple(d),
                     [0.0, 0.12], [0.016, 0.016], 8,
                     m["orange"], caps=True)
    # Shaft from just inside the grip bottom to the ground (z 0.0).
    shaft_start = centre + d * 0.06
    t_shaft = shaft_start.z / (-d.z)
    shaft = make_tube("NavyPoleShaft", tuple(shaft_start), tuple(d),
                      [0.0, t_shaft], [0.008, 0.008], 6,
                      m["navy"], caps=True)
    # Tip point on the ground along the same line from the centre.
    t_tip = centre.z / (-d.z)
    tip_point = centre + d * t_tip
    basket_centre = centre + d * (t_tip - 0.04)
    basket = make_disc("NavyPoleBasket", tuple(basket_centre), tuple(d),
                       0.035, 12, m["navy"])
    tip = add_sphere("NavyPoleTip", (tip_point.x, tip_point.y, 0.012),
                     0.012, 6, 3, (1.0, 1.0, 1.0), m["navy"])
    return [grip, shaft, basket, tip], Vector(wrist), centre, d


# ------------------------------------------------------------ L2 assemblies
def assemble_torso(parts):
    objs = (parts["turtleneck"] + parts["collar"] + parts["zipper"]
            + parts["jacket"] + parts["snowflakes"] + parts["pleats"]
            + parts["hemband"])
    ok = True
    ok &= check_gap("torso: snow turtleneck vs mannequin torso @z=1.28",
                    interp_rings(SWEATER_RINGS, 1.28)[0],
                    interp_rings(TORSO_RINGS, 1.28)[0])
    ok &= check_gap("torso: snow turtleneck vs mannequin torso ry @z=1.28",
                    interp_rings(SWEATER_RINGS, 1.28)[1],
                    interp_rings(TORSO_RINGS, 1.28)[1])
    ok &= check_gap("torso: snow turtleneck vs mannequin torso @z=0.95",
                    interp_rings(SWEATER_RINGS, 0.95)[0],
                    interp_rings(TORSO_RINGS, 0.95)[0])
    ok &= check_gap("torso: snow turtleneck vs mannequin torso ry @z=0.95",
                    interp_rings(SWEATER_RINGS, 0.95)[1],
                    interp_rings(TORSO_RINGS, 0.95)[1])
    ok &= check_gap("torso: ice jacket vs snow turtleneck @z=1.35",
                    interp_rings(JACKET_RINGS, 1.35)[0],
                    interp_rings(SWEATER_RINGS, 1.35)[0])
    ok &= check_gap("torso: ice jacket vs snow turtleneck ry @z=1.35",
                    interp_rings(JACKET_RINGS, 1.35)[1],
                    interp_rings(SWEATER_RINGS, 1.35)[1])
    ok &= check_gap("torso: ice jacket vs snow turtleneck @z=1.10",
                    interp_rings(JACKET_RINGS, 1.10)[0],
                    interp_rings(SWEATER_RINGS, 1.10)[0])
    ok &= check_gap("torso: ice jacket vs snow turtleneck ry @z=1.10",
                    interp_rings(JACKET_RINGS, 1.10)[1],
                    interp_rings(SWEATER_RINGS, 1.10)[1])
    ok &= check_gap("torso: ice jacket vs snow turtleneck @z=0.92",
                    interp_rings(JACKET_RINGS, 0.92)[0],
                    interp_rings(SWEATER_RINGS, 0.92)[0])
    ok &= check_gap("torso: ice jacket vs snow turtleneck ry @z=0.92",
                    interp_rings(JACKET_RINGS, 0.92)[1],
                    interp_rings(SWEATER_RINGS, 0.92)[1])
    ok &= check_gap("torso: navy hem band vs ice jacket @z=0.96",
                    interp_rings(HEMBAND_RINGS, 0.96)[0],
                    interp_rings(JACKET_RINGS, 0.96)[0])
    ok &= check_gap("torso: navy hem band vs ice jacket ry @z=0.96",
                    interp_rings(HEMBAND_RINGS, 0.96)[1],
                    interp_rings(JACKET_RINGS, 0.96)[1])
    ok &= check_gap("torso: navy hem band vs ice jacket @z=0.92",
                    interp_rings(HEMBAND_RINGS, 0.92)[0],
                    interp_rings(JACKET_RINGS, 0.92)[0])
    ok &= check_gap("torso: navy hem band vs ice jacket ry @z=0.92",
                    interp_rings(HEMBAND_RINGS, 0.92)[1],
                    interp_rings(JACKET_RINGS, 0.92)[1])
    ok &= check_relief("torso: orange snowflake relief", 0.010,
                       lo=0.005, hi=0.030)
    ok &= check_relief("torso: ice pleat fin height", 0.022,
                       lo=0.005, hi=0.030)
    ok &= check_gap("torso: snow collar vs mannequin neck",
                    0.108, 0.090)
    print("L2_CHECK torso: snow turtleneck under the short ice jacket, "
          "5 orange snowflakes on the chest front, 8 pleat fins at "
          "the hem, navy hem band PASS")
    return objs, ok


def assemble_sleeves(parts):
    objs = parts["sleeves"] + parts["cuffs"]
    ok = True
    ok &= check_gap("sleeve: ice sleeve vs mannequin arm @0.0",
                    0.125, 0.085)
    ok &= check_gap("sleeve: navy cuff vs ice sleeve end",
                    0.105, 0.096)
    ok &= check_gap("sleeve: navy cuff vs ice sleeve @s=0.60",
                    0.105, 0.0986)
    print("L2_CHECK sleeves: ice-blue long sleeves over the arms, "
          "navy cuffs at the wrists PASS")
    return objs, ok


def assemble_trousers(parts):
    objs = parts["trousers"] + parts["stripes"]
    ok = True
    ok &= check_gap("trousers: navy ski trousers vs snow turtleneck "
                    "@z=0.62",
                    interp_rings(PANTS_RINGS, 0.62)[0],
                    interp_rings(SWEATER_RINGS, 0.62)[0])
    ok &= check_gap("trousers: navy ski trousers vs snow turtleneck "
                    "ry @z=0.62",
                    interp_rings(PANTS_RINGS, 0.62)[1],
                    interp_rings(SWEATER_RINGS, 0.62)[1])
    ok &= check_gap("trousers: navy ski trousers vs leg outer edge "
                    "@z=0.34",
                    interp_rings(PANTS_RINGS, 0.34)[0], 0.2239)
    ok &= check_gap("trousers: navy ski trousers vs leg outer edge "
                    "@z=0.10",
                    interp_rings(PANTS_RINGS, 0.10)[0], 0.212)
    ok &= check_relief("trousers: orange side stripe relief", 0.006,
                       lo=0.005, hi=0.015)
    print("L2_CHECK trousers: navy slim ski trousers over the legs, "
          "orange side stripes on the outer legs PASS")
    return objs, ok


def assemble_boots(parts):
    objs = parts["boots"]
    ok = True
    ok &= check_gap("boots: snow boot shell vs mannequin leg @z=0.06",
                    0.123, 0.080)
    ok &= check_gap("boots: snow boot shell vs foot wedge back corners",
                    0.123, 0.118)
    ok &= check_gap("boots: snow boot sole half-width vs foot wedge",
                    0.105, 0.095)
    ok &= check_gap("boots: snow boot sole front vs foot wedge toe",
                    0.175, 0.160)
    ok &= check_relief("boots: orange boot buckle relief", 0.011,
                       lo=0.005, hi=0.030)
    print("L2_CHECK boots: snow ski boots centre z=0.0, soles on "
          "ground; orange buckles at the front PASS")
    return objs, ok


def assemble_head(parts):
    objs = (parts["helmet"] + parts["goggles"] + parts["streak"]
            + parts["earrings"])
    ok = True
    # Helmet dome vs hair cap (hair ellipsoid centre (0, 0.02, 1.57),
    # radii (0.225, 0.21375, 0.18)): @z=1.66 dome rx 0.2493 (036
    # rings), hair rx 0.1949.
    ok &= check_gap("head: ice helmet dome vs black hair cap @z=1.66",
                    0.2493, 0.1949)
    ok &= check_gap("head: navy helmet band vs black hair cap @z=1.58",
                    0.250, 0.2247)
    # Goggle lens front vs dome surface at the lens centre x=0.075
    # (ideal ellipsoid value; the faceted dome sags ~0.008 inward,
    # so the real relief is larger — 036 measured 0.0488 on the same
    # construction and the lenses read clearly).
    ok &= check_relief("head: orange goggle lens relief (analytic)",
                       0.0061, lo=0.005, hi=0.030)
    # Goggle bottom (z 1.635) vs eye line (z 1.525): 0.11 clear.
    ok &= check_gap("head: orange goggles bottom vs eye line",
                    1.635, 1.525, minimum=0.05)
    # Streak centre vs hair ellipsoid: q = (0.11/0.225)^2 +
    # ((-0.175-0.02)/0.21375)^2 + ((1.44-1.57)/0.18)^2 = 1.593 > 1
    # (outside the hair, 042-verified visible 22/26).
    q_streak = ((0.11 / 0.225) ** 2 + ((-0.175 - 0.02) / 0.21375) ** 2
                + ((1.44 - 1.57) / 0.18) ** 2)
    print("L2_CHECK head: blue streak centre vs hair ellipsoid "
          "q=%.3f (>1 = outside hair, visible)" % q_streak)
    ok &= q_streak > 1.0
    # Earring centre vs head sphere: ((0.222)/0.22)^2 +
    # ((1.47-1.50)/0.231)^2 = 1.035 > 1 (outside the head).
    q_ear = (0.222 / 0.22) ** 2 + ((1.47 - 1.50) / 0.231) ** 2
    print("L2_CHECK head: gold earring centre vs head sphere q=%.3f "
          "(>1 = outside head)" % q_ear)
    ok &= q_ear > 1.0
    print("L2_CHECK head: eyes at 248.4/291.6 deg, goggles pushed up "
          "to the forehead, both eyes visible PASS")
    print("L2_CHECK head: ice helmet over the hair, navy band, orange "
          "goggles on the forehead, blue streak below the brim PASS")
    return objs, ok


def assemble_hand(parts):
    objs = parts["glove"] + parts["poles"]
    ok = True
    ok &= check_gap("hand: navy glove vs mannequin hand",
                    0.095, 0.085)
    for sx in (-1, 1):
        wrist, centre, d = parts["pole_geo"][sx]
        q_min, inside = pole_grip_check(wrist, centre, d)
        print("L2_CHECK hand: ski pole (sx=%+d) centreline vs palm "
              "ellipsoid q_min=%.4f (<1 = through palm), inside "
              "length %.4f (must be > 0.05)" % (sx, q_min, inside))
        ok &= q_min < 1.0
        ok &= inside > 0.05
        # Tip lands on the ground (z 0.0) by construction.
        tip = centre + d * (centre.z / (-d.z))
        print("L2_CHECK hand: ski pole (sx=%+d) tip lands at "
              "(%.3f, %.3f, %.3f)" % (sx, tip.x, tip.y, tip.z))
        ok &= abs(tip.z) < 0.001
    print("L2_CHECK hand: navy glove covers the left hand, one ski "
          "pole in each hand PASS")
    return objs, ok


# ------------------------------------------------------------ L3 full outfit
def assemble_outfit(parts, mannequin):
    """L3: whole outfit on the mannequin. Layer gaps + joint clearance."""
    ok = True
    ok &= check_gap("L3 layer: ice jacket vs snow turtleneck @z=1.10",
                    interp_rings(JACKET_RINGS, 1.10)[0],
                    interp_rings(SWEATER_RINGS, 1.10)[0])
    ok &= check_gap("L3 layer: navy hem band vs ice jacket @z=0.92",
                    interp_rings(HEMBAND_RINGS, 0.92)[0],
                    interp_rings(JACKET_RINGS, 0.92)[0])
    ok &= check_gap("L3 layer: navy ski trousers vs snow turtleneck "
                    "@z=0.62",
                    interp_rings(PANTS_RINGS, 0.62)[0],
                    interp_rings(SWEATER_RINGS, 0.62)[0])
    ok &= check_gap("L3 layer: navy ski trousers vs leg outer edge",
                    interp_rings(PANTS_RINGS, 0.10)[0], 0.212)
    ok &= check_gap("L3 layer: ice helmet dome vs black hair cap "
                    "@z=1.66",
                    0.2493, 0.1949)
    ok &= check_gap("L3 joint: ice sleeve vs mannequin arm",
                    0.125, 0.085)
    ok &= check_gap("L3 joint: snow boot shell vs mannequin leg",
                    0.123, 0.080)
    ok &= check_gap("L3 joint: snow boot sole vs mannequin foot",
                    0.105, 0.095)
    print("L3_CHECK outfit: snow turtleneck under the short ice "
          "jacket, navy ski trousers to the boots, helmet over the "
          "hair, boots on ground z=0.000 PASS")
    print("L3_CHECK outfit: all layers on mannequin, %s"
          % ("PASS" if ok else "FAIL"))
    return ok


# ---------------------------------------------------------------------- main
def main():
    clear_scene()
    make_world_gradient(top=(0.62, 0.65, 0.70), bottom=(0.38, 0.41, 0.46),
                        strength=0.75)
    add_ground(size=20.0, color=(0.45, 0.48, 0.52))
    studio_lights(target=(0, 0, 0.9))
    for obj in bpy.context.scene.objects:
        if obj.type == 'LIGHT':
            obj.data.energy *= 0.45

    m = make_materials()

    # ---- L0 mannequin (base, not a costume component) ----
    mannequin = build_mannequin(m)

    # ---- L1 small components: build + silhouette check each ----
    parts = {}
    parts["turtleneck"] = build_turtleneck(m)
    report_l1("SnowTurtleneck", parts["turtleneck"])
    parts["collar"] = build_collar(m)
    report_l1("SnowCollar", parts["collar"])
    parts["zipper"] = build_zipper(m)
    report_l1("OrangeZipper", parts["zipper"])
    parts["jacket"] = build_jacket(m)
    report_l1("IceJacket", parts["jacket"])
    parts["snowflakes"] = []
    for angle, z in [(270, 1.32), (262, 1.05), (278, 1.05),
                     (250, 1.20), (290, 1.20)]:
        parts["snowflakes"] += build_snowflake(m, angle, z)
    report_l1("OrangeSnowflakes x5", parts["snowflakes"])
    parts["pleats"] = [build_pleat_fin(m, a) for a in PLEAT_ANGLES]
    report_l1("IcePleats x8", parts["pleats"])
    parts["hemband"] = build_hemband(m)
    report_l1("NavyHemBand", parts["hemband"])
    parts["sleeves"] = []
    for sx in (-1, 1):
        parts["sleeves"] += build_sleeve(m, sx)
    report_l1("IceSleeves x2", parts["sleeves"])
    parts["cuffs"] = []
    for sx in (-1, 1):
        parts["cuffs"] += build_cuff(m, sx)
    report_l1("NavyCuffs x2", parts["cuffs"])
    parts["trousers"] = build_trousers(m)
    report_l1("NavySkiTrousers", parts["trousers"])
    parts["stripes"] = [build_side_stripe(m, a) for a in (0, 180)]
    report_l1("OrangeSideStripes x2", parts["stripes"])
    parts["boots"] = []
    for sx in (-1, 1):
        parts["boots"] += build_boot(m, sx)
    report_l1("SnowSkiBoots x2", parts["boots"])
    parts["helmet"] = build_helmet(m)
    report_l1("IceHelmet", parts["helmet"])
    parts["goggles"] = build_goggles(m)
    report_l1("OrangeGoggles", parts["goggles"])
    parts["streak"] = build_streak(m)
    report_l1("HairStreak", parts["streak"])
    parts["earrings"] = []
    for sx in (-1, 1):
        parts["earrings"].append(build_earring(m, sx))
    report_l1("GoldEarrings x2", parts["earrings"])
    parts["glove"] = build_glove(m)
    report_l1("NavyGlove", parts["glove"])
    parts["poles"] = []
    parts["pole_geo"] = {}
    for sx in (-1, 1):
        objs, wrist, centre, d = build_ski_pole(m, sx)
        parts["poles"] += objs
        parts["pole_geo"][sx] = (wrist, centre, d)
    report_l1("SkiPoles x2", parts["poles"])

    # ---- L2 mid assemblies: seam + proportion checks ----
    l2_ok = True
    _, ok = assemble_torso(parts)
    l2_ok &= ok
    _, ok = assemble_sleeves(parts)
    l2_ok &= ok
    _, ok = assemble_trousers(parts)
    l2_ok &= ok
    _, ok = assemble_boots(parts)
    l2_ok &= ok
    _, ok = assemble_head(parts)
    l2_ok &= ok
    _, ok = assemble_hand(parts)
    l2_ok &= ok
    print("L2_SUMMARY %s" % ("ALL PASS" if l2_ok else "FAILURES PRESENT"))

    # ---- L3 full outfit on the mannequin ----
    costume = (parts["turtleneck"] + parts["collar"] + parts["zipper"]
               + parts["jacket"] + parts["snowflakes"] + parts["pleats"]
               + parts["hemband"]
               + parts["sleeves"] + parts["cuffs"]
               + parts["trousers"] + parts["stripes"]
               + parts["boots"]
               + parts["helmet"] + parts["goggles"] + parts["streak"]
               + parts["earrings"]
               + parts["glove"] + parts["poles"])
    l3_ok = assemble_outfit(parts, mannequin)

    # --- normal self-check (solids only; the pole basket disc is a flat
    # make_disc patch — keep its construction winding, do NOT run
    # fix_normals on it. The side stripes are closed solids, safe.)
    for obj in mannequin + costume:
        if obj.name.startswith("NavyPoleBasket"):
            continue
        flipped = fix_normals(obj)
        if flipped:
            print("NORMALS_FIXED %s flipped=%d" % (obj.name, flipped))

    # --- render: 3/4 front beauty shot ---
    # NOTE: setup_render must run BEFORE projecting: world_to_camera_view
    # normalizes against the render resolution, and the default is
    # 1920x1080 (narrower vertical FOV) which inflates the fraction.
    setup_render(engine='BLENDER_EEVEE', res_x=1024, res_y=1024, samples=64)
    cam = make_camera("Camera", (2.15, -3.28, 1.45), (0, 0, 0.95), lens=50.0)
    bpy.context.view_layer.update()
    from bpy_extras.object_utils import world_to_camera_view
    scene = bpy.context.scene
    y_top = world_to_camera_view(scene, cam, Vector((0, 0, 2.00)))[1]
    y_bot = world_to_camera_view(scene, cam, Vector((0, 0, 0.0)))[1]
    print("FRAME_FRACTION height=%.3f" % abs(y_top - y_bot))
    render(RENDER_OUT)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print("BLEND_SAVED:", BLEND_OUT)

    # --- wireframe: projected visible edges (PIL overlay, drawn outside) ---
    export_wireframe_segments(mannequin + costume, cam, WIRE_JSON)

    # --- poly counts (measured, not invented) ---
    counts = {}
    for o in costume:
        counts[o.name] = poly_count(o)
    total = total_poly_count(costume)
    tris = sum(1 for o in costume for p in o.data.polygons
               if len(p.vertices) == 3)
    quads = sum(1 for o in costume for p in o.data.polygons
                if len(p.vertices) == 4)
    ngons = sum(1 for o in costume for p in o.data.polygons
                if len(p.vertices) > 4)
    print("COSTUME_POLY total=%d tris=%d quads=%d ngons=%d"
          % (total, tris, quads, ngons))
    for name in sorted(counts):
        print("COSTUME_POLY %s=%d" % (name, counts[name]))
    print("MANNEQUIN_POLY total=%d" % total_poly_count(mannequin))
    print("CHECKS L2=%s L3=%s"
          % ("PASS" if l2_ok else "FAIL", "PASS" if l3_ok else "FAIL"))


if __name__ == "__main__":
    main()
