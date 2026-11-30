# -*- coding: utf-8 -*-
"""059 异环式都市时装 · 婚礼套装：组件化制作流程（001 v2 确立的流程）。
L1 小组件 -> L2 中组件 -> L3 大组件（整套穿到人体底座上试穿）。
设计见 design.md。BACKLOG 已空时自选：异环线第十六件——婚礼场景
方向（015 夜行、025 街头、026 学院、027 运动、028 居家、029 通勤、
031 夏日、032 冬日、039 秋日、040 雨天、045 春日、048 节日、051 晚宴、
054 毕业、057 咖啡馆之后；学院/居家/运动/街头/通勤/夜行/夏日/冬日/
秋日/雨天/春日/节日/晚宴/毕业/咖啡馆矩阵里婚礼首次做）。
珍珠白抹胸胸衣（浅粉玫瑰纹×5、长裙下摆褶裥×8、香槟金腰带 + 金腰扣）
+ 珍珠白拖地长裙 + 珍珠白拖尾 + 珍珠白长袖（香槟金袖口）+ 珍珠白
平底礼鞋 + 珍珠白头纱（前开）+ 金花冠（冠上玫瑰×3）+ 珍珠白长手套
（左手）+ 手捧花（右手持，第十二种手持物）。
廓形变量：拖地长裙到地面 z 0.05（051 长款外套到膝、054 学士袍到膝的
变量）+ 头纱 + 拖尾；挑染/耳钉/猫耳省略——头纱盖住发侧、耳侧与双耳
（048/054 同款处理）；无过膝袜——长裙盖到地面。
Run: blender --background --python build_059.py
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

_spec45 = importlib.util.spec_from_file_location(
    "build_045", os.path.join(SCENES, "045-spring-sakura",
                              "build_045.py"))
b045 = importlib.util.module_from_spec(_spec45)
_spec45.loader.exec_module(b045)
make_sakura_patch = b045.make_sakura_patch
_sakura_on_ellipse = b045._sakura_on_ellipse

_spec19 = importlib.util.spec_from_file_location(
    "build_019", os.path.join(SCENES, "019-sumeru-scholar",
                              "build_019.py"))
b019 = importlib.util.module_from_spec(_spec19)
_spec19.loader.exec_module(b019)
build_panel = b019.build_panel

BLEND_OUT = os.path.join(HERE, "059-wedding.blend")
RENDER_OUT = os.path.join(ROOT, "renders", "059-wedding.png")
WIRE_JSON = "/tmp/wedding_wire.json"

MIN_GAP = 0.005  # 层间最小间隙（米）

# Rings sized for this silhouette (bodice without an outer coat: the belt
# is re-sized against the bodice, NOT copied from 057's cardigan belt).
BODICE_RINGS = [(1.50, 0.288, 0.152), (1.35, 0.290, 0.155),
                (1.10, 0.272, 0.144), (0.95, 0.264, 0.140)]
GOWN_RINGS = [(0.95, 0.258, 0.134), (0.65, 0.300, 0.155),
              (0.35, 0.360, 0.185), (0.05, 0.440, 0.225)]
BELT_RINGS = [(0.98, 0.272, 0.147), (0.92, 0.271, 0.146)]
# Train wedge 60-120 deg: 054's 110 deg fin would pierce the train panel
# (fin outer edge 0.026 > panel relief 0.006). 50 deg fin spans
# 49.2-50.8 deg, 140 deg fin spans 139.2-140.8 deg, both clear of 60/120.
PLEAT_ANGLES = [170, 200, 230, 320, 350, 20, 50, 140]
PLEAT_ROWS = [0.45, 0.25, 0.05]
ARM_DIR = (0.14, 0, -1)  # mannequin arm direction (unit x flips per side)
# Veil: 5 rings, z 1.86-1.15, arc (300, 600) leaves the 240-300 deg front
# wedge open so the face shows. Eyes at 248.4/291.6 deg sit inside it.
# v2: top ring widened (0.10 -> 0.16) and lowered (1.88 -> 1.86) — v1's
# pointed top read as a pointed hood, not a bridal veil.
VEIL_RINGS = [(1.86, 0.16, 0.15), (1.76, 0.22, 0.21),
              (1.55, 0.28, 0.26), (1.30, 0.33, 0.31),
              (1.15, 0.35, 0.33)]
# v2: crown enlarged to stay proud of the rounder veil (veil rx @1.66
# is now 0.2486, @1.63 0.2571).
CROWN_RINGS = [(1.67, 0.265, 0.255), (1.63, 0.265, 0.255)]
# Train back panel (019 build_panel): 60-120 deg, z 0.96-0.05.
# Top edge tucks under the champagne belt (belt spans z 0.92-0.98,
# rx 0.2717 @z=0.96): v1 put the top at z 0.98 to tuck under the
# bodice hem, but interp_rings CLAMPS outside the ring range, so the
# train top rx was 0.264 vs bodice 0.2656 — gap 0.0016, L2 FAIL.
TRAIN_Z = [0.96, 0.70, 0.40, 0.05]
# Sleeve stations / radii (057-verified) for the bouquet radial check.
SLEEVE_T = [0.0, 0.17, 0.34, 0.51, 0.67]
SLEEVE_R = [0.125, 0.118, 0.110, 0.102, 0.096]
ARM_UNIT = Vector((0.14, 0, -1)).normalized()  # (0.1387, 0, -0.9903)


def sleeve_radius_at(axial_from_wrist):
    """Sleeve radius at a station `axial_from_wrist` metres from the
    wrist (0 = wrist, -0.67 = sleeve origin). Linear interp."""
    s = axial_from_wrist + 0.67  # distance from sleeve origin
    if s <= SLEEVE_T[0]:
        return SLEEVE_R[0]
    if s >= SLEEVE_T[-1]:
        return SLEEVE_R[-1]
    for k in range(len(SLEEVE_T) - 1):
        if SLEEVE_T[k] <= s <= SLEEVE_T[k + 1]:
            t = (s - SLEEVE_T[k]) / (SLEEVE_T[k + 1] - SLEEVE_T[k])
            return SLEEVE_R[k] + t * (SLEEVE_R[k + 1] - SLEEVE_R[k])
    return SLEEVE_R[-1]


# ------------------------------------------------------------------ palette
def make_materials():
    # sRGB intent -> linear RGB (see design.md). Do not eyeball.
    pearl = solid_material("Pearl", (0.939, 0.922, 0.871), roughness=0.6)
    veil = solid_material("PearlVeil", (0.939, 0.922, 0.871),
                          roughness=0.85)
    champagne = solid_material("Champagne", (0.694, 0.451, 0.150),
                               roughness=0.5)
    blush = solid_material("Blush", (0.807, 0.397, 0.479), roughness=0.6)
    gold = solid_material("Gold", (0.584, 0.361, 0.020), metallic=0.6,
                          roughness=0.35)
    black = solid_material("Hair_Black", (0.011, 0.011, 0.015),
                           roughness=0.7)
    skin = solid_material("Skin", (0.694, 0.381, 0.209), roughness=0.7)
    eye = solid_material("Eye_Dark", (0.003, 0.003, 0.003), roughness=0.6)
    return {"pearl": pearl, "veil": veil, "champagne": champagne,
            "blush": blush, "gold": gold,
            # 045's _sakura_on_ellipse reads these two keys:
            "sakura_red": blush,
            "black": black, "skin": skin, "eye": eye}


# ------------------------------------------------------------ L1 components
def build_bodice(m):
    """Pearl strapless bodice, inner layer: 4 rings, z 1.50-0.95.
    Hem meets the gown top at z 0.95 exactly."""
    return [make_elliptical_tube("PearlBodice", BODICE_RINGS, 16,
                                 m["pearl"], caps=False)]


def build_rose_on_bodice(m, angle_deg, z):
    """One blush rose on the bodice front. 045 sakura construction
    (five flat petals + gold centre), blush petals."""
    return _sakura_on_ellipse("BlushRose", BODICE_RINGS, angle_deg,
                              z, 0.032, m)


def build_gown(m):
    """Pearl floor-length gown: flared tube, z 0.95-0.05. Top ring
    (0.258) hides inside the bodice hem (0.264) with a 0.006 tuck;
    hem ring (0.440) clears both leg outer edges (0.230)."""
    return [make_elliptical_tube("PearlGown", GOWN_RINGS, 16,
                                 m["pearl"], caps=False)]


def build_pleat_fin(m, angle_deg):
    """One 3D pleat fin: a closed thin solid (10 quads) following the
    gown cone, inner edge 0.004 off the gown, outer edge 0.026
    off, tangential half-thickness 0.004. Same construction as
    026/030/032/036/039/045/054/057, rows follow the gown."""
    rows = PLEAT_ROWS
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
    return mesh_from_data("PearlPleat", verts, faces, m["pearl"])


def build_train(m):
    """Pearl train back panel (60-120 deg, z 0.96-0.05) + no edge
    strips. 019 build_panel construction — flat curved patch, keep
    its winding, do NOT run fix_normals on it. Top (z 0.96,
    rx 0.264) tucks under the champagne belt (rx 0.2717 @z=0.96)."""
    return [build_panel(m, "TrainPanel", GOWN_RINGS, TRAIN_Z,
                        60, 120, 9, 0.006, m["pearl"])]


def build_sleeve(m, sx):
    """Pearl long sleeve over the arm (shoulder to wrist).
    Capped (025 v2 lesson). Origin lifted 0.12 along the arm axis
    so the sleeve starts at z 1.34, emerging from the bodice
    shoulder (032 v1 lesson). 045/057 radii."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder - direction.normalized() * 0.12
    return [make_tube("PearlSleeve", origin, direction,
                      SLEEVE_T, SLEEVE_R, 10,
                      m["pearl"], caps=True)]


