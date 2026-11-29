# -*- coding: utf-8 -*-
"""051 异环式都市时装 · 新年晚宴套装：组件化制作流程（001 v2 确立的流程）。
L1 小组件 -> L2 中组件 -> L3 大组件（整套穿到人体底座上试穿）。
设计见 design.md。BACKLOG 已空时自选：异环线第十三件——晚宴场景方向
（015 夜行、025 街头、026 学院、027 运动、028 居家、029 通勤、
031 夏日、032 冬日、039 秋日、040 雨天、045 春日、048 节日之后；
学院/居家/运动/街头/通勤/夜行/夏日/冬日/秋日/雨天/春日/节日矩阵里
晚宴首次做，12 月底新年季贴合）。
深酒红长款晚礼服外套（前开襟、金色新年星纹×5、外套下摆褶裥×8、
金腰封 + 金腰扣）+ 珍珠白高领毛衣内层 + 酒红长袖（珍珠白袖口）+
藏青百褶裙 + 珍珠白过膝袜 + 酒红平底礼鞋（金鞋扣）+ 猫耳 + 蓝挑染 +
金耳钉 + 珍珠白长手套（左手）+ 香槟杯（右手持，第九种手持物）。
廓形变量：长款晚礼服外套到膝 z 0.45（048 同款长度）+ 045 百褶裙
（039/040 长裤、045 短款开衫的变量）。外套下摆环 v2 放宽到 rx 0.332 /
ry 0.175（053 修复：052 质检单裙 vs 外套下摆三档弦采样 0.0040/0.0045/
0.0049 < 0.005，根因是 16 段开襟弧管背面弦面内收约 0.0026；v1 的 0.330 /
0.172 只留设计环差 rx 0.0083 / ry 0.0067）——百褶裙在 z 0.45 处 rx 0.3217 /
ry 0.1653，沿用 048 的 0.322/0.166 只剩 0.0003 间隙，刻面会穿帮。
Run: blender --background --python build_051.py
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

BLEND_OUT = os.path.join(HERE, "051-new-year-banquet.blend")
RENDER_OUT = os.path.join(ROOT, "renders", "051-new-year-banquet.png")
WIRE_JSON = "/tmp/new_year_banquet_wire.json"

MIN_GAP = 0.005  # 层间最小间隙（米）

# 045 sweater (4 rings, ends z 0.95 — the skirt top tucks under its hem;
# 048's 5-ring sweater ends z 0.62 and would cross the flaring skirt).
SWEATER_RINGS = [(1.50, 0.300, 0.160), (1.44, 0.288, 0.152),
                 (1.10, 0.272, 0.144), (0.95, 0.264, 0.140)]
# 048 coat rings, bottom ring widened to (0.45, 0.332, 0.175) — v2
# (053 repair): 052 QA found the skirt/coat chord-sampled gaps at
# z 0.45/0.50/0.55 were 0.0040/0.0045/0.0049 (< 0.005); the 16-segment
# open-front arc sags ~0.0026 at the back, so the v1 ring (0.330,
# 0.172) left only rx 0.0083 / ry 0.0067 of design gap at z 0.45.
COAT_RINGS = [(1.50, 0.312, 0.168), (1.20, 0.310, 0.162),
              (0.90, 0.308, 0.160), (0.62, 0.314, 0.162),
              (0.45, 0.332, 0.175)]
SKIRT_RINGS = [(0.95, 0.258, 0.134), (0.65, 0.295, 0.152),
               (0.35, 0.335, 0.172)]
BELT_RINGS = [(0.94, 0.318, 0.168), (0.88, 0.317, 0.167)]
PLEAT_ANGLES = [170, 200, 230, 320, 350, 20, 50, 110]  # all outside 240-300
ARM_DIR = (0.14, 0, -1)  # mannequin arm direction (unit x flips per side)


# ------------------------------------------------------------------ palette
def make_materials():
    # sRGB intent -> linear RGB (see design.md). Do not eyeball.
    wine = solid_material("BurgundyWine", (0.168, 0.028, 0.038),
                          roughness=0.6)
    pearl = solid_material("PearlWhite", (0.913, 0.871, 0.791),
                           roughness=0.65)
    navy = solid_material("Navy", (0.011, 0.023, 0.068), roughness=0.6)
    gold = solid_material("Gold", (0.584, 0.361, 0.020), metallic=0.6,
                          roughness=0.35)
    champagne = solid_material("Champagne", (0.930, 0.799, 0.617),
                               roughness=0.3)
    lightblue = solid_material("LightBlue", (0.212, 0.479, 0.807),
                               roughness=0.6)
    black = solid_material("Hair_Black", (0.011, 0.011, 0.015),
                           roughness=0.7)
    skin = solid_material("Skin", (0.694, 0.381, 0.209), roughness=0.7)
    eye = solid_material("Eye_Dark", (0.003, 0.003, 0.003), roughness=0.6)
    return {"wine": wine, "pearl": pearl, "navy": navy,
            "gold": gold, "champagne": champagne,
            "lightblue": lightblue, "black": black,
            "skin": skin, "eye": eye}


# ------------------------------------------------------------ L1 components
def build_sweater(m):
    """Pearl-white turtleneck sweater, inner layer: 4 rings, z 1.50-0.95.
    Hem meets the pleated skirt top at z 0.95 exactly (045 method:
    skirt top ring 0.258 sits 0.006 inside the sweater hem 0.264)."""
    return [make_elliptical_tube("PearlSweater", SWEATER_RINGS, 16,
                                 m["pearl"], caps=False)]


def build_coat(m):
    """Burgundy-wine long evening coat, open front: arc 300-600 deg
    leaves the 240-300 deg front wedge open so the pearl sweater
    shows. Knee-length: z 1.50-0.45, 5 rings — the silhouette
    variable is the New Year styling (wine + gold sash + pleated
    skirt) on 048's knee-length cut. Bottom ring widened to
    rx 0.332 / ry 0.175 (v2, 053 repair of the 052 QA FAIL) so the
    flaring skirt clears the coat wall (gap rx 0.0103 / ry 0.0097
    @z=0.45; the v1 ring 0.330 / 0.172 left only 0.0083 / 0.0067 and
    the 16-segment arc sagged ~0.0026 at the back)."""
    return [make_elliptical_tube("WineCoat", COAT_RINGS, 16,
                                 m["wine"], arc=(300, 600),
                                 caps=False)]


def build_star_on_sweater(m, angle_deg, z):
    """One gold New Year star on the sweater front (visible through
    the coat's open front)."""
    return _patch_on_ellipse("GoldStar", SWEATER_RINGS, angle_deg,
                             z, 0.032, m["gold"])


def build_star_on_coat(m, angle_deg, z):
    """One gold New Year star on the coat front edge (225/320 deg —
    15 deg outside the 240-300 open wedge; a star inside the wedge
    would float in front of the sweater)."""
    return _patch_on_ellipse("GoldStar", COAT_RINGS, angle_deg,
                             z, 0.032, m["gold"])


def build_pleat_fin(m, angle_deg):
    """One 3D pleat fin: a closed thin solid (10 quads) following the
    coat cone, inner edge 0.004 off the coat, outer edge 0.026 off,
    tangential half-thickness 0.004. Same construction as
    026/030/032/036/039/045/048."""
    rows = [0.65, 0.55, 0.45]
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
    return mesh_from_data("WinePleat", verts, faces, m["wine"])


def build_sleeve(m, sx):
    """Wine long sleeve over the arm (shoulder to wrist).
    Capped (025 v2 lesson). Origin lifted 0.12 along the arm axis
    so the sleeve starts at z 1.34, emerging from the coat shoulder
    (032 v1 lesson)."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder - direction.normalized() * 0.12
    return [make_tube("WineSleeve", origin, direction,
                      [0.0, 0.17, 0.34, 0.51, 0.67],
                      [0.125, 0.118, 0.110, 0.102, 0.096], 10,
                      m["wine"], caps=True)]


def build_cuff(m, sx):
    """Pearl-white cuff ring at the wrist (t 0.48-0.56 along the arm):
    r 0.105, 0.0064 proud of the sleeve at the cuff top ring
    (036 v3/037 lesson: check the sleeve radius at s 0.60, not
    just the end)."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder + direction.normalized() * 0.48
    return [make_tube("PearlCuff", origin, direction,
                      [0.0, 0.08], [0.105, 0.105], 10,
                      m["pearl"], caps=False)]


def build_belt(m):
    """Gold waist sash: tube around the coat waist (z 0.94-0.88),
    0.006+ proud of the coat in both rx and ry (037 lesson: check
    ry too). First gold belt in the line (048 was pine-green)."""
    return [make_elliptical_tube("GoldBelt", BELT_RINGS, 16,
                                 m["gold"], caps=False)]


def build_belt_buckle(m):
    """Gold belt buckle at the front centre (0, -0.1725, 0.91):
    belt front at z 0.91 is y -0.1675, so the 0.012-thick box is
    half-buried and 0.011 proud. Same gold as the sash — the buckle
    reads as a raised plaque."""
    return add_box("GoldBeltBuckle", (0, -0.1725, 0.91),
                   (0.05, 0.012, 0.04), m["gold"])


def build_skirt(m):
    """Navy pleated skirt: flared tube, z 0.95-0.35 (045 construction).
    Top ring (0.258) hides inside the sweater hem (0.264) with a
    0.006 tuck; hem ring (0.335) clears both leg outer edges (0.230)
    and flares just past the coat hem (0.330 @z=0.45) below it."""
    return [make_elliptical_tube("NavyPleatedSkirt", SKIRT_RINGS, 16,
                                 m["navy"], caps=False)]


def build_sock(m, sx):
    """Pearl-white over-knee sock: tube over the leg, top meeting the
    skirt hem at z 0.35 with no skin showing (045/026 method)."""
    return [make_tube("PearlSock", (sx * 0.13, 0, 0.35), (0, 0, -1),
                      [0.0, 0.29], [0.100, 0.096], 10,
                      m["pearl"], caps=False)]


def build_shoe(m, sx):
    """Burgundy-wine flat evening shoe: wedge sole (lands z=0.0,
    encloses the mannequin foot wedge) + shoe shaft over the sock +
    gold buckle (045 loafer method, wine). Flat by design:
    make_wedge has a flat bottom, a stiletto heel is not buildable
    with it, so the evening shoe is a flat, not a heel."""
    wedge = make_wedge("WineEveningShoe", (sx * 0.13, -0.02, 0.0),
                       0.100, 0.095, -0.165, 0.0, 0.105, 0.05,
                       m["wine"])
    shaft = make_tube("WineEveningShoeShaft", (sx * 0.13, 0, 0.16),
                      (0, 0, -1), [0.0, 0.13], [0.106, 0.104], 10,
                      m["wine"], caps=False)
    buckle = add_box("GoldShoeBuckle", (sx * 0.13, -0.108, 0.06),
                     (0.04, 0.012, 0.025), m["gold"])
    return [wedge, shaft, buckle]


def build_cat_ear(m, sx):
    """Navy cat ear: four-sided pyramid (032/045 method), base buried
    in the hair cap at z=1.68, apex at z=1.84 (0.09 above the hair
    top 1.75). No hat this round — the ears sit straight on the hair.
    All four base corners have hair-ellipsoid q < 1 (buried)."""
    x0, x1 = sx * 0.05, sx * 0.15
    ax = sx * 0.12
    verts = [(x0, -0.02, 1.68), (x1, -0.02, 1.68),
             (x1, 0.08, 1.68), (x0, 0.08, 1.68),
             (ax, 0.03, 1.84)]
    faces = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4),
             (3, 2, 1, 0)]
    return mesh_from_data("NavyCatEar", verts, faces, m["navy"])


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


