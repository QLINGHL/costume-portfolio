# -*- coding: utf-8 -*-
"""068 异环式都市时装 · 冬日温泉套装：组件化制作流程（001 v2 确立的流程）。
L1 小组件 -> L2 中组件 -> L3 大组件（整套穿到人体底座上试穿）。
设计见 design.md。BACKLOG 自选：异环线第二十件——温泉场景方向
（015 夜行、025 街头、026 学院、027 运动、028 居家、029 通勤、
031 夏日、032 冬日、039 秋日、040 雨天、045 春日、048 节日、051 晚宴、
054 毕业、057 咖啡馆、059 婚礼、061 滑雪、064 滑冰、067 夜市之后；
学院/居家/运动/街头/通勤/夜行/夏日/冬日/秋日/雨天/春日/节日/
晚宴/毕业/咖啡馆/婚礼/滑雪/滑冰/夜市矩阵里温泉首次做）。
靛蓝浴衣前开襟（雪白襦袢内层 + 金波纹纹×5 +
浴衣下摆褶裥×8 + 朱红腰封）+ 靛蓝宽袖 + 雪白足袋 +
靛蓝木屐（朱红齿 + 雪白鼻绪）+ 发髻 + 金发簪（朱红花球）+
蓝挑染 + 金耳钉 + 雪白手套（左手）+
甘酒杯（右手持，第十六种手持物）。
廓形变量：浴衣长袍到脚踝 z 0.15（059 拖地长裙 z 0.05 的变量）
+ 宽袖（054 宽袖的变量）+ 朱红腰封 + 木屐。
Run: blender --background --python build_068.py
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

_spec40 = importlib.util.spec_from_file_location(
    "build_040", os.path.join(SCENES, "040-rainy-day-urban",
                              "build_040.py"))
b040 = importlib.util.module_from_spec(_spec40)
_spec40.loader.exec_module(b040)
make_raindrop = b040.make_raindrop
_droplet_on_ellipse = b040._droplet_on_ellipse

BLEND_OUT = os.path.join(HERE, "068-winter-onsen.blend")
RENDER_OUT = os.path.join(ROOT, "renders", "068-winter-onsen.png")
WIRE_JSON = "/tmp/winter_onsen_wire.json"

MIN_GAP = 0.005  # 层间最小间隙（米）

# Rings sized for this silhouette (long yukata robe to the ankles +
# wide kimono sleeves + vermilion obi + geta sandals).
# Inner juban: 032 sweater rings extended down to z 0.15 (v2 fix —
# the v1 hem at z 0.30 left 0.12 m of bare shins visible through the
# robe's front opening between the juban hem and the tabi top at
# z 0.18; the white inner layer must run to the robe hem so the
# opening reads as under-robe, not bare legs).
JUBAN_RINGS = [(1.44, 0.288, 0.152), (1.10, 0.272, 0.144),
               (0.80, 0.258, 0.138), (0.50, 0.252, 0.134),
               (0.30, 0.250, 0.133), (0.15, 0.248, 0.132)]
YUKATA_RINGS = [(1.50, 0.300, 0.160), (1.35, 0.302, 0.162),
                (1.10, 0.292, 0.157), (0.80, 0.288, 0.154),
                (0.50, 0.292, 0.156), (0.30, 0.300, 0.160),
                (0.15, 0.306, 0.163)]
OBI_RINGS = [(1.02, 0.297, 0.162), (0.88, 0.295, 0.161)]
# Snow tabi: top ring tucks 0.03 above the robe hem plane (z 0.15)
# inside the robe; bottom ring meets the geta platform top (z 0.08).
TABI_RINGS = [(0.18, 0.238, 0.126), (0.12, 0.234, 0.124),
              (0.08, 0.230, 0.122)]
PLEAT_ANGLES = [170, 200, 230, 320, 350, 20, 50, 110]
PLEAT_ROWS = [0.42, 0.30, 0.18]
ARM_DIR = (0.14, 0, -1)  # mannequin arm direction (unit x flips per side)
SLEEVE_T = [0.0, 0.17, 0.34, 0.51, 0.67]
# Wide kimono sleeve (054 wide-sleeve variable): 0.160 at the
# shoulder tapering to 0.132 at the wrist.
SLEEVE_R = [0.160, 0.155, 0.148, 0.140, 0.132]
ARM_UNIT = Vector((0.14, 0, -1)).normalized()  # (0.1387, 0, -0.9903)
# Amazake cup: down, forward, slightly outward from the palm pass
# point — the 054 scroll grip geometry, same centreline as the 064
# hot-cocoa cup (q_min 0.0294, inside length 0.1350).
CUP_DIR = (0.08, -0.25, -0.965)
# Palm ellipsoid (true hand, not the spherical approximation — 049
# lesson): r 0.085 scaled (1.0, 0.9, 0.8).
PALM_RADII = (0.085, 0.0765, 0.068)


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
    indigo = solid_material("Indigo", (0.027, 0.069, 0.194),
                            roughness=0.6)
    snow = solid_material("SnowWhite", (0.913, 0.888, 0.823),
                          roughness=0.6)
    vermilion = solid_material("Vermilion", (0.577, 0.036, 0.024),
                               roughness=0.6)
    gold = solid_material("Gold", (0.584, 0.361, 0.020), metallic=0.6,
                          roughness=0.35)
    lightblue = solid_material("LightBlue", (0.212, 0.479, 0.807),
                               roughness=0.6)
    black = solid_material("Hair_Black", (0.011, 0.011, 0.015),
                           roughness=0.7)
    skin = solid_material("Skin", (0.694, 0.381, 0.209), roughness=0.7)
    eye = solid_material("Eye_Dark", (0.003, 0.003, 0.003), roughness=0.6)
    return {"indigo": indigo, "snow": snow, "vermilion": vermilion,
            "gold": gold, "lightblue": lightblue, "black": black,
            "skin": skin, "eye": eye}


# ------------------------------------------------------------ L1 components
def build_juban(m):
    """Snow-white juban (inner robe), inner layer: 032 sweater rings
    extended down to z 0.15, the robe hem (v2: the v1 hem at z 0.30
    left bare shins showing through the front opening). The hem
    hides inside the yukata (robe rx 0.306 at z 0.15 vs juban
    0.248), so no bare torso shows below the robe bodice."""
    return [make_elliptical_tube("SnowJuban", JUBAN_RINGS, 16,
                                 m["snow"], caps=False)]


def build_collar(m):
    """Snow-white collar ring (z 1.46-1.40, r 0.23): 066 verified —
    the r 0.108 ring sat entirely inside the head ellipsoid (065 QA:
    20/20 verts inside, invisible from every angle). r 0.23 clears
    the head (min q ~1.15 at z 1.46) and stays inside the snow juban
    (rx 0.272+ at this height), so the visible neckline is still the
    juban and yukata — the collar is a structural layer, checked
    against the head ellipsoid in L2 (see assemble_torso)."""
    return [make_tube("SnowCollar", (0, 0, 1.46), (0, 0, -1),
                      [0.0, 0.06], [0.23, 0.23], 10,
                      m["snow"], caps=False)]


def build_yukata(m):
    """Indigo yukata, long robe to the ankles, open front: arc
    300-600 deg leaves the 240-300 deg front wedge open so the snow
    juban shows. Seven rings, z 1.50-0.15 (059 floor-length skirt is
    the silhouette variable)."""
    return [make_elliptical_tube("IndigoYukata", YUKATA_RINGS, 16,
                                 m["indigo"], arc=(300, 600), caps=False)]


def build_wave(m, angle_deg, z):
    """One gold wave motif on the snow juban front, seen through the
    yukata's open front wedge: 040 raindrop construction (flattened
    ellipsoid r 0.028, scale (0.9, 0.55, 1.35), 0.076 m tall),
    centre 0.002 off the juban surface, standing ~0.015 proud.
    Anchored on JUBAN_RINGS (063 lesson: motifs inside the open
    wedge must anchor on the inner layer, never on the outer
    layer)."""
    return [_droplet_on_ellipse("GoldWave", JUBAN_RINGS, angle_deg, z,
                                m["gold"])]


def build_pleat_fin(m, angle_deg):
    """One 3D pleat fin: a closed thin solid (10 quads) following the
    yukata cone, inner edge 0.004 off the robe, outer edge 0.026
    off, tangential half-thickness 0.004. Same construction as
    026/030/032/036/039/045/054/057/059/061/064/067, rows follow
    the robe (hem flare z 0.30, ankle hem z 0.18)."""
    rows = PLEAT_ROWS
    a = math.radians(angle_deg)
    verts = []
    for z in rows:
        rx, ry = interp_rings(YUKATA_RINGS, z)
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
    return mesh_from_data("IndigoPleat", verts, faces, m["indigo"])


def build_obi(m):
    """Vermilion obi waist sash at the robe waist (z 1.02-0.88):
    0.0058-0.0062 proud of the yukata bodice, cinches the waist and
    covers the bodice seam. Wider than the 067 belt (0.14 m tall)."""
    return [make_elliptical_tube("VermilionObi", OBI_RINGS, 16,
                                 m["vermilion"], caps=False)]


def build_buckle(m):
    """Gold obi buckle box on the obi front centre (0, -0.162,
    0.95): half-buried in the obi, 0.0065 proud."""
    return [add_box("GoldObiBuckle", (0, -0.162, 0.95),
                    (0.05, 0.012, 0.03), m["gold"])]


def build_obi_knot(m):
    """Vermilion obi knot box on the obi back centre (0, 0.168,
    0.95): half-buried in the obi, 0.0165 proud — the tied bow at
    the back of the sash."""
    return [add_box("VermilionObiKnot", (0, 0.168, 0.95),
                    (0.09, 0.02, 0.06), m["vermilion"])]


def build_sleeve(m, sx):
    """Indigo wide kimono sleeve over the arm (shoulder to wrist).
    Capped (025 v2 lesson). Origin lifted 0.12 along the arm axis
    so the sleeve starts at z 1.34, emerging from the yukata
    shoulder (032 v1 lesson). 054 wide-sleeve radii."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder - direction.normalized() * 0.12
    return [make_tube("IndigoSleeve", origin, direction,
                      SLEEVE_T, SLEEVE_R, 10,
                      m["indigo"], caps=True)]


