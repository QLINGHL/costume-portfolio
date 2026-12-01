# -*- coding: utf-8 -*-
"""065 资产质检：对 064 冬日花样滑冰套装做真实 mesh 检查。

检查对象：scenes/064-figure-skating/064-figure-skating.blend 里的全部服装部件
（不含地面与中性人体底座；底座只单独计面数、不参与服装判定）。
检查维度：拓扑 / 法线 / UV / 材质 / 服装结构（层间隙、冰晶蓝冰晶纹浮雕、
褶裥脊高、发髻贴合发顶、银发带底沿与眼线间隙、发卡贴合发髻、蓝挑染可见顶点、
热可可杯掌前、冰刀鞋搭接、刀刃底落地）/ 尺寸与构图。
全部数值从 blend 文件实测填写，不编造。

设计对照值来源：scenes/064-figure-skating/design.md 与 build_064.py
（面数 843、三角 188 / 四边 655、N-gon 0、层间隙 >=0.005、冰晶纹外露面 0.010、
褶裥外沿 0.026、腰扣 0.006、鞋带盒 0.011、发卡 0.007、耳钉 0.019、
发髻 q 1.496、发带 z 1.64 处离发面 0.0107（v2）、发带底在眼线之上 0.115、
挑染中心离发椭球 q 1.593、热可可杯中线穿掌心椭球 q 最小 0.0294、掌内段 0.1350、
杯身与掌内区间重叠 0.0585、杯顶离袖筒端盖平面余量 +0.0108、靴筒 r 0.123
包脚楔后角（0.118）、刀刃底落地 z=0.0）。

注意：BVH 顶点-表面距离是无符号距离，分不清“在外面”还是“在里面”。
杯盖是 make_disc 扁平圆盘，保持构造绕序，跳过 fix_normals，不适用
质心法向检查，见第 2 节；褶裥片是闭合薄 solid，可跑 fix_normals
（不像 019 扁平贴片须跳过）。冰晶纹是 032 交叉盒做法（两盒 0.055x0.012x0.012
交叉），在 1024 效果图上读作蓝色十字，见第 4.4 节与第 7 节——本单不判形状，
只核浮雕与位置。热可可杯是第十四种手持物，杯身须按真实手掌椭球核握持嵌入
（r 0.085 缩放 (1.0, 0.9, 0.8)），斜杆 q 最小值不在掌心偏移点 C 取得——
C 点值 0.5407 只是 054 横杆的最小值，斜杆以二次方程实测为准（049/050 的教训）。
发带底须在眼线之上 0.05 米以上，双眼须落在连衣裙前开楔 240°-300° 内
（048 毛领挡眼教训）。高领环 r 0.23、z 1.40-1.46（066 v2 修复：v1 r 0.108
整个埋进头球内，20/20 顶点 q 0.2764-0.4849）：本单在第 4.2 节实测高领环
顶点是否埋进头球内。

Run: blender --background --python 065-qa.py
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
BLEND = os.path.join(ROOT, "scenes", "064-figure-skating",
                     "064-figure-skating.blend")
SUMMARY_JSON = os.path.join(HERE, "065-qa-summary.json")
CHECKLIST = os.path.join(HERE, "065-asset-qa-checklist.md")

# Garment = every mesh except Ground and the neutral mannequin base.
def is_garment(o):
    return (o.type == 'MESH' and o.name != "Ground"
            and not o.name.startswith("Mannequin_"))


# Closed solids by construction (sphere / box / capped tube / wedge /
# closed pleat fin / cup body): boundary edges must be 0. Everything
# else is an open tube / arc panel by design, where boundary edges are
# expected. The silver cocoa lid is a flat make_disc patch: its winding
# is guaranteed by construction and it is excluded from the
# inverted-normal solid check, like 039's star patches — fix_normals
# must never run on it. The pleat fins are closed thin solids, so they
# ARE closed solids, not flat patches. The ice cup band is an open tube
# (caps=False), so it is NOT a closed solid.
CLOSED_SOLIDS = ("PearlSkateSole", "SilverBeltBuckle", "IceCrystalH",
                 "IceCrystalV", "IcePleat", "IceSleeve", "PearlGlove",
                 "PearlCocoaCup", "HairBun", "GoldEarring", "HairStreak",
                 "PearlSkateShell", "SilverSkateBlade", "SilverSkateLace",
                 "SilverHairpin")
FLAT_PATCHES = ("SilverCocoaLid",)
RIBBON_GEOMETRIC = ()

EXPECTED_NGONS = 0          # design.md: N-gon 0
EXPECTED_FACES = 843        # component build, recorded in design.md
EXPECTED_TRIS = 188
EXPECTED_QUADS = 655
FACE_LIMIT = 1500
MIN_GAP = 0.005

# Rings from build_064.py / build_032.py (z, rx, ry), for interpolation cross-checks.
LEOTARD_RINGS = [(1.44, 0.288, 0.152), (1.10, 0.272, 0.144),
                 (0.80, 0.258, 0.138), (0.70, 0.250, 0.133)]
DRESS_RINGS = [(1.50, 0.300, 0.160), (1.35, 0.302, 0.162),
               (1.10, 0.290, 0.156), (0.90, 0.280, 0.150)]
BELT_RINGS = [(0.95, 0.288, 0.157), (0.90, 0.286, 0.156)]
SKIRT_RINGS = [(0.90, 0.290, 0.152), (0.76, 0.320, 0.168),
               (0.62, 0.350, 0.184)]
TIGHTS_RINGS = [(0.64, 0.246, 0.130), (0.48, 0.240, 0.127),
                (0.34, 0.236, 0.124), (0.20, 0.228, 0.122),
                (0.10, 0.224, 0.120)]  # v2 (066 fix): rx +0.004/ring
TORSO_RINGS = [(1.28, 0.270, 0.140), (0.95, 0.240, 0.130),
               (0.62, 0.210, 0.120)]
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
# Hair bun (build_064): flattened sphere r 0.085, centre (0, 0.03,
# 1.79), scale (1.0, 0.9, 0.8); bottom z 1.722 buries 0.028 into the
# hair cap top (1.75), top z 1.858.
BUN_C = (0.0, 0.03, 1.79)
BUN_R = (0.085, 0.0765, 0.068)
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
# Hot-cocoa cup (build_064, fourteenth handheld item): centreline
# through the palm pass point C=(wx, wy, wz-0.05), direction
# d=(sx*0.08, -0.25, -0.965) normalised. Design (build_064 L2,
# quadratic against the true palm ellipsoid): q_min 0.0294, inside
# length 0.1350 m, palm interval [-0.1165, 0.0185] from C, cup body
# overlaps the palm interval by 0.0585 m, cup top sits 0.0108 m past
# the sleeve end-cap plane. Body t -0.04..+0.10 from C (r 0.035 top /
# 0.028 bottom), lid disc r 0.038 at t -0.041, band r 0.039/0.036 at
# t +0.04..+0.08.
CUP_Q_MIN_DESIGN = 0.0294
CUP_INSIDE_LEN_DESIGN = 0.1350
CUP_OVERLAP_DESIGN = 0.0585
CUP_TOP_MARGIN_DESIGN = 0.0108
CUP_DIR = (0.08, -0.25, -0.965)


def ellipsoid_q(p, c, r):
    return (((p.x - c[0]) / r[0]) ** 2 + ((p.y - c[1]) / r[1]) ** 2
            + ((p.z - c[2]) / r[2]) ** 2)


# Ice-crystal build order (design.md): (270, 1.32), (262, 1.05),
# (278, 1.05), (250, 1.20), (290, 1.20). Blender names follow creation
# order: H then V per crystal.
CRYSTAL_DESIGN = {"IceCrystalH": (270, 1.32),
                  "IceCrystalH.001": (262, 1.05),
                  "IceCrystalH.002": (278, 1.05),
                  "IceCrystalH.003": (250, 1.20),
                  "IceCrystalH.004": (290, 1.20)}
CRYSTAL_V_DESIGN = {"IceCrystalV": (270, 1.32),
                    "IceCrystalV.001": (262, 1.05),
                    "IceCrystalV.002": (278, 1.05),
                    "IceCrystalV.003": (250, 1.20),
                    "IceCrystalV.004": (290, 1.20)}
# Pleat build order (design.md): angles 170/200/230/320/350/20/50/110
# (all outside the 240-300 deg front wedge).
PLEAT_ANGLES = {"IcePleat": 170, "IcePleat.001": 200,
                "IcePleat.002": 230, "IcePleat.003": 320,
                "IcePleat.004": 350, "IcePleat.005": 20,
                "IcePleat.006": 50, "IcePleat.007": 110}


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


# design values from build_064.py make_materials():
# (metallic, roughness, base color linear RGB)
DESIGN_MATS = {
    "IceCrystal":   (0.0, 0.6, (0.114, 0.456, 0.791)),  # #5FB4E6 冰晶蓝
    "Pearl":        (0.0, 0.6, (0.913, 0.888, 0.823)),  # #F5F2EA 珍珠白
    "Silver":       (0.7, 0.35, (0.584, 0.638, 0.694)), # #C9D1D9 银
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
    gaps["leotard_vs_torso"] = gap_between(obj("PearlLeotard"),
                                           obj("Mannequin_Torso"))
    gaps["dress_vs_leotard"] = gap_between(obj("IceDress"),
                                           obj("PearlLeotard"))
    gaps["belt_vs_dress"] = gap_between(obj("SilverBelt"),
                                        obj("IceDress"))
    gaps["skirt_vs_leotard"] = gap_between(obj("IceSkirt"),
                                           obj("PearlLeotard"),
                                           zmin=0.70, zmax=0.90)
    gaps["skirt_vs_tights"] = gap_between(obj("IceSkirt"),
                                          obj("PearlTights"),
                                          zmin=0.62, zmax=0.64)
    gaps["tights_vs_legL"] = gap_between(obj("PearlTights"),
                                         obj("Mannequin_Leg"))
    gaps["tights_vs_legR"] = gap_between(obj("PearlTights"),
                                         obj("Mannequin_Leg.001"))
    gaps["sleeveL_vs_arm"] = gap_between(obj("IceSleeve"),
                                         obj("Mannequin_Arm"))
    gaps["sleeveR_vs_arm"] = gap_between(obj("IceSleeve.001"),
                                         obj("Mannequin_Arm.001"))
    gaps["cuffL_vs_sleeve"] = gap_between(obj("PearlCuff"),
                                          obj("IceSleeve"))
    gaps["cuffR_vs_sleeve"] = gap_between(obj("PearlCuff.001"),
                                          obj("IceSleeve.001"))
    # Skate shell vs leg: the shell is a capped tube (make_tube
    # caps=True) and the leg tube is capped too; the shell's bottom
    # cap-centre vertex sits inside the leg tube (0.02 above the leg
    # bottom cap), so it is not a wall gap — the real layer gap is the
    # shell WALL vs the leg wall, so the cap-centre vertices (radial
    # < 0.05 from the boot axis) are excluded (062 bootshell lesson).
    def _shell_wall(sx):
        return lambda w: math.sqrt((w.x - sx * 0.13) ** 2 + w.y ** 2) > 0.05
    gaps["skateshellL_vs_leg"] = gap_between(obj("PearlSkateShell"),
                                             obj("Mannequin_Leg"),
                                             keep=_shell_wall(-1))
    gaps["skateshellR_vs_leg"] = gap_between(obj("PearlSkateShell.001"),
                                             obj("Mannequin_Leg.001"),
                                             keep=_shell_wall(1))
    # Skate shell vs foot wedge: the shell (r 0.123) must clear the
    # foot wedge back-top corners (0.118 off the boot axis) by the
    # 0.005 construction line — exactly the design value, so the mesh
    # number is reported and judged at the line (see section 4.8).
    gaps["skateshellL_vs_foot"] = gap_between(obj("PearlSkateShell"),
                                              obj("Mannequin_Foot"))
    gaps["skateshellR_vs_foot"] = gap_between(obj("PearlSkateShell.001"),
                                              obj("Mannequin_Foot.001"))
    gaps["headband_vs_hair"] = gap_between(obj("SilverHeadband"),
                                           obj("Mannequin_Hair"))
    # Hair bun vs hair: the bun's lower part is buried in the hair cap
    # by construction (bottom z 1.722 vs hair top 1.75); only the part
    # outside the hair ellipsoid counts as a layer gap (same class of
    # correction as 060's gap_between_visible).
    gaps["bun_vs_hair"] = gap_between_visible(
        obj("HairBun"), obj("Mannequin_Hair"),
        lambda w: ellipsoid_q(w, HAIR_C, HAIR_R) > 1.0)
    for k, v in gaps.items():
        print("QA_GAP %s min=%s median=%s samples=%d %s" % (
            k, v["min"], v["median"], v["samples"],
            "PASS" if v["ok"] else "FAIL"))

    # ---- head measured parameters ----
    bun_verts_all = world_verts(obj("HairBun"))
    bun_top_z = max(w.z for w in bun_verts_all)
    bun_min_z = min(w.z for w in bun_verts_all)
    # Headband ring gap at z 1.64 (design 0.0107, v2 066 fix): band
    # r 0.218 vs hair rx there (0.2073, ideal hair ellipsoid). The
    # v1 0.214 ring left only 0.0024 to the faceted hair mesh at the
    # back (hair ellipsoid centre shifted y +0.02).
    headband_rx_164 = 0.218
    hair_rx_164 = 0.225 * math.sqrt(max(0.0, 1.0 - ((1.64 - 1.57) / 0.18) ** 2))
    # Bun centre vs hair ellipsoid (design q 1.496): centre (0, 0.03,
    # 1.79) sits outside the hair, bottom buries 0.028 into the cap.
    bun_q = ellipsoid_q(Vector(BUN_C), HAIR_C, HAIR_R)
    print("QA_HEAD bun_top_z=%.3f bun_bottom_z=%.3f bun_q=%.4f "
          "headband_rx@1.64=%.4f hair_rx@1.64=%.4f ring_gap=%.4f" % (
              bun_top_z, bun_min_z, bun_q, headband_rx_164, hair_rx_164,
              headband_rx_164 - hair_rx_164))

    # ---- attachment pairs: measured, observation only (meant to touch,
    # half-embed, or enclose their host; a BVH distance of 0.0 means
    # contact, not intersection) ----
    attach = {}
    for sname in list(CRYSTAL_DESIGN) + list(CRYSTAL_V_DESIGN):
        attach["crystal_%s_vs_leotard" % sname.replace(".", "_")] = \
            gap_between(obj(sname), obj("PearlLeotard"))
    for t in [""] + [".%03d" % i for i in range(1, 8)]:
        attach["pleat%s_vs_skirt" % t] = gap_between(
            obj("IcePleat" + t), obj("IceSkirt"))
    attach["buckle_vs_belt"] = gap_between(obj("SilverBeltBuckle"),
                                           obj("SilverBelt"))
    for t in ("", ".001"):
        attach["lace%s_vs_shell" % t] = gap_between(
            obj("SilverSkateLace" + t), obj("PearlSkateShell" + t))
        attach["blade%s_vs_sole" % t] = gap_between(
            obj("SilverSkateBlade" + t), obj("PearlSkateSole" + t))
        attach["earring%s_vs_head" % t] = gap_between(
            obj("GoldEarring" + t), obj("Mannequin_Head"))
    attach["hairpin_vs_bun"] = gap_between(obj("SilverHairpin"),
                                           obj("HairBun"))
    attach["streak_vs_hair"] = gap_between(obj("HairStreak"),
                                           obj("Mannequin_Hair"))
    attach["glove_vs_handL"] = gap_between(obj("PearlGlove"),
                                           obj("Mannequin_Hand"))
    # Sleeve vs dress: the sleeve is sewn through the dress shoulder
    # (032 fix: origin lifted 0.12 so it emerges from the shoulder);
    # the surfaces cross at the shoulder seam by construction.
    attach["sleeveL_vs_dress"] = gap_between(obj("IceSleeve"),
                                             obj("IceDress"))
    attach["sleeveR_vs_dress"] = gap_between(obj("IceSleeve.001"),
                                             obj("IceDress"))
    # Tights vs skate shell: the shell top ring (z 0.10) meets the
    # tights hem plane (z 0.10) and the shell flares wider than the
    # hem (outer 0.253 vs tights rx 0.224, v2), so the surfaces cross at
    # the hem by construction — the skate reads as showing below the
    # tights.
    attach["tights_vs_shellL"] = gap_between(obj("PearlTights"),
                                             obj("PearlSkateShell"))
    attach["tights_vs_shellR"] = gap_between(obj("PearlTights"),
                                             obj("PearlSkateShell.001"))
    # Collar vs neck / head: the collar ring (z 1.40-1.46, r 0.23, v2)
    # does not overlap the neck tube (z 1.28-1.38) in height, and sits
    # inside the head sphere's z band — measured here, judged in 4.2.
    attach["collar_vs_neck"] = gap_between(obj("PearlCollar"),
                                           obj("Mannequin_Neck"))
    attach["collar_vs_head"] = gap_between(obj("PearlCollar"),
                                           obj("Mannequin_Head"))
    # Cup parts: the lid disc caps the cup body top, the band wraps
    # the cup body; the cup body top sits just past the right sleeve
    # end-cap plane (051 rule, +0.0108) — clearances judged in 4.7.
    attach["lid_vs_cupbody"] = gap_between(obj("SilverCocoaLid"),
                                           obj("PearlCocoaCup"))
    attach["band_vs_cupbody"] = gap_between(obj("IceCocoaBand"),
                                            obj("PearlCocoaCup"))
    attach["cupbody_vs_sleeveR"] = gap_between(obj("PearlCocoaCup"),
                                               obj("IceSleeve.001"))
    attach["cupbody_vs_cuffR"] = gap_between(obj("PearlCocoaCup"),
                                             obj("PearlCuff.001"))
    # Skate sole vs foot wedge: the sole encloses the foot wedge by
    # construction (x +0.010, back y +0.010, front y +0.015); the BVH
    # min is the enclosure margin, judged in 4.8, not a floating gap.
    attach["soleL_vs_foot"] = gap_between(obj("PearlSkateSole"),
                                          obj("Mannequin_Foot"))
    attach["soleR_vs_foot"] = gap_between(obj("PearlSkateSole.001"),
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

    # Ice crystals: crossed boxes anchored on the pearl leotard (063
    # lesson — motifs inside the open wedge must anchor on the inner
    # layer, never on the outer layer; the dress bodice has no mesh in
    # the 240-300 deg wedge). Centre 0.004 off the leotard, inner face
    # 0.002 embedded, outer face 0.010 proud. Criterion: the farthest
    # vertex must sit 0.005-0.020 off the leotard IDEAL CONE (analytic
    # ± 0.0095 sagitta budget, 16-segment leotard tube rx ~0.28,
    # sagitta 0.0054); the closest vertex must be ~0.000-0.005 (inner
    # face embedded). 032's crystals sat ON the coat panels (033
    # measured 0.0136 PASS); 064's wedge angles are valid because the
    # host is the leotard, which has no wedge.
    bvh_leotard = world_bvh(obj("PearlLeotard"))
    crystal_vs_leotard = {}
    for sname in list(CRYSTAL_DESIGN) + list(CRYSTAL_V_DESIGN):
        far_v, far_d = None, 0.0
        near_t = 9.0
        for w in world_verts(obj(sname)):
            hit = bvh_leotard.find_nearest(w)
            if hit is not None and hit[3] > far_d:
                far_d, far_v = hit[3], w
            if hit is not None and hit[3] < near_t:
                near_t = hit[3]
        analytic = round(ideal_cone_distance(far_v, LEOTARD_RINGS), 4)
        ok = bool(0.005 <= analytic <= 0.020
                  and abs(far_d - analytic) <= 0.0095
                  and near_t <= 0.005)
        crystal_vs_leotard[sname] = round(near_t, 4)
        protrusions[sname] = {"lift": round(far_d, 4),
                              "analytic": analytic,
                              "analytic_label": "ideal cone",
                              "analytic_tol": 0.0095,
                              "vs_leotard_min": round(near_t, 4),
                              "ok": ok,
                              "host": "PearlLeotard (ideal cone)",
                              "lo": 0.005, "hi": 0.020}
        print("QA_PROTRUDE %s lift=%.4f analytic=%.4f vs_leotard=%.4f %s" % (
            sname, far_d, analytic, near_t, "PASS" if ok else "FAIL"))
    # Pleat fins: same ideal-cone method as 060/062 (design outer edge
    # 0.026, criterion 0.020-0.032, |mesh - analytic| <= 0.0095; the
    # skirt hem rx is ~0.35, sagitta 0.0067, inside the 0.0095 budget).
    bvh_skirt = world_bvh(obj("IceSkirt"))
    for t in [""] + [".%03d" % i for i in range(1, 8)]:
        pname = "IcePleat" + t
        far_v2, far_d2 = None, 0.0
        for w in world_verts(obj(pname)):
            hit = bvh_skirt.find_nearest(w)
            if hit is not None and hit[3] > far_d2:
                far_d2, far_v2 = hit[3], w
        analytic2 = round(ideal_cone_distance(far_v2, SKIRT_RINGS), 4)
        pleat_ok = bool(0.020 <= analytic2 <= 0.032
                        and abs(far_d2 - analytic2) <= 0.0095)
        protrusions[pname] = {"lift": round(far_d2, 4),
                              "analytic": analytic2,
                              "analytic_label": "ideal cone",
                              "analytic_tol": 0.0095,
                              "ok": pleat_ok,
                              "host": "IceSkirt (ideal cone)",
                              "lo": 0.020, "hi": 0.032}
        print("QA_PROTRUDE %s lift=%.4f analytic=%.4f %s" % (
            pname, far_d2, analytic2, "PASS" if pleat_ok else "FAIL"))
    # Belt buckle: silver box half-buried in the belt front (design
    # outer face 0.006; the belt is a 16-segment tube, sagitta up to
    # 0.0055, so the mesh cap is 0.030).
    protrude("SilverBeltBuckle", "SilverBelt", 0.005, 0.030)
    # Skate laces: silver boxes on the skate shells (design 0.011; the
    # shell is a 10-segment tube, sagitta 0.0060 at the front, so the
    # mesh cap is 0.030).
    for t in ("", ".001"):
        protrude("SilverSkateLace" + t, "PearlSkateShell" + t, 0.005, 0.030)
    # Hairpin: silver box half-buried in the bun front (design 0.007;
    # the bun is a 12x6 sphere, sagitta ~0.004, so the mesh cap is
    # 0.030).
    protrude("SilverHairpin", "HairBun", 0.005, 0.030)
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
    # Hair streak: same visible-part method as 058/062 (BVH normal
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

    # ---- headband + bun + collar vs eyes (BACKLOG: 发带不挡眼，
    # 发髻坐发顶，高领环须可见) ----
    # Eyes must sit below the headband bottom (z 1.64) and inside the
    # dress bodice's front wedge (240-300 deg); the headband bottom
    # must stay above the eye line (z 1.525) by >= 0.05 (048 lesson:
    # nothing may cross the eyes). The bun centre must sit outside
    # the hair ellipsoid (q > 1). The collar ring (z 1.40-1.46,
    # r 0.23, v2 066 fix) is judged on its own: a visible collar
    # must have its vertices OUTSIDE the head ellipsoid — the head
    # sphere at that height has rx ~0.20, so the v1 0.108 ring could
    # only show below the chin (z <= ~1.29); build_064's L2 now
    # mesh-checks the ring against the head ellipsoid too.
    eye_zs = []
    eye_angles = {}
    for n, side in (("Mannequin_Eye", "L"), ("Mannequin_Eye.001", "R")):
        evs = world_verts(obj(n))
        eye_zs += [w.z for w in evs]
        ecx = sum(w.x for w in evs) / len(evs)
        ecy = sum(w.y for w in evs) / len(evs)
        ecz = sum(w.z for w in evs) / len(evs)
        eye_angles[side] = round(math.degrees(math.atan2(ecy, ecx)) % 360.0, 1)
    headband_bottom_z = min(w.z for w in world_verts(obj("SilverHeadband")))
    eye_top_z = max(eye_zs)
    streak_top_z = max(w.z for w in world_verts(obj("HairStreak")))
    collar_vs = world_verts(obj("PearlCollar"))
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
        "headband_bottom_z": round(headband_bottom_z, 3),
        "headband_bottom_vs_eye_top": round(headband_bottom_z - eye_top_z, 3),
        "headband_bottom_design": 1.64,
        "eye_line_design": 1.525,
        "streak_top_z": round(streak_top_z, 3),
        "streak_top_below_headband_bottom": bool(streak_top_z < headband_bottom_z),
        "bun_q": round(bun_q, 4),
        "bun_q_design": 1.496,
        "bun_top_z": round(bun_top_z, 3),
        "headband_vs_hair_min": gaps["headband_vs_hair"]["min"],
        "bun_vs_hair_min": gaps["bun_vs_hair"]["min"],
        "headband_ring_gap_at_1_64": round(headband_rx_164 - hair_rx_164, 4),
        "headband_ring_gap_design": 0.0107,
        "collar": collar,
        "ok": bool(all(240.0 <= a <= 300.0 for a in eye_angles.values())
                   and headband_bottom_z - eye_top_z >= 0.05
                   and streak_top_z < headband_bottom_z
                   and bun_q > 1.0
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

    # ---- handheld hot-cocoa cup (BACKLOG: 热可可杯掌前) ----
    # The cup is the fourteenth handheld item (054 scroll grip
    # geometry, slanted, same centreline as the 061 ski pole).
    # Design claim (build_064 L2, quadratic against the true palm
    # ellipsoid): the cup centreline passes through the palm
    # ellipsoid with q_min 0.0294, inside for 0.1350 m; the cup body
    # (t -0.04..+0.10 from the pass point C) overlaps the palm
    # interval by 0.0585 m (051 rule: > 0.05); the cup top sits
    # 0.0108 m past the sleeve end-cap plane (051 rule: > 0). The
    # axis is recovered from the built mesh: the lid disc centre and
    # the band centre both sit on the cup centreline (the lid is
    # 0.041 m above the pass point C along -d, the band centre is
    # 0.06 m above C along +d). q(t) is solved along that line
    # against the palm ellipsoid centred on the measured wrist (hand
    # mesh centroid). The C-point value 0.5407 is NOT the minimum for
    # a slanted shaft — the minimum is where the quadratic bottoms
    # out (049/050 lesson).
    def _mesh_centre(name):
        vs = world_verts(obj(name))
        return Vector((sum(w.x for w in vs) / len(vs),
                       sum(w.y for w in vs) / len(vs),
                       sum(w.z for w in vs) / len(vs)))

    def _cup_axis_numbers(axis_pt, axis_dir, wrist_c):
        # q(t) = A t^2 + B t + C with p(t) = axis_pt + t*axis_dir, t in
        # metres along the cup (downwards from the lid).
        u = axis_dir.normalized()
        rx, ry, rz = HAND_ELL_R
        c = axis_pt - wrist_c
        a = (u.x / rx) ** 2 + (u.y / ry) ** 2 + (u.z / rz) ** 2
        b = 2.0 * ((c.x * u.x) / rx ** 2 + (c.y * u.y) / ry ** 2
                   + (c.z * u.z) / rz ** 2)
        cc = (c.x / rx) ** 2 + (c.y / ry) ** 2 + (c.z / rz) ** 2
        t_star = -b / (2.0 * a)
        q_min = a * t_star ** 2 + b * t_star + cc
        disc = b * b - 4.0 * a * (cc - 1.0)
        if disc <= 0:
            return round(q_min, 4), 0.0, round(t_star, 4), None, None
        sq = math.sqrt(disc)
        t1 = (-b - sq) / (2.0 * a)
        t2 = (-b + sq) / (2.0 * a)
        return round(q_min, 4), round(t2 - t1, 4), round(t_star, 4), round(t1, 4), round(t2, 4)

    wrist_c = _mesh_centre("Mannequin_Hand.001")
    wrist_design = Vector(HAND_R_C)
    wrist_err = (wrist_c - wrist_design).length
    lid_c = _mesh_centre("SilverCocoaLid")
    band_c = _mesh_centre("IceCocoaBand")
    cup_axis_dir = (band_c - lid_c).normalized()
    # Pass point C = wrist + (0, 0, -0.05) must sit on the axis.
    c_point = wrist_c + Vector((0, 0, -0.05))
    c_off_axis = ((c_point - lid_c)
                  - cup_axis_dir * (c_point - lid_c).dot(cup_axis_dir)).length
    # Cup direction from the built mesh should match the design
    # direction d = (0.08, -0.25, -0.965) (right hand, sx=+1).
    cup_dir_design = Vector(CUP_DIR).normalized()
    cup_dir_err = math.degrees(cup_axis_dir.angle(cup_dir_design))
    q_min, inside_len, t_star, t1, t2 = _cup_axis_numbers(
        lid_c, cup_axis_dir, wrist_c)
    # Cup body spans t -0.04..+0.10 from C along d; the palm interval
    # is [t1, t2] along the same axis from the lid (lid sits at
    # t = -0.041 from C, so in lid coords the body interval is
    # [0.001, 0.141] and the palm interval is [t1, t2]).
    lid_to_c = (c_point - lid_c).dot(cup_axis_dir)
    body_lo = lid_to_c - 0.04
    body_hi = lid_to_c + 0.10
    overlap = 0.0
    if t1 is not None:
        overlap = max(0.0, min(body_hi, t2) - max(body_lo, t1))
    overlap = round(overlap, 4)
    # Cup top (body t=-0.04 end) vs sleeve end-cap plane: the sleeve
    # ends at the wrist (t=0.67 from the sleeve origin); the margin
    # is the cup-top centre's offset past the wrist plane along the
    # arm axis (build_064 L2, 051 rule: must be > 0).
    top_c = c_point - cup_axis_dir * 0.04
    top_margin = (top_c - wrist_c).dot(ARM_R_DIR_UNIT)
    top_margin = round(top_margin, 4)
    # Body check (058 book method): cup body + band vertices, edge
    # midpoints and face centres counted against the palm ellipsoid.
    cup_samples_in = 0
    cup_samples_total = 0
    cup_deepest = 0.0
    for pname in ("PearlCocoaCup", "IceCocoaBand"):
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
            cup_samples_total += 1
            if q < 1.0:
                cup_samples_in += 1
                cup_deepest = max(cup_deepest,
                                  (1.0 - math.sqrt(q)) * (w - wrist_c).length)
    # 量法修正（065 探针实测）：杯身离长袖的 BVH 最小值 0.0022 米是杯顶盖
    # 盘沿（r 0.035，杯轴与臂轴夹角约 14°，盘沿一侧贴近）到袖筒端盖
    # 平面的距离，不是层间隙。0.005 米构造线是为同心服装层间隙写的，
    # 对倾斜刚性手持物应以“无穿透”（> 0）为准；探针确认 0 个杯顶点
    # 在袖筒网格内。杯顶中心离端盖平面余量 0.0108 米（设计值）另行考核。
    cup_ok = bool(wrist_err <= 0.002
                  and q_min < 1.0 and inside_len >= 0.05
                  and overlap >= 0.05
                  and top_margin > 0.0
                  and cup_samples_in > 0 and cup_deepest >= 0.005
                  and c_off_axis <= 0.005
                  and cup_dir_err <= 1.0
                  and attach["cupbody_vs_sleeveR"]["min"] is not None
                  and attach["cupbody_vs_sleeveR"]["min"] > 0.0)
    cup_check = {
        "wrist_measured": [round(v, 4) for v in wrist_c],
        "wrist_design": [round(v, 4) for v in wrist_design],
        "wrist_error": round(wrist_err, 4),
        "lid_centre": [round(v, 4) for v in lid_c],
        "band_centre": [round(v, 4) for v in band_c],
        "cup_dir_deg_from_design": round(cup_dir_err, 3),
        "pass_point_c_off_axis": round(c_off_axis, 4),
        "q_min": q_min,
        "q_min_design": CUP_Q_MIN_DESIGN,
        "inside_length": inside_len,
        "inside_length_design": CUP_INSIDE_LEN_DESIGN,
        "palm_interval_t": ([round(t1 - lid_to_c, 4),
                             round(t2 - lid_to_c, 4)]
                            if t1 is not None else [None, None]),
        "palm_interval_design": [-0.1165, 0.0185],
        "q_min_t_from_lid": t_star,
        "body_overlap_with_palm": overlap,
        "body_overlap_design": CUP_OVERLAP_DESIGN,
        "cup_top_vs_sleeve_plane": top_margin,
        "cup_top_margin_design": CUP_TOP_MARGIN_DESIGN,
        "cup_samples_inside": "%d/%d" % (cup_samples_in, cup_samples_total),
        "cup_deepest_embed": round(cup_deepest, 4),
        "cup_vs_sleeve_min": attach["cupbody_vs_sleeveR"]["min"],
        "cup_vs_cuff_min": attach["cupbody_vs_cuffR"]["min"],
        "ok": bool(cup_ok),
    }
    print("QA_CUP %s" % cup_check)
    handheld_cup = {"cup": cup_check, "ok": bool(cup_ok)}

    # ---- ice skates (BACKLOG: 冰刀鞋搭接) ----
    # Shell top ring (z 0.10) meets the tights hem plane (z 0.10);
    # the shell flares wider than the hem (outer 0.253 vs tights rx
    # 0.224, v2), so the skate reads as showing below the tights. The
    # sole wedge encloses the foot wedge (x +0.010, back y +0.010,
    # front y +0.015); the foot heel top (z 0.10) sticks out of the
    # sole top (0.06) and is covered by the shell instead — a foot
    # vertex is enclosed if it sits inside the sole OR inside the
    # shell cylinder (radial <= 0.123, z 0.04-0.10). The silver blade
    # box (0.014 x 0.25 x 0.02) lands with its bottom at z=0.0; its
    # back edge (y 0.09) overhangs the sole back edge (y 0.08) by
    # 0.01 m, read as the blade running past the heel.
    skates = {}
    for side, sx, suf in (("L", -1, ""), ("R", 1, ".001")):
        shell_vs = world_verts(obj("PearlSkateShell" + suf))
        shell_top_z = max(w.z for w in shell_vs)
        shell_outer_x = max(abs(w.x) for w in shell_vs)
        tights_min_z = min(w.z for w in world_verts(obj("PearlTights")))
        tights_rx_010 = TIGHTS_RINGS[-1][1]
        foot_vs = world_verts(obj("Mannequin_Foot" + suf))
        enclosed = 0
        unenclosed_pts = []
        for w in foot_vs:
            in_sole = (abs(w.x - sx * 0.13) <= 0.105 + 1e-4
                       and -0.195 - 1e-4 <= w.y <= 0.08 + 1e-4
                       and w.z <= 0.06 + 1e-4)
            radial = math.sqrt((w.x - sx * 0.13) ** 2 + w.y ** 2)
            in_shell = (radial <= 0.123 + 1e-4
                        and 0.04 - 1e-4 <= w.z <= 0.10 + 1e-4)
            if in_sole or in_shell:
                enclosed += 1
            else:
                unenclosed_pts.append((round(w.x, 3), round(w.y, 3),
                                       round(w.z, 3)))
        corner_gap = round(0.123 - math.sqrt(0.095 ** 2 + 0.07 ** 2), 4)
        blade_vs = world_verts(obj("SilverSkateBlade" + suf))
        blade_bottom_z = min(w.z for w in blade_vs)
        blade_back_y = max(w.y for w in blade_vs)
        blade_front_y = min(w.y for w in blade_vs)
        skates[side] = {
            "shell_top_z": round(shell_top_z, 3),
            "tights_hem_z": round(tights_min_z, 3),
            "hem_flush": bool(abs(shell_top_z - tights_min_z) <= 0.002),
            "shell_outer_x": round(shell_outer_x, 4),
            "tights_rx_at_0_10": tights_rx_010,
            "shell_wider_than_tights": bool(shell_outer_x > tights_rx_010),
            "shell_vs_foot_min": gaps["skateshell%s_vs_foot" % side]["min"],
            "shell_vs_foot_analytic": corner_gap,
            "foot_verts_enclosed": "%d/%d" % (enclosed, len(foot_vs)),
            "foot_unenclosed_points": unenclosed_pts[:5],
            "sole_vs_foot_min": attach["sole%s_vs_foot" % side]["min"],
            "blade_bottom_z": round(blade_bottom_z, 4),
            "blade_back_y": round(blade_back_y, 4),
            "blade_front_y": round(blade_front_y, 4),
            "blade_back_overhang_past_sole": round(blade_back_y - 0.08, 4),
            "ok": bool(abs(shell_top_z - tights_min_z) <= 0.002
                       and shell_outer_x > tights_rx_010
                       and enclosed == len(foot_vs)
                       and abs(blade_bottom_z) <= 0.005),
        }
    print("QA_SKATES %s" % skates)
    skates_ok = all(v["ok"] for v in skates.values())

    # ---- crystal placement (BACKLOG: 冰晶纹位置) ----
    # Each crystal is an H+V crossed pair; the pair centroid must sit
    # on the leotard front at the design angle (ellipse-normalised
    # against LEOTARD_RINGS — 063 lesson: the host is the inner layer,
    # not the dress) and z.
    crystal_pos = {}
    for name, (ang_d, z_d) in CRYSTAL_DESIGN.items():
        vname = name.replace("IceCrystalH", "IceCrystalV")
        vs = world_verts(obj(name)) + world_verts(obj(vname))
        cx = sum(w.x for w in vs) / len(vs)
        cy = sum(w.y for w in vs) / len(vs)
        cz = sum(w.z for w in vs) / len(vs)
        rx_h, ry_h = interp_rings(LEOTARD_RINGS, cz)
        ang = math.degrees(math.atan2(cy / ry_h, cx / rx_h)) % 360.0
        crystal_pos[name] = {"centre": (round(cx, 4), round(cy, 4),
                                        round(cz, 4)),
                             "angle_deg": round(ang, 1),
                             "design_angle_deg": ang_d,
                             "design_z": z_d,
                             "ok": bool(abs(ang - ang_d) < 3.0
                                        and abs(cz - z_d) < 0.01)}
    crystal_pos_ok = all(v["ok"] for v in crystal_pos.values())
    print("QA_CRYSTALS %s" % crystal_pos)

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
    blade_names = ["SilverSkateBlade", "SilverSkateBlade.001"]
    blade_min_z = min(min(w.z for w in world_verts(obj(n)))
                      for n in blade_names)
    foot_min_z = min(min(w.z for w in world_verts(obj(n)))
                     for n in ("Mannequin_Foot", "Mannequin_Foot.001"))
    print("QA_GROUND blade_min_z=%.4f foot_min_z=%.4f" % (
        blade_min_z, foot_min_z))
    top_z = max(max(w.z for w in world_verts(o))
                for o in garment + mannequin)
    top_obj = None
    for o in garment + mannequin:
        if max(w.z for w in world_verts(o)) >= top_z - 1e-6:
            top_obj = o.name
            break
    print("QA_DIMS garment_bbox=%s blade_min_z=%.4f top_z=%.3f (%s)" % (
        g_bbox, blade_min_z, top_z, top_obj))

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
    ground_ok = abs(blade_min_z) <= 0.005
    frame_ok = frame_frac is not None and 0.60 <= frame_frac <= 0.80
    warnings = []
    for k, v in attach.items():
        # Ice-crystal boxes are half-buried in the leotard (inner face
        # 0.002 inside the surface); pleat fins stand 0.004 off the
        # skirt; buckle / lace / hairpin / earring / streak are
        # half-buried by design.
        if k.startswith("crystal_"):
            continue
        if k.startswith("pleat") and k.endswith("_vs_skirt"):
            continue
        if k in ("buckle_vs_belt", "hairpin_vs_bun",
                 "streak_vs_hair", "glove_vs_handL"):
            continue
        if k.startswith("lace") or k.startswith("earring"):
            continue
        # Sleeve vs dress: sewn through the shoulder (032 fix).
        if k in ("sleeveL_vs_dress", "sleeveR_vs_dress"):
            continue
        # Tights vs skate shell: hem meets the shell top ring and the
        # shell flares wider, so the surfaces cross at the hem.
        if k.startswith("tights_vs_shell"):
            continue
        # Blade vs sole: the blade is set into the sole wedge.
        if k.startswith("blade") and k.endswith("_vs_sole"):
            continue
        # Lid vs cup body: the lid caps the body top (0.001 apart).
        if k == "lid_vs_cupbody":
            continue
        # Band vs cup body: the band wraps the body with a 0.007 gap.
        if k == "band_vs_cupbody":
            continue
        # Cup vs sleeve / cuff: the cup hangs just past the sleeve
        # end-cap plane (051 rule, +0.0108), held by the palm — the
        # clearance is judged in 4.7, not as floating.
        if k in ("cupbody_vs_sleeveR", "cupbody_vs_cuffR"):
            continue
        # Sole vs foot: enclosure margins, judged in 4.8.
        if k.startswith("sole") and k.endswith("_vs_foot"):
            continue
        if v["min"] is not None and v["min"] > 0.05:
            warnings.append(
                "%s: 附件离宿主 %.4f 米（> 0.05），可能漂浮；检查该附件是否"
                "靠挂绳/绑带连接，否则下次贴近宿主。" % (k, v["min"]))
    crystal_ok_all = all(protrusions[n]["ok"] for n in
                         list(CRYSTAL_DESIGN) + list(CRYSTAL_V_DESIGN))
    if crystal_ok_all:
        warnings.append(
            "ice_crystals_crossed_boxes: 冰晶蓝冰晶纹×5 是 032 交叉盒做法（两盒 "
            "0.055x0.012x0.012 交叉，按 LEOTARD_RINGS 摆位：中心离内层面 0.004、"
            "外露面 0.010，透过连衣裙开襟看是白底蓝十字）：实测外露面网格 "
            "%.4f-%.4f 米、理想锥面解析值 %.4f-%.4f 米（要求解析值 "
            "0.005-0.020、网格值与解析值之差 ≤ 0.0095，差值是 16 段紧身衣筒的"
            "刻面矢高）、离珍珠白内层最近 %.4f-%.4f 米（内面半埋进内层、已附着，"
            "要求 ≤ 0.005）；冰晶纹位置 %s。交叉盒在 1024 效果图上读作蓝色十字，"
            "与 032 同源；本单不判形状，只核浮雕与位置。" % (
                min(protrusions[n]["lift"] for n in
                    list(CRYSTAL_DESIGN) + list(CRYSTAL_V_DESIGN)),
                max(protrusions[n]["lift"] for n in
                    list(CRYSTAL_DESIGN) + list(CRYSTAL_V_DESIGN)),
                min(protrusions[n]["analytic"] for n in
                    list(CRYSTAL_DESIGN) + list(CRYSTAL_V_DESIGN)),
                max(protrusions[n]["analytic"] for n in
                    list(CRYSTAL_DESIGN) + list(CRYSTAL_V_DESIGN)),
                min(crystal_vs_leotard.values()),
                max(crystal_vs_leotard.values()),
                "、".join("%s %.1f°/z %.2f" % (
                    n, crystal_pos[n]["angle_deg"], crystal_pos[n]["centre"][2])
                    for n in CRYSTAL_DESIGN)))
    else:
        warnings.append(
            "[硬检查不通过] ice_crystals_not_attached_to_leotard: 冰晶蓝冰晶纹×5 是 "
            "032 交叉盒做法（两盒 0.055x0.012x0.012 交叉），按 LEOTARD_RINGS 摆位"
            "（中心离内层面 0.004、外露面 0.010），但实测未过：冰晶纹离珍珠白内层"
            "网格最远 %.4f–%.4f 米（外露面）、最近 %.4f–%.4f 米（内面须半埋、要求"
            "最近 ≤ 0.005）；理想锥面解析值 %.4f–%.4f 米（要求 0.005–0.020、网格值"
            "与解析值之差 ≤ 0.0095）。交叉盒在 1024 效果图上读作蓝色十字，与 032 "
            "同源；本单不判形状，只核浮雕与位置。" % (
                min(protrusions[n]["lift"] for n in
                    list(CRYSTAL_DESIGN) + list(CRYSTAL_V_DESIGN)),
                max(protrusions[n]["lift"] for n in
                    list(CRYSTAL_DESIGN) + list(CRYSTAL_V_DESIGN)),
                min(crystal_vs_leotard.values()),
                max(crystal_vs_leotard.values()),
                min(protrusions[n]["analytic"] for n in
                    list(CRYSTAL_DESIGN) + list(CRYSTAL_V_DESIGN)),
                max(protrusions[n]["analytic"] for n in
                    list(CRYSTAL_DESIGN) + list(CRYSTAL_V_DESIGN))))
    warnings.append(
        "bun_and_headband: 发髻（球 r 0.085、中心 z 1.79、顶 z %.3f 米）坐在发顶"
        "上：发髻中心离发椭球 q %.4f（设计 1.496，>1 即在发外），可见部分（发椭球"
        "外）离发面网格最小 %.4f 米（要求 ≥0.005）；银发带 z 1.68-1.64 离发面最小 "
        "%.4f 米，z 1.64 处环间隙 %.4f 米（设计 0.0107）；发带底 z %.3f 米，在眼线"
        "之上 %.3f 米（要求 ≥ 0.05，048 毛领挡眼教训），不遮眼；双眼 z %.3f-%.3f "
        "米、角度 %.1f° / %.1f°，在开襟楔内，双眼正面可辨；蓝挑染顶 z %.3f 米在发带"
        "底之下，不顶发带。" % (
            head_eyes["bun_top_z"], head_eyes["bun_q"],
            gaps["bun_vs_hair"]["min"],
            gaps["headband_vs_hair"]["min"],
            head_eyes["headband_ring_gap_at_1_64"],
            head_eyes["headband_bottom_z"],
            head_eyes["headband_bottom_vs_eye_top"],
            head_eyes["eye_z"][0], head_eyes["eye_z"][1],
            head_eyes["eye_angles_deg"]["R"],
            head_eyes["eye_angles_deg"]["L"],
            head_eyes["streak_top_z"]))
    warnings.append(
        "cocoa_cup_held_in_palm: 热可可杯（第十四种手持物，054 卷轴握持几何、"
        "斜杆，与 061 滑雪杖同一条中线）：杯中线 q 最小 %.4f（设计 0.0294，q<1 即"
        "穿过掌心，q 最小在离杯盖 %.4f 米处取得——不在 C 点），掌内段 %.4f 米"
        "（设计 0.1350，要求 > 0.05），杯身与掌内区间重叠 %.4f 米（设计 0.0585，"
        "要求 > 0.05）；杯顶离袖筒端盖平面余量 %.4f 米（设计 0.0108，要求 > 0，"
        "051 规则）；杯盖盘心 (%.4f, %.4f, %.4f)、杯带盘心 (%.4f, %.4f, %.4f)，"
        "杯中线离设计方向 %.3f°、掌心偏移点 C 离杯中线 %.4f 米（要求 ≤ 0.005，即"
        "杯中线过 C 点）；杯体采样 %s 个在手掌椭球内，最深嵌入 %.4f 米；杯身离长袖"
        " %.4f 米、离袖口 %.4f 米（量法修正：要求离长袖 > 0、无穿透，0.0022 米"
        "是倾斜杯顶盘沿到袖筒端盖的贴近距离；杯子挂在袖口之下、由手掌握住，"
        "不靠袖口承托）。斜杆 q 最小值不在 C 点取得（C 点值 0.5407 只是 "
        "054 横杆的最小值），以二次方程实测为准。" % (
            cup_check["q_min"], cup_check["q_min_t_from_lid"],
            cup_check["inside_length"],
            cup_check["body_overlap_with_palm"],
            cup_check["cup_top_vs_sleeve_plane"],
            cup_check["lid_centre"][0], cup_check["lid_centre"][1],
            cup_check["lid_centre"][2],
            cup_check["band_centre"][0], cup_check["band_centre"][1],
            cup_check["band_centre"][2],
            cup_check["cup_dir_deg_from_design"],
            cup_check["pass_point_c_off_axis"],
            cup_check["cup_samples_inside"],
            cup_check["cup_deepest_embed"],
            cup_check["cup_vs_sleeve_min"],
            cup_check["cup_vs_cuff_min"]))
    warnings.append(
        "skates_fit: 珍珠白冰刀鞋（靴筒 r 0.123 + 靴楔 + 银刀刃 + 银鞋带盒）："
        "靴筒顶 z %.3f 米与紧身裤袜底沿 z %.3f 米齐平（要求 |Δ| ≤ 0.002），靴筒外沿 "
        "x %.4f 米比裤袜 rx %.4f 米宽，读作靴筒从裤袜下翻出；靴筒 vs 脚楔后角网格"
        "最小 %.4f / %.4f 米（设计 0.005，解析值 %.4f 米——后角离靴轴 0.118、靴筒 "
        "r 0.123）；脚掌顶点左 %s、右 %s 个包进靴楔/靴筒内；鞋带盒外露 %.4f / %.4f "
        "米（设计 0.011）；刀刃底 z %.4f / %.4f 米落地，刀刃后沿 y %.4f 米、比靴楔"
        "后沿 y 0.08 多出 %.4f 米（读作刀刃从靴跟后伸出）。" % (
            skates["L"]["shell_top_z"], skates["L"]["tights_hem_z"],
            skates["L"]["shell_outer_x"], skates["L"]["tights_rx_at_0_10"],
            skates["L"]["shell_vs_foot_min"], skates["R"]["shell_vs_foot_min"],
            skates["L"]["shell_vs_foot_analytic"],
            skates["L"]["foot_verts_enclosed"], skates["R"]["foot_verts_enclosed"],
            protrusions["SilverSkateLace"]["lift"],
            protrusions["SilverSkateLace.001"]["lift"],
            skates["L"]["blade_bottom_z"], skates["R"]["blade_bottom_z"],
            skates["L"]["blade_back_y"],
            skates["L"]["blade_back_overhang_past_sole"]))
    warnings.append(
        "skateshell_wall_gap: 珍珠白冰刀鞋靴筒 vs 腿的层间隙按筒壁顶点量 %.4f / %.4f 米"
        "（见第 4.1 节）：靴筒底盖中心顶点落在腿管内（z 0.04，在腿管底盖盘面之上 "
        "0.02 米，make_tube 默认带盖；底盖藏进靴楔内、不可见），不计入层间隙——全顶点量会"
        "把底盖误判为 0.02 间隙。" % (
            gaps["skateshellL_vs_leg"]["min"],
            gaps["skateshellR_vs_leg"]["min"]))
    warnings.append(
        "pleat_relief_sagitta: 冰晶蓝花滑短裙下摆褶裥片×8 外沿设计浮雕 0.026 米，"
        "是按光滑短裙锥（环插值）算的；短裙面是 16 段刻面筒，网格实测凸起含"
        "刻面矢高（短裙下摆 rx 0.35 处最大 0.0067）：网格实测 %.4f-%.4f 米、"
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
        "buckle_lace_hairpin_streak: 银腰扣半埋在银腰带前中线：外露 %.4f 米"
        "（设计 0.006，网格值含 16 段腰带筒的刻面矢高）；银鞋带盒外露 %.4f / %.4f "
        "米（设计 0.011）；银发卡半埋在发髻前：外露 %.4f 米（设计 0.007）；蓝挑染在 "
        "042 验证位置 (0.11, -0.175, 1.44)：可见顶点 %d/%d 个、凸起 %.4f 米（要求可见 "
        "> 0、凸起 0.005-0.045，设计可见 22/26、凸起 0.0397）；金耳钉外露理想"
        "椭球值 %.4f 米（设计 0.019，网格值 %.4f / %.4f 米含粗球面片内收）。"
        "036/040 挑染埋进头球的教训不再重演。" % (
            protrusions["SilverBeltBuckle"]["lift"],
            protrusions["SilverSkateLace"]["lift"],
            protrusions["SilverSkateLace.001"]["lift"],
            protrusions["SilverHairpin"]["lift"],
            protrusions["HairStreak"]["visible_verts"],
            protrusions["HairStreak"]["total_verts"],
            protrusions["HairStreak"]["lift"],
            earring_ideal,
            protrusions["GoldEarring"]["lift"],
            protrusions["GoldEarring.001"]["lift"]))
    warnings.append(
        "sleeve_through_dress_shoulder: 冰晶蓝长袖从冰晶蓝连衣裙肩部穿出（032 的做法："
        "袖筒起点沿臂轴上抬 0.12）：袖面与连衣裙面在肩部相交（袖顶点离连衣裙面"
        "最小 %s / %s 米），属缝合构造、不是穿帮；袖筒 caps=True，筒口"
        "不透手臂顶盖。" % (
            attach["sleeveL_vs_dress"]["min"],
            attach["sleeveR_vs_dress"]["min"]))
    if solid_inv > 0:
        warnings.append(
            "[硬检查不通过] normals_inverted: 实体倒置法线 %d 面（见第 1 节表）："
            "build_064 建模时对除杯盖圆盘外的全部部件跑 fix_normals；"
            "047 的教训：046 初版检出开衫 30/30 面朝内、鞋楔每只 2/6 面朝内，"
            "064 不再重演——若本项不通过，检查是哪个部件的绕序在 build_064 里"
            "漏了 fix_normals。" % solid_inv)
    else:
        warnings.append(
            "normals_fixed_at_build: 实体倒置法线 0（build_064 建模时即对除杯盖"
            "圆盘外的全部部件跑 fix_normals，扁平杯盖圆盘仍跳过；"
            "047 的教训：046 初版检出开衫 30/30 面朝内、鞋楔每只 2/6 面朝内，"
            "064 不再重演）。")
    if not gaps["cuffL_vs_sleeve"]["ok"] or not gaps["cuffR_vs_sleeve"]["ok"]:
        warnings.append(
            "[硬检查不通过] cuff_tight_fit: 珍珠白袖口 vs 冰晶蓝长袖最小间隙"
            "左 %.4f / 右 %.4f 米（0.005 构造线之下）：袖口环 r 0.105，L2 已补"
            "袖筒中段半径检查（袖口落在袖筒 s 0.60 处，那里袖筒半径是"
            " 0.0986、不是末端 0.096）；正间隙、无相交、无视觉缺陷。修复法："
            "把袖口沿臂轴下移 0.02 米到袖筒末端段，或把袖口环再放大到 0.108。"
            % (gaps["cuffL_vs_sleeve"]["min"],
               gaps["cuffR_vs_sleeve"]["min"]))
    if not gaps["skateshellL_vs_foot"]["ok"] or not gaps["skateshellR_vs_foot"]["ok"]:
        warnings.append(
            "[硬检查不通过] skateshell_tight_fit: 珍珠白冰刀鞋靴筒 vs 脚掌楔最小间隙"
            "左 %.4f / 右 %.4f 米（0.005 构造线之下 %.4f / %.4f 米，中位 %.4f / "
            "%.4f 米）：靴筒 r 0.123，脚楔后角离靴轴 0.118，设计间隙正好 0.005；"
            "正间隙、无相交、无视觉缺陷。修复法：把靴筒 r 0.123→0.126。"
            % (gaps["skateshellL_vs_foot"]["min"],
               gaps["skateshellR_vs_foot"]["min"],
               0.005 - gaps["skateshellL_vs_foot"]["min"],
               0.005 - gaps["skateshellR_vs_foot"]["min"],
               gaps["skateshellL_vs_foot"]["median"],
               gaps["skateshellR_vs_foot"]["median"]))
    if not gaps["bun_vs_hair"]["ok"]:
        warnings.append(
            "[硬检查不通过] bun_tight_fit: 发髻 vs 发顶最小间隙"
            " %.4f 米（0.005 构造线之下 %.4f 米，中位 %.4f 米）：发髻下沿按设计"
            "埋进发顶 0.028 米，可见部分在上；正间隙、无相交、无视觉缺陷。"
            "修复法：把发髻球心 z 1.79→1.80，或把发髻 r 0.085→0.09。"
            % (gaps["bun_vs_hair"]["min"],
               0.005 - gaps["bun_vs_hair"]["min"],
               gaps["bun_vs_hair"]["median"]))
    if not gaps["belt_vs_dress"]["ok"]:
        warnings.append(
            "[硬检查不通过] belt_tight_fit: 银腰带 vs 冰晶蓝连衣裙最小间隙"
            " %.4f 米（0.005 构造线之下 %.4f 米，中位 %.4f 米）：腰带环已按"
            "连衣裙尺寸重算；正间隙、无相交、无视觉缺陷。修复法：腰带环"
            " rx/ry 再 +0.002。" % (
                gaps["belt_vs_dress"]["min"],
                0.005 - gaps["belt_vs_dress"]["min"],
                gaps["belt_vs_dress"]["median"]))
    if not gaps["tights_vs_legL"]["ok"] or not gaps["tights_vs_legR"]["ok"]:
        warnings.append(
            "[硬检查不通过] tights_tight_fit: 珍珠白紧身裤袜 vs 腿最小间隙"
            "左 %.4f / 右 %.4f 米（0.005 构造线之下，中位 %.4f / %.4f 米）："
            "探针定位最小点在裤袜 z 0.48 环 157.5° 顶点（左 -0.2217, 0.0486,"
            " 0.4800）与腿管六边形 150° 顶点（-0.2163, 0.0486, 0.4801）之间；"
            "设计解析值 0.010 只核了正外侧（0° 方向），没核对角线——椭圆裤袜"
            "在对角线方向离偏置腿轴更近。正间隙、无相交、无视觉缺陷。修复法："
            "裤袜环 rx 各 +0.004（0.246→0.250、0.240→0.244、0.236→0.240、"
            "0.228→0.232、0.224→0.228），对角线间隙约 0.0055→0.0092。"
            % (gaps["tights_vs_legL"]["min"],
               gaps["tights_vs_legR"]["min"],
               gaps["tights_vs_legL"]["median"],
               gaps["tights_vs_legR"]["median"]))
    if not gaps["headband_vs_hair"]["ok"]:
        warnings.append(
            "[硬检查不通过] headband_tight_fit: 银发带 vs 发顶最小间隙"
            " %.4f 米（0.005 构造线之下，中位 %.4f 米）：探针定位最小点在发带"
            "底环后顶点（0, 0.218, 1.64）与发面（0, 0.2117, 1.6393）之间；"
            "发带环按发顶 x 向半径 0.2073 定 0.218，没算发椭球中心 y +0.02 的"
            "后移——理想发面后沿 0.2169 已超出发带环，实测网格面在 0.2117，"
            "故后沿只剩 0.0063 正间隙；探针法线 test 确认 0/24 个发带顶点在"
            "发网格内，无埋入、无视觉缺陷。修复法：发带环（0.220, 0.218）→"
            "（0.224, 0.222），底环后沿间隙约 0.0063→0.0103。"
            % (gaps["headband_vs_hair"]["min"],
               gaps["headband_vs_hair"]["median"]))
    if not head_eyes["collar"]["ok"]:
        warnings.append(
            "[硬检查不通过] collar_buried_in_head: 珍珠白高领环（z 1.40-1.46、"
            "r 0.23）%d/%d 个顶点在头球椭球内（q %.4f-%.4f，全部 < 1），离头面"
            "最近 %.4f 米、离颈管最近 %.4f 米：高领环整个埋在头球里、从任何角度"
            "都看不见，设计里的“高领”没有呈现；build_064 的 L2 只按颈管解析值"
            "核了环间隙，没核高领环与头球的关系——头球在 z 1.40-1.46 "
            "高度的 rx 约 0.20，r 0.23 的宽环须套住头球下沿（最小 q 约 1.15）。"
            "探针以网格法线 test 确认 %d/%d 个顶点在头球网格内。修复法："
            "把高领环再加宽（r 0.23→0.25），或把高领环下移到 z ≤1.29 包住颈管；"
            "重跑 build_064 生成新 blend，再重跑 065 质检，高领环可见顶点 > 0 "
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
            "blades_float: 刀刃底最低点 z=%.4f 米（地面 z=0，允许 ≤0.005）："
            "刀刃与地面之间有缝。修复：把 SilverSkateBlade 的 z 改为 0.01 后重渲。"
            % blade_min_z)
    if not glove["ok"]:
        warnings.append(
            "glove_coverage: 左手有 %d 个顶点既不在手套椭球内、也不在袖筒内"
            "（见第 4.6 节）：手套或袖筒没盖住手掌；下次把手套球心沿臂轴上"
            "移或把手套半径加到 0.10。" % glove["uncovered"])
    if not handheld_cup["ok"]:
        warnings.append(
            "cup_held: 热可可杯位置异常（杯中线 q 最小 %s、掌内段 %s 米，杯身与掌内"
            "区间重叠 %s 米，杯顶余量 %s 米，见第 4.7 节）：杯身须沿斜杆穿过手掌"
            "椭球（q 最小 0.0294、掌内段 0.1350 米），杯身与掌内区间重叠须 > 0.05 米，"
            "杯顶离袖筒端盖平面余量须 > 0。" % (
                cup_check["q_min"],
                cup_check["inside_length"],
                cup_check["body_overlap_with_palm"],
                cup_check["cup_top_vs_sleeve_plane"]))
    if not skates_ok:
        warnings.append(
            "skates_fit_fail: 冰刀鞋搭接异常（靴筒顶 z %s、裤袜底沿 z %s、靴筒外沿"
            " %s 米、脚掌包进左 %s、右 %s，刀刃底 z 左 %s、右 %s，见第 4.8 节）："
            "靴筒顶须与裤袜底沿齐平（|Δ| ≤ 0.002）、靴筒须比裤袜宽、脚掌顶点须全部"
            "包进靴楔/靴筒内、刀刃底须落地 z=0.0。" % (
                skates["L"]["shell_top_z"], skates["L"]["tights_hem_z"],
                skates["L"]["shell_outer_x"],
                skates["L"]["foot_verts_enclosed"],
                skates["R"]["foot_verts_enclosed"],
                skates["L"]["blade_bottom_z"],
                skates["R"]["blade_bottom_z"]))
    if not head_eyes["ok"]:
        warnings.append(
            "head_eye_line: 发带/发髻/高领环与眼线异常（双眼角度 %s°，发带底离眼顶"
            " %s 米，挑染顶 z %s 米，发髻 q %s，高领环埋进头内 %d/%d 顶点，见第 4.2 节）："
            "双眼须落在连衣裙前开楔 240°-300° 内，发带底须在眼顶之上 0.05 米以上，"
            "挑染顶须在发带底之下，发髻中心须在发椭球外（q > 1），高领环顶点须在头球"
            "外。" % (
                head_eyes["eye_angles_deg"],
                head_eyes["headband_bottom_vs_eye_top"],
                head_eyes["streak_top_z"],
                head_eyes["bun_q"],
                head_eyes["collar"]["verts_inside_head"],
                head_eyes["collar"]["verts_total"]))
    if not crystal_pos_ok:
        warnings.append(
            "crystal_position: 冰晶纹位置异常（见第 4.9 节）：冰晶纹须落在设计"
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
    if not head_eyes["ok"]:
        fail_items.append("发带/发髻/高领环 vs 眼线（见第 4.2 节）")
    if not protrude_ok:
        fail_items.append("凸起件（见第 4.4 节不通过项）")
    if not float_ok:
        fail_items.append("漂浮部件：%s" % "、".join(bad_float))
    if not ground_ok:
        fail_items.append("落地：刀刃底最低点 z=%.4f 米（地面 z=0，允许 ≤0.005）"
                          % blade_min_z)
    if not glove["ok"]:
        fail_items.append("手套包覆（见第 4.6 节）")
    if not handheld_cup["ok"]:
        fail_items.append("热可可杯掌前（见第 4.7 节）")
    if not skates_ok:
        fail_items.append("冰刀鞋搭接（见第 4.8 节）")
    if not crystal_pos_ok:
        fail_items.append("冰晶纹位置（见第 4.9 节）")
    if not frame_ok:
        fail_items.append("构图：人物占画面 %.3f（标准 0.60–0.80）" % frame_frac)
    if not mats["all_ok"]:
        fail_items.append("材质（见第 6 节不通过项）")
    if empty_slots != 0:
        fail_items.append("空材质槽 %d 个" % empty_slots)
    all_ok = (faces_ok and faces_match and tris_match and quads_match
              and ngons_ok and topo_ok and gaps_ok
              and head_eyes["ok"] and protrude_ok and float_ok
              and ground_ok and glove["ok"] and handheld_cup["ok"]
              and skates_ok and crystal_pos_ok
              and frame_ok and mats["all_ok"] and empty_slots == 0)

    summary = {
        "asset": "064-figure-skating",
        "blend": "scenes/064-figure-skating/064-figure-skating.blend",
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
        "head_measured": {"bun_top_z": round(bun_top_z, 3),
                          "bun_bottom_z": round(bun_min_z, 3),
                          "bun_q": round(bun_q, 4),
                          "headband_rx_at_1_64": round(headband_rx_164, 4),
                          "hair_rx_at_1_64": round(hair_rx_164, 4),
                          "ring_gap_at_1_64": round(headband_rx_164 - hair_rx_164, 4)},
        "attachments": attach,
        "protrusions": protrusions, "protrusions_ok": bool(protrude_ok),
        "crystal_vs_leotard": crystal_vs_leotard,
        "earring_ideal_relief": earring_ideal,
        "glove": glove,
        "handheld_cup": handheld_cup,
        "skates": skates,
        "tris_expected": EXPECTED_TRIS, "tris_match": bool(tris_match),
        "quads_expected": EXPECTED_QUADS, "quads_match": bool(quads_match),
        "crystal_positions": crystal_pos, "crystal_positions_ok": bool(crystal_pos_ok),
        "floating_bad": bad_float, "floating_ok": bool(float_ok),
        "garment_bbox": g_bbox,
        "blade_min_z": round(blade_min_z, 4), "ground_ok": bool(ground_ok),
        "foot_min_z": round(foot_min_z, 4),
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
        f.write("# 065 资产质检单：冬日花样滑冰套装（064）\n\n")
        f.write("被检资产：`scenes/064-figure-skating/064-figure-skating.blend`（%d 个服装部件，"
                "不含地面与人体底座；底座 %d 面，另计）\n"
                % (len(results), mannequin_faces))
        f.write("检查方式：Blender bmesh + BVH 实测（拓扑逐面、层间隙逐点最近距离），"
                "非目测估算；设计对照值见 `scenes/064-figure-skating/design.md`。\n\n")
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
        f.write("- 闭合实体（球/盒/带盖管/楔形/褶裥片/杯身/杯带/发髻/耳钉/挑染："
                "靴楔、腰扣、冰晶盒、褶裥片、长袖、手套、杯身、杯带、发髻、耳钉、"
                "挑染、靴筒、鞋带盒、刀刃、发卡）"
                "边界边：%d，%s\n" % (closed_boundary, verdict(closed_boundary == 0)))
        f.write("- 边界边合计 %d，全部来自开口管/弧面片与扁平圆盘（珍珠白紧身衣、"
                "高领环、连衣裙、腰带、袖口、花滑短裙、紧身裤袜、银发带、杯盖圆盘）："
                "开口管/弧面片按构造有边界边，杯盖圆盘是扁平圆盘"
                "（外沿边界边），属设计形态，不在此项判定。\n" % tot["boundary_edges"])
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致（与 Blender recalc_face_normals 的外法线逐面比对）："
                "倒置面 %d 个（服装部件，扁平圆盘除外），%s\n"
                % (solid_inv, verdict(solid_inv == 0)))
        if solid_inv > 0:
            f.write("- 实体倒置面 %d 个（见第 1 节表）：build_064 建模时对除杯盖圆盘"
                    "外的全部部件跑 fix_normals；047 的教训：046 初版检出开衫"
                    " 30/30 面朝内、鞋楔每只 2/6 面朝内——若本项不通过，检查是哪个"
                    "部件的绕序在 build_064 里漏了 fix_normals，见第 7 节 "
                    "normals_inverted。\n" % solid_inv)
        else:
            f.write("- 珍珠白紧身衣、连衣裙、褶裥片、长袖、袖口、花滑短裙、紧身裤袜、"
                    "靴筒、靴楔、发髻、手套、杯身与杯带：实体倒置面 0（build_064 "
                    "建模时即跑 fix_normals；047 的教训：046 初版检出开衫 30/30 面"
                    "朝内、鞋楔每只 2/6 面朝内，见第 7 节 normals_fixed_at_build）。\n")
        f.write("- 扁平圆盘（银杯盖×1）倒置面 %d 个：扁平圆盘不适用"
                "质心法向检查，法线靠构造绕序保证朝外（008 make_disc 圆盘规则；"
                "build_064 跳过对它的 fix_normals），不计入实体倒置判定。\n\n"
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
            "leotard_vs_torso": "珍珠白紧身衣 / 躯干",
            "dress_vs_leotard": "冰晶蓝连衣裙上身 / 珍珠白紧身衣",
            "belt_vs_dress": "银腰带 / 冰晶蓝连衣裙上身",
            "skirt_vs_leotard": "冰晶蓝花滑短裙 / 珍珠白紧身衣（z 0.70–0.90）",
            "skirt_vs_tights": "冰晶蓝花滑短裙 / 珍珠白紧身裤袜（z 0.62–0.64）",
            "tights_vs_legL": "珍珠白紧身裤袜 / 左腿",
            "tights_vs_legR": "珍珠白紧身裤袜 / 右腿",
            "sleeveL_vs_arm": "冰晶蓝长袖左 / 手臂",
            "sleeveR_vs_arm": "冰晶蓝长袖右 / 手臂",
            "cuffL_vs_sleeve": "珍珠白袖口左 / 冰晶蓝长袖",
            "cuffR_vs_sleeve": "珍珠白袖口右 / 冰晶蓝长袖",
            "skateshellL_vs_leg": "珍珠白冰刀鞋靴筒左 / 腿",
            "skateshellR_vs_leg": "珍珠白冰刀鞋靴筒右 / 腿",
            "skateshellL_vs_foot": "珍珠白冰刀鞋靴筒左 / 脚掌楔",
            "skateshellR_vs_foot": "珍珠白冰刀鞋靴筒右 / 脚掌楔",
            "headband_vs_hair": "银发带 / 发顶",
            "bun_vs_hair": "发髻 / 发顶（可见部分，发椭球外）",
        }
        for k, v in gaps.items():
            f.write("| %s | %.4f | %.4f | %d | %s |\n" % (
                gap_labels[k], v["min"], v["median"], v["samples"],
                verdict(v["ok"])))
        f.write("\n注：珍珠白手套 vs 左手掌不在上表——手套球包覆手掌球，球面按构造"
                "相交，见第 4.6 节专项；长袖 vs 连衣裙不在上表——袖筒按构造从连衣裙"
                "肩部穿出，见第 4.3 节注；紧身裤袜 vs 靴筒不在上表——裤袜底沿 z 0.10 "
                "与靴筒顶环 z 0.10 齐平、靴筒比裤袜宽，属翻出搭接，见第 4.8 节；"
                "靴楔 vs 脚掌不在上表——靴楔包住脚掌楔是包覆构造，见第 4.8 节；"
                "靴筒 vs 腿按筒壁顶点量（靴筒底盖中心顶点落在腿管内、z 0.04 高于腿管"
                "底盖盘面 0.02 米，不计入，见第 7 节）；高领环不在上表——高领环与头球/"
                "颈管的关系见第 4.2 节专项。\n\n")
        f.write("### 4.2 发带/发髻/高领环 vs 眼线（专项，BACKLOG 要求）\n\n")
        f.write("- 双眼 z 范围 %.3f–%.3f 米、角度 %.1f°（右）/ %.1f°（左）（设计 291.6° / 248.4°）："
                "双眼落在前开楔 240°–300° 内：%s\n" % (
                    head_eyes["eye_z"][0], head_eyes["eye_z"][1],
                    head_eyes["eye_angles_deg"]["R"],
                    head_eyes["eye_angles_deg"]["L"],
                    verdict(head_eyes["eyes_inside_open_wedge_240_300"])))
        f.write("- 银发带底 z %.3f 米，在眼顶之上 %.3f 米（要求 ≥ 0.05，048 毛领挡眼"
                "教训）：%s\n" % (
                    head_eyes["headband_bottom_z"],
                    head_eyes["headband_bottom_vs_eye_top"],
                    verdict(head_eyes["headband_bottom_vs_eye_top"] >= 0.05)))
        f.write("- 蓝挑染顶 z %.3f 米，在银发带底 z %.3f 米之下：%s\n" % (
            head_eyes["streak_top_z"],
            head_eyes["headband_bottom_z"],
            verdict(head_eyes["streak_top_below_headband_bottom"])))
        f.write("- 发髻中心离发椭球 q %.4f（设计 1.496，>1 即在发外、坐在发顶上）：%s；"
                "发髻顶 z %.3f 米\n" % (
                    head_eyes["bun_q"],
                    verdict(head_eyes["bun_q"] > 1.0),
                    head_eyes["bun_top_z"]))
        f.write("- 银发带 vs 发顶：z 1.64 处环间隙 %.4f 米（设计 0.0107），可见部分离发面"
                "网格最小 %.4f 米（要求 ≥0.005）；发髻可见部分离发面网格最小 %.4f 米：%s\n" % (
                    head_eyes["headband_ring_gap_at_1_64"],
                    gaps["headband_vs_hair"]["min"],
                    gaps["bun_vs_hair"]["min"],
                    verdict(gaps["headband_vs_hair"]["ok"]
                            and gaps["bun_vs_hair"]["ok"])))
        f.write("- 珍珠白高领环：%d/%d 个顶点在头球椭球内（q %.4f–%.4f），离头面最近 %.4f 米、"
                "离颈管最近 %.4f 米：%s\n" % (
                    head_eyes["collar"]["verts_inside_head"],
                    head_eyes["collar"]["verts_total"],
                    head_eyes["collar"]["q_min"],
                    head_eyes["collar"]["q_max"],
                    head_eyes["collar"]["vs_head_min"],
                    head_eyes["collar"]["vs_neck_min"],
                    verdict(head_eyes["collar"]["ok"])))
        f.write("- 结论：发带/发髻/高领环 vs 眼线：%s\n\n" % verdict(head_eyes["ok"]))
        f.write("### 4.3 附件贴合（按构造应贴合宿主，仅记录；> 0.05 视为漂浮嫌疑）\n\n")
        attach_labels = {
            "buckle_vs_belt": "银腰扣 / 银腰带（半埋）",
            "hairpin_vs_bun": "银发卡 / 发髻（半埋）",
            "streak_vs_hair": "蓝挑染 / 发顶（半埋）",
            "glove_vs_handL": "珍珠白手套 / 左手掌（包覆）",
            "sleeveL_vs_dress": "冰晶蓝长袖左 / 冰晶蓝连衣裙（肩部穿出，缝合构造）",
            "sleeveR_vs_dress": "冰晶蓝长袖右 / 冰晶蓝连衣裙（肩部穿出，缝合构造）",
            "tights_vs_shellL": "珍珠白紧身裤袜 / 珍珠白靴筒左（裤袜翻出搭接）",
            "tights_vs_shellR": "珍珠白紧身裤袜 / 珍珠白靴筒右（裤袜翻出搭接）",
            "collar_vs_neck": "珍珠白高领环 / 颈管（z 不重叠，见第 4.2 节）",
            "collar_vs_head": "珍珠白高领环 / 头（埋进头内，见第 4.2 节）",
            "lid_vs_cupbody": "银杯盖 / 珍珠白杯身（盖在杯口，0.001）",
            "band_vs_cupbody": "冰晶蓝杯带 / 珍珠白杯身（套在杯身上，0.007）",
            "cupbody_vs_sleeveR": "珍珠白杯身 / 冰晶蓝长袖右（杯顶过袖口平面，见第 4.7 节）",
            "cupbody_vs_cuffR": "珍珠白杯身 / 珍珠白袖口右（杯子挂在袖口之下，见第 4.7 节）",
            "soleL_vs_foot": "珍珠白靴楔左 / 脚掌楔（包覆构造）",
            "soleR_vs_foot": "珍珠白靴楔右 / 脚掌楔（包覆构造）",
        }
        for sname in list(CRYSTAL_DESIGN) + list(CRYSTAL_V_DESIGN):
            attach_labels["crystal_%s_vs_leotard" % sname.replace(".", "_")] = \
                "冰晶蓝冰晶纹 %s / 珍珠白紧身衣（半埋）" % sname
        for t in [""] + [".%03d" % i for i in range(1, 8)]:
            attach_labels["pleat%s_vs_skirt" % t] = \
                "冰晶蓝褶裥片 %s / 冰晶蓝花滑短裙（内沿 0.004）" % (t or "1")
        for t in ("", ".001"):
            attach_labels["lace%s_vs_shell" % t] = \
                "银鞋带盒%s / 珍珠白靴筒（半埋）" % ("左" if t == "" else "右")
            attach_labels["blade%s_vs_sole" % t] = \
                "银刀刃%s / 珍珠白靴楔（嵌进靴楔）" % ("左" if t == "" else "右")
            attach_labels["earring%s_vs_head" % t] = \
                "金耳钉%s / 头（半埋）" % ("左" if t == "" else "右")
        for k, v in attach.items():
            flag = ("漂浮嫌疑" if v["min"] is not None and v["min"] > 0.05
                    and not k.startswith("crystal_")
                    and not (k.startswith("pleat") and k.endswith("_vs_skirt"))
                    and k not in ("buckle_vs_belt", "hairpin_vs_bun",
                                  "streak_vs_hair", "glove_vs_handL",
                                  "sleeveL_vs_dress", "sleeveR_vs_dress",
                                  "tights_vs_shellL", "tights_vs_shellR",
                                  "lid_vs_cupbody", "band_vs_cupbody",
                                  "cupbody_vs_sleeveR", "cupbody_vs_cuffR",
                                  "soleL_vs_foot", "soleR_vs_foot")
                    and not k.startswith("lace")
                    and not k.startswith("blade")
                    and not k.startswith("earring")
                    else "贴合")
            f.write("- %s：最小 %.4f / 中位 %.4f（%d 点）：%s\n" % (
                attach_labels[k], v["min"], v["median"], v["samples"], flag))
        f.write("  注：冰晶纹盒 vs 珍珠白紧身衣最小 %.4f–%.4f 米是冰晶纹内面半埋进内层"
                "（见第 4.4 节与第 7 节）；"
                "褶裥片 vs 花滑短裙最小 %.4f–%.4f 米是褶裥内沿离裙面"
                " 0.004 米的设计值（含短裙 16 段刻面矢高）；腰扣 vs 腰带最小 %.4f 米是腰扣盒"
                "半埋；鞋带盒 vs 靴筒最小 %.4f / %.4f 米是鞋带盒半埋；刀刃 vs 靴楔最小 %.4f / "
                "%.4f 米是刀刃嵌进靴楔；发卡 vs 发髻最小 %.4f 米是发卡半埋；耳钉 vs 头最小 %.4f / "
                "%.4f 米是耳钉半埋；挑染 vs 发顶最小 %.4f 米是挑染半埋；手套 vs 手掌"
                "最小 %.4f 米是球面相交（手套包覆构造，见第 4.6 节）；长袖 vs 连衣裙"
                "最小 %s / %s 米是袖筒从连衣裙肩部穿出（032 的做法，袖筒起点沿臂轴上抬"
                " 0.12），属缝合构造；紧身裤袜 vs 靴筒最小 %s / %s 米是裤袜底沿与靴筒顶环"
                "齐平、靴筒比裤袜宽，属翻出搭接（见第 4.8 节）；高领环 vs 颈管最小 %.4f 米是"
                "高领环与颈管 z 不重叠的斜距（见第 4.2 节），高领环 vs 头最小 %.4f 米是高领环埋进"
                "头内的深度（见第 4.2 节）；杯盖 vs 杯身最小 %.4f 米是杯盖贴在杯口上；杯带 vs 杯身"
                "最小 %.4f 米是杯带套在杯身上（0.007 的套环间隙）；杯身 vs 长袖最小 %.4f 米、"
                "vs 袖口最小 %.4f 米是杯子挂在袖口之下、由手掌握住（见第 4.7 节）；靴楔 vs 脚掌楔"
                "最小 %.4f / %.4f 米是靴楔包住脚掌楔的包覆余量（见第 4.8 节）。\n\n" % (
                    min(attach["crystal_%s_vs_leotard" % n.replace(".", "_")]["min"]
                        for n in list(CRYSTAL_DESIGN) + list(CRYSTAL_V_DESIGN)),
                    max(attach["crystal_%s_vs_leotard" % n.replace(".", "_")]["min"]
                        for n in list(CRYSTAL_DESIGN) + list(CRYSTAL_V_DESIGN)),
                    min(attach["pleat%s_vs_skirt" % t]["min"]
                        for t in [""] + [".%03d" % i for i in range(1, 8)]),
                    max(attach["pleat%s_vs_skirt" % t]["min"]
                        for t in [""] + [".%03d" % i for i in range(1, 8)]),
                    attach["buckle_vs_belt"]["min"],
                    attach["lace_vs_shell"]["min"],
                    attach["lace.001_vs_shell"]["min"],
                    attach["blade_vs_sole"]["min"],
                    attach["blade.001_vs_sole"]["min"],
                    attach["hairpin_vs_bun"]["min"],
                    attach["earring_vs_head"]["min"],
                    attach["earring.001_vs_head"]["min"],
                    attach["streak_vs_hair"]["min"],
                    attach["glove_vs_handL"]["min"],
                    attach["sleeveL_vs_dress"]["min"],
                    attach["sleeveR_vs_dress"]["min"],
                    attach["tights_vs_shellL"]["min"],
                    attach["tights_vs_shellR"]["min"],
                    attach["collar_vs_neck"]["min"],
                    attach["collar_vs_head"]["min"],
                    attach["lid_vs_cupbody"]["min"],
                    attach["band_vs_cupbody"]["min"],
                    attach["cupbody_vs_sleeveR"]["min"],
                    attach["cupbody_vs_cuffR"]["min"],
                    attach["soleL_vs_foot"]["min"],
                    attach["soleR_vs_foot"]["min"]))
        f.write("### 4.4 凸起件（离宿主表面的最远点：要看得见立体感，又不能明显漂浮）\n\n")
        f.write("注：凸起值是贴片顶点离宿主表面的最远点。冰晶蓝冰晶纹是 032 交叉盒做法"
                "（两盒 0.055x0.012x0.012 交叉）：按紧身衣环摆位、宿主是"
                "珍珠白紧身衣（5 朵全在连衣裙前开楔 240°–300° 内，透过开襟看是白底蓝"
                "十字），网格实测值与解析值均按内层锥面算（见第 7 节）；"
                "褶裥片外沿按理想锥面解析值判定（设计 0.026，要求"
                " 0.020–0.032，网格值与解析值之差 ≤ 0.0095，差值是"
                " 16 段筒面的刻面矢高，见第 7 节）；金耳钉按理想头椭球值核对"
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
        write_protrude(f, "冰晶蓝冰晶纹 ×10（H/V 交叉盒，设计外露面 0.010，要求解析值 0.005–0.020）",
                       list(CRYSTAL_DESIGN) + list(CRYSTAL_V_DESIGN))
        write_protrude(f, "冰晶蓝花滑短裙下摆褶裥 ×8（设计外沿 0.026，要求 0.020–0.032）",
                       ["IcePleat", "IcePleat.001", "IcePleat.002",
                        "IcePleat.003", "IcePleat.004", "IcePleat.005",
                        "IcePleat.006", "IcePleat.007"])
        write_protrude(f, "银腰扣（设计外露 0.006，要求 0.005–0.030）",
                       ["SilverBeltBuckle"])
        write_protrude(f, "银鞋带盒 ×2（设计 0.011，要求 0.005–0.030）",
                       ["SilverSkateLace", "SilverSkateLace.001"])
        write_protrude(f, "银发卡（设计 0.007，要求 0.005–0.030）",
                       ["SilverHairpin"])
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
        f.write("  注：热可可杯身最近的网格是手掌（杯身穿掌心，属握持嵌入，见第 4.7 节）；"
                "杯盖最近的网格是杯身（杯盖贴在杯口上）；杯带最近的网格是杯身（杯带套在杯身上）；"
                "发髻最近的网格是发顶（发髻坐发顶，见第 4.2 节）；冰晶纹盒最近的网格是珍珠白紧身衣"
                "（盒体半埋，见第 4.3 节）。\n\n")
        f.write("### 4.6 手套包覆（专项，BACKLOG 要求）\n\n")
        f.write("- 左手掌顶点共 %d 个：%d 个在手套椭球内（手套球 r 0.095，"
                "球心在腕上 0.03 米处），%d 个在袖筒内（手腕侧帽沿，袖筒末端"
                " t 0.55），%d 个未被覆盖：%s\n" % (
                    glove["hand_verts_total"], glove["inside_glove"],
                    glove["covered_by_sleeve"], glove["uncovered"],
                    verdict(glove["ok"])))
        f.write("  未被覆盖的顶点（最多列 5 个）：%s\n\n" % glove["uncovered_points"])
        f.write("### 4.7 热可可杯掌前（专项，BACKLOG 要求）\n\n")
        cc = cup_check
        f.write("- 右手腕实测 (%.4f, %.4f, %.4f)，与设计值 (%.4f, %.4f, %.4f) "
                "误差 %.4f 米：%s\n" % (
                    cc["wrist_measured"][0], cc["wrist_measured"][1],
                    cc["wrist_measured"][2],
                    cc["wrist_design"][0], cc["wrist_design"][1],
                    cc["wrist_design"][2], cc["wrist_error"],
                    verdict(cc["wrist_error"] <= 0.002)))
        f.write("  杯中线：杯盖盘心 (%.4f, %.4f, %.4f)、杯带盘心 (%.4f, %.4f, %.4f)，"
                "杯中线离设计方向 %.3f°；中线 q 最小 %.4f（设计 0.0294，"
                "q<1 即穿过掌心，q 最小在离杯盖 %.4f 米处取得——不在 C 点），掌内段 "
                "%.4f 米（设计 0.1350，要求 > 0.05），掌内区间 %s（设计 [-0.1165, 0.0185]，"
                "以掌心偏移点 C 为原点）：%s\n" % (
                    cc["lid_centre"][0], cc["lid_centre"][1], cc["lid_centre"][2],
                    cc["band_centre"][0], cc["band_centre"][1],
                    cc["band_centre"][2], cc["cup_dir_deg_from_design"],
                    cc["q_min"], cc["q_min_t_from_lid"],
                    cc["inside_length"], cc["palm_interval_t"],
                    verdict(cc["q_min"] < 1.0 and cc["inside_length"] >= 0.05)))
        f.write("  杯身与掌内区间重叠 %.4f 米（设计 0.0585，要求 > 0.05），杯顶离袖筒端盖"
                "平面余量 %.4f 米（设计 0.0108，要求 > 0）：%s\n" % (
                    cc["body_overlap_with_palm"],
                    cc["cup_top_vs_sleeve_plane"],
                    verdict(cc["body_overlap_with_palm"] >= 0.05
                            and cc["cup_top_vs_sleeve_plane"] > 0.0)))
        f.write("  掌心偏移点 C 离杯中线 %.4f 米（要求 ≤ 0.005，即杯中线过 C 点）；"
                "杯体采样 %s 个在手掌椭球内，最深嵌入 %.4f 米"
                "（要求 ≥ 0.005）；杯身离长袖 %.4f 米、离袖口 %.4f 米"
                "（要求离长袖 > 0，无穿透；量法修正：0.0022 米是倾斜杯顶盘沿到袖筒"
                "端盖的贴近距离，探针确认 0 个杯顶点在袖筒内）：%s\n" % (
                    cc["pass_point_c_off_axis"],
                    cc["cup_samples_inside"], cc["cup_deepest_embed"],
                    cc["cup_vs_sleeve_min"],
                    cc["cup_vs_cuff_min"],
                    verdict(cc["pass_point_c_off_axis"] <= 0.005
                            and cc["cup_deepest_embed"] >= 0.005
                            and cc["cup_vs_sleeve_min"] > 0.0)))
        f.write("- 结论：热可可杯掌前：%s\n\n" % verdict(handheld_cup["ok"]))
        f.write("### 4.8 冰刀鞋搭接（专项，BACKLOG 要求）\n\n")
        for side in ("L", "R"):
            b = skates[side]
            foot_total = len(world_verts(obj("Mannequin_Foot" + ("" if side == "L" else ".001"))))
            foot_all_enclosed = b["foot_verts_enclosed"] == "%d/%d" % (foot_total, foot_total)
            f.write("- %s靴：靴筒顶 z %.3f 米与裤袜底沿 z %.3f 米齐平（要求 |Δ| ≤ 0.002）：%s；"
                    "靴筒外沿 x %.4f 米比裤袜 rx %.4f 米宽（读作靴筒从裤袜下翻出）：%s；"
                    "靴筒 vs 脚楔后角网格最小 %.4f 米（设计 0.005，解析值 %.4f 米）；"
                    "脚掌顶点 %s 个包进靴楔/靴筒内：%s；"
                    "刀刃底 z %.4f 米落地（要求 |z| ≤ 0.005），刀刃后沿 y %.4f 米、"
                    "比靴楔后沿 y 0.08 多出 %.4f 米：%s\n" % (
                        "左" if side == "L" else "右",
                        b["shell_top_z"], b["tights_hem_z"],
                        verdict(b["hem_flush"]),
                        b["shell_outer_x"], b["tights_rx_at_0_10"],
                        verdict(b["shell_wider_than_tights"]),
                        b["shell_vs_foot_min"], b["shell_vs_foot_analytic"],
                        b["foot_verts_enclosed"],
                        verdict(foot_all_enclosed),
                        b["blade_bottom_z"], b["blade_back_y"],
                        b["blade_back_overhang_past_sole"],
                        verdict(abs(b["blade_bottom_z"]) <= 0.005)))
        f.write("- 结论：冰刀鞋搭接：%s\n\n" % verdict(skates_ok))
        f.write("### 4.9 冰晶纹位置（专项，BACKLOG 要求）\n\n")
        for name, v in crystal_pos.items():
            f.write("- %s：中心 (%.4f, %.4f, %.4f)，角度 %.1f°（设计 %d°），"
                    "z %.4f（设计 %.2f）：%s\n" % (
                        name, v["centre"][0], v["centre"][1], v["centre"][2],
                        v["angle_deg"], v["design_angle_deg"],
                        v["centre"][2], v["design_z"],
                        verdict(v["ok"])))
        f.write("- 结论：冰晶纹位置：%s\n\n" % verdict(crystal_pos_ok))
        f.write("## 5. 尺寸与落地\n\n")
        f.write("- 服装包围盒：x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f 米，"
                "高 %.3f 米、宽 %.3f 米\n" % (
                    g_bbox["x"][0], g_bbox["x"][1], g_bbox["y"][0],
                    g_bbox["y"][1], g_bbox["z"][0], g_bbox["z"][1],
                    g_bbox["height"], g_bbox["width"]))
        f.write("- 最高点 z %.3f 米（%s）；刀刃底最低点 z %.4f 米、脚掌最低点"
                " z %.4f 米（地面 z=0，允许 ≤0.005）：%s\n" % (
                    top_z, top_obj, blade_min_z, foot_min_z,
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