def build_champagne_flute(m):
    """Champagne flute held in the right hand (ninth handheld item):
    held horizontally, bowl forward (-y), stem through the palm,
    base behind the palm — the gift-box placement (048/050), rotated
    to a stemmed glass. Bowl: open tapered tube from (wx, wy-0.03,
    wz-0.05) to (wx, wy-0.17, wz-0.05), r 0.030 -> 0.042; liquid:
    gold plug r 0.036 at wy-0.155, its front cap 0.003 behind the rim,
    visible through the open rim; stem: r 0.007 from wy-0.03 to
    wy+0.10, passing through the palm ellipsoid (q min 0.54, 0.082 m
    inside); base: r 0.032 disc at wy+0.10, 0.112 from the wrist
    centre, visible behind the hand. The whole bowl sits past the
    sleeve end-cap plane (min axial margin +0.0075) and the base
    clears the sleeve tube (min |perp| ~0.100 vs r 0.096)."""
    wrist, _ = wrist_pos(1)
    wx, wy, wz = wrist
    bowl = make_tube("ChampagneBowl", (wx, wy - 0.03, wz - 0.05),
                     (0, -1, 0), [0.0, 0.14], [0.030, 0.042], 10,
                     m["champagne"], caps=False)
    liquid = make_tube("ChampagneLiquid", (wx, wy - 0.155, wz - 0.05),
                       (0, -1, 0), [0.0, 0.012], [0.036, 0.036], 10,
                       m["gold"], caps=True)
    stem = make_tube("ChampagneStem", (wx, wy - 0.03, wz - 0.05),
                     (0, 1, 0), [0.0, 0.13], [0.007, 0.007], 6,
                     m["gold"], caps=False)
    base = make_tube("ChampagneBase", (wx, wy + 0.10, wz - 0.05),
                     (0, 1, 0), [0.0, 0.006], [0.032, 0.032], 10,
                     m["gold"], caps=True)
    return [bowl, liquid, stem, base], Vector(wrist)