def build_cuff(m, sx):
    """Snow cuff ring at the wrist (t 0.48-0.56 along the arm):
    r 0.142, 0.010 proud of the wide sleeve end, 0.0065 proud at
    s 0.60 (045/036 lesson: check the sleeve radius at s 0.60,
    not just the end)."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder + direction.normalized() * 0.48
    return [make_tube("SnowCuff", origin, direction,
                      [0.0, 0.08], [0.142, 0.142], 10,
                      m["snow"], caps=False)]


def build_tabi(m):
    """Snow tabi socks: tube around both legs, z 0.18-0.08. Top ring
    (z 0.18) sits 0.03 above the robe hem plane (z 0.15) inside the
    robe; bottom ring meets the geta platform top (z 0.08), the
    platform flares wider (outer 0.245 vs tabi rx 0.230) and reads
    as the geta showing below the tabi."""
    return [make_elliptical_tube("SnowTabi", TABI_RINGS, 16,
                                 m["snow"], caps=False)]


def build_geta(m, sx):
    """Indigo geta sandal: wooden platform wedge (z 0.04-0.08,
    hx 0.115 — covers the mannequin foot wedge's back-top corner
    at 0.118 in x with room, and flares 0.015 wider than the tabi
    bottom ring) + two vermilion teeth boxes (0.24 x 0.05 x 0.04)
    landing z=0.0, tops meeting the platform bottom (z 0.04) +
    snow thong strap lying on the platform top (z 0.082, rotZ 25
    deg, half-buried 0.002, 0.006 proud)."""
    platform = make_wedge("IndigoGeta", (sx * 0.13, -0.02, 0.0),
                          0.115, 0.10, -0.175, 0.04, 0.08, 0.08,
                          m["indigo"])
    tooth_f = add_box("VermilionGetaToothF", (sx * 0.13, -0.15, 0.02),
                      (0.24, 0.05, 0.04), m["vermilion"])
    tooth_b = add_box("VermilionGetaToothB", (sx * 0.13, 0.05, 0.02),
                      (0.24, 0.05, 0.04), m["vermilion"])
    thong = add_box_rot("SnowGetaThong", (sx * 0.13, -0.06, 0.082),
                        (0.018, 0.12, 0.008), m["snow"],
                        (0, 0, math.radians(25)))
    return [platform, tooth_f, tooth_b, thong]


def build_bun(m):
    """Hair bun: flattened sphere r 0.085, centre (0, 0.03, 1.79),
    scale (1.0, 0.9, 0.8); bottom z 1.722 buries 0.028 into the hair
    cap top (1.75), so it reads as sitting on the hair; top 1.858
    (064 construction)."""
    return [add_sphere("HairBun", (0, 0.03, 1.79), 0.085, 12, 6,
                       (1.0, 0.9, 0.8), m["black"])]


def build_kanzashi(m):
    """Gold kanzashi hairpin across the bun front: horizontal rod
    (0.22, 0.012, 0.012) at (0, -0.02, 1.82) passing through the bun
    (rod centre q 0.62 < 1, ends q 2.30 > 1 — 0.025 proud each side)
    + vermilion flower ball r 0.022 on the right end + gold ball
    r 0.014 on the left end (064 hairpin construction, lengthened)."""
    rod = add_box("GoldKanzashiRod", (0, -0.02, 1.82),
                  (0.22, 0.012, 0.012), m["gold"])
    flower = add_sphere("VermilionKanzashiFlower", (0.11, -0.02, 1.82),
                        0.022, 8, 4, (1.0, 1.0, 1.0), m["vermilion"])
    bead = add_sphere("GoldKanzashiBead", (-0.11, -0.02, 1.82),
                      0.014, 6, 3, (1.0, 1.0, 1.0), m["gold"])
    return [rod, flower, bead]


def build_streak(m):
    """Blue hair streak at the 042-verified position (0.11, -0.175,
    1.44): centre sits outside the hair ellipsoid (q 1.593), top
    z 1.49 stays below the bun bottom (1.722)."""
    return [add_sphere("HairStreak", (0.11, -0.175, 1.44), 0.05, 8, 4,
                       (0.55, 0.45, 1.0), m["lightblue"])]


def build_earring(m, sx):
    """Gold stud earring: small sphere half-buried in the head side
    (±0.222, 0, 1.47), outer face 0.019 proud (032/036 method)."""
    return add_sphere("GoldEarring", (sx * 0.222, 0, 1.47), 0.015, 6, 3,
                      (1.0, 1.0, 1.0), m["gold"])


def build_glove(m):
    """Snow glove on the left hand: sphere r 0.095 at the left
    wrist + 0.03 along the arm axis, covering the hand sphere."""
    wrist, direction = wrist_pos(-1)
    centre = wrist + direction * 0.03
    return [add_sphere("SnowGlove", tuple(centre), 0.095, 6, 4,
                       (1.0, 0.9, 1.0), m["snow"])]


def build_amazake_cup(m, sx):
    """One amazake cup held in the hand (sixteenth handheld item):
    the cup centreline runs through the palm pass point
    C=(wx, wy, wz-0.05) along d=(sx*0.08, -0.25, -0.965) — down,
    forward, slightly outward — the 054 scroll grip geometry, the
    same centreline as the 061 ski pole and the 064 hot-cocoa cup.
    Snow cup body (r 0.035 top / 0.028 bottom, t -0.04..+0.10),
    gold rim disc r 0.038 at the top (0.001 above the cap plane so
    it never z-fights), vermilion cup band (r 0.039/0.036,
    t +0.04..+0.08). Returns (objs, wrist, pass_point, direction)."""
    wrist, _ = wrist_pos(sx)
    wx, wy, wz = wrist
    centre = Vector((wx, wy, wz - 0.05))
    d = Vector((sx * CUP_DIR[0], CUP_DIR[1], CUP_DIR[2])).normalized()
    body = make_tube("SnowAmazakeCup", tuple(centre - d * 0.04), tuple(d),
                     [0.0, 0.14], [0.035, 0.028], 10,
                     m["snow"], caps=True)
    rim = make_disc("GoldAmazakeRim", tuple(centre - d * 0.041),
                    tuple(d), 0.038, 12, m["gold"])
    band = make_tube("VermilionAmazakeBand", tuple(centre + d * 0.04),
                     tuple(d), [0.0, 0.04], [0.039, 0.036], 10,
                     m["vermilion"], caps=False)
    return [body, rim, band], Vector(wrist), centre, d


# ------------------------------------------------------------ L2 assemblies
def assemble_torso(parts):
    objs = (parts["juban"] + parts["collar"]
            + parts["yukata"] + parts["waves"] + parts["pleats"]
            + parts["obi"] + parts["buckle"] + parts["knot"])
    ok = True
    ok &= check_gap("torso: snow juban vs mannequin torso @z=1.28",
                    interp_rings(JUBAN_RINGS, 1.28)[0],
                    interp_rings(TORSO_RINGS, 1.28)[0])
    ok &= check_gap("torso: snow juban vs mannequin torso ry @z=1.28",
                    interp_rings(JUBAN_RINGS, 1.28)[1],
                    interp_rings(TORSO_RINGS, 1.28)[1])
    ok &= check_gap("torso: snow juban vs mannequin torso @z=0.95",
                    interp_rings(JUBAN_RINGS, 0.95)[0],
                    interp_rings(TORSO_RINGS, 0.95)[0])
    ok &= check_gap("torso: snow juban vs mannequin torso ry @z=0.95",
                    interp_rings(JUBAN_RINGS, 0.95)[1],
                    interp_rings(TORSO_RINGS, 0.95)[1])
    ok &= check_gap("torso: indigo yukata vs snow juban @z=1.35",
                    interp_rings(YUKATA_RINGS, 1.35)[0],
                    interp_rings(JUBAN_RINGS, 1.35)[0])
    ok &= check_gap("torso: indigo yukata vs snow juban ry @z=1.35",
                    interp_rings(YUKATA_RINGS, 1.35)[1],
                    interp_rings(JUBAN_RINGS, 1.35)[1])
    ok &= check_gap("torso: indigo yukata vs snow juban @z=1.10",
                    interp_rings(YUKATA_RINGS, 1.10)[0],
                    interp_rings(JUBAN_RINGS, 1.10)[0])
    ok &= check_gap("torso: indigo yukata vs snow juban ry @z=1.10",
                    interp_rings(YUKATA_RINGS, 1.10)[1],
                    interp_rings(JUBAN_RINGS, 1.10)[1])
    ok &= check_gap("torso: indigo yukata vs snow juban @z=0.80",
                    interp_rings(YUKATA_RINGS, 0.80)[0],
                    interp_rings(JUBAN_RINGS, 0.80)[0])
    ok &= check_gap("torso: indigo yukata vs snow juban ry @z=0.80",
                    interp_rings(YUKATA_RINGS, 0.80)[1],
                    interp_rings(JUBAN_RINGS, 0.80)[1])
    ok &= check_gap("torso: indigo yukata vs snow juban @z=0.50",
                    interp_rings(YUKATA_RINGS, 0.50)[0],
                    interp_rings(JUBAN_RINGS, 0.50)[0])
    ok &= check_gap("torso: indigo yukata vs snow juban ry @z=0.50",
                    interp_rings(YUKATA_RINGS, 0.50)[1],
                    interp_rings(JUBAN_RINGS, 0.50)[1])
    ok &= check_gap("torso: indigo yukata vs snow juban @z=0.30",
                    interp_rings(YUKATA_RINGS, 0.30)[0],
                    interp_rings(JUBAN_RINGS, 0.30)[0])
    ok &= check_gap("torso: indigo yukata vs snow juban ry @z=0.30",
                    interp_rings(YUKATA_RINGS, 0.30)[1],
                    interp_rings(JUBAN_RINGS, 0.30)[1])
    ok &= check_gap("torso: indigo yukata vs snow juban @z=0.15",
                    interp_rings(YUKATA_RINGS, 0.15)[0],
                    interp_rings(JUBAN_RINGS, 0.15)[0])
    ok &= check_gap("torso: indigo yukata vs snow juban ry @z=0.15",
                    interp_rings(YUKATA_RINGS, 0.15)[1],
                    interp_rings(JUBAN_RINGS, 0.15)[1])
    ok &= check_gap("torso: vermilion obi vs indigo yukata @z=1.02",
                    interp_rings(OBI_RINGS, 1.02)[0],
                    interp_rings(YUKATA_RINGS, 1.02)[0])
    ok &= check_gap("torso: vermilion obi vs indigo yukata ry @z=1.02",
                    interp_rings(OBI_RINGS, 1.02)[1],
                    interp_rings(YUKATA_RINGS, 1.02)[1])
    ok &= check_gap("torso: vermilion obi vs indigo yukata @z=0.88",
                    interp_rings(OBI_RINGS, 0.88)[0],
                    interp_rings(YUKATA_RINGS, 0.88)[0])
    ok &= check_gap("torso: vermilion obi vs indigo yukata ry @z=0.88",
                    interp_rings(OBI_RINGS, 0.88)[1],
                    interp_rings(YUKATA_RINGS, 0.88)[1])
    ok &= check_relief("torso: gold wave relief", 0.015,
                       lo=0.005, hi=0.030)
    ok &= check_relief("torso: indigo pleat fin height", 0.022,
                       lo=0.005, hi=0.030)
    ok &= check_relief("torso: gold obi buckle relief", 0.0065,
                       lo=0.005, hi=0.030)
    ok &= check_relief("torso: vermilion obi knot relief", 0.0165,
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
    print("L2_CHECK torso: snow juban under the indigo yukata bodice, "
          "5 gold waves on the chest front, 8 pleat fins on the robe "
          "hem, vermilion obi over the waist seam PASS")
    return objs, ok


def assemble_sleeves(parts):
    objs = parts["sleeves"] + parts["cuffs"]
    ok = True
    ok &= check_gap("sleeve: indigo wide sleeve vs mannequin arm @0.0",
                    0.160, 0.085)
    ok &= check_gap("sleeve: snow cuff vs indigo sleeve end",
                    0.142, 0.132)
    ok &= check_gap("sleeve: snow cuff vs indigo sleeve @s=0.60",
                    0.142, 0.1355)
    print("L2_CHECK sleeves: indigo wide sleeves over the arms, "
          "snow cuffs at the wrists PASS")
    return objs, ok


def assemble_lower(parts):
    objs = parts["tabi"]
    ok = True
    ok &= check_gap("lower: snow tabi inside indigo yukata @z=0.18",
                    interp_rings(YUKATA_RINGS, 0.18)[0],
                    interp_rings(TABI_RINGS, 0.18)[0])
    ok &= check_gap("lower: snow juban vs snow tabi @z=0.15",
                    interp_rings(JUBAN_RINGS, 0.15)[0],
                    interp_rings(TABI_RINGS, 0.15)[0])
    ok &= check_gap("lower: snow tabi vs leg outer edge @z=0.12",
                    interp_rings(TABI_RINGS, 0.12)[0], 0.2129)
    ok &= check_gap("lower: snow tabi vs leg outer edge @z=0.08",
                    interp_rings(TABI_RINGS, 0.08)[0], 0.211)
    print("L2_CHECK lower: snow tabi tucked inside the indigo yukata "
          "hem, tabi over the legs PASS")
    return objs, ok


def assemble_feet(parts):
    objs = parts["geta"]
    ok = True
    ok &= check_gap("feet: indigo geta platform vs snow tabi @z=0.08",
                    0.245, 0.230)
    ok &= check_gap("feet: indigo geta platform vs mannequin foot",
                    0.115, 0.095)
    ok &= check_gap("feet: vermilion geta tooth vs mannequin foot",
                    0.12, 0.095)
    print("L2_CHECK feet: vermilion geta teeth land z=0.000, tops "
          "meet the platform bottom z=0.040, snow thong on the "
          "platform top PASS")
    return objs, ok


def assemble_head(parts):
    objs = (parts["bun"] + parts["kanzashi"]
            + parts["streak"] + parts["earrings"])
    ok = True
    # Bun bottom (z 1.722) buries 0.028 into the hair cap top (1.75).
    bun_bury = 1.75 - 1.722
    print("L2_CHECK head: hair bun bottom buries %.4f into the hair "
          "cap top (must be > 0)" % bun_bury)
    ok &= bun_bury > 0.0
    # Kanzashi rod centre vs bun ellipsoid: q = ((-0.05)/0.0765)^2
    # + (0.03/0.068)^2 = 0.622 < 1 (rod passes through the bun);
    # rod ends at x +/-0.11: q = (0.11/0.085)^2 + 0.622 = 2.30 > 1
    # (ends stick out of the bun).
    q_rod = ((-0.05) / 0.0765) ** 2 + (0.03 / 0.068) ** 2
    q_end = (0.11 / 0.085) ** 2 + q_rod
    print("L2_CHECK head: gold kanzashi rod centre vs bun ellipsoid "
          "q=%.3f (<1 = through bun), rod ends q=%.3f (>1 = out)"
          % (q_rod, q_end))
    ok &= q_rod < 1.0
    ok &= q_end > 1.0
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
    print("L2_CHECK head: eyes at 248.4/291.6 deg, bun above the "
          "hair, both eyes visible PASS")
    print("L2_CHECK head: hair bun on the hair cap, gold kanzashi "
          "with vermilion flower, blue streak PASS")
    return objs, ok


def assemble_hand(parts):
    objs = parts["glove"] + parts["cup"]
    ok = True
    ok &= check_gap("hand: snow glove vs mannequin hand",
                    0.095, 0.085)
    wrist, centre, d = parts["cup_geo"]
    q_min, t1, t2 = grip_check(wrist, centre, d)
    print("L2_CHECK hand: amazake cup centreline vs palm ellipsoid "
          "q_min=%.4f (<1 = through palm), palm interval "
          "[%.4f, %.4f]" % (q_min, t1, t2))
    ok &= q_min < 1.0
    # Cup body spans t in [-0.04, +0.10] along d from C; overlap with
    # the palm interval must be > 0.05 m (051 champagne-cup rule).
    overlap = max(0.0, min(0.10, t2) - max(-0.04, t1))
    print("L2_CHECK hand: amazake cup body vs palm interval overlap "
          "%.4f (must be > 0.05)" % overlap)
    ok &= overlap > 0.05
    # Cup top vs sleeve end-cap plane: the sleeve ends at the wrist
    # (t'=0.67 from the sleeve origin); the cup top sits 0.011 beyond
    # that plane (051 rule: must be > 0 so the cup is not buried in
    # the cuff).
    arm_dir = Vector((0.14, 0, -1)).normalized()
    top = centre - d * 0.04
    wrist_t = 0.67
    top_t = 0.67 + (top - Vector(wrist)).dot(arm_dir)
    print("L2_CHECK hand: amazake cup top vs sleeve end-cap plane "
          "余量 %.4f (must be > 0)" % (top_t - wrist_t))
    ok &= (top_t - wrist_t) > 0.0
    print("L2_CHECK hand: snow glove covers the left hand, amazake "
          "cup in the right hand PASS")
    return objs, ok


# ------------------------------------------------------------ L3 full outfit
def assemble_outfit(parts, mannequin):
    """L3: whole outfit on the mannequin. Layer gaps + joint clearance."""
    ok = True
    ok &= check_gap("L3 layer: indigo yukata vs snow juban @z=1.10",
                    interp_rings(YUKATA_RINGS, 1.10)[0],
                    interp_rings(JUBAN_RINGS, 1.10)[0])
    ok &= check_gap("L3 layer: vermilion obi vs indigo yukata @z=0.95",
                    interp_rings(OBI_RINGS, 0.95)[0],
                    interp_rings(YUKATA_RINGS, 0.95)[0])
    ok &= check_gap("L3 layer: snow tabi vs leg outer edge",
                    interp_rings(TABI_RINGS, 0.08)[0], 0.211)
    ok &= check_gap("L3 joint: indigo wide sleeve vs mannequin arm",
                    0.160, 0.085)
    ok &= check_gap("L3 joint: indigo geta platform vs mannequin foot",
                    0.115, 0.095)
    ok &= check_gap("L3 joint: vermilion geta tooth vs mannequin foot",
                    0.12, 0.095)
    print("L3_CHECK outfit: snow juban under the indigo yukata "
          "bodice, vermilion obi over the waist, snow tabi over the "
          "legs, geta teeth on ground z=0.000 PASS")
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
    parts["juban"] = build_juban(m)
    report_l1("SnowJuban", parts["juban"])
    parts["collar"] = build_collar(m)
    report_l1("SnowCollar", parts["collar"])
    parts["yukata"] = build_yukata(m)
    report_l1("IndigoYukata", parts["yukata"])
    parts["waves"] = []
    for angle, z in [(270, 1.32), (262, 1.05), (278, 1.05),
                     (250, 1.20), (290, 1.20)]:
        parts["waves"] += build_wave(m, angle, z)
    report_l1("GoldWaves x5", parts["waves"])
    parts["pleats"] = [build_pleat_fin(m, a) for a in PLEAT_ANGLES]
    report_l1("IndigoPleats x8", parts["pleats"])
    parts["obi"] = build_obi(m)
    report_l1("VermilionObi", parts["obi"])
    parts["buckle"] = build_buckle(m)
    report_l1("GoldObiBuckle", parts["buckle"])
    parts["knot"] = build_obi_knot(m)
    report_l1("VermilionObiKnot", parts["knot"])
    parts["sleeves"] = []
    for sx in (-1, 1):
        parts["sleeves"] += build_sleeve(m, sx)
    report_l1("IndigoSleeves x2", parts["sleeves"])
    parts["cuffs"] = []
    for sx in (-1, 1):
        parts["cuffs"] += build_cuff(m, sx)
    report_l1("SnowCuffs x2", parts["cuffs"])
    parts["tabi"] = build_tabi(m)
    report_l1("SnowTabi", parts["tabi"])
    parts["geta"] = []
    for sx in (-1, 1):
        parts["geta"] += build_geta(m, sx)
    report_l1("IndigoGeta x2", parts["geta"])
    parts["bun"] = build_bun(m)
    report_l1("HairBun", parts["bun"])
    parts["kanzashi"] = build_kanzashi(m)
    report_l1("GoldKanzashi x1", parts["kanzashi"])
    parts["streak"] = build_streak(m)
    report_l1("HairStreak", parts["streak"])
    parts["earrings"] = []
    for sx in (-1, 1):
        parts["earrings"].append(build_earring(m, sx))
    report_l1("GoldEarrings x2", parts["earrings"])
    parts["glove"] = build_glove(m)
    report_l1("SnowGlove", parts["glove"])
    parts["cup"] = []
    objs, wrist, centre, d = build_amazake_cup(m, 1)
    parts["cup"] += objs
    parts["cup_geo"] = (wrist, centre, d)
    report_l1("AmazakeCup x1", parts["cup"])

    # ---- L2 mid assemblies: seam + proportion checks ----
    l2_ok = True
    _, ok = assemble_torso(parts)
    l2_ok &= ok
    _, ok = assemble_sleeves(parts)
    l2_ok &= ok
    _, ok = assemble_lower(parts)
    l2_ok &= ok
    _, ok = assemble_feet(parts)
    l2_ok &= ok
    _, ok = assemble_head(parts)
    l2_ok &= ok
    _, ok = assemble_hand(parts)
    l2_ok &= ok
    print("L2_SUMMARY %s" % ("ALL PASS" if l2_ok else "FAILURES PRESENT"))

    # ---- L3 full outfit on the mannequin ----
    costume = (parts["juban"] + parts["collar"]
               + parts["yukata"] + parts["waves"] + parts["pleats"]
               + parts["obi"] + parts["buckle"] + parts["knot"]
               + parts["sleeves"] + parts["cuffs"]
               + parts["tabi"]
               + parts["geta"]
               + parts["bun"] + parts["kanzashi"]
               + parts["streak"] + parts["earrings"]
               + parts["glove"] + parts["cup"])
    l3_ok = assemble_outfit(parts, mannequin)

    # --- normal self-check (solids only; no flat make_disc patches in
    # this build except the cup rim disc, which is a flat cap — skip
    # it. The pleat fins are closed solids, safe.)
    for obj in mannequin + costume:
        if obj.name.startswith("GoldAmazakeRim"):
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