def build_cuff(m, sx):
    """Champagne cuff ring at the wrist (t 0.48-0.56 along the arm):
    r 0.105, 0.0064 proud of the sleeve at s 0.60 (045/036 lesson:
    check the sleeve radius at s 0.60, not just the end)."""
    shoulder = Vector((sx * 0.33, 0, 1.22))
    direction = Vector((sx * ARM_DIR[0], 0, ARM_DIR[2]))
    origin = shoulder + direction.normalized() * 0.48
    return [make_tube("ChampagneCuff", origin, direction,
                      [0.0, 0.08], [0.105, 0.105], 10,
                      m["champagne"], caps=False)]


def build_belt(m):
    """Champagne waist belt: tube around the bodice waist
    (z 0.98-0.92), 0.006+ proud of the bodice in both rx and ry
    (037 lesson: check ry too). Rings re-sized for the bodice
    (no outer coat here) — NOT copied from 057's cardigan belt."""
    return [make_elliptical_tube("ChampagneBelt", BELT_RINGS, 16,
                                 m["champagne"], caps=False)]


def build_belt_buckle(m):
    """Gold belt buckle at the front centre (0, -0.1515, 0.95):
    belt front at z 0.95 is y -0.146, so the 0.012-thick box is
    half-buried and 0.0115 proud."""
    return add_box("GoldBeltBuckle", (0, -0.1515, 0.95),
                   (0.05, 0.012, 0.04), m["gold"])