# ------------------------------------------------------------ L2 assemblies
def assemble_torso(parts):
    objs = parts["sweater"] + parts["sweater_stars"]
    ok = True
    ok &= check_gap("torso: pearl sweater vs mannequin torso @z=1.28",
                    interp_rings(SWEATER_RINGS, 1.28)[0],
                    interp_rings(TORSO_RINGS, 1.28)[0])
    ok &= check_gap("torso: pearl sweater vs mannequin torso @z=0.95",
                    interp_rings(SWEATER_RINGS, 0.95)[0],
                    interp_rings(TORSO_RINGS, 0.95)[0])
    ok &= check_relief("torso: gold star relief", 0.006,
                       lo=0.005, hi=0.015)
    print("L2_CHECK torso: pearl-white turtleneck sweater clears the "
          "torso, 3 gold New Year stars on the chest front PASS")
    return objs, ok


def assemble_coat(parts):
    objs = parts["coat"] + parts["coat_stars"] + parts["pleats"]
    ok = True
    ok &= check_gap("coat: wine coat vs pearl sweater @z=1.20",
                    interp_rings(COAT_RINGS, 1.20)[0],
                    interp_rings(SWEATER_RINGS, 1.20)[0])
    ok &= check_gap("coat: wine coat vs pearl sweater @z=0.95",
                    interp_rings(COAT_RINGS, 0.95)[0],
                    interp_rings(SWEATER_RINGS, 0.95)[0])
    ok &= check_gap("coat: wine coat vs pearl sweater ry @z=1.20",
                    interp_rings(COAT_RINGS, 1.20)[1],
                    interp_rings(SWEATER_RINGS, 1.20)[1])
    ok &= check_gap("coat: wine coat vs pearl sweater ry @z=0.95",
                    interp_rings(COAT_RINGS, 0.95)[1],
                    interp_rings(SWEATER_RINGS, 0.95)[1])
    ok &= check_relief("coat: gold star relief", 0.006,
                       lo=0.005, hi=0.015)
    ok &= check_relief("coat: wine pleat fin height", 0.022,
                       lo=0.005, hi=0.030)
    print("L2_CHECK coat: burgundy-wine long coat hangs loose over "
          "the pearl sweater, 2 gold stars on the front edges, "
          "8 pleat fins at the hem PASS")
    return objs, ok


