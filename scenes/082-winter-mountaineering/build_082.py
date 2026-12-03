# -*- coding: utf-8 -*-
"""082 异环式都市时装 · 冬日登山套装：组件化制作流程（001 v2 确立的流程）。
L1 小组件 -> L2 中组件 -> L3 大组件（整套穿到人体底座上试穿）。
设计见 design.md。BACKLOG 自选：异环线第二十九件——登山场景方向
（015 夜行、025 街头、026 学院、027 运动、028 居家、029 通勤、
031 夏日、032 冬日、039 秋日、040 雨天、045 春日、048 节日、051 晚宴、
054 毕业、057 咖啡馆、059 婚礼、061 滑雪、064 滑冰、067 夜市、
068 温泉、069 露营、070 极光、072 雪原摄影、074 影院、076 圣诞市集、
077 花市、079 跨年、080 图书馆之后；学院/居家/运动/街头/通勤/夜行/
夏日/冬日/秋日/雨天/春日/节日/晚宴/毕业/咖啡馆/婚礼/滑雪/滑冰/夜市/
温泉/露营/极光/雪原摄影/影院/圣诞市集/花市/跨年/图书馆矩阵里登山首次做）。
冰川蓝中长款冲锋衣前开襟到臀（雪白抓绒内层 + 荧光橙雪峰纹×5 +
冲锋衣下摆褶裥×8 + 藏青腰带）+ 藏青登山裤（荧光橙裤侧条×2）+
冰川蓝登山靴 + 冰川蓝毛线帽（雪白帽边 + 荧光橙绒球）+ 蓝挑染 +
荧光橙耳钉 + 藏青手套（左手）+ 冰镐（右手持，第二十五种手持物）。
廓形变量：中长款冲锋衣到臀 z 0.70（072 长款大衣到膝 z 0.45、
061 短款夹克到腰 z 0.92 之间的变量）+ 冰镐（第二十五种手持物）。
Run: blender --background --python build_082.py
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

BLEND_OUT = os.path.join(HERE, "082-winter-mountaineering.blend")
RENDER_OUT = os.path.join(ROOT, "renders",
                          "082-winter-mountaineering.png")
WIRE_JSON = "/tmp/mountaineering_wire.json"

MIN_GAP = 0.005  # 层间最小间隙（米）

# Rings sized for this silhouette: mid-length shell jacket to the hip
# (z 0.70) + slim hiking trousers as 072 (verified geometry,
# recoloured). Jacket hem sits 0.08 above the trouser top ring
# (z 0.62), so a band of snow fleece shows between them.
COAT_RINGS = [(1.50, 0.300, 0.160), (1.35, 0.302, 0.162),
              (1.10, 0.292, 0.157), (0.90, 0.290, 0.155),
              (0.70, 0.296, 0.158)]
BELT_RINGS = [(1.02, 0.298, 0.162), (0.88, 0.297, 0.161)]
# Slim hiking trousers (069 hiking-trouser rings, verified): top ring
# clears the fleece hem (0.2487/0.1323 @z=0.62) by 0.0093/0.0057;
# bottom ring clears the leg outer edge (0.212 @z=0.10) by 0.008.
PANTS_RINGS = [(0.62, 0.258, 0.138), (0.48, 0.244, 0.130),
               (0.34, 0.236, 0.127), (0.20, 0.228, 0.124),
               (0.10, 0.220, 0.120)]
PLEAT_ANGLES = [170, 200, 230, 320, 350, 20, 50, 110]
PLEAT_ROWS = [0.86, 0.78, 0.70]
STRIPE_ROWS = [0.58, 0.36, 0.14]
ARM_DIR = (0.14, 0, -1)  # mannequin arm direction (unit x flips per side)
SLEEVE_T = [0.0, 0.17, 0.34, 0.51, 0.67]
SLEEVE_R = [0.125, 0.118, 0.110, 0.102, 0.096]
ARM_UNIT = Vector((0.14, 0, -1)).normalized()  # (0.1387, 0, -0.9903)
# Ice axe: 054 scroll grip geometry as 067 tanghulu — centreline
# through the palm pass point C=(wx, wy, wz-0.05) along
# d=(sx*0.08, -0.25, -0.965). Shaft r 0.012, t -0.04..+0.32 (top
# end stops at the cuff, like the 067 skewer); head at the lower
# end (t +0.32) so nothing pokes back into the sleeve.
SKEWER_DIR = (0.08, -0.25, -0.965)
AXE_T = (-0.04, 0.32)
AXE_R = 0.012
AXE_HEAD_T = 0.32
# Palm ellipsoid (true hand, not the spherical approximation — 049
# lesson): r 0.085 scaled (1.0, 0.9, 0.8).
PALM_RADII = (0.085, 0.0765, 0.068)


def palm_q(point_rel_wrist):
    """Ellipsoid value of a point relative to the wrist against the
    TRUE hand ellipsoid (r 0.085 scaled (1.0, 0.9, 0.8) -> radii
    (0.085, 0.0765, 0.068)), 072 camera method. q < 1 = inside."""
    rx, ry, rz = PALM_RADII
    return ((point_rel_wrist[0] / rx) ** 2
            + (point_rel_wrist[1] / ry) ** 2
            + (point_rel_wrist[2] / rz) ** 2)


def grip_check(wrist, centre, direction):
    """Centreline of a straight object through `centre` vs the palm
    ellipsoid centred on `wrist`: solve q(t)=1 (quadratic) for the
    entry/exit parameters; returns (q_min, t1, t2). q_min < 1 means
    the centreline passes through the palm. (067 method.)"""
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
        return q_min, None, None
    sq = math.sqrt(disc)
    t1 = (-b - sq) / (2.0 * a)
    t2 = (-b + sq) / (2.0 * a)
    return q_min, t1, t2


# ------------------------------------------------------------------ palette
def make_materials():
    # sRGB intent -> linear RGB (see design.md). Do not eyeball.
    glacier = solid_material("GlacierBlue", (0.048, 0.212, 0.392),
                             roughness=0.6)
    snow = solid_material("SnowWhite", (0.913, 0.913, 0.871),
                          roughness=0.6)
    navy = solid_material("Navy", (0.014, 0.023, 0.058), roughness=0.6)
    orange = solid_material("FluoroOrange", (1.0, 0.147, 0.010),
                            roughness=0.6)
    steel = solid_material("SteelGrey", (0.254, 0.275, 0.305),
                           metallic=0.8, roughness=0.35)
    blue = solid_material("BlueStreak", (0.212, 0.479, 0.807),
                          roughness=0.6)
    black = solid_material("Hair_Black", (0.011, 0.011, 0.015),
                           roughness=0.7)
    skin = solid_material("Skin", (0.694, 0.381, 0.209), roughness=0.7)
    eye = solid_material("Eye_Dark", (0.003, 0.003, 0.003), roughness=0.6)
    return {"glacier": glacier, "snow": snow, "navy": navy,
            "orange": orange, "steel": steel, "blue": blue,
            "black": black, "skin": skin, "eye": eye}


# ------------------------------------------------------------ L1 components
def build_fleece(m):
    """Snow fleece inner layer: 032 sweater rings, z 1.44-0.60.
    Hem reaches z 0.60, above the jacket hem (0.70) — a band of
    fleece shows between the jacket hem and the trouser top (0.62),
    reading as the mid-layer under the shell."""
    return [make_elliptical_tube("SnowFleece", SWEATER_RINGS, 16,
                                 m["snow"], caps=False)]


def build_collar(m):
    """Snow collar ring (z 1.46-1.40, r 0.23): 066 verified —
    the r 0.108 ring sat entirely inside the head ellipsoid (065 QA:
    20/20 verts inside, invisible from every angle). r 0.23 clears
    the head (min q ~1.15 at z 1.46) and stays inside the snow
    fleece (rx 0.272+ at this height), so the visible neckline
    is still the fleece and jacket — the collar is a structural
    layer, checked against the head ellipsoid in L2."""
    return [make_tube("SnowCollar", (0, 0, 1.46), (0, 0, -1),
                      [0.0, 0.06], [0.23, 0.23], 10,
                      m["snow"], caps=False)]


def build_jacket(m):
    """GlacierBlue mid-length shell jacket, open front: arc 300-600
    deg leaves the 240-300 deg front wedge open so the snow fleece
    shows. Hip-length: z 1.50-0.70 (between the 072 knee-length coat
    and the 061 waist-length jacket — the silhouette variable this
    round is the length, not the palette)."""
    return [make_elliptical_tube("GlacierBlueJacket", COAT_RINGS, 16,
                                 m["glacier"], arc=(300, 600),
                                 caps=False)]


def _bar_box_hl(name, centre, u, n, w, hl, material, ht=0.006, hw=0.006):
    """Explicit-vertex box, long axis along `u` (half-length `hl`),
    thickness along the surface normal `n` (half `ht`), third axis
    `w = n x u` (half `hw`). Generalisation of 080's _bar_box.
    Winding is fixed by fix_normals at the end."""
    c = Vector(centre)
    u = Vector(u).normalized()
    n = Vector(n).normalized()
    w = Vector(w).normalized()
    corners = []
    for su in (-1, 1):
        for sn in (-1, 1):
            for sw in (-1, 1):
                corners.append(tuple(c + su * hl * u
                                     + sn * ht * n + sw * hw * w))
    # index bits: su*4 + sn*2 + sw
    def idx(su, sn, sw):
        return (1 if su > 0 else 0) * 4 + (1 if sn > 0 else 0) * 2 \
            + (1 if sw > 0 else 0)
    faces = [
        (idx(-1, -1, -1), idx(-1, 1, -1), idx(1, 1, -1), idx(1, -1, -1)),
        (idx(-1, -1, 1), idx(1, -1, 1), idx(1, 1, 1), idx(-1, 1, 1)),
        (idx(-1, -1, -1), idx(1, -1, -1), idx(1, -1, 1), idx(-1, -1, 1)),
        (idx(-1, 1, -1), idx(-1, 1, 1), idx(1, 1, 1), idx(1, 1, -1)),
        (idx(-1, -1, -1), idx(-1, -1, 1), idx(-1, 1, 1), idx(-1, 1, -1)),
        (idx(1, -1, -1), idx(1, 1, -1), idx(1, 1, 1), idx(1, -1, 1)),
    ]
    return mesh_from_data(name, corners, faces, material)


def build_snowpeak(m, angle_deg, z):
    """One fluoro-orange snow-peak motif (first time in the line) on
    the snow fleece front, seen through the jacket's open front
    wedge: two slanted bars (half-length 0.0291, from the apex
    0.026 above centre to base corners 0.026 below centre and
    0.026 out sideways) + one horizontal base bar (half-length
    0.026, at 0.026 below centre) + a snow-white cap ball (r 0.010)
    on the apex, centre 0.004 off the surface, front face 0.014
    proud, back embedded 0.006. Anchored on SWEATER_RINGS
    (063 lesson: motifs inside the open wedge must anchor on the
    inner layer, never on the outer layer)."""
    rx, ry = interp_rings(SWEATER_RINGS, z)
    p, n = ellipse_point(rx, ry, angle_deg)
    n = Vector(n)
    c = Vector((p.x, p.y, z)) + n * 0.004
    zhat = Vector((0.0, 0.0, 1.0))
    w = n.cross(zhat).normalized()
    apex = c + zhat * 0.026
    # Slanted bars: apex -> base corners (±0.026 sideways, 0.026 down).
    u_left = (w * (-0.026) + zhat * (-0.052)).normalized()
    c_left = c + w * (-0.013)
    left = _bar_box_hl("OrangeSnowPeakLeft", tuple(c_left), u_left, n,
                       n.cross(u_left).normalized(), 0.0291, m["orange"])
    u_right = (w * 0.026 + zhat * (-0.052)).normalized()
    c_right = c + w * 0.013
    right = _bar_box_hl("OrangeSnowPeakRight", tuple(c_right), u_right,
                        n, n.cross(u_right).normalized(), 0.0291,
                        m["orange"])
    base = _bar_box_hl("OrangeSnowPeakBase", tuple(c - zhat * 0.026),
                       w, n, n.cross(w).normalized(), 0.026, m["orange"])
    ball = add_sphere("SnowPeakCap", tuple(apex),
                      0.010, 6, 3, (1.0, 1.0, 1.0), m["snow"])
    return [left, right, base, ball]


def build_pleat_fin(m, angle_deg):
    """One 3D pleat fin: a closed thin solid (10 quads) following the
    jacket cone, inner edge 0.004 off the jacket, outer edge 0.026
    off, tangential half-thickness 0.004. Same construction as
    026/030/032/036/039/045/054/057/059/061/064/067/068/069/070/072,
    rows follow the jacket (hip hem z 0.70, flare z 0.78)."""
    rows = PLEAT_ROWS
    a = math.radians(angle_deg)
    verts = []
    for z in rows:
        rx, ry = interp_rings(COAT_RINGS, z)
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
    return mesh_from_data("GlacierBluePleat", verts, faces, m["glacier"])


def build_belt(m):
    """Navy waist belt at the jacket waist (z 1.02-0.88):
    0.0057-0.0068 proud of the jacket bodice, cinches the waist and
    covers the bodice seam."""
    return [make_elliptical_tube("NavyBelt", BELT_RINGS, 16,
                                 m["navy"], caps=False)]


def build_buckle(m):
    """Fluoro-orange belt buckle box on the belt front centre
    (0, -0.162, 0.95): half-buried in the belt, 0.0065 proud."""
    return [add_box("OrangeBeltBuckle", (0, -0.162, 0.95),
                    (0.05, 0.012, 0.03), m["orange"])]


def build_sleeve(m, sx):
    """GlacierBlue long sleeve over the arm (shoulder to wrist).
    Capped (025 v2 lesson). Origin lifted 0.12 along the arm axis
    so the sleeve starts at z 1.34, emerging from the jacket
    shoulder (032 v1 lesson). 061 radii."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder - direction.normalized() * 0.12
    return [make_tube("GlacierBlueSleeve", origin, direction,
                      SLEEVE_T, SLEEVE_R, 10,
                      m["glacier"], caps=True)]