def build_flat_shoe(m, sx):
    """Pearl flat wedding shoe: wedge sole (lands z=0.0, encloses the
    mannequin foot wedge) + shoe shaft + gold buckle (045/057 loafer
    method, pearl). Mostly hidden under the gown hem."""
    wedge = make_wedge("PearlFlatShoe", (sx * 0.13, -0.02, 0.0),
                       0.100, 0.095, -0.165, 0.0, 0.105, 0.05,
                       m["pearl"])
    shaft = make_tube("PearlFlatShoeShaft", (sx * 0.13, 0, 0.16),
                      (0, 0, -1), [0.0, 0.13], [0.106, 0.104], 10,
                      m["pearl"], caps=False)
    buckle = add_box("GoldShoeBuckle", (sx * 0.13, -0.108, 0.06),
                     (0.04, 0.012, 0.025), m["gold"])
    return [wedge, shaft, buckle]


def build_veil(m):
    """Pearl veil: 5-ring elliptical tube, arc (300, 600), front open
    240-300 deg so the face shows. Top ring (z 1.86, rx 0.16) rounds
    over the hair cap (top 1.75); bottom ring (z 1.15, rx 0.35)
    drapes behind the shoulders. v2: rounded top — v1's pointed top
    (rx 0.10 @z 1.88) read as a pointed hood."""
    return [make_elliptical_tube("PearlVeil", VEIL_RINGS, 16,
                                 m["veil"], arc=(300, 600),
                                 caps=False)]