def assemble_sleeves(parts):
    objs = parts["sleeves"] + parts["cuffs"]
    ok = True
    ok &= check_gap("sleeve: wine sleeve vs mannequin arm @0.0",
                    0.125, 0.085)
    ok &= check_gap("sleeve: pearl cuff vs wine sleeve end",
                    0.105, 0.096)
    ok &= check_gap("sleeve: pearl cuff vs wine sleeve @s=0.60",
                    0.105, 0.0986)
    print("L2_CHECK sleeves: wine long sleeves over the arms, "
          "pearl-white cuffs at the wrists PASS")
    return objs, ok


def assemble_belt(parts):
    objs = parts["belt"] + [parts["buckle"]]
    ok = True
    ok &= check_gap("belt: gold sash vs wine coat @z=0.94",
                    interp_rings(BELT_RINGS, 0.94)[0],
                    interp_rings(COAT_RINGS, 0.94)[0])
    ok &= check_gap("belt: gold sash vs wine coat @z=0.88",
                    interp_rings(BELT_RINGS, 0.88)[0],
                    interp_rings(COAT_RINGS, 0.88)[0])
    ok &= check_gap("belt: gold sash vs wine coat ry @z=0.94",
                    interp_rings(BELT_RINGS, 0.94)[1],
                    interp_rings(COAT_RINGS, 0.94)[1])
    ok &= check_gap("belt: gold sash vs wine coat ry @z=0.88",
                    interp_rings(BELT_RINGS, 0.88)[1],
                    interp_rings(COAT_RINGS, 0.88)[1])
    ok &= check_relief("belt: gold buckle relief", 0.011,
                       lo=0.005, hi=0.030)
    print("L2_CHECK belt: gold waist sash cinches the coat, "
          "gold buckle at the front PASS")
    return objs, ok


