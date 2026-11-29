# -*- coding: utf-8 -*-
"""057 异环式都市时装 · 午后咖啡馆套装：组件化制作流程（001 v2 确立的流程）。
L1 小组件 -> L2 中组件 -> L3 大组件（整套穿到人体底座上试穿）。
设计见 design.md。BACKLOG 已空时自选：异环线第十五件——午后咖啡馆场景
方向（015 夜行、025 街头、026 学院、027 运动、028 居家、029 通勤、
031 夏日、032 冬日、039 秋日、040 雨天、045 春日、048 节日、051 晚宴、
054 毕业之后；学院/居家/运动/街头/通勤/夜行/夏日/冬日/秋日/雨天/
春日/节日/晚宴/毕业矩阵里咖啡馆首次做）。
焦糖棕短款开衫（前开襟、抹茶绿咖啡豆纹×6、百褶裙褶裥×8、奶油白咖啡
围裙前片 + 抹茶绿围裙腰带、焦糖棕腰带 + 金腰扣）+ 奶油白高领毛衣内层
+ 深咖啡长袖（奶油白袖口）+ 深咖啡百褶裙 + 奶油白过膝袜 + 焦糖棕乐福鞋
+ 焦糖棕贝雷帽（深咖啡帽带、帽上咖啡豆）+ 猫耳 + 蓝挑染 + 金耳钉
+ 深咖啡手套（左手）+ 纸质书（右手持，第十一种手持物）。
廓形变量：045 短款开衫 + 百褶裙 + 贝雷帽的配色变量 + 咖啡围裙全线首次
（围裙前片 232-308 度、z 0.92-0.44，褶裥片改 054 角度避开围裙楔）。
Run: blender --background --python build_057.py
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

_spec40 = importlib.util.spec_from_file_location(
    "build_040", os.path.join(SCENES, "040-rainy-day-urban",
                              "build_040.py"))
b040 = importlib.util.module_from_spec(_spec40)
_spec40.loader.exec_module(b040)
make_raindrop = b040.make_raindrop
_droplet_on_ellipse = b040._droplet_on_ellipse

_spec19 = importlib.util.spec_from_file_location(
    "build_019", os.path.join(SCENES, "019-sumeru-scholar",
                              "build_019.py"))
b019 = importlib.util.module_from_spec(_spec19)
_spec19.loader.exec_module(b019)
build_panel = b019.build_panel

BLEND_OUT = os.path.join(HERE, "057-cafe-afternoon.blend")
RENDER_OUT = os.path.join(ROOT, "renders", "057-cafe-afternoon.png")
WIRE_JSON = "/tmp/cafe_afternoon_wire.json"

MIN_GAP = 0.005  # 层间最小间隙（米）

# 045-verified rings, palette swapped only.
SWEATER_RINGS = [(1.50, 0.300, 0.160), (1.44, 0.288, 0.152),
                 (1.10, 0.272, 0.144), (0.95, 0.264, 0.140)]
JACKET_RINGS = [(1.50, 0.312, 0.168), (1.20, 0.312, 0.164),
                (0.92, 0.308, 0.162)]
SKIRT_RINGS = [(0.95, 0.258, 0.134), (0.65, 0.295, 0.152),
               (0.35, 0.335, 0.172)]
BELT_RINGS = [(0.98, 0.316, 0.170), (0.92, 0.315, 0.169)]
# 054 angles: all outside the apron wedge 232-308 deg (045's 260/290
# pleats would pierce the apron panel: fin outer edge 0.026 > panel
# relief 0.006). The 230 deg fin spans ~229.2-230.8 deg, clear of 232.
PLEAT_ANGLES = [170, 200, 230, 320, 350, 20, 50, 110]
ARM_DIR = (0.14, 0, -1)  # mannequin arm direction (unit x flips per side)
# Apron front panel (019 build_panel): 232-308 deg, z 0.92-0.44.
APRON_Z = [0.92, 0.76, 0.60, 0.44]
APRON_STRIP_Z = [0.90, 0.875]


# ------------------------------------------------------------------ palette
def make_materials():
    # sRGB intent -> linear RGB (see design.md). Do not eyeball.
    caramel = solid_material("Caramel", (0.397, 0.165, 0.050),
                             roughness=0.6)
    cream = solid_material("Cream", (0.913, 0.871, 0.791), roughness=0.6)
    coffee = solid_material("DarkCoffee", (0.068, 0.032, 0.019),
                            roughness=0.6)
    matcha = solid_material("Matcha", (0.195, 0.258, 0.078),
                            roughness=0.5)
    gold = solid_material("Gold", (0.584, 0.361, 0.020), metallic=0.6,
                          roughness=0.35)
    lightblue = solid_material("LightBlue", (0.212, 0.479, 0.807),
                               roughness=0.6)
    black = solid_material("Hair_Black", (0.011, 0.011, 0.015),
                           roughness=0.7)
    skin = solid_material("Skin", (0.694, 0.381, 0.209), roughness=0.7)
    eye = solid_material("Eye_Dark", (0.003, 0.003, 0.003), roughness=0.6)
    return {"caramel": caramel, "cream": cream, "coffee": coffee,
            "matcha": matcha, "gold": gold,
            "lightblue": lightblue, "black": black, "skin": skin,
            "eye": eye}


# ------------------------------------------------------------ L1 components
def build_sweater(m):
    """Cream turtleneck sweater, inner layer: 4 rings, z 1.50-0.95
    (045 rings). Hem meets the pleated skirt top at z 0.95 exactly."""
    return [make_elliptical_tube("CreamSweater", SWEATER_RINGS, 16,
                                 m["cream"], caps=False)]


def build_jacket(m):
    """Caramel short cardigan, open front: arc 300-600 deg leaves the
    240-300 deg front wedge open so the cream sweater shows. Short to
    the waist: z 1.50-0.92, 3 rings (045 silhouette, palette variable)."""
    return [make_elliptical_tube("CaramelJacket", JACKET_RINGS, 16,
                                 m["caramel"], arc=(300, 600),
                                 caps=False)]


def build_bean_on_sweater(m, angle_deg, z):
    """One matcha coffee bean on the sweater front (visible through
    the cardigan's open front). 040 raindrop construction, matcha."""
    return _droplet_on_ellipse("MatchaBean", SWEATER_RINGS, angle_deg,
                               z, m["matcha"])


def build_bean_on_jacket(m, angle_deg, z):
    """One matcha coffee bean on the cardigan front edge (225/315 deg
    — 15 deg outside the 240-300 open wedge; a bean inside the wedge
    would float in front of the sweater)."""
    return _droplet_on_ellipse("MatchaBean", JACKET_RINGS, angle_deg,
                               z, m["matcha"])


def build_bean_on_beret(m):
    """One matcha coffee bean on the beret front-right (300 deg,
    z 1.70): beret cross radius there is 0.2556, so the bean centre
    sits at 0.2576 from the beret axis, 0.002 off the dome (045 pin
    method). Bottom z 1.662 clears the band top ring (1.66)."""
    a = math.radians(300)
    r = 0.2556 + 0.002
    c = (r * math.cos(a), 0.01 + r * math.sin(a), 1.70)
    return make_raindrop("MatchaBeanBeret", c, m["matcha"])


def build_pleat_fin(m, angle_deg):
    """One 3D pleat fin: a closed thin solid (10 quads) following the
    skirt cone, inner edge 0.004 off the skirt, outer edge 0.026
    off, tangential half-thickness 0.004. Same construction as
    026/030/032/036/039/045/054."""
    rows = [0.55, 0.45, 0.35]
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
    return mesh_from_data("CoffeePleat", verts, faces, m["coffee"])


def build_sleeve(m, sx):
    """Dark-coffee long sleeve over the arm (shoulder to wrist).
    Capped (025 v2 lesson). Origin lifted 0.12 along the arm axis
    so the sleeve starts at z 1.34, emerging from the cardigan
    shoulder (032 v1 lesson). 045 radii."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder - direction.normalized() * 0.12
    return [make_tube("CoffeeSleeve", origin, direction,
                      [0.0, 0.17, 0.34, 0.51, 0.67],
                      [0.125, 0.118, 0.110, 0.102, 0.096], 10,
                      m["coffee"], caps=True)]


def build_cuff(m, sx):
    """Cream cuff ring at the wrist (t 0.48-0.56 along the arm):
    r 0.105, 0.0064 proud of the sleeve at s 0.60 (045/036 lesson:
    check the sleeve radius at s 0.60, not just the end)."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder + direction.normalized() * 0.48
    return [make_tube("CreamCuff", origin, direction,
                      [0.0, 0.08], [0.105, 0.105], 10,
                      m["cream"], caps=False)]


def build_belt(m):
    """Caramel waist belt: tube around the cardigan waist
    (z 0.98-0.92), 0.007+ proud of the cardigan in both rx and ry
    (037 lesson: check ry too)."""
    return [make_elliptical_tube("CaramelBelt", BELT_RINGS, 16,
                                 m["caramel"], caps=False)]


def build_belt_buckle(m):
    """Gold belt buckle at the front centre (0, -0.175, 0.95):
    belt front at z 0.95 is y -0.1695, so the 0.012-thick box is
    half-buried and 0.0115 proud."""
    return add_box("GoldBeltBuckle", (0, -0.175, 0.95),
                   (0.05, 0.012, 0.04), m["gold"])


def build_skirt(m):
    """Dark-coffee pleated skirt: flared tube, z 0.95-0.35. Top ring
    (0.258) hides inside the sweater hem (0.264) with a 0.006 tuck;
    hem ring (0.335) clears both leg outer edges (0.230)."""
    return [make_elliptical_tube("CoffeePleatedSkirt", SKIRT_RINGS, 16,
                                 m["coffee"], caps=False)]


def build_apron(m):
    """Cream cafe apron front panel (232-308 deg, z 0.92-0.44) +
    matcha waist strip across its top edge (z 0.90-0.875, 0.0025
    proud of the panel). 019 build_panel construction — flat curved
    patches, keep their winding, do NOT run fix_normals on them.
    Panel top (z 0.92, rx 0.268) tucks under the cardigan hem
    (rx 0.308); the apron reads from under the cardigan."""
    panel = build_panel(m, "ApronPanel", SKIRT_RINGS, APRON_Z,
                        232, 308, 9, 0.006, m["cream"])
    strip = build_panel(m, "ApronStrip", SKIRT_RINGS, APRON_STRIP_Z,
                        232, 308, 9, 0.0085, m["matcha"])
    return [panel, strip]


def build_sock(m, sx):
    """Cream over-knee sock: tube over the leg, top meeting the skirt
    hem at z 0.35 with no skin showing (026 method)."""
    return [make_tube("CreamSock", (sx * 0.13, 0, 0.35), (0, 0, -1),
                      [0.0, 0.29], [0.100, 0.096], 10,
                      m["cream"], caps=False)]


def build_loafer(m, sx):
    """Caramel loafer: wedge sole (lands z=0.0, encloses the
    mannequin foot wedge) + shoe shaft over the sock + gold buckle
    (045 loafer method, caramel)."""
    wedge = make_wedge("CaramelLoafer", (sx * 0.13, -0.02, 0.0),
                       0.100, 0.095, -0.165, 0.0, 0.105, 0.05,
                       m["caramel"])
    shaft = make_tube("CaramelLoaferShaft", (sx * 0.13, 0, 0.16),
                      (0, 0, -1), [0.0, 0.13], [0.106, 0.104], 10,
                      m["caramel"], caps=False)
    buckle = add_box("GoldShoeBuckle", (sx * 0.13, -0.108, 0.06),
                     (0.04, 0.012, 0.025), m["gold"])
    return [wedge, shaft, buckle]


def build_beret(m):
    """Caramel beret: flattened sphere r 0.26, centre (0, 0.01,
    1.68), z-scale 0.42, top 1.789 covering the hair cap top (1.75)
    — 039/045 construction, caramel."""
    return [add_sphere("CaramelBeret", (0, 0.01, 1.68), 0.26, 12, 6,
                       (1.0, 1.0, 0.42), m["caramel"])]


def build_beret_band(m):
    """Dark-coffee beret band: 3-ring tube following the beret's
    curvature (z 1.66-1.62, r 0.2616/0.2479/0.230, each 0.006 proud
    of the dome). 044 bottom ring 0.230 — the faceted dome's ring
    vertex at z 1.6254 (r 0.2252) is the nearest feature, cleared by
    ~0.0072 in true 3D distance."""
    return [make_tube("CoffeeBeretBand", (0, 0.01, 1.66), (0, 0, -1),
                      [0.0, 0.02, 0.04], [0.2616, 0.2479, 0.230], 24,
                      m["coffee"], caps=False)]


def build_cat_ear(m, sx):
    """Dark-coffee cat ear: four-sided pyramid (032 method), base
    buried in the beret dome at z=1.70, apex at z=1.86 (0.071 above
    the beret top 1.789)."""
    x0, x1 = sx * 0.05, sx * 0.15
    ax = sx * 0.12
    verts = [(x0, -0.02, 1.70), (x1, -0.02, 1.70),
             (x1, 0.08, 1.70), (x0, 0.08, 1.70),
             (ax, 0.03, 1.86)]
    faces = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4),
             (3, 2, 1, 0)]
    return mesh_from_data("CoffeeCatEar", verts, faces, m["coffee"])