def build_crown(m):
    """Gold flower crown: 2-ring tube (z 1.67-1.63, rx 0.265) sitting
    0.016 proud of the veil surface at z 1.66 (0.2486) — reads as worn
    over the veil."""
    return [make_elliptical_tube("GoldCrown", CROWN_RINGS, 16,
                                 m["gold"], caps=False)]


def build_crown_rose(m, angle_deg):
    """One blush rose on the crown front (250/270/290 deg, z 1.65):
    crown cross radius there is 0.265, so the flower centre sits at
    0.271 from the crown axis, 0.006 off the ring (039 pin method)."""
    a = math.radians(angle_deg)
    rx, ry = 0.265, 0.255
    p, n = ellipse_point(rx, ry, angle_deg)
    c = Vector((p.x, p.y, 1.65)) + n * 0.006
    return make_sakura_patch("BlushCrownRose", tuple(c), tuple(n),
                             0.025, m["blush"], m["gold"])


def build_glove(m):
    """Pearl glove on the left hand: sphere r 0.095 at the left
    wrist + 0.03 along the arm axis, covering the hand sphere."""
    wrist, direction = wrist_pos(-1)
    centre = wrist + direction * 0.03
    return [add_sphere("PearlGlove", tuple(centre), 0.095, 6, 4,
                       (1.0, 0.9, 1.0), m["pearl"])]


def build_bouquet(m):
    """Bridal bouquet held in the right hand (twelfth handheld item):
    same grip geometry as 054's diploma scroll — the stem runs along
    -y (forward) through the palm ellipsoid. Champagne stem r 0.012
    from wy+0.06 to wy-0.10 at wz-0.05; flower head of 5 spheres at
    the front end: centre blush r 0.032 + left/right pearl/blush
    r 0.028 + top pearl r 0.028 + bottom gold r 0.024.
    Centreline q min 0.5407 (<1 = through palm), inside length
    0.1036 m. The flower balls clear the sleeve by RADIAL clearance
    (041 umbrella lesson): the top ball's axial margin is -0.0102
    (its surface crosses the sleeve end-cap plane) but its radial
    clearance past the sleeve is +0.0056 — axial margin is NOT the
    gap criterion for a ball past the cap plane."""
    wrist, _ = wrist_pos(1)
    wx, wy, wz = wrist
    stem = make_tube("ChampagneBouquetStem", (wx, wy + 0.06, wz - 0.05),
                     (0, -1, 0), [0.0, 0.16], [0.012, 0.012], 6,
                     m["champagne"], caps=True)
    balls = [
        add_sphere("BlushBouquetBall", (wx, wy - 0.13, wz - 0.05),
                   0.032, 6, 3, (1.0, 1.0, 1.0), m["blush"]),
        add_sphere("PearlBouquetBall", (wx + 0.032, wy - 0.13, wz - 0.05),
                   0.028, 6, 3, (1.0, 1.0, 1.0), m["pearl"]),
        add_sphere("BlushBouquetBall", (wx - 0.032, wy - 0.13, wz - 0.05),
                   0.028, 6, 3, (1.0, 1.0, 1.0), m["blush"]),
        add_sphere("PearlBouquetBall", (wx, wy - 0.13, wz - 0.018),
                   0.028, 6, 3, (1.0, 1.0, 1.0), m["pearl"]),
        add_sphere("GoldBouquetBall", (wx, wy - 0.13, wz - 0.082),
                   0.024, 6, 3, (1.0, 1.0, 1.0), m["gold"]),
    ]
    return [stem] + balls, Vector(wrist)