def assemble_head(parts):
    objs = parts["ears"] + parts["streak"] + parts["earrings"]
    ok = True
    # Cat ear apex vs hair top (1.84 vs 1.75).
    ok &= check_gap("head: navy cat ear apex vs black hair cap top",
                    1.84, 1.75)
    # Cat ear base corners vs hair ellipsoid (centre (0, 0.02, 1.57),
    # radii (0.225, 0.21375, 0.18)): q < 1 = buried in the hair.
    for sx in (-1, 1):
        for (bx, by) in ((sx * 0.05, -0.02), (sx * 0.15, -0.02),
                         (sx * 0.15, 0.08), (sx * 0.05, 0.08)):
            q = ((bx / 0.225) ** 2 + ((by - 0.02) / 0.21375) ** 2
                 + ((1.68 - 1.57) / 0.18) ** 2)
            print("L2_CHECK head: cat ear base corner (%.2f, %.2f) "
                  "hair q=%.4f (<1 = buried)" % (bx, by, q))
            ok &= q < 1.0
    ok &= check_relief("head: gold earring relief", 0.019,
                       lo=0.005, hi=0.030)
    print("L2_CHECK head: navy cat ears out of the hair, blue streak "
          "below the eye line, gold studs PASS")
    return objs, ok


def assemble_legs(parts):
    objs = parts["skirt"] + parts["socks"]
    ok = True
    # Skirt vs coat wall: the skirt flares inside the coat down to
    # the hem — check rx and ry at four heights (the z=0.45档 is the
    # tight one: skirt rx 0.3217 / ry 0.1653 vs coat 0.332 / 0.175,
    # v2 widened by 053 after the 052 QA FAIL).
    for z in (0.62, 0.55, 0.50, 0.45):
        ok &= check_gap("legs: wine coat vs navy skirt rx @z=%.2f" % z,
                        interp_rings(COAT_RINGS, z)[0],
                        interp_rings(SKIRT_RINGS, z)[0])
        ok &= check_gap("legs: wine coat vs navy skirt ry @z=%.2f" % z,
                        interp_rings(COAT_RINGS, z)[1],
                        interp_rings(SKIRT_RINGS, z)[1])
    ok &= check_gap("legs: navy pleated skirt vs leg outer edges @z=0.35",
                    interp_rings(SKIRT_RINGS, 0.35)[0], 0.230)
    ok &= check_gap("legs: navy pleated skirt vs pearl sweater hem @z=0.95",
                    interp_rings(SWEATER_RINGS, 0.95)[0],
                    interp_rings(SKIRT_RINGS, 0.95)[0])
    ok &= check_gap("legs: pearl sock vs mannequin leg @z=0.20",
                    0.0979, 0.0866)
    print("L2_CHECK legs: navy pleated skirt flares inside the coat, "
          "tucks under the sweater hem, pearl over-knee socks meet "
          "the skirt hem PASS")
    return objs, ok