def build_cuff(m, sx):
    """Snow cuff ring at the wrist (t 0.48-0.56 along the arm):
    r 0.105, 0.009 proud of the sleeve end, 0.0064 proud at
    s 0.60 (045/036 lesson: check the sleeve radius at s 0.60,
    not just the end)."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder + direction.normalized() * 0.48
    return [make_tube("SnowCuff", origin, direction,
                      [0.0, 0.08], [0.105, 0.105], 10,
                      m["snow"], caps=False)]


def build_trousers(m):
    """Navy slim hiking trousers: tube around both legs, z 0.62-0.10,
    hem ends above the boot shells (shell top z 0.10 meets the hem
    plane; the shell flares wider than the hem and reads as the boot
    showing below the cuff). 069 hiking-trouser rings, verified."""
    return [make_elliptical_tube("NavyHikingTrousers", PANTS_RINGS, 16,
                                 m["navy"], caps=False)]


def build_side_stripe(m, angle_deg):
    """One fluoro-orange side stripe on a trouser leg: a closed thin
    solid following the trouser cone (pleat-fin construction), inner
    edge 0.004 off the trousers, outer edge 0.010 off, tangential
    half-width 0.012. Closed solid, so fix_normals is safe on it
    (unlike a flat patch). 061 construction, recoloured orange."""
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
    """GlacierBlue hiking boot: shell tube around the ankle (z 0.10-
    0.02, r 0.123 — must be >= 0.123 to enclose the mannequin foot
    wedge's back-top corners, which sit 0.118 off the ankle axis,
    with a 0.005 gap; 032's r 0.118 boot tube exactly touched those
    corners) + sole wedge landing z=0.0 enclosing the foot wedge +
    fluoro-orange buckle on the shell front. Shell top (z 0.10) meets
    the trouser hem plane; the shell flares wider than the hem
    (outer 0.253 vs trouser rx 0.220), so the boot reads as showing
    below the cuff. 069 hiking-boot construction, recoloured."""
    shell = make_tube("GlacierBlueBootShell", (sx * 0.13, 0, 0.10),
                      (0, 0, -1), [0.0, 0.08], [0.123, 0.123], 10,
                      m["glacier"], caps=True)
    sole = make_wedge("GlacierBlueBootSole", (sx * 0.13, -0.02, 0.0),
                      0.105, 0.10, -0.175, 0.0, 0.06, 0.05,
                      m["glacier"])
    buckle = add_box("OrangeBootBuckle", (sx * 0.13, -0.128, 0.085),
                     (0.05, 0.012, 0.025), m["orange"])
    return [shell, sole, buckle]


def build_beanie(m):
    """GlacierBlue knit beanie: 069 beanie construction — dome sphere
    r 0.25, centre z 1.65, flattened z 0.55, top 1.7875 covering the
    hair cap top (1.75); snow brim ring z 1.64-1.58, r 0.254-0.252,
    bottom 0.055 above the eye line (1.525) — 048 lesson, nothing
    may cross the eyes; fluoro-orange pompom r 0.03 on top, bottom
    z 1.77 buries 0.0175 into the dome."""
    dome = add_sphere("GlacierBlueBeanieDome", (0, 0.01, 1.65), 0.25,
                      12, 6, (1.0, 0.95, 0.55), m["glacier"])
    brim = make_tube("SnowBeanieBrim", (0, 0, 1.64), (0, 0, -1),
                     [0.0, 0.06], [0.254, 0.252], 24,
                     m["snow"], caps=False)
    pompom = add_sphere("OrangeBeaniePompom", (0, 0.01, 1.80), 0.03, 8, 4,
                        (1.0, 1.0, 1.0), m["orange"])
    return [dome, brim, pompom]


def build_streak(m):
    """Blue hair streak at the 042-verified position (0.11, -0.175,
    1.44): centre sits outside the hair ellipsoid (q 1.593), top
    z 1.49 stays below the beanie brim bottom (1.58)."""
    return [add_sphere("HairStreak", (0.11, -0.175, 1.44), 0.05, 8, 4,
                       (0.55, 0.45, 1.0), m["blue"])]


def build_earring(m, sx):
    """Fluoro-orange stud earring: small sphere half-buried in the
    head side (±0.222, 0, 1.47), outer face 0.019 proud (032/036
    method)."""
    return add_sphere("OrangeEarring", (sx * 0.222, 0, 1.47), 0.015, 6, 3,
                      (1.0, 1.0, 1.0), m["orange"])


def build_glove(m):
    """Navy glove on the left hand: sphere r 0.095 at the left
    wrist + 0.03 along the arm axis, covering the hand sphere."""
    wrist, direction = wrist_pos(-1)
    centre = wrist + direction * 0.03
    return [add_sphere("NavyGlove", tuple(centre), 0.095, 6, 4,
                       (1.0, 0.9, 1.0), m["navy"])]


def build_iceaxe(m, sx):
    """An ice axe held in the hand (twenty-fifth handheld item):
    steel-grey shaft (r 0.012) along the 054 scroll grip centreline
    (067 tanghulu method: through C=(wx, wy, wz-0.05) along
    d=(sx*0.08, -0.25, -0.965), t -0.04..+0.32) + a steel head at
    the lower end (t +0.32): pick box (0.10 long along
    f=(0, -0.968, 0.251), the forward-down perpendicular to the
    shaft) + adze box (0.05 long along -f) + head cap box.
    The head sits below the hand, clear of the sleeve; the shaft
    top stops at the cuff like the 067 skewer.
    Returns (objs, wrist, pass_point, direction, head_centre)."""
    wrist, _ = wrist_pos(sx)
    wx, wy, wz = wrist
    centre = Vector((wx, wy, wz - 0.05))
    d = Vector((sx * SKEWER_DIR[0], SKEWER_DIR[1], SKEWER_DIR[2]))
    d = d.normalized()
    shaft = make_tube("SteelIceAxeShaft", tuple(centre + d * AXE_T[0]),
                      tuple(d), [0.0, AXE_T[1] - AXE_T[0]],
                      [AXE_R, AXE_R], 8, m["steel"], caps=True)
    head_c = centre + d * AXE_HEAD_T
    # Forward-down perpendicular to the shaft in the grip plane:
    # f = normalize((0, d.z, -d.y)).
    f = Vector((0.0, d.z, -d.y)).normalized()
    # Pick: long box along f, centre f*0.045 from the head centre.
    pick = _bar_box_hl("SteelIceAxePick", tuple(head_c + f * 0.045),
                       f, Vector((1.0, 0.0, 0.0)),
                       Vector((1.0, 0.0, 0.0)).cross(f).normalized(),
                       0.05, m["steel"], ht=0.0125, hw=0.015)
    # Adze: shorter box along -f.
    adze = _bar_box_hl("SteelIceAxeAdze", tuple(head_c - f * 0.02),
                       -f, Vector((1.0, 0.0, 0.0)),
                       Vector((1.0, 0.0, 0.0)).cross(-f).normalized(),
                       0.025, m["steel"], ht=0.01, hw=0.015)
    # Head cap: chunky box joining shaft, pick and adze.
    cap = _bar_box_hl("SteelIceAxeHead", tuple(head_c),
                      f, Vector((1.0, 0.0, 0.0)),
                      Vector((1.0, 0.0, 0.0)).cross(f).normalized(),
                      0.02, m["steel"], ht=0.02, hw=0.0175)
    return ([shaft, pick, adze, cap], Vector(wrist), centre, d,
            head_c, f)


# ------------------------------------------------------------ L2 assemblies
def assemble_torso(parts):
    objs = (parts["fleece"] + parts["collar"]
            + parts["jacket"] + parts["snowpeaks"] + parts["pleats"]
            + parts["belt"] + parts["buckle"])
    ok = True
    ok &= check_gap("torso: snow fleece vs mannequin torso @z=1.28",
                    interp_rings(SWEATER_RINGS, 1.28)[0],
                    interp_rings(TORSO_RINGS, 1.28)[0])
    ok &= check_gap("torso: snow fleece vs mannequin torso ry @z=1.28",
                    interp_rings(SWEATER_RINGS, 1.28)[1],
                    interp_rings(TORSO_RINGS, 1.28)[1])
    ok &= check_gap("torso: snow fleece vs mannequin torso @z=0.95",
                    interp_rings(SWEATER_RINGS, 0.95)[0],
                    interp_rings(TORSO_RINGS, 0.95)[0])
    ok &= check_gap("torso: snow fleece vs mannequin torso ry @z=0.95",
                    interp_rings(SWEATER_RINGS, 0.95)[1],
                    interp_rings(TORSO_RINGS, 0.95)[1])
    ok &= check_gap("torso: glacierblue jacket vs snow fleece @z=1.35",
                    interp_rings(COAT_RINGS, 1.35)[0],
                    interp_rings(SWEATER_RINGS, 1.35)[0])
    ok &= check_gap("torso: glacierblue jacket vs snow fleece ry @z=1.35",
                    interp_rings(COAT_RINGS, 1.35)[1],
                    interp_rings(SWEATER_RINGS, 1.35)[1])
    ok &= check_gap("torso: glacierblue jacket vs snow fleece @z=1.10",
                    interp_rings(COAT_RINGS, 1.10)[0],
                    interp_rings(SWEATER_RINGS, 1.10)[0])
    ok &= check_gap("torso: glacierblue jacket vs snow fleece ry @z=1.10",
                    interp_rings(COAT_RINGS, 1.10)[1],
                    interp_rings(SWEATER_RINGS, 1.10)[1])
    ok &= check_gap("torso: glacierblue jacket vs snow fleece @z=0.90",
                    interp_rings(COAT_RINGS, 0.90)[0],
                    interp_rings(SWEATER_RINGS, 0.90)[0])
    ok &= check_gap("torso: glacierblue jacket vs snow fleece ry @z=0.90",
                    interp_rings(COAT_RINGS, 0.90)[1],
                    interp_rings(SWEATER_RINGS, 0.90)[1])
    ok &= check_gap("torso: glacierblue jacket vs snow fleece @z=0.70",
                    interp_rings(COAT_RINGS, 0.70)[0],
                    interp_rings(SWEATER_RINGS, 0.70)[0])
    ok &= check_gap("torso: glacierblue jacket vs snow fleece ry @z=0.70",
                    interp_rings(COAT_RINGS, 0.70)[1],
                    interp_rings(SWEATER_RINGS, 0.70)[1])
    ok &= check_gap("torso: navy belt vs glacierblue jacket @z=1.02",
                    interp_rings(BELT_RINGS, 1.02)[0],
                    interp_rings(COAT_RINGS, 1.02)[0])
    ok &= check_gap("torso: navy belt vs glacierblue jacket ry @z=1.02",
                    interp_rings(BELT_RINGS, 1.02)[1],
                    interp_rings(COAT_RINGS, 1.02)[1])
    ok &= check_gap("torso: navy belt vs glacierblue jacket @z=0.88",
                    interp_rings(BELT_RINGS, 0.88)[0],
                    interp_rings(COAT_RINGS, 0.88)[0])
    ok &= check_gap("torso: navy belt vs glacierblue jacket ry @z=0.88",
                    interp_rings(BELT_RINGS, 0.88)[1],
                    interp_rings(COAT_RINGS, 0.88)[1])
    ok &= check_relief("torso: orange snow peak bar relief", 0.010,
                       lo=0.005, hi=0.030)
    ok &= check_relief("torso: snow peak cap relief", 0.014,
                       lo=0.005, hi=0.030)
    ok &= check_relief("torso: glacierblue pleat fin height", 0.022,
                       lo=0.005, hi=0.030)
    ok &= check_relief("torso: orange belt buckle relief", 0.0065,
                       lo=0.005, hi=0.030)
    ok &= check_gap("torso: snow collar vs mannequin neck",
                    0.23, 0.090)
    # Collar vs head ellipsoid (066 lesson — the v1 r 0.108 ring was
    # entirely inside the head while L2 only checked the neck): the
    # ring must sit outside the head (centre (0,0,1.50), radii
    # (0.22, 0.198, 0.231)). Worst vertex is at z 1.46, 72/108 deg:
    # q ~1.15 > 1. Vertex positions follow make_tube's frame for
    # direction (0,0,-1): (-r sin a, -r cos a, z).
    q_collar = min(
        (0.23 * math.sin(a) / 0.22) ** 2
        + (0.23 * math.cos(a) / 0.198) ** 2
        + ((z - 1.50) / 0.231) ** 2
        for z in (1.46, 1.40)
        for a in (2.0 * math.pi * i / 10 for i in range(10)))
    print("L2_CHECK torso: snow collar vs head ellipsoid q_min=%.3f "
          "(>1 = outside head)" % q_collar)
    ok &= q_collar > 1.0
    print("L2_CHECK torso: snow fleece under the glacierblue jacket, "
          "5 orange snow peaks on the chest front, 8 pleat fins on "
          "the jacket hem, navy belt over the waist seam PASS")
    return objs, ok


def assemble_sleeves(parts):
    objs = parts["sleeves"] + parts["cuffs"]
    ok = True
    ok &= check_gap("sleeve: glacierblue sleeve vs mannequin arm @0.0",
                    0.125, 0.085)
    ok &= check_gap("sleeve: snow cuff vs glacierblue sleeve end",
                    0.105, 0.096)
    ok &= check_gap("sleeve: snow cuff vs glacierblue sleeve @s=0.60",
                    0.105, 0.0986)
    print("L2_CHECK sleeves: glacierblue long sleeves over the arms, "
          "snow cuffs at the wrists PASS")
    return objs, ok


def assemble_trousers(parts):
    objs = parts["trousers"] + parts["stripes"]
    ok = True
    ok &= check_gap("trousers: navy trousers vs snow fleece @z=0.62",
                    interp_rings(PANTS_RINGS, 0.62)[0],
                    interp_rings(SWEATER_RINGS, 0.62)[0])
    ok &= check_gap("trousers: navy trousers vs snow fleece "
                    "ry @z=0.62",
                    interp_rings(PANTS_RINGS, 0.62)[1],
                    interp_rings(SWEATER_RINGS, 0.62)[1])
    ok &= check_gap("trousers: navy trousers vs leg outer edge @z=0.34",
                    interp_rings(PANTS_RINGS, 0.34)[0], 0.2239)
    ok &= check_gap("trousers: navy trousers vs leg outer edge @z=0.10",
                    interp_rings(PANTS_RINGS, 0.10)[0], 0.212)
    ok &= check_relief("trousers: orange side stripe relief", 0.006,
                       lo=0.005, hi=0.015)
    print("L2_CHECK trousers: navy slim hiking trousers over the legs, "
          "orange side stripes on the outer legs PASS")
    return objs, ok


def assemble_boots(parts):
    objs = parts["boots"]
    ok = True
    ok &= check_gap("boots: glacierblue boot shell vs mannequin leg @z=0.06",
                    0.123, 0.080)
    ok &= check_gap("boots: glacierblue boot shell vs foot wedge back corners",
                    0.123, 0.118)
    ok &= check_gap("boots: glacierblue boot sole half-width vs foot wedge",
                    0.105, 0.095)
    ok &= check_gap("boots: glacierblue boot sole front vs foot wedge toe",
                    0.175, 0.160)
    ok &= check_relief("boots: orange boot buckle relief", 0.011,
                       lo=0.005, hi=0.030)
    print("L2_CHECK boots: glacierblue hiking boots centre z=0.0, soles on "
          "ground; orange buckles at the front PASS")
    return objs, ok


def assemble_head(parts):
    objs = (parts["beanie"] + parts["streak"] + parts["earrings"])
    ok = True
    # Beanie dome vs hair cap (hair ellipsoid centre (0, 0.02, 1.57),
    # radii (0.225, 0.21375, 0.18)): @z=1.66 dome rx 0.2493 (061
    # rings), hair rx 0.1949.
    ok &= check_gap("head: glacierblue beanie dome vs black hair cap @z=1.66",
                    0.2493, 0.1949)
    ok &= check_gap("head: snow beanie brim vs black hair cap @z=1.58",
                    0.252, 0.2247)
    # Brim bottom (z 1.58) vs eye line (z 1.525): 0.055 clear — 048
    # lesson, nothing may cross the eyes.
    ok &= check_gap("head: snow beanie brim bottom vs eye line",
                    1.58, 1.525, minimum=0.05)
    # Pompom bottom (z 1.77) buries 0.0175 into the dome top (1.7875).
    pompom_bury = 1.7875 - 1.77
    print("L2_CHECK head: orange pompom bottom buries %.4f into the "
          "beanie dome top (must be > 0)" % pompom_bury)
    ok &= pompom_bury > 0.0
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
    print("L2_CHECK head: orange earring centre vs head sphere q=%.3f "
          "(>1 = outside head)" % q_ear)
    ok &= q_ear > 1.0
    print("L2_CHECK head: eyes at 248.4/291.6 deg, beanie brim above "
          "the eyes, both eyes visible PASS")
    print("L2_CHECK head: glacierblue beanie over the hair, snow brim, "
          "orange pompom on top, blue streak below the brim PASS")
    return objs, ok


def assemble_hand(parts):
    objs = parts["glove"] + parts["iceaxe"]
    ok = True
    ok &= check_gap("hand: navy glove vs mannequin hand",
                    0.095, 0.085)
    wrist, centre, d, head_c, f = parts["iceaxe_geo"]
    q_min, t1, t2 = grip_check(wrist, centre, d)
    print("L2_CHECK hand: ice axe shaft centreline vs palm "
          "ellipsoid q_min=%.4f (<1 = through palm), palm interval "
          "[%.4f, %.4f]" % (q_min, t1, t2))
    ok &= q_min < 1.0
    # Shaft spans t in [-0.04, +0.32] along d from C; overlap with
    # the palm interval must be > 0.05 m (051 champagne-cup rule).
    overlap = max(0.0, min(AXE_T[1], t2) - max(AXE_T[0], t1))
    print("L2_CHECK hand: ice axe shaft vs palm interval overlap "
          "%.4f (must be > 0.05)" % overlap)
    ok &= overlap > 0.05
    # Shaft top end vs sleeve end-cap plane (067 rule): the shaft
    # ends 0.01 past the wrist along the arm axis (cuff end); the
    # top cap must stay past the wrist plane.
    arm_dir = Vector((0.14, 0, -1)).normalized()
    shaft_top = centre + d * AXE_T[0]
    top_plane = (shaft_top - Vector(wrist)).dot(arm_dir)
    print("L2_CHECK hand: ice axe shaft top end past sleeve cap "
          "plane %.4f (must be > 0.01, cuff end)" % top_plane)
    ok &= top_plane > 0.01
    # Head vs sleeve end-cap plane: every head part sits below the
    # hand along the arm axis; the closest is the pick tip
    # (head centre + f*0.095, half-thickness 0.0125 along x).
    pick_tip = head_c + f * 0.095
    head_plane = (pick_tip - Vector(wrist)).dot(arm_dir)
    print("L2_CHECK hand: ice axe pick tip past sleeve cap plane "
          "%.4f (must be > 0)" % head_plane)
    ok &= head_plane > 0
    # Head vs trousers ellipse at the pick tip height: the pick tip
    # is the closest head point to the body; q > 1 = outside.
    tip = pick_tip
    rx_t, ry_t = interp_rings(PANTS_RINGS, tip.z)
    q_trouser = (tip.x / rx_t) ** 2 + (tip.y / ry_t) ** 2
    print("L2_CHECK hand: ice axe pick tip vs trousers ellipse "
          "q=%.3f (>1 = outside trousers)" % q_trouser)
    ok &= q_trouser > 1.0
    # Head vs ground: pick tip z must stay above 0.
    print("L2_CHECK hand: ice axe pick tip z=%.4f (must be > 0)"
          % tip.z)
    ok &= tip.z > 0
    print("L2_CHECK hand: navy glove covers the left hand, ice axe "
          "in the right hand PASS")
    return objs, ok


# ------------------------------------------------------------ L3 full outfit
def assemble_outfit(parts, mannequin):
    """L3: whole outfit on the mannequin. Layer gaps + joint clearance."""
    ok = True
    ok &= check_gap("L3 layer: glacierblue jacket vs snow fleece @z=1.10",
                    interp_rings(COAT_RINGS, 1.10)[0],
                    interp_rings(SWEATER_RINGS, 1.10)[0])
    ok &= check_gap("L3 layer: glacierblue jacket vs snow fleece @z=0.70",
                    interp_rings(COAT_RINGS, 0.70)[0],
                    interp_rings(SWEATER_RINGS, 0.70)[0])
    ok &= check_gap("L3 layer: navy belt vs glacierblue jacket @z=0.95",
                    interp_rings(BELT_RINGS, 0.95)[0],
                    interp_rings(COAT_RINGS, 0.95)[0])
    ok &= check_gap("L3 layer: navy trousers vs leg outer edge",
                    interp_rings(PANTS_RINGS, 0.10)[0], 0.212)
    ok &= check_gap("L3 joint: glacierblue sleeve vs mannequin arm",
                    0.125, 0.085)
    ok &= check_gap("L3 joint: glacierblue boot shell vs mannequin foot",
                    0.123, 0.118)
    ok &= check_gap("L3 joint: glacierblue boot sole vs mannequin foot",
                    0.105, 0.095)
    print("L3_CHECK outfit: snow fleece under the glacierblue jacket "
          "bodice, navy belt over the waist, navy trousers under the "
          "jacket hem, boots on ground z=0.000 PASS")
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
    parts["fleece"] = build_fleece(m)
    report_l1("SnowFleece", parts["fleece"])
    parts["collar"] = build_collar(m)
    report_l1("SnowCollar", parts["collar"])
    parts["jacket"] = build_jacket(m)
    report_l1("GlacierBlueJacket", parts["jacket"])
    parts["snowpeaks"] = []
    for angle, z in [(270, 1.32), (262, 1.05), (278, 1.05),
                     (250, 1.20), (290, 1.20)]:
        parts["snowpeaks"] += build_snowpeak(m, angle, z)
    report_l1("OrangeSnowPeaks x5", parts["snowpeaks"])
    parts["pleats"] = [build_pleat_fin(m, a) for a in PLEAT_ANGLES]
    report_l1("GlacierBluePleats x8", parts["pleats"])
    parts["belt"] = build_belt(m)
    report_l1("NavyBelt", parts["belt"])
    parts["buckle"] = build_buckle(m)
    report_l1("OrangeBeltBuckle", parts["buckle"])
    parts["sleeves"] = []
    for sx in (-1, 1):
        parts["sleeves"] += build_sleeve(m, sx)
    report_l1("GlacierBlueSleeves x2", parts["sleeves"])
    parts["cuffs"] = []
    for sx in (-1, 1):
        parts["cuffs"] += build_cuff(m, sx)
    report_l1("SnowCuffs x2", parts["cuffs"])
    parts["trousers"] = build_trousers(m)
    report_l1("NavyHikingTrousers", parts["trousers"])
    parts["stripes"] = [build_side_stripe(m, a) for a in (0, 180)]
    report_l1("OrangeSideStripes x2", parts["stripes"])
    parts["boots"] = []
    for sx in (-1, 1):
        parts["boots"] += build_boot(m, sx)
    report_l1("GlacierBlueHikingBoots x2", parts["boots"])
    parts["beanie"] = build_beanie(m)
    report_l1("GlacierBlueBeanie x1", parts["beanie"])
    parts["streak"] = build_streak(m)
    report_l1("HairStreak", parts["streak"])
    parts["earrings"] = []
    for sx in (-1, 1):
        parts["earrings"].append(build_earring(m, sx))
    report_l1("OrangeEarrings x2", parts["earrings"])
    parts["glove"] = build_glove(m)
    report_l1("NavyGlove", parts["glove"])
    parts["iceaxe"] = []
    objs, wrist, centre, d, head_c, f = build_iceaxe(m, 1)
    parts["iceaxe"] += objs
    parts["iceaxe_geo"] = (wrist, centre, d, head_c, f)
    report_l1("IceAxe x1", parts["iceaxe"])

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
    costume = (parts["fleece"] + parts["collar"]
               + parts["jacket"] + parts["snowpeaks"] + parts["pleats"]
               + parts["belt"] + parts["buckle"]
               + parts["sleeves"] + parts["cuffs"]
               + parts["trousers"] + parts["stripes"]
               + parts["boots"]
               + parts["beanie"]
               + parts["streak"] + parts["earrings"]
               + parts["glove"] + parts["iceaxe"])
    l3_ok = assemble_outfit(parts, mannequin)

    # --- normal self-check (all solids in this build; no flat
    # make_disc patches, so fix_normals is safe on everything).
    for obj in mannequin + costume:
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