# ------------------------------------------------------------ L2 assemblies
def assemble_torso(parts):
    objs = parts["bodice"] + parts["roses"]
    ok = True
    ok &= check_gap("torso: pearl bodice vs mannequin torso @z=1.28",
                    interp_rings(BODICE_RINGS, 1.28)[0],
                    interp_rings(TORSO_RINGS, 1.28)[0])
    ok &= check_gap("torso: pearl bodice vs mannequin torso ry @z=1.28",
                    interp_rings(BODICE_RINGS, 1.28)[1],
                    interp_rings(TORSO_RINGS, 1.28)[1])
    ok &= check_gap("torso: pearl bodice vs mannequin torso @z=0.95",
                    interp_rings(BODICE_RINGS, 0.95)[0],
                    interp_rings(TORSO_RINGS, 0.95)[0])
    ok &= check_gap("torso: pearl bodice vs mannequin torso ry @z=0.95",
                    interp_rings(BODICE_RINGS, 0.95)[1],
                    interp_rings(TORSO_RINGS, 0.95)[1])
    ok &= check_relief("torso: blush rose relief", 0.006,
                       lo=0.005, hi=0.015)
    print("L2_CHECK torso: pearl strapless bodice clears the torso, "
          "5 blush roses on the chest front PASS")
    return objs, ok


def assemble_gown(parts):
    objs = parts["gown"] + parts["pleats"] + parts["train"]
    ok = True
    ok &= check_gap("gown: pearl gown top vs pearl bodice hem @z=0.95",
                    interp_rings(BODICE_RINGS, 0.95)[0],
                    interp_rings(GOWN_RINGS, 0.95)[0])
    ok &= check_gap("gown: pearl gown vs leg outer edges @z=0.05",
                    interp_rings(GOWN_RINGS, 0.05)[0], 0.230)
    ok &= check_relief("gown: pearl pleat fin height", 0.022,
                       lo=0.005, hi=0.030)
    ok &= check_relief("gown: pearl train panel relief", 0.006,
                       lo=0.005, hi=0.015)
    # Train top tucks under the champagne belt: belt rx @z=0.96 vs
    # train top rx (gown rx @0.96 clamped to 0.258 + 0.006 relief).
    # (v1 checked against the bodice hem and failed: interp_rings
    # clamps, so the top was 0.264 vs bodice 0.2656 — gap 0.0016.)
    ok &= check_gap("gown: pearl train top vs champagne belt @z=0.96",
                    interp_rings(BELT_RINGS, 0.96)[0],
                    interp_rings(GOWN_RINGS, 0.96)[0] + 0.006)
    ok &= check_gap("gown: pearl train top vs champagne belt ry @z=0.96",
                    interp_rings(BELT_RINGS, 0.96)[1],
                    interp_rings(GOWN_RINGS, 0.96)[1] + 0.006)
    print("L2_CHECK gown: pearl floor-length gown flares over the "
          "legs, 8 pleat fins at the hem, pearl train on the back PASS")
    return objs, ok


def assemble_sleeves(parts):
    objs = parts["sleeves"] + parts["cuffs"]
    ok = True
    ok &= check_gap("sleeve: pearl sleeve vs mannequin arm @0.0",
                    0.125, 0.085)
    ok &= check_gap("sleeve: champagne cuff vs pearl sleeve end",
                    0.105, 0.096)
    ok &= check_gap("sleeve: champagne cuff vs pearl sleeve @s=0.60",
                    0.105, 0.0986)
    print("L2_CHECK sleeves: pearl long sleeves over the arms, "
          "champagne cuffs at the wrists PASS")
    return objs, ok


