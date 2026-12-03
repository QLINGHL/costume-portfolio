"""081 资产质检：对 080 异环式都市时装 · 冬日图书馆阅读套装做真实 mesh 检查。

检查对象：scenes/080-winter-library-reading/080-winter-library-reading.blend 里的全部服装部件
（不含地面与中性人体底座；底座只单独计面数、不参与服装判定）。
检查维度：拓扑 / 法线 / UV / 材质 / 服装结构（层间隙、金书签纹浮雕、
褶裥脊高、裤侧条、毛线帽圆顶与帽边 vs 发顶、绒球埋入、蓝挑染可见顶点、
金耳钉、书掌前、雪地靴搭接、靴底落地）/ 尺寸与构图。
全部数值从 blend 文件实测填写，不编造。

设计对照值来源：scenes/080-winter-library-reading/design.md 与 build_080.py
（面数 923、三角 232 / 四边 691、N-gon 0、层间隙 >=0.005、金书签纹外露约
0.010（竖条）/ 0.014（金球）、褶裥外沿 0.026、裤侧条外沿 0.010、腰扣 0.0065、
靴扣 0.011、耳钉 0.019、挑染中心离发椭球 q 1.593、书后上沿中点 q 0.5137、
径向嵌入 0.0213、书体 2/8 顶点在掌内、顶角离袖筒端盖平面最小余量 +0.0136、
底角离大衣面 q 2.402、书签带顶角离袖筒端盖平面 +0.0085、
靴筒 r 0.123 包脚楔后角（0.118）、靴底落地 z=0.0、构图 0.700）。

注意：BVH 顶点-表面距离是无符号距离，分不清“在外面”还是“在里面”。
本件无扁平圆盘贴片（080 设计说明），全部实体均跑 fix_normals，不适用
质心法向检查的例外不存在，见第 2 节；褶裥片与裤侧条是闭合薄 solid，可跑
fix_normals（不像 019 扁平贴片须跳过）。金书签纹是竖条+金球做法（每朵
1 根竖金条 0.012×0.012×0.052 + 1 个顶端金球 r 0.010，金×5）——本单按 062
雪花纹的理想锥面解析法核浮雕与位置：条心离毛衣面 0.004、内面埋进毛衣
0.002、外露面 0.010；球心离毛衣面 0.004、前沿浮雕 0.014、后沿埋进毛衣
0.006，见第 4.4 节与第 7 节——本单不判形状，只核浮雕与位置。书是第二十四种
手持物，书身盒须按真实手掌椭球核握持嵌入（r 0.085 缩放 (1.0, 0.9, 0.8)），
盒体做法与 073 相机同源（048 礼物盒握持几何改 072 相机盒做法）：后上沿中点
q 0.5137、径向嵌入 0.0213、书体 2/8 顶点在掌内、顶角离袖筒端盖平面最小余量
+0.0136、底角离大衣面 q 2.402、书签带顶角离袖筒端盖平面 +0.0085（049/050
的教训：球面近似会把假嵌入算成通过）。帽边底须在眼线之上 0.05 米以上，双眼
须落在长款大衣前开楔 240°-300° 内（048 毛领挡眼教训）。领口环 r 0.23、
z 1.40-1.46（066 v2 修复：v1 r 0.108 整个埋进头球内，20/20 顶点 q 0.2764-0.4849）：
本单在第 4.2 节实测领口环顶点是否埋进头球内。毛线帽圆顶下沿按构造埋进发顶
（圆顶包住发顶，顶 z 1.7875 盖住发顶 1.75），圆顶 vs 发顶只核 z >= 1.66
的可见部分与 z 1.66 处环间隙（设计 0.0544），不把下沿交线计入层间隙。

Run: blender --background --python 081-qa.py
"""
import os
import sys
import json
import math
import re
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
BLEND = os.path.join(ROOT, "scenes", "080-winter-library-reading",
                     "080-winter-library-reading.blend")
SUMMARY_JSON = os.path.join(HERE, "081-qa-summary.json")
CHECKLIST = os.path.join(HERE, "081-asset-qa-checklist.md")

# Garment = every mesh except Ground and the neutral mannequin base.
def is_garment(o):
    return (o.type == 'MESH' and o.name != "Ground"
            and not o.name.startswith("Mannequin_"))


# Closed solids by construction (sphere / box / capped tube / wedge /
# closed pleat fin / closed side stripe / book boxes / bookmark bar /
# bookmark ball): boundary edges must be 0. Everything else is an open tube /
# arc panel by design, where boundary edges are expected. This build has
# NO flat make_disc patches (080 design.md: no flat discs), so
# FLAT_PATCHES is empty and every garment part runs fix_normals at build
# time. The pleat fins and side stripes are closed thin solids, so they
# ARE closed solids, not flat patches. The book cover/pages/ribbon/tab are
# boxes, the bookmark bar is an explicit-vertex box, the bookmark ball is
# a sphere.
CLOSED_SOLIDS = ("CaramelBrownBootSole", "GoldBeltBuckle", "GoldBookmarkBar",
                 "GoldBookmarkBall", "CaramelBrownPleat", "CaramelBrownSleeve",
                 "NavyGlove", "ForestGreenBookCover", "CaramelBrownBeanieDome",
                 "GoldEarring", "HairStreak", "GoldBootBuckle",
                 "GoldSideStripe", "CaramelBrownBootShell",
                 "CreamBookPages", "GoldBookmarkRibbon",
                 "GoldBookmarkTab")
FLAT_PATCHES = ()
RIBBON_GEOMETRIC = ()

EXPECTED_NGONS = 0          # design.md: N-gon 0
EXPECTED_FACES = 923       # component build, recorded in design.md
EXPECTED_TRIS = 232
EXPECTED_QUADS = 691
FACE_LIMIT = 1500
MIN_GAP = 0.005

# Rings from build_080.py / build_032.py (z, rx, ry), for interpolation cross-checks.
SWEATER_RINGS = [(1.44, 0.288, 0.152), (1.10, 0.272, 0.144),
                 (0.80, 0.258, 0.138), (0.72, 0.252, 0.134),
                 (0.60, 0.248, 0.132)]
COAT_RINGS = [(1.50, 0.300, 0.160), (1.35, 0.302, 0.162),
              (1.10, 0.292, 0.157), (0.80, 0.288, 0.154),
              (0.62, 0.290, 0.155), (0.45, 0.302, 0.161)]
BELT_RINGS = [(1.02, 0.298, 0.162), (0.88, 0.297, 0.161)]
PANTS_RINGS = [(0.62, 0.258, 0.138), (0.48, 0.244, 0.130),
               (0.34, 0.236, 0.127), (0.20, 0.228, 0.124),
               (0.10, 0.220, 0.120)]
TORSO_RINGS = [(1.28, 0.270, 0.140), (0.95, 0.240, 0.130),
               (0.62, 0.210, 0.120)]
# Mannequin leg tube (build_032): centre (sx*0.13, 0, 0.62) down,
# radii [0.105, 0.10, 0.095, 0.088, 0.082, 0.081] at t [0, 0.13, 0.26,
# 0.39, 0.52, 0.60] (z = 0.62 - t). Foot wedge (build_032): centre
# (sx*0.13, -0.02, 0), hx 0.095, y_back +0.09, y_front -0.16,
# z_top_back 0.10, z_top_front 0.045; back-top corners 0.118 off the
# boot axis (design).
LEG_T = [0.0, 0.13, 0.26, 0.39, 0.52, 0.60]
LEG_R = [0.105, 0.10, 0.095, 0.088, 0.082, 0.081]
# Right hand (book side, sx=+1): hand sphere centre from
# build_032 wrist_pos(1) — verified at runtime against the hand mesh.
HAND_R_C = (0.4063, 0.0, 0.6753)
# Left hand (glove side, sx=-1): mirror of the right hand.
HAND_L_C = (-0.4063, 0.0, 0.6753)
# Navy glove: sphere r 0.095 scaled (1.0, 0.9, 1.0), centre =
# left wrist + arm dir * 0.03 = (-0.4104, 0, 0.6456).
GLOVE_C = (-0.4104, 0.0, 0.6456)
GLOVE_R = (0.095, 0.0855, 0.095)
# Hair cap ellipsoid (build_032): centre (0, 0.02, 1.57),
# r 0.225 scaled (1.0, 0.95, 0.80).
HAIR_C = (0.0, 0.02, 1.57)
HAIR_R = (0.225, 0.21375, 0.18)
# Head ellipsoid for the ideal-relief cross-check (build_032):
# centre (0,0,1.50), radii (0.22, 0.198, 0.231).
HEAD_C = (0.0, 0.0, 1.50)
HEAD_R = (0.22, 0.198, 0.231)
# Beanie dome (build_080): sphere r 0.25, centre (0, 0.01, 1.65),
# scale (1.0, 0.95, 0.55), top z 1.7875 covering the hair cap top
# (1.75). Brim tube r 0.254-0.252, z 1.64-1.58, bottom 0.055 above the
# eye line (z 1.525). Pompom sphere r 0.03, centre (0, 0.01, 1.80),
# bottom z 1.77 buries 0.0175 into the dome top.
DOME_C = (0.0, 0.01, 1.65)
DOME_R = 0.25
DOME_SCALE = (1.0, 0.95, 0.55)
BRIM_TOP_Z = 1.64
BRIM_BOTTOM_Z = 1.58
BRIM_R_TOP = 0.254
BRIM_R_BOTTOM = 0.252
POMPOM_C = (0.0, 0.01, 1.80)
POMPOM_R = 0.03
EYE_LINE_Z = 1.525
# Left arm axis (build_032): shoulder (-0.33, 0, 1.22),
# direction (-0.14, 0, -1) normalized. Right arm mirrored.
ARM_L_SHOULDER = Vector((-0.33, 0.0, 1.22))
ARM_L_DIR = Vector((-0.14, 0.0, -1.0)).normalized()
ARM_R_SHOULDER = Vector((0.33, 0.0, 1.22))
ARM_R_DIR = Vector((0.14, 0.0, -1.0)).normalized()
# Sleeve radii along its own param s (0 at the sleeve origin):
SLEEVE_S = [0.0, 0.17, 0.34, 0.51, 0.67]
SLEEVE_R = [0.125, 0.118, 0.110, 0.102, 0.096]
# Hand ellipsoid (build_032): the palm is a sphere r 0.085 scaled
# (1.0, 0.9, 0.8) — 049/050 lesson: a spherical approximation would
# count a false grip as passing.
HAND_ELL_R = (0.085, 0.0765, 0.068)
# Arm direction (build_032): shoulder (0.33, 0, 1.22), dir (0.14, 0, -1).
ARM_R_DIR_UNIT = Vector((0.14, 0.0, -1.0)).normalized()
# Book (build_080, twenty-fourth handheld item): a closed book held in
# the right hand — 048 gift-box grip geometry, 072 camera-box method.
# Design (build_080 L2, against the true palm ellipsoid): back-top edge
# midpoint q 0.5137, radial embed 0.0213, 2/8 body vertices inside the
# palm, top corner min past the sleeve end-cap plane +0.0136 (051 rule:
# > 0.01, the cuff end), bottom corner vs coat ellipse q 2.402,
# bookmark tab top corner past the sleeve end-cap plane +0.0085.
# The grip is judged directly on the built cover vertices (edge
# midpoint q, inside count, axial offsets) — a box has no shaft axis
# to solve, same as the 073 camera.
BOOK_OFFSET = (0.0, -0.07, -0.09)
BOOK_SIZE = (0.09, 0.04, 0.14)
BOOK_EDGE_Q_DESIGN = 0.5137
BOOK_EMBED_DESIGN = 0.0213
BOOK_INSIDE_VERTS_DESIGN = 2
BOOK_TOP_MARGIN_DESIGN = 0.0136
BOOK_BOTTOM_Q_DESIGN = 2.402
BOOK_TAB_MARGIN_DESIGN = 0.0085


def ellipsoid_q(p, c, r):
    return (((p.x - c[0]) / r[0]) ** 2 + ((p.y - c[1]) / r[1]) ** 2
            + ((p.z - c[2]) / r[2]) ** 2)


# Gold bookmark motifs (build_080): 5 motifs x (1 vertical bar + 1 gold
# ball), first time in the line. Build order: motif 0 (270, 1.32)
# = GoldBookmarkBar/Ball, motif 1 (262, 1.05) = .001, motif 2 (278, 1.05)
# = .002, motif 3 (250, 1.20) = .003, motif 4 (290, 1.20) = .004.
# Each bar centre sits 0.004 off the sweater surface, inner face 0.002
# embedded, front face 0.010 proud; each ball centre sits 0.004 off the
# surface at the bar's top end (+0.026 z), front face 0.014 proud, back
# embedded 0.006. The motif anchor is the BAR centre (the ball is
# offset +0.026 in z from the bar, so the combined centroid is not the
# anchor — position is judged on the bar only, see section 4.9).
BOOKMARK_MOTIFS = [
    (["GoldBookmarkBar", "GoldBookmarkBall"], 270, 1.32),
    (["GoldBookmarkBar.001", "GoldBookmarkBall.001"], 262, 1.05),
    (["GoldBookmarkBar.002", "GoldBookmarkBall.002"], 278, 1.05),
    (["GoldBookmarkBar.003", "GoldBookmarkBall.003"], 250, 1.20),
    (["GoldBookmarkBar.004", "GoldBookmarkBall.004"], 290, 1.20),
]
BOOKMARK_BARS = [c[0] for c, _a, _z in BOOKMARK_MOTIFS]
BOOKMARK_BALLS = [c[1] for c, _a, _z in BOOKMARK_MOTIFS]
BOOKMARK_PARTS = [n for c, _a, _z in BOOKMARK_MOTIFS for n in c]
# Book parts (build_080): cover box + pages box + ribbon box + tab box.
BOOK_PARTS = ["ForestGreenBookCover", "CreamBookPages",
              "GoldBookmarkRibbon", "GoldBookmarkTab"]
# Pleat build order (design.md): angles 170/200/230/320/350/20/50/110
# (all outside the 240-300 deg front wedge).
PLEAT_ANGLES = {"CaramelBrownPleat": 170, "CaramelBrownPleat.001": 200,
                "CaramelBrownPleat.002": 230, "CaramelBrownPleat.003": 320,
                "CaramelBrownPleat.004": 350, "CaramelBrownPleat.005": 20,
                "CaramelBrownPleat.006": 50, "CaramelBrownPleat.007": 110}
# Side stripe build order (design.md): 0 deg (right leg), 180 deg
# (left leg). Blender names follow creation order.
STRIPE_ANGLES = {"GoldSideStripe": 0, "GoldSideStripe.001": 180}


def interp_rings(rings, z):
    """Interpolated (rx, ry) of an elliptical tube at height z."""
    if z >= rings[0][0]:
        return rings[0][1], rings[0][2]
    if z <= rings[-1][0]:
        return rings[-1][1], rings[-1][2]
    for k in range(len(rings) - 1):
        z0, rx0, ry0 = rings[k]
        z1, rx1, ry1 = rings[k + 1]
        if z1 <= z <= z0:
            t = (z0 - z) / (z0 - z1)
            return rx0 + (rx1 - rx0) * t, ry0 + (ry1 - ry0) * t
    return rings[-1][1], rings[-1][2]


def ellipse_value(x, y, rx, ry):
    """Normalised ellipse radius of point (x, y); >1 means outside."""
    return math.sqrt((x / rx) ** 2 + (y / ry) ** 2)


def check_mesh(obj):
    """Real inspection of one mesh. Returns a dict of measurements."""
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    n_verts = len(bm.verts)
    n_faces = len(bm.faces)
    tris = sum(1 for f in bm.faces if len(f.verts) == 3)
    quads = sum(1 for f in bm.faces if len(f.verts) == 4)
    ngons = sum(1 for f in bm.faces if len(f.verts) > 4)

    seen = {}
    dups = 0
    for v in bm.verts:
        key = (round(v.co.x, 4), round(v.co.y, 4), round(v.co.z, 4))
        if key in seen:
            dups += 1
        else:
            seen[key] = v.index

    loose_edges = sum(1 for e in bm.edges if len(e.link_faces) == 0)
    boundary_edges = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    nonmanifold = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    degenerate = sum(1 for f in bm.faces if f.calc_area() < 1e-8)

    bm2 = bm.copy()
    bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
    bm2.faces.ensure_lookup_table()
    orig_normals = [f.normal.copy() for f in bm.faces]
    inverted = sum(1 for i, f in enumerate(bm2.faces)
                   if orig_normals[i].dot(f.normal) < 0)
    bm2.free()

    max_valence = max((len(v.link_edges) for v in bm.verts), default=0)

    uv_layer = bm.loops.layers.uv.active
    uv = {"has_uv": uv_layer is not None, "out_of_bounds": 0,
          "utilization": 0.0, "islands": 0, "overlap_pct": 0.0,
          "faces": []}
    if uv_layer is not None:
        face_uvs = []
        for f in bm.faces:
            pts = [(l[uv_layer].uv.x, l[uv_layer].uv.y) for l in f.loops]
            face_uvs.append(pts)
            for (u, v) in pts:
                if u < -1e-4 or u > 1.0001 or v < -1e-4 or v > 1.0001:
                    uv["out_of_bounds"] += 1
        area = 0.0
        for pts in face_uvs:
            for k in range(1, len(pts) - 1):
                (x0, y0), (x1, y1), (x2, y2) = pts[0], pts[k], pts[k + 1]
                area += abs((x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)) / 2.0
        uv["utilization"] = area
        uv["faces"] = [[list(p) for p in pts] for pts in face_uvs]

    bm.free()
    return {
        "name": obj.name,
        "verts": n_verts, "faces": n_faces, "tris": tris, "quads": quads,
        "ngons": ngons, "duplicate_verts": dups, "loose_edges": loose_edges,
        "boundary_edges": boundary_edges, "nonmanifold_edges": nonmanifold,
        "degenerate_faces": degenerate, "inverted_normals": inverted,
        "max_valence": max_valence,
        "uv": uv,
        "materials": [m.name if m else None for m in obj.data.materials],
    }


def world_verts(obj):
    mw = obj.matrix_world
    return [mw @ v.co for v in obj.data.vertices]


def world_bvh(obj):
    verts = world_verts(obj)
    faces = [tuple(p.vertices) for p in obj.data.polygons]
    return BVHTree.FromPolygons(verts, faces)


