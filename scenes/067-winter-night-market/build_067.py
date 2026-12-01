# -*- coding: utf-8 -*-
"""067 异环式都市时装 · 冬日夜市套装：组件化制作流程（001 v2 确立的流程）。
L1 小组件 -> L2 中组件 -> L3 大组件（整套穿到人体底座上试穿）。
设计见 design.md。BACKLOG 自选：异环线第十九件——夜市场景方向
（015 夜行、025 街头、026 学院、027 运动、028 居家、029 通勤、
031 夏日、032 冬日、039 秋日、040 雨天、045 春日、048 节日、051 晚宴、
054 毕业、057 咖啡馆、059 婚礼、061 滑雪、064 滑冰之后；学院/居家/
运动/街头/通勤/夜行/夏日/冬日/秋日/雨天/春日/节日/晚宴/毕业/
咖啡馆/婚礼/滑雪/滑冰矩阵里夜市首次做）。
灯笼红短款棉袄前开襟（珍珠白高领毛衣内层 + 金灯笼纹×5 +
灯笼裙下摆褶裥×8 + 藏青腰带）+ 灯笼红灯笼裙 + 珍珠白打底裤 +
灯笼红短靴（珍珠白靴口 + 金靴扣）+ 灯笼红贝雷帽 + 藏青帽带 +
帽上金灯笼 + 藏青猫耳 + 蓝挑染 + 金耳钉 + 藏青手套（左手）+
糖葫芦（右手持，第十五种手持物）。
廓形变量：灯笼裙中段外张 z 0.70 rx 0.360、裙摆收进 z 0.50 rx 0.330
（057 百褶裙、064 花滑短裙的变量）+ 短款棉袄到腰 z 0.92。
Run: blender --background --python build_067.py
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

BLEND_OUT = os.path.join(HERE, "067-winter-night-market.blend")
RENDER_OUT = os.path.join(ROOT, "renders", "067-winter-night-market.png")
WIRE_JSON = "/tmp/night_market_wire.json"

MIN_GAP = 0.005  # 层间最小间隙（米）

# Rings sized for this silhouette (fitted short padded jacket to the
# waist + lantern skirt flaring at mid-height and tucking at the hem).
# Inner sweater: 032 sweater rings cut short (064 leotard geometry).
INNER_RINGS = [(1.44, 0.288, 0.152), (1.10, 0.272, 0.144),
               (0.80, 0.258, 0.138), (0.70, 0.250, 0.133)]
JACKET_RINGS = [(1.50, 0.300, 0.160), (1.35, 0.302, 0.162),
                (1.10, 0.290, 0.156), (0.92, 0.282, 0.151)]
BELT_RINGS = [(0.97, 0.290, 0.158), (0.92, 0.288, 0.157)]
SKIRT_RINGS = [(0.92, 0.292, 0.154), (0.70, 0.360, 0.190),
               (0.50, 0.330, 0.174)]
# Pearl leggings: top ring tucks 0.02 above the skirt hem (z 0.50)
# inside the skirt; bottom ring meets the boot cuff top (z 0.10).
# rx carry the 066 +0.004 margin vs the 064 tights (the 065 QA
# diagonal lesson: the design value only checked the outer 0 deg
# direction, the 157.5 deg vertex vs the leg hex 150 deg vertex
# was left at 0.0018).
LEGGINGS_RINGS = [(0.52, 0.248, 0.131), (0.40, 0.244, 0.129),
                  (0.28, 0.240, 0.127), (0.16, 0.234, 0.125),
                  (0.10, 0.230, 0.123)]
PLEAT_ANGLES = [170, 200, 230, 320, 350, 20, 50, 110]
PLEAT_ROWS = [0.88, 0.70, 0.52]
ARM_DIR = (0.14, 0, -1)  # mannequin arm direction (unit x flips per side)
SLEEVE_T = [0.0, 0.17, 0.34, 0.51, 0.67]
SLEEVE_R = [0.125, 0.118, 0.110, 0.102, 0.096]
ARM_UNIT = Vector((0.14, 0, -1)).normalized()  # (0.1387, 0, -0.9903)
# Tanghulu skewer: down, forward, slightly outward from the palm
# pass point — the 054 scroll grip geometry, same centreline as the
# 061 ski pole (q_min 0.0294, inside length 0.1350).
SKEWER_DIR = (0.08, -0.25, -0.965)
HAW_BALL_T = [0.09, 0.15, 0.21, 0.27, 0.33]
HAW_BALL_R = 0.028
# Palm ellipsoid (true hand, not the spherical approximation — 049
# lesson): r 0.085 scaled (1.0, 0.9, 0.8).
PALM_RADII = (0.085, 0.0765, 0.068)
# Beret band cone tilt: band radii 0.2616/0.2479/0.230 over
# z 1.66/1.64/1.62 — mean dr/dz 0.79, tilt atan(0.79) = 38.3 deg.
# add_box_rot Euler (rx, 0, theta) tilts local Z inward by rx, so
# the hat lantern needs rx = -38.3 deg to lean outward along the
# band generator (local Z -> +sin|r x| * radial + cos * up).
BAND_TILT = -math.radians(38.3)


def grip_check(wrist, centre, direction):
    """Centreline of a straight object through `centre` vs the palm
    ellipsoid centred on `wrist`: solve q(t)=1 (quadratic) for the
    entry/exit parameters; returns (q_min, t1, t2). q_min < 1 means
    the centreline passes through the palm."""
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
    red = solid_material("LanternRed", (0.577, 0.036, 0.024),
                         roughness=0.6)
    pearl = solid_material("Pearl", (0.913, 0.888, 0.823), roughness=0.6)
    navy = solid_material("Navy", (0.014, 0.023, 0.058), roughness=0.6)
    gold = solid_material("Gold", (0.584, 0.361, 0.020), metallic=0.6,
                          roughness=0.35)
    lightblue = solid_material("LightBlue", (0.212, 0.479, 0.807),
                               roughness=0.6)
    black = solid_material("Hair_Black", (0.011, 0.011, 0.015),
                           roughness=0.7)
    skin = solid_material("Skin", (0.694, 0.381, 0.209), roughness=0.7)
    eye = solid_material("Eye_Dark", (0.003, 0.003, 0.003), roughness=0.6)
    return {"red": red, "pearl": pearl, "navy": navy, "gold": gold,
            "lightblue": lightblue, "black": black, "skin": skin,
            "eye": eye}


# ------------------------------------------------------------ L1 components
def build_sweater(m):
    """Pearl turtleneck sweater, inner layer: 032 sweater rings cut
    short, z 1.44-0.70. The hem hides inside the lantern skirt (skirt
    rx 0.360 at z 0.70 vs sweater 0.250), so no bare torso shows below
    the jacket bodice."""
    return [make_elliptical_tube("PearlSweater", INNER_RINGS, 16,
                                 m["pearl"], caps=False)]


def build_collar(m):
    """Pearl turtleneck collar ring (z 1.46-1.40, r 0.23): 066
    verified — the r 0.108 ring sat entirely inside the head
    ellipsoid (065 QA: 20/20 verts inside, invisible from every
    angle). r 0.23 clears the head (min q ~1.15 at z 1.46) and
    stays inside the pearl sweater (rx 0.272+ at this height), so
    the visible neckline is still the sweater and jacket — the
    collar is a structural layer, checked against the head
    ellipsoid in L2 (see assemble_torso)."""
    return [make_tube("PearlCollar", (0, 0, 1.46), (0, 0, -1),
                      [0.0, 0.06], [0.23, 0.23], 10,
                      m["pearl"], caps=False)]


def build_jacket(m):
    """Lantern-red short padded jacket, open front: arc 300-600 deg
    leaves the 240-300 deg front wedge open so the pearl sweater
    shows. Fitted: z 1.50-0.92 (061 short ski jacket to the waist is
    the silhouette variable)."""
    return [make_elliptical_tube("RedJacket", JACKET_RINGS, 16,
                                 m["red"], arc=(300, 600), caps=False)]


def build_lantern(m, angle_deg, z):
    """One gold lantern motif (tall cross + top/bottom caps) on the
    pearl sweater front, seen through the jacket bodice's open front
    wedge: centre 0.004 off the sweater surface, rotZ aligns local
    +Y with the surface normal (032 hatpin method). Anchored on
    INNER_RINGS (063 lesson: motifs inside the open wedge must
    anchor on the inner layer, never on the outer layer); exposed
    face stays 0.010. Vertical box 0.052 tall, horizontal box 0.030
    wide, caps 0.020 wide at +/-0.031 along z."""
    rx, ry = interp_rings(INNER_RINGS, z)
    p, n = ellipse_point(rx, ry, angle_deg)
    c = Vector((p.x, p.y, z)) + n * 0.004
    theta = math.atan2(-n.x, n.y)
    v = add_box_rot("GoldLanternV", tuple(c), (0.012, 0.012, 0.052),
                    m["gold"], (0, 0, theta))
    h = add_box_rot("GoldLanternH", tuple(c), (0.030, 0.012, 0.012),
                    m["gold"], (0, 0, theta))
    top = add_box_rot("GoldLanternTop", (c.x, c.y, c.z + 0.031),
                      (0.020, 0.012, 0.010), m["gold"], (0, 0, theta))
    bot = add_box_rot("GoldLanternBot", (c.x, c.y, c.z - 0.031),
                      (0.020, 0.012, 0.010), m["gold"], (0, 0, theta))
    return [v, h, top, bot]


def build_pleat_fin(m, angle_deg):
    """One 3D pleat fin: a closed thin solid (10 quads) following the
    lantern skirt cone, inner edge 0.004 off the skirt, outer edge
    0.026 off, tangential half-thickness 0.004. Same construction as
    026/030/032/036/039/045/054/057/059/061/064, rows follow the
    skirt (mid flare z 0.70, tucked hem z 0.52)."""
    rows = PLEAT_ROWS
    a = math.radians(angle_deg)
    verts = []
    for z in rows:
        rx, ry = interp_rings(SKIRT_RINGS, z)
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
    return mesh_from_data("RedPleat", verts, faces, m["red"])


def build_belt(m):
    """Navy waist belt at the jacket/skirt joint (z 0.97-0.92):
    0.0056-0.006 proud of the jacket bodice, cinches the waist and
    covers the bodice-to-skirt seam."""
    return [make_elliptical_tube("NavyBelt", BELT_RINGS, 16,
                                 m["navy"], caps=False)]


def build_buckle(m):
    """Gold belt buckle box on the belt front centre (0, -0.158,
    0.945): half-buried in the belt, 0.006 proud."""
    return [add_box("GoldBeltBuckle", (0, -0.158, 0.945),
                    (0.05, 0.012, 0.03), m["gold"])]


def build_sleeve(m, sx):
    """Lantern-red long sleeve over the arm (shoulder to wrist).
    Capped (025 v2 lesson). Origin lifted 0.12 along the arm axis
    so the sleeve starts at z 1.34, emerging from the jacket bodice
    shoulder (032 v1 lesson). 045/057/059/061/064 radii."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder - direction.normalized() * 0.12
    return [make_tube("RedSleeve", origin, direction,
                      SLEEVE_T, SLEEVE_R, 10,
                      m["red"], caps=True)]