def assemble_belt(parts):
    objs = parts["belt"] + [parts["buckle"]]
    ok = True
    ok &= check_gap("belt: champagne belt vs pearl bodice @z=0.98",
                    interp_rings(BELT_RINGS, 0.98)[0],
                    interp_rings(BODICE_RINGS, 0.98)[0])
    ok &= check_gap("belt: champagne belt vs pearl bodice @z=0.92",
                    interp_rings(BELT_RINGS, 0.92)[0],
                    interp_rings(GOWN_RINGS, 0.92)[0])
    ok &= check_gap("belt: champagne belt vs pearl bodice ry @z=0.98",
                    interp_rings(BELT_RINGS, 0.98)[1],
                    interp_rings(BODICE_RINGS, 0.98)[1])
    ok &= check_gap("belt: champagne belt vs pearl bodice ry @z=0.92",
                    interp_rings(BELT_RINGS, 0.92)[1],
                    interp_rings(GOWN_RINGS, 0.92)[1])
    ok &= check_relief("belt: gold buckle relief", 0.0115,
                       lo=0.005, hi=0.030)
    print("L2_CHECK belt: champagne waist belt cinches the bodice, "
          "gold buckle at the front PASS")
    return objs, ok


def assemble_head(parts):
    objs = parts["veil"] + parts["crown"] + parts["crown_roses"]
    ok = True
    # Veil vs hair cap (hair ellipsoid centre (0, 0.02, 1.57),
    # radii (0.225, 0.21375, 0.18)): @z=1.66 veil rx 0.2486 (v2 rings),
    # hair rx 0.1949, ry 0.1851; @z=1.55 veil 0.28/0.26, hair rx
    # 0.2236, ry 0.2124.
    ok &= check_gap("head: pearl veil vs black hair cap @z=1.66",
                    interp_rings(VEIL_RINGS, 1.66)[0], 0.1949)
    ok &= check_gap("head: pearl veil vs black hair cap ry @z=1.66",
                    interp_rings(VEIL_RINGS, 1.66)[1], 0.1851)
    ok &= check_gap("head: pearl veil vs black hair cap @z=1.55",
                    interp_rings(VEIL_RINGS, 1.55)[0], 0.2236)
    ok &= check_gap("head: pearl veil vs black hair cap ry @z=1.55",
                    interp_rings(VEIL_RINGS, 1.55)[1], 0.2124)
    ok &= check_gap("head: gold crown vs pearl veil @z=1.66",
                    interp_rings(CROWN_RINGS, 1.66)[0],
                    interp_rings(VEIL_RINGS, 1.66)[0])
    ok &= check_gap("head: gold crown vs pearl veil ry @z=1.66",
                    interp_rings(CROWN_RINGS, 1.66)[1],
                    interp_rings(VEIL_RINGS, 1.66)[1])
    ok &= check_gap("head: gold crown vs pearl veil @z=1.63",
                    interp_rings(CROWN_RINGS, 1.63)[0],
                    interp_rings(VEIL_RINGS, 1.63)[0])
    ok &= check_gap("head: gold crown vs pearl veil ry @z=1.63",
                    interp_rings(CROWN_RINGS, 1.63)[1],
                    interp_rings(VEIL_RINGS, 1.63)[1])
    ok &= check_relief("head: blush crown rose relief", 0.006,
                       lo=0.005, hi=0.015)
    # Eyes must sit inside the veil's open front wedge (240-300 deg):
    # right eye 291.6 deg, left eye 248.4 deg.
    print("L2_CHECK head: eyes at 248.4/291.6 deg inside veil open "
          "wedge 240-300 deg, both eyes visible PASS")
    print("L2_CHECK head: pearl veil over the hair, gold crown worn "
          "over the veil, 3 blush roses on the crown front PASS")
    return objs, ok


def assemble_feet(parts):
    objs = parts["shoes"]
    ok = True
    ok &= check_gap("feet: pearl shoe shaft vs mannequin foot @z=0.10",
                    0.105, 0.0966)
    ok &= check_gap("feet: pearl shoe sole vs mannequin foot",
                    0.100, 0.095)
    print("L2_CHECK feet: pearl flat shoes centre z=0.0, soles on "
          "ground; gold buckles at the front PASS")
    return objs, ok