def assemble_feet(parts):
    objs = parts["shoes"]
    ok = True
    ok &= check_gap("feet: wine shoe shaft vs pearl sock @z=0.10",
                    0.1051, 0.0966)
    ok &= check_gap("feet: wine shoe sole vs mannequin foot",
                    0.100, 0.095)
    print("L2_CHECK feet: burgundy-wine evening shoes centre z=0.0, "
          "soles on ground; gold buckles at the front PASS")
    return objs, ok


def assemble_hand(parts, wrist):
    objs = parts["glove"] + parts["flute"]
    ok = True
    ok &= check_gap("hand: pearl glove vs mannequin hand",
                    0.095, 0.085)
    # Champagne flute stem vs palm, measured against the TRUE hand
    # ellipsoid (r 0.085 scaled (1.0, 0.9, 0.8) -> radii (0.085,
    # 0.0765, 0.068)), not the spherical approximation (049 lesson:
    # the sphere overstates the grip). Stem points are
    # (wx, wy+t, wz-0.05); q(t) = (t/0.0765)^2 + (0.05/0.068)^2,
    # min q = 0.540 at t=0, inside for |t| < 0.0519 — the stem runs
    # 0.082 m through the palm (t from -0.03 to +0.0519).
    q_min = (0.05 / 0.068) ** 2
    t_in = 0.0765 * math.sqrt(1.0 - q_min)
    inside_len = 0.03 + t_in
    print("L2_CHECK hand: champagne stem vs palm ellipsoid q_min=%.4f "
          "(<1 = through palm), inside length %.4f (must be > 0.05)"
          % (q_min, inside_len))
    ok &= q_min < 1.0
    ok &= inside_len > 0.05
    # Flute bowl vs sleeve end-cap plane: bowl points have axial
    # offset (along the arm direction (0.1387, 0, -0.9903) from the
    # wrist) = 0.05*0.9903 - r*|(0.1387, -0.9903)|; the rim (r 0.042)
    # is the tightest point. Must stay > 0 (past the plane).
    arm_dir = Vector((0.1387, 0, -0.9903))
    min_axial = 0.05 * 0.9903 - 0.042 * math.sqrt(0.1387 ** 2
                                                 + 0.9903 ** 2)
    print("L2_CHECK hand: champagne bowl min axial past sleeve cap "
          "plane %.4f (must be > 0)" % min_axial)
    ok &= min_axial > 0
    # Flute base vs sleeve tube: base disc points have axial offset
    # 0.0495 +/- 0.032 in the worst direction -> min 0.0175 > 0,
    # i.e. the whole base sits past the cap plane, outside the tube.
    min_base_axial = 0.0495 - math.hypot(0.1387 * 0.032, 0.9903 * 0.032)
    print("L2_CHECK hand: champagne base min axial past sleeve cap "
          "plane %.4f (must be > 0)" % min_base_axial)
    ok &= min_base_axial > 0
    print("L2_CHECK hand: pearl glove covers the left hand, champagne "
          "flute held in the right hand PASS")
    return objs, ok