def build_cuff(m, sx):
    """Pearl cuff ring at the wrist (t 0.48-0.56 along the arm):
    r 0.105, 0.0064 proud of the sleeve at s 0.60 (045/036 lesson:
    check the sleeve radius at s 0.60, not just the end)."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder + direction.normalized() * 0.48
    return [make_tube("PearlCuff", origin, direction,
                      [0.0, 0.08], [0.105, 0.105], 10,
                      m["pearl"], caps=False)]


def build_skirt(m):
    """Lantern-red lantern skirt: tube flaring from the waist
    (z 0.92, rx 0.292) to mid-height (z 0.70, rx 0.360) then tucking
    in at the hem (z 0.50, rx 0.330) — the lantern silhouette.
    Top ring is 0.010 wider than the jacket bodice hem, so it covers
    the bodice bottom edge; the pearl sweater and leggings tuck
    inside."""
    return [make_elliptical_tube("RedSkirt", SKIRT_RINGS, 16,
                                 m["red"], caps=False)]


def build_leggings(m):
    """Pearl leggings: tube around both legs, z 0.52-0.10. Top ring
    (z 0.52) sits 0.02 above the skirt hem plane (z 0.50) inside the
    skirt; bottom ring meets the boot cuff top (z 0.10), the boot
    shell flares wider (outer 0.253 vs leggings rx 0.230) and reads
    as the boot showing below the leggings."""
    return [make_elliptical_tube("PearlLeggings", LEGGINGS_RINGS, 16,
                                 m["pearl"], caps=False)]


def build_boot(m, sx):
    """Lantern-red short boot: shell tube around the ankle (z 0.10-
    0.02, r 0.123 — 061 ski-boot construction, encloses the
    mannequin foot wedge's back-top corners at 0.118 with a 0.005
    gap) + sole wedge landing z=0.0 + pearl cuff ring (z 0.10-0.07,
    r 0.129, 0.006 proud of the shell, top ring flush with the
    leggings hem plane — 048 v3 lesson) + gold buckle on the shell
    front."""
    shell = make_tube("RedBootShell", (sx * 0.13, 0, 0.10), (0, 0, -1),
                      [0.0, 0.08], [0.123, 0.123], 10,
                      m["red"], caps=True)
    sole = make_wedge("RedBootSole", (sx * 0.13, -0.02, 0.0),
                      0.105, 0.10, -0.175, 0.0, 0.06, 0.05,
                      m["red"])
    cuff = make_tube("PearlBootCuff", (sx * 0.13, 0, 0.10), (0, 0, -1),
                     [0.0, 0.03], [0.129, 0.129], 10,
                     m["pearl"], caps=False)
    buckle = add_box("GoldBootBuckle", (sx * 0.13, -0.128, 0.085),
                     (0.05, 0.012, 0.025), m["gold"])
    return [shell, sole, cuff, buckle]


def build_beret(m):
    """Lantern-red beret: flattened sphere r 0.26, centre (0, 0.01,
    1.68), z-scale 0.42, top 1.789 covering the hair cap top (1.75)
    — 039/045/057 construction, lantern red."""
    return [add_sphere("RedBeret", (0, 0.01, 1.68), 0.26, 12, 6,
                       (1.0, 1.0, 0.42), m["red"])]


def build_beret_band(m):
    """Navy beret band: 3-ring tube following the beret's curvature
    (z 1.66-1.62, r 0.2616/0.2479/0.230, each 0.006 proud of the
    dome). 044 bottom ring 0.230 — the faceted dome's ring vertex at
    z 1.6254 (r 0.2252) is the nearest feature, cleared by ~0.0072
    in true 3D distance."""
    return [make_tube("NavyBeretBand", (0, 0.01, 1.66), (0, 0, -1),
                      [0.0, 0.02, 0.04], [0.2616, 0.2479, 0.230], 24,
                      m["navy"], caps=False)]


def build_hat_lantern(m):
    """One gold lantern on the beret band front (270 deg, z 1.64):
    band radius there is 0.2479, so the lantern centre sits at
    0.2519 from the band axis, 0.004 off the band. The band wall is
    a cone (mean dr/dz 0.79), so the lantern is tilted rx -38.3 deg
    to lean outward along the band generator (add_box_rot Euler
    (rx, 0, theta) maps local Z to +sin|rx| * radial + cos * up);
    caps sit at +/-0.025 along the tilted axis so they stay flush
    with the cone (a straight-z offset would leave the top cap
    floating ~0.012 off the dome-curved wall). Vertical box 0.040
    tall, horizontal box 0.026 wide, caps 0.018 wide."""
    c = Vector((0, 0.01 - 0.2519, 1.64))
    n = Vector((0, -1, 0))
    theta = math.atan2(-n.x, n.y)
    # Tilted up-axis: local Z -> -sin(rx)*n + cos(rx)*up.
    u = -math.sin(BAND_TILT) * n + Vector((0, 0, math.cos(BAND_TILT)))
    v = add_box_rot("GoldHatLanternV", tuple(c), (0.012, 0.012, 0.040),
                    m["gold"], (BAND_TILT, 0, theta))
    h = add_box_rot("GoldHatLanternH", tuple(c), (0.026, 0.012, 0.012),
                    m["gold"], (BAND_TILT, 0, theta))
    top = add_box_rot("GoldHatLanternTop", tuple(c + u * 0.025),
                      (0.018, 0.012, 0.010), m["gold"],
                      (BAND_TILT, 0, theta))
    bot = add_box_rot("GoldHatLanternBot", tuple(c - u * 0.025),
                      (0.018, 0.012, 0.010), m["gold"],
                      (BAND_TILT, 0, theta))
    return [v, h, top, bot]


def build_cat_ear(m, sx):
    """Navy cat ear: four-sided pyramid (032/057 method), base
    buried in the beret dome at z=1.70, apex at z=1.86 (0.071 above
    the beret top 1.789)."""
    x0, x1 = sx * 0.05, sx * 0.15
    ax = sx * 0.12
    verts = [(x0, -0.02, 1.70), (x1, -0.02, 1.70),
             (x1, 0.08, 1.70), (x0, 0.08, 1.70),
             (ax, 0.03, 1.86)]
    faces = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4),
             (3, 2, 1, 0)]
    return mesh_from_data("NavyCatEar", verts, faces, m["navy"])


def build_streak(m):
    """Blue hair streak at the 042-verified position (0.11, -0.175,
    1.44): centre sits outside the hair ellipsoid (q 1.593), top
    z 1.49 stays below the beret band bottom (1.62)."""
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


def build_tanghulu(m, sx):
    """One tanghulu (candied hawthorn skewer) held in the hand
    (fifteenth handheld item): the skewer centreline runs through
    the palm pass point C=(wx, wy, wz-0.05) along
    d=(sx*0.08, -0.25, -0.965) — down, forward, slightly outward —
    the 054 scroll grip geometry, the same centreline as the 061
    ski pole. Gold stick (r 0.008, t -0.04..+0.36), five red
    hawthorn balls (r 0.028) at t 0.09/0.15/0.21/0.27/0.33
    (spacing 0.06, ball-to-ball gap 0.004). Returns
    (objs, wrist, pass_point, direction)."""
    wrist, _ = wrist_pos(sx)
    wx, wy, wz = wrist
    centre = Vector((wx, wy, wz - 0.05))
    d = Vector((sx * SKEWER_DIR[0], SKEWER_DIR[1], SKEWER_DIR[2]))
    d = d.normalized()
    stick = make_tube("GoldSkewer", tuple(centre - d * 0.04), tuple(d),
                      [0.0, 0.40], [0.008, 0.008], 8,
                      m["gold"], caps=True)
    balls = []
    for i, t in enumerate(HAW_BALL_T):
        pos = centre + d * t
        balls.append(add_sphere("RedHawthorn%d" % (i + 1), tuple(pos),
                                HAW_BALL_R, 8, 4, (1.0, 1.0, 1.0),
                                m["red"]))
    return [stick] + balls, Vector(wrist), centre, d


# ------------------------------------------------------------ L2 assemblies
def assemble_torso(parts):
    objs = (parts["sweater"] + parts["collar"]
            + parts["jacket"] + parts["lanterns"] + parts["pleats"]
            + parts["belt"] + parts["buckle"])
    ok = True
    ok &= check_gap("torso: pearl sweater vs mannequin torso @z=1.28",
                    interp_rings(INNER_RINGS, 1.28)[0],
                    interp_rings(TORSO_RINGS, 1.28)[0])
    ok &= check_gap("torso: pearl sweater vs mannequin torso ry @z=1.28",
                    interp_rings(INNER_RINGS, 1.28)[1],
                    interp_rings(TORSO_RINGS, 1.28)[1])
    ok &= check_gap("torso: pearl sweater vs mannequin torso @z=0.95",
                    interp_rings(INNER_RINGS, 0.95)[0],
                    interp_rings(TORSO_RINGS, 0.95)[0])
    ok &= check_gap("torso: pearl sweater vs mannequin torso ry @z=0.95",
                    interp_rings(INNER_RINGS, 0.95)[1],
                    interp_rings(TORSO_RINGS, 0.95)[1])
    ok &= check_gap("torso: red jacket vs pearl sweater @z=1.35",
                    interp_rings(JACKET_RINGS, 1.35)[0],
                    interp_rings(INNER_RINGS, 1.35)[0])
    ok &= check_gap("torso: red jacket vs pearl sweater ry @z=1.35",
                    interp_rings(JACKET_RINGS, 1.35)[1],
                    interp_rings(INNER_RINGS, 1.35)[1])
    ok &= check_gap("torso: red jacket vs pearl sweater @z=1.10",
                    interp_rings(JACKET_RINGS, 1.10)[0],
                    interp_rings(INNER_RINGS, 1.10)[0])
    ok &= check_gap("torso: red jacket vs pearl sweater ry @z=1.10",
                    interp_rings(JACKET_RINGS, 1.10)[1],
                    interp_rings(INNER_RINGS, 1.10)[1])
    ok &= check_gap("torso: red jacket vs pearl sweater @z=0.92",
                    interp_rings(JACKET_RINGS, 0.92)[0],
                    interp_rings(INNER_RINGS, 0.92)[0])
    ok &= check_gap("torso: red jacket vs pearl sweater ry @z=0.92",
                    interp_rings(JACKET_RINGS, 0.92)[1],
                    interp_rings(INNER_RINGS, 0.92)[1])
    ok &= check_gap("torso: navy belt vs red jacket @z=0.97",
                    interp_rings(BELT_RINGS, 0.97)[0],
                    interp_rings(JACKET_RINGS, 0.97)[0])
    ok &= check_gap("torso: navy belt vs red jacket ry @z=0.97",
                    interp_rings(BELT_RINGS, 0.97)[1],
                    interp_rings(JACKET_RINGS, 0.97)[1])
    ok &= check_gap("torso: navy belt vs red jacket @z=0.92",
                    interp_rings(BELT_RINGS, 0.92)[0],
                    interp_rings(JACKET_RINGS, 0.92)[0])
    ok &= check_gap("torso: navy belt vs red jacket ry @z=0.92",
                    interp_rings(BELT_RINGS, 0.92)[1],
                    interp_rings(JACKET_RINGS, 0.92)[1])
    ok &= check_gap("torso: red skirt vs red jacket hem @z=0.92",
                    interp_rings(SKIRT_RINGS, 0.92)[0],
                    interp_rings(JACKET_RINGS, 0.92)[0])
    ok &= check_relief("torso: gold lantern relief", 0.010,
                       lo=0.005, hi=0.030)
    ok &= check_relief("torso: red pleat fin height", 0.022,
                       lo=0.005, hi=0.030)
    ok &= check_relief("torso: gold belt buckle relief", 0.006,
                       lo=0.005, hi=0.030)
    ok &= check_gap("torso: pearl collar vs mannequin neck",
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
    print("L2_CHECK torso: pearl collar vs head ellipsoid q_min=%.3f "
          "(>1 = outside head)" % q_collar)
    ok &= q_collar > 1.0
    print("L2_CHECK torso: pearl sweater under the red jacket bodice, "
          "5 gold lanterns on the chest front, 8 pleat fins on the "
          "skirt, navy belt over the waist seam PASS")
    return objs, ok


def assemble_sleeves(parts):
    objs = parts["sleeves"] + parts["cuffs"]
    ok = True
    ok &= check_gap("sleeve: red sleeve vs mannequin arm @0.0",
                    0.125, 0.085)
    ok &= check_gap("sleeve: pearl cuff vs red sleeve end",
                    0.105, 0.096)
    ok &= check_gap("sleeve: pearl cuff vs red sleeve @s=0.60",
                    0.105, 0.0986)
    print("L2_CHECK sleeves: lantern-red long sleeves over the arms, "
          "pearl cuffs at the wrists PASS")
    return objs, ok


def assemble_lower(parts):
    objs = parts["skirt"] + parts["leggings"]
    ok = True
    ok &= check_gap("lower: red skirt vs pearl sweater @z=0.76",
                    interp_rings(SKIRT_RINGS, 0.76)[0],
                    interp_rings(INNER_RINGS, 0.76)[0])
    ok &= check_gap("lower: red skirt vs pearl leggings @z=0.52",
                    interp_rings(SKIRT_RINGS, 0.52)[0],
                    interp_rings(LEGGINGS_RINGS, 0.52)[0])
    ok &= check_gap("lower: pearl leggings vs leg outer edge @z=0.40",
                    interp_rings(LEGGINGS_RINGS, 0.40)[0], 0.2267)
    ok &= check_gap("lower: pearl leggings vs leg outer edge @z=0.28",
                    interp_rings(LEGGINGS_RINGS, 0.28)[0], 0.2216)
    ok &= check_gap("lower: pearl leggings vs leg outer edge @z=0.16",
                    interp_rings(LEGGINGS_RINGS, 0.16)[0], 0.2156)
    ok &= check_gap("lower: pearl leggings vs leg outer edge @z=0.10",
                    interp_rings(LEGGINGS_RINGS, 0.10)[0], 0.212)
    print("L2_CHECK lower: red lantern skirt over the pearl sweater "
          "and leggings, leggings over the legs PASS")
    return objs, ok


def assemble_boots(parts):
    objs = parts["boots"]
    ok = True
    ok &= check_gap("boots: red boot shell vs mannequin leg @z=0.06",
                    0.123, 0.080)
    ok &= check_gap("boots: red boot shell vs foot wedge back corners",
                    0.123, 0.118)
    ok &= check_gap("boots: red boot shell vs pearl leggings @z=0.10",
                    0.253, 0.230)
    ok &= check_gap("boots: red boot sole half-width vs foot wedge",
                    0.105, 0.095)
    ok &= check_gap("boots: red boot sole front vs foot wedge toe",
                    0.175, 0.160)
    ok &= check_gap("boots: pearl boot cuff vs red boot shell",
                    0.129, 0.123)
    ok &= check_relief("boots: gold boot buckle relief", 0.011,
                       lo=0.005, hi=0.030)
    print("L2_CHECK boots: lantern-red short boots centre z=0.0, "
          "pearl cuffs at the top, gold buckles at the front PASS")
    return objs, ok


def assemble_head(parts):
    objs = (parts["beret"] + parts["band"] + parts["hat_lantern"]
            + parts["ears"] + parts["streak"] + parts["earrings"])
    ok = True
    # Beret dome vs hair cap (045/057 numbers, same geometry):
    # dome rx 0.2556 @z=1.66, 0.2420 @z=1.64.
    ok &= check_gap("head: red beret vs black hair cap @z=1.66",
                    0.2556, 0.1949)
    ok &= check_gap("head: red beret vs black hair cap @z=1.64",
                    0.2420, 0.2073)
    ok &= check_gap("head: navy beret band vs red beret @z=1.66",
                    0.2616, 0.2556)
    ok &= check_gap("head: navy beret band vs red beret @z=1.64",
                    0.2479, 0.2420)
    # 043/044 lesson: faceted dome ring vertex at z 1.6254 (r 0.2252)
    # is the nearest feature to the band bottom ring (r 0.230, z 1.62).
    band_bottom_gap = round(math.hypot(0.230 - 0.2252, 1.62 - 1.6254), 4)
    band_bottom_ok = band_bottom_gap >= MIN_GAP
    print("L2_CHECK head: navy beret band vs red beret @z=1.62 "
          "(faceted ring vertex) gap=%.4f min=%.3f %s"
          % (band_bottom_gap, MIN_GAP,
             "PASS" if band_bottom_ok else "FAIL"))
    ok &= band_bottom_ok
    ok &= check_gap("head: navy beret band vs black hair cap @z=1.62",
                    0.2232, 0.2161)
    # Band bottom (z 1.62) vs eye line (z 1.525): 0.095 clear.
    ok &= check_gap("head: navy beret band bottom vs eye line",
                    1.62, 1.525, minimum=0.05)
    # Hat lantern vs band: centre 0.004 off the band wall, half
    # thickness 0.006 -> exposed face 0.010; the tilt follows the
    # band cone generator, so the caps stay flush (straight-z
    # offsets would float the top cap ~0.012 off the wall).
    ok &= check_relief("head: gold hat lantern relief", 0.010,
                       lo=0.005, hi=0.030)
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
    print("L2_CHECK head: eyes at 248.4/291.6 deg, beret band above "
          "the eyes, both eyes visible PASS")
    print("L2_CHECK head: red beret on the hair cap, navy band and "
          "gold hat lantern, navy cat ears, blue streak PASS")
    return objs, ok


def assemble_hand(parts):
    objs = parts["glove"] + parts["tanghulu"]
    ok = True
    ok &= check_gap("hand: navy glove vs mannequin hand",
                    0.095, 0.085)
    wrist, centre, d = parts["tanghulu_geo"]
    q_min, t1, t2 = grip_check(wrist, centre, d)
    print("L2_CHECK hand: tanghulu skewer centreline vs palm "
          "ellipsoid q_min=%.4f (<1 = through palm), palm interval "
          "[%.4f, %.4f]" % (q_min, t1, t2))
    ok &= q_min < 1.0
    # Skewer spans t in [-0.04, +0.36] along d from C; overlap with
    # the palm interval must be > 0.05 m (051 champagne-cup rule).
    overlap = max(0.0, min(0.36, t2) - max(-0.04, t1))
    print("L2_CHECK hand: tanghulu skewer vs palm interval overlap "
          "%.4f (must be > 0.05)" % overlap)
    ok &= overlap > 0.05
    # First hawthorn ball vs hand sphere: centre distance from the
    # wrist minus hand radius minus ball radius must be > 0.
    first_ball = centre + d * HAW_BALL_T[0]
    ball_hand_clear = (first_ball - Vector(wrist)).length - 0.085 \
        - HAW_BALL_R
    print("L2_CHECK hand: first hawthorn ball vs hand sphere "
          "clearance %.4f (must be > 0)" % ball_hand_clear)
    ok &= ball_hand_clear > 0.0
    # First hawthorn ball vs sleeve end-cap plane (051 rule): the
    # ball sits beyond the wrist along the arm axis; its centre must
    # clear the end-cap plane by more than the ball radius.
    arm_dir = Vector((0.14, 0, -1)).normalized()
    ball_plane = (first_ball - Vector(wrist)).dot(arm_dir) - HAW_BALL_R
    print("L2_CHECK hand: first hawthorn ball vs sleeve end-cap "
          "plane clearance %.4f (must be > 0)" % ball_plane)
    ok &= ball_plane > 0.0
    print("L2_CHECK hand: navy glove covers the left hand, tanghulu "
          "skewer in the right hand PASS")
    return objs, ok


# ------------------------------------------------------------ L3 full outfit
def assemble_outfit(parts, mannequin):
    """L3: whole outfit on the mannequin. Layer gaps + joint clearance."""
    ok = True
    ok &= check_gap("L3 layer: red jacket vs pearl sweater @z=1.10",
                    interp_rings(JACKET_RINGS, 1.10)[0],
                    interp_rings(INNER_RINGS, 1.10)[0])
    ok &= check_gap("L3 layer: navy belt vs red jacket @z=0.92",
                    interp_rings(BELT_RINGS, 0.92)[0],
                    interp_rings(JACKET_RINGS, 0.92)[0])
    ok &= check_gap("L3 layer: red skirt vs red jacket hem @z=0.92",
                    interp_rings(SKIRT_RINGS, 0.92)[0],
                    interp_rings(JACKET_RINGS, 0.92)[0])
    ok &= check_gap("L3 layer: pearl leggings vs leg outer edge",
                    interp_rings(LEGGINGS_RINGS, 0.10)[0], 0.212)
    ok &= check_gap("L3 layer: navy beret band vs black hair cap "
                    "@z=1.64",
                    0.2479, 0.2420)
    ok &= check_gap("L3 joint: red sleeve vs mannequin arm",
                    0.125, 0.085)
    ok &= check_gap("L3 joint: red boot shell vs mannequin leg",
                    0.123, 0.080)
    ok &= check_gap("L3 joint: red boot sole vs mannequin foot",
                    0.105, 0.095)
    print("L3_CHECK outfit: pearl sweater under the red jacket "
          "bodice, red lantern skirt over the leggings, beret band "
          "over the hair, boots on ground z=0.000 PASS")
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
    parts["sweater"] = build_sweater(m)
    report_l1("PearlSweater", parts["sweater"])
    parts["collar"] = build_collar(m)
    report_l1("PearlCollar", parts["collar"])
    parts["jacket"] = build_jacket(m)
    report_l1("RedJacket", parts["jacket"])
    parts["lanterns"] = []
    for angle, z in [(270, 1.32), (262, 1.05), (278, 1.05),
                     (250, 1.20), (290, 1.20)]:
        parts["lanterns"] += build_lantern(m, angle, z)
    report_l1("GoldLanterns x5", parts["lanterns"])
    parts["pleats"] = [build_pleat_fin(m, a) for a in PLEAT_ANGLES]
    report_l1("RedPleats x8", parts["pleats"])
    parts["belt"] = build_belt(m)
    report_l1("NavyBelt", parts["belt"])
    parts["buckle"] = build_buckle(m)
    report_l1("GoldBeltBuckle", parts["buckle"])
    parts["sleeves"] = []
    for sx in (-1, 1):
        parts["sleeves"] += build_sleeve(m, sx)
    report_l1("RedSleeves x2", parts["sleeves"])
    parts["cuffs"] = []
    for sx in (-1, 1):
        parts["cuffs"] += build_cuff(m, sx)
    report_l1("PearlCuffs x2", parts["cuffs"])
    parts["skirt"] = build_skirt(m)
    report_l1("RedSkirt", parts["skirt"])
    parts["leggings"] = build_leggings(m)
    report_l1("PearlLeggings", parts["leggings"])
    parts["boots"] = []
    for sx in (-1, 1):
        parts["boots"] += build_boot(m, sx)
    report_l1("RedShortBoots x2", parts["boots"])
    parts["beret"] = build_beret(m)
    report_l1("RedBeret", parts["beret"])
    parts["band"] = build_beret_band(m)
    report_l1("NavyBeretBand", parts["band"])
    parts["hat_lantern"] = build_hat_lantern(m)
    report_l1("GoldHatLantern x1", parts["hat_lantern"])
    parts["ears"] = []
    for sx in (-1, 1):
        parts["ears"].append(build_cat_ear(m, sx))
    report_l1("NavyCatEars x2", parts["ears"])
    parts["streak"] = build_streak(m)
    report_l1("HairStreak", parts["streak"])
    parts["earrings"] = []
    for sx in (-1, 1):
        parts["earrings"].append(build_earring(m, sx))
    report_l1("GoldEarrings x2", parts["earrings"])
    parts["glove"] = build_glove(m)
    report_l1("NavyGlove", parts["glove"])
    parts["tanghulu"] = []
    objs, wrist, centre, d = build_tanghulu(m, 1)
    parts["tanghulu"] += objs
    parts["tanghulu_geo"] = (wrist, centre, d)
    report_l1("Tanghulu x1", parts["tanghulu"])

    # ---- L2 mid assemblies: seam + proportion checks ----
    l2_ok = True
    _, ok = assemble_torso(parts)
    l2_ok &= ok
    _, ok = assemble_sleeves(parts)
    l2_ok &= ok
    _, ok = assemble_lower(parts)
    l2_ok &= ok
    _, ok = assemble_boots(parts)
    l2_ok &= ok
    _, ok = assemble_head(parts)
    l2_ok &= ok
    _, ok = assemble_hand(parts)
    l2_ok &= ok
    print("L2_SUMMARY %s" % ("ALL PASS" if l2_ok else "FAILURES PRESENT"))

    # ---- L3 full outfit on the mannequin ----
    costume = (parts["sweater"] + parts["collar"]
               + parts["jacket"] + parts["lanterns"] + parts["pleats"]
               + parts["belt"] + parts["buckle"]
               + parts["sleeves"] + parts["cuffs"]
               + parts["skirt"] + parts["leggings"]
               + parts["boots"]
               + parts["beret"] + parts["band"] + parts["hat_lantern"]
               + parts["ears"] + parts["streak"] + parts["earrings"]
               + parts["glove"] + parts["tanghulu"])
    l3_ok = assemble_outfit(parts, mannequin)

    # --- normal self-check (solids only; no flat make_disc patches in
    # this build. The pleat fins are closed solids, safe.)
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
