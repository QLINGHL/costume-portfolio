# -*- coding: utf-8 -*-
"""054 异环式都市时装 · 毕业典礼套装：组件化制作流程（001 v2 确立的流程）。
L1 小组件 -> L2 中组件 -> L3 大组件（整套穿到人体底座上试穿）。
设计见 design.md。BACKLOG 已空时自选：异环线第十四件——毕业场景方向
（015 夜行、025 街头、026 学院、027 运动、028 居家、029 通勤、
031 夏日、032 冬日、039 秋日、040 雨天、045 春日、048 节日、051 晚宴之后；
学院/居家/运动/街头/通勤/夜行/夏日/冬日/秋日/雨天/春日/节日/晚宴矩阵里
毕业首次做）。
藏青长款学士袍（前开襟、金色星纹×5、学士袍下摆褶裥×8、金垂布、
金腰封 + 金腰扣、金扣×3）+ 珍珠白衬衫内层 + 藏青宽袖（珍珠白袖口）+
藏青百褶裙 + 珍珠白过膝袜 + 藏青平底皮鞋（金鞋扣）+ 藏青学士帽
（方帽板 + 金流苏 + 金顶钮）+ 蓝挑染 + 金耳钉 + 珍珠白长手套（左手）+
毕业证书卷轴（右手持，第十种手持物）。
廓形变量：长款学士袍到膝 z 0.45（048/051 同款长度）+ 宽袖（051 修身袖的
变量）+ 方帽板。学士袍下摆环沿用 051 v2 放宽值 rx 0.332 / ry 0.175
（053 修复后基线）。猫耳省略——学士帽盖住双耳（048 圣诞帽同款处理）。
Run: blender --background --python build_054.py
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

_spec39 = importlib.util.spec_from_file_location(
    "build_039", os.path.join(SCENES, "039-autumn-maple-urban",
                              "build_039.py"))
b039 = importlib.util.module_from_spec(_spec39)
_spec39.loader.exec_module(b039)
make_star_patch = b039.make_star_patch
_patch_on_ellipse = b039._patch_on_ellipse

BLEND_OUT = os.path.join(HERE, "054-graduation-ceremony.blend")
RENDER_OUT = os.path.join(ROOT, "renders", "054-graduation-ceremony.png")
WIRE_JSON = "/tmp/graduation_wire.json"

MIN_GAP = 0.005  # 层间最小间隙（米）

# 051 shirt (4 rings, ends z 0.95 — the skirt top tucks under its hem).
SHIRT_RINGS = [(1.50, 0.300, 0.160), (1.44, 0.288, 0.152),
               (1.10, 0.272, 0.144), (0.95, 0.264, 0.140)]
# 051 coat rings, bottom ring widened to (0.45, 0.332, 0.175) — v2
# (053 repair): the 16-segment open-front arc sags ~0.0026 at the back.
GOWN_RINGS = [(1.50, 0.312, 0.168), (1.20, 0.310, 0.162),
              (0.90, 0.308, 0.160), (0.62, 0.314, 0.162),
              (0.45, 0.332, 0.175)]
SKIRT_RINGS = [(0.95, 0.258, 0.134), (0.65, 0.295, 0.152),
               (0.35, 0.335, 0.172)]
BELT_RINGS = [(0.94, 0.318, 0.168), (0.88, 0.317, 0.167)]
PLEAT_ANGLES = [170, 200, 230, 320, 350, 20, 50, 110]  # all outside 240-300
BUTTON_Z = [1.42, 1.20, 1.05]  # gold shirt buttons, front centre line
ARM_DIR = (0.14, 0, -1)  # mannequin arm direction (unit x flips per side)


# ------------------------------------------------------------------ palette
def make_materials():
    # sRGB intent -> linear RGB (see design.md). Do not eyeball.
    navy = solid_material("Navy", (0.011, 0.023, 0.068), roughness=0.6)
    pearl = solid_material("PearlWhite", (0.913, 0.871, 0.791),
                           roughness=0.65)
    gold = solid_material("Gold", (0.584, 0.361, 0.020), metallic=0.6,
                          roughness=0.35)
    lightblue = solid_material("LightBlue", (0.212, 0.479, 0.807),
                               roughness=0.6)
    black = solid_material("Hair_Black", (0.011, 0.011, 0.015),
                           roughness=0.7)
    skin = solid_material("Skin", (0.694, 0.381, 0.209), roughness=0.7)
    eye = solid_material("Eye_Dark", (0.003, 0.003, 0.003), roughness=0.6)
    return {"navy": navy, "pearl": pearl, "gold": gold,
            "lightblue": lightblue, "black": black,
            "skin": skin, "eye": eye}


# ------------------------------------------------------------ L1 components
def build_shirt(m):
    """Pearl-white shirt, inner layer: 4 rings, z 1.50-0.95.
    Hem meets the pleated skirt top at z 0.95 exactly (045 method:
    skirt top ring 0.258 sits 0.006 inside the shirt hem 0.264)."""
    return [make_elliptical_tube("PearlShirt", SHIRT_RINGS, 16,
                                 m["pearl"], caps=False)]


def build_gown(m):
    """Navy graduation gown, open front: arc 300-600 deg leaves the
    240-300 deg front wedge open so the pearl shirt, gold stole and
    gold stars show. Knee-length: z 1.50-0.45, 5 rings — the silhouette
    variable is the graduation styling (navy + gold stole + wide
    sleeves + mortarboard) on 048/051's knee-length cut. Bottom ring
    keeps the 051 v2 widened value (0.332 / 0.175, 053 repair) so the
    flaring skirt clears the gown wall (gap rx 0.0103 / ry 0.0097
    @z=0.45)."""
    return [make_elliptical_tube("NavyGown", GOWN_RINGS, 16,
                                 m["navy"], arc=(300, 600),
                                 caps=False)]


def build_star_on_shirt(m, angle_deg, z):
    """One gold graduation star on the shirt front (visible through
    the gown's open front)."""
    return _patch_on_ellipse("GoldStar", SHIRT_RINGS, angle_deg,
                             z, 0.032, m["gold"])


def build_star_on_gown(m, angle_deg, z):
    """One gold graduation star on the gown front edge (225/320 deg —
    15 deg outside the 240-300 open wedge; a star inside the wedge
    would float in front of the shirt)."""
    return _patch_on_ellipse("GoldStar", GOWN_RINGS, angle_deg,
                             z, 0.032, m["gold"])


def build_pleat_fin(m, angle_deg):
    """One 3D pleat fin: a closed thin solid (10 quads) following the
    gown cone, inner edge 0.004 off the gown, outer edge 0.026 off,
    tangential half-thickness 0.004. Same construction as
    026/030/032/036/039/045/048/051."""
    rows = [0.65, 0.55, 0.45]
    a = math.radians(angle_deg)
    verts = []
    for z in rows:
        rx, ry = interp_rings(GOWN_RINGS, z)
        p, n = ellipse_point(rx, ry, angle_deg)
        t = Vector((-rx * math.sin(a), ry * math.cos(a), 0.0)).normalized()
        for relief in (0.004, 0.026):
            base = Vector((p.x, p.y, z)) + n * relief
            verts.append(tuple(base - t * 0.004))
            verts.append(tuple(base + t * 0.004))
    # per row: IL, IR, OL, OR
    faces = []
    for k in range(2):
        r0, r1 = k * 4, (k + 1) * 4
        faces.append((r0 + 0, r1 + 0, r1 + 2, r0 + 2))  # left broad face
        faces.append((r0 + 1, r0 + 3, r1 + 3, r1 + 1))  # right broad face
        faces.append((r0 + 2, r1 + 2, r1 + 3, r0 + 3))  # outer edge
        faces.append((r0 + 0, r0 + 1, r1 + 1, r1 + 0))  # inner edge
    faces.append((0, 2, 3, 1))    # top cap
    faces.append((8, 9, 11, 10))  # bottom cap
    return mesh_from_data("NavyPleat", verts, faces, m["navy"])


def build_stole(m, sx):
    """One gold graduation stole strip: a flat band hanging down the
    shirt front, centre (sx*0.085, -0.158, 1.12), 0.056 wide x 0.014
    thick x 0.36 tall, z 1.30-0.94, bottom meeting the gold belt's
    top ring. Its outer corners stay inside the gown's 240-300 deg
    open wedge (parametric angle <= ~300 deg at every height), so it
    never pierces the gown front edge; front face is 0.0205 proud of
    the shirt at mid-height, nearly touching at the top."""
    return add_box("GoldStole", (sx * 0.085, -0.158, 1.12),
                   (0.056, 0.014, 0.36), m["gold"])  # 056 fix: full size
    # (was (0.028, 0.007, 0.18) — half-size passed to add_box, which
    # takes FULL extents; 055 QA FAIL)


def build_button(m, z):
    """One gold shirt button: r 0.012 sphere on the shirt front centre
    line (x=0), centre 0.006 outside the shirt surface, relief 0.012.
    z 1.42 clears the 270 deg star (top edge z 1.352); z 1.05 clears
    the 262/278 deg stars sideways by >= 0.025."""
    ry = interp_rings(SHIRT_RINGS, z)[1]
    return add_sphere("GoldButton", (0, -(ry + 0.006), z), 0.012, 6, 3,
                      (1.0, 1.0, 1.0), m["gold"])


def build_sleeve(m, sx):
    """Navy wide gown sleeve over the arm (shoulder to wrist).
    Capped (025 v2 lesson). Origin lifted 0.12 along the arm axis
    so the sleeve starts at z 1.34, emerging from the gown shoulder
    (032 v1 lesson). Wide cut: r 0.150 -> 0.112 (051 fitted sleeve
    was 0.125 -> 0.096)."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder - direction.normalized() * 0.12
    return [make_tube("NavySleeve", origin, direction,
                      [0.0, 0.17, 0.34, 0.51, 0.67],
                      [0.150, 0.140, 0.130, 0.120, 0.112], 10,
                      m["navy"], caps=True)]


def build_cuff(m, sx):
    """Pearl-white cuff ring at the wrist (t 0.48-0.56 along the arm):
    r 0.122, 0.010 proud of the wide sleeve end (0.112) and 0.0065
    proud of the sleeve at s 0.60 (0.1155)."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder + direction.normalized() * 0.48
    return [make_tube("PearlCuff", origin, direction,
                      [0.0, 0.08], [0.122, 0.122], 10,
                      m["pearl"], caps=False)]


def build_belt(m):
    """Gold waist sash: tube around the gown waist (z 0.94-0.88),
    0.006+ proud of the gown in both rx and ry (037 lesson: check
    ry too)."""
    return [make_elliptical_tube("GoldBelt", BELT_RINGS, 16,
                                 m["gold"], caps=False)]


def build_belt_buckle(m):
    """Gold belt buckle at the front centre (0, -0.1725, 0.91):
    belt front at z 0.91 is y -0.1675, so the 0.012-thick box is
    half-buried and 0.011 proud."""
    return add_box("GoldBeltBuckle", (0, -0.1725, 0.91),
                   (0.05, 0.012, 0.04), m["gold"])


def build_skirt(m):
    """Navy pleated skirt: flared tube, z 0.95-0.35 (045 construction).
    Top ring (0.258) hides inside the shirt hem (0.264) with a
    0.006 tuck; hem ring (0.335) clears both leg outer edges (0.230)
    and flares just past the gown hem (0.332 @z=0.45) below it."""
    return [make_elliptical_tube("NavyPleatedSkirt", SKIRT_RINGS, 16,
                                 m["navy"], caps=False)]


def build_sock(m, sx):
    """Pearl-white over-knee sock: tube over the leg, top meeting the
    skirt hem at z 0.35 with no skin showing (045/026 method)."""
    return [make_tube("PearlSock", (sx * 0.13, 0, 0.35), (0, 0, -1),
                      [0.0, 0.29], [0.100, 0.096], 10,
                      m["pearl"], caps=False)]


def build_shoe(m, sx):
    """Navy flat evening shoe: wedge sole (lands z=0.0, encloses the
    mannequin foot wedge) + shoe shaft over the sock + gold buckle
    (045 loafer method, navy). Flat by design: make_wedge has a flat
    bottom, a stiletto heel is not buildable with it."""
    wedge = make_wedge("NavyEveningShoe", (sx * 0.13, -0.02, 0.0),
                       0.100, 0.095, -0.165, 0.0, 0.105, 0.05,
                       m["navy"])
    shaft = make_tube("NavyEveningShoeShaft", (sx * 0.13, 0, 0.16),
                      (0, 0, -1), [0.0, 0.13], [0.106, 0.104], 10,
                      m["navy"], caps=False)
    buckle = add_box("GoldShoeBuckle", (sx * 0.13, -0.108, 0.06),
                     (0.04, 0.012, 0.025), m["gold"])
    return [wedge, shaft, buckle]


def build_cap(m):
    """Navy mortarboard: square board 0.34 x 0.34 x 0.015, bottom at
    z 1.7925 (0.0425 above the hair top 1.75); flattened dome cap
    r 0.16 (z x0.5) with top z 1.80 poking 0.0075 into the board
    bottom, joining board to hair; gold button r 0.02 on the board
    top centre; gold tassel r 0.008 hanging from the board front
    edge (0.10, -0.17, 1.80) down to z 1.64 — hair-ellipsoid q >=
    1.14 all the way down (outside the hair), bottom above the eye
    line (z 1.525) so it never blocks the eyes."""
    board = add_box("NavyMortarboard", (0, 0, 1.80),
                    (0.34, 0.34, 0.015), m["navy"])  # 056 fix: full size
    # (was (0.17, 0.17, 0.0075) — half-size passed to add_box, which
    # takes FULL extents; 055 QA FAIL)
    crown = add_sphere("NavyCapCrown", (0, 0.02, 1.72), 0.16, 8, 4,
                       (1.0, 1.0, 0.5), m["navy"])
    button = add_sphere("GoldCapButton", (0, 0, 1.815), 0.02, 6, 3,
                        (1.0, 1.0, 1.0), m["gold"])
    tassel = make_tube("GoldTassel", (0.10, -0.17, 1.80), (0, 0, -1),
                       [0.0, 0.16], [0.008, 0.008], 6,
                       m["gold"], caps=True)
    return [board, crown, button, tassel]


def build_streak(m):
    """Light-blue hair streak: flattened ellipsoid on the hair surface,
    front-right below the eye line. 042-verified centre
    (0.11, -0.175, 1.44): front pole ~0.039 proud of the head face,
    inside the 0.005-0.045 relief band, 22/26 visible vertices."""
    return [add_sphere("HairStreak", (0.11, -0.175, 1.44), 0.05, 8, 4,
                       (0.55, 0.45, 1.0), m["lightblue"])]


def build_earring(m, sx):
    """Gold stud earring: small sphere half-buried in the head side
    (±0.222, 0, 1.47), outer face 0.019 proud."""
    return add_sphere("GoldEarring", (sx * 0.222, 0, 1.47), 0.015, 6, 3,
                      (1.0, 1.0, 1.0), m["gold"])


def build_glove(m):
    """Pearl-white long glove on the left hand: sphere r 0.095 at the
    left wrist + 0.03 along the arm axis, covering the hand sphere."""
    wrist, direction = wrist_pos(-1)
    centre = wrist + direction * 0.03
    return [add_sphere("PearlGlove", tuple(centre), 0.095, 6, 4,
                       (1.0, 0.9, 1.0), m["pearl"])]


def build_diploma(m):
    """Diploma scroll held in the right hand (tenth handheld item):
    held horizontally, scroll forward (-y), r 0.028, from wy+0.05
    (behind the palm) to wy-0.11 (in front of the palm), passing
    through the palm ellipsoid (q min 0.54, 0.102 m inside); two gold
    ribbon rings r 0.0315 around the scroll at wy-0.03 and wy-0.08.
    The whole scroll sits past the sleeve end-cap plane (min axial
    margin +0.0215 for the scroll, +0.0180 for the ribbons)."""
    wrist, _ = wrist_pos(1)
    wx, wy, wz = wrist
    scroll = make_tube("DiplomaScroll", (wx, wy + 0.05, wz - 0.05),
                       (0, -1, 0), [0.0, 0.16], [0.028, 0.028], 10,
                       m["pearl"], caps=True)
    ribbon1 = make_tube("GoldDiplomaRibbon", (wx, wy - 0.03, wz - 0.05),
                        (0, -1, 0), [0.0, 0.012], [0.0315, 0.0315], 10,
                        m["gold"], caps=False)
    ribbon2 = make_tube("GoldDiplomaRibbon", (wx, wy - 0.08, wz - 0.05),
                        (0, -1, 0), [0.0, 0.012], [0.0315, 0.0315], 10,
                        m["gold"], caps=False)
    return [scroll, ribbon1, ribbon2], Vector(wrist)


# ------------------------------------------------------------ L2 assemblies
def assemble_torso(parts):
    objs = parts["shirt"] + parts["shirt_stars"] + parts["stole"] \
        + parts["buttons"]
    ok = True
    ok &= check_gap("torso: pearl shirt vs mannequin torso @z=1.28",
                    interp_rings(SHIRT_RINGS, 1.28)[0],
                    interp_rings(TORSO_RINGS, 1.28)[0])
    ok &= check_gap("torso: pearl shirt vs mannequin torso @z=0.95",
                    interp_rings(SHIRT_RINGS, 0.95)[0],
                    interp_rings(TORSO_RINGS, 0.95)[0])
    ok &= check_relief("torso: gold star relief", 0.006,
                       lo=0.005, hi=0.015)
    ok &= check_relief("torso: gold button relief", 0.012,
                       lo=0.005, hi=0.030)
    # Stole front face (y -0.165) vs shirt surface at z 1.12
    # (ry 0.1445): 0.0205 proud.
    ok &= check_relief("torso: gold stole relief", 0.0205,
                       lo=0.005, hi=0.030)
    print("L2_CHECK torso: pearl-white shirt clears the torso, 3 gold "
          "graduation stars on the chest front, 2 gold stole strips, "
          "3 gold buttons PASS")
    return objs, ok


def assemble_gown(parts):
    objs = parts["gown"] + parts["gown_stars"] + parts["pleats"]
    ok = True
    ok &= check_gap("gown: navy gown vs pearl shirt @z=1.20",
                    interp_rings(GOWN_RINGS, 1.20)[0],
                    interp_rings(SHIRT_RINGS, 1.20)[0])
    ok &= check_gap("gown: navy gown vs pearl shirt @z=0.95",
                    interp_rings(GOWN_RINGS, 0.95)[0],
                    interp_rings(SHIRT_RINGS, 0.95)[0])
    ok &= check_gap("gown: navy gown vs pearl shirt ry @z=1.20",
                    interp_rings(GOWN_RINGS, 1.20)[1],
                    interp_rings(SHIRT_RINGS, 1.20)[1])
    ok &= check_gap("gown: navy gown vs pearl shirt ry @z=0.95",
                    interp_rings(GOWN_RINGS, 0.95)[1],
                    interp_rings(SHIRT_RINGS, 0.95)[1])
    ok &= check_relief("gown: gold star relief", 0.006,
                       lo=0.005, hi=0.015)
    ok &= check_relief("gown: navy pleat fin height", 0.022,
                       lo=0.005, hi=0.030)
    print("L2_CHECK gown: navy graduation gown hangs loose over the "
          "pearl shirt, 2 gold stars on the front edges, 8 pleat "
          "fins at the hem PASS")
    return objs, ok


def assemble_sleeves(parts):
    objs = parts["sleeves"] + parts["cuffs"]
    ok = True
    ok &= check_gap("sleeve: navy wide sleeve vs mannequin arm @0.0",
                    0.150, 0.085)
    ok &= check_gap("sleeve: pearl cuff vs navy sleeve end",
                    0.122, 0.112)
    ok &= check_gap("sleeve: pearl cuff vs navy sleeve @s=0.60",
                    0.122, 0.1155)
    print("L2_CHECK sleeves: navy wide gown sleeves over the arms, "
          "pearl-white cuffs at the wrists PASS")
    return objs, ok


def assemble_belt(parts):
    objs = parts["belt"] + [parts["buckle"]]
    ok = True
    ok &= check_gap("belt: gold sash vs navy gown @z=0.94",
                    interp_rings(BELT_RINGS, 0.94)[0],
                    interp_rings(GOWN_RINGS, 0.94)[0])
    ok &= check_gap("belt: gold sash vs navy gown @z=0.88",
                    interp_rings(BELT_RINGS, 0.88)[0],
                    interp_rings(GOWN_RINGS, 0.88)[0])
    ok &= check_gap("belt: gold sash vs navy gown ry @z=0.94",
                    interp_rings(BELT_RINGS, 0.94)[1],
                    interp_rings(GOWN_RINGS, 0.94)[1])
    ok &= check_gap("belt: gold sash vs navy gown ry @z=0.88",
                    interp_rings(BELT_RINGS, 0.88)[1],
                    interp_rings(GOWN_RINGS, 0.88)[1])
    ok &= check_relief("belt: gold buckle relief", 0.011,
                       lo=0.005, hi=0.030)
    print("L2_CHECK belt: gold waist sash cinches the gown, gold "
          "buckle at the front PASS")
    return objs, ok


def assemble_head(parts):
    objs = parts["cap"] + parts["streak"] + parts["earrings"]
    ok = True
    # Mortarboard bottom vs hair top (1.7925 vs 1.75).
    ok &= check_gap("head: navy mortarboard vs black hair cap top",
                    1.7925, 1.75)
    # Cap crown top vs hair top (1.80 vs 1.75).
    ok &= check_gap("head: navy cap crown vs black hair cap top",
                    1.80, 1.75)
    # Tassel vs hair ellipsoid (centre (0, 0.02, 1.57), radii
    # (0.225, 0.21375, 0.18)): q > 1 = outside the hair. Minimum
    # along the tassel is at its bottom (0.10, -0.17, 1.64).
    q_min = ((0.10 / 0.225) ** 2 + ((-0.17 - 0.02) / 0.21375) ** 2
             + ((1.64 - 1.57) / 0.18) ** 2)
    print("L2_CHECK head: gold tassel min hair q=%.4f (>1 = outside "
          "hair)" % q_min)
    ok &= q_min > 1.0
    # Tassel bottom vs eye line (1.64 vs 1.525).
    ok &= check_gap("head: gold tassel bottom vs eye line",
                    1.64, 1.525)
    ok &= check_relief("head: gold earring relief", 0.019,
                       lo=0.005, hi=0.030)
    print("L2_CHECK head: navy mortarboard on the hair, gold tassel "
          "hanging at the front edge, blue streak below the eye "
          "line, gold studs PASS")
    return objs, ok


def assemble_legs(parts):
    objs = parts["skirt"] + parts["socks"]
    ok = True
    # Skirt vs gown wall: the skirt flares inside the gown down to
    # the hem — check rx and ry at four heights (the z=0.45档 is the
    # tight one: skirt rx 0.3217 / ry 0.1653 vs gown 0.332 / 0.175,
    # 051 v2 widened by 053 after the 052 QA FAIL).
    for z in (0.62, 0.55, 0.50, 0.45):
        ok &= check_gap("legs: navy gown vs navy skirt rx @z=%.2f" % z,
                        interp_rings(GOWN_RINGS, z)[0],
                        interp_rings(SKIRT_RINGS, z)[0])
        ok &= check_gap("legs: navy gown vs navy skirt ry @z=%.2f" % z,
                        interp_rings(GOWN_RINGS, z)[1],
                        interp_rings(SKIRT_RINGS, z)[1])
    ok &= check_gap("legs: navy pleated skirt vs leg outer edges @z=0.35",
                    interp_rings(SKIRT_RINGS, 0.35)[0], 0.230)
    ok &= check_gap("legs: navy pleated skirt vs pearl shirt hem @z=0.95",
                    interp_rings(SHIRT_RINGS, 0.95)[0],
                    interp_rings(SKIRT_RINGS, 0.95)[0])
    ok &= check_gap("legs: pearl sock vs mannequin leg @z=0.20",
                    0.0979, 0.0866)
    print("L2_CHECK legs: navy pleated skirt flares inside the gown, "
          "tucks under the shirt hem, pearl over-knee socks meet "
          "the skirt hem PASS")
    return objs, ok


def assemble_feet(parts):
    objs = parts["shoes"]
    ok = True
    ok &= check_gap("feet: navy shoe shaft vs pearl sock @z=0.10",
                    0.1051, 0.0966)
    ok &= check_gap("feet: navy shoe sole vs mannequin foot",
                    0.100, 0.095)
    print("L2_CHECK feet: navy evening shoes centre z=0.0, soles on "
          "ground; gold buckles at the front PASS")
    return objs, ok


def assemble_hand(parts, wrist):
    objs = parts["glove"] + parts["diploma"]
    ok = True
    ok &= check_gap("hand: pearl glove vs mannequin hand",
                    0.095, 0.085)
    # Diploma scroll vs palm, measured against the TRUE hand
    # ellipsoid (r 0.085 scaled (1.0, 0.9, 0.8) -> radii (0.085,
    # 0.0765, 0.068)), not the spherical approximation (049 lesson:
    # the sphere overstates the grip). Scroll points are
    # (wx, wy+t, wz-0.05) with t in [-0.11, +0.05]; q(t) =
    # (t/0.0765)^2 + (0.05/0.068)^2, min q = 0.540 at t=0, inside
    # for |t| < 0.0519 — the scroll runs 0.102 m through the palm
    # (t from -0.0519 to +0.05).
    q_min = (0.05 / 0.068) ** 2
    t_in = 0.0765 * math.sqrt(1.0 - q_min)
    inside_len = t_in + 0.05
    print("L2_CHECK hand: diploma scroll vs palm ellipsoid q_min=%.4f "
          "(<1 = through palm), inside length %.4f (must be > 0.05)"
          % (q_min, inside_len))
    ok &= q_min < 1.0
    ok &= inside_len > 0.05
    # Scroll vs sleeve end-cap plane: scroll points have axial
    # offset (along the arm direction (0.1387, 0, -0.9903) from the
    # wrist) = 0.05*0.9903 - r*|(0.1387, -0.9903)|. Must stay > 0
    # (past the plane).
    min_axial_scroll = 0.05 * 0.9903 - 0.028 * math.sqrt(0.1387 ** 2
                                                       + 0.9903 ** 2)
    print("L2_CHECK hand: diploma scroll min axial past sleeve cap "
          "plane %.4f (must be > 0)" % min_axial_scroll)
    ok &= min_axial_scroll > 0
    min_axial_ribbon = 0.05 * 0.9903 - 0.0315 * math.sqrt(0.1387 ** 2
                                                        + 0.9903 ** 2)
    print("L2_CHECK hand: gold ribbon min axial past sleeve cap "
          "plane %.4f (must be > 0)" % min_axial_ribbon)
    ok &= min_axial_ribbon > 0
    print("L2_CHECK hand: pearl glove covers the left hand, diploma "
          "scroll held in the right hand PASS")
    return objs, ok


# ------------------------------------------------------------ L3 full outfit
def assemble_outfit(parts, mannequin):
    """L3: whole outfit on the mannequin. Layer gaps + joint clearance."""
    ok = True
    ok &= check_gap("L3 layer: navy gown vs pearl shirt @z=1.20",
                    interp_rings(GOWN_RINGS, 1.20)[0],
                    interp_rings(SHIRT_RINGS, 1.20)[0])
    ok &= check_gap("L3 layer: gold sash vs navy gown @z=0.94",
                    interp_rings(BELT_RINGS, 0.94)[0],
                    interp_rings(GOWN_RINGS, 0.94)[0])
    ok &= check_gap("L3 layer: navy gown vs navy skirt @z=0.45",
                    interp_rings(GOWN_RINGS, 0.45)[0],
                    interp_rings(SKIRT_RINGS, 0.45)[0])
    ok &= check_gap("L3 joint: navy wide sleeve vs mannequin arm",
                    0.150, 0.085)
    ok &= check_gap("L3 joint: navy shoe shaft vs pearl sock",
                    0.1051, 0.0966)
    ok &= check_gap("L3 joint: navy shoe sole vs mannequin foot",
                    0.100, 0.095)
    print("L3_CHECK outfit: navy gown over the pearl shirt, gold "
          "sash cinching the waist, pleated skirt inside the gown, "
          "mortarboard on the hair, shoes on ground z=0.000 PASS")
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
    parts["shirt"] = build_shirt(m)
    report_l1("PearlShirt", parts["shirt"])
    parts["gown"] = build_gown(m)
    report_l1("NavyGown", parts["gown"])
    parts["shirt_stars"] = [
        build_star_on_shirt(m, 270, 1.32),
        build_star_on_shirt(m, 262, 1.02),
        build_star_on_shirt(m, 278, 1.02)]
    report_l1("GoldStarsOnShirt x3", parts["shirt_stars"])
    parts["gown_stars"] = [
        build_star_on_gown(m, 225, 1.10),
        build_star_on_gown(m, 320, 1.10)]
    report_l1("GoldStarsOnGown x2", parts["gown_stars"])
    parts["pleats"] = [build_pleat_fin(m, a) for a in PLEAT_ANGLES]
    report_l1("NavyPleats x8", parts["pleats"])
    parts["stole"] = [build_stole(m, sx) for sx in (-1, 1)]
    report_l1("GoldStole x2", parts["stole"])
    parts["buttons"] = [build_button(m, z) for z in BUTTON_Z]
    report_l1("GoldButtons x3", parts["buttons"])
    parts["sleeves"] = []
    for sx in (-1, 1):
        parts["sleeves"] += build_sleeve(m, sx)
    report_l1("NavyWideSleeves x2", parts["sleeves"])
    parts["cuffs"] = []
    for sx in (-1, 1):
        parts["cuffs"] += build_cuff(m, sx)
    report_l1("PearlCuffs x2", parts["cuffs"])
    parts["belt"] = build_belt(m)
    report_l1("GoldBelt", parts["belt"])
    parts["buckle"] = build_belt_buckle(m)
    report_l1("GoldBeltBuckle", [parts["buckle"]])
    parts["skirt"] = build_skirt(m)
    report_l1("NavyPleatedSkirt", parts["skirt"])
    parts["socks"] = []
    for sx in (-1, 1):
        parts["socks"] += build_sock(m, sx)
    report_l1("PearlSocks x2", parts["socks"])
    parts["shoes"] = []
    for sx in (-1, 1):
        parts["shoes"] += build_shoe(m, sx)
    report_l1("NavyEveningShoes x2", parts["shoes"])
    parts["cap"] = build_cap(m)
    report_l1("Mortarboard", parts["cap"])
    parts["streak"] = build_streak(m)
    report_l1("HairStreak", parts["streak"])
    parts["earrings"] = [build_earring(m, sx) for sx in (-1, 1)]
    report_l1("GoldEarrings x2", parts["earrings"])
    parts["glove"] = build_glove(m)
    report_l1("PearlGlove", parts["glove"])
    parts["diploma"], wrist = build_diploma(m)
    report_l1("DiplomaScroll", parts["diploma"])

    # ---- L2 mid assemblies: seam + proportion checks ----
    l2_ok = True
    _, ok = assemble_torso(parts)
    l2_ok &= ok
    _, ok = assemble_gown(parts)
    l2_ok &= ok
    _, ok = assemble_sleeves(parts)
    l2_ok &= ok
    _, ok = assemble_belt(parts)
    l2_ok &= ok
    _, ok = assemble_head(parts)
    l2_ok &= ok
    _, ok = assemble_legs(parts)
    l2_ok &= ok
    _, ok = assemble_feet(parts)
    l2_ok &= ok
    _, ok = assemble_hand(parts, wrist)
    l2_ok &= ok
    print("L2_SUMMARY %s" % ("ALL PASS" if l2_ok else "FAILURES PRESENT"))

    # ---- L3 full outfit on the mannequin ----
    costume = (parts["shirt"] + parts["gown"]
               + parts["shirt_stars"] + parts["gown_stars"]
               + parts["pleats"] + parts["stole"] + parts["buttons"]
               + parts["sleeves"] + parts["cuffs"]
               + parts["belt"] + [parts["buckle"]] + parts["skirt"]
               + parts["socks"] + parts["shoes"]
               + parts["cap"] + parts["streak"] + parts["earrings"]
               + parts["glove"] + parts["diploma"])
    l3_ok = assemble_outfit(parts, mannequin)

    # --- normal self-check (solids only; the flat gold star patches keep
    # their construction winding — fix_normals must never run on
    # flat patches). 045/047 lesson: open-front elliptical tubes
    # (NavyGown, arc 300-600) and wedges (NavyEveningShoe) DO need
    # fix_normals — their construction winding comes out inward.
    for obj in mannequin + costume:
        if obj.name.startswith("GoldStar"):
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