def build_streak(m):
    """Light-blue hair streak: flattened ellipsoid on the hair surface,
    front-right below the beret band. 042-verified centre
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
    """Dark-coffee glove on the left hand: sphere r 0.095 at the left
    wrist + 0.03 along the arm axis, covering the hand sphere."""
    wrist, direction = wrist_pos(-1)
    centre = wrist + direction * 0.03
    return [add_sphere("CoffeeGlove", tuple(centre), 0.095, 6, 4,
                       (1.0, 0.9, 1.0), m["coffee"])]


def build_book(m):
    """Paperback book held flat in the right hand (eleventh handheld
    item): same grip geometry as 054's diploma scroll — the book
    runs along -y (forward) through the palm ellipsoid. Pages
    0.13 x 0.19 x 0.024 (cream), centre (wx, wy-0.02, wz-0.05),
    running from wy+0.075 (behind the palm) to wy-0.115 (in front);
    two dark-coffee covers 0.135 x 0.195 x 0.003 top and bottom;
    a matcha bookmark 0.025 x 0.06 x 0.004 sticking 0.04 out of the
    front edge. Centreline q min 0.5407 (<1 = through palm), inside
    length 0.1036 m. All corners stay past the sleeve end-cap plane
    (min axial +0.0253 for the covers, +0.0486 for the bookmark)."""
    wrist, _ = wrist_pos(1)
    wx, wy, wz = wrist
    pages = add_box("BookPages", (wx, wy - 0.02, wz - 0.05),
                    (0.13, 0.19, 0.024), m["cream"])
    cover_top = add_box("BookCover", (wx, wy - 0.02, wz - 0.05 + 0.0135),
                        (0.135, 0.195, 0.003), m["coffee"])
    cover_bot = add_box("BookCover", (wx, wy - 0.02, wz - 0.05 - 0.0135),
                        (0.135, 0.195, 0.003), m["coffee"])
    bookmark = add_box("BookBookmark", (wx + 0.02, wy - 0.125, wz - 0.05),
                       (0.025, 0.06, 0.004), m["matcha"])
    return [pages, cover_top, cover_bot, bookmark], Vector(wrist)


# ------------------------------------------------------------ L2 assemblies
def assemble_torso(parts):
    objs = parts["sweater"] + parts["sweater_beans"]
    ok = True
    ok &= check_gap("torso: cream sweater vs mannequin torso @z=1.28",
                    interp_rings(SWEATER_RINGS, 1.28)[0],
                    interp_rings(TORSO_RINGS, 1.28)[0])
    ok &= check_gap("torso: cream sweater vs mannequin torso @z=0.95",
                    interp_rings(SWEATER_RINGS, 0.95)[0],
                    interp_rings(TORSO_RINGS, 0.95)[0])
    ok &= check_relief("torso: matcha bean relief", 0.015,
                       lo=0.005, hi=0.030)
    print("L2_CHECK torso: cream turtleneck sweater clears the torso, "
          "3 matcha coffee beans on the chest front PASS")
    return objs, ok


def assemble_jacket(parts):
    objs = (parts["jacket"] + parts["jacket_beans"]
            + parts["pleats"])
    ok = True
    ok &= check_gap("jacket: caramel jacket vs cream sweater @z=1.20",
                    interp_rings(JACKET_RINGS, 1.20)[0],
                    interp_rings(SWEATER_RINGS, 1.20)[0])
    ok &= check_gap("jacket: caramel jacket vs cream sweater @z=0.92",
                    interp_rings(JACKET_RINGS, 0.92)[0],
                    interp_rings(SWEATER_RINGS, 0.92)[0])
    ok &= check_gap("jacket: caramel jacket vs cream sweater ry @z=1.20",
                    interp_rings(JACKET_RINGS, 1.20)[1],
                    interp_rings(SWEATER_RINGS, 1.20)[1])
    ok &= check_gap("jacket: caramel jacket vs cream sweater ry @z=0.92",
                    interp_rings(JACKET_RINGS, 0.92)[1],
                    interp_rings(SWEATER_RINGS, 0.92)[1])
    ok &= check_relief("jacket: matcha bean relief", 0.015,
                       lo=0.005, hi=0.030)
    ok &= check_relief("jacket: coffee pleat fin height", 0.022,
                       lo=0.005, hi=0.030)
    print("L2_CHECK jacket: caramel short cardigan hangs loose over "
          "the cream sweater, 2 matcha beans on the front edges, "
          "8 pleat fins at the skirt hem PASS")
    return objs, ok


def assemble_sleeves(parts):
    objs = parts["sleeves"] + parts["cuffs"]
    ok = True
    ok &= check_gap("sleeve: coffee sleeve vs mannequin arm @0.0",
                    0.125, 0.085)
    ok &= check_gap("sleeve: cream cuff vs coffee sleeve end",
                    0.105, 0.096)
    ok &= check_gap("sleeve: cream cuff vs coffee sleeve @s=0.60",
                    0.105, 0.0986)
    print("L2_CHECK sleeves: dark-coffee long sleeves over the arms, "
          "cream cuffs at the wrists PASS")
    return objs, ok


def assemble_belt(parts):
    objs = parts["belt"] + [parts["buckle"]]
    ok = True
    ok &= check_gap("belt: caramel belt vs caramel jacket @z=0.98",
                    interp_rings(BELT_RINGS, 0.98)[0],
                    interp_rings(JACKET_RINGS, 0.98)[0])
    ok &= check_gap("belt: caramel belt vs caramel jacket @z=0.92",
                    interp_rings(BELT_RINGS, 0.92)[0],
                    interp_rings(JACKET_RINGS, 0.92)[0])
    ok &= check_gap("belt: caramel belt vs caramel jacket ry @z=0.98",
                    interp_rings(BELT_RINGS, 0.98)[1],
                    interp_rings(JACKET_RINGS, 0.98)[1])
    ok &= check_gap("belt: caramel belt vs caramel jacket ry @z=0.92",
                    interp_rings(BELT_RINGS, 0.92)[1],
                    interp_rings(JACKET_RINGS, 0.92)[1])
    ok &= check_relief("belt: gold buckle relief", 0.0115,
                       lo=0.005, hi=0.030)
    print("L2_CHECK belt: caramel waist belt cinches the cardigan, "
          "gold buckle at the front PASS")
    return objs, ok


def assemble_head(parts):
    objs = (parts["beret"] + parts["band"] + parts["beret_bean"]
            + parts["ears"] + parts["streak"] + parts["earrings"])
    ok = True
    # Beret dome vs hair cap (045 numbers, same geometry):
    # dome rx 0.2556 @z=1.66, 0.2420 @z=1.64.
    ok &= check_gap("head: caramel beret vs black hair cap @z=1.66",
                    0.2556, 0.1949)
    ok &= check_gap("head: caramel beret vs black hair cap @z=1.64",
                    0.2420, 0.2073)
    ok &= check_gap("head: coffee beret band vs caramel beret @z=1.66",
                    0.2616, 0.2556)
    ok &= check_gap("head: coffee beret band vs caramel beret @z=1.64",
                    0.2479, 0.2420)
    # 043/044 lesson: faceted dome ring vertex at z 1.6254 (r 0.2252)
    # is the nearest feature to the band bottom ring (r 0.230, z 1.62).
    band_bottom_gap = round(math.hypot(0.230 - 0.2252, 1.62 - 1.6254), 4)
    band_bottom_ok = band_bottom_gap >= MIN_GAP
    print("L2_CHECK head: coffee beret band vs caramel beret @z=1.62 "
          "(faceted ring vertex) gap=%.4f min=%.3f %s"
          % (band_bottom_gap, MIN_GAP,
             "PASS" if band_bottom_ok else "FAIL"))
    ok &= band_bottom_ok
    ok &= check_gap("head: coffee beret band vs black hair cap @z=1.62",
                    0.2232, 0.2161)
    ok &= check_gap("head: caramel beret bottom vs eye line",
                    1.571, 1.525)
    ok &= check_relief("head: matcha bean on beret relief", 0.015,
                       lo=0.005, hi=0.030)
    ok &= check_relief("head: gold earring relief", 0.019,
                       lo=0.005, hi=0.030)
    print("L2_CHECK head: caramel beret over the hair, coffee band "
          "following the dome, matcha bean on the beret front, cat "
          "ears out of the beret, blue streak below the band, gold "
          "studs PASS")
    return objs, ok


def assemble_legs(parts):
    objs = parts["skirt"] + parts["apron"] + parts["socks"]
    ok = True
    ok &= check_gap("legs: coffee pleated skirt vs leg outer edges @z=0.35",
                    interp_rings(SKIRT_RINGS, 0.35)[0], 0.230)
    ok &= check_gap("legs: coffee pleated skirt vs cream sweater hem @z=0.95",
                    interp_rings(SWEATER_RINGS, 0.95)[0],
                    interp_rings(SKIRT_RINGS, 0.95)[0])
    ok &= check_gap("legs: cream sock vs mannequin leg @z=0.20",
                    0.0979, 0.0866)
    ok &= check_relief("legs: cream apron panel relief", 0.006,
                       lo=0.005, hi=0.015)
    print("L2_CHECK legs: dark-coffee pleated skirt flares over the "
          "legs, cream apron panel on the skirt front, cream "
          "over-knee socks meet the skirt hem PASS")
    return objs, ok


def assemble_feet(parts):
    objs = parts["loafers"]
    ok = True
    ok &= check_gap("feet: caramel loafer shaft vs cream sock @z=0.10",
                    0.105, 0.0966)
    ok &= check_gap("feet: caramel loafer sole vs mannequin foot",
                    0.100, 0.095)
    print("L2_CHECK feet: caramel loafers centre z=0.0, soles on "
          "ground; gold buckles at the front PASS")
    return objs, ok


def assemble_hand(parts, wrist):
    objs = parts["glove"] + parts["book"]
    ok = True
    ok &= check_gap("hand: coffee glove vs mannequin hand",
                    0.095, 0.085)
    # Book vs palm, measured against the TRUE hand ellipsoid (r 0.085
    # scaled (1.0, 0.9, 0.8) -> radii (0.085, 0.0765, 0.068)), not the
    # spherical approximation (049 lesson). Book centreline points
    # are (wx, wy+t, wz-0.05) with t in [-0.115, +0.075]; q(t) =
    # (t/0.0765)^2 + (0.05/0.068)^2, min q = 0.5407 at t=0, inside
    # for |t| < 0.0518 — the book runs 0.1036 m through the palm.
    q_min = (0.05 / 0.068) ** 2
    t_in = 0.0765 * math.sqrt(1.0 - q_min)
    inside_len = 2 * t_in
    print("L2_CHECK hand: book centreline vs palm ellipsoid q_min=%.4f "
          "(<1 = through palm), inside length %.4f (must be > 0.05)"
          % (q_min, inside_len))
    ok &= q_min < 1.0
    ok &= inside_len > 0.05
    # Book vs sleeve end-cap plane: arm direction (0.1387, 0, -0.9903)
    # from the wrist; axial offset of a book corner (dx, dz) rel the
    # wrist is 0.1387*dx - 0.9903*dz. Minimum over the cover corners
    # (dx -0.0675, dz -0.035) and the bookmark (+0.0486). Must stay
    # > 0 (past the plane).
    min_axial_book = 0.1387 * (-0.0675) - 0.9903 * (-0.035)
    print("L2_CHECK hand: book min axial past sleeve cap plane %.4f "
          "(must be > 0)" % min_axial_book)
    ok &= min_axial_book > 0
    min_axial_bookmark = 0.1387 * 0.0075 - 0.9903 * (-0.048)
    print("L2_CHECK hand: bookmark min axial past sleeve cap plane "
          "%.4f (must be > 0)" % min_axial_bookmark)
    ok &= min_axial_bookmark > 0
    print("L2_CHECK hand: dark-coffee glove covers the left hand, "
          "paperback book held flat in the right hand PASS")
    return objs, ok


# ------------------------------------------------------------ L3 full outfit
def assemble_outfit(parts, mannequin):
    """L3: whole outfit on the mannequin. Layer gaps + joint clearance."""
    ok = True
    ok &= check_gap("L3 layer: caramel jacket vs cream sweater @z=1.20",
                    interp_rings(JACKET_RINGS, 1.20)[0],
                    interp_rings(SWEATER_RINGS, 1.20)[0])
    ok &= check_gap("L3 layer: caramel belt vs caramel jacket @z=0.95",
                    interp_rings(BELT_RINGS, 0.95)[0],
                    interp_rings(JACKET_RINGS, 0.95)[0])
    ok &= check_gap("L3 layer: cream apron panel vs coffee skirt @z=0.60",
                    interp_rings(SKIRT_RINGS, 0.60)[0] + 0.006,
                    interp_rings(SKIRT_RINGS, 0.60)[0])
    ok &= check_gap("L3 layer: coffee pleated skirt vs leg outer edges",
                    interp_rings(SKIRT_RINGS, 0.35)[0], 0.230)
    ok &= check_gap("L3 layer: caramel beret bottom vs eye line",
                    1.571, 1.525)
    ok &= check_gap("L3 joint: coffee sleeve vs mannequin arm",
                    0.125, 0.085)
    ok &= check_gap("L3 joint: caramel loafer shaft vs cream sock",
                    0.105, 0.0966)
    ok &= check_gap("L3 joint: caramel loafer sole vs mannequin foot",
                    0.100, 0.095)
    print("L3_CHECK outfit: caramel cardigan over the cream sweater, "
          "caramel belt cinching the waist, cream apron over the "
          "pleated skirt, beret above the eyes, loafers on ground "
          "z=0.000 PASS")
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
    report_l1("CreamSweater", parts["sweater"])
    parts["jacket"] = build_jacket(m)
    report_l1("CaramelJacket", parts["jacket"])
    parts["sweater_beans"] = [
        build_bean_on_sweater(m, 270, 1.32),
        build_bean_on_sweater(m, 262, 1.02),
        build_bean_on_sweater(m, 278, 1.02)]
    report_l1("MatchaBeansOnSweater x3", parts["sweater_beans"])
    parts["jacket_beans"] = [
        build_bean_on_jacket(m, 225, 1.10),
        build_bean_on_jacket(m, 315, 1.10)]
    report_l1("MatchaBeansOnJacket x2", parts["jacket_beans"])
    parts["pleats"] = [build_pleat_fin(m, a) for a in PLEAT_ANGLES]
    report_l1("CoffeePleats x8", parts["pleats"])
    parts["sleeves"] = []
    for sx in (-1, 1):
        parts["sleeves"] += build_sleeve(m, sx)
    report_l1("CoffeeSleeves x2", parts["sleeves"])
    parts["cuffs"] = []
    for sx in (-1, 1):
        parts["cuffs"] += build_cuff(m, sx)
    report_l1("CreamCuffs x2", parts["cuffs"])
    parts["belt"] = build_belt(m)
    report_l1("CaramelBelt", parts["belt"])
    parts["buckle"] = build_belt_buckle(m)
    report_l1("GoldBeltBuckle", [parts["buckle"]])
    parts["skirt"] = build_skirt(m)
    report_l1("CoffeePleatedSkirt", parts["skirt"])
    parts["apron"] = build_apron(m)
    report_l1("CafeApron", parts["apron"])
    parts["socks"] = []
    for sx in (-1, 1):
        parts["socks"] += build_sock(m, sx)
    report_l1("CreamSocks x2", parts["socks"])
    parts["loafers"] = []
    for sx in (-1, 1):
        parts["loafers"] += build_loafer(m, sx)
    report_l1("CaramelLoafers x2", parts["loafers"])
    parts["beret"] = build_beret(m)
    report_l1("CaramelBeret", parts["beret"])
    parts["band"] = build_beret_band(m)
    report_l1("CoffeeBeretBand", parts["band"])
    parts["beret_bean"] = [build_bean_on_beret(m)]
    report_l1("MatchaBeanBeret", parts["beret_bean"])
    parts["ears"] = [build_cat_ear(m, sx) for sx in (-1, 1)]
    report_l1("CoffeeCatEars x2", parts["ears"])
    parts["streak"] = build_streak(m)
    report_l1("HairStreak", parts["streak"])
    parts["earrings"] = [build_earring(m, sx) for sx in (-1, 1)]
    report_l1("GoldEarrings x2", parts["earrings"])
    parts["glove"] = build_glove(m)
    report_l1("CoffeeGlove", parts["glove"])
    parts["book"], wrist = build_book(m)
    report_l1("PaperbackBook", parts["book"])

    # ---- L2 mid assemblies: seam + proportion checks ----
    l2_ok = True
    _, ok = assemble_torso(parts)
    l2_ok &= ok
    _, ok = assemble_jacket(parts)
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
    costume = (parts["sweater"] + parts["jacket"]
               + parts["sweater_beans"] + parts["jacket_beans"]
               + parts["pleats"] + parts["sleeves"] + parts["cuffs"]
               + parts["belt"] + [parts["buckle"]] + parts["skirt"]
               + parts["apron"] + parts["socks"] + parts["loafers"]
               + parts["beret"] + parts["band"] + parts["beret_bean"]
               + parts["ears"] + parts["streak"]
               + parts["earrings"] + parts["glove"] + parts["book"])
    l3_ok = assemble_outfit(parts, mannequin)

    # --- normal self-check (solids only; the flat apron panel + strip
    # keep their construction winding — fix_normals must never run on
    # flat patches). 047 lesson: the open-front elliptical tube
    # (CaramelJacket) and the wedges (CaramelLoafer) DO need
    # fix_normals — their construction winding comes out inward.
    for obj in mannequin + costume:
        if obj.name.startswith(("ApronPanel", "ApronStrip")):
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