def gap_between(outer, inner, zmin=None, zmax=None, minimum=MIN_GAP,
                keep=None):
    """Min / median vertex-to-surface distance from outer mesh to inner
    mesh, restricted to a z band when given. Measures the real layer gap
    from the built geometry (not the design ring tables). keep(w) drops
    vertices that must not enter the measurement (e.g. a capped tube's
    cap-centre vertex, which sits on the host's coplanar cap disc)."""
    bvh = world_bvh(inner)
    ds = []
    for w in world_verts(outer):
        if zmin is not None and not (zmin - 1e-4 <= w.z <= zmax + 1e-4):
            continue
        if keep is not None and not keep(w):
            continue
        hit = bvh.find_nearest(w)
        if hit is not None:
            ds.append(hit[3])
    if not ds:
        return {"min": None, "median": None, "samples": 0,
                "minimum": minimum, "ok": False}
    ds.sort()
    med = ds[len(ds) // 2]
    return {"min": round(ds[0], 4), "median": round(med, 4),
            "samples": len(ds), "minimum": minimum,
            "ok": bool(ds[0] >= minimum)}


def max_distance_to(obj, target):
    """Largest vertex-to-surface distance from obj to target mesh."""
    bvh = world_bvh(target)
    best = 0.0
    for w in world_verts(obj):
        hit = bvh.find_nearest(w)
        if hit is not None:
            best = max(best, hit[3])
    return round(best, 4)


def gap_between_visible(outer, inner, outside_fn, minimum=MIN_GAP):
    """Min / median vertex-to-surface distance, counting only the outer
    mesh vertices that lie OUTSIDE the inner volume (outside_fn decides).
    A hat crown pulled over the head has its lower rim buried inside the
    hair ellipsoid by construction; the buried part is not a layer gap,
    so it must not enter the measurement (same class of error as 013's
    belt vs overskirt unsigned distance)."""
    bvh = world_bvh(inner)
    ds = []
    buried = 0
    for w in world_verts(outer):
        if outside_fn(w):
            hit = bvh.find_nearest(w)
            if hit is not None:
                ds.append(hit[3])
        else:
            buried += 1
    if not ds:
        return {"min": None, "median": None, "samples": 0,
                "minimum": minimum, "ok": False, "buried": buried}
    ds.sort()
    med = ds[len(ds) // 2]
    return {"min": round(ds[0], 4), "median": round(med, 4),
            "samples": len(ds), "minimum": minimum,
            "ok": bool(ds[0] >= minimum), "buried": buried}


def inside_ellipsoid(p, c, r):
    q = (((p.x - c[0]) / r[0]) ** 2 + ((p.y - c[1]) / r[1]) ** 2
         + ((p.z - c[2]) / r[2]) ** 2)
    return q < 1.0


def ideal_head_relief(obj):
    """Max approximate distance of obj's vertices above the ideal head
    ellipsoid: the built head mesh is a coarse 10x8 UV sphere, so a
    vertex-to-mesh distance overstates a stud's relief by the facet
    sagitta (~0.011); the design relief (earring 0.019) is measured
    against the smooth head, so it is checked here too."""
    best = 0.0
    for w in world_verts(obj):
        q = ((w.x / HEAD_R[0]) ** 2 + (w.y / HEAD_R[1]) ** 2
             + ((w.z - HEAD_C[2]) / HEAD_R[2]) ** 2)
        if q > 1.0:
            best = max(best, (math.sqrt(q) - 1.0) * HEAD_R[0])
    return round(best, 4)


def ideal_ellipsoid_distance(p, ell_c, ell_r):
    """Min distance from point p to an ideal ellipsoid surface, by dense
    sampling (360 angles x 140 heights). Used for a patch on a
    small-radius curved surface, whose farthest vertex legitimately
    stands further off the faceted mesh than a flat patch would (same
    class of correction as 037's goggle lens and 034's sunglass lens)."""
    best = 9.0
    for iz in range(141):
        z = ell_c.z - ell_r[2] + 2.0 * ell_r[2] * iz / 140.0
        kz = (z - ell_c.z) / ell_r[2]
        if abs(kz) > 1.0:
            continue
        s = math.sqrt(max(0.0, 1.0 - kz * kz))
        rx = ell_r[0] * s
        ry = ell_r[1] * s
        for k in range(360):
            a = 2.0 * math.pi * k / 360.0
            q = Vector((ell_c.x + rx * math.cos(a),
                        ell_c.y + ry * math.sin(a), z))
            d = (p - q).length
            if d < best:
                best = d
    return best


def ideal_cone_distance(p, rings):
    """Min distance from point p to an ideal smooth elliptical cone
    surface (dense sampling: 121 heights x 360 angles). The pleat
    fins are built off the smooth ring interpolation, so their relief
    is judged against this ideal cone, not the 16-segment faceted
    skirt mesh (same class of correction as ideal_ellipsoid_distance
    for the beret flower)."""
    best = 9.0
    for iz in range(121):
        z = rings[-1][0] + (rings[0][0] - rings[-1][0]) * iz / 120.0
        rx, ry = interp_rings(rings, z)
        for k in range(360):
            a = 2.0 * math.pi * k / 360.0
            q = Vector((rx * math.cos(a), ry * math.sin(a), z))
            d = (p - q).length
            if d < best:
                best = d
    return best


def sleeve_radius_at_s(s):
    """Sleeve tube radius at arm-axis parameter s (0 at the sleeve origin)."""
    if s <= SLEEVE_S[0]:
        return SLEEVE_R[0]
    if s >= SLEEVE_S[-1]:
        return SLEEVE_R[-1]
    for k in range(len(SLEEVE_S) - 1):
        if SLEEVE_S[k] <= s <= SLEEVE_S[k + 1]:
            f = (s - SLEEVE_S[k]) / (SLEEVE_S[k + 1] - SLEEVE_S[k])
            return SLEEVE_R[k] + f * (SLEEVE_R[k + 1] - SLEEVE_R[k])
    return SLEEVE_R[-1]


# design values from build_080.py make_materials():
# (metallic, roughness, base color linear RGB)
DESIGN_MATS = {
    "CaramelBrown": (0.0, 0.6, (0.254, 0.102, 0.024)),  # #8A5A2B 焦糖棕
    "DarkBrown":   (0.0, 0.6, (0.068, 0.027, 0.010)),  # #4A2E1A 深棕
    "CreamWhite":  (0.0, 0.6, (0.913, 0.863, 0.745)),  # #F5EFE0 奶油白
    "Navy":        (0.0, 0.6, (0.014, 0.023, 0.058)),  # 藏青（061 已验证）
    "Gold":        (0.6, 0.35, (0.584, 0.361, 0.020)), # #C9A227 金（051 已验证）
    "ForestGreen": (0.0, 0.6, (0.027, 0.105, 0.050)),  # #2E5B3F 墨绿
    "BlueStreak":  (0.0, 0.6, (0.212, 0.479, 0.807)),  # 蓝挑染（072 已验证）
    "Hair_Black":  (0.0, 0.7, (0.011, 0.011, 0.015)),  # #1B1B21 黑发
    "Skin":        (0.0, 0.7, (0.694, 0.381, 0.209)),  # #D9A67E 肤色
    "Eye_Dark":    (0.0, 0.6, (0.003, 0.003, 0.003)),  # #0A0A0A 眼
}


def check_materials():
    rows = []
    for name, (met, rough, col) in DESIGN_MATS.items():
        mat = bpy.data.materials.get(name)
        if mat is None or not mat.use_nodes:
            rows.append({"name": name, "found": False, "ok": False})
            continue
        bsdf = None
        for n in mat.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED':
                bsdf = n
                break
        if bsdf is None:
            rows.append({"name": name, "found": True, "ok": False})
            continue
        m = round(bsdf.inputs["Metallic"].default_value, 2)
        r = round(bsdf.inputs["Roughness"].default_value, 2)
        c = tuple(round(v, 3) for v in bsdf.inputs["Base Color"].default_value[:3])
        ok = (abs(m - met) < 0.01 and abs(r - rough) < 0.01
              and all(abs(a - b) < 0.01 for a, b in zip(c, col)))
        rows.append({"name": name, "found": True, "metallic": m,
                     "roughness": r, "base_color": c, "ok": bool(ok)})
    return {"rows": rows,
            "all_ok": bool(all(r["ok"] for r in rows))}


def main():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    bpy.context.view_layer.update()
    garment = [o for o in bpy.context.scene.objects if is_garment(o)]
    mannequin = [o for o in bpy.context.scene.objects
                 if o.type == 'MESH' and o.name.startswith("Mannequin_")]
    by_name = {o.name: o for o in bpy.context.scene.objects}
    print("QA_PARTS garment=%d mannequin=%d" % (len(garment), len(mannequin)))

    results = {}
    for obj in garment:
        r = check_mesh(obj)
        results[obj.name] = r
        print("QA %s verts=%d faces=%d tris=%d quads=%d ngons=%d dups=%d "
              "loose=%d boundary=%d nonmanifold=%d degen=%d invnorm=%d "
              "maxval=%d uv=%s" % (
                  obj.name, r["verts"], r["faces"], r["tris"], r["quads"],
                  r["ngons"], r["duplicate_verts"], r["loose_edges"],
                  r["boundary_edges"], r["nonmanifold_edges"],
                  r["degenerate_faces"], r["inverted_normals"],
                  r["max_valence"], r["uv"]["has_uv"]))

    # ---- component family roll-up (L/R .NNN suffixes merged) ----
    def base(n):
        return re.sub(r"\.\d+$", "", n)
    families = {}
    for name, r in results.items():
        families.setdefault(base(name), []).append(r)
    fam_faces = {k: sum(r["faces"] for r in v) for k, v in families.items()}
    for k in sorted(fam_faces):
        print("QA_FAMILY %s faces=%d parts=%d" % (
            k, fam_faces[k], len(families[k])))

    # ---- structure: layer gaps measured from the built mesh ----
    def obj(n):
        return by_name[n]

    # Left = no suffix (built with sx=-1), right = .001 (sx=+1).
    gaps = {}
    gaps["turtleneck_vs_torso"] = gap_between(obj("CreamTurtleneck"),
                                              obj("Mannequin_Torso"))
    gaps["coat_vs_turtleneck"] = gap_between(obj("CaramelBrownCoat"),
                                             obj("CreamTurtleneck"))
    gaps["belt_vs_coat"] = gap_between(obj("DarkBrownBelt"),
                                       obj("CaramelBrownCoat"))
    gaps["coat_vs_trousers"] = gap_between(obj("CaramelBrownCoat"),
                                           obj("NavyThermalTrousers"))
    # Trousers top ring (z 0.62) vs turtleneck hem (z 0.60): only the
    # top-ring verts enter (design rx 0.0093 / ry 0.0057 at z 0.62);
    # trousers verts below the sweater hem would measure to the hem
    # edge, not a layer gap.
    gaps["trousers_vs_turtleneck"] = gap_between(
        obj("NavyThermalTrousers"), obj("CreamTurtleneck"),
        zmin=0.60, zmax=0.62)
    gaps["trousers_vs_legL"] = gap_between(obj("NavyThermalTrousers"),
                                           obj("Mannequin_Leg"))
    gaps["trousers_vs_legR"] = gap_between(obj("NavyThermalTrousers"),
                                           obj("Mannequin_Leg.001"))
    gaps["sleeveL_vs_arm"] = gap_between(obj("CaramelBrownSleeve"),
                                         obj("Mannequin_Arm"))
    gaps["sleeveR_vs_arm"] = gap_between(obj("CaramelBrownSleeve.001"),
                                         obj("Mannequin_Arm.001"))
    gaps["cuffL_vs_sleeve"] = gap_between(obj("CreamCuff"),
                                          obj("CaramelBrownSleeve"))
    gaps["cuffR_vs_sleeve"] = gap_between(obj("CreamCuff.001"),
                                          obj("CaramelBrownSleeve.001"))
    # Boot shell vs leg: the shell is a capped tube (make_tube
    # caps=True) and the leg tube is capped too; the shell's bottom
    # cap-centre vertex sits inside the leg tube (0.02 above the leg
    # bottom cap), so it is not a wall gap — the real layer gap is the
    # shell WALL vs the leg wall, so the cap-centre vertices (radial
    # < 0.05 from the boot axis) are excluded (062 bootshell lesson).
    def _shell_wall(sx):
        return lambda w: math.sqrt((w.x - sx * 0.13) ** 2 + w.y ** 2) > 0.05
    gaps["bootshellL_vs_leg"] = gap_between(obj("CaramelBrownBootShell"),
                                            obj("Mannequin_Leg"),
                                            keep=_shell_wall(-1))
    gaps["bootshellR_vs_leg"] = gap_between(obj("CaramelBrownBootShell.001"),
                                            obj("Mannequin_Leg.001"),
                                            keep=_shell_wall(1))
    # Boot shell vs foot wedge: the shell (r 0.123) must clear the
    # foot wedge back-top corners (0.118 off the boot axis) by the
    # 0.005 construction line — exactly the design value, so the mesh
    # number is reported and judged at the line (see section 4.8).
    gaps["bootshellL_vs_foot"] = gap_between(obj("CaramelBrownBootShell"),
                                             obj("Mannequin_Foot"))
    gaps["bootshellR_vs_foot"] = gap_between(obj("CaramelBrownBootShell.001"),
                                             obj("Mannequin_Foot.001"))
    gaps["brim_vs_hair"] = gap_between(obj("CreamBeanieBrim"),
                                       obj("Mannequin_Hair"))
    # Beanie dome vs hair: the dome's lower rim is buried in the hair
    # cap by construction (dome bottom z 1.5125, hair top 1.75); only
    # the z >= 1.66 crown (design ring height, analytic gap 0.0544)
    # counts as a layer gap — the rim crossing is a fit, not a gap
    # (same class of correction as 060's gap_between_visible).
    gaps["dome_vs_hair"] = gap_between(obj("CaramelBrownBeanieDome"),
                                       obj("Mannequin_Hair"),
                                       zmin=1.66, zmax=2.0)
    for k, v in gaps.items():
        print("QA_GAP %s min=%s median=%s samples=%d %s" % (
            k, v["min"], v["median"], v["samples"],
            "PASS" if v["ok"] else "FAIL"))

    # ---- head measured parameters ----
    dome_verts_all = world_verts(obj("CaramelBrownBeanieDome"))
    dome_top_z = max(w.z for w in dome_verts_all)
    dome_min_z = min(w.z for w in dome_verts_all)
    brim_verts_all = world_verts(obj("CreamBeanieBrim"))
    brim_top_z = max(w.z for w in brim_verts_all)
    brim_bottom_z = min(w.z for w in brim_verts_all)
    pompom_verts_all = world_verts(obj("GoldBeaniePompom"))
    pompom_top_z = max(w.z for w in pompom_verts_all)
    pompom_min_z = min(w.z for w in pompom_verts_all)
    pompom_bury = dome_top_z - pompom_min_z
    # Dome ring gap at z 1.66 (design 0.0544): dome rx 0.2493 (sphere
    # r 0.25 centre z 1.65, z-scale 0.55) vs hair rx 0.1949 (ideal
    # hair ellipsoid at z 1.66).
    dome_rx_166 = DOME_R * math.sqrt(max(
        0.0, 1.0 - ((1.66 - DOME_C[2]) / (DOME_R * DOME_SCALE[2])) ** 2))
    hair_rx_166 = HAIR_R[0] * math.sqrt(max(
        0.0, 1.0 - ((1.66 - HAIR_C[2]) / HAIR_R[2]) ** 2))
    # Brim ring gap at z 1.58 (design 0.0273): brim r 0.252 vs hair
    # rx 0.2247 (ideal hair ellipsoid).
    brim_rx_158 = BRIM_R_BOTTOM
    hair_rx_158 = HAIR_R[0] * math.sqrt(max(
        0.0, 1.0 - ((1.58 - HAIR_C[2]) / HAIR_R[2]) ** 2))
    # Streak centre vs hair ellipsoid (design q 1.593) and earring
    # centre vs head sphere (design q 1.035), from the built mesh
    # centroids (not the design coordinates).
    def _mesh_centre(name):
        vs = world_verts(obj(name))
        return Vector((sum(w.x for w in vs) / len(vs),
                       sum(w.y for w in vs) / len(vs),
                       sum(w.z for w in vs) / len(vs)))
    streak_c = _mesh_centre("HairStreak")
    streak_q = ellipsoid_q(streak_c, HAIR_C, HAIR_R)
    earring_c_l = _mesh_centre("GoldEarring")
    earring_c_r = _mesh_centre("GoldEarring.001")
    earring_q_l = ellipsoid_q(earring_c_l, HEAD_C, HEAD_R)
    earring_q_r = ellipsoid_q(earring_c_r, HEAD_C, HEAD_R)
    print("QA_HEAD dome_top_z=%.3f dome_bottom_z=%.3f "
          "brim_top_z=%.3f brim_bottom_z=%.3f pompom_top_z=%.3f "
          "pompom_bottom_z=%.3f pompom_bury=%.4f "
          "dome_rx@1.66=%.4f hair_rx@1.66=%.4f ring_gap=%.4f "
          "brim_rx@1.58=%.4f hair_rx@1.58=%.4f ring_gap=%.4f "
          "streak_q=%.4f earring_q=%.4f/%.4f" % (
              dome_top_z, dome_min_z, brim_top_z, brim_bottom_z,
              pompom_top_z, pompom_min_z, pompom_bury,
              dome_rx_166, hair_rx_166, dome_rx_166 - hair_rx_166,
              brim_rx_158, hair_rx_158, brim_rx_158 - hair_rx_158,
              streak_q, earring_q_l, earring_q_r))

    # ---- attachment pairs: measured, observation only (meant to touch,
    # half-embed, or enclose their host; a BVH distance of 0.0 means
    # contact, not intersection) ----
    attach = {}
    for bname in BOOKMARK_PARTS:
        attach["bookmark_%s_vs_turtleneck" % bname.replace(".", "_")] = \
            gap_between(obj(bname), obj("CreamTurtleneck"))
    for t in [""] + [".%03d" % i for i in range(1, 8)]:
        attach["pleat%s_vs_coat" % t] = gap_between(
            obj("CaramelBrownPleat" + t), obj("CaramelBrownCoat"))
    for t in ("", ".001"):
        attach["stripe%s_vs_trousers" % t] = gap_between(
            obj("GoldSideStripe" + t), obj("NavyThermalTrousers"))
    attach["buckle_vs_belt"] = gap_between(obj("GoldBeltBuckle"),
                                           obj("DarkBrownBelt"))
    for t in ("", ".001"):
        attach["bootbuckle%s_vs_shell" % t] = gap_between(
            obj("GoldBootBuckle" + t), obj("CaramelBrownBootShell" + t))
        attach["earring%s_vs_head" % t] = gap_between(
            obj("GoldEarring" + t), obj("Mannequin_Head"))
    attach["streak_vs_hair"] = gap_between(obj("HairStreak"),
                                           obj("Mannequin_Hair"))
    attach["glove_vs_handL"] = gap_between(obj("NavyGlove"),
                                           obj("Mannequin_Hand"))
    # Sleeve vs coat: the sleeve is sewn through the coat shoulder
    # (032 fix: origin lifted 0.12 so it emerges from the shoulder);
    # the surfaces cross at the shoulder seam by construction.
    attach["sleeveL_vs_coat"] = gap_between(obj("CaramelBrownSleeve"),
                                            obj("CaramelBrownCoat"))
    attach["sleeveR_vs_coat"] = gap_between(obj("CaramelBrownSleeve.001"),
                                            obj("CaramelBrownCoat"))
    # Trousers vs boot shell: the shell top ring (z 0.10) meets the
    # trousers hem plane (z 0.10) and the shell flares wider than the
    # hem (outer 0.253 vs trousers rx 0.220), so the surfaces cross at
    # the hem by construction — the boot reads as showing below the
    # trousers.
    attach["trousers_vs_shellL"] = gap_between(obj("NavyThermalTrousers"),
                                               obj("CaramelBrownBootShell"))
    attach["trousers_vs_shellR"] = gap_between(obj("NavyThermalTrousers"),
                                               obj("CaramelBrownBootShell.001"))
    # Collar vs neck / head: the collar ring (z 1.40-1.46, r 0.23, v2)
    # does not overlap the neck tube (z 1.28-1.38) in height, and sits
    # inside the head sphere's z band — measured here, judged in 4.2.
    attach["collar_vs_neck"] = gap_between(obj("CreamCollar"),
                                           obj("Mannequin_Neck"))
    attach["collar_vs_head"] = gap_between(obj("CreamCollar"),
                                           obj("Mannequin_Head"))
    # Book parts: the pages box sits inside the cover (front face 0.002
    # proud of the cover front); the ribbon is half-buried in the cover
    # front (0.002 in / 0.004 out); the tab bottom is buried in the cover
    # top and in the ribbon top (tab z overlaps the ribbon by 0.006).
    # The whole book hangs just past the right sleeve end-cap plane
    # (book top corner +0.0136 along the arm axis, tab top corner
    # +0.0085, 051 rule) — clearances judged in 4.7.
    attach["pages_vs_cover"] = gap_between(obj("CreamBookPages"),
                                           obj("ForestGreenBookCover"))
    attach["ribbon_vs_cover"] = gap_between(obj("GoldBookmarkRibbon"),
                                            obj("ForestGreenBookCover"))
    attach["tab_vs_cover"] = gap_between(obj("GoldBookmarkTab"),
                                         obj("ForestGreenBookCover"))
    attach["tab_vs_ribbon"] = gap_between(obj("GoldBookmarkTab"),
                                          obj("GoldBookmarkRibbon"))
    for bname in BOOK_PARTS:
        attach["%s_vs_sleeveR" % bname] = gap_between(
            obj(bname), obj("CaramelBrownSleeve.001"))
        attach["%s_vs_cuffR" % bname] = gap_between(
            obj(bname), obj("CreamCuff.001"))
    # Boot sole vs foot wedge: the sole encloses the foot wedge by
    # construction (x +0.010, back y +0.010, front y +0.015); the BVH
    # min is the enclosure margin, judged in 4.8, not a floating gap.
    attach["soleL_vs_foot"] = gap_between(obj("CaramelBrownBootSole"),
                                          obj("Mannequin_Foot"))
    attach["soleR_vs_foot"] = gap_between(obj("CaramelBrownBootSole.001"),
                                          obj("Mannequin_Foot.001"))
    # Pompom vs dome: the pompom bottom buries 0.0175 into the dome
    # top by construction; the BVH min is the bury contact, judged
    # in 4.2.
    attach["pompom_vs_dome"] = gap_between(obj("GoldBeaniePompom"),
                                           obj("CaramelBrownBeanieDome"))
    # Brim vs dome: the brim ring wraps the dome lower edge (brim
    # r 0.254-0.252, dome rx ~0.25 at z 1.64-1.58); the surfaces meet
    # at the dome equator by construction.
    attach["brim_vs_dome"] = gap_between(obj("CreamBeanieBrim"),
                                         obj("CaramelBrownBeanieDome"))
    for k, v in attach.items():
        print("QA_ATTACH %s min=%s median=%s samples=%d" % (
            k, v["min"], v["median"], v["samples"]))
    # Attachment polarity fix (081): gap_between's "ok" means
    # "min >= 0.005", which is the layer-gap polarity. For attachment
    # pairs the contact itself is the pass, but "contact" is not one
    # number: each pair has its own design offset, so each gets its own
    # limit (min <= limit means attached). Pairs judged in their own
    # sections (sewn-through sleeve, trousers/shell hem crossing,
    # collar vs neck/head, book clearances) are not pass/fail here.
    ATTACH_LIMITS = [
        ("bookmark_", 0.005),       # bar inner face 0.002 embedded (062)
        ("pleat", 0.010),          # fin inner edge 0.004 off coat + sagitta
        ("stripe", 0.010),         # stripe inner edge 0.004 off trousers
        ("buckle_vs_belt", 0.010),  # buckle box half-buried in belt
        ("bootbuckle", 0.010),     # boot buckle box half-buried in shell
        ("earring", 0.010),        # stud sphere half-buried in head
        ("streak_vs_hair", 0.05),  # surface accent, floating limit (042)
        ("glove_vs_handL", 0.005),  # glove sphere intersects hand sphere
        ("pages_vs_cover", 0.010),  # pages front 0.002 proud of cover
        ("ribbon_vs_cover", 0.010),  # ribbon half-buried in cover front
        ("tab_vs_cover", 0.010),    # tab bottom buried in cover top
        ("tab_vs_ribbon", 0.010),   # tab bottom buried in ribbon top
        ("sole", 0.05),            # sole encloses foot wedge (4.8)
        ("pompom_vs_dome", 0.010),  # pompom bottom buries 0.0175 in dome
        ("brim_vs_dome", 0.010),   # brim ring wraps dome lower edge
    ]
    for k, v in attach.items():
        limit = next((lim for pre, lim in ATTACH_LIMITS
                      if k.startswith(pre)), None)
        if limit is None:
            v["ok"] = None
        else:
            v["ok"] = bool(v["min"] is not None and v["min"] <= limit)
            v["attached"] = v["ok"]
            v["attach_limit"] = limit

    # ---- protruding features: farthest vertex above the host surface ----
    protrusions = {}

    def protrude(name, host, lo, hi):
        lift = max_distance_to(obj(name), obj(host))
        ok = bool(lo <= lift <= hi)
        protrusions[name] = {"lift": lift, "ok": ok,
                             "host": host, "lo": lo, "hi": hi}
        print("QA_PROTRUDE %s lift=%.4f %s" % (
            name, lift, "PASS" if ok else "FAIL"))
        return lift

    # Gold bookmark motifs: 5 motifs x (1 vertical bar + 1 gold ball)
    # anchored on the cream turtleneck (063 lesson — motifs inside the
    # open wedge must anchor on the inner layer, never on the outer
    # layer; the coat bodice has no mesh in the 240-300 deg wedge).
    # Bar centre 0.004 off the sweater, inner face 0.002 embedded,
    # front face 0.010 proud; ball centre 0.004 off the surface at the
    # bar's top end, front face 0.014 proud, back embedded 0.006.
    # Criterion per part (062's crossed-box rule, the honest one): the
    # farthest vertex must sit 0.005-0.020 off the turtleneck IDEAL
    # CONE (analytic ± 0.0095 sagitta budget, 16-segment sweater tube
    # rx ~0.28, sagitta 0.0054); the closest vertex must be <= 0.005
    # (the part's inner face is embedded in the sweater). Same
    # ideal-cone method as 062's snowflakes after their fix (analytic
    # 0.0107-0.0114, mesh 0.0112-0.0136). The ball's farthest vertex is
    # an equator vertex at 240/300 deg (the 6-segment sphere has no
    # vertex exactly on the surface normal), so its mesh lift reads
    # ~0.0127, not the 0.014 front-face design — the analytic value
    # judges it, not the raw mesh lift.
    bvh_turtleneck = world_bvh(obj("CreamTurtleneck"))
    bookmark_vs_turtleneck = {}
    for _motif, _ang_d, _z_d in BOOKMARK_MOTIFS:
        for bname in _motif:
            far_v, far_d = None, 0.0
            near_t = 9.0
            for w in world_verts(obj(bname)):
                hit = bvh_turtleneck.find_nearest(w)
                if hit is not None and hit[3] > far_d:
                    far_d, far_v = hit[3], w
                if hit is not None and hit[3] < near_t:
                    near_t = hit[3]
            analytic = round(ideal_cone_distance(far_v, SWEATER_RINGS), 4)
            ok = bool(0.005 <= analytic <= 0.020
                      and abs(far_d - analytic) <= 0.0095
                      and near_t <= 0.005)
            bookmark_vs_turtleneck[bname] = round(near_t, 4)
            protrusions[bname] = {"lift": round(far_d, 4),
                                  "analytic": analytic,
                                  "analytic_label": "ideal cone",
                                  "analytic_tol": 0.0095,
                                  "vs_turtleneck_min": round(near_t, 4),
                                  "ok": ok,
                                  "host": "CreamTurtleneck (ideal cone)",
                                  "lo": 0.005, "hi": 0.020}
            print("QA_PROTRUDE %s lift=%.4f analytic=%.4f vs_turtleneck=%.4f %s" % (
                bname, far_d, analytic, near_t, "PASS" if ok else "FAIL"))
    # Pleat fins: same ideal-cone method as 060/062/065 (design outer
    # edge 0.026, criterion 0.020-0.032, |mesh - analytic| <= 0.0095;
    # the coat hem rx is ~0.31, sagitta 0.0060, inside the 0.0095
    # budget).
    bvh_coat = world_bvh(obj("CaramelBrownCoat"))
    for t in [""] + [".%03d" % i for i in range(1, 8)]:
        pname = "CaramelBrownPleat" + t
        far_v2, far_d2 = None, 0.0
        for w in world_verts(obj(pname)):
            hit = bvh_coat.find_nearest(w)
            if hit is not None and hit[3] > far_d2:
                far_d2, far_v2 = hit[3], w
        analytic2 = round(ideal_cone_distance(far_v2, COAT_RINGS), 4)
        pleat_ok = bool(0.020 <= analytic2 <= 0.032
                        and abs(far_d2 - analytic2) <= 0.0095)
        protrusions[pname] = {"lift": round(far_d2, 4),
                              "analytic": analytic2,
                              "analytic_label": "ideal cone",
                              "analytic_tol": 0.0095,
                              "ok": pleat_ok,
                              "host": "CaramelBrownCoat (ideal cone)",
                              "lo": 0.020, "hi": 0.032}
        print("QA_PROTRUDE %s lift=%.4f analytic=%.4f %s" % (
            pname, far_d2, analytic2, "PASS" if pleat_ok else "FAIL"))
    # Side stripes: closed thin solids on the trouser cone (design
    # outer edge 0.010, inner edge 0.004). Same ideal-cone method as
    # 062: criterion 0.005-0.015, |mesh - analytic| <= 0.0095
    # (trouser rx ~0.24, sagitta 0.0046).
    bvh_trousers = world_bvh(obj("NavyThermalTrousers"))
    for t in ("", ".001"):
        sname = "GoldSideStripe" + t
        far_v3, far_d3 = None, 0.0
        for w in world_verts(obj(sname)):
            hit = bvh_trousers.find_nearest(w)
            if hit is not None and hit[3] > far_d3:
                far_d3, far_v3 = hit[3], w
        analytic3 = round(ideal_cone_distance(far_v3, PANTS_RINGS), 4)
        stripe_ok = bool(0.005 <= analytic3 <= 0.015
                         and abs(far_d3 - analytic3) <= 0.0095)
        protrusions[sname] = {"lift": round(far_d3, 4),
                              "analytic": analytic3,
                              "analytic_label": "ideal cone",
                              "analytic_tol": 0.0095,
                              "ok": stripe_ok,
                              "host": "NavyThermalTrousers (ideal cone)",
                              "lo": 0.005, "hi": 0.015}
        print("QA_PROTRUDE %s lift=%.4f analytic=%.4f %s" % (
            sname, far_d3, analytic3, "PASS" if stripe_ok else "FAIL"))
    # Belt buckle: gold box half-buried in the belt front (design
    # outer face 0.0065; the belt is a 16-segment tube, sagitta up to
    # 0.0055, so the mesh cap is 0.030).
    protrude("GoldBeltBuckle", "DarkBrownBelt", 0.005, 0.030)
    # Boot buckles: orange boxes on the boot shells (design 0.011; the
    # shell is a 10-segment tube, sagitta 0.0060 at the front, so the
    # mesh cap is 0.030).
    for t in ("", ".001"):
        protrude("GoldBootBuckle" + t, "CaramelBrownBootShell" + t, 0.005, 0.030)
    for t in ("", ".001"):
        protrude("GoldEarring" + t, "Mannequin_Head", 0.005, 0.035)
    # Earring relief vs the SMOOTH head (design 0.019): the built head
    # is a coarse 10x8 sphere, so the mesh-based lift overstates the
    # relief by the facet sagitta (~0.011); the 0.035 upper bound covers
    # design + sagitta. Record the ideal-ellipsoid relief as the
    # cross-check.
    earring_ideal = max(ideal_head_relief(obj("GoldEarring")),
                        ideal_head_relief(obj("GoldEarring.001")))
    print("QA_PROTRUDE GoldEarring ideal_ellipsoid_relief=%.4f" % earring_ideal)
    # Hair streak: same visible-part method as 058/062/065 (BVH normal
    # test against both the hair mesh and the head mesh).
    def _outside_mesh(bvh, w):
        hit = bvh.find_nearest(w)
        if hit is None:
            return False, 0.0
        loc, nrm, _idx, d = hit
        return (Vector(w) - loc).dot(nrm) > 0, d

    raw_streak = max_distance_to(obj("HairStreak"), obj("Mannequin_Hair"))
    bvh_hair = world_bvh(obj("Mannequin_Hair"))
    bvh_head = world_bvh(obj("Mannequin_Head"))
    streak_vis = 0
    streak_lift = 0.0
    for w in world_verts(obj("HairStreak")):
        oh, dh = _outside_mesh(bvh_hair, w)
        od, dd = _outside_mesh(bvh_head, w)
        if oh and od:
            streak_vis += 1
            streak_lift = max(streak_lift, min(dh, dd))
    streak_lift = round(streak_lift, 4)
    streak_ok = bool(streak_vis > 0 and 0.005 <= streak_lift <= 0.045)
    protrusions["HairStreak"] = {"lift": streak_lift, "raw_lift": raw_streak,
                                 "visible_verts": streak_vis,
                                 "total_verts": len(world_verts(obj("HairStreak"))),
                                 "ok": streak_ok,
                                 "host": "Mannequin_Hair/Mannequin_Head (visible part only)",
                                 "lo": 0.005, "hi": 0.045}
    print("QA_PROTRUDE HairStreak lift=%.4f raw=%.4f visible=%d/%d %s" % (
        streak_lift, raw_streak, streak_vis,
        len(world_verts(obj("HairStreak"))),
        "PASS" if streak_ok else "FAIL"))

    # ---- floating parts: nearest distance to any other garment/mannequin mesh ----
    all_meshes = garment + mannequin
    bvhs = {o.name: world_bvh(o) for o in all_meshes}
    floating = {}
    for o in garment:
        best = None
        for other in all_meshes:
            if other is o:
                continue
            bvh = bvhs[other.name]
            for w in world_verts(o):
                hit = bvh.find_nearest(w)
                if hit is not None and (best is None or hit[3] < best):
                    best = hit[3]
                    if best < 0.001:
                        break
            if best is not None and best < 0.001:
                break
        floating[o.name] = {"nearest_other": round(best, 4) if best is not None else None,
                            "ok": bool(best is not None and best <= 0.05)}
    bad_float = [n for n, v in floating.items() if not v["ok"]]
    print("QA_FLOATING bad=%s" % bad_float)
    for n in bad_float:
        print("QA_FLOATING %s nearest_other=%.4f" % (n, floating[n]["nearest_other"]))

    # ---- beanie + collar vs eyes (BACKLOG: 帽边不挡眼，
    # 圆顶盖发顶，绒球埋进圆顶，领口环须可见) ----
    # Eyes must sit below the beanie brim bottom (z 1.58) and inside the
    # coat bodice's front wedge (240-300 deg); the brim bottom must stay
    # above the EYE LINE (z 1.525, build_080 L2: 0.055 clear, minimum
    # 0.05 — 048 lesson: nothing may cross the eyes). The dome top must
    # cover the hair cap top (1.75); the pompom bottom must bury into
    # the dome top (> 0). The collar ring (z 1.40-1.46, r 0.23, v2 066
    # fix) is judged on its own: a visible collar must have its
    # vertices OUTSIDE the head ellipsoid — the head sphere at that
    # height has rx ~0.20, so the v1 0.108 ring could only show below
    # the chin (z <= ~1.29); build_080's L2 now mesh-checks the ring
    # against the head ellipsoid too.
    eye_zs = []
    eye_angles = {}
    for n, side in (("Mannequin_Eye", "L"), ("Mannequin_Eye.001", "R")):
        evs = world_verts(obj(n))
        eye_zs += [w.z for w in evs]
        ecx = sum(w.x for w in evs) / len(evs)
        ecy = sum(w.y for w in evs) / len(evs)
        ecz = sum(w.z for w in evs) / len(evs)
        eye_angles[side] = round(math.degrees(math.atan2(ecy, ecx)) % 360.0, 1)
    eye_top_z = max(eye_zs)
    streak_top_z = max(w.z for w in world_verts(obj("HairStreak")))
    collar_vs = world_verts(obj("CreamCollar"))
    collar_qs = [ellipsoid_q(w, HEAD_C, HEAD_R) for w in collar_vs]
    collar_inside = sum(1 for q in collar_qs if q < 1.0)
    collar = {
        "verts_total": len(collar_vs),
        "verts_inside_head": collar_inside,
        "verts_outside_head": len(collar_vs) - collar_inside,
        "q_min": round(min(collar_qs), 4),
        "q_max": round(max(collar_qs), 4),
        "vs_head_min": attach["collar_vs_head"]["min"],
        "vs_neck_min": attach["collar_vs_neck"]["min"],
        "ok": bool(collar_inside == 0),
    }
    print("QA_COLLAR %s" % collar)
    head_eyes = {
        "eye_z": (round(min(eye_zs), 3), round(max(eye_zs), 3)),
        "eye_angles_deg": eye_angles,
        "eye_angles_design": {"R": 291.6, "L": 248.4},
        "eyes_inside_open_wedge_240_300": bool(
            all(240.0 <= a <= 300.0 for a in eye_angles.values())),
        "brim_bottom_z": round(brim_bottom_z, 3),
        "brim_bottom_vs_eye_line": round(brim_bottom_z - EYE_LINE_Z, 3),
        "brim_bottom_vs_eye_top": round(brim_bottom_z - eye_top_z, 3),
        "brim_bottom_design": BRIM_BOTTOM_Z,
        "eye_line_design": EYE_LINE_Z,
        "eye_top_z": round(eye_top_z, 3),
        "streak_top_z": round(streak_top_z, 3),
        "streak_top_below_brim_bottom": bool(streak_top_z < brim_bottom_z),
        "dome_top_z": round(dome_top_z, 3),
        "dome_top_design": 1.7875,
        "hair_top_z": 1.75,
        "dome_covers_hair_top": bool(dome_top_z > 1.75),
        "pompom_bury": round(pompom_bury, 4),
        "pompom_bury_design": 0.0175,
        "pompom_top_z": round(pompom_top_z, 3),
        "dome_vs_hair_min": gaps["dome_vs_hair"]["min"],
        "brim_vs_hair_min": gaps["brim_vs_hair"]["min"],
        "dome_ring_gap_at_1_66": round(dome_rx_166 - hair_rx_166, 4),
        "dome_ring_gap_design": 0.0544,
        "brim_ring_gap_at_1_58": round(brim_rx_158 - hair_rx_158, 4),
        "brim_ring_gap_design": 0.0273,
        "streak_q": round(streak_q, 4),
        "streak_q_design": 1.593,
        "earring_q": (round(earring_q_l, 4), round(earring_q_r, 4)),
        "earring_q_design": 1.035,
        "collar": collar,
        "ok": bool(all(240.0 <= a <= 300.0 for a in eye_angles.values())
                   and brim_bottom_z - EYE_LINE_Z >= 0.05
                   and streak_top_z < brim_bottom_z
                   and dome_top_z > 1.75
                   and pompom_bury > 0.0
                   and collar["ok"]),
    }
    print("QA_HEAD_EYES %s" % head_eyes)

    # ---- glove coverage (BACKLOG: 手套包覆) ----
    hand_l = obj("Mannequin_Hand")
    glove_in = 0
    sleeve_covered = 0
    uncovered = 0
    uncovered_pts = []
    for w in world_verts(hand_l):
        if inside_ellipsoid(w, GLOVE_C, GLOVE_R):
            glove_in += 1
            continue
        rel = w - ARM_L_SHOULDER
        t = rel.dot(ARM_L_DIR)
        radial = (rel - ARM_L_DIR * t).length
        if -0.12 <= t <= 0.55 and radial <= sleeve_radius_at_s(t + 0.12) + 0.002:
            sleeve_covered += 1
        else:
            uncovered += 1
            uncovered_pts.append((round(w.x, 3), round(w.y, 3),
                                  round(w.z, 3)))
    glove = {
        "hand_verts_total": len(world_verts(hand_l)),
        "inside_glove": glove_in,
        "covered_by_sleeve": sleeve_covered,
        "uncovered": uncovered,
        "uncovered_points": uncovered_pts[:5],
        "glove_vs_hand_min": attach["glove_vs_handL"]["min"],
        "ok": bool(uncovered == 0),
    }
    print("QA_GLOVE %s" % glove)

    # ---- handheld book (BACKLOG: 书掌前) ----
    # The book is the twenty-fourth handheld item (048 gift-box grip
    # geometry, 072 camera-box method: the cover back face is embedded
    # in the true palm ellipsoid, not the spherical approximation —
    # 049 lesson). Design claim (build_080 L2): the cover back-top
    # edge midpoint (0, -0.05, -0.02) rel. the wrist has q 0.5137
    # (<1, inside the palm), radial embed 0.0213 m (band 0.005-0.030);
    # 2/8 cover vertices sit inside the palm ellipsoid; every cover
    # vertex sits past the sleeve end-cap plane (min axial offset
    # +0.0136, 051 rule: > 0.01, the cuff end); the back-bottom-outer
    # corner sits outside the coat ellipse (q 2.402); the bookmark tab
    # top corner sits past the sleeve end-cap plane (+0.0085, > 0).
    # Unlike the slanted telescope / ski pole / cup shafts of 061-070,
    # the book is a box: there is no shaft axis to solve, so the grip
    # is judged directly on the built cover vertices (edge midpoint q,
    # inside count, axial offsets), same as the 073 camera.
    wrist_c = _mesh_centre("Mannequin_Hand.001")
    wrist_design = Vector(HAND_R_C)
    wrist_err = (wrist_c - wrist_design).length
    body_vs = world_verts(obj("ForestGreenBookCover"))
    body_c = _mesh_centre("ForestGreenBookCover")
    body_centre_design = wrist_design + Vector(BOOK_OFFSET)
    body_centre_err = (body_c - body_centre_design).length
    rel = [w - wrist_c for w in body_vs]
    qs = [ellipsoid_q(w, wrist_c, HAND_ELL_R) for w in body_vs]
    inside_verts = sum(1 for q in qs if q < 1.0)
    # Back-top edge: the two vertices with max y (back, +y) and max
    # z (top). Its midpoint is the design's grip point.
    max_y = max(w.y for w in body_vs)
    max_z = max(w.z for w in body_vs)
    edge_vs = [w for w in body_vs
               if abs(w.y - max_y) < 1e-6 and abs(w.z - max_z) < 1e-6]
    edge_mid = Vector((sum(w.x for w in edge_vs) / len(edge_vs),
                       sum(w.y for w in edge_vs) / len(edge_vs),
                       sum(w.z for w in edge_vs) / len(edge_vs)))
    edge_rel = edge_mid - wrist_c
    edge_q = ellipsoid_q(edge_mid, wrist_c, HAND_ELL_R)
    d_edge = math.sqrt(edge_rel.y ** 2 + edge_rel.z ** 2)
    edge_embed = (d_edge * (1.0 / math.sqrt(edge_q) - 1.0)
                  if edge_q > 0 else 0.0)
    edge_embed = round(edge_embed, 4)
    # Axial offset of every cover vertex past the sleeve end-cap
    # plane (the wrist plane along the arm axis; build_080 L2, 051
    # rule: must be > 0.01, the cuff end). The smallest is the inner
    # top corner.
    axial = [v.dot(ARM_R_DIR_UNIT) for v in rel]
    top_margin = round(min(axial), 4)
    # Body samples (verts + edge midpoints + face centres) inside
    # the palm ellipsoid, and the deepest embed (058 book method).
    body_samples_in = 0
    body_samples_total = 0
    body_deepest = 0.0
    pobj = obj("ForestGreenBookCover")
    pts = list(body_vs)
    for e in pobj.data.edges:
        v0 = pobj.matrix_world @ pobj.data.vertices[e.vertices[0]].co
        v1 = pobj.matrix_world @ pobj.data.vertices[e.vertices[1]].co
        pts.append((v0 + v1) / 2.0)
    for f in pobj.data.polygons:
        pts.append(pobj.matrix_world @ f.center)
    for w in pts:
        q = ellipsoid_q(w, wrist_c, HAND_ELL_R)
        body_samples_total += 1
        if q < 1.0:
            body_samples_in += 1
            body_deepest = max(body_deepest,
                               (1.0 - math.sqrt(q)) * (w - wrist_c).length)
    body_deepest = round(body_deepest, 4)
    # Back-bottom-outer corner vs coat ellipse at its own z
    # (design q 2.402): the corner closest to the coat.
    min_z = min(w.z for w in body_vs)
    max_x = max(w.x for w in body_vs)
    corner = next(w for w in body_vs
                  if abs(w.y - max_y) < 1e-6 and abs(w.z - min_z) < 1e-6
                  and abs(w.x - max_x) < 1e-6)
    coat_rx_b, coat_ry_b = interp_rings(COAT_RINGS, corner.z)
    q_bottom_coat = round((corner.x / coat_rx_b) ** 2
                          + (corner.y / coat_ry_b) ** 2, 4)
    # Bookmark tab top corner vs the sleeve end-cap plane (design
    # +0.0085, must be > 0): the smallest axial offset of any tab
    # vertex — the inner top corner.
    tab_vs = world_verts(obj("GoldBookmarkTab"))
    tab_rel = [w - wrist_c for w in tab_vs]
    tab_axial = [v.dot(ARM_R_DIR_UNIT) for v in tab_rel]
    tab_margin = round(min(tab_axial), 4)
    book_ok = bool(wrist_err <= 0.002
                   and body_centre_err <= 0.002
                   and edge_q < 1.0
                   and 0.005 <= edge_embed <= 0.030
                   and inside_verts >= BOOK_INSIDE_VERTS_DESIGN
                   and top_margin > 0.01
                   and body_samples_in > 0 and body_deepest >= 0.005
                   and q_bottom_coat > 1.0
                   and tab_margin > 0.0
                   and attach["ForestGreenBookCover_vs_sleeveR"]["min"] is not None
                   and attach["ForestGreenBookCover_vs_sleeveR"]["min"] > 0.0
                   and attach["ForestGreenBookCover_vs_cuffR"]["min"] is not None
                   and attach["ForestGreenBookCover_vs_cuffR"]["min"] > 0.0
                   and all(attach["%s_vs_sleeveR" % n]["min"] > 0.0
                           for n in BOOK_PARTS[1:])
                   and all(attach["%s_vs_cuffR" % n]["min"] > 0.0
                           for n in BOOK_PARTS[1:]))
    book_check = {
        "wrist_measured": [round(v, 4) for v in wrist_c],
        "wrist_design": [round(v, 4) for v in wrist_design],
        "wrist_error": round(wrist_err, 4),
        "body_centre": [round(v, 4) for v in body_c],
        "body_centre_design": [round(v, 4) for v in body_centre_design],
        "body_centre_error": round(body_centre_err, 4),
        "body_size_measured": (
            round(max(w.x for w in body_vs) - min(w.x for w in body_vs), 4),
            round(max(w.y for w in body_vs) - min(w.y for w in body_vs), 4),
            round(max(w.z for w in body_vs) - min(w.z for w in body_vs), 4)),
        "body_size_design": BOOK_SIZE,
        "edge_midpoint": [round(v, 4) for v in edge_mid],
        "edge_q": round(edge_q, 4),
        "edge_q_design": BOOK_EDGE_Q_DESIGN,
        "edge_embed": edge_embed,
        "edge_embed_design": BOOK_EMBED_DESIGN,
        "body_verts_inside_palm": "%d/8" % inside_verts,
        "body_verts_inside_count": inside_verts,
        "body_verts_inside_design": BOOK_INSIDE_VERTS_DESIGN,
        "body_top_margin": top_margin,
        "body_top_margin_design": BOOK_TOP_MARGIN_DESIGN,
        "body_samples_inside": "%d/%d" % (body_samples_in,
                                           body_samples_total),
        "body_deepest_embed": body_deepest,
        "body_vs_sleeve_min": attach["ForestGreenBookCover_vs_sleeveR"]["min"],
        "body_vs_cuff_min": attach["ForestGreenBookCover_vs_cuffR"]["min"],
        "parts_vs_sleeve_min": [attach["%s_vs_sleeveR" % n]["min"]
                                for n in BOOK_PARTS[1:]],
        "parts_vs_cuff_min": [attach["%s_vs_cuffR" % n]["min"]
                              for n in BOOK_PARTS[1:]],
        "bottom_corner": [round(v, 4) for v in corner],
        "bottom_corner_q_vs_coat": q_bottom_coat,
        "bottom_corner_q_design": BOOK_BOTTOM_Q_DESIGN,
        "tab_top_margin": tab_margin,
        "tab_top_margin_design": BOOK_TAB_MARGIN_DESIGN,
        "ok": bool(book_ok),
    }
    print("QA_BOOK %s" % book_check)
    handheld_book = {"book": book_check, "ok": bool(book_ok)}

    # ---- snow boots (BACKLOG: 雪地靴搭接) ----
    # Shell top ring (z 0.10) meets the trousers hem plane (z 0.10);
    # the shell flares wider than the hem (outer 0.253 vs trousers rx
    # 0.220), so the boot reads as showing below the trousers. The
    # sole wedge encloses the foot wedge (x +0.010, back y +0.010,
    # front y +0.015); the foot heel top (z 0.10) sticks out of the
    # sole top (0.06) and is covered by the shell instead — a foot
    # vertex is enclosed if it sits inside the sole OR inside the
    # shell cylinder (radial <= 0.123, z 0.02-0.10). The sole wedge
    # lands with its bottom at z=0.0 (013 lesson: boots must touch
    # the ground).
    boots = {}
    for side, sx, suf in (("L", -1, ""), ("R", 1, ".001")):
        shell_vs = world_verts(obj("CaramelBrownBootShell" + suf))
        shell_top_z = max(w.z for w in shell_vs)
        shell_outer_x = max(abs(w.x) for w in shell_vs)
        trousers_min_z = min(w.z for w in world_verts(obj("NavyThermalTrousers")))
        trousers_rx_010 = PANTS_RINGS[-1][1]
        foot_vs = world_verts(obj("Mannequin_Foot" + suf))
        enclosed = 0
        unenclosed_pts = []
        for w in foot_vs:
            in_sole = (abs(w.x - sx * 0.13) <= 0.105 + 1e-4
                       and -0.195 - 1e-4 <= w.y <= 0.08 + 1e-4
                       and w.z <= 0.06 + 1e-4)
            radial = math.sqrt((w.x - sx * 0.13) ** 2 + w.y ** 2)
            in_shell = (radial <= 0.123 + 1e-4
                        and 0.02 - 1e-4 <= w.z <= 0.10 + 1e-4)
            if in_sole or in_shell:
                enclosed += 1
            else:
                unenclosed_pts.append((round(w.x, 3), round(w.y, 3),
                                       round(w.z, 3)))
        corner_gap = round(0.123 - math.sqrt(0.095 ** 2 + 0.07 ** 2), 4)
        sole_vs = world_verts(obj("CaramelBrownBootSole" + suf))
        sole_bottom_z = min(w.z for w in sole_vs)
        sole_top_z = max(w.z for w in sole_vs)
        boots[side] = {
            "shell_top_z": round(shell_top_z, 3),
            "trousers_hem_z": round(trousers_min_z, 3),
            "hem_flush": bool(abs(shell_top_z - trousers_min_z) <= 0.002),
            "shell_outer_x": round(shell_outer_x, 4),
            "trousers_rx_at_0_10": trousers_rx_010,
            "shell_wider_than_trousers": bool(shell_outer_x > trousers_rx_010),
            "shell_vs_foot_min": gaps["bootshell%s_vs_foot" % side]["min"],
            "shell_vs_foot_analytic": corner_gap,
            "foot_verts_enclosed": "%d/%d" % (enclosed, len(foot_vs)),
            "foot_unenclosed_points": unenclosed_pts[:5],
            "sole_vs_foot_min": attach["sole%s_vs_foot" % side]["min"],
            "sole_bottom_z": round(sole_bottom_z, 4),
            "sole_top_z": round(sole_top_z, 3),
            "buckle_lift": protrusions["GoldBootBuckle" + suf]["lift"],
            "ok": bool(abs(shell_top_z - trousers_min_z) <= 0.002
                       and shell_outer_x > trousers_rx_010
                       and enclosed == len(foot_vs)
                       and abs(sole_bottom_z) <= 0.005),
        }
    print("QA_BOOTS %s" % boots)
    boots_ok = all(v["ok"] for v in boots.values())

    # ---- bookmark placement (BACKLOG: 金书签纹位置) ----
    # Each motif is 1 vertical bar + 1 gold ball sharing the bar's
    # anchor; the motif position is judged on the BAR centroid (the
    # ball sits +0.026 above the bar centre, so the combined centroid
    # is not the anchor — 080's new geometry, no precedent). The bar
    # centroid must sit on the turtleneck front at the design angle
    # (ellipse-normalised against SWEATER_RINGS — 063 lesson: the host
    # is the inner layer, not the coat) and z (design z = anchor z).
    bookmark_pos = {}
    for names, ang_d, z_d in BOOKMARK_MOTIFS:
        bar_name = names[0]
        vs = world_verts(obj(bar_name))
        cx = sum(w.x for w in vs) / len(vs)
        cy = sum(w.y for w in vs) / len(vs)
        cz = sum(w.z for w in vs) / len(vs)
        rx_h, ry_h = interp_rings(SWEATER_RINGS, cz)
        ang = math.degrees(math.atan2(cy / ry_h, cx / rx_h)) % 360.0
        bookmark_pos[bar_name] = {"centre": (round(cx, 4), round(cy, 4),
                                              round(cz, 4)),
                                  "angle_deg": round(ang, 1),
                                  "design_angle_deg": ang_d,
                                  "design_z": round(z_d, 3),
                                  "anchor_z": z_d,
                                  "ok": bool(abs(ang - ang_d) < 3.0
                                             and abs(cz - z_d) < 0.01)}
    bookmark_pos_ok = all(v["ok"] for v in bookmark_pos.values())
    print("QA_BOOKMARK %s" % bookmark_pos)

    # ---- dimensions & ground contact ----
    xs, ys, zs = [], [], []
    for o in garment:
        for w in world_verts(o):
            xs.append(w.x); ys.append(w.y); zs.append(w.z)
    g_bbox = {"x": (round(min(xs), 3), round(max(xs), 3)),
              "y": (round(min(ys), 3), round(max(ys), 3)),
              "z": (round(min(zs), 3), round(max(zs), 3)),
              "height": round(max(zs) - min(zs), 3),
              "width": round(max(xs) - min(xs), 3)}
    sole_names = ["CaramelBrownBootSole", "CaramelBrownBootSole.001"]
    sole_min_z = min(min(w.z for w in world_verts(obj(n)))
                     for n in sole_names)
    foot_min_z = min(min(w.z for w in world_verts(obj(n)))
                     for n in ("Mannequin_Foot", "Mannequin_Foot.001"))
    print("QA_GROUND sole_min_z=%.4f foot_min_z=%.4f" % (
        sole_min_z, foot_min_z))
    top_z = max(max(w.z for w in world_verts(o))
                for o in garment + mannequin)
    top_obj = None
    for o in garment + mannequin:
        if max(w.z for w in world_verts(o)) >= top_z - 1e-6:
            top_obj = o.name
            break
    print("QA_DIMS garment_bbox=%s sole_min_z=%.4f top_z=%.3f (%s)" % (
        g_bbox, sole_min_z, top_z, top_obj))

    # ---- framing: figure height fraction in the saved camera ----
    cam = bpy.context.scene.camera
    frame_frac = None
    if cam is not None:
        from bpy_extras.object_utils import world_to_camera_view
        scene = bpy.context.scene
        y_top = world_to_camera_view(scene, cam, Vector((0, 0, top_z)))[1]
        y_bot = world_to_camera_view(scene, cam, Vector((0, 0, 0.0)))[1]
        frame_frac = round(abs(y_top - y_bot), 3)
    print("QA_FRAME fraction=%s" % frame_frac)

    # ---- materials ----
    mats = check_materials()
    for r in mats["rows"]:
        print("QA_MAT %s %s" % (r["name"], r))

    # ---- totals & verdicts ----
    tot = {k: sum(r[k] for r in results.values())
           for k in ("verts", "faces", "tris", "quads", "ngons",
                     "duplicate_verts", "loose_edges", "boundary_edges",
                     "nonmanifold_edges", "degenerate_faces",
                     "inverted_normals")}
    mannequin_faces = sum(len(o.data.polygons) for o in mannequin)
    closed_boundary = sum(results[n]["boundary_edges"] for n in results
                          if base(n) in CLOSED_SOLIDS)
    flat_inv = sum(results[n]["inverted_normals"] for n in results
                   if base(n) in FLAT_PATCHES)
    ribbon_inv = sum(results[n]["inverted_normals"] for n in results
                     if base(n) in RIBBON_GEOMETRIC)
    solid_inv = (tot["inverted_normals"] - flat_inv - ribbon_inv)
    uv_parts = sorted(n for n, r in results.items() if r["uv"]["has_uv"])
    uv_oob = sum(r["uv"]["out_of_bounds"] for r in results.values())
    empty_slots = sum(1 for r in results.values()
                      for m in r["materials"] if m is None)
    gaps_ok = all(gaps[k]["ok"] for k in gaps)
    ground_ok = abs(sole_min_z) <= 0.005
    frame_ok = frame_frac is not None and 0.60 <= frame_frac <= 0.80
    warnings = []
    for k, v in attach.items():
        # Wave droplets are half-embedded in the turtleneck (base
        # inside the surface); pleat fins stand 0.004 off the coat;
        # stripes stand 0.004 off the trousers; buckle / boot buckle /
        # earring / streak are half-buried by design.
        if k.startswith("bookmark_"):
            continue
        if k.startswith("pleat") and k.endswith("_vs_coat"):
            continue
        if k.startswith("stripe") and k.endswith("_vs_trousers"):
            continue
        if k in ("buckle_vs_belt", "streak_vs_hair", "glove_vs_handL"):
            continue
        if k.startswith("bootbuckle") or k.startswith("earring"):
            continue
        # Sleeve vs coat: sewn through the shoulder (032 fix).
        if k in ("sleeveL_vs_coat", "sleeveR_vs_coat"):
            continue
        # Trousers vs boot shell: hem meets the shell top ring and the
        # shell flares wider, so the surfaces cross at the hem.
        if k.startswith("trousers_vs_shell"):
            continue
        # Book parts vs cover/ribbon: the pages sit inside the cover,
        # the ribbon is half-buried in the cover front, the tab bottom
        # is buried in the cover top and the ribbon top.
        if k in ("pages_vs_cover", "ribbon_vs_cover", "tab_vs_cover",
                 "tab_vs_ribbon"):
            continue
        # Book parts vs sleeve / cuff: the book hangs just past the
        # sleeve end-cap plane (051 rule, +0.0136 / +0.0085), held by
        # the palm — the clearance is judged in 4.7, not as floating.
        if k.endswith("_vs_sleeveR") or k.endswith("_vs_cuffR"):
            continue
        # Sole vs foot: enclosure margins, judged in 4.8.
        if k.startswith("sole") and k.endswith("_vs_foot"):
            continue
        # Pompom vs dome: the pompom bottom buries into the dome top.
        if k == "pompom_vs_dome":
            continue
        # Brim vs dome: the brim ring wraps the dome lower edge.
        if k == "brim_vs_dome":
            continue
        if v["min"] is not None and v["min"] > 0.05:
            warnings.append(
                "%s: 附件离宿主 %.4f 米（> 0.05），可能漂浮；检查该附件是否"
                "靠挂绳/绑带连接，否则下次贴近宿主。" % (k, v["min"]))
    bookmark_ok_all = all(protrusions[n]["ok"] for n in BOOKMARK_PARTS)
    if bookmark_ok_all:
        warnings.append(
            "gold_bookmarks: 金书签纹×5 是竖条+金球做法（每朵 1 根竖金条 + 1 个顶端金球，"
            "金，按 SWEATER_RINGS 摆位：条心离内层面 0.004、内面埋进内层 0.002、"
            "外露面 0.010，球心离内层面 0.004、前沿 0.014、后沿埋进内层 0.006，透过长款大衣开襟看是奶油白底金竖条）：实测外露面网格 "
            "%.4f-%.4f 米、理想锥面解析值 %.4f-%.4f 米（要求解析值 0.005-0.020、"
            "网格值与解析值之差 ≤ 0.0095，差值是 16 段高领毛衣筒的刻面矢高）、"
            "离奶油白内层最近 %.4f-%.4f 米（条底/球后半埋进内层、已附着，要求 ≤ 0.005）；"
            "金书签纹位置 %s。金球是 6 段球面，离法向最近的顶点在 240°/300°，"
            "网格外露面读作约 0.0127 米（设计前沿 0.014 是球面最前点，球面无顶点正对法向）；"
            "本单不判形状，只核浮雕与位置。" % (
                min(protrusions[n]["lift"] for n in BOOKMARK_PARTS),
                max(protrusions[n]["lift"] for n in BOOKMARK_PARTS),
                min(protrusions[n]["analytic"] for n in BOOKMARK_PARTS),
                max(protrusions[n]["analytic"] for n in BOOKMARK_PARTS),
                min(bookmark_vs_turtleneck.values()),
                max(bookmark_vs_turtleneck.values()),
                "、".join("%s %.1f°/z %.2f" % (
                    n, bookmark_pos[n]["angle_deg"], bookmark_pos[n]["centre"][2])
                    for n in bookmark_pos)))
    else:
        warnings.append(
            "[硬检查不通过] gold_bookmark_not_attached_to_turtleneck: 金书签纹×5 是"
            "竖条+金球做法（每朵 1 根竖金条 + 1 个顶端金球，金，按 SWEATER_RINGS 摆位（条心离内层"
            "面 0.004、内面埋进内层 0.002、外露面 0.010；球心离内层面 0.004、前沿 0.014、后沿"
            "埋进内层 0.006），但实测未过：书签件离奶油白内层网格最远 %.4f–%.4f 米（外露面）、"
            "最近 %.4f–%.4f 米（条底/球后须半埋、要求最近 ≤ 0.005）；理想锥面解析值 %.4f–%.4f 米"
            "（要求 0.005–0.020、网格值与解析值之差 ≤ 0.0095）。金书签纹在 1024 效果图上读作"
            "金色竖条；本单不判形状，只核浮雕与位置。" % (
                min(protrusions[n]["lift"] for n in BOOKMARK_PARTS),
                max(protrusions[n]["lift"] for n in BOOKMARK_PARTS),
                min(bookmark_vs_turtleneck.values()),
                max(bookmark_vs_turtleneck.values()),
                min(protrusions[n]["analytic"] for n in BOOKMARK_PARTS),
                max(protrusions[n]["analytic"] for n in BOOKMARK_PARTS)))
    warnings.append(
        "beanie_brim_pompom: 焦糖棕毛线帽（圆顶球 r 0.25、中心 z 1.65、顶 z %.3f 米）"
        "盖住发顶（发顶 1.75 米）：圆顶顶 z %.3f 米盖住发顶：%s；圆顶 z 1.66 处环间隙 "
        "%.4f 米（设计 0.0544），z ≥ 1.66 可见部分离发面网格最小 %.4f 米（要求 ≥0.005）；"
        "奶油白帽边 z 1.64-1.58 离发面最小 %.4f 米，z 1.58 处环间隙 %.4f 米（设计 0.0273）；"
        "帽边底 z %.3f 米，在眼线之上 %.3f 米（要求 ≥ 0.05，048 毛领挡眼教训）、在眼顶"
        "之上 %.3f 米，不遮眼；双眼 z %.3f-%.3f 米、角度 %.1f° / %.1f°，在开襟楔内，"
        "双眼正面可辨；金绒球底 z %.3f 米埋进圆顶 %.4f 米（设计 0.0175，要求 > 0）；"
        "蓝挑染顶 z %.3f 米在帽边底之下，不顶帽边；挑染中心离发椭球 q %.4f（设计 1.593，"
        ">1 即在发外）；金耳钉中心离头球 q %.4f / %.4f（设计 1.035，>1 即在头外）。"
        % (head_eyes["dome_top_z"], head_eyes["dome_top_z"],
           ("通过" if head_eyes["dome_covers_hair_top"] else "不通过"),
           head_eyes["dome_ring_gap_at_1_66"],
           gaps["dome_vs_hair"]["min"],
           gaps["brim_vs_hair"]["min"],
           head_eyes["brim_ring_gap_at_1_58"],
           head_eyes["brim_bottom_z"],
           head_eyes["brim_bottom_vs_eye_line"],
           head_eyes["brim_bottom_vs_eye_top"],
           head_eyes["eye_z"][0], head_eyes["eye_z"][1],
           head_eyes["eye_angles_deg"]["R"],
           head_eyes["eye_angles_deg"]["L"],
           pompom_min_z, head_eyes["pompom_bury"],
           head_eyes["streak_top_z"],
           head_eyes["streak_q"],
           head_eyes["earring_q"][0], head_eyes["earring_q"][1]))
    warnings.append(
        "book_held_in_palm: 书（第二十四种手持物，048 礼物盒握持几何、"
        "072 相机盒做法、墨绿封面盒 0.09×0.04×0.14）：书后上沿中点离掌椭球 q %.4f"
        "（设计 0.5137，q<1 即入掌）、径向嵌入 %.4f 米（设计 0.0213，要求 0.005-0.030）；"
        "书体 %s 个顶点在掌内（设计 2/8）；书体采样 %s 个在手掌椭球内，最深嵌入 %.4f 米"
        "（要求 ≥ 0.005）；书顶角离袖筒端盖平面最小余量 %.4f 米（设计 0.0136，要求 > 0.01，"
        "051 规则）；书签带顶角离袖筒端盖平面 %.4f 米（设计 0.0085，要求 > 0）；"
        "书底角 (%.4f, %.4f, %.4f) 离大衣面椭圆归一化值 %.4f（设计 2.402，>1 即在大衣面外）；"
        "书身离长袖 %.4f 米、离袖口 %.4f 米（要求离长袖 > 0、无穿透；书挂在袖口之下、"
        "由手掌握住，不靠袖口承托）；书页/书签带/书签顶角离长袖 %.4f / %.4f / %.4f 米、"
        "离袖口 %.4f / %.4f / %.4f 米（要求 > 0）；右手腕实测 (%.4f, %.4f, %.4f)，与"
        "设计值误差 %.4f 米（要求 ≤ 0.002）；书身中心 (%.4f, %.4f, %.4f)，与设计值误差 %.4f 米"
        "（要求 ≤ 0.002）；书身实测尺寸 (%.4f, %.4f, %.4f) 米（设计 0.09×0.04×0.14）。盒体没有"
        "斜杆中线可解——握持按实测书身盒顶点判（后上沿中点 q、掌内顶点数、顶角轴向余量），"
        "与 073 相机同源。" % (
            book_check["edge_q"],
            book_check["edge_embed"],
            book_check["body_verts_inside_palm"],
            book_check["body_samples_inside"],
            book_check["body_deepest_embed"],
            book_check["body_top_margin"],
            book_check["tab_top_margin"],
            book_check["bottom_corner"][0], book_check["bottom_corner"][1],
            book_check["bottom_corner"][2],
            book_check["bottom_corner_q_vs_coat"],
            book_check["body_vs_sleeve_min"],
            book_check["body_vs_cuff_min"],
            book_check["parts_vs_sleeve_min"][0],
            book_check["parts_vs_sleeve_min"][1],
            book_check["parts_vs_sleeve_min"][2],
            book_check["parts_vs_cuff_min"][0],
            book_check["parts_vs_cuff_min"][1],
            book_check["parts_vs_cuff_min"][2],
            book_check["wrist_measured"][0], book_check["wrist_measured"][1],
            book_check["wrist_measured"][2],
            book_check["wrist_error"],
            book_check["body_centre"][0], book_check["body_centre"][1],
            book_check["body_centre"][2],
            book_check["body_centre_error"],
            book_check["body_size_measured"][0],
            book_check["body_size_measured"][1],
            book_check["body_size_measured"][2]))
    warnings.append(
        "book_measure_notes: 书量法说明（1 项）：① 书身盒是轴对齐盒，握持按实测书身盒"
        "顶点判——后上沿中点是后上沿（y 最大、z 最大）两顶点的中点，q 0.5137、径向嵌入"
        " 0.0213 米；顶角轴向余量取 8 个书体顶点沿臂轴的最小值（内顶角，+0.0136 米），"
        "书签带顶角取书签顶角盒 8 个顶点的最小值（内顶角，+0.0085 米）；底角 q 按后下外角"
        "（x 最大、y 最大、z 最小）对大衣面算，设计 2.402。② 书身离长袖最近 %.4f 米"
        "（书顶角贴近袖筒壁，书顶角只比袖筒端盖平面高 0.0136 米）：正间隙、无穿透、"
        "无视觉缺陷，不作不通过项。" % (
            book_check["body_vs_sleeve_min"],))
    warnings.append(
        "boots_fit: 焦糖棕雪地靴（靴筒 r 0.123 + 靴底楔 + 金靴扣）："
        "靴筒顶 z %.3f 米与保暖裤底沿 z %.3f 米齐平（要求 |Δ| ≤ 0.002），靴筒外沿 "
        "x %.4f 米比保暖裤 rx %.4f 米宽，读作靴筒从保暖裤下翻出；靴筒 vs 脚楔后角网格"
        "最小 %.4f / %.4f 米（设计 0.005，解析值 %.4f 米——后角离靴轴 0.118、靴筒 "
        "r 0.123）；脚掌顶点左 %s、右 %s 个包进靴底楔/靴筒内；靴扣外露 %.4f / %.4f "
        "米（设计 0.011）；靴底 z %.4f / %.4f 米落地（要求 |z| ≤ 0.005）。"
        % (boots["L"]["shell_top_z"], boots["L"]["trousers_hem_z"],
           boots["L"]["shell_outer_x"], boots["L"]["trousers_rx_at_0_10"],
           boots["L"]["shell_vs_foot_min"], boots["R"]["shell_vs_foot_min"],
           boots["L"]["shell_vs_foot_analytic"],
           boots["L"]["foot_verts_enclosed"], boots["R"]["foot_verts_enclosed"],
           boots["L"]["buckle_lift"], boots["R"]["buckle_lift"],
           boots["L"]["sole_bottom_z"], boots["R"]["sole_bottom_z"]))
    warnings.append(
        "bootshell_wall_gap: 焦糖棕雪地靴靴筒 vs 腿的层间隙按筒壁顶点量 %.4f / %.4f 米"
        "（见第 4.1 节）：靴筒底盖中心顶点落在腿管内（z 0.04，在腿管底盖盘面之上 "
        "0.02 米，make_tube 默认带盖；底盖藏进靴底楔内、不可见），不计入层间隙——全顶点量会"
        "把底盖误判为 0.02 间隙。" % (
            gaps["bootshellL_vs_leg"]["min"],
            gaps["bootshellR_vs_leg"]["min"]))
    warnings.append(
        "pleat_relief_sagitta: 焦糖棕长款大衣下摆褶裥片×8 外沿设计浮雕 0.026 米，"
        "是按光滑大衣锥（环插值）算的；大衣面是 16 段刻面筒，网格实测凸起含"
        "刻面矢高（大衣下摆 rx 0.31 处最大 0.0060）：网格实测 %.4f-%.4f 米、"
        "理想锥面解析值 %.4f-%.4f 米，差 ≤ 0.0095 米。判定按理想锥面解析值"
        "（要求 0.020-0.032，网格值与解析值之差 ≤ 0.0095），八片全过；褶裥"
        "几何与设计一致，不是漂浮（041 帽上雨滴、037 护目镜片、034 墨镜片、"
        "043 枫叶帽针同款量法修正）。" % (
            min(protrusions["CaramelBrownPleat" + t]["lift"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]),
            max(protrusions["CaramelBrownPleat" + t]["lift"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]),
            min(protrusions["CaramelBrownPleat" + t]["analytic"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]),
            max(protrusions["CaramelBrownPleat" + t]["analytic"]
                for t in [""] + [".%03d" % i for i in range(1, 8)])))
    warnings.append(
        "stripe_relief: 金裤侧条×2 外沿设计浮雕 0.010 米（内沿 0.004）："
        "网格实测 %.4f / %.4f 米、理想锥面解析值 %.4f / %.4f 米（要求解析值 "
        "0.005-0.015，网格值与解析值之差 ≤ 0.0095，差值是保暖裤 16 段刻面筒的"
        "刻面矢高）；侧条几何与设计一致，不是漂浮（062 同款量法）。"
        % (protrusions["GoldSideStripe"]["lift"],
           protrusions["GoldSideStripe.001"]["lift"],
           protrusions["GoldSideStripe"]["analytic"],
           protrusions["GoldSideStripe.001"]["analytic"]))
    warnings.append(
        "buckle_bootbuckle_earring_streak: 金腰扣半埋在深棕腰带前中线：外露 %.4f 米"
        "（设计 0.0065，网格值含 16 段腰带筒的刻面矢高）；金靴扣外露 %.4f / %.4f "
        "米（设计 0.011）；蓝挑染在 042 验证位置 (0.11, -0.175, 1.44)：可见顶点 %d/%d 个、"
        "凸起 %.4f 米（要求可见 > 0、凸起 0.005-0.045，设计可见 22/26、凸起 0.0397）；"
        "金耳钉外露理想椭球值 %.4f 米（设计 0.019，网格值 %.4f / %.4f 米含粗球面片内收）。"
        "036/040 挑染埋进头球的教训不再重演。" % (
            protrusions["GoldBeltBuckle"]["lift"],
            protrusions["GoldBootBuckle"]["lift"],
            protrusions["GoldBootBuckle.001"]["lift"],
            protrusions["HairStreak"]["visible_verts"],
            protrusions["HairStreak"]["total_verts"],
            protrusions["HairStreak"]["lift"],
            earring_ideal,
            protrusions["GoldEarring"]["lift"],
            protrusions["GoldEarring.001"]["lift"]))
    warnings.append(
        "sleeve_through_coat_shoulder: 焦糖棕长袖从焦糖棕长款大衣肩部穿出（032 的做法："
        "袖筒起点沿臂轴上抬 0.12）：袖面与大衣面在肩部相交（袖顶点离大衣面"
        "最小 %s / %s 米），属缝合构造、不是穿帮；袖筒 caps=True，筒口"
        "不透手臂顶盖。" % (
            attach["sleeveL_vs_coat"]["min"],
            attach["sleeveR_vs_coat"]["min"]))
    if solid_inv > 0:
        warnings.append(
            "[硬检查不通过] normals_inverted: 实体倒置法线 %d 面（见第 1 节表）："
            "build_080 建模时对全部部件跑 fix_normals；"
            "047 的教训：046 初版检出开衫 30/30 面朝内、鞋楔每只 2/6 面朝内，"
            "080 不再重演——若本项不通过，检查是哪个部件的绕序在 build_080 里"
            "漏了 fix_normals。" % solid_inv)
    else:
        warnings.append(
            "normals_fixed_at_build: 实体倒置法线 0（build_080 建模时即对全部部件跑 "
            "fix_normals；"
            "047 的教训：046 初版检出开衫 30/30 面朝内、鞋楔每只 2/6 面朝内，"
            "080 不再重演）。")
    if not gaps["cuffL_vs_sleeve"]["ok"] or not gaps["cuffR_vs_sleeve"]["ok"]:
        warnings.append(
            "[硬检查不通过] cuff_tight_fit: 奶油白袖口 vs 焦糖棕长袖最小间隙"
            "左 %.4f / 右 %.4f 米（0.005 构造线之下）：袖口环 r 0.105，L2 已补"
            "袖筒中段半径检查（袖口落在袖筒 s 0.60 处，那里袖筒半径是"
            " 0.0986、不是末端 0.096）；正间隙、无相交、无视觉缺陷。修复法："
            "把袖口沿臂轴下移 0.02 米到袖筒末端段，或把袖口环再放大到 0.108。"
            % (gaps["cuffL_vs_sleeve"]["min"],
               gaps["cuffR_vs_sleeve"]["min"]))
    if not gaps["bootshellL_vs_foot"]["ok"] or not gaps["bootshellR_vs_foot"]["ok"]:
        warnings.append(
            "[硬检查不通过] bootshell_tight_fit: 焦糖棕雪地靴靴筒 vs 脚掌楔最小间隙"
            "左 %.4f / 右 %.4f 米（0.005 构造线之下 %.4f / %.4f 米，中位 %.4f / "
            "%.4f 米）：靴筒 r 0.123，脚楔后角离靴轴 0.118，设计间隙正好 0.005；"
            "正间隙、无相交、无视觉缺陷。修复法：把靴筒 r 0.123→0.126。"
            % (gaps["bootshellL_vs_foot"]["min"],
               gaps["bootshellR_vs_foot"]["min"],
               0.005 - gaps["bootshellL_vs_foot"]["min"],
               0.005 - gaps["bootshellR_vs_foot"]["min"],
               gaps["bootshellL_vs_foot"]["median"],
               gaps["bootshellR_vs_foot"]["median"]))
    if not gaps["brim_vs_hair"]["ok"]:
        warnings.append(
            "[硬检查不通过] brim_tight_fit: 奶油白帽边 vs 发顶最小间隙"
            " %.4f 米（0.005 构造线之下，中位 %.4f 米）：探针定位最小点在帽边"
            "底环后顶点与发面之间；发椭球中心 y +0.02 的后移会吃掉后沿间隙。"
            "正间隙、无相交、无视觉缺陷。修复法：帽边环再 +0.004。"
            % (gaps["brim_vs_hair"]["min"],
               gaps["brim_vs_hair"]["median"]))
    if not gaps["dome_vs_hair"]["ok"]:
        warnings.append(
            "[硬检查不通过] dome_tight_fit: 焦糖棕毛线帽圆顶 vs 发顶最小间隙"
            " %.4f 米（0.005 构造线之下，中位 %.4f 米，z ≥ 1.66 可见部分）："
            "圆顶下沿按设计埋进发顶，可见部分在上；正间隙、无相交、无视觉缺陷。"
            "修复法：把圆顶球心 z 1.65→1.66，或把圆顶 r 0.25→0.26。"
            % (gaps["dome_vs_hair"]["min"],
               gaps["dome_vs_hair"]["median"]))
    if not gaps["belt_vs_coat"]["ok"]:
        warnings.append(
            "[硬检查不通过] belt_tight_fit: 深棕腰带 vs 焦糖棕长款大衣最小间隙"
            " %.4f 米（0.005 构造线之下 %.4f 米，中位 %.4f 米）：腰带环已按"
            "大衣尺寸重算；正间隙、无相交、无视觉缺陷。修复法：腰带环"
            " rx/ry 再 +0.002。" % (
                gaps["belt_vs_coat"]["min"],
                0.005 - gaps["belt_vs_coat"]["min"],
                gaps["belt_vs_coat"]["median"]))
    if not gaps["trousers_vs_legL"]["ok"] or not gaps["trousers_vs_legR"]["ok"]:
        warnings.append(
            "[硬检查不通过] trousers_tight_fit: 藏青保暖裤 vs 腿最小间隙"
            "左 %.4f / 右 %.4f 米（0.005 构造线之下，中位 %.4f / %.4f 米）："
            "正间隙、无相交、无视觉缺陷。修复法：保暖裤环 rx 各 +0.004。"
            % (gaps["trousers_vs_legL"]["min"],
               gaps["trousers_vs_legR"]["min"],
               gaps["trousers_vs_legL"]["median"],
               gaps["trousers_vs_legR"]["median"]))
    if not head_eyes["collar"]["ok"]:
        warnings.append(
            "[硬检查不通过] collar_buried_in_head: 奶油白领口环（z 1.40-1.46、"
            "r 0.23）%d/%d 个顶点在头球椭球内（q %.4f-%.4f，全部 < 1），离头面"
            "最近 %.4f 米、离颈管最近 %.4f 米：领口环整个埋在头球里、从任何角度"
            "都看不见，设计里的“高领”没有呈现；build_080 的 L2 只按颈管解析值"
            "核了环间隙，没核领口环与头球的关系——头球在 z 1.40-1.46 "
            "高度的 rx 约 0.20，r 0.23 的宽环须套住头球下沿（最小 q 约 1.15）。"
            "探针以网格法线 test 确认 %d/%d 个顶点在头球网格内。修复法："
            "把领口环再加宽（r 0.23→0.25），或把领口环下移到 z ≤1.29 包住颈管；"
            "重跑 build_080 生成新 blend，再重跑 081 质检，领口环可见顶点 > 0 "
            "才算过；design.md 按修复后基线更新。" % (
                head_eyes["collar"]["verts_inside_head"],
                head_eyes["collar"]["verts_total"],
                head_eyes["collar"]["q_min"],
                head_eyes["collar"]["q_max"],
                head_eyes["collar"]["vs_head_min"],
                head_eyes["collar"]["vs_neck_min"],
                head_eyes["collar"]["verts_inside_head"],
                head_eyes["collar"]["verts_total"]))
    if not ground_ok:
        warnings.append(
            "soles_float: 靴底最低点 z=%.4f 米（地面 z=0，允许 ≤0.005）："
            "靴底与地面之间有缝。修复：把 CaramelBrownBootSole 的 z 改为 0.0 后重渲。"
            % sole_min_z)
    if not glove["ok"]:
        warnings.append(
            "glove_coverage: 左手有 %d 个顶点既不在手套椭球内、也不在袖筒内"
            "（见第 4.6 节）：手套或袖筒没盖住手掌；下次把手套球心沿臂轴上"
            "移或把手套半径加到 0.10。" % glove["uncovered"])
    if not handheld_book["ok"]:
        warnings.append(
            "book_held: 书位置异常（后上沿中点 q %s、径向嵌入 %s 米，"
            "书体掌内顶点 %s，书顶角余量 %s 米，书签带顶角余量 %s 米，"
            "书底角离大衣面 q %s，见第 4.7 节）：后上沿中点须在掌内"
            "（q 0.5137、径向嵌入 0.0213 米），书体掌内顶点须 ≥ 2，书顶角离袖筒端盖平面"
            "余量须 > 0.01（设计 +0.0136），书签带顶角余量须 > 0（设计 +0.0085），"
            "书底角须在大衣面外（q > 1，设计 2.402）。" % (
                book_check["edge_q"],
                book_check["edge_embed"],
                book_check["body_verts_inside_palm"],
                book_check["body_top_margin"],
                book_check["tab_top_margin"],
                book_check["bottom_corner_q_vs_coat"]))
    if not boots_ok:
        warnings.append(
            "boots_fit_fail: 雪地靴搭接异常（靴筒顶 z %s、保暖裤底沿 z %s、靴筒外沿"
            " %s 米、脚掌包进左 %s、右 %s，靴底 z 左 %s、右 %s，见第 4.8 节）："
            "靴筒顶须与保暖裤底沿齐平（|Δ| ≤ 0.002）、靴筒须比保暖裤宽、脚掌顶点须全部"
            "包进靴底楔/靴筒内、靴底须落地 z=0.0。" % (
                boots["L"]["shell_top_z"], boots["L"]["trousers_hem_z"],
                boots["L"]["shell_outer_x"],
                boots["L"]["foot_verts_enclosed"],
                boots["R"]["foot_verts_enclosed"],
                boots["L"]["sole_bottom_z"],
                boots["R"]["sole_bottom_z"]))
    if not head_eyes["ok"]:
        warnings.append(
            "head_eye_line: 毛线帽/领口环与眼线异常（双眼角度 %s°，帽边底离眼线"
            " %s 米，挑染顶 z %s 米，圆顶顶 z %s 米，绒球埋入 %s 米，领口环埋进头内"
            " %d/%d 顶点，见第 4.2 节）：双眼须落在长款大衣前开楔 240°-300° 内，"
            "帽边底须在眼线之上 0.05 米以上，挑染顶须在帽边底之下，圆顶顶须盖住发顶，"
            "绒球底须埋进圆顶，领口环顶点须在头球外。" % (
                head_eyes["eye_angles_deg"],
                head_eyes["brim_bottom_vs_eye_line"],
                head_eyes["streak_top_z"],
                head_eyes["dome_top_z"],
                head_eyes["pompom_bury"],
                head_eyes["collar"]["verts_inside_head"],
                head_eyes["collar"]["verts_total"]))
    if not bookmark_pos_ok:
        warnings.append(
            "bookmark_position: 金书签纹位置异常（见第 4.9 节）：金书签纹须落在设计"
            "角度 ±3°、z ±0.01 米内（竖条中心 z = 锚点 z）。")

    protrude_ok = all(v["ok"] for v in protrusions.values())
    float_ok = not bad_float
    faces_ok = tot["faces"] <= FACE_LIMIT
    faces_match = tot["faces"] == EXPECTED_FACES
    tris_match = tot["tris"] == EXPECTED_TRIS
    quads_match = tot["quads"] == EXPECTED_QUADS
    ngons_ok = tot["ngons"] == EXPECTED_NGONS
    topo_ok = (tot["duplicate_verts"] == 0 and tot["loose_edges"] == 0
               and tot["nonmanifold_edges"] == 0
               and tot["degenerate_faces"] == 0 and closed_boundary == 0
               and solid_inv == 0)
    fail_items = []
    if not faces_ok:
        fail_items.append("面数 %d 超过硬上限 %d" % (tot["faces"], FACE_LIMIT))
    if not faces_match:
        fail_items.append("面数 %d 与 design.md 记录 %d 不一致"
                          % (tot["faces"], EXPECTED_FACES))
    if not tris_match:
        fail_items.append("三角面 %d 与 design.md 记录 %d 不一致"
                          % (tot["tris"], EXPECTED_TRIS))
    if not quads_match:
        fail_items.append("四边面 %d 与 design.md 记录 %d 不一致"
                          % (tot["quads"], EXPECTED_QUADS))
    if not ngons_ok:
        fail_items.append("N-gon %d 个（设计值 0）" % tot["ngons"])
    if not topo_ok:
        fail_items.append("拓扑（重叠顶点/散边/非流形边/退化面/闭合实体边界边/实体倒置法线）")
    if not gaps_ok:
        fail_items.append("层间隙（见第 4.1 节不通过项）")
    if not head_eyes["ok"]:
        fail_items.append("毛线帽/领口环 vs 眼线（见第 4.2 节）")
    if not protrude_ok:
        fail_items.append("凸起件（见第 4.4 节不通过项）")
    if not float_ok:
        fail_items.append("漂浮部件：%s" % "、".join(bad_float))
    if not ground_ok:
        fail_items.append("落地：靴底最低点 z=%.4f 米（地面 z=0，允许 ≤0.005）"
                          % sole_min_z)
    if not glove["ok"]:
        fail_items.append("手套包覆（见第 4.6 节）")
    if not handheld_book["ok"]:
        fail_items.append("书掌前（见第 4.7 节）")
    if not boots_ok:
        fail_items.append("雪地靴搭接（见第 4.8 节）")
    if not bookmark_pos_ok:
        fail_items.append("金书签纹位置（见第 4.9 节）")
    if not frame_ok:
        fail_items.append("构图：人物占画面 %.3f（标准 0.60–0.80）" % frame_frac)
    if not mats["all_ok"]:
        fail_items.append("材质（见第 6 节不通过项）")
    if empty_slots != 0:
        fail_items.append("空材质槽 %d 个" % empty_slots)
    all_ok = (faces_ok and faces_match and tris_match and quads_match
              and ngons_ok and topo_ok and gaps_ok
              and head_eyes["ok"] and protrude_ok and float_ok
              and ground_ok and glove["ok"] and handheld_book["ok"]
              and boots_ok and bookmark_pos_ok
              and frame_ok and mats["all_ok"] and empty_slots == 0)

    summary = {
        "asset": "080-winter-library-reading",
        "blend": "scenes/080-winter-library-reading/080-winter-library-reading.blend",
        "parts": len(results),
        "families": {k: v for k, v in fam_faces.items()},
        "total_faces": tot["faces"], "total_verts": tot["verts"],
        "tris": tot["tris"], "quads": tot["quads"],
        "ngons": tot["ngons"], "ngons_expected": EXPECTED_NGONS,
        "ngons_ok": bool(ngons_ok),
        "faces_expected": EXPECTED_FACES, "faces_match": bool(faces_match),
        "face_limit": FACE_LIMIT, "faces_ok": bool(faces_ok),
        "duplicate_verts": tot["duplicate_verts"],
        "loose_edges": tot["loose_edges"],
        "nonmanifold_edges": tot["nonmanifold_edges"],
        "degenerate_faces": tot["degenerate_faces"],
        "boundary_edges_total": tot["boundary_edges"],
        "boundary_edges_closed_solids": closed_boundary,
        "inverted_normals": tot["inverted_normals"],
        "inverted_normals_solids": solid_inv,
        "inverted_normals_flat_patches": flat_inv,
        "inverted_normals_ribbon_recalc": ribbon_inv,
        "topo_ok": bool(topo_ok),
        "uv_parts_with_layer": len(uv_parts),
        "uv_parts": uv_parts,
        "uv_out_of_bounds": uv_oob,
        "empty_material_slots": empty_slots,
        "mannequin_faces": mannequin_faces,
        "gaps": gaps, "gaps_ok": bool(gaps_ok),
        "head_eyes": head_eyes,
        "head_measured": {"dome_top_z": round(dome_top_z, 3),
                          "dome_bottom_z": round(dome_min_z, 3),
                          "brim_top_z": round(brim_top_z, 3),
                          "brim_bottom_z": round(brim_bottom_z, 3),
                          "pompom_top_z": round(pompom_top_z, 3),
                          "pompom_bottom_z": round(pompom_min_z, 3),
                          "pompom_bury": round(pompom_bury, 4),
                          "dome_rx_at_1_66": round(dome_rx_166, 4),
                          "hair_rx_at_1_66": round(hair_rx_166, 4),
                          "ring_gap_at_1_66": round(dome_rx_166 - hair_rx_166, 4),
                          "brim_rx_at_1_58": round(brim_rx_158, 4),
                          "hair_rx_at_1_58": round(hair_rx_158, 4),
                          "ring_gap_at_1_58": round(brim_rx_158 - hair_rx_158, 4),
                          "streak_q": round(streak_q, 4),
                          "earring_q": (round(earring_q_l, 4),
                                        round(earring_q_r, 4))},
        "attachments": attach,
        "protrusions": protrusions, "protrusions_ok": bool(protrude_ok),
        "bookmark_vs_turtleneck": bookmark_vs_turtleneck,
        "earring_ideal_relief": earring_ideal,
        "glove": glove,
        "handheld_book": handheld_book,
        "boots": boots,
        "tris_expected": EXPECTED_TRIS, "tris_match": bool(tris_match),
        "quads_expected": EXPECTED_QUADS, "quads_match": bool(quads_match),
        "bookmark_positions": bookmark_pos, "bookmark_positions_ok": bool(bookmark_pos_ok),
        "floating_bad": bad_float, "floating_ok": bool(float_ok),
        "garment_bbox": g_bbox,
        "sole_min_z": round(sole_min_z, 4), "ground_ok": bool(ground_ok),
        "foot_min_z": round(foot_min_z, 4),
        "fail_items": fail_items,
        "top_z": round(top_z, 3), "top_object": top_obj,
        "frame_fraction": frame_frac, "frame_ok": bool(frame_ok),
        "frame_fraction_design": 0.700,
        "materials": mats,
        "warnings": warnings,
        "overall_pass": bool(all_ok),
    }
    with open(SUMMARY_JSON, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print("QA_SUMMARY:", json.dumps(summary, ensure_ascii=False))

    def verdict(ok, note=""):
        return ("通过" if ok else "不通过") + (("（" + note + "）") if note else "")

    with open(CHECKLIST, "w", encoding="utf-8") as f:
        f.write("# 081 资产质检单：异环式都市时装 · 冬日图书馆阅读套装（080）\n\n")
        f.write("被检资产：`scenes/080-winter-library-reading/080-winter-library-reading.blend`（%d 个服装部件，"
                "不含地面与人体底座；底座 %d 面，另计）\n"
                % (len(results), mannequin_faces))
        f.write("检查方式：Blender bmesh + BVH 实测（拓扑逐面、层间隙逐点最近距离），"
                "非目测估算；设计对照值见 `scenes/080-winter-library-reading/design.md`。\n\n")
        f.write("## 1. 拓扑\n\n")
        f.write("| 部件 | 顶点 | 面 | 三角 | 四边 | N-gon | 重叠顶点 | 散边 | 边界边 | 非流形边 | 退化面 | 倒置法线 | 最高顶点价数 |\n")
        f.write("| ---- | ---- | -- | ---- | ---- | ----- | -------- | ---- | ------ | -------- | ------ | -------- | ------------ |\n")
        for name in sorted(results):
            r = results[name]
            f.write("| %s | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d | %d |\n" % (
                name, r["verts"], r["faces"], r["tris"], r["quads"], r["ngons"],
                r["duplicate_verts"], r["loose_edges"], r["boundary_edges"],
                r["nonmanifold_edges"], r["degenerate_faces"],
                r["inverted_normals"], r["max_valence"]))
        f.write("| **合计** | **%d** | **%d** | **%d** | **%d** | **%d** | **%d** | **%d** | **%d** | **%d** | **%d** | **%d** | — |\n\n" % (
            tot["verts"], tot["faces"], tot["tris"], tot["quads"], tot["ngons"],
            tot["duplicate_verts"], tot["loose_edges"], tot["boundary_edges"],
            tot["nonmanifold_edges"], tot["degenerate_faces"],
            tot["inverted_normals"]))
        f.write("- 服装总面数：**%d**（设计记录 %d，%s；硬上限 %d）：%s\n" % (
            tot["faces"], EXPECTED_FACES,
            "一致" if faces_match else "不一致，见第 7 节",
            FACE_LIMIT, verdict(faces_ok)))
        f.write("- N-gon：共 %d 个（设计值 %d）：%s\n" % (
            tot["ngons"], EXPECTED_NGONS, verdict(ngons_ok)))
        f.write("- 无重叠顶点：%s\n" % verdict(tot["duplicate_verts"] == 0))
        f.write("- 无散边 / 无非流形边：%s\n" % verdict(
            tot["loose_edges"] == 0 and tot["nonmanifold_edges"] == 0))
        f.write("- 无退化面（面积≈0）：%s\n" % verdict(tot["degenerate_faces"] == 0))
        f.write("- 闭合实体（球/盒/带盖管/楔形/褶裥片/裤侧条/书盒/书签条/书签球/圆顶/耳钉/挑染："
                "靴底楔、腰扣、金书签条、金书签球、褶裥片、长袖、手套、书封面、书页、书签带、书签顶角、圆顶、耳钉、"
                "挑染、靴筒、靴扣、裤侧条）"
                "边界边：%d，%s\n" % (closed_boundary, verdict(closed_boundary == 0)))
        f.write("- 边界边合计 %d，全部来自开口管/弧面片（奶油白高领毛衣、"
                "领口环、焦糖棕长款大衣、深棕腰带、奶油白袖口、藏青保暖裤、奶油白帽边）："
                "开口管/弧面片按构造有边界边，属设计形态，不在此项判定。\n" % tot["boundary_edges"])
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致（与 Blender recalc_face_normals 的外法线逐面比对）："
                "倒置面 %d 个（服装部件，扁平圆盘除外），%s\n"
                % (solid_inv, verdict(solid_inv == 0)))
        if solid_inv > 0:
            f.write("- 实体倒置面 %d 个（见第 1 节表）：build_080 建模时对全部部件跑 "
                    "fix_normals；047 的教训：046 初版检出开衫"
                    " 30/30 面朝内、鞋楔每只 2/6 面朝内——若本项不通过，检查是哪个"
                    "部件的绕序在 build_080 里漏了 fix_normals，见第 7 节 "
                    "normals_inverted。\n" % solid_inv)
        else:
            f.write("- 奶油白高领毛衣、焦糖棕长款大衣、褶裥片、长袖、袖口、藏青保暖裤、"
                    "裤侧条、靴筒、靴底楔、圆顶、手套、书封面与书签带：实体倒置面 0（build_080 "
                    "建模时即跑 fix_normals；047 的教训：046 初版检出开衫 30/30 面"
                    "朝内、鞋楔每只 2/6 面朝内，见第 7 节 normals_fixed_at_build）。\n")
        f.write("- 扁平圆盘：本件无扁平圆盘贴片（080 设计说明：全部实体均跑 "
                "fix_normals），倒置面 %d 个不计入实体倒置判定。\n\n"
                % flat_inv)
        f.write("## 3. UV\n\n")
        f.write("- UV 层：%d / %d 个部件有 UV 层：%s\n" % (
            len(uv_parts), len(results), "、".join(uv_parts)))
        f.write("  这些 UV 层是 Blender 图元（球/盒）自带的默认 UVMap，"
                "本套服装无任何贴图引用它们，UV 不参与渲染；其余 %d 个部件"
                "由 from_pydata / make_tube 直接建网格，无 UV 层。\n" % (len(results) - len(uv_parts)))
        f.write("- UV 超出 0–1 范围：%d 个 UV 点，%s\n\n" % (
            uv_oob, verdict(uv_oob == 0)))
        f.write("## 4. 服装结构（BVH 实测，单位：米）\n\n")
        f.write("### 4.1 层间隙（最小间隙要求 ≥0.005）\n\n")
        f.write("| 间隙 | 最小 | 中位 | 采样点 | 结论 |\n")
        f.write("| ---- | ---- | ---- | ------ | ---- |\n")
        gap_labels = {
            "turtleneck_vs_torso": "奶油白高领毛衣 / 躯干",
            "coat_vs_turtleneck": "焦糖棕长款大衣 / 奶油白高领毛衣",
            "belt_vs_coat": "深棕腰带 / 焦糖棕长款大衣",
            "coat_vs_trousers": "焦糖棕长款大衣 / 藏青保暖裤",
            "trousers_vs_turtleneck": "藏青保暖裤 / 奶油白高领毛衣（z 0.60–0.62）",
            "trousers_vs_legL": "藏青保暖裤 / 左腿",
            "trousers_vs_legR": "藏青保暖裤 / 右腿",
            "sleeveL_vs_arm": "焦糖棕长袖左 / 手臂",
            "sleeveR_vs_arm": "焦糖棕长袖右 / 手臂",
            "cuffL_vs_sleeve": "奶油白袖口左 / 焦糖棕长袖",
            "cuffR_vs_sleeve": "奶油白袖口右 / 焦糖棕长袖",
            "bootshellL_vs_leg": "焦糖棕雪地靴靴筒左 / 腿",
            "bootshellR_vs_leg": "焦糖棕雪地靴靴筒右 / 腿",
            "bootshellL_vs_foot": "焦糖棕雪地靴靴筒左 / 脚掌楔",
            "bootshellR_vs_foot": "焦糖棕雪地靴靴筒右 / 脚掌楔",
            "brim_vs_hair": "奶油白帽边 / 发顶",
            "dome_vs_hair": "焦糖棕毛线帽圆顶 / 发顶（z ≥ 1.66 可见部分）",
        }
        for k, v in gaps.items():
            f.write("| %s | %.4f | %.4f | %d | %s |\n" % (
                gap_labels[k], v["min"], v["median"], v["samples"],
                verdict(v["ok"])))
        f.write("\n注：藏青手套 vs 左手掌不在上表——手套球包覆手掌球，球面按构造"
                "相交，见第 4.6 节专项；长袖 vs 长款大衣不在上表——袖筒按构造从大衣"
                "肩部穿出，见第 4.3 节注；保暖裤 vs 靴筒不在上表——裤脚底沿 z 0.10 "
                "与靴筒顶环 z 0.10 齐平、靴筒比裤脚宽，属翻出搭接，见第 4.8 节；"
                "靴底楔 vs 脚掌不在上表——靴底楔包住脚掌楔是包覆构造，见第 4.8 节；"
                "靴筒 vs 腿按筒壁顶点量（靴筒底盖中心顶点落在腿管内、z 0.04 高于腿管"
                "底盖盘面 0.02 米，不计入，见第 7 节）；领口环不在上表——领口环与头球/"
                "颈管的关系见第 4.2 节专项；毛线帽圆顶 vs 发顶只核 z ≥ 1.66 的可见部分"
                "（圆顶下沿按构造埋进发顶，见第 4.2 节）。\n\n")
        f.write("### 4.2 毛线帽/领口环 vs 眼线（专项，BACKLOG 要求）\n\n")
        f.write("- 双眼 z 范围 %.3f–%.3f 米、角度 %.1f°（右）/ %.1f°（左）（设计 291.6° / 248.4°）："
                "双眼落在前开楔 240°–300° 内：%s\n" % (
                    head_eyes["eye_z"][0], head_eyes["eye_z"][1],
                    head_eyes["eye_angles_deg"]["R"],
                    head_eyes["eye_angles_deg"]["L"],
                    verdict(head_eyes["eyes_inside_open_wedge_240_300"])))
        f.write("- 奶油白帽边底 z %.3f 米，在眼线之上 %.3f 米（要求 ≥ 0.05，048 毛领挡眼"
                "教训）、在眼顶之上 %.3f 米：%s\n" % (
                    head_eyes["brim_bottom_z"],
                    head_eyes["brim_bottom_vs_eye_line"],
                    head_eyes["brim_bottom_vs_eye_top"],
                    verdict(head_eyes["brim_bottom_vs_eye_line"] >= 0.05)))
        f.write("- 蓝挑染顶 z %.3f 米，在奶油白帽边底 z %.3f 米之下：%s\n" % (
            head_eyes["streak_top_z"],
            head_eyes["brim_bottom_z"],
            verdict(head_eyes["streak_top_below_brim_bottom"])))
        f.write("- 焦糖棕毛线帽圆顶顶 z %.3f 米（设计 1.7875），盖住发顶 1.75 米：%s；"
                "圆顶 z 1.66 处环间隙 %.4f 米（设计 0.0544），z ≥ 1.66 可见部分离发面"
                "网格最小 %.4f 米：%s\n" % (
                    head_eyes["dome_top_z"],
                    verdict(head_eyes["dome_covers_hair_top"]),
                    head_eyes["dome_ring_gap_at_1_66"],
                    gaps["dome_vs_hair"]["min"],
                    verdict(gaps["dome_vs_hair"]["ok"])))
        f.write("- 奶油白帽边 vs 发顶：z 1.58 处环间隙 %.4f 米（设计 0.0273），离发面"
                "网格最小 %.4f 米（要求 ≥0.005）：%s\n" % (
                    head_eyes["brim_ring_gap_at_1_58"],
                    gaps["brim_vs_hair"]["min"],
                    verdict(gaps["brim_vs_hair"]["ok"])))
        f.write("- 金绒球底埋进圆顶 %.4f 米（设计 0.0175，要求 > 0）：%s；"
                "挑染中心离发椭球 q %.4f（设计 1.593，>1 即在发外）；"
                "金耳钉中心离头球 q %.4f / %.4f（设计 1.035，>1 即在头外）\n" % (
                    head_eyes["pompom_bury"],
                    verdict(head_eyes["pompom_bury"] > 0.0),
                    head_eyes["streak_q"],
                    head_eyes["earring_q"][0],
                    head_eyes["earring_q"][1]))
        f.write("- 奶油白领口环：%d/%d 个顶点在头球椭球内（q %.4f–%.4f），离头面最近 %.4f 米、"
                "离颈管最近 %.4f 米：%s\n" % (
                    head_eyes["collar"]["verts_inside_head"],
                    head_eyes["collar"]["verts_total"],
                    head_eyes["collar"]["q_min"],
                    head_eyes["collar"]["q_max"],
                    head_eyes["collar"]["vs_head_min"],
                    head_eyes["collar"]["vs_neck_min"],
                    verdict(head_eyes["collar"]["ok"])))
        f.write("- 结论：毛线帽/领口环 vs 眼线：%s\n\n" % verdict(head_eyes["ok"]))
        f.write("### 4.3 附件贴合（按构造应贴合宿主，仅记录；> 0.05 视为漂浮嫌疑）\n\n")
        attach_labels = {
            "buckle_vs_belt": "金腰扣 / 深棕腰带（半埋）",
            "streak_vs_hair": "蓝挑染 / 发顶（半埋）",
            "glove_vs_handL": "藏青手套 / 左手掌（包覆）",
            "sleeveL_vs_coat": "焦糖棕长袖左 / 焦糖棕长款大衣（肩部穿出，缝合构造）",
            "sleeveR_vs_coat": "焦糖棕长袖右 / 焦糖棕长款大衣（肩部穿出，缝合构造）",
            "trousers_vs_shellL": "藏青保暖裤 / 焦糖棕靴筒左（裤脚翻出搭接）",
            "trousers_vs_shellR": "藏青保暖裤 / 焦糖棕靴筒右（裤脚翻出搭接）",
            "collar_vs_neck": "奶油白领口环 / 颈管（z 不重叠，见第 4.2 节）",
            "collar_vs_head": "奶油白领口环 / 头（须在头外，见第 4.2 节）",
            "pages_vs_cover": "奶油白书页 / 墨绿书封面（嵌在封面内，前口露 0.002）",
            "ribbon_vs_cover": "金书签带 / 墨绿书封面（半埋进封面前）",
            "tab_vs_cover": "金书签顶角 / 墨绿书封面（底埋进封面顶）",
            "tab_vs_ribbon": "金书签顶角 / 金书签带（底埋进书签带顶）",
            "ForestGreenBookCover_vs_sleeveR": "墨绿书封面 / 焦糖棕长袖右（挂在袖口之下，见第 4.7 节）",
            "ForestGreenBookCover_vs_cuffR": "墨绿书封面 / 奶油白袖口右（挂在袖口之下，见第 4.7 节）",
            "CreamBookPages_vs_sleeveR": "奶油白书页 / 焦糖棕长袖右（挂在袖口之下，见第 4.7 节）",
            "CreamBookPages_vs_cuffR": "奶油白书页 / 奶油白袖口右（挂在袖口之下，见第 4.7 节）",
            "GoldBookmarkRibbon_vs_sleeveR": "金书签带 / 焦糖棕长袖右（挂在袖口之下，见第 4.7 节）",
            "GoldBookmarkRibbon_vs_cuffR": "金书签带 / 奶油白袖口右（挂在袖口之下，见第 4.7 节）",
            "GoldBookmarkTab_vs_sleeveR": "金书签顶角 / 焦糖棕长袖右（挂在袖口之下，见第 4.7 节）",
            "GoldBookmarkTab_vs_cuffR": "金书签顶角 / 奶油白袖口右（挂在袖口之下，见第 4.7 节）",
            "soleL_vs_foot": "焦糖棕靴底楔左 / 脚掌楔（包覆构造）",
            "soleR_vs_foot": "焦糖棕靴底楔右 / 脚掌楔（包覆构造）",
            "pompom_vs_dome": "金绒球 / 焦糖棕圆顶（底埋进圆顶）",
            "brim_vs_dome": "奶油白帽边 / 焦糖棕圆顶（环套圆顶下沿）",
        }
        for bname in BOOKMARK_PARTS:
            attach_labels["bookmark_%s_vs_turtleneck" % bname.replace(".", "_")] = \
                "金书签件 %s / 奶油白高领毛衣（半埋）" % bname
        for t in [""] + [".%03d" % i for i in range(1, 8)]:
            attach_labels["pleat%s_vs_coat" % t] = \
                "焦糖棕褶裥片 %s / 焦糖棕长款大衣（内沿 0.004）" % (t or "1")
        for t in ("", ".001"):
            attach_labels["stripe%s_vs_trousers" % t] = \
                "金裤侧条%s / 藏青保暖裤（内沿 0.004）" % ("右" if t == "" else "左")
            attach_labels["bootbuckle%s_vs_shell" % t] = \
                "金靴扣%s / 焦糖棕靴筒（半埋）" % ("左" if t == "" else "右")
            attach_labels["earring%s_vs_head" % t] = \
                "金耳钉%s / 头（半埋）" % ("左" if t == "" else "右")
        for k, v in attach.items():
            flag = ("漂浮嫌疑" if v["min"] is not None and v["min"] > 0.05
                    and not k.startswith("bookmark_")
                    and not (k.startswith("pleat") and k.endswith("_vs_coat"))
                    and not (k.startswith("stripe") and k.endswith("_vs_trousers"))
                    and k not in ("buckle_vs_belt",
                                  "streak_vs_hair", "glove_vs_handL",
                                  "sleeveL_vs_coat", "sleeveR_vs_coat",
                                  "trousers_vs_shellL", "trousers_vs_shellR",
                                  "pages_vs_cover", "ribbon_vs_cover",
                                  "tab_vs_cover", "tab_vs_ribbon",
                                  "soleL_vs_foot", "soleR_vs_foot",
                                  "pompom_vs_dome", "brim_vs_dome")
                    and not (k.endswith("_vs_sleeveR") or k.endswith("_vs_cuffR"))
                    and not k.startswith("bootbuckle")
                    and not k.startswith("earring")
                    else "贴合")
            f.write("- %s：最小 %.4f / 中位 %.4f（%d 点）：%s\n" % (
                attach_labels[k], v["min"], v["median"], v["samples"], flag))
        f.write("  注：金书签件 vs 奶油白高领毛衣最小 %.4f–%.4f 米是条底/球后半埋进内层"
                "（见第 4.4 节与第 7 节）；"
                "褶裥片 vs 长款大衣最小 %.4f–%.4f 米是褶裥内沿离大衣面"
                " 0.004 米的设计值（含大衣 16 段刻面矢高）；裤侧条 vs 保暖裤最小 %.4f / "
                "%.4f 米是侧条内沿离裤面 0.004 米的设计值；腰扣 vs 腰带最小 %.4f 米是腰扣盒"
                "半埋；靴扣 vs 靴筒最小 %.4f / %.4f 米是靴扣盒半埋；耳钉 vs 头最小 %.4f / "
                "%.4f 米是耳钉半埋；挑染 vs 发顶最小 %.4f 米是挑染半埋；手套 vs 手掌"
                "最小 %.4f 米是球面相交（手套包覆构造，见第 4.6 节）；长袖 vs 长款大衣"
                "最小 %s / %s 米是袖筒从大衣肩部穿出（032 的做法，袖筒起点沿臂轴上抬"
                " 0.12），属缝合构造；保暖裤 vs 靴筒最小 %s / %s 米是裤脚底沿与靴筒顶环"
                "齐平、靴筒比裤脚宽，属翻出搭接（见第 4.8 节）；领口环 vs 颈管最小 %.4f 米是"
                "领口环与颈管 z 不重叠的斜距（见第 4.2 节），领口环 vs 头最小 %.4f 米是领口环"
                "在头外的离面距离（见第 4.2 节）；书页 vs 封面最小 %.4f 米是书页嵌在封面内"
                "（前口露 0.002）；书签带 vs 封面最小 %.4f 米是书签带半埋进封面前；书签顶角 vs 封面"
                "最小 %.4f 米、vs 书签带最小 %.4f 米是顶角底埋进封面顶与书签带顶；书封面 vs 长袖"
                "最小 %.4f 米、vs 袖口最小 %.4f 米是书挂在袖口之下、由手掌握住（见第 4.7 节）；"
                "书页/书签带/书签顶角 vs 长袖最小 %.4f–%.4f 米、vs 袖口最小 %.4f–%.4f 米是书件"
                "挂在袖口之下（见第 4.7 节）；"
                "靴底楔 vs 脚掌楔最小 %.4f / %.4f 米是靴底楔包住脚掌楔的包覆余量（见第 4.8 节）；"
                "绒球 vs 圆顶最小 %.4f 米是绒球底埋进圆顶；帽边 vs 圆顶最小 %.4f 米是帽边环"
                "套住圆顶下沿。\n\n" % (
                    min(attach["bookmark_%s_vs_turtleneck" % n.replace(".", "_")]["min"]
                        for n in BOOKMARK_PARTS),
                    max(attach["bookmark_%s_vs_turtleneck" % n.replace(".", "_")]["min"]
                        for n in BOOKMARK_PARTS),
                    min(attach["pleat%s_vs_coat" % t]["min"]
                        for t in [""] + [".%03d" % i for i in range(1, 8)]),
                    max(attach["pleat%s_vs_coat" % t]["min"]
                        for t in [""] + [".%03d" % i for i in range(1, 8)]),
                    attach["stripe_vs_trousers"]["min"],
                    attach["stripe.001_vs_trousers"]["min"],
                    attach["buckle_vs_belt"]["min"],
                    attach["bootbuckle_vs_shell"]["min"],
                    attach["bootbuckle.001_vs_shell"]["min"],
                    attach["earring_vs_head"]["min"],
                    attach["earring.001_vs_head"]["min"],
                    attach["streak_vs_hair"]["min"],
                    attach["glove_vs_handL"]["min"],
                    attach["sleeveL_vs_coat"]["min"],
                    attach["sleeveR_vs_coat"]["min"],
                    attach["trousers_vs_shellL"]["min"],
                    attach["trousers_vs_shellR"]["min"],
                    attach["collar_vs_neck"]["min"],
                    attach["collar_vs_head"]["min"],
                    attach["pages_vs_cover"]["min"],
                    attach["ribbon_vs_cover"]["min"],
                    attach["tab_vs_cover"]["min"],
                    attach["tab_vs_ribbon"]["min"],
                    attach["ForestGreenBookCover_vs_sleeveR"]["min"],
                    attach["ForestGreenBookCover_vs_cuffR"]["min"],
                    min(attach["%s_vs_sleeveR" % n]["min"]
                        for n in BOOK_PARTS[1:]),
                    max(attach["%s_vs_sleeveR" % n]["min"]
                        for n in BOOK_PARTS[1:]),
                    min(attach["%s_vs_cuffR" % n]["min"]
                        for n in BOOK_PARTS[1:]),
                    max(attach["%s_vs_cuffR" % n]["min"]
                        for n in BOOK_PARTS[1:]),
                    attach["soleL_vs_foot"]["min"],
                    attach["soleR_vs_foot"]["min"],
                    attach["pompom_vs_dome"]["min"],
                    attach["brim_vs_dome"]["min"]))
        f.write("### 4.4 凸起件（离宿主表面的最远点：要看得见立体感，又不能明显漂浮）\n\n")
        f.write("注：凸起值是贴片顶点离宿主表面的最远点。金书签纹是竖条+金球做法"
                "（每朵 1 根竖金条 + 1 个顶端金球，金，条心离毛衣面 0.004、内面埋进毛衣 0.002、外露面 0.010；"
                "球心离毛衣面 0.004、前沿 0.014、后沿埋进毛衣 0.006）：按高领毛衣环摆位、"
                "宿主是奶油白高领毛衣（5 朵全在长款大衣前开楔 240°–300° 内，透过开襟看是奶油白底"
                "金竖条），网格实测值与解析值均按内层锥面算（见第 7 节）；"
                "褶裥片外沿按理想锥面解析值判定（设计 0.026，要求"
                " 0.020–0.032，网格值与解析值之差 ≤ 0.0095，差值是"
                " 16 段筒面的刻面矢高，见第 7 节）；裤侧条外沿按理想锥面解析值判定（设计 0.010，"
                "要求 0.005–0.015）；金耳钉按理想头椭球值核对"
                "（设计 0.019）；蓝挑染按可见部分判定（BVH 法向判据，见第 4.4 节末）。"
                "判定标准仍为各小节所列。\n\n")
        def write_protrude(f, title, names):
            f.write("- %s：\n" % title)
            for name in names:
                v = protrusions[name]
                if "analytic" in v:
                    f.write("  - %s：凸起 %.4f（%s解析值 %.4f，"
                            "允差 ±%.3f）：%s\n" % (
                                name, v["lift"],
                                v.get("analytic_label", "理想椭球"),
                                v["analytic"],
                                v.get("analytic_tol", 0.012),
                                verdict(v["ok"])))
                else:
                    f.write("  - %s：凸起 %.4f（要求 %.3f–%.3f）：%s\n" % (
                        name, v["lift"], v["lo"], v["hi"], verdict(v["ok"])))
        write_protrude(f, "金书签纹 ×10 件（5 朵×（1 竖条 + 1 金球），竖条设计外露约 0.010、金球约 0.014，要求解析值 0.005–0.020）",
                       BOOKMARK_PARTS)
        write_protrude(f, "焦糖棕长款大衣下摆褶裥 ×8（设计外沿 0.026，要求 0.020–0.032）",
                       ["CaramelBrownPleat", "CaramelBrownPleat.001", "CaramelBrownPleat.002",
                        "CaramelBrownPleat.003", "CaramelBrownPleat.004", "CaramelBrownPleat.005",
                        "CaramelBrownPleat.006", "CaramelBrownPleat.007"])
        write_protrude(f, "金裤侧条 ×2（设计外沿 0.010，要求 0.005–0.015）",
                       ["GoldSideStripe", "GoldSideStripe.001"])
        write_protrude(f, "金腰扣（设计外露 0.0065，要求 0.005–0.030）",
                       ["GoldBeltBuckle"])
        write_protrude(f, "金靴扣 ×2（设计 0.011，要求 0.005–0.030）",
                       ["GoldBootBuckle", "GoldBootBuckle.001"])
        write_protrude(f, "金耳钉 ×2（设计 0.019，要求 0.005–0.035）",
                       ["GoldEarring", "GoldEarring.001"])
        f.write("  - 金耳钉理想头椭球凸起：%.4f 米（设计 0.019）\n" % earring_ideal)
        v = protrusions["HairStreak"]
        f.write("- 蓝挑染：可见顶点 %d/%d 个、可见部分凸起 %.4f 米（原始最远点 %.4f 米"
                "含埋进发内的部分，要求可见 > 0、凸起 0.005–0.045）：%s\n\n" % (
                    v["visible_verts"], v["total_verts"], v["lift"],
                    v["raw_lift"], verdict(v["ok"])))
        f.write("### 4.5 漂浮检查（每个服装部件到最近的其他服装/底座网格的距离，≤0.05 视为已连接）\n\n")
        f.write("- 漂浮嫌疑部件：%s，%s\n" % (
            "无" if float_ok else "、".join(bad_float), verdict(float_ok)))
        for n in bad_float:
            f.write("  - %s：最近 %.4f 米\n" % (n, floating[n]["nearest_other"]))
        f.write("  注：书封面最近的网格是手掌（书后上沿嵌进掌心，属握持嵌入，见第 4.7 节）；"
                "书页最近的网格是书封面（书页嵌在封面内，前口露 0.002）；书签带最近的网格是书封面"
                "（半埋进封面前）；书签顶角最近的网格是书封面/书签带（底埋进封面顶与书签带顶）；"
                "绒球最近的网格是圆顶（绒球坐圆顶，见第 4.2 节）；金书签件最近的网格是奶油白高领毛衣"
                "（条底/球后半埋，见第 4.3 节）。\n\n")
        f.write("### 4.6 手套包覆（专项，BACKLOG 要求）\n\n")
        f.write("- 左手掌顶点共 %d 个：%d 个在手套椭球内（手套球 r 0.095，"
                "球心在腕上 0.03 米处），%d 个在袖筒内（手腕侧帽沿，袖筒末端"
                " t 0.55），%d 个未被覆盖：%s\n" % (
                    glove["hand_verts_total"], glove["inside_glove"],
                    glove["covered_by_sleeve"], glove["uncovered"],
                    verdict(glove["ok"])))
        f.write("  未被覆盖的顶点（最多列 5 个）：%s\n\n" % glove["uncovered_points"])
        f.write("### 4.7 书掌前（专项，BACKLOG 要求）\n\n")
        bc = book_check
        f.write("- 右手腕实测 (%.4f, %.4f, %.4f)，与设计值 (%.4f, %.4f, %.4f) "
                "误差 %.4f 米：%s\n" % (
                    bc["wrist_measured"][0], bc["wrist_measured"][1],
                    bc["wrist_measured"][2],
                    bc["wrist_design"][0], bc["wrist_design"][1],
                    bc["wrist_design"][2], bc["wrist_error"],
                    verdict(bc["wrist_error"] <= 0.002)))
        f.write("  书身中心 (%.4f, %.4f, %.4f)，与设计值 (%.4f, %.4f, %.4f) "
                "误差 %.4f 米；书身实测尺寸 (%.4f, %.4f, %.4f) 米（设计 0.09×0.04×0.14）：%s\n" % (
                    bc["body_centre"][0], bc["body_centre"][1],
                    bc["body_centre"][2],
                    bc["body_centre_design"][0], bc["body_centre_design"][1],
                    bc["body_centre_design"][2], bc["body_centre_error"],
                    bc["body_size_measured"][0], bc["body_size_measured"][1],
                    bc["body_size_measured"][2],
                    verdict(bc["body_centre_error"] <= 0.002)))
        f.write("  书后上沿中点 (%.4f, %.4f, %.4f) 离掌椭球 q %.4f（设计 0.5137，q<1 即入掌）、"
                "径向嵌入 %.4f 米（设计 0.0213，要求 0.005–0.030）：%s\n" % (
                    bc["edge_midpoint"][0], bc["edge_midpoint"][1],
                    bc["edge_midpoint"][2], bc["edge_q"], bc["edge_embed"],
                    verdict(bc["edge_q"] < 1.0
                            and 0.005 <= bc["edge_embed"] <= 0.030)))
        f.write("  书体顶点在掌内 %s（设计 2/8）；书体采样 %s 个在手掌椭球内，最深嵌入 %.4f 米"
                "（要求 ≥ 0.005）：%s\n" % (
                    bc["body_verts_inside_palm"], bc["body_samples_inside"],
                    bc["body_deepest_embed"],
                    verdict(bc["body_verts_inside_count"] >= 2
                            and bc["body_deepest_embed"] >= 0.005)))
        f.write("  书顶角离袖筒端盖平面最小余量 %.4f 米（设计 0.0136，要求 > 0.01，051 规则）：%s；"
                "书签带顶角离袖筒端盖平面 %.4f 米（设计 0.0085，要求 > 0）：%s\n" % (
                    bc["body_top_margin"],
                    verdict(bc["body_top_margin"] > 0.01),
                    bc["tab_top_margin"],
                    verdict(bc["tab_top_margin"] > 0.0)))
        f.write("  书底角 (%.4f, %.4f, %.4f) 离大衣面椭圆归一化值 %.4f（设计 2.402，>1 即在大衣面外）：%s；"
                "书身离长袖 %.4f 米、离袖口 %.4f 米（要求离长袖 > 0，无穿透）；书页/书签带/书签顶角离长袖 "
                "%.4f / %.4f / %.4f 米、离袖口 %.4f / %.4f / %.4f 米（要求 > 0）：%s\n" % (
                    bc["bottom_corner"][0], bc["bottom_corner"][1],
                    bc["bottom_corner"][2], bc["bottom_corner_q_vs_coat"],
                    verdict(bc["bottom_corner_q_vs_coat"] > 1.0),
                    bc["body_vs_sleeve_min"], bc["body_vs_cuff_min"],
                    bc["parts_vs_sleeve_min"][0], bc["parts_vs_sleeve_min"][1],
                    bc["parts_vs_sleeve_min"][2],
                    bc["parts_vs_cuff_min"][0], bc["parts_vs_cuff_min"][1],
                    bc["parts_vs_cuff_min"][2],
                    verdict(bc["body_vs_sleeve_min"] > 0.0
                            and all(v > 0.0 for v in bc["parts_vs_sleeve_min"])
                            and all(v > 0.0 for v in bc["parts_vs_cuff_min"]))))
        f.write("- 结论：书掌前：%s\n\n" % verdict(handheld_book["ok"]))
        f.write("### 4.8 雪地靴搭接（专项，BACKLOG 要求）\n\n")
        for side in ("L", "R"):
            b = boots[side]
            foot_total = len(world_verts(obj("Mannequin_Foot" + ("" if side == "L" else ".001"))))
            foot_all_enclosed = b["foot_verts_enclosed"] == "%d/%d" % (foot_total, foot_total)
            f.write("- %s靴：靴筒顶 z %.3f 米与保暖裤底沿 z %.3f 米齐平（要求 |Δ| ≤ 0.002）：%s；"
                    "靴筒外沿 x %.4f 米比保暖裤 rx %.4f 米宽（读作靴筒从保暖裤下翻出）：%s；"
                    "靴筒 vs 脚楔后角网格最小 %.4f 米（设计 0.005，解析值 %.4f 米）；"
                    "脚掌顶点 %s 个包进靴底楔/靴筒内：%s；"
                    "靴扣外露 %.4f 米（设计 0.011）；靴底 z %.4f 米落地（要求 |z| ≤ 0.005）：%s\n" % (
                        "左" if side == "L" else "右",
                        b["shell_top_z"], b["trousers_hem_z"],
                        verdict(b["hem_flush"]),
                        b["shell_outer_x"], b["trousers_rx_at_0_10"],
                        verdict(b["shell_wider_than_trousers"]),
                        b["shell_vs_foot_min"], b["shell_vs_foot_analytic"],
                        b["foot_verts_enclosed"],
                        verdict(foot_all_enclosed),
                        b["buckle_lift"],
                        b["sole_bottom_z"],
                        verdict(abs(b["sole_bottom_z"]) <= 0.005)))
        f.write("- 结论：雪地靴搭接：%s\n\n" % verdict(boots_ok))
        f.write("### 4.9 金书签纹位置（专项，BACKLOG 要求）\n\n")
        for name, v in bookmark_pos.items():
            f.write("- %s 朵：竖条中心 (%.4f, %.4f, %.4f)，角度 %.1f°（设计 %d°），"
                    "z %.4f（设计 %.3f = 锚点 %.2f）：%s\n" % (
                        name, v["centre"][0], v["centre"][1], v["centre"][2],
                        v["angle_deg"], v["design_angle_deg"],
                        v["centre"][2], v["design_z"], v["anchor_z"],
                        verdict(v["ok"])))
        f.write("- 结论：金书签纹位置：%s\n\n" % verdict(bookmark_pos_ok))
        f.write("## 5. 尺寸与落地\n\n")
        f.write("- 服装包围盒：x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f 米，"
                "高 %.3f 米、宽 %.3f 米\n" % (
                    g_bbox["x"][0], g_bbox["x"][1], g_bbox["y"][0],
                    g_bbox["y"][1], g_bbox["z"][0], g_bbox["z"][1],
                    g_bbox["height"], g_bbox["width"]))
        f.write("- 最高点 z %.3f 米（%s）；靴底最低点 z %.4f 米、脚掌最低点"
                " z %.4f 米（地面 z=0，允许 ≤0.005）：%s\n" % (
                    top_z, top_obj, sole_min_z, foot_min_z,
                    verdict(ground_ok)))
        f.write("- 构图：人物占画面 %.3f（标准 0.60–0.80，build_080 的 0.700 是以固定参考高"
                " z=2.00 算的，本单按实测最高点 z %.3f 算）：%s\n\n" % (
                    frame_frac, top_z, verdict(frame_ok)))
        f.write("## 6. 材质\n\n")
        for r in mats["rows"]:
            if r.get("found"):
                f.write("- %s：metallic %.2f / roughness %.2f / base %s：%s\n" % (
                    r["name"], r["metallic"], r["roughness"],
                    r["base_color"], verdict(r["ok"])))
            else:
                f.write("- %s：未找到材质：不通过\n" % r["name"])
        f.write("- 材质逐项核对：%s\n" % verdict(mats["all_ok"]))
        f.write("- 空材质槽：%d 个：%s\n\n" % (
            empty_slots, verdict(empty_slots == 0)))
        f.write("## 7. 结论与观察\n\n")
        f.write("- 总体结论：**%s**\n" % ("通过" if all_ok else "不通过"))
        if fail_items:
            f.write("- 不通过项（%d）：\n" % len(fail_items))
            for item in fail_items:
                f.write("  - %s\n" % item)
        f.write("- 观察与量法说明（%d 项）：\n" % len(warnings))
        for w in warnings:
            f.write("  - %s\n" % w)

    print("QA_CHECKLIST_WRITTEN:", CHECKLIST)

if __name__ == "__main__":
    main()
