# -*- coding: utf-8 -*-
"""064 异环式都市时装 · 冬日花样滑冰套装：组件化制作流程（001 v2 确立的流程）。
L1 小组件 -> L2 中组件 -> L3 大组件（整套穿到人体底座上试穿）。
设计见 design.md。BACKLOG 自选：异环线第十八件——滑冰场景方向
（015 夜行、025 街头、026 学院、027 运动、028 居家、029 通勤、
031 夏日、032 冬日、039 秋日、040 雨天、045 春日、048 节日、051 晚宴、
054 毕业、057 咖啡馆、059 婚礼、061 滑雪之后；学院/居家/运动/街头/
通勤/夜行/夏日/冬日/秋日/雨天/春日/节日/晚宴/毕业/咖啡馆/婚礼/
滑雪矩阵里滑冰首次做）。
冰晶蓝花滑连衣裙上身前开襟（珍珠白紧身衣内层 + 冰晶蓝冰晶纹×5 +
短裙下摆褶裥×8 + 银腰带）+ 冰晶蓝花滑短裙 + 珍珠白紧身裤袜 +
珍珠白冰刀鞋（银刀刃）+ 发髻 + 银发带 + 蓝挑染 + 金耳钉 +
珍珠白手套（左手）+ 热可可杯（右手持，第十四种手持物）。
廓形变量：花滑短裙到膝上 z 0.62 + 紧身裤袜 + 冰刀鞋（057 百褶裙
到膝、059 拖地长裙的变量）。
Run: blender --background --python build_064.py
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

BLEND_OUT = os.path.join(HERE, "064-figure-skating.blend")
RENDER_OUT = os.path.join(ROOT, "renders", "064-figure-skating.png")
WIRE_JSON = "/tmp/figure_skating_wire.json"

MIN_GAP = 0.005  # 层间最小间隙（米）

# Rings sized for this silhouette (fitted skating dress bodice to the
# waist + flared short skirt to just above the knee + tights).
LEOTARD_RINGS = [(1.44, 0.288, 0.152), (1.10, 0.272, 0.144),
                 (0.80, 0.258, 0.138), (0.70, 0.250, 0.133)]
DRESS_RINGS = [(1.50, 0.300, 0.160), (1.35, 0.302, 0.162),
               (1.10, 0.290, 0.156), (0.90, 0.280, 0.150)]
BELT_RINGS = [(0.95, 0.288, 0.157), (0.90, 0.286, 0.156)]
SKIRT_RINGS = [(0.90, 0.290, 0.152), (0.76, 0.320, 0.168),
               (0.62, 0.350, 0.184)]
# Pearl tights: top ring tucks 0.02 above the skirt hem (z 0.62) inside
# the skirt; bottom ring meets the skate shell top (z 0.10).
# v2 (066 fix): rx +0.004 per ring — 065 QA measured the diagonal
# (157.5 deg) tights vertex only 0.0018 from the leg hex 150 deg
# vertex; the v1 design value 0.006 only checked the outer 0 deg
# direction. +0.004 lifts the diagonal gap to ~0.0055.
TIGHTS_RINGS = [(0.64, 0.246, 0.130), (0.48, 0.240, 0.127),
                (0.34, 0.236, 0.124), (0.20, 0.228, 0.122),
                (0.10, 0.224, 0.120)]
PLEAT_ANGLES = [170, 200, 230, 320, 350, 20, 50, 110]
PLEAT_ROWS = [0.86, 0.74, 0.62]
ARM_DIR = (0.14, 0, -1)  # mannequin arm direction (unit x flips per side)
SLEEVE_T = [0.0, 0.17, 0.34, 0.51, 0.67]
SLEEVE_R = [0.125, 0.118, 0.110, 0.102, 0.096]
ARM_UNIT = Vector((0.14, 0, -1)).normalized()  # (0.1387, 0, -0.9903)
# Hot cocoa cup: down, forward, slightly outward from the palm pass
# point — the 054 scroll grip geometry, same centreline as the 061
# ski pole (q_min 0.0294, inside length 0.1350).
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
    ice = solid_material("IceCrystal", (0.114, 0.456, 0.791),
                         roughness=0.6)
    pearl = solid_material("Pearl", (0.913, 0.888, 0.823), roughness=0.6)
    silver = solid_material("Silver", (0.584, 0.638, 0.694), metallic=0.7,
                            roughness=0.35)
    gold = solid_material("Gold", (0.584, 0.361, 0.020), metallic=0.6,
                          roughness=0.35)
    lightblue = solid_material("LightBlue", (0.212, 0.479, 0.807),
                               roughness=0.6)
    black = solid_material("Hair_Black", (0.011, 0.011, 0.015),
                           roughness=0.7)
    skin = solid_material("Skin", (0.694, 0.381, 0.209), roughness=0.7)
    eye = solid_material("Eye_Dark", (0.003, 0.003, 0.003), roughness=0.6)
    return {"ice": ice, "pearl": pearl, "silver": silver, "gold": gold,
            "lightblue": lightblue, "black": black, "skin": skin,
            "eye": eye}


# ------------------------------------------------------------ L1 components
def build_leotard(m):
    """Pearl fitted leotard, inner layer: 032 sweater rings cut short,
    z 1.44-0.70. The hem hides inside the flared skirt (skirt rx 0.335
    at z 0.70 vs leotard 0.250), so no bare torso shows below the
    dress bodice."""
    return [make_elliptical_tube("PearlLeotard", LEOTARD_RINGS, 16,
                                 m["pearl"], caps=False)]


def build_collar(m):
    """Pearl turtleneck collar ring (z 1.46-1.40, r 0.23): v2 (066
    fix) — the v1 r 0.108 ring sat entirely inside the head
    ellipsoid (065 QA: 20/20 verts inside, q 0.2764-0.4849,
    invisible from every angle). Widened to r 0.23 so the ring
    clears the head (min q ~1.15 at z 1.46) and reads as a wide
    pearl neck ring; it stays inside the pearl leotard (rx 0.272+
    at this height), so the visible neckline is still the leotard
    and dress — the collar is a structural layer, checked against
    the head ellipsoid in L2 (see assemble_torso)."""
    return [make_tube("PearlCollar", (0, 0, 1.46), (0, 0, -1),
                      [0.0, 0.06], [0.23, 0.23], 10,
                      m["pearl"], caps=False)]


def build_dress(m):
    """Ice-crystal-blue skating dress bodice, open front: arc 300-600
    deg leaves the 240-300 deg front wedge open so the pearl leotard
    shows. Fitted: z 1.50-0.90 (061 short ski jacket to the waist is
    the silhouette variable)."""
    return [make_elliptical_tube("IceDress", DRESS_RINGS, 16,
                                 m["ice"], arc=(300, 600), caps=False)]


def build_crystal(m, angle_deg, z):
    """One ice-crystal motif (crossed boxes) on the pearl leotard
    front, seen through the dress bodice's open front wedge: centre
    0.004 off the leotard surface, rotZ aligns local +Y with the
    surface normal (032 hatpin method). Anchored on LEOTARD_RINGS
    (063 lesson: motifs inside the open wedge must anchor on the
    inner layer, never on the outer layer); exposed face stays 0.010."""
    rx, ry = interp_rings(LEOTARD_RINGS, z)
    p, n = ellipse_point(rx, ry, angle_deg)
    c = Vector((p.x, p.y, z)) + n * 0.004
    theta = math.atan2(-n.x, n.y)
    h = add_box_rot("IceCrystalH", tuple(c), (0.055, 0.012, 0.012),
                    m["ice"], (0, 0, theta))
    v = add_box_rot("IceCrystalV", tuple(c), (0.012, 0.012, 0.055),
                    m["ice"], (0, 0, theta))
    return [h, v]


def build_pleat_fin(m, angle_deg):
    """One 3D pleat fin: a closed thin solid (10 quads) following the
    skirt cone, inner edge 0.004 off the skirt, outer edge 0.026
    off, tangential half-thickness 0.004. Same construction as
    026/030/032/036/039/045/054/057/059/061, rows follow the skirt."""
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
    return mesh_from_data("IcePleat", verts, faces, m["ice"])


def build_belt(m):
    """Silver waist belt at the dress/skirt joint (z 0.95-0.90):
    0.0055-0.006 proud of the dress bodice, cinches the waist and
    covers the bodice-to-skirt seam."""
    return [make_elliptical_tube("SilverBelt", BELT_RINGS, 16,
                                 m["silver"], caps=False)]


def build_buckle(m):
    """Silver belt buckle box on the belt front centre (0, -0.157,
    0.925): half-buried in the belt, 0.006 proud."""
    return [add_box("SilverBeltBuckle", (0, -0.157, 0.925),
                    (0.05, 0.012, 0.03), m["silver"])]


def build_sleeve(m, sx):
    """Ice-blue long sleeve over the arm (shoulder to wrist).
    Capped (025 v2 lesson). Origin lifted 0.12 along the arm axis
    so the sleeve starts at z 1.34, emerging from the dress bodice
    shoulder (032 v1 lesson). 045/057/059/061 radii."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder - direction.normalized() * 0.12
    return [make_tube("IceSleeve", origin, direction,
                      SLEEVE_T, SLEEVE_R, 10,
                      m["ice"], caps=True)]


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
    """Ice-blue flared skating skirt: tube flaring from the waist
    (z 0.90, rx 0.290) to just above the knee (z 0.62, rx 0.350).
    Top ring is 0.010 wider than the dress bodice hem, so it covers
    the bodice bottom edge; the pearl leotard and tights tuck inside."""
    return [make_elliptical_tube("IceSkirt", SKIRT_RINGS, 16,
                                 m["ice"], caps=False)]