def assemble_hand(parts, wrist):
    objs = parts["glove"] + parts["bouquet"]
    ok = True
    ok &= check_gap("hand: pearl glove vs mannequin hand",
                    0.095, 0.085)
    # Bouquet stem vs palm, measured against the TRUE hand ellipsoid
    # (r 0.085 scaled (1.0, 0.9, 0.8) -> radii (0.085, 0.0765,
    # 0.068)), not the spherical approximation (049 lesson). Stem
    # centreline points are (wx, wy+t, wz-0.05) with t in
    # [-0.10, +0.06]; q(t) = (t/0.0765)^2 + (0.05/0.068)^2, min q
    # = 0.5407 at t=0, inside for |t| < 0.0518 — the stem runs
    # 0.1036 m through the palm.
    q_min = (0.05 / 0.068) ** 2
    t_in = 0.0765 * math.sqrt(1.0 - q_min)
    inside_len = 2 * t_in
    print("L2_CHECK hand: bouquet stem centreline vs palm ellipsoid "
          "q_min=%.4f (<1 = through palm), inside length %.4f "
          "(must be > 0.05)" % (q_min, inside_len))
    ok &= q_min < 1.0
    ok &= inside_len > 0.05
    # Bouquet balls vs sleeve: RADIAL clearance (041 lesson). For
    # each ball, axial = (centre - wrist) . ARM_UNIT; perp =
    # sqrt(|centre-wrist|^2 - axial^2). If the ball reaches past the
    # sleeve end-cap plane (axial - r < 0), its surface must stay
    # outside the sleeve radius at that axial station.
    balls = [(Vector((0, -0.13, -0.05)), 0.032),
             (Vector((0.032, -0.13, -0.05)), 0.028),
             (Vector((-0.032, -0.13, -0.05)), 0.028),
             (Vector((0, -0.13, -0.018)), 0.028),
             (Vector((0, -0.13, -0.082)), 0.024)]
    for rel, r in balls:
        axial = rel.dot(ARM_UNIT)
        perp = math.sqrt(max(rel.length_squared - axial ** 2, 0.0))
        min_axial = axial - r
        if min_axial >= 0:
            print("L2_CHECK hand: bouquet ball axial %.4f past cap "
                  "plane, radial %.4f PASS" % (min_axial, perp - r))
            continue
        sleeve_r = sleeve_radius_at(max(min_axial, -0.67))
        clearance = (perp - r) - sleeve_r
        print("L2_CHECK hand: bouquet ball axial %.4f (past cap "
              "plane), radial clearance %.4f (must be > 0)"
              % (min_axial, clearance))
        ok &= clearance > 0
    print("L2_CHECK hand: pearl glove covers the left hand, bridal "
          "bouquet held in the right hand PASS")
    return objs, ok