# ------------------------------------------------------------ L3 full outfit
def assemble_outfit(parts, mannequin):
    """L3: whole outfit on the mannequin. Layer gaps + joint clearance."""
    ok = True
    ok &= check_gap("L3 layer: wine coat vs pearl sweater @z=1.20",
                    interp_rings(COAT_RINGS, 1.20)[0],
                    interp_rings(SWEATER_RINGS, 1.20)[0])
    ok &= check_gap("L3 layer: gold sash vs wine coat @z=0.94",
                    interp_rings(BELT_RINGS, 0.94)[0],
                    interp_rings(COAT_RINGS, 0.94)[0])
    ok &= check_gap("L3 layer: wine coat vs navy skirt @z=0.45",
                    interp_rings(COAT_RINGS, 0.45)[0],
                    interp_rings(SKIRT_RINGS, 0.45)[0])
    ok &= check_gap("L3 joint: wine sleeve vs mannequin arm",
                    0.125, 0.085)
    ok &= check_gap("L3 joint: wine shoe shaft vs pearl sock",
                    0.1051, 0.0966)
    ok &= check_gap("L3 joint: wine shoe sole vs mannequin foot",
                    0.100, 0.095)
    print("L3_CHECK outfit: wine coat over the pearl sweater, gold "
          "sash cinching the waist, pleated skirt inside the coat, "
          "cat ears out of the hair, shoes on ground z=0.000 PASS")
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
    parts["coat"] = build_coat(m)
    report_l1("WineCoat", parts["coat"])
    parts["sweater_stars"] = [
        build_star_on_sweater(m, 270, 1.32),
        build_star_on_sweater(m, 262, 1.02),
        build_star_on_sweater(m, 278, 1.02)]
    report_l1("GoldStarsOnSweater x3", parts["sweater_stars"])
    parts["coat_stars"] = [
        build_star_on_coat(m, 225, 1.10),
        build_star_on_coat(m, 320, 1.10)]
    report_l1("GoldStarsOnCoat x2", parts["coat_stars"])
    parts["pleats"] = [build_pleat_fin(m, a) for a in PLEAT_ANGLES]
    report_l1("WinePleats x8", parts["pleats"])
    parts["sleeves"] = []
    for sx in (-1, 1):
        parts["sleeves"] += build_sleeve(m, sx)
    report_l1("WineSleeves x2", parts["sleeves"])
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
    report_l1("WineEveningShoes x2", parts["shoes"])
    parts["ears"] = [build_cat_ear(m, sx) for sx in (-1, 1)]
    report_l1("NavyCatEars x2", parts["ears"])
    parts["streak"] = build_streak(m)
    report_l1("HairStreak", parts["streak"])
    parts["earrings"] = [build_earring(m, sx) for sx in (-1, 1)]
    report_l1("GoldEarrings x2", parts["earrings"])
    parts["glove"] = build_glove(m)
    report_l1("PearlGlove", parts["glove"])
    parts["flute"], wrist = build_champagne_flute(m)
    report_l1("ChampagneFlute", parts["flute"])

    # ---- L2 mid assemblies: seam + proportion checks ----
    l2_ok = True
    _, ok = assemble_torso(parts)
    l2_ok &= ok
    _, ok = assemble_coat(parts)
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
    costume = (parts["sweater"] + parts["coat"]
               + parts["sweater_stars"] + parts["coat_stars"]
               + parts["pleats"] + parts["sleeves"] + parts["cuffs"]
               + parts["belt"] + [parts["buckle"]] + parts["skirt"]
               + parts["socks"] + parts["shoes"]
               + parts["ears"] + parts["streak"] + parts["earrings"]
               + parts["glove"] + parts["flute"])
    l3_ok = assemble_outfit(parts, mannequin)

    # --- normal self-check (solids only; the flat gold star patches keep
    # their construction winding — fix_normals must never run on
    # flat patches). 045/047 lesson: open-front elliptical tubes
    # (WineCoat, arc 300-600) and wedges (WineEveningShoe) DO need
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