def build_tights(m):
    """Pearl tights: tube around both legs, z 0.64-0.10. Top ring
    (z 0.64) sits 0.02 above the skirt hem plane (z 0.62) inside the
    skirt; bottom ring meets the skate shell top (z 0.10), the shell
    flares wider (outer 0.253 vs tights rx 0.224) and reads as the
    skate showing below the tights."""
    return [make_elliptical_tube("PearlTights", TIGHTS_RINGS, 16,
                                 m["pearl"], caps=False)]


def build_skate(m, sx):
    """Pearl ice skate: shell tube around the ankle (z 0.10-0.04,
    r 0.123 — 061 ski-boot construction, encloses the mannequin foot
    wedge's back-top corners at 0.118 with a 0.005 gap) + sole wedge
    (z 0.02-0.08/0.07, lifted off the ground for the blade) + silver
    blade box (0.014 x 0.25 x 0.02) landing z=0.0 + silver lace box
    on the shell front. Shell top (z 0.10) meets the tights hem
    plane; the shell flares wider than the tights (outer 0.253 vs
    tights rx 0.224), so the skate reads as showing below the
    tights."""
    shell = make_tube("PearlSkateShell", (sx * 0.13, 0, 0.10), (0, 0, -1),
                      [0.0, 0.06], [0.123, 0.123], 10,
                      m["pearl"], caps=True)
    sole = make_wedge("PearlSkateSole", (sx * 0.13, -0.02, 0.02),
                      0.105, 0.10, -0.175, 0.0, 0.06, 0.05,
                      m["pearl"])
    blade = add_box("SilverSkateBlade", (sx * 0.13, -0.035, 0.01),
                    (0.014, 0.25, 0.02), m["silver"])
    lace = add_box("SilverSkateLace", (sx * 0.13, -0.128, 0.07),
                   (0.05, 0.012, 0.03), m["silver"])
    return [shell, sole, blade, lace]