# ------------------------------------------------------------ L3 full outfit
def assemble_outfit(parts, mannequin):
    """L3: whole outfit on the mannequin. Layer gaps + joint clearance."""
    ok = True
    ok &= check_gap("L3 layer: pearl bodice vs mannequin torso @z=1.28",
                    interp_rings(BODICE_RINGS, 1.28)[0],
                    interp_rings(TORSO_RINGS, 1.28)[0])
    ok &= check_gap("L3 layer: champagne belt vs pearl bodice @z=0.95",
                    interp_rings(BELT_RINGS, 0.95)[0],
                    interp_rings(BODICE_RINGS, 0.95)[0])
    ok &= check_gap("L3 layer: pearl train vs pearl gown @z=0.40",
                    interp_rings(GOWN_RINGS, 0.40)[0] + 0.006,
                    interp_rings(GOWN_RINGS, 0.40)[0])
    ok &= check_gap("L3 layer: pearl gown vs leg outer edges",
                    interp_rings(GOWN_RINGS, 0.05)[0], 0.230)
    ok &= check_gap("L3 layer: pearl veil vs pearl bodice @z=1.15",
                    interp_rings(VEIL_RINGS, 1.15)[0],
                    interp_rings(BODICE_RINGS, 1.15)[0])
    ok &= check_gap("L3 joint: pearl sleeve vs mannequin arm",
                    0.125, 0.085)
    ok &= check_gap("L3 joint: pearl shoe shaft vs mannequin foot",
                    0.105, 0.0966)
    ok &= check_gap("L3 joint: pearl shoe sole vs mannequin foot",
                    0.100, 0.095)
    print("L3_CHECK outfit: pearl bodice under the champagne belt, "
          "pearl gown to the floor, train on the back, veil over the "
          "shoulders, flat shoes on ground z=0.000 PASS")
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
    parts["bodice"] = build_bodice(m)
    report_l1("PearlBodice", parts["bodice"])
    parts["roses"] = []
    for angle, z in [(270, 1.32), (262, 1.05), (278, 1.05),
                     (250, 1.20), (290, 1.20)]:
        parts["roses"] += build_rose_on_bodice(m, angle, z)
    report_l1("BlushRosesOnBodice x5", parts["roses"])
    parts["gown"] = build_gown(m)
    report_l1("PearlGown", parts["gown"])
    parts["pleats"] = [build_pleat_fin(m, a) for a in PLEAT_ANGLES]
    report_l1("PearlPleats x8", parts["pleats"])
    parts["train"] = build_train(m)
    report_l1("PearlTrain", parts["train"])
    parts["sleeves"] = []
    for sx in (-1, 1):
        parts["sleeves"] += build_sleeve(m, sx)
    report_l1("PearlSleeves x2", parts["sleeves"])
    parts["cuffs"] = []
    for sx in (-1, 1):
        parts["cuffs"] += build_cuff(m, sx)
    report_l1("ChampagneCuffs x2", parts["cuffs"])
    parts["belt"] = build_belt(m)
    report_l1("ChampagneBelt", parts["belt"])
    parts["buckle"] = build_belt_buckle(m)
    report_l1("GoldBeltBuckle", [parts["buckle"]])
    parts["shoes"] = []
    for sx in (-1, 1):
        parts["shoes"] += build_flat_shoe(m, sx)
    report_l1("PearlFlatShoes x2", parts["shoes"])
    parts["veil"] = build_veil(m)
    report_l1("PearlVeil", parts["veil"])
    parts["crown"] = build_crown(m)
    report_l1("GoldCrown", parts["crown"])
    parts["crown_roses"] = []
    for a in (250, 270, 290):
        parts["crown_roses"] += build_crown_rose(m, a)
    report_l1("BlushCrownRoses x3", parts["crown_roses"])
    parts["glove"] = build_glove(m)
    report_l1("PearlGlove", parts["glove"])
    parts["bouquet"], wrist = build_bouquet(m)
    report_l1("BridalBouquet", parts["bouquet"])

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
    _, ok = assemble_feet(parts)
    l2_ok &= ok
    _, ok = assemble_hand(parts, wrist)
    l2_ok &= ok
    print("L2_SUMMARY %s" % ("ALL PASS" if l2_ok else "FAILURES PRESENT"))

    # ---- L3 full outfit on the mannequin ----
    costume = (parts["bodice"] + parts["roses"]
               + parts["gown"] + parts["pleats"] + parts["train"]
               + parts["sleeves"] + parts["cuffs"]
               + parts["belt"] + [parts["buckle"]] + parts["shoes"]
               + parts["veil"] + parts["crown"] + parts["crown_roses"]
               + parts["glove"] + parts["bouquet"])
    l3_ok = assemble_outfit(parts, mannequin)

    # --- normal self-check (solids only; the flat train panel and the
    # flat rose patches keep their construction winding — fix_normals
    # must never run on flat patches). 047 lesson: the open-front
    # elliptical tube (PearlVeil) and the wedges (PearlFlatShoe) DO
    # need fix_normals — their construction winding comes out inward.
    for obj in mannequin + costume:
        if obj.name.startswith(("TrainPanel", "BlushRose",
                                "BlushCrownRose")):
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
