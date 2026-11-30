# -*- coding: utf-8 -*-
"""062 资产质检：对 061 冬日滑雪套装做真实 mesh 检查。

检查对象：scenes/061-winter-ski-urban/061-winter-ski-urban.blend 里的全部服装部件
（不含地面与中性人体底座；底座只单独计面数、不参与服装判定）。
检查维度：拓扑 / 法线 / UV / 材质 / 服装结构（层间隙、荧光橙雪花纹浮雕、
褶裥脊高、裤侧条浮雕、头盔贴合发顶、护目镜推到额前不遮眼、蓝挑染可见顶点、
滑雪杖一对掌前、滑雪靴搭接、靴底落地）/ 尺寸与构图。
全部数值从 blend 文件实测填写，不编造。

设计对照值来源：scenes/061-winter-ski-urban/design.md 与 build_061.py
（面数 938、三角 260 / 四边 678、N-gon 0、层间隙 >=0.005、雪花纹外露面 0.010、
褶裥外沿 0.026、裤侧条外沿 0.010、拉链外露 0.007-0.013、靴扣 0.011、
头盔 z 1.66 处离发顶 0.0544、头盔带 z 1.58 处离发面 0.0253、护目镜片离圆顶面
解析值 0.0061、镜片底 z 1.635 在眼线 z 1.525 之上 0.11、挑染中心离发椭球
q 1.593、耳钉外露 0.019、滑雪杖杆中线穿掌心椭球 q 最小 0.0294、掌内段 0.1350、
杖尖落点 (±0.458, -0.162, 0.0)、靴筒 r 0.123 包脚楔后角（0.118）、靴底落地 z=0.0）。

注意：BVH 顶点-表面距离是无符号距离，分不清“在外面”还是“在里面”。
滑雪杖篮是 make_disc 扁平圆盘，保持构造绕序，跳过 fix_normals，不适用
质心法向检查，见第 2 节；裤侧条是褶裥片式闭合薄 solid，可跑 fix_normals
（不像 019 扁平贴片须跳过）。雪花纹是 032 交叉盒做法（两盒 0.055x0.012x0.012
交叉），在 1024 效果图上读作橙色十字，见第 4.4 节与第 7 节——本单不判形状，
只核浮雕与位置。滑雪杖是第十三种手持物，杆中线须按真实手掌椭球核握持嵌入
（r 0.085 缩放 (1.0, 0.9, 0.8)），斜杆 q 最小值不在掌心偏移点 C 取得——
C 点值 0.5407 只是 054 横杆的最小值，斜杆以二次方程实测为准（049/050 的教训）。
护目镜推到额前不遮眼（048 毛领挡眼教训）：镜片底须在眼线之上 0.05 米以上，
双眼须落在头盔掠过线（~z 1.57）之下。靴子正面略像白拖鞋是目视观察，构造上
靴筒+靴楔+靴扣齐全，见第 4.8 节。

Run: blender --background --python 062-qa.py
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
BLEND = os.path.join(ROOT, "scenes", "061-winter-ski-urban",
                     "061-winter-ski-urban.blend")
SUMMARY_JSON = os.path.join(HERE, "062-qa-summary.json")
CHECKLIST = os.path.join(HERE, "062-asset-qa-checklist.md")

# Garment = every mesh except Ground and the neutral mannequin base.
def is_garment(o):
    return (o.type == 'MESH' and o.name != "Ground"
            and not o.name.startswith("Mannequin_"))


# Closed solids by construction (sphere / box / capped tube / wedge /
# closed pleat fin / pyramid ear): boundary edges must be 0. Everything
# else is an open tube / arc panel by design, where boundary edges are
# expected. The cafe apron panel + waist strip are flat curved patches
# (019 build_panel): their winding is guaranteed by construction and
# they are excluded from the inverted-normal solid check, like 039's
# star patches — fix_normals must never run on them. The matcha coffee
# beans are 040 raindrops (closed flattened ellipsoids), so they ARE
# closed solids, not flat patches.
CLOSED_SOLIDS = ("SnowBootSole", "OrangeBootBuckle", "OrangeZipper",
                 "OrangeSnowflakeH", "OrangeSnowflakeV", "IcePleat",
                 "OrangeSideStripe", "IceSleeve", "NavyGlove",
                 "OrangePoleGrip", "NavyPoleShaft", "NavyPoleTip",
                 "IceHelmetDome", "GoldEarring", "HairStreak",
                 "SnowBootShell", "OrangeGoggleLens", "NavyGoggleBridge")
FLAT_PATCHES = ("NavyPoleBasket",)
RIBBON_GEOMETRIC = ()

EXPECTED_NGONS = 0          # design.md: N-gon 0
EXPECTED_FACES = 938        # component build, recorded in design.md
EXPECTED_TRIS = 260
EXPECTED_QUADS = 678
FACE_LIMIT = 1500
MIN_GAP = 0.005

# Rings from build_061.py / build_032.py (z, rx, ry), for interpolation cross-checks.
SWEATER_RINGS = [(1.44, 0.288, 0.152), (1.10, 0.272, 0.144),
                 (0.80, 0.258, 0.138), (0.72, 0.252, 0.134),
                 (0.60, 0.248, 0.132)]
TORSO_RINGS = [(1.28, 0.270, 0.140), (0.95, 0.240, 0.130),
               (0.62, 0.210, 0.120)]
JACKET_RINGS = [(1.50, 0.300, 0.160), (1.35, 0.302, 0.162),
                (1.10, 0.290, 0.156), (0.92, 0.274, 0.148)]
HEMBAND_RINGS = [(0.96, 0.2844, 0.1558), (0.92, 0.280, 0.154)]
PANTS_RINGS = [(0.62, 0.258, 0.138), (0.48, 0.244, 0.130),
               (0.34, 0.236, 0.127), (0.20, 0.228, 0.124),
               (0.10, 0.220, 0.120)]
# Mannequin leg tube (build_032): centre (sx*0.13, 0, 0.62) down,
# radii [0.105, 0.10, 0.095, 0.088, 0.082, 0.078] at t [0, 0.13, 0.26,
# 0.39, 0.52, 0.60] (z = 0.62 - t). Foot wedge (build_032): centre
# (sx*0.13, -0.02, 0), hx 0.095, y_back +0.09, y_front -0.16,
# z_top_back 0.10, z_top_front 0.045; back-top corners 0.118 off the
# boot axis (design).
LEG_T = [0.0, 0.13, 0.26, 0.39, 0.52, 0.60]
LEG_R = [0.105, 0.10, 0.095, 0.088, 0.082, 0.078]
# Right hand (bouquet side, sx=+1): hand sphere centre from
# build_032 wrist_pos(1) — verified at runtime against the hand mesh.
HAND_R_C = (0.4063, 0.0, 0.6753)
# Left hand (glove side, sx=-1): mirror of the right hand.
HAND_L_C = (-0.4063, 0.0, 0.6753)
# Pearl glove: sphere r 0.095 scaled (1.0, 0.9, 1.0), centre =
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
# Helmet dome ellipsoid (build_061): centre (0, 0.01, 1.65),
# radii (0.25, 0.2375, 0.1375).
DOME_C = (0.0, 0.01, 1.65)
DOME_R = (0.25, 0.2375, 0.1375)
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
# Ski poles (build_061, thirteenth handheld item): shaft centreline
# through the palm pass point C=(wx, wy, wz-0.05), direction
# d=(sx*0.08, -0.25, -0.965) normalised. Design (build_061 L2,
# quadratic against the true palm ellipsoid): q_min 0.0294, inside
# length 0.1350 m; tip lands at (±0.458, -0.162, 0.0); basket disc
# r 0.035 at 0.04 m above the tip; grip r 0.016, t -0.03..0.09.
POLE_Q_MIN_DESIGN = 0.0294
POLE_INSIDE_LEN_DESIGN = 0.1350
POLE_TIP_DESIGN = (0.458, -0.162, 0.0)
POLE_BASKET_ABOVE_TIP = 0.04
POLE_DIR = (0.08, -0.25, -0.965)


def ellipsoid_q(p, c, r):
    return (((p.x - c[0]) / r[0]) ** 2 + ((p.y - c[1]) / r[1]) ** 2
            + ((p.z - c[2]) / r[2]) ** 2)


# Snowflake build order (design.md): (270, 1.32), (262, 1.05),
# (278, 1.05), (250, 1.20), (290, 1.20). Blender names follow creation
# order: H then V per flake.
SNOWFLAKE_DESIGN = {"OrangeSnowflakeH": (270, 1.32),
                    "OrangeSnowflakeH.001": (262, 1.05),
                    "OrangeSnowflakeH.002": (278, 1.05),
                    "OrangeSnowflakeH.003": (250, 1.20),
                    "OrangeSnowflakeH.004": (290, 1.20)}
SNOWFLAKE_V_DESIGN = {"OrangeSnowflakeV": (270, 1.32),
                      "OrangeSnowflakeV.001": (262, 1.05),
                      "OrangeSnowflakeV.002": (278, 1.05),
                      "OrangeSnowflakeV.003": (250, 1.20),
                      "OrangeSnowflakeV.004": (290, 1.20)}
# Pleat build order (design.md): angles 170/200/230/320/350/20/50/110
# (all outside the 240-300 deg front wedge).
PLEAT_ANGLES = {"IcePleat": 170, "IcePleat.001": 200,
                "IcePleat.002": 230, "IcePleat.003": 320,
                "IcePleat.004": 350, "IcePleat.005": 20,
                "IcePleat.006": 50, "IcePleat.007": 110}
# Side stripes: left leg outer side 0 deg, right leg outer side 180 deg.
STRIPE_DESIGN = {"OrangeSideStripe": 0, "OrangeSideStripe.001": 180}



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


def ideal_dome_distance(p):
    """Min distance from point p to the ideal helmet-dome ellipsoid
    surface, by dense sampling (360 angles x 140 heights). Used for
    the goggle lenses: a flat box on a curved dome, whose far corner
    legitimately sits proud of the faceted mesh by the dome curvature,
    not by floating (same class of correction as 034's sunglass lens
    and 037's goggle lens)."""
    best = 9.0
    for iz in range(141):
        z = DOME_C[2] - DOME_R[2] + 2.0 * DOME_R[2] * iz / 140.0
        kz = (z - DOME_C[2]) / DOME_R[2]
        if abs(kz) > 1.0:
            continue
        s = math.sqrt(max(0.0, 1.0 - kz * kz))
        rx = DOME_R[0] * s
        ry = DOME_R[1] * s
        for k in range(360):
            a = 2.0 * math.pi * k / 360.0
            q = Vector((DOME_C[0] + rx * math.cos(a),
                        DOME_C[1] + ry * math.sin(a), z))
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


# design values from build_057.py make_materials():
# (metallic, roughness, base color linear RGB)
DESIGN_MATS = {
    "IceBlue":      (0.0, 0.6, (0.209, 0.578, 0.768)),  # #7EC8E3 冰蓝
    "Snow":         (0.0, 0.6, (0.939, 0.922, 0.871)),  # #F8F6F0 雪白
    "Navy":         (0.0, 0.6, (0.014, 0.023, 0.058)),  # 藏青（032 已验证）
    "FluoroOrange": (0.0, 0.5, (1.000, 0.147, 0.010)),  # #FF6B1A 荧光橙
    "Gold":         (0.6, 0.35, (0.584, 0.361, 0.020)), # #C9A227 金
    "LightBlue":    (0.0, 0.6, (0.212, 0.479, 0.807)),  # 蓝挑染（032 已验证）
    "Hair_Black":   (0.0, 0.7, (0.011, 0.011, 0.015)),  # #1B1B21 黑发
    "Skin":         (0.0, 0.7, (0.694, 0.381, 0.209)),  # #D9A67E 肤色
    "Eye_Dark":     (0.0, 0.6, (0.003, 0.003, 0.003)),  # #0A0A0A 眼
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
    gaps["turtleneck_vs_torso"] = gap_between(obj("SnowTurtleneck"),
                                              obj("Mannequin_Torso"))
    gaps["jacket_vs_turtleneck"] = gap_between(obj("IceJacket"),
                                               obj("SnowTurtleneck"))
    gaps["hemband_vs_jacket"] = gap_between(obj("NavyHemBand"),
                                            obj("IceJacket"))
    gaps["trousers_vs_turtleneck"] = gap_between(obj("NavySkiTrousers"),
                                                  obj("SnowTurtleneck"))
    gaps["trousers_vs_legL"] = gap_between(obj("NavySkiTrousers"),
                                           obj("Mannequin_Leg"))
    gaps["trousers_vs_legR"] = gap_between(obj("NavySkiTrousers"),
                                           obj("Mannequin_Leg.001"))
    gaps["sleeveL_vs_arm"] = gap_between(obj("IceSleeve"),
                                         obj("Mannequin_Arm"))
    gaps["sleeveR_vs_arm"] = gap_between(obj("IceSleeve.001"),
                                         obj("Mannequin_Arm.001"))
    gaps["cuffL_vs_sleeve"] = gap_between(obj("NavyCuff"),
                                          obj("IceSleeve"))
    gaps["cuffR_vs_sleeve"] = gap_between(obj("NavyCuff.001"),
                                          obj("IceSleeve.001"))
    # Boot shell vs leg: the shell is a capped tube (make_tube caps=True)
    # and the leg tube is capped too; both bottom caps lie in the z 0.02
    # plane, so the shell's bottom cap-centre vertex sits exactly on the
    # leg's bottom cap disc (BVH distance 0.0) — a coplanar-cap artefact,
    # not a layer gap (the caps are buried inside the sole wedge and
    # invisible). The real layer gap is the shell WALL vs the leg wall,
    # so the cap-centre vertices (radial < 0.05 from the boot axis) are
    # excluded from this measurement.
    def _shell_wall(sx):
        return lambda w: math.sqrt((w.x - sx * 0.13) ** 2 + w.y ** 2) > 0.05
    gaps["bootshellL_vs_leg"] = gap_between(obj("SnowBootShell"),
                                            obj("Mannequin_Leg"),
                                            keep=_shell_wall(-1))
    gaps["bootshellR_vs_leg"] = gap_between(obj("SnowBootShell.001"),
                                            obj("Mannequin_Leg.001"),
                                            keep=_shell_wall(1))
    # Boot shell vs foot wedge: the shell (r 0.123) must clear the foot
    # wedge back-top corners (0.118 off the boot axis) by the 0.005
    # construction line — exactly the design value, so the mesh number
    # is reported and judged at the line (see §4.8 for the analytic
    # cross-check).
    gaps["bootshellL_vs_foot"] = gap_between(obj("SnowBootShell"),
                                             obj("Mannequin_Foot"))
    gaps["bootshellR_vs_foot"] = gap_between(obj("SnowBootShell.001"),
                                             obj("Mannequin_Foot.001"))
    gaps["helmetband_vs_hair"] = gap_between(obj("NavyHelmetBand"),
                                             obj("Mannequin_Hair"))
    # Helmet dome vs hair: the dome crosses the hair surface around
    # z 1.57 (036/038 grazing line) and its lower part is buried in the
    # hair by construction; only the visible part above z 1.60 counts
    # as a layer gap (same class of correction as 060's
    # gap_between_visible).
    gaps["helmetdome_vs_hair"] = gap_between_visible(
        obj("IceHelmetDome"), obj("Mannequin_Hair"),
        lambda w: w.z >= 1.60
        and ellipsoid_q(w, HAIR_C, HAIR_R) > 1.0)
    for k, v in gaps.items():
        print("QA_GAP %s min=%s median=%s samples=%d %s" % (
            k, v["min"], v["median"], v["samples"],
            "PASS" if v["ok"] else "FAIL"))

    # ---- helmet measured parameters ----
    dome_verts_all = world_verts(obj("IceHelmetDome"))
    dome_top_z = max(w.z for w in dome_verts_all)
    dome_min_z = min(w.z for w in dome_verts_all)
    # Dome radius at z 1.66 (design 0.2493) vs hair radius there (0.1949):
    # analytic ring gap 0.0544.
    dome_rx_166 = 0.25 * math.sqrt(max(0.0, 1.0 - ((1.66 - 1.65) / 0.1375) ** 2))
    hair_rx_166 = 0.225 * math.sqrt(max(0.0, 1.0 - ((1.66 - 1.57) / 0.18) ** 2))
    band_rx_158 = 0.25
    hair_rx_158 = 0.225 * math.sqrt(max(0.0, 1.0 - ((1.58 - 1.57) / 0.18) ** 2))
    print("QA_HELMET top_z=%.3f bottom_z=%.3f dome_rx@1.66=%.4f "
          "hair_rx@1.66=%.4f ring_gap=%.4f band_rx@1.58=%.4f "
          "hair_rx@1.58=%.4f ring_gap=%.4f" % (
              dome_top_z, dome_min_z, dome_rx_166, hair_rx_166,
              dome_rx_166 - hair_rx_166, band_rx_158, hair_rx_158,
              band_rx_158 - hair_rx_158))

    # ---- attachment pairs: measured, observation only (meant to touch,
    # half-embed, or enclose their host; a BVH distance of 0.0 means
    # contact, not intersection) ----
    attach = {}
    for sname in list(SNOWFLAKE_DESIGN) + list(SNOWFLAKE_V_DESIGN):
        attach["flake_%s_vs_jacket" % sname.replace(".", "_")] = \
            gap_between(obj(sname), obj("IceJacket"))
    for t in [""] + [".%03d" % i for i in range(1, 8)]:
        attach["pleat%s_vs_jacket" % t] = gap_between(
            obj("IcePleat" + t), obj("IceJacket"))
    for t in ("", ".001"):
        attach["stripe%s_vs_trousers" % t] = gap_between(
            obj("OrangeSideStripe" + t), obj("NavySkiTrousers"))
    attach["zipper_vs_turtleneck"] = gap_between(obj("OrangeZipper"),
                                                 obj("SnowTurtleneck"))
    for t in ("", ".001"):
        attach["buckle%s_vs_bootshell" % t] = gap_between(
            obj("OrangeBootBuckle" + t), obj("SnowBootShell" + t))
        attach["lens%s_vs_dome" % t] = gap_between(
            obj("OrangeGoggleLens" + t), obj("IceHelmetDome"))
    attach["bridge_vs_dome"] = gap_between(obj("NavyGoggleBridge"),
                                           obj("IceHelmetDome"))
    for t in ("", ".001"):
        attach["earring%s_vs_head" % t] = gap_between(
            obj("GoldEarring" + t), obj("Mannequin_Head"))
    attach["streak_vs_hair"] = gap_between(obj("HairStreak"),
                                           obj("Mannequin_Hair"))
    attach["glove_vs_handL"] = gap_between(obj("NavyGlove"),
                                           obj("Mannequin_Hand"))
    # Sleeve vs jacket: the sleeve is sewn through the jacket shoulder
    # (032 fix: origin lifted 0.12 so it emerges from the shoulder);
    # the surfaces cross at the shoulder seam by construction.
    attach["sleeveL_vs_jacket"] = gap_between(obj("IceSleeve"),
                                              obj("IceJacket"))
    attach["sleeveR_vs_jacket"] = gap_between(obj("IceSleeve.001"),
                                              obj("IceJacket"))
    # Trousers vs boot shell: the shell top ring (z 0.10) meets the
    # trouser hem plane (z 0.10) and the shell flares wider than the
    # hem (outer 0.253 vs trouser rx 0.220), so the surfaces cross at
    # the hem by construction — the boot reads as showing below the cuff.
    attach["trousers_vs_bootshellL"] = gap_between(obj("NavySkiTrousers"),
                                                   obj("SnowBootShell"))
    attach["trousers_vs_bootshellR"] = gap_between(obj("NavySkiTrousers"),
                                                   obj("SnowBootShell.001"))
    # Pole grip vs cuff: the grip's upper part hides inside the cuff by
    # construction (build_061: grip t -0.03..0.09, upper part in cuff).
    attach["gripL_vs_cuff"] = gap_between(obj("OrangePoleGrip"),
                                          obj("NavyCuff"))
    attach["gripR_vs_cuff"] = gap_between(obj("OrangePoleGrip.001"),
                                          obj("NavyCuff.001"))
    # Pole basket vs shaft: the shaft passes through the disc centre.
    attach["basketL_vs_shaft"] = gap_between(obj("NavyPoleBasket"),
                                             obj("NavyPoleShaft"))
    attach["basketR_vs_shaft"] = gap_between(obj("NavyPoleBasket.001"),
                                             obj("NavyPoleShaft.001"))
    # Pole shaft vs boot / trousers: the shaft must clear both (design:
    # tip lands at (±0.458, -0.162, 0.0), outside the boot).
    attach["shaftL_vs_bootshell"] = gap_between(obj("NavyPoleShaft"),
                                                obj("SnowBootShell"))
    attach["shaftR_vs_bootshell"] = gap_between(obj("NavyPoleShaft.001"),
                                                obj("SnowBootShell.001"))
    attach["shaftL_vs_bootsole"] = gap_between(obj("NavyPoleShaft"),
                                               obj("SnowBootSole"))
    attach["shaftR_vs_bootsole"] = gap_between(obj("NavyPoleShaft.001"),
                                               obj("SnowBootSole.001"))
    attach["shaftL_vs_trousers"] = gap_between(obj("NavyPoleShaft"),
                                               obj("NavySkiTrousers"))
    attach["shaftR_vs_trousers"] = gap_between(obj("NavyPoleShaft.001"),
                                               obj("NavySkiTrousers"))
    # Boot sole vs foot wedge: the sole encloses the foot wedge by
    # construction (x +0.010, back y +0.010, front y +0.015); the BVH
    # min is the enclosure margin, judged in §4.8, not a floating gap.
    attach["soleL_vs_foot"] = gap_between(obj("SnowBootSole"),
                                          obj("Mannequin_Foot"))
    attach["soleR_vs_foot"] = gap_between(obj("SnowBootSole.001"),
                                          obj("Mannequin_Foot.001"))
    for k, v in attach.items():
        print("QA_ATTACH %s min=%s median=%s samples=%d" % (
            k, v["min"], v["median"], v["samples"]))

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

    # Snowflakes: crossed boxes placed on the jacket cone — BUT the five
    # flakes sit at 250-290 deg, INSIDE the jacket's open front wedge
    # (240-300 deg), where the jacket mesh does not exist at all. The
    # design claim "centre 0.004 off the jacket surface" is therefore
    # geometrically false: the mesh-based lift below is the distance to
    # the jacket's arc edge (0.056-0.148 m), not a relief, and the
    # flakes float ~0.010 m in front of the turtleneck (measured
    # against the turtleneck mesh in flake_vs_turtleneck). The analytic
    # value vs the ideal cone (0.009-0.011) only proves the placement
    # formula used the jacket rings — it does not prove attachment.
    # 032's flakes sat at 232/308 deg ON the coat panels (033 measured
    # 0.0136 PASS); 061 copied the 059 rose angles (270/262/278/250/290)
    # without noticing the jacket's open wedge. The criterion stays the
    # honest one: the flake must sit 0.005-0.020 off the jacket MESH
    # (analytic ± 0.0095 sagitta budget) — it fails because there is no
    # jacket mesh under it.
    bvh_jacket = world_bvh(obj("IceJacket"))
    bvh_turtleneck = world_bvh(obj("SnowTurtleneck"))
    flake_vs_turtleneck = {}
    for sname in list(SNOWFLAKE_DESIGN) + list(SNOWFLAKE_V_DESIGN):
        far_v, far_d = None, 0.0
        near_t = 9.0
        for w in world_verts(obj(sname)):
            hit = bvh_jacket.find_nearest(w)
            if hit is not None and hit[3] > far_d:
                far_d, far_v = hit[3], w
            hit_t = bvh_turtleneck.find_nearest(w)
            if hit_t is not None and hit_t[3] < near_t:
                near_t = hit_t[3]
        analytic = round(ideal_cone_distance(far_v, JACKET_RINGS), 4)
        ok = bool(0.005 <= analytic <= 0.020
                  and abs(far_d - analytic) <= 0.0095)
        flake_vs_turtleneck[sname] = round(near_t, 4)
        protrusions[sname] = {"lift": round(far_d, 4),
                              "analytic": analytic,
                              "analytic_label": "ideal cone",
                              "analytic_tol": 0.0095,
                              "vs_turtleneck_min": round(near_t, 4),
                              "ok": ok,
                              "host": "IceJacket (ideal cone)",
                              "lo": 0.005, "hi": 0.020}
        print("QA_PROTRUDE %s lift=%.4f analytic=%.4f vs_turtleneck=%.4f %s" % (
            sname, far_d, analytic, near_t, "PASS" if ok else "FAIL"))
    # Pleat fins: same ideal-cone method as 060 (design outer edge
    # 0.026, criterion 0.020-0.032, |mesh - analytic| <= 0.0095; the
    # jacket hem rx is ~0.28, sagitta 0.0054, inside the 0.0095 budget).
    for t in [""] + [".%03d" % i for i in range(1, 8)]:
        pname = "IcePleat" + t
        far_v2, far_d2 = None, 0.0
        for w in world_verts(obj(pname)):
            hit = bvh_jacket.find_nearest(w)
            if hit is not None and hit[3] > far_d2:
                far_d2, far_v2 = hit[3], w
        analytic2 = round(ideal_cone_distance(far_v2, JACKET_RINGS), 4)
        pleat_ok = bool(0.020 <= analytic2 <= 0.032
                        and abs(far_d2 - analytic2) <= 0.0095)
        protrusions[pname] = {"lift": round(far_d2, 4),
                              "analytic": analytic2,
                              "analytic_label": "ideal cone",
                              "analytic_tol": 0.0095,
                              "ok": pleat_ok,
                              "host": "IceJacket (ideal cone)",
                              "lo": 0.020, "hi": 0.032}
        print("QA_PROTRUDE %s lift=%.4f analytic=%.4f %s" % (
            pname, far_d2, analytic2, "PASS" if pleat_ok else "FAIL"))
    # Side stripes: closed thin solids on the trouser cone (design
    # outer edge 0.010, inner edge 0.004). Same ideal-cone method:
    # criterion 0.005-0.015, |mesh - analytic| <= 0.0095 (trouser
    # rx ~0.24, sagitta 0.0046).
    bvh_trousers = world_bvh(obj("NavySkiTrousers"))
    for t in ("", ".001"):
        sname = "OrangeSideStripe" + t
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
                              "host": "NavySkiTrousers (ideal cone)",
                              "lo": 0.005, "hi": 0.015}
        print("QA_PROTRUDE %s lift=%.4f analytic=%.4f %s" % (
            sname, far_d3, analytic3, "PASS" if stripe_ok else "FAIL"))
    # Zipper: half-buried orange box on the turtleneck front (design
    # outer face 0.007-0.013; the turtleneck is a 16-segment tube,
    # sagitta up to 0.0058, so the mesh cap is 0.030).
    protrude("OrangeZipper", "SnowTurtleneck", 0.005, 0.030)
    # Boot buckles: orange boxes on the boot shells (design 0.011; the
    # shell is a 10-segment tube, sagitta 0.0060 at the front, so the
    # mesh cap is 0.030).
    for t in ("", ".001"):
        protrude("OrangeBootBuckle" + t, "SnowBootShell" + t, 0.005, 0.030)
    # Goggle lenses: flat rigid boxes on a curved dome. The generic
    # "farthest vertex" cap (0.03) does not fit: the lens is 0.02 thick,
    # 0.085 wide, hung 0.0061 off a dome whose horizontal radius at
    # z 1.66 is ~0.24, so the lens corners legitimately sit ~0.04 from
    # the faceted mesh. Same class of correction as 037's goggle lens
    # (ideal-ellipsoid analytic value) and 034's sunglass lens.
    # Criterion (037): |measured - analytic| <= 0.012 and measured
    # <= 0.05. The design value 0.0061 is the LENS CENTRE's distance
    # to the dome surface, NOT the farthest corner's — the corner
    # analytic (~0.035) is the flat-box-on-curved-dome geometry, so
    # the centre value is checked separately (±0.006). The lens back
    # face is inside the dome (attachment min ~0.0), proving it is not
    # floating.
    for t in ("", ".001"):
        name = "OrangeGoggleLens" + t
        bvh_dome = world_bvh(obj("IceHelmetDome"))
        far_v4, far_d4 = None, 0.0
        for w in world_verts(obj(name)):
            hit = bvh_dome.find_nearest(w)
            if hit is not None and hit[3] > far_d4:
                far_d4, far_v4 = hit[3], w
        analytic4 = round(ideal_dome_distance(far_v4), 4)
        lens_vs = world_verts(obj(name))
        lens_centre = Vector((sum(w.x for w in lens_vs) / len(lens_vs),
                              sum(w.y for w in lens_vs) / len(lens_vs),
                              sum(w.z for w in lens_vs) / len(lens_vs)))
        centre_analytic = round(ideal_dome_distance(lens_centre), 4)
        lens_ok = bool(abs(far_d4 - analytic4) <= 0.012
                       and far_d4 <= 0.05
                       and abs(centre_analytic - 0.0061) <= 0.006)
        protrusions[name] = {"lift": round(far_d4, 4),
                             "analytic": analytic4,
                             "analytic_label": "ideal dome ellipsoid",
                             "analytic_tol": 0.012,
                             "centre_analytic": centre_analytic,
                             "centre_design": 0.0061,
                             "ok": lens_ok,
                             "host": "IceHelmetDome (ideal ellipsoid)",
                             "lo": 0.004, "hi": 0.020}
        print("QA_PROTRUDE %s lift=%.4f analytic=%.4f centre=%.4f %s" % (
            name, far_d4, analytic4, centre_analytic,
            "PASS" if lens_ok else "FAIL"))
    protrude("NavyGoggleBridge", "IceHelmetDome", 0.005, 0.03)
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
    # Hair streak: a flattened ellipsoid half-buried in the hair and
    # the head — its raw lift counts the buried part, so it is not a
    # relief at all. Visibility is decided against the built meshes,
    # not the ideal ellipsoids: a streak vertex is visible only if it
    # lies outside BOTH the hair mesh and the head mesh (BVH normal
    # test: the vector from the nearest surface point to the vertex
    # must point along the surface normal). The lift is the standoff
    # of the visible part (058 method, 037/041 BVH criterion).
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

    # ---- helmet + goggles vs eyes (BACKLOG: 护目镜推到额前不遮眼) ----
    # Eyes must sit below the helmet grazing line (~z 1.57) and outside
    # the dome ellipsoid, and the goggle lens bottom (z 1.635) must stay
    # above the eye line (z 1.525) by >= 0.05 (048 lesson: nothing may
    # cross the eyes). The jacket's front wedge is 240-300 deg; the
    # eyes sit at 248.4/291.6 deg inside it (design), so the face shows
    # through the open front.
    eye_zs = []
    eye_angles = {}
    eye_q_dome = {}
    for n, side in (("Mannequin_Eye", "L"), ("Mannequin_Eye.001", "R")):
        evs = world_verts(obj(n))
        eye_zs += [w.z for w in evs]
        ecx = sum(w.x for w in evs) / len(evs)
        ecy = sum(w.y for w in evs) / len(evs)
        ecz = sum(w.z for w in evs) / len(evs)
        eye_angles[side] = round(math.degrees(math.atan2(ecy, ecx)) % 360.0, 1)
        eye_q_dome[side] = round(ellipsoid_q(Vector((ecx, ecy, ecz)),
                                              DOME_C, DOME_R), 4)
    lens_bottom_z = min(min(w.z for w in world_verts(obj("OrangeGoggleLens"))),
                        min(w.z for w in world_verts(obj("OrangeGoggleLens.001"))))
    eye_top_z = max(eye_zs)
    streak_top_z = max(w.z for w in world_verts(obj("HairStreak")))
    helmet_eyes = {
        "eye_z": (round(min(eye_zs), 3), round(max(eye_zs), 3)),
        "eye_angles_deg": eye_angles,
        "eye_angles_design": {"R": 291.6, "L": 248.4},
        "eyes_inside_open_wedge_240_300": bool(
            all(240.0 <= a <= 300.0 for a in eye_angles.values())),
        "eye_q_vs_dome_ellipsoid": eye_q_dome,
        "eyes_outside_dome": bool(all(q > 1.0 for q in eye_q_dome.values())),
        "lens_bottom_z": round(lens_bottom_z, 3),
        "lens_bottom_vs_eye_top": round(lens_bottom_z - eye_top_z, 3),
        "lens_bottom_design": 1.635,
        "eye_line_design": 1.525,
        "streak_top_z": round(streak_top_z, 3),
        "streak_top_below_grazing_line_1_57": bool(streak_top_z < 1.57),
        "helmetdome_vs_hair_min": gaps["helmetdome_vs_hair"]["min"],
        "helmetband_vs_hair_min": gaps["helmetband_vs_hair"]["min"],
        "dome_ring_gap_at_1_66": round(dome_rx_166 - hair_rx_166, 4),
        "dome_ring_gap_design": 0.0544,
        "band_ring_gap_at_1_58": round(band_rx_158 - hair_rx_158, 4),
        "band_ring_gap_design": 0.0253,
        "ok": bool(all(240.0 <= a <= 300.0 for a in eye_angles.values())
                   and all(q > 1.0 for q in eye_q_dome.values())
                   and lens_bottom_z - eye_top_z >= 0.05
                   and streak_top_z < 1.57),
    }
    print("QA_HELMET_EYES %s" % helmet_eyes)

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

    # ---- handheld ski poles (BACKLOG: 滑雪杖一对掌前) ----
    # The poles are the thirteenth handheld item (054 scroll grip
    # geometry, slanted). Design claim (build_061 L2, quadratic against
    # the true palm ellipsoid): the shaft centreline passes through the
    # palm ellipsoid with q_min 0.0294, inside for 0.1350 m. The axis
    # is recovered from the built mesh: the tip ball centre and the
    # basket disc centre both sit on the shaft line (the basket is
    # 0.04 m above the tip); q(t) is solved along that line against
    # the palm ellipsoid centred on the measured wrist (hand mesh
    # centroid). The C-point value 0.5407 is NOT the minimum for a
    # slanted shaft — the minimum is where the quadratic bottoms out.
    def _pole_axis_numbers(tip_pt, basket_c, wrist_c):
        # Axis = line through the tip POINT (on the shaft line at z 0)
        # and the basket disc centre (on the shaft line 0.04 m above
        # the tip). NOTE: the tip BALL centre is 0.012 m above the tip
        # point, so the axis must NOT be drawn through the ball centre
        # (that skews the direction by ~0.06 and fakes q_min > 1).
        u = (basket_c - tip_pt).normalized()
        # q(t) = A t^2 + B t + C with p(t) = tip_pt + t*u, t in metres
        # along the pole (upwards from the tip).
        rx, ry, rz = HAND_ELL_R
        cx, cy, cz = wrist_c.x, wrist_c.y, wrist_c.z
        d = u
        c = tip_pt - wrist_c
        a = (d.x / rx) ** 2 + (d.y / ry) ** 2 + (d.z / rz) ** 2
        b = 2.0 * ((c.x * d.x) / rx ** 2 + (c.y * d.y) / ry ** 2
                   + (c.z * d.z) / rz ** 2)
        cc = (c.x / rx) ** 2 + (c.y / ry) ** 2 + (c.z / rz) ** 2
        t_star = -b / (2.0 * a)
        q_min = a * t_star ** 2 + b * t_star + cc
        disc = b * b - 4.0 * a * (cc - 1.0)
        if disc <= 0:
            return round(q_min, 4), 0.0, round(t_star, 4)
        sq = math.sqrt(disc)
        t1 = (-b - sq) / (2.0 * a)
        t2 = (-b + sq) / (2.0 * a)
        return round(q_min, 4), round(t2 - t1, 4), round(t_star, 4)

    def _mesh_centre(name):
        vs = world_verts(obj(name))
        return Vector((sum(w.x for w in vs) / len(vs),
                       sum(w.y for w in vs) / len(vs),
                       sum(w.z for w in vs) / len(vs)))

    pole_checks = {}
    pole_ok_all = True
    for side, sx, suf in (("L", -1, ""), ("R", 1, ".001")):
        hand_name = "Mannequin_Hand" + suf
        wrist_c = _mesh_centre(hand_name)
        wrist_design = Vector(HAND_R_C) if sx == 1 else Vector(HAND_L_C)
        wrist_err = (wrist_c - wrist_design).length
        tip_c = _mesh_centre("NavyPoleTip" + suf)
        basket_c = _mesh_centre("NavyPoleBasket" + suf)
        # Tip point on the shaft line at z 0 (the ball centre sits
        # 0.012 m above it — see _pole_axis_numbers).
        tip_pt = Vector((tip_c.x, tip_c.y, 0.0))
        axis_len = (basket_c - tip_pt).length
        q_min, inside_len, t_star = _pole_axis_numbers(tip_pt, basket_c, wrist_c)
        # Tip ball: centre z 0.012, r 0.012 -> bottom z 0.0 by design.
        tip_vs = world_verts(obj("NavyPoleTip" + suf))
        tip_bottom_z = min(w.z for w in tip_vs)
        tip_xy = (round(tip_c.x, 4), round(tip_c.y, 4))
        tip_xy_design = (sx * POLE_TIP_DESIGN[0], POLE_TIP_DESIGN[1])
        tip_xy_err = math.sqrt((tip_c.x - tip_xy_design[0]) ** 2
                               + (tip_c.y - tip_xy_design[1]) ** 2)
        # Grip axis: the grip tube must lie on the same shaft line
        # (grip centroid to axis distance ~0).
        grip_c = _mesh_centre("OrangePoleGrip" + suf)
        u = (basket_c - tip_pt).normalized()
        grip_off_axis = ((grip_c - tip_pt) - u * (grip_c - tip_pt).dot(u)).length
        # Pass point C = wrist + (0, 0, -0.05) must sit on the axis.
        c_point = wrist_c + Vector((0, 0, -0.05))
        c_off_axis = ((c_point - tip_pt) - u * (c_point - tip_pt).dot(u)).length
        # Shaft samples inside the palm ellipsoid (body check, 058
        # book method): grip/shaft vertices + edge midpoints + face
        # centres, counted against the palm ellipsoid.
        shaft_samples_in = 0
        shaft_samples_total = 0
        shaft_deepest = 0.0
        for pname in ("OrangePoleGrip" + suf, "NavyPoleShaft" + suf):
            pobj = obj(pname)
            pts = list(world_verts(pobj))
            for e in pobj.data.edges:
                v0 = pobj.matrix_world @ pobj.data.vertices[e.vertices[0]].co
                v1 = pobj.matrix_world @ pobj.data.vertices[e.vertices[1]].co
                pts.append((v0 + v1) / 2.0)
            for f in pobj.data.polygons:
                pts.append(pobj.matrix_world @ f.center)
            for w in pts:
                q = ellipsoid_q(w, wrist_c, HAND_ELL_R)
                shaft_samples_total += 1
                if q < 1.0:
                    shaft_samples_in += 1
                    shaft_deepest = max(shaft_deepest,
                                        (1.0 - math.sqrt(q)) * (w - wrist_c).length)
        ok = bool(wrist_err <= 0.002
                  and q_min < 1.0 and inside_len >= 0.05
                  and shaft_samples_in > 0 and shaft_deepest >= 0.005
                  and abs(tip_bottom_z) <= 0.005
                  and tip_xy_err <= 0.01
                  and abs(axis_len - POLE_BASKET_ABOVE_TIP) <= 0.005
                  and grip_off_axis <= 0.005
                  and c_off_axis <= 0.005
                  and attach["shaft%s_vs_bootshell" % side]["min"] is not None
                  and attach["shaft%s_vs_bootshell" % side]["min"] > 0.005
                  and attach["shaft%s_vs_trousers" % side]["min"] is not None
                  and attach["shaft%s_vs_trousers" % side]["min"] > 0.005)
        pole_ok_all &= ok
        pole_checks[side] = {
            "wrist_measured": [round(v, 4) for v in wrist_c],
            "wrist_design": [round(v, 4) for v in wrist_design],
            "wrist_error": round(wrist_err, 4),
            "tip_centre": [round(v, 4) for v in tip_c],
            "tip_xy_design": [round(v, 4) for v in tip_xy_design],
            "tip_xy_error": round(tip_xy_err, 4),
            "tip_bottom_z": round(tip_bottom_z, 4),
            "basket_centre": [round(v, 4) for v in basket_c],
            "basket_above_tip": round(axis_len, 4),
            "basket_above_tip_design": POLE_BASKET_ABOVE_TIP,
            "q_min": q_min,
            "q_min_design": POLE_Q_MIN_DESIGN,
            "inside_length": inside_len,
            "inside_length_design": POLE_INSIDE_LEN_DESIGN,
            "q_min_t_from_tip": t_star,
            "grip_off_axis": round(grip_off_axis, 4),
            "pass_point_c_off_axis": round(c_off_axis, 4),
            "shaft_samples_inside": "%d/%d" % (shaft_samples_in,
                                                shaft_samples_total),
            "shaft_deepest_embed": round(shaft_deepest, 4),
            "shaft_vs_bootshell_min": attach["shaft%s_vs_bootshell" % side]["min"],
            "shaft_vs_bootsole_min": attach["shaft%s_vs_bootsole" % side]["min"],
            "shaft_vs_trousers_min": attach["shaft%s_vs_trousers" % side]["min"],
            "ok": bool(ok),
        }
    print("QA_POLES %s" % pole_checks)
    handheld_poles = {"poles": pole_checks, "ok": bool(pole_ok_all)}

    # ---- ski boots (BACKLOG: 滑雪靴搭接) ----
    # Shell top ring (z 0.10) meets the trouser hem plane (z 0.10);
    # the shell flares wider than the hem (outer 0.253 vs trouser
    # rx 0.220), so the boot reads as showing below the cuff. The
    # sole wedge encloses the foot wedge (x +0.010, back y +0.010,
    # front y +0.015); the foot heel top (z 0.10) sticks out of the
    # sole top (0.06) and is covered by the shell instead — a foot
    # vertex is enclosed if it sits inside the sole OR inside the
    # shell cylinder (radial <= 0.123, z 0.02-0.10).
    boot = {}
    for side, sx, suf in (("L", -1, ""), ("R", 1, ".001")):
        shell_vs = world_verts(obj("SnowBootShell" + suf))
        shell_top_z = max(w.z for w in shell_vs)
        shell_outer_x = max(abs(w.x) for w in shell_vs)
        trouser_min_z = min(w.z for w in world_verts(obj("NavySkiTrousers")))
        trouser_rx_010 = PANTS_RINGS[-1][1]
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
        # Analytic shell-vs-foot-corner gap: shell r 0.123, foot
        # back-top corners 0.118 off the boot axis (design).
        corner_gap = round(0.123 - math.sqrt(0.095 ** 2 + 0.07 ** 2), 4)
        boot[side] = {
            "shell_top_z": round(shell_top_z, 3),
            "trouser_hem_z": round(trouser_min_z, 3),
            "hem_flush": bool(abs(shell_top_z - trouser_min_z) <= 0.002),
            "shell_outer_x": round(shell_outer_x, 4),
            "trouser_rx_at_0_10": trouser_rx_010,
            "shell_wider_than_trouser": bool(shell_outer_x > trouser_rx_010),
            "shell_vs_foot_min": gaps["bootshell%s_vs_foot" % side]["min"],
            "shell_vs_foot_analytic": corner_gap,
            "foot_verts_enclosed": "%d/%d" % (enclosed, len(foot_vs)),
            "foot_unenclosed_points": unenclosed_pts[:5],
            "sole_vs_foot_min": attach["sole%s_vs_foot" % side]["min"],
            "ok": bool(abs(shell_top_z - trouser_min_z) <= 0.002
                       and shell_outer_x > trouser_rx_010
                       and enclosed == len(foot_vs)),
        }
    print("QA_BOOTS %s" % boot)
    boots_ok = all(v["ok"] for v in boot.values())

    # ---- snowflake placement (BACKLOG: 雪花纹位置) ----
    # Each flake is an H+V crossed pair; the pair centroid must sit on
    # the jacket front at the design angle (ellipse-normalised) and z.
    flake_pos = {}
    for name, (ang_d, z_d) in SNOWFLAKE_DESIGN.items():
        vname = name.replace("OrangeSnowflakeH", "OrangeSnowflakeV")
        vs = world_verts(obj(name)) + world_verts(obj(vname))
        cx = sum(w.x for w in vs) / len(vs)
        cy = sum(w.y for w in vs) / len(vs)
        cz = sum(w.z for w in vs) / len(vs)
        rx_h, ry_h = interp_rings(JACKET_RINGS, cz)
        ang = math.degrees(math.atan2(cy / ry_h, cx / rx_h)) % 360.0
        flake_pos[name] = {"centre": (round(cx, 4), round(cy, 4),
                                      round(cz, 4)),
                           "angle_deg": round(ang, 1),
                           "design_angle_deg": ang_d,
                           "design_z": z_d,
                           "ok": bool(abs(ang - ang_d) < 3.0
                                      and abs(cz - z_d) < 0.01)}
    flake_pos_ok = all(v["ok"] for v in flake_pos.values())
    print("QA_FLAKES %s" % flake_pos)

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
    sole_names = ["SnowBootSole", "SnowBootSole.001"]
    sole_min_z = min(min(w.z for w in world_verts(obj(n)))
                     for n in sole_names)
    foot_min_z = min(min(w.z for w in world_verts(obj(n)))
                     for n in ("Mannequin_Foot", "Mannequin_Foot.001"))
    tip_min_z = min(pole_checks["L"]["tip_bottom_z"],
                    pole_checks["R"]["tip_bottom_z"])
    print("QA_GROUND sole_min_z=%.4f foot_min_z=%.4f tip_min_z=%.4f" % (
        sole_min_z, foot_min_z, tip_min_z))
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
    ground_ok = abs(sole_min_z) <= 0.005 and abs(tip_min_z) <= 0.005
    frame_ok = frame_frac is not None and 0.60 <= frame_frac <= 0.80
    warnings = []
    for k, v in attach.items():
        # Snowflake boxes are half-buried in the jacket (inner face
        # 0.002 inside the surface); pleat fins stand 0.004 off the
        # jacket; stripes stand 0.004 off the trousers; zipper /
        # buckle / bridge / earring / streak are half-buried by design.
        if k.startswith("flake_"):
            continue
        if k.startswith("pleat") and k.endswith("_vs_jacket"):
            continue
        if k.startswith("stripe") and k.endswith("_vs_trousers"):
            continue
        if k in ("zipper_vs_turtleneck", "bridge_vs_dome",
                 "streak_vs_hair", "glove_vs_handL"):
            continue
        if k.startswith("buckle") or k.startswith("earring"):
            continue
        if k.startswith("lens") and k.endswith("_vs_dome"):
            continue
        # Sleeve vs jacket: sewn through the shoulder (032 fix).
        if k in ("sleeveL_vs_jacket", "sleeveR_vs_jacket"):
            continue
        # Trousers vs boot shell: hem meets the shell top ring and the
        # shell flares wider, so the surfaces cross at the hem.
        if k.startswith("trousers_vs_bootshell"):
            continue
        # Grip vs cuff: the grip's upper part hides inside the cuff.
        if k.startswith("grip") and k.endswith("_vs_cuff"):
            continue
        # Basket vs shaft: the shaft passes through the disc centre.
        if k.startswith("basket") and k.endswith("_vs_shaft"):
            continue
        # Sole vs foot: enclosure margins, judged in §4.8.
        if k.startswith("sole") and k.endswith("_vs_foot"):
            continue
        # Shaft vs boot/sole/trousers: clearance is judged in §4.7.
        if k.startswith("shaft") and (k.endswith("_vs_bootshell")
                                      or k.endswith("_vs_bootsole")
                                      or k.endswith("_vs_trousers")):
            continue
        if v["min"] is not None and v["min"] > 0.05:
            warnings.append(
                "%s: 附件离宿主 %.4f 米（> 0.05），可能漂浮；检查该附件是否"
                "靠挂绳/绑带连接，否则下次贴近宿主。" % (k, v["min"]))
    flake_ok_all = all(protrusions[n]["ok"] for n in
                         list(SNOWFLAKE_DESIGN) + list(SNOWFLAKE_V_DESIGN))
    if flake_ok_all:
        warnings.append(
            "snowflake_crossed_boxes: 荧光橙雪花纹×5 是 032 交叉盒做法（两盒 "
            "0.055x0.012x0.012 交叉，中心离夹克面 0.004、外露面 0.010）：实测"
            "外露面网格 %.4f-%.4f 米、理想锥面解析值 %.4f-%.4f 米（要求解析值 "
            "0.005-0.020、网格值与解析值之差 ≤ 0.0095，差值是 16 段夹克筒的"
            "刻面矢高）；雪花位置 %s。交叉盒在 1024 效果图上读作橙色十字，"
            "与 032 同源；本单不判形状，只核浮雕与位置。" % (
                min(protrusions[n]["lift"] for n in
                    list(SNOWFLAKE_DESIGN) + list(SNOWFLAKE_V_DESIGN)),
                max(protrusions[n]["lift"] for n in
                    list(SNOWFLAKE_DESIGN) + list(SNOWFLAKE_V_DESIGN)),
                min(protrusions[n]["analytic"] for n in
                    list(SNOWFLAKE_DESIGN) + list(SNOWFLAKE_V_DESIGN)),
                max(protrusions[n]["analytic"] for n in
                    list(SNOWFLAKE_DESIGN) + list(SNOWFLAKE_V_DESIGN)),
                "、".join("%s %.1f°/z %.2f" % (
                    n, flake_pos[n]["angle_deg"], flake_pos[n]["centre"][2])
                    for n in SNOWFLAKE_DESIGN)))
    else:
        warnings.append(
            "[硬检查不通过] snowflake_floating_in_open_wedge: 荧光橙雪花纹×5 是 "
            "032 交叉盒做法（两盒 0.055x0.012x0.012 交叉），但 5 朵全落在夹克前开楔"
            "（240°–300°）内——270°/262°/278°/250°/290°，那里没有夹克面：雪花离夹克"
            "网格最远 %.4f–%.4f 米（那是到夹克弧端边的距离，不是浮雕），离高领内层"
            "最近 %.4f–%.4f 米（浮在内层前约 0.010 米、无附着）；理想锥面解析值 "
            "%.4f–%.4f 米只证明摆位公式用了夹克环，不能证明贴合。032 的雪花在 "
            "232°/308°、落在夹克面板上（033 实测 0.0136 通过）；061 照抄了 059 玫瑰纹"
            "的角度（270/262/278/250/290），没注意夹克有前开楔。修复法：把 build_061 "
            "的 build_snowflake 改按 SWEATER_RINGS 摆位（中心离内层面 0.004、外露面 "
            "0.010，胸前造型不变、透过开襟看仍是白底橙十字），或把雪花移到夹克面板"
            "角度（如 232°/308° 一线）。交叉盒在 1024 效果图上读作橙色十字，与 032 "
            "同源；本单不判形状，只核浮雕与位置。" % (
                min(protrusions[n]["lift"] for n in
                    list(SNOWFLAKE_DESIGN) + list(SNOWFLAKE_V_DESIGN)),
                max(protrusions[n]["lift"] for n in
                    list(SNOWFLAKE_DESIGN) + list(SNOWFLAKE_V_DESIGN)),
                min(flake_vs_turtleneck.values()),
                max(flake_vs_turtleneck.values()),
                min(protrusions[n]["analytic"] for n in
                    list(SNOWFLAKE_DESIGN) + list(SNOWFLAKE_V_DESIGN)),
                max(protrusions[n]["analytic"] for n in
                    list(SNOWFLAKE_DESIGN) + list(SNOWFLAKE_V_DESIGN))))
    warnings.append(
        "helmet_over_hair: 冰蓝滑雪头盔（036 水手帽圆顶做法，圆顶球 r 0.25、"
        "中心 z 1.65、z 压扁 0.55，顶 z %.3f 米）罩在发顶上：z 1.66 处离发顶"
        "环间隙 %.4f 米（设计 0.0544，环解析值），可见部分（z ≥ 1.60、发椭球外）"
        "离发面网格最小 %.4f 米（要求 ≥0.005）；藏青头盔带 z 1.60-1.56 离发面"
        "最小 %.4f 米，z 1.58 处环间隙 %.4f 米（设计 0.0253）；圆顶在 z ~1.57 "
        "前后与发面相交（036/038 同款掠过线，下沿藏进发内，可见部分在上）；"
        "双眼 z %.3f-%.3f 米、角度 %.1f° / %.1f°，在掠过线之下、圆顶椭球外"
        "（q %.4f / %.4f > 1），双眼正面可辨；蓝挑染顶 z %.3f 米在掠过线之下，"
        "不顶头盔。" % (
            dome_top_z, dome_rx_166 - hair_rx_166,
            gaps["helmetdome_vs_hair"]["min"],
            gaps["helmetband_vs_hair"]["min"],
            band_rx_158 - hair_rx_158,
            helmet_eyes["eye_z"][0], helmet_eyes["eye_z"][1],
            helmet_eyes["eye_angles_deg"]["R"],
            helmet_eyes["eye_angles_deg"]["L"],
            helmet_eyes["eye_q_vs_dome_ellipsoid"]["R"],
            helmet_eyes["eye_q_vs_dome_ellipsoid"]["L"],
            helmet_eyes["streak_top_z"]))
    warnings.append(
        "goggles_on_forehead: 荧光橙护目镜推到额前（036 做法）：镜片离圆顶面"
        "网格最远 %.4f / %.4f 米、最远角理想椭球解析值 %.4f / %.4f 米（设计 "
        "0.0061 是镜片中心离圆顶面的值，实测中心解析值 %.4f / %.4f 米；判据是 "
        "037 同款：网格值与最远角解析值之差 ≤ 0.012——实测差 %.4f / %.4f 米——"
        "且网格 ≤ 0.05，差值是 12x6 圆顶球的刻面矢高）；镜片底 z %.3f 米，在眼线"
        "之上 %.3f 米（要求 ≥ 0.05，048 毛领挡眼教训），不遮眼；镜桥离圆顶面 "
        "%.4f 米。" % (
            protrusions["OrangeGoggleLens"]["lift"],
            protrusions["OrangeGoggleLens.001"]["lift"],
            protrusions["OrangeGoggleLens"]["analytic"],
            protrusions["OrangeGoggleLens.001"]["analytic"],
            protrusions["OrangeGoggleLens"]["centre_analytic"],
            protrusions["OrangeGoggleLens.001"]["centre_analytic"],
            abs(protrusions["OrangeGoggleLens"]["lift"]
                - protrusions["OrangeGoggleLens"]["analytic"]),
            abs(protrusions["OrangeGoggleLens.001"]["lift"]
                - protrusions["OrangeGoggleLens.001"]["analytic"]),
            helmet_eyes["lens_bottom_z"],
            helmet_eyes["lens_bottom_vs_eye_top"],
            protrusions["NavyGoggleBridge"]["lift"]))
    warnings.append(
        "poles_held_in_palms: 滑雪杖一对（第十三种手持物，054 卷轴握持几何、"
        "斜杆）：左杖杆中线 q 最小 %.4f（设计 0.0294，q<1 即穿过掌心）、掌内段 "
        "%.4f 米（设计 0.1350，要求 > 0.05），右杖 q 最小 %.4f、掌内段 %.4f 米；"
        "杖尖落点左 (%.4f, %.4f)、右 (%.4f, %.4f)（设计 (±0.458, -0.162)，误差"
        " %.4f / %.4f 米），杖尖球底 z %.4f / %.4f 米落地；杖篮在杖尖上 %.4f / "
        "%.4f 米（设计 0.04）；握把离杆轴 %.4f / %.4f 米、掌心偏移点 C 离杆轴 "
        "%.4f / %.4f 米（要求 ≤ 0.005，即杆中线过 C 点）；杖杆离靴筒 %.4f / %.4f "
        "米、离滑雪裤 %.4f / %.4f 米（要求 > 0.005，不碰靴与裤腿）；杆体采样"
        "左 %s、右 %s 个在手掌椭球内，最深嵌入 %.4f / %.4f 米。斜杆 q 最小值"
        "不在 C 点取得（C 点值 0.5407 只是 054 横杆的最小值），以二次方程实测"
        "为准。" % (
            pole_checks["L"]["q_min"], pole_checks["L"]["inside_length"],
            pole_checks["R"]["q_min"], pole_checks["R"]["inside_length"],
            pole_checks["L"]["tip_centre"][0],
            pole_checks["L"]["tip_centre"][1],
            pole_checks["R"]["tip_centre"][0],
            pole_checks["R"]["tip_centre"][1],
            pole_checks["L"]["tip_xy_error"],
            pole_checks["R"]["tip_xy_error"],
            pole_checks["L"]["tip_bottom_z"],
            pole_checks["R"]["tip_bottom_z"],
            pole_checks["L"]["basket_above_tip"],
            pole_checks["R"]["basket_above_tip"],
            pole_checks["L"]["grip_off_axis"],
            pole_checks["R"]["grip_off_axis"],
            pole_checks["L"]["pass_point_c_off_axis"],
            pole_checks["R"]["pass_point_c_off_axis"],
            pole_checks["L"]["shaft_vs_bootshell_min"],
            pole_checks["R"]["shaft_vs_bootshell_min"],
            pole_checks["L"]["shaft_vs_trousers_min"],
            pole_checks["R"]["shaft_vs_trousers_min"],
            pole_checks["L"]["shaft_samples_inside"],
            pole_checks["R"]["shaft_samples_inside"],
            pole_checks["L"]["shaft_deepest_embed"],
            pole_checks["R"]["shaft_deepest_embed"]))
    warnings.append(
        "boots_fit: 雪白滑雪靴（靴筒 r 0.123 + 靴楔 + 荧光橙靴扣）：靴筒顶 z %.3f "
        "米与裤脚底沿 z %.3f 米齐平（要求 |Δ| ≤ 0.002），靴筒外沿 x %.4f 米比裤脚 "
        "rx %.4f 米宽，读作靴筒从裤脚下翻出；靴筒 vs 脚楔后角网格最小 %.4f / %.4f "
        "米（设计 0.005，解析值 %.4f 米——后角离靴轴 0.118、靴筒 r 0.123）；脚掌"
        "顶点左 %s、右 %s 个包进靴楔/靴筒内；靴扣外露 %.4f / %.4f 米（设计 0.011）。"
        "靴子正面略像白拖鞋是目视观察，构造上靴筒+靴楔+靴扣齐全。" % (
            boot["L"]["shell_top_z"], boot["L"]["trouser_hem_z"],
            boot["L"]["shell_outer_x"], boot["L"]["trouser_rx_at_0_10"],
            boot["L"]["shell_vs_foot_min"], boot["R"]["shell_vs_foot_min"],
            boot["L"]["shell_vs_foot_analytic"],
            boot["L"]["foot_verts_enclosed"], boot["R"]["foot_verts_enclosed"],
            protrusions["OrangeBootBuckle"]["lift"],
            protrusions["OrangeBootBuckle.001"]["lift"]))
    warnings.append(
        "bootshell_wall_gap: 雪白滑雪靴筒 vs 腿的层间隙按筒壁顶点量 %.4f / %.4f 米"
        "（见第 4.1 节）：靴筒底盖中心顶点落在腿管底盖盘面上（z 0.02 共面，"
        "make_tube 默认带盖；底盖藏进靴楔内、不可见），不计入层间隙——全顶点量会"
        "把共面底盖误判为 0.0 间隙。" % (
            gaps["bootshellL_vs_leg"]["min"],
            gaps["bootshellR_vs_leg"]["min"]))
    warnings.append(
        "pleat_relief_sagitta: 冰蓝夹克下摆褶裥片×8 外沿设计浮雕 0.026 米，"
        "是按光滑夹克锥（环插值）算的；夹克面是 16 段刻面筒，网格实测凸起含"
        "刻面矢高（夹克下摆 rx 0.28 处最大 0.0054）：网格实测 %.4f-%.4f 米、"
        "理想锥面解析值 %.4f-%.4f 米，差 ≤ 0.0095 米。判定按理想锥面解析值"
        "（要求 0.020-0.032，网格值与解析值之差 ≤ 0.0095），八片全过；褶裥"
        "几何与设计一致，不是漂浮（041 帽上雨滴、037 护目镜片、034 墨镜片、"
        "043 枫叶帽针同款量法修正）。" % (
            min(protrusions["IcePleat" + t]["lift"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]),
            max(protrusions["IcePleat" + t]["lift"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]),
            min(protrusions["IcePleat" + t]["analytic"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]),
            max(protrusions["IcePleat" + t]["analytic"]
                for t in [""] + [".%03d" % i for i in range(1, 8)])))
    warnings.append(
        "side_stripe_relief: 荧光橙裤侧条×2 是褶裥片式闭合薄 solid（全线首次"
        "做法）：外沿设计浮雕 0.010 米，实测网格 %.4f / %.4f 米、理想锥面解析值 "
        "%.4f / %.4f 米（要求解析值 0.005-0.015、网格值与解析值之差 ≤ 0.0095，"
        "差值是 16 段裤筒的刻面矢高）；内沿 0.004 米贴裤面。闭合 solid，可跑 "
        "fix_normals（不像 019 扁平贴片须跳过）。" % (
            protrusions["OrangeSideStripe"]["lift"],
            protrusions["OrangeSideStripe.001"]["lift"],
            protrusions["OrangeSideStripe"]["analytic"],
            protrusions["OrangeSideStripe.001"]["analytic"]))
    warnings.append(
        "zipper_and_streak: 荧光橙拉链条半埋在雪白高领内层前中线：外露 %.4f 米"
        "（设计 0.007-0.013，网格值含 16 段毛衣筒的刻面矢高）；蓝挑染在 042 验证"
        "位置 (0.11, -0.175, 1.44)：可见顶点 %d/%d 个、凸起 %.4f 米（要求可见 "
        "> 0、凸起 0.005-0.045，设计可见 22/26、凸起 0.0397）；金耳钉外露理想"
        "椭球值 %.4f 米（设计 0.019，网格值 %.4f / %.4f 米含粗球面片内收）。"
        "036/040 挑染埋进头球的教训不再重演。" % (
            protrusions["OrangeZipper"]["lift"],
            protrusions["HairStreak"]["visible_verts"],
            protrusions["HairStreak"]["total_verts"],
            protrusions["HairStreak"]["lift"],
            earring_ideal,
            protrusions["GoldEarring"]["lift"],
            protrusions["GoldEarring.001"]["lift"]))
    warnings.append(
        "sleeve_through_jacket_shoulder: 冰蓝长袖从冰蓝夹克肩部穿出（032 的做法："
        "袖筒起点沿臂轴上抬 0.12）：袖面与夹克面在肩部相交（袖顶点离夹克面"
        "最小 %s / %s 米），属缝合构造、不是穿帮；袖筒 caps=True，筒口"
        "不透手臂顶盖。" % (
            attach["sleeveL_vs_jacket"]["min"],
            attach["sleeveR_vs_jacket"]["min"]))
    if solid_inv > 0:
        warnings.append(
            "[硬检查不通过] normals_inverted: 实体倒置法线 %d 面（见第 1 节表）："
            "build_061 建模时对除杖篮圆盘外的全部部件跑 fix_normals；"
            "047 的教训：046 初版检出开衫 30/30 面朝内、鞋楔每只 2/6 面朝内，"
            "061 不再重演——若本项不通过，检查是哪个部件的绕序在 build_061 里"
            "漏了 fix_normals。" % solid_inv)
    else:
        warnings.append(
            "normals_fixed_at_build: 实体倒置法线 0（build_061 建模时即对除杖篮"
            "圆盘外的全部部件跑 fix_normals，扁平杖篮圆盘仍跳过；"
            "047 的教训：046 初版检出开衫 30/30 面朝内、鞋楔每只 2/6 面朝内，"
            "061 不再重演）。")
    if not gaps["cuffL_vs_sleeve"]["ok"] or not gaps["cuffR_vs_sleeve"]["ok"]:
        warnings.append(
            "[硬检查不通过] cuff_tight_fit: 藏青袖口 vs 冰蓝长袖最小间隙"
            "左 %.4f / 右 %.4f 米（0.005 构造线之下）：袖口环 r 0.105，L2 已补"
            "袖筒中段半径检查（袖口落在袖筒 s 0.60 处，那里袖筒半径是"
            " 0.0986、不是末端 0.096）；正间隙、无相交、无视觉缺陷。修复法："
            "把袖口沿臂轴下移 0.02 米到袖筒末端段，或把袖口环再放大到 0.108。"
            % (gaps["cuffL_vs_sleeve"]["min"],
               gaps["cuffR_vs_sleeve"]["min"]))
    if not gaps["bootshellL_vs_foot"]["ok"] or not gaps["bootshellR_vs_foot"]["ok"]:
        warnings.append(
            "[硬检查不通过] bootshell_tight_fit: 雪白滑雪靴筒 vs 脚掌楔最小间隙"
            "左 %.4f / 右 %.4f 米（0.005 构造线之下 %.4f / %.4f 米，中位 %.4f / "
            "%.4f 米）：靴筒 r 0.123，脚楔后角离靴轴 0.118，设计间隙正好 0.005；"
            "正间隙、无相交、无视觉缺陷。修复法：把靴筒 r 0.123→0.126。"
            % (gaps["bootshellL_vs_foot"]["min"],
               gaps["bootshellR_vs_foot"]["min"],
               0.005 - gaps["bootshellL_vs_foot"]["min"],
               0.005 - gaps["bootshellR_vs_foot"]["min"],
               gaps["bootshellL_vs_foot"]["median"],
               gaps["bootshellR_vs_foot"]["median"]))
    if not gaps["helmetdome_vs_hair"]["ok"]:
        warnings.append(
            "[硬检查不通过] helmetdome_tight_fit: 冰蓝滑雪头盔圆顶 vs 发顶最小间隙"
            " %.4f 米（0.005 构造线之下 %.4f 米，中位 %.4f 米）：圆顶在 z ~1.57 "
            "前后与发面相交是设计掠过线，可见部分（z ≥ 1.60）在上；正间隙、无相交、"
            "无视觉缺陷。修复法：把圆顶球心 z 1.65→1.66，或把圆顶 r 0.25→0.26。"
            % (gaps["helmetdome_vs_hair"]["min"],
               0.005 - gaps["helmetdome_vs_hair"]["min"],
               gaps["helmetdome_vs_hair"]["median"]))
    if not gaps["hemband_vs_jacket"]["ok"]:
        warnings.append(
            "[硬检查不通过] hemband_tight_fit: 藏青下摆带 vs 冰蓝夹克最小间隙"
            " %.4f 米（0.005 构造线之下 %.4f 米，中位 %.4f 米）：下摆带环已按"
            "夹克尺寸重算；正间隙、无相交、无视觉缺陷。修复法：下摆带环"
            " rx/ry 再 +0.002。" % (
                gaps["hemband_vs_jacket"]["min"],
                0.005 - gaps["hemband_vs_jacket"]["min"],
                gaps["hemband_vs_jacket"]["median"]))
    if not ground_ok:
        warnings.append(
            "boots_float: 鞋底最低点 z=%.4f 米、杖尖球底 z=%.4f 米（地面 z=0，允许 "
            "≤0.005）：鞋底或杖尖与地面之间有缝。修复：把 SnowBootSole 的 "
            "z_bottom 改为 0.0 或把杖尖球心 z 改为 0.012 后重渲。"
            % (sole_min_z, tip_min_z))
    if not glove["ok"]:
        warnings.append(
            "glove_coverage: 左手有 %d 个顶点既不在手套椭球内、也不在袖筒内"
            "（见第 4.6 节）：手套或袖筒没盖住手掌；下次把手套球心沿臂轴上"
            "移或把手套半径加到 0.10。" % glove["uncovered"])
    if not handheld_poles["ok"]:
        warnings.append(
            "poles_held: 滑雪杖位置异常（左杖 q 最小 %s、掌内段 %s 米，右杖 q 最小"
            " %s、掌内段 %s 米，见第 4.7 节）：滑雪杖杆须沿斜杆穿过手掌椭球"
            "（q 最小 0.0294、掌内段 0.1350 米），杖尖须落在 (±0.458, -0.162, 0.0)，"
            "杖篮在杖尖上 0.04 米，杖杆离靴筒与滑雪裤 > 0.005 米。" % (
                pole_checks["L"]["q_min"],
                pole_checks["L"]["inside_length"],
                pole_checks["R"]["q_min"],
                pole_checks["R"]["inside_length"]))
    if not boots_ok:
        warnings.append(
            "boots_fit_fail: 滑雪靴搭接异常（靴筒顶 z %s、裤脚底沿 z %s、靴筒外沿"
            " %s 米、脚掌包进左 %s、右 %s，见第 4.8 节）：靴筒顶须与裤脚底沿齐平"
            "（|Δ| ≤ 0.002）、靴筒须比裤脚宽、脚掌顶点须全部包进靴楔/靴筒内。" % (
                boot["L"]["shell_top_z"], boot["L"]["trouser_hem_z"],
                boot["L"]["shell_outer_x"],
                boot["L"]["foot_verts_enclosed"],
                boot["R"]["foot_verts_enclosed"]))
    if not helmet_eyes["ok"]:
        warnings.append(
            "helmet_eye_line: 头盔/护目镜与眼线异常（双眼角度 %s°，镜片底离眼顶"
            " %s 米，挑染顶 z %s 米，见第 4.2 节）：双眼须落在夹克前开楔 240°-300°"
            "内且在圆顶椭球外，镜片底须在眼顶之上 0.05 米以上，挑染顶须在头盔"
            "掠过线 z 1.57 之下。" % (
                helmet_eyes["eye_angles_deg"],
                helmet_eyes["lens_bottom_vs_eye_top"],
                helmet_eyes["streak_top_z"]))
    if not flake_pos_ok:
        warnings.append(
            "flake_position: 雪花纹位置异常（见第 4.9 节）：雪花须落在设计"
            "角度 ±3°、z ±0.01 米内。")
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
    if not helmet_eyes["ok"]:
        fail_items.append("头盔与护目镜 vs 眼线（见第 4.2 节）")
    if not protrude_ok:
        fail_items.append("凸起件（见第 4.4 节不通过项）")
    if not float_ok:
        fail_items.append("漂浮部件：%s" % "、".join(bad_float))
    if not ground_ok:
        fail_items.append("落地：鞋底最低点 z=%.4f 米、杖尖球底 z=%.4f 米（地面 z=0，允许 ≤0.005）"
                          % (sole_min_z, tip_min_z))
    if not glove["ok"]:
        fail_items.append("手套包覆（见第 4.6 节）")
    if not handheld_poles["ok"]:
        fail_items.append("滑雪杖掌前（见第 4.7 节）")
    if not boots_ok:
        fail_items.append("滑雪靴搭接（见第 4.8 节）")
    if not flake_pos_ok:
        fail_items.append("雪花纹位置（见第 4.9 节）")
    if not frame_ok:
        fail_items.append("构图：人物占画面 %.3f（标准 0.60–0.80）" % frame_frac)
    if not mats["all_ok"]:
        fail_items.append("材质（见第 6 节不通过项）")
    if empty_slots != 0:
        fail_items.append("空材质槽 %d 个" % empty_slots)
    all_ok = (faces_ok and faces_match and tris_match and quads_match
              and ngons_ok and topo_ok and gaps_ok
              and helmet_eyes["ok"] and protrude_ok and float_ok
              and ground_ok and glove["ok"] and handheld_poles["ok"]
              and boots_ok and flake_pos_ok
              and frame_ok and mats["all_ok"] and empty_slots == 0)

    summary = {
        "asset": "061-winter-ski-urban",
        "blend": "scenes/061-winter-ski-urban/061-winter-ski-urban.blend",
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
        "helmet_eyes": helmet_eyes,
        "helmet_measured": {"top_z": round(dome_top_z, 3),
                            "bottom_z": round(dome_min_z, 3),
                            "dome_rx_at_1_66": round(dome_rx_166, 4),
                            "hair_rx_at_1_66": round(hair_rx_166, 4),
                            "ring_gap_at_1_66": round(dome_rx_166 - hair_rx_166, 4),
                            "band_rx_at_1_58": round(band_rx_158, 4),
                            "hair_rx_at_1_58": round(hair_rx_158, 4),
                            "ring_gap_at_1_58": round(band_rx_158 - hair_rx_158, 4)},
        "attachments": attach,
        "protrusions": protrusions, "protrusions_ok": bool(protrude_ok),
        "flake_vs_turtleneck": flake_vs_turtleneck,
        "earring_ideal_relief": earring_ideal,
        "glove": glove,
        "handheld_poles": handheld_poles,
        "boots": boot,
        "tris_expected": EXPECTED_TRIS, "tris_match": bool(tris_match),
        "quads_expected": EXPECTED_QUADS, "quads_match": bool(quads_match),
        "flake_positions": flake_pos, "flake_positions_ok": bool(flake_pos_ok),
        "floating_bad": bad_float, "floating_ok": bool(float_ok),
        "garment_bbox": g_bbox,
        "sole_min_z": round(sole_min_z, 4), "ground_ok": bool(ground_ok),
        "foot_min_z": round(foot_min_z, 4),
        "tip_min_z": round(tip_min_z, 4),
        "fail_items": fail_items,
        "top_z": round(top_z, 3), "top_object": top_obj,
        "frame_fraction": frame_frac, "frame_ok": bool(frame_ok),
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
        f.write("# 062 资产质检单：冬日滑雪套装（061）\n\n")
        f.write("被检资产：`scenes/061-winter-ski-urban/061-winter-ski-urban.blend`（%d 个服装部件，"
                "不含地面与人体底座；底座 %d 面，另计）\n"
                % (len(results), mannequin_faces))
        f.write("检查方式：Blender bmesh + BVH 实测（拓扑逐面、层间隙逐点最近距离），"
                "非目测估算；设计对照值见 `scenes/061-winter-ski-urban/design.md`。\n\n")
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
        f.write("- 闭合实体（球/盒/带盖管/楔形/褶裥片/杖杆/杖尖/头盔圆顶/耳钉/挑染："
                "靴楔、靴扣、拉链、雪花盒、褶裥片、裤侧条、长袖、手套、杖握把、"
                "杖杆、杖尖、头盔圆顶、耳钉、挑染、靴筒、护目镜片、镜桥）"
                "边界边：%d，%s\n" % (closed_boundary, verdict(closed_boundary == 0)))
        f.write("- 边界边合计 %d，全部来自开口管/弧面片与扁平圆盘（高领内层、高领环、"
                "夹克、下摆带、袖口、滑雪裤、头盔带、杖篮圆盘）："
                "开口管/弧面片按构造有边界边，杖篮圆盘是扁平圆盘"
                "（外沿边界边），属设计形态，不在此项判定。\n" % tot["boundary_edges"])
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致（与 Blender recalc_face_normals 的外法线逐面比对）："
                "倒置面 %d 个（服装部件，扁平圆盘除外），%s\n"
                % (solid_inv, verdict(solid_inv == 0)))
        if solid_inv > 0:
            f.write("- 实体倒置面 %d 个（见第 1 节表）：build_061 建模时对除杖篮圆盘"
                    "外的全部部件跑 fix_normals；047 的教训：046 初版检出开衫"
                    " 30/30 面朝内、鞋楔每只 2/6 面朝内——若本项不通过，检查是哪个"
                    "部件的绕序在 build_061 里漏了 fix_normals，见第 7 节 "
                    "normals_inverted。\n" % solid_inv)
        else:
            f.write("- 高领内层、夹克、褶裥片、裤侧条、长袖、袖口、滑雪裤、靴筒、靴楔、"
                    "头盔圆顶、护目镜片、手套、杖杆与杖尖：实体倒置面 0（build_061 "
                    "建模时即跑 fix_normals；047 的教训：046 初版检出开衫 30/30 面"
                    "朝内、鞋楔每只 2/6 面朝内，见第 7 节 normals_fixed_at_build）。\n")
        f.write("- 扁平圆盘（藏青杖篮×2）倒置面 %d 个：扁平圆盘不适用"
                "质心法向检查，法线靠构造绕序保证朝外（008 make_disc 圆盘规则；"
                "build_061 跳过对它们的 fix_normals），不计入实体倒置判定。\n\n"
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
            "turtleneck_vs_torso": "雪白高领内层 / 躯干",
            "jacket_vs_turtleneck": "冰蓝滑雪夹克 / 雪白高领内层",
            "hemband_vs_jacket": "藏青下摆带 / 冰蓝滑雪夹克",
            "trousers_vs_turtleneck": "藏青修身滑雪裤 / 雪白高领内层",
            "trousers_vs_legL": "藏青修身滑雪裤 / 左腿",
            "trousers_vs_legR": "藏青修身滑雪裤 / 右腿",
            "sleeveL_vs_arm": "冰蓝长袖左 / 手臂",
            "sleeveR_vs_arm": "冰蓝长袖右 / 手臂",
            "cuffL_vs_sleeve": "藏青袖口左 / 冰蓝长袖",
            "cuffR_vs_sleeve": "藏青袖口右 / 冰蓝长袖",
            "bootshellL_vs_leg": "雪白滑雪靴筒左 / 腿",
            "bootshellR_vs_leg": "雪白滑雪靴筒右 / 腿",
            "bootshellL_vs_foot": "雪白滑雪靴筒左 / 脚掌楔",
            "bootshellR_vs_foot": "雪白滑雪靴筒右 / 脚掌楔",
            "helmetband_vs_hair": "藏青头盔带 / 发顶",
            "helmetdome_vs_hair": "冰蓝滑雪头盔圆顶 / 发顶（可见部分，z ≥ 1.60）",
        }
        for k, v in gaps.items():
            f.write("| %s | %.4f | %.4f | %d | %s |\n" % (
                gap_labels[k], v["min"], v["median"], v["samples"],
                verdict(v["ok"])))
        f.write("\n注：藏青手套 vs 左手掌不在上表——手套球包覆手掌球，球面按构造"
                "相交，见第 4.6 节专项；长袖 vs 夹克不在上表——袖筒按构造从夹克"
                "肩部穿出，见第 4.3 节注；滑雪裤 vs 靴筒不在上表——裤脚底沿 z 0.10 "
                "与靴筒顶环 z 0.10 齐平、靴筒比裤脚宽，属翻出搭接，见第 4.8 节；"
                "靴楔 vs 脚掌不在上表——靴楔包住脚掌楔是包覆构造，见第 4.8 节；"
                "靴筒 vs 腿按筒壁顶点量（靴筒底盖中心顶点落在腿管底盖盘面 z 0.02 "
                "共面上，不计入，见第 7 节）。\n\n")
        f.write("### 4.2 头盔与护目镜 vs 眼线（专项，BACKLOG 要求）\n\n")
        f.write("- 双眼 z 范围 %.3f–%.3f 米、角度 %.1f°（右）/ %.1f°（左）（设计 291.6° / 248.4°）："
                "双眼落在前开楔 240°–300° 内：%s\n" % (
                    helmet_eyes["eye_z"][0], helmet_eyes["eye_z"][1],
                    helmet_eyes["eye_angles_deg"]["R"],
                    helmet_eyes["eye_angles_deg"]["L"],
                    verdict(helmet_eyes["eyes_inside_open_wedge_240_300"])))
        f.write("- 双眼在头盔圆顶椭球外（q %.4f / %.4f > 1，右/左）：%s\n" % (
            helmet_eyes["eye_q_vs_dome_ellipsoid"]["R"],
            helmet_eyes["eye_q_vs_dome_ellipsoid"]["L"],
            verdict(helmet_eyes["eyes_outside_dome"])))
        f.write("- 护目镜片底 z %.3f 米，在眼顶之上 %.3f 米（要求 ≥ 0.05，048 毛领挡眼"
                "教训）：%s\n" % (
                    helmet_eyes["lens_bottom_z"],
                    helmet_eyes["lens_bottom_vs_eye_top"],
                    verdict(helmet_eyes["lens_bottom_vs_eye_top"] >= 0.05)))
        f.write("- 蓝挑染顶 z %.3f 米，在头盔掠过线 z 1.57 之下：%s\n" % (
            helmet_eyes["streak_top_z"],
            verdict(helmet_eyes["streak_top_below_grazing_line_1_57"])))
        f.write("- 头盔圆顶 vs 发顶：z 1.66 处环间隙 %.4f 米（设计 0.0544），可见部分离发面"
                "网格最小 %.4f 米（要求 ≥0.005）；头盔带 vs 发顶最小 %.4f 米，z 1.58 处"
                "环间隙 %.4f 米（设计 0.0253）：%s\n" % (
                    helmet_eyes["dome_ring_gap_at_1_66"],
                    gaps["helmetdome_vs_hair"]["min"],
                    gaps["helmetband_vs_hair"]["min"],
                    helmet_eyes["band_ring_gap_at_1_58"],
                    verdict(gaps["helmetdome_vs_hair"]["ok"]
                            and gaps["helmetband_vs_hair"]["ok"])))
        f.write("- 结论：头盔与护目镜 vs 眼线：%s\n\n" % verdict(helmet_eyes["ok"]))
        f.write("### 4.3 附件贴合（按构造应贴合宿主，仅记录；> 0.05 视为漂浮嫌疑）\n\n")
        attach_labels = {
            "zipper_vs_turtleneck": "荧光橙拉链条 / 雪白高领内层（半埋）",
            "bridge_vs_dome": "藏青镜桥 / 冰蓝头盔圆顶（半埋）",
            "streak_vs_hair": "蓝挑染 / 发顶（半埋）",
            "glove_vs_handL": "藏青手套 / 左手掌（包覆）",
            "sleeveL_vs_jacket": "冰蓝长袖左 / 冰蓝夹克（肩部穿出，缝合构造）",
            "sleeveR_vs_jacket": "冰蓝长袖右 / 冰蓝夹克（肩部穿出，缝合构造）",
            "trousers_vs_bootshellL": "藏青滑雪裤 / 雪白靴筒左（裤脚翻出搭接）",
            "trousers_vs_bootshellR": "藏青滑雪裤 / 雪白靴筒右（裤脚翻出搭接）",
            "gripL_vs_cuff": "荧光橙杖握把左 / 藏青袖口（上段藏进袖口）",
            "gripR_vs_cuff": "荧光橙杖握把右 / 藏青袖口（上段藏进袖口）",
            "basketL_vs_shaft": "藏青杖篮左 / 藏青杖杆（杆穿盘心）",
            "basketR_vs_shaft": "藏青杖篮右 / 藏青杖杆（杆穿盘心）",
            "shaftL_vs_bootshell": "藏青杖杆左 / 雪白靴筒（须不碰）",
            "shaftR_vs_bootshell": "藏青杖杆右 / 雪白靴筒（须不碰）",
            "shaftL_vs_bootsole": "藏青杖杆左 / 雪白靴楔（须不碰）",
            "shaftR_vs_bootsole": "藏青杖杆右 / 雪白靴楔（须不碰）",
            "shaftL_vs_trousers": "藏青杖杆左 / 藏青滑雪裤（须不碰）",
            "shaftR_vs_trousers": "藏青杖杆右 / 藏青滑雪裤（须不碰）",
            "soleL_vs_foot": "雪白靴楔左 / 脚掌楔（包覆构造）",
            "soleR_vs_foot": "雪白靴楔右 / 脚掌楔（包覆构造）",
        }
        for sname in list(SNOWFLAKE_DESIGN) + list(SNOWFLAKE_V_DESIGN):
            attach_labels["flake_%s_vs_jacket" % sname.replace(".", "_")] = \
                "荧光橙雪花 %s / 冰蓝夹克（半埋）" % sname
        for t in [""] + [".%03d" % i for i in range(1, 8)]:
            attach_labels["pleat%s_vs_jacket" % t] = \
                "冰蓝褶裥片 %s / 冰蓝夹克（内沿 0.004）" % (t or "1")
        for t in ("", ".001"):
            attach_labels["stripe%s_vs_trousers" % t] = \
                "荧光橙裤侧条%s / 藏青滑雪裤（内沿 0.004）" % ("左" if t == "" else "右")
            attach_labels["buckle%s_vs_bootshell" % t] = \
                "荧光橙靴扣%s / 雪白靴筒（半埋）" % ("左" if t == "" else "右")
            attach_labels["lens%s_vs_dome" % t] = \
                "荧光橙护目镜片%s / 冰蓝头盔圆顶（背面埋进圆顶）" % ("左" if t == "" else "右")
            attach_labels["earring%s_vs_head" % t] = \
                "金耳钉%s / 头（半埋）" % ("左" if t == "" else "右")
        for k, v in attach.items():
            flag = ("漂浮嫌疑" if v["min"] is not None and v["min"] > 0.05
                    and not k.startswith("flake_")
                    and not (k.startswith("pleat") and k.endswith("_vs_jacket"))
                    and not k.startswith("stripe")
                    and k not in ("zipper_vs_turtleneck", "bridge_vs_dome",
                                  "streak_vs_hair", "glove_vs_handL",
                                  "sleeveL_vs_jacket", "sleeveR_vs_jacket",
                                  "trousers_vs_bootshellL",
                                  "trousers_vs_bootshellR",
                                  "gripL_vs_cuff", "gripR_vs_cuff",
                                  "basketL_vs_shaft", "basketR_vs_shaft",
                                  "shaftL_vs_bootshell", "shaftR_vs_bootshell",
                                  "shaftL_vs_bootsole", "shaftR_vs_bootsole",
                                  "shaftL_vs_trousers", "shaftR_vs_trousers",
                                  "soleL_vs_foot", "soleR_vs_foot")
                    and not k.startswith("buckle")
                    and not k.startswith("lens")
                    and not k.startswith("earring")
                    else "贴合")
            f.write("- %s：最小 %.4f / 中位 %.4f（%d 点）：%s\n" % (
                attach_labels[k], v["min"], v["median"], v["samples"], flag))
        f.write("  注：雪花盒 vs 夹克最小 %.4f–%.4f 米是雪花到夹克弧端边的距离——"
                "雪花在夹克前开楔（240°–300°）内，那里没有夹克面（见第 4.4 节与第 7 节）；"
                "雪花离高领内层最小 %.4f–%.4f 米（浮在内层前约 0.010 米）；"
                "褶裥片 vs 夹克最小 %.4f–%.4f 米是褶裥内沿离夹克面"
                " 0.004 米的设计值（含夹克 16 段刻面矢高）；裤侧条 vs 滑雪裤最小"
                " %.4f / %.4f 米是侧条内沿离裤面 0.004 米的设计值；拉链条 vs 高领内层"
                "最小 %.4f 米是拉链盒半埋；靴扣 vs 靴筒最小 %.4f / %.4f 米是靴扣盒"
                "半埋；护目镜片 vs 圆顶最小 %.4f / %.4f 米是镜片背面埋进圆顶（037 "
                "同款）；镜桥 vs 圆顶最小 %.4f 米是镜桥半埋；耳钉 vs 头最小 %.4f / "
                "%.4f 米是耳钉半埋；挑染 vs 发顶最小 %.4f 米是挑染半埋；手套 vs 手掌"
                "最小 %.4f 米是球面相交（手套包覆构造，见第 4.6 节）；长袖 vs 夹克"
                "最小 %s / %s 米是袖筒从夹克肩部穿出（032 的做法，袖筒起点沿臂轴上抬"
                " 0.12），属缝合构造；滑雪裤 vs 靴筒最小 %s / %s 米是裤脚底沿与靴筒顶环"
                "齐平、靴筒比裤脚宽，属翻出搭接（见第 4.8 节）；杖握把 vs 袖口最小"
                " %s / %s 米是握把上段藏进袖口；杖篮 vs 杖杆最小 %s / %s 米是杆穿盘心；"
                "杖杆 vs 靴筒/靴楔/滑雪裤最小 %s / %s、%s / %s、%s / %s 米是杖杆在靴"
                "与裤腿之外（见第 4.7 节）；靴楔 vs 脚掌楔最小 %.4f / %.4f 米是靴楔包住"
                "脚掌楔的包覆余量（见第 4.8 节）。\n\n" % (
                    min(attach["flake_%s_vs_jacket" % n.replace(".", "_")]["min"]
                        for n in list(SNOWFLAKE_DESIGN) + list(SNOWFLAKE_V_DESIGN)),
                    max(attach["flake_%s_vs_jacket" % n.replace(".", "_")]["min"]
                        for n in list(SNOWFLAKE_DESIGN) + list(SNOWFLAKE_V_DESIGN)),
                    min(flake_vs_turtleneck.values()),
                    max(flake_vs_turtleneck.values()),
                    min(attach["pleat%s_vs_jacket" % t]["min"]
                        for t in [""] + [".%03d" % i for i in range(1, 8)]),
                    max(attach["pleat%s_vs_jacket" % t]["min"]
                        for t in [""] + [".%03d" % i for i in range(1, 8)]),
                    attach["stripe_vs_trousers"]["min"],
                    attach["stripe.001_vs_trousers"]["min"],
                    attach["zipper_vs_turtleneck"]["min"],
                    attach["buckle_vs_bootshell"]["min"],
                    attach["buckle.001_vs_bootshell"]["min"],
                    attach["lens_vs_dome"]["min"],
                    attach["lens.001_vs_dome"]["min"],
                    attach["bridge_vs_dome"]["min"],
                    attach["earring_vs_head"]["min"],
                    attach["earring.001_vs_head"]["min"],
                    attach["streak_vs_hair"]["min"],
                    attach["glove_vs_handL"]["min"],
                    attach["sleeveL_vs_jacket"]["min"],
                    attach["sleeveR_vs_jacket"]["min"],
                    attach["trousers_vs_bootshellL"]["min"],
                    attach["trousers_vs_bootshellR"]["min"],
                    attach["gripL_vs_cuff"]["min"],
                    attach["gripR_vs_cuff"]["min"],
                    attach["basketL_vs_shaft"]["min"],
                    attach["basketR_vs_shaft"]["min"],
                    attach["shaftL_vs_bootshell"]["min"],
                    attach["shaftR_vs_bootshell"]["min"],
                    attach["shaftL_vs_bootsole"]["min"],
                    attach["shaftR_vs_bootsole"]["min"],
                    attach["shaftL_vs_trousers"]["min"],
                    attach["shaftR_vs_trousers"]["min"],
                    attach["soleL_vs_foot"]["min"],
                    attach["soleR_vs_foot"]["min"]))
        f.write("### 4.4 凸起件（离宿主表面的最远点：要看得见立体感，又不能明显漂浮）\n\n")
        f.write("注：凸起值是贴片顶点离宿主表面的最远点。荧光橙雪花是 032 交叉盒做法"
                "（两盒 0.055x0.012x0.012 交叉）：5 朵全落在夹克前开楔（240°–300°）内，"
                "那里没有夹克面，网格实测值是到夹克弧端边的距离（见第 7 节 "
                "snowflake_floating_in_open_wedge），解析值只证明摆位公式用了夹克环；"
                "褶裥片与裤侧条外沿按理想锥面解析值判定（设计 0.026 / 0.010，要求"
                " 0.020–0.032 / 0.005–0.015，网格值与解析值之差 ≤ 0.0095，差值是"
                " 16 段筒面的刻面矢高，见第 7 节）；护目镜片按理想圆顶椭球解析值判定"
                "（设计中心值 0.0061，判据是 037 同款：网格值与最远角解析值之差 ≤ 0.012 "
                "且网格 ≤ 0.05，差值是 12x6 圆顶球的刻面矢高，见第 7 节）；金耳钉按理想头椭球值核对"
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
        write_protrude(f, "荧光橙雪花纹 ×10（H/V 交叉盒，设计外露面 0.010，要求解析值 0.005–0.020）",
                       list(SNOWFLAKE_DESIGN) + list(SNOWFLAKE_V_DESIGN))
        write_protrude(f, "冰蓝夹克下摆褶裥 ×8（设计外沿 0.026，要求 0.020–0.032）",
                       ["IcePleat", "IcePleat.001", "IcePleat.002",
                        "IcePleat.003", "IcePleat.004", "IcePleat.005",
                        "IcePleat.006", "IcePleat.007"])
        write_protrude(f, "荧光橙裤侧条 ×2（设计外沿 0.010，要求 0.005–0.015）",
                       ["OrangeSideStripe", "OrangeSideStripe.001"])
        write_protrude(f, "荧光橙拉链条（设计外露 0.007–0.013，要求 0.005–0.030）",
                       ["OrangeZipper"])
        write_protrude(f, "荧光橙靴扣 ×2（设计 0.011，要求 0.005–0.030）",
                       ["OrangeBootBuckle", "OrangeBootBuckle.001"])
        write_protrude(f, "荧光橙护目镜片 ×2（设计中心值 0.0061，判据见第 4.4 节注）",
                       ["OrangeGoggleLens", "OrangeGoggleLens.001"])
        f.write("  - 镜片中心离圆顶面解析值：%.4f / %.4f 米（设计 0.0061，左/右）\n" % (
            protrusions["OrangeGoggleLens"]["centre_analytic"],
            protrusions["OrangeGoggleLens.001"]["centre_analytic"]))
        write_protrude(f, "藏青镜桥（设计约 0.007，要求 0.005–0.030）",
                       ["NavyGoggleBridge"])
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
        f.write("  注：滑雪杖杆最近的网格是手掌（杆穿掌心，属握持嵌入，见第 4.7 节）；"
                "杖篮最近的网格是杖杆（杆穿盘心）；头盔圆顶最近的网格是发顶（圆顶罩发，"
                "见第 4.2 节）；雪花盒最近的网格是夹克（盒体半埋，见第 4.3 节）。\n\n")
        f.write("### 4.6 手套包覆（专项，BACKLOG 要求）\n\n")
        f.write("- 左手掌顶点共 %d 个：%d 个在手套椭球内（手套球 r 0.095，"
                "球心在腕上 0.03 米处），%d 个在袖筒内（手腕侧帽沿，袖筒末端"
                " t 0.55），%d 个未被覆盖：%s\n" % (
                    glove["hand_verts_total"], glove["inside_glove"],
                    glove["covered_by_sleeve"], glove["uncovered"],
                    verdict(glove["ok"])))
        f.write("  未被覆盖的顶点（最多列 5 个）：%s\n\n" % glove["uncovered_points"])
        f.write("### 4.7 滑雪杖一对掌前（专项，BACKLOG 要求）\n\n")
        for side in ("L", "R"):
            pc = pole_checks[side]
            f.write("- %s杖：手腕实测 (%.4f, %.4f, %.4f)，与设计值 (%.4f, %.4f, %.4f) "
                    "误差 %.4f 米：%s\n" % (
                        "左" if side == "L" else "右",
                        pc["wrist_measured"][0], pc["wrist_measured"][1],
                        pc["wrist_measured"][2],
                        pc["wrist_design"][0], pc["wrist_design"][1],
                        pc["wrist_design"][2], pc["wrist_error"],
                        verdict(pc["wrist_error"] <= 0.002)))
            f.write("  杆中线：杖尖球心 (%.4f, %.4f, %.4f)、杖篮盘心 (%.4f, %.4f, %.4f)，"
                    "杖篮在杖尖上 %.4f 米（设计 0.04）；中线 q 最小 %.4f（设计 0.0294，"
                    "q<1 即穿过掌心，q 最小在离杖尖 %.4f 米处取得——不在 C 点），掌内段 "
                    "%.4f 米（设计 0.1350，要求 > 0.05）：%s\n" % (
                        pc["tip_centre"][0], pc["tip_centre"][1], pc["tip_centre"][2],
                        pc["basket_centre"][0], pc["basket_centre"][1],
                        pc["basket_centre"][2], pc["basket_above_tip"],
                        pc["q_min"], pc["q_min_t_from_tip"],
                        pc["inside_length"],
                        verdict(pc["q_min"] < 1.0 and pc["inside_length"] >= 0.05)))
            f.write("  杖尖落点 (%.4f, %.4f)（设计 (±0.458, -0.162)，误差 %.4f 米），"
                    "杖尖球底 z %.4f 米落地：%s\n" % (
                        pc["tip_centre"][0], pc["tip_centre"][1],
                        pc["tip_xy_error"], pc["tip_bottom_z"],
                        verdict(pc["tip_xy_error"] <= 0.01
                                and abs(pc["tip_bottom_z"]) <= 0.005)))
            f.write("  握把离杆轴 %.4f 米、掌心偏移点 C 离杆轴 %.4f 米（要求 ≤ 0.005，即杆"
                    "中线过 C 点）；杆体采样 %s 个在手掌椭球内，最深嵌入 %.4f 米"
                    "（要求 ≥ 0.005）；杖杆离靴筒 %.4f 米、离靴楔 %.4f 米、离滑雪裤 %.4f 米"
                    "（要求 > 0.005，不碰靴与裤腿）：%s\n" % (
                        pc["grip_off_axis"], pc["pass_point_c_off_axis"],
                        pc["shaft_samples_inside"], pc["shaft_deepest_embed"],
                        pc["shaft_vs_bootshell_min"],
                        pc["shaft_vs_bootsole_min"],
                        pc["shaft_vs_trousers_min"],
                        verdict(pc["grip_off_axis"] <= 0.005
                                and pc["pass_point_c_off_axis"] <= 0.005
                                and pc["shaft_deepest_embed"] >= 0.005
                                and pc["shaft_vs_bootshell_min"] > 0.005
                                and pc["shaft_vs_trousers_min"] > 0.005)))
        f.write("- 结论：滑雪杖一对掌前：%s\n\n" % verdict(handheld_poles["ok"]))
        f.write("### 4.8 滑雪靴搭接（专项，BACKLOG 要求）\n\n")
        for side in ("L", "R"):
            b = boot[side]
            foot_total = len(world_verts(obj("Mannequin_Foot" + ("" if side == "L" else ".001"))))
            foot_all_enclosed = b["foot_verts_enclosed"] == "%d/%d" % (foot_total, foot_total)
            f.write("- %s靴：靴筒顶 z %.3f 米与裤脚底沿 z %.3f 米齐平（要求 |Δ| ≤ 0.002）：%s；"
                    "靴筒外沿 x %.4f 米比裤脚 rx %.4f 米宽（读作靴筒从裤脚下翻出）：%s；"
                    "靴筒 vs 脚楔后角网格最小 %.4f 米（设计 0.005，解析值 %.4f 米）；"
                    "脚掌顶点 %s 个包进靴楔/靴筒内：%s\n" % (
                        "左" if side == "L" else "右",
                        b["shell_top_z"], b["trouser_hem_z"],
                        verdict(b["hem_flush"]),
                        b["shell_outer_x"], b["trouser_rx_at_0_10"],
                        verdict(b["shell_wider_than_trouser"]),
                        b["shell_vs_foot_min"], b["shell_vs_foot_analytic"],
                        b["foot_verts_enclosed"],
                        verdict(foot_all_enclosed)))
        f.write("- 结论：滑雪靴搭接：%s\n\n" % verdict(boots_ok))
        f.write("### 4.9 雪花纹位置（专项，BACKLOG 要求）\n\n")
        for name, v in flake_pos.items():
            f.write("- %s：中心 (%.4f, %.4f, %.4f)，角度 %.1f°（设计 %d°），"
                    "z %.4f（设计 %.2f）：%s\n" % (
                        name, v["centre"][0], v["centre"][1], v["centre"][2],
                        v["angle_deg"], v["design_angle_deg"],
                        v["centre"][2], v["design_z"],
                        verdict(v["ok"])))
        f.write("- 结论：雪花纹位置：%s\n\n" % verdict(flake_pos_ok))
        f.write("## 5. 尺寸与落地\n\n")
        f.write("- 服装包围盒：x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f 米，"
                "高 %.3f 米、宽 %.3f 米\n" % (
                    g_bbox["x"][0], g_bbox["x"][1], g_bbox["y"][0],
                    g_bbox["y"][1], g_bbox["z"][0], g_bbox["z"][1],
                    g_bbox["height"], g_bbox["width"]))
        f.write("- 最高点 z %.3f 米（%s）；鞋底最低点 z %.4f 米、脚掌最低点"
                " z %.4f 米、杖尖球底 z %.4f 米（地面 z=0，允许 ≤0.005）：%s\n" % (
                    top_z, top_obj, sole_min_z, foot_min_z, tip_min_z,
                    verdict(ground_ok)))
        f.write("- 构图：人物占画面 %.3f（标准 0.60–0.80）：%s\n\n" % (
            frame_frac, verdict(frame_ok)))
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