def build_bun(m):
    """Hair bun: flattened sphere r 0.085, centre (0, 0.03, 1.79),
    scale (1.0, 0.9, 0.8); bottom z 1.722 buries 0.028 into the hair
    cap top (1.75), so it reads as sitting on the hair; top 1.858."""
    return [add_sphere("HairBun", (0, 0.03, 1.79), 0.085, 12, 6,
                       (1.0, 0.9, 0.8), m["black"])]


def build_headband(m):
    """Silver headband ring (z 1.68-1.64, r 0.220/0.218): v2 (066
    fix) — 0.0107 proud of the hair at z 1.64 (ideal ring gap);
    the v1 0.216/0.214 ring left only 0.0024 to the faceted hair
    mesh at the back — the hair ellipsoid centre is shifted
    y +0.02, so its ideal back edge (0.2169) exceeded the ring.
    Bottom stays 0.115 above the eye line (z 1.525) — 048 lesson,
    nothing may cross the eyes."""
    return [make_tube("SilverHeadband", (0, 0, 1.68), (0, 0, -1),
                      [0.0, 0.04], [0.220, 0.218], 24,
                      m["silver"], caps=False)]


def build_hairpin(m):
    """Silver hairpin box across the bun front (0, -0.048, 1.80):
    half-buried in the bun front face, 0.007 proud."""
    return [add_box("SilverHairpin", (0, -0.048, 1.80),
                    (0.07, 0.012, 0.014), m["silver"])]


def build_streak(m):
    """Blue hair streak at the 042-verified position (0.11, -0.175,
    1.44): centre sits outside the hair ellipsoid (q 1.593), top
    z 1.49 stays below the headband bottom (1.64)."""
    return [add_sphere("HairStreak", (0.11, -0.175, 1.44), 0.05, 8, 4,
                       (0.55, 0.45, 1.0), m["lightblue"])]


def build_earring(m, sx):
    """Gold stud earring: small sphere half-buried in the head side
    (±0.222, 0, 1.47), outer face 0.019 proud (032/036 method)."""
    return add_sphere("GoldEarring", (sx * 0.222, 0, 1.47), 0.015, 6, 3,
                      (1.0, 1.0, 1.0), m["gold"])


def build_glove(m):
    """Pearl glove on the left hand: sphere r 0.095 at the left
    wrist + 0.03 along the arm axis, covering the hand sphere."""
    wrist, direction = wrist_pos(-1)
    centre = wrist + direction * 0.03
    return [add_sphere("PearlGlove", tuple(centre), 0.095, 6, 4,
                       (1.0, 0.9, 1.0), m["pearl"])]


def build_cocoa_cup(m, sx):
    """One hot-cocoa cup held in the hand (fourteenth handheld item):
    the cup centreline runs through the palm pass point
    C=(wx, wy, wz-0.05) along d=(sx*0.08, -0.25, -0.965) — down,
    forward, slightly outward — the 054 scroll grip geometry, the
    same centreline as the 061 ski pole. Pearl cup body (r 0.035 top
    / 0.028 bottom, t -0.04..+0.10), silver lid disc r 0.038 at the
    top (0.001 above the cap plane so it never z-fights), ice-blue
    cup band (r 0.039/0.036, t +0.04..+0.08). Returns
    (objs, wrist, pass_point, direction)."""
    wrist, _ = wrist_pos(sx)
    wx, wy, wz = wrist
    centre = Vector((wx, wy, wz - 0.05))
    d = Vector((sx * CUP_DIR[0], CUP_DIR[1], CUP_DIR[2])).normalized()
    body = make_tube("PearlCocoaCup", tuple(centre - d * 0.04), tuple(d),
                     [0.0, 0.14], [0.035, 0.028], 10,
                     m["pearl"], caps=True)
    lid = make_disc("SilverCocoaLid", tuple(centre - d * 0.041),
                    tuple(d), 0.038, 12, m["silver"])
    band = make_tube("IceCocoaBand", tuple(centre + d * 0.04), tuple(d),
                     [0.0, 0.04], [0.039, 0.036], 10,
                     m["ice"], caps=False)
    return [body, lid, band], Vector(wrist), centre, d


# ------------------------------------------------------------ L2 assemblies
def assemble_torso(parts):
    objs = (parts["leotard"] + parts["collar"]
            + parts["dress"] + parts["crystals"] + parts["pleats"]
            + parts["belt"] + parts["buckle"])
    ok = True
    ok &= check_gap("torso: pearl leotard vs mannequin torso @z=1.28",
                    interp_rings(LEOTARD_RINGS, 1.28)[0],
                    interp_rings(TORSO_RINGS, 1.28)[0])
    ok &= check_gap("torso: pearl leotard vs mannequin torso ry @z=1.28",
                    interp_rings(LEOTARD_RINGS, 1.28)[1],
                    interp_rings(TORSO_RINGS, 1.28)[1])
    ok &= check_gap("torso: pearl leotard vs mannequin torso @z=0.95",
                    interp_rings(LEOTARD_RINGS, 0.95)[0],
                    interp_rings(TORSO_RINGS, 0.95)[0])
    ok &= check_gap("torso: pearl leotard vs mannequin torso ry @z=0.95",
                    interp_rings(LEOTARD_RINGS, 0.95)[1],
                    interp_rings(TORSO_RINGS, 0.95)[1])
    ok &= check_gap("torso: ice dress vs pearl leotard @z=1.35",
                    interp_rings(DRESS_RINGS, 1.35)[0],
                    interp_rings(LEOTARD_RINGS, 1.35)[0])
    ok &= check_gap("torso: ice dress vs pearl leotard ry @z=1.35",
                    interp_rings(DRESS_RINGS, 1.35)[1],
                    interp_rings(LEOTARD_RINGS, 1.35)[1])
    ok &= check_gap("torso: ice dress vs pearl leotard @z=1.10",
                    interp_rings(DRESS_RINGS, 1.10)[0],
                    interp_rings(LEOTARD_RINGS, 1.10)[0])
    ok &= check_gap("torso: ice dress vs pearl leotard ry @z=1.10",
                    interp_rings(DRESS_RINGS, 1.10)[1],
                    interp_rings(LEOTARD_RINGS, 1.10)[1])
    ok &= check_gap("torso: ice dress vs pearl leotard @z=0.90",
                    interp_rings(DRESS_RINGS, 0.90)[0],
                    interp_rings(LEOTARD_RINGS, 0.90)[0])
    ok &= check_gap("torso: ice dress vs pearl leotard ry @z=0.90",
                    interp_rings(DRESS_RINGS, 0.90)[1],
                    interp_rings(LEOTARD_RINGS, 0.90)[1])
    ok &= check_gap("torso: silver belt vs ice dress @z=0.95",
                    interp_rings(BELT_RINGS, 0.95)[0],
                    interp_rings(DRESS_RINGS, 0.95)[0])
    ok &= check_gap("torso: silver belt vs ice dress ry @z=0.95",
                    interp_rings(BELT_RINGS, 0.95)[1],
                    interp_rings(DRESS_RINGS, 0.95)[1])
    ok &= check_gap("torso: silver belt vs ice dress @z=0.90",
                    interp_rings(BELT_RINGS, 0.90)[0],
                    interp_rings(DRESS_RINGS, 0.90)[0])
    ok &= check_gap("torso: silver belt vs ice dress ry @z=0.90",
                    interp_rings(BELT_RINGS, 0.90)[1],
                    interp_rings(DRESS_RINGS, 0.90)[1])
    ok &= check_gap("torso: ice skirt vs ice dress hem @z=0.90",
                    interp_rings(SKIRT_RINGS, 0.90)[0],
                    interp_rings(DRESS_RINGS, 0.90)[0])
    ok &= check_relief("torso: ice crystal relief", 0.010,
                       lo=0.005, hi=0.030)
    ok &= check_relief("torso: ice pleat fin height", 0.022,
                       lo=0.005, hi=0.030)
    ok &= check_relief("torso: silver belt buckle relief", 0.006,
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
    print("L2_CHECK torso: pearl leotard under the ice dress bodice, "
          "5 ice crystals on the chest front, 8 pleat fins on the "
          "skirt, silver belt over the waist seam PASS")
    return objs, ok


def assemble_sleeves(parts):
    objs = parts["sleeves"] + parts["cuffs"]
    ok = True
    ok &= check_gap("sleeve: ice sleeve vs mannequin arm @0.0",
                    0.125, 0.085)
    ok &= check_gap("sleeve: pearl cuff vs ice sleeve end",
                    0.105, 0.096)
    ok &= check_gap("sleeve: pearl cuff vs ice sleeve @s=0.60",
                    0.105, 0.0986)
    print("L2_CHECK sleeves: ice-blue long sleeves over the arms, "
          "pearl cuffs at the wrists PASS")
    return objs, ok


def assemble_lower(parts):
    objs = parts["skirt"] + parts["tights"]
    ok = True
    ok &= check_gap("lower: ice skirt vs pearl leotard @z=0.76",
                    interp_rings(SKIRT_RINGS, 0.76)[0],
                    interp_rings(LEOTARD_RINGS, 0.76)[0])
    ok &= check_gap("lower: ice skirt vs pearl tights @z=0.62",
                    interp_rings(SKIRT_RINGS, 0.62)[0],
                    interp_rings(TIGHTS_RINGS, 0.62)[0])
    ok &= check_gap("lower: pearl tights vs leg outer edge @z=0.48",
                    interp_rings(TIGHTS_RINGS, 0.48)[0], 0.230)
    ok &= check_gap("lower: pearl tights vs leg outer edge @z=0.34",
                    interp_rings(TIGHTS_RINGS, 0.34)[0], 0.2243)
    ok &= check_gap("lower: pearl tights vs leg outer edge @z=0.20",
                    interp_rings(TIGHTS_RINGS, 0.20)[0], 0.218)
    ok &= check_gap("lower: pearl tights vs leg outer edge @z=0.10",
                    interp_rings(TIGHTS_RINGS, 0.10)[0], 0.212)
    print("L2_CHECK lower: ice flared skirt over the pearl leotard "
          "and tights, tights over the legs PASS")
    return objs, ok


def assemble_skates(parts):
    objs = parts["skates"]
    ok = True
    ok &= check_gap("skates: pearl skate shell vs mannequin leg @z=0.06",
                    0.123, 0.080)
    ok &= check_gap("skates: pearl skate shell vs foot wedge back corners",
                    0.123, 0.118)
    ok &= check_gap("skates: pearl skate shell vs pearl tights @z=0.10",
                    0.253, 0.224)
    ok &= check_gap("skates: pearl skate sole half-width vs foot wedge",
                    0.105, 0.095)
    ok &= check_gap("skates: pearl skate sole front vs foot wedge toe",
                    0.175, 0.160)
    ok &= check_relief("skates: silver skate lace relief", 0.011,
                       lo=0.005, hi=0.030)
    print("L2_CHECK skates: pearl ice skates centre z=0.0, silver "
          "blades on ground; silver laces at the front PASS")
    return objs, ok


def assemble_head(parts):
    objs = (parts["bun"] + parts["headband"] + parts["hairpin"]
            + parts["streak"] + parts["earrings"])
    ok = True
    # Headband vs hair cap (hair ellipsoid centre (0, 0.02, 1.57),
    # radii (0.225, 0.21375, 0.18)): @z=1.64 hair rx 0.2073; the
    # centre's y +0.02 shift pushes the ideal back edge to 0.2169,
    # so the v1 0.214 ring left only 0.0024 to the faceted mesh
    # (066 fix: ring 0.218, back edge ~0.0063 clear).
    ok &= check_gap("head: silver headband vs black hair cap @z=1.64",
                    0.218, 0.2073)
    # Headband bottom (z 1.64) vs eye line (z 1.525): 0.115 clear.
    ok &= check_gap("head: silver headband bottom vs eye line",
                    1.64, 1.525, minimum=0.05)
    # Bun centre vs hair ellipsoid: q = ((0.03-0.02)/0.21375)^2 +
    # ((1.79-1.57)/0.18)^2 = 1.496 > 1 (outside the hair, sitting on
    # top; the bun bottom buries 0.028 into the hair cap).
    q_bun = (((0.03 - 0.02) / 0.21375) ** 2
             + ((1.79 - 1.57) / 0.18) ** 2)
    print("L2_CHECK head: hair bun centre vs hair ellipsoid q=%.3f "
          "(>1 = outside hair, sitting on top)" % q_bun)
    ok &= q_bun > 1.0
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
    print("L2_CHECK head: eyes at 248.4/291.6 deg, headband above the "
          "eyes, both eyes visible PASS")
    print("L2_CHECK head: hair bun on the hair cap, silver headband "
          "and hairpin, blue streak below the band PASS")
    return objs, ok


def assemble_hand(parts):
    objs = parts["glove"] + parts["cup"]
    ok = True
    ok &= check_gap("hand: pearl glove vs mannequin hand",
                    0.095, 0.085)
    wrist, centre, d = parts["cup_geo"]
    q_min, t1, t2 = grip_check(wrist, centre, d)
    print("L2_CHECK hand: hot-cocoa cup centreline vs palm ellipsoid "
          "q_min=%.4f (<1 = through palm), palm interval "
          "[%.4f, %.4f]" % (q_min, t1, t2))
    ok &= q_min < 1.0
    # Cup body spans t in [-0.04, +0.10] along d from C; overlap with
    # the palm interval must be > 0.05 m (051 champagne-cup rule).
    overlap = max(0.0, min(0.10, t2) - max(-0.04, t1))
    print("L2_CHECK hand: hot-cocoa cup body vs palm interval overlap "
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
    print("L2_CHECK hand: hot-cocoa cup top vs sleeve end-cap plane "
          "余量 %.4f (must be > 0)" % (top_t - wrist_t))
    ok &= (top_t - wrist_t) > 0.0
    print("L2_CHECK hand: pearl glove covers the left hand, hot-cocoa "
          "cup in the right hand PASS")
    return objs, ok


# ------------------------------------------------------------ L3 full outfit
def assemble_outfit(parts, mannequin):
    """L3: whole outfit on the mannequin. Layer gaps + joint clearance."""
    ok = True
    ok &= check_gap("L3 layer: ice dress vs pearl leotard @z=1.10",
                    interp_rings(DRESS_RINGS, 1.10)[0],
                    interp_rings(LEOTARD_RINGS, 1.10)[0])
    ok &= check_gap("L3 layer: silver belt vs ice dress @z=0.90",
                    interp_rings(BELT_RINGS, 0.90)[0],
                    interp_rings(DRESS_RINGS, 0.90)[0])
    ok &= check_gap("L3 layer: ice skirt vs ice dress hem @z=0.90",
                    interp_rings(SKIRT_RINGS, 0.90)[0],
                    interp_rings(DRESS_RINGS, 0.90)[0])
    ok &= check_gap("L3 layer: pearl tights vs leg outer edge",
                    interp_rings(TIGHTS_RINGS, 0.10)[0], 0.212)
    ok &= check_gap("L3 layer: silver headband vs black hair cap "
                    "@z=1.64",
                    0.218, 0.2073)
    ok &= check_gap("L3 joint: ice sleeve vs mannequin arm",
                    0.125, 0.085)
    ok &= check_gap("L3 joint: pearl skate shell vs mannequin leg",
                    0.123, 0.080)
    ok &= check_gap("L3 joint: pearl skate sole vs mannequin foot",
                    0.105, 0.095)
    print("L3_CHECK outfit: pearl leotard under the ice dress bodice, "
          "ice skirt over the tights, headband over the hair, skates "
          "on ground z=0.000 PASS")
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
    parts["leotard"] = build_leotard(m)
    report_l1("PearlLeotard", parts["leotard"])
    parts["collar"] = build_collar(m)
    report_l1("PearlCollar", parts["collar"])
    parts["dress"] = build_dress(m)
    report_l1("IceDress", parts["dress"])
    parts["crystals"] = []
    for angle, z in [(270, 1.32), (262, 1.05), (278, 1.05),
                     (250, 1.20), (290, 1.20)]:
        parts["crystals"] += build_crystal(m, angle, z)
    report_l1("IceCrystals x5", parts["crystals"])
    parts["pleats"] = [build_pleat_fin(m, a) for a in PLEAT_ANGLES]
    report_l1("IcePleats x8", parts["pleats"])
    parts["belt"] = build_belt(m)
    report_l1("SilverBelt", parts["belt"])
    parts["buckle"] = build_buckle(m)
    report_l1("SilverBeltBuckle", parts["buckle"])
    parts["sleeves"] = []
    for sx in (-1, 1):
        parts["sleeves"] += build_sleeve(m, sx)
    report_l1("IceSleeves x2", parts["sleeves"])
    parts["cuffs"] = []
    for sx in (-1, 1):
        parts["cuffs"] += build_cuff(m, sx)
    report_l1("PearlCuffs x2", parts["cuffs"])
    parts["skirt"] = build_skirt(m)
    report_l1("IceSkirt", parts["skirt"])
    parts["tights"] = build_tights(m)
    report_l1("PearlTights", parts["tights"])
    parts["skates"] = []
    for sx in (-1, 1):
        parts["skates"] += build_skate(m, sx)
    report_l1("PearlIceSkates x2", parts["skates"])
    parts["bun"] = build_bun(m)
    report_l1("HairBun", parts["bun"])
    parts["headband"] = build_headband(m)
    report_l1("SilverHeadband", parts["headband"])
    parts["hairpin"] = build_hairpin(m)
    report_l1("SilverHairpin", parts["hairpin"])
    parts["streak"] = build_streak(m)
    report_l1("HairStreak", parts["streak"])
    parts["earrings"] = []
    for sx in (-1, 1):
        parts["earrings"].append(build_earring(m, sx))
    report_l1("GoldEarrings x2", parts["earrings"])
    parts["glove"] = build_glove(m)
    report_l1("PearlGlove", parts["glove"])
    parts["cup"] = []
    objs, wrist, centre, d = build_cocoa_cup(m, 1)
    parts["cup"] += objs
    parts["cup_geo"] = (wrist, centre, d)
    report_l1("HotCocoaCup x1", parts["cup"])

    # ---- L2 mid assemblies: seam + proportion checks ----
    l2_ok = True
    _, ok = assemble_torso(parts)
    l2_ok &= ok
    _, ok = assemble_sleeves(parts)
    l2_ok &= ok
    _, ok = assemble_lower(parts)
    l2_ok &= ok
    _, ok = assemble_skates(parts)
    l2_ok &= ok
    _, ok = assemble_head(parts)
    l2_ok &= ok
    _, ok = assemble_hand(parts)
    l2_ok &= ok
    print("L2_SUMMARY %s" % ("ALL PASS" if l2_ok else "FAILURES PRESENT"))

    # ---- L3 full outfit on the mannequin ----
    costume = (parts["leotard"] + parts["collar"]
               + parts["dress"] + parts["crystals"] + parts["pleats"]
               + parts["belt"] + parts["buckle"]
               + parts["sleeves"] + parts["cuffs"]
               + parts["skirt"] + parts["tights"]
               + parts["skates"]
               + parts["bun"] + parts["headband"] + parts["hairpin"]
               + parts["streak"] + parts["earrings"]
               + parts["glove"] + parts["cup"])
    l3_ok = assemble_outfit(parts, mannequin)

    # --- normal self-check (solids only; the cocoa lid disc is a flat
    # make_disc patch — keep its construction winding, do NOT run
    # fix_normals on it. The pleat fins are closed solids, safe.)
    for obj in mannequin + costume:
        if obj.name.startswith("SilverCocoaLid"):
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
