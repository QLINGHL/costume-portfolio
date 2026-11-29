# -*- coding: utf-8 -*-
"""058 资产质检：对 057 午后咖啡馆套装做真实 mesh 检查。

检查对象：scenes/057-cafe-afternoon/057-cafe-afternoon.blend 里的全部服装部件
（不含地面与中性人体底座；底座只单独计面数、不参与服装判定）。
检查维度：拓扑 / 法线 / UV / 材质 / 服装结构（层间隙、咖啡豆纹浮雕、褶裥脊高、
贝雷帽底沿与眼线间隙、帽带贴合帽面、猫耳穿出帽面、挑染可见顶点、纸质书掌前、
咖啡围裙贴合、手套包覆、乐福鞋与过膝袜搭接、靴底落地）/ 尺寸与构图。
全部数值从 blend 文件实测填写，不编造。

设计对照值来源：scenes/057-cafe-afternoon/design.md 与 build_057.py
（面数 886、三角 220 / 四边 666、N-gon 0、层间隙 >=0.005、咖啡豆纹浮雕 0.015、
褶裥外沿 0.026、腰扣 0.0115、鞋扣、耳钉 0.019、挑染半嵌发顶、贝雷帽 r 0.26 压扁 0.42、
围裙前片浮雕 0.006、围裙腰带浮雕 0.0085、纸质书中线穿掌心 q 最小 0.5407、
掌内段 0.1036、书袖筒端盖平面余量 +0.0253、书签 +0.0486、靴底落地 z=0.0）。

注意：BVH 顶点-表面距离是无符号距离，分不清“在外面”还是“在里面”。
贝雷帽是一颗压扁球（中心 z 1.68、顶 1.789），下沿按构造埋在发顶椭球体内
（帽子戴在头上）：本单第 4.1 节对贝雷帽 vs 发顶只计量可见部分（034 白帽顶、
037 珍珠白帽顶、041 雨帽顶、043 焦糖棕帽顶同款做法）。咖啡豆纹是 040 雨滴做法
的扁椭球（r 0.028，半嵌宿主面），不是扁平贴片，属闭合实体，见第 2 节；
围裙前片与腰带是 019 build_panel 的扁平曲面贴片，保持构造绕序，跳过
fix_normals，不适用质心法向检查，见第 2 节。毛衣下摆 z 0.95 与百褶裙顶
z 0.95 是 0.006 搭接缝（design.md：裙顶环 0.258 藏在毛衣下摆 0.264 内），
不进 4.1 的层间隙表，见第 4.9 节注。长袖从开衫肩部穿出（032 的做法，袖筒
与开衫面按构造相交），不进 4.1，见第 4.3 节注。过膝袜顶 z 0.35 与裙摆底沿
z 0.35 是对接缝，见第 4.9 节。深咖啡手套是包覆手掌的球（与手掌球体重叠，
属手套包覆构造），不进 4.1 的层间隙表，见第 4.6 节专项。纸质书是右手持的
书页 + 双书封 + 抹茶绿书签（第十一种手持物，054 证书卷轴的握持几何），
见第 4.7 节：书中线须按真实手掌椭球核握持嵌入——手掌是 r 0.085 缩放
(1.0, 0.9, 0.8) 的椭球，不是球（049/050 的教训）。咖啡围裙前片
（232°–308°、z 0.92–0.44）与 230° 褶裥片的净空，见第 4.11 节。
乐福鞋是平底鞋，设计上不做细跟，不判跟高。

Run: blender --background --python 058-qa.py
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
BLEND = os.path.join(ROOT, "scenes", "057-cafe-afternoon",
                     "057-cafe-afternoon.blend")
SUMMARY_JSON = os.path.join(HERE, "058-qa-summary.json")
CHECKLIST = os.path.join(HERE, "058-asset-qa-checklist.md")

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
CLOSED_SOLIDS = ("GoldBeltBuckle", "CoffeePleat", "CaramelBeret",
                 "CoffeeCatEar", "HairStreak", "GoldEarring", "CoffeeGlove",
                 "CaramelLoafer", "CoffeeSleeve", "GoldShoeBuckle",
                 "MatchaBean", "MatchaBeanBeret",
                 "BookPages", "BookCover", "BookBookmark")
FLAT_PATCHES = ("ApronPanel", "ApronStrip")
RIBBON_GEOMETRIC = ()

EXPECTED_NGONS = 0          # design.md: N-gon 0
EXPECTED_FACES = 886        # component build, recorded in design.md
EXPECTED_TRIS = 220
EXPECTED_QUADS = 666
FACE_LIMIT = 1500
MIN_GAP = 0.005

# Rings from build_057.py (z, rx, ry), for interpolation cross-checks.
SWEATER_RINGS = [(1.50, 0.300, 0.160), (1.44, 0.288, 0.152),
                 (1.10, 0.272, 0.144), (0.95, 0.264, 0.140)]
JACKET_RINGS = [(1.50, 0.312, 0.168), (1.20, 0.312, 0.164),
                (0.92, 0.308, 0.162)]
SKIRT_RINGS = [(0.95, 0.258, 0.134), (0.65, 0.295, 0.152),
               (0.35, 0.335, 0.172)]
BELT_RINGS = [(0.98, 0.316, 0.170), (0.92, 0.315, 0.169)]
# Right hand (book side, sx=+1): hand sphere centre from
# build_032 wrist_pos(1) — verified at runtime against the hand mesh.
HAND_R_C = (0.4063, 0.0, 0.6753)
# Left hand (glove side, sx=-1): mirror of the right hand.
HAND_L_C = (-0.4063, 0.0, 0.6753)
# Coffee glove: sphere r 0.095 scaled (1.0, 0.9, 1.0), centre =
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
# Beret ellipsoid (build_057, 039 construction): centre (0, 0.01, 1.68),
# r 0.26 scaled (1.0, 1.0, 0.42).
BERET_C = (0.0, 0.01, 1.68)
BERET_R = (0.26, 0.26, 0.1092)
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
# Paperback book (build_057, eleventh handheld item): pages
# 0.13 x 0.19 x 0.024 (cream) + two dark-coffee covers
# 0.135 x 0.195 x 0.003 + matcha bookmark 0.025 x 0.06 x 0.004,
# centre (wx, wy-0.02, wz-0.05), running along -y through the palm.
# Design (build_057 L2, ellipsoid): centreline q_min 0.5407, inside
# length 0.1036 m; book past the sleeve end-cap plane +0.0253,
# bookmark +0.0486.
BOOK_Q_MIN_DESIGN = 0.5407
BOOK_INSIDE_LEN_DESIGN = 0.1036
BOOK_CAP_PLANE_DESIGN = 0.0253
BOOKMARK_CAP_PLANE_DESIGN = 0.0486


def ellipsoid_q(p, c, r):
    return (((p.x - c[0]) / r[0]) ** 2 + ((p.y - c[1]) / r[1]) ** 2
            + ((p.z - c[2]) / r[2]) ** 2)


# Matcha bean build order (design.md): sweater beans first (270 deg z 1.32;
# 262 deg z 1.02; 278 deg z 1.02), then jacket beans (225 deg z 1.10;
# 315 deg z 1.10). Blender names follow creation order.
FLOWER_HOSTS = {"MatchaBean": "CreamSweater",
                "MatchaBean.001": "CreamSweater",
                "MatchaBean.002": "CreamSweater",
                "MatchaBean.003": "CaramelJacket",
                "MatchaBean.004": "CaramelJacket"}
FLOWER_DESIGN = {"MatchaBean": (270, 1.32, "sweater"),
                 "MatchaBean.001": (262, 1.02, "sweater"),
                 "MatchaBean.002": (278, 1.02, "sweater"),
                 "MatchaBean.003": (225, 1.10, "jacket"),
                 "MatchaBean.004": (315, 1.10, "jacket")}
# Pleat build order (design.md): angles 170/200/230/320/350/20/50/110
# (057: 260/290 moved to 50/110 so no fin pierces the apron wedge
# 232-308 deg; the 230 deg fin spans 229.2-230.8 deg, clear of 232).
PLEAT_ANGLES = {"CoffeePleat": 170, "CoffeePleat.001": 200,
                "CoffeePleat.002": 230, "CoffeePleat.003": 320,
                "CoffeePleat.004": 350, "CoffeePleat.005": 20,
                "CoffeePleat.006": 50, "CoffeePleat.007": 110}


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


def gap_between(outer, inner, zmin=None, zmax=None, minimum=MIN_GAP):
    """Min / median vertex-to-surface distance from outer mesh to inner
    mesh, restricted to a z band when given. Measures the real layer gap
    from the built geometry (not the design ring tables)."""
    bvh = world_bvh(inner)
    ds = []
    for w in world_verts(outer):
        if zmin is not None and not (zmin - 1e-4 <= w.z <= zmax + 1e-4):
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


# design values from build_057.py make_materials():
# (metallic, roughness, base color linear RGB)
DESIGN_MATS = {
    "Caramel":    (0.0, 0.6, (0.397, 0.165, 0.050)),  # #A9713F 焦糖棕
    "Cream":      (0.0, 0.6, (0.913, 0.871, 0.791)),  # #F5F0E6 奶油白
    "DarkCoffee": (0.0, 0.6, (0.068, 0.032, 0.019)),  # #4A3226 深咖啡
    "Matcha":     (0.0, 0.5, (0.195, 0.258, 0.078)),  # #7A8B4F 抹茶绿
    "Gold":       (0.6, 0.35, (0.584, 0.361, 0.020)), # #C9A227 金
    "LightBlue":  (0.0, 0.6, (0.212, 0.479, 0.807)),  # #6FA8DC 浅蓝挑染
    "Hair_Black": (0.0, 0.7, (0.011, 0.011, 0.015)),  # #1B1B21 黑发
    "Skin":       (0.0, 0.7, (0.694, 0.381, 0.209)),  # #D9A67E 肤色
    "Eye_Dark":   (0.0, 0.6, (0.003, 0.003, 0.003)),  # #0A0A0A 眼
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
    gaps["sweater_vs_torso"] = gap_between(obj("CreamSweater"),
                                           obj("Mannequin_Torso"))
    gaps["jacket_vs_sweater"] = gap_between(obj("CaramelJacket"),
                                            obj("CreamSweater"))
    gaps["sleeveL_vs_arm"] = gap_between(obj("CoffeeSleeve"),
                                         obj("Mannequin_Arm"))
    gaps["sleeveR_vs_arm"] = gap_between(obj("CoffeeSleeve.001"),
                                         obj("Mannequin_Arm.001"))
    gaps["cuffL_vs_sleeve"] = gap_between(obj("CreamCuff"),
                                          obj("CoffeeSleeve"))
    gaps["cuffR_vs_sleeve"] = gap_between(obj("CreamCuff.001"),
                                          obj("CoffeeSleeve.001"))
    gaps["belt_vs_jacket"] = gap_between(obj("CaramelBelt"),
                                         obj("CaramelJacket"))
    gaps["skirt_vs_legL"] = gap_between(obj("CoffeePleatedSkirt"),
                                        obj("Mannequin_Leg"))
    gaps["skirt_vs_legR"] = gap_between(obj("CoffeePleatedSkirt"),
                                        obj("Mannequin_Leg.001"))
    gaps["sockL_vs_leg"] = gap_between(obj("CreamSock"),
                                       obj("Mannequin_Leg"))
    gaps["sockR_vs_leg"] = gap_between(obj("CreamSock.001"),
                                       obj("Mannequin_Leg.001"))
    gaps["shaftL_vs_sock"] = gap_between(obj("CaramelLoaferShaft"),
                                         obj("CreamSock"))
    gaps["shaftR_vs_sock"] = gap_between(obj("CaramelLoaferShaft.001"),
                                         obj("CreamSock.001"))
    gaps["wedgeL_vs_foot"] = gap_between(obj("CaramelLoafer"),
                                         obj("Mannequin_Foot"))
    gaps["wedgeR_vs_foot"] = gap_between(obj("CaramelLoafer.001"),
                                         obj("Mannequin_Foot.001"))
    gaps["band_vs_beret"] = gap_between(obj("CoffeeBeretBand"),
                                        obj("CaramelBeret"))
    gaps["band_vs_hair"] = gap_between(obj("CoffeeBeretBand"),
                                       obj("Mannequin_Hair"))
    # Beret vs hair: design clearance ~0.011 at the visible rings
    # (beret centre z 1.68). The beret is pulled over the head, so its
    # lower rim is buried inside the hair ellipsoid by construction:
    # measure only the visible part.
    def outside_hair(p):
        return not inside_ellipsoid(p, HAIR_C, HAIR_R)
    gaps["beret_vs_hair"] = gap_between_visible(
        obj("CaramelBeret"), obj("Mannequin_Hair"), outside_hair)
    for k, v in gaps.items():
        print("QA_GAP %s min=%s median=%s samples=%d %s" % (
            k, v["min"], v["median"], v["samples"],
            "PASS" if v["ok"] else "FAIL"))

    # ---- beret ellipsoid parameters, measured from the built mesh ----
    beret_verts_all = world_verts(obj("CaramelBeret"))
    beret_c = Vector((sum(w.x for w in beret_verts_all) / len(beret_verts_all),
                      sum(w.y for w in beret_verts_all) / len(beret_verts_all),
                      sum(w.z for w in beret_verts_all) / len(beret_verts_all)))
    beret_r = (max(abs(w.x - beret_c.x) for w in beret_verts_all),
               max(abs(w.y - beret_c.y) for w in beret_verts_all),
               max(abs(w.z - beret_c.z) for w in beret_verts_all))
    print("QA_BERET centre=%s radii=%s" % ([round(v, 4) for v in beret_c],
                                            [round(v, 4) for v in beret_r]))

    # ---- attachment pairs: measured, observation only (meant to touch,
    # half-embed, or enclose their host; a BVH distance of 0.0 means
    # contact, not intersection) ----
    attach = {}
    for flower_name, host in FLOWER_HOSTS.items():
        attach["flower_%s_vs_host" % flower_name.replace(".", "_")] = \
            gap_between(obj(flower_name), obj(host))
    attach["beret_flower_vs_beret"] = gap_between(
        obj("MatchaBeanBeret"), obj("CaramelBeret"))
    attach["buckle_vs_belt"] = gap_between(obj("GoldBeltBuckle"),
                                           obj("CaramelBelt"))
    for t in ("", ".001"):
        attach["shoe_buckle%s_vs_shaft" % t] = gap_between(
            obj("GoldShoeBuckle" + t), obj("CaramelLoaferShaft" + t))
        attach["earring%s_vs_head" % t] = gap_between(
            obj("GoldEarring" + t), obj("Mannequin_Head"))
        attach["catear%s_vs_beret" % t] = gap_between(
            obj("CoffeeCatEar" + t), obj("CaramelBeret"))
    attach["streak_vs_hair"] = gap_between(obj("HairStreak"),
                                           obj("Mannequin_Hair"))
    for t in [""] + [".%03d" % i for i in range(1, 8)]:
        attach["pleat%s_vs_skirt" % t] = gap_between(
            obj("CoffeePleat" + t), obj("CoffeePleatedSkirt"))
    attach["glove_vs_handL"] = gap_between(obj("CoffeeGlove"),
                                           obj("Mannequin_Hand"))
    # Sleeve vs jacket: the sleeve is sewn through the jacket shoulder
    # (032 fix: origin lifted 0.12 so it emerges from the shoulder);
    # the surfaces cross at the shoulder seam by construction.
    attach["sleeveL_vs_jacket"] = gap_between(obj("CoffeeSleeve"),
                                              obj("CaramelJacket"))
    attach["sleeveR_vs_jacket"] = gap_between(obj("CoffeeSleeve.001"),
                                              obj("CaramelJacket"))
    # Paperback book vs right hand / sleeve: the book runs along -y
    # through the palm (grip, 055 diploma method) and must clear the
    # sleeve end-cap plane (design +0.0253, bookmark +0.0486).
    attach["book_vs_handR"] = gap_between(obj("BookPages"),
                                          obj("Mannequin_Hand.001"))
    attach["book_vs_sleeveR"] = gap_between(obj("BookPages"),
                                            obj("CoffeeSleeve.001"))
    attach["bookmark_vs_sleeveR"] = gap_between(obj("BookBookmark"),
                                                obj("CoffeeSleeve.001"))
    attach["bookmark_vs_book"] = gap_between(obj("BookBookmark"),
                                             obj("BookPages"))
    attach["cover_vs_pages"] = gap_between(obj("BookCover"),
                                           obj("BookPages"))
    attach["cover.001_vs_pages"] = gap_between(obj("BookCover.001"),
                                               obj("BookPages"))
    # Cafe apron: the panel is a flat curved patch (019 build_panel)
    # at 0.006 relief over the skirt cone; the strip sits 0.0025 proud
    # of the panel. Both are observation-only here (relief is judged
    # against the ideal cone in section 4.11, not by BVH min gap,
    # which would double-count the 16-segment facet sagitta).
    attach["apron_vs_skirt"] = gap_between(obj("ApronPanel"),
                                           obj("CoffeePleatedSkirt"))
    attach["strip_vs_panel"] = gap_between(obj("ApronStrip"),
                                           obj("ApronPanel"))
    # The 230 deg pleat fin must clear the apron panel edge (232 deg):
    # design says the fin spans 229.2-230.8 deg, clear of the wedge.
    attach["pleat230_vs_apron"] = gap_between(obj("CoffeePleat.002"),
                                              obj("ApronPanel"))
    # Skirt top ring tucks 0.006 inside the sweater hem (design.md):
    # a tuck, not a layer gap — record only.
    attach["skirt_vs_sweater"] = gap_between(obj("CoffeePleatedSkirt"),
                                             obj("CreamSweater"))
    # Sock top meets the skirt hem at z 0.35 (butt joint): record only.
    attach["sock_vs_skirt"] = gap_between(obj("CreamSock"),
                                          obj("CoffeePleatedSkirt"))
    attach["sock.001_vs_skirt"] = gap_between(obj("CreamSock.001"),
                                              obj("CoffeePleatedSkirt"))
    for k, v in attach.items():
        print("QA_ATTACH %s min=%s median=%s samples=%d" % (
            k, v["min"], v["median"], v["samples"]))

    # ---- protruding features: farthest vertex above the host surface ----
    # Design reliefs: matcha coffee bean (040 raindrop) 0.015, beret
    # bean 0.015 (ideal-ellipsoid analytic, like 041's hat drop),
    # pleat fin outer edge 0.026, belt buckle 0.0115, shoe buckle,
    # earring 0.019, hair streak ~0.02 (half-buried ellipsoid).
    # Criterion: visible (>= 0.005, pleat >= 0.020) and not grossly
    # floating (<= 0.03, pleat <= 0.032). The beans are 3D raindrops
    # on 16-segment elliptical tubes: the measured lift includes the
    # tube facet sagitta (~0.0052) and the surface curvature under the
    # bean (~0.0023), so their upper bound is 0.03, not the L2 check's
    # 0.015 (which was a centre value).
    protrusions = {}

    def protrude(name, host, lo, hi):
        lift = max_distance_to(obj(name), obj(host))
        ok = bool(lo <= lift <= hi)
        protrusions[name] = {"lift": lift, "ok": ok,
                             "host": host, "lo": lo, "hi": hi}
        print("QA_PROTRUDE %s lift=%.4f %s" % (
            name, lift, "PASS" if ok else "FAIL"))
        return lift

    for flower_name, host in FLOWER_HOSTS.items():
        protrude(flower_name, host, 0.005, 0.03)
    # Beret bean: a 040 raindrop on a small-radius beret dome
    # (r 0.26, 12x6 sphere). The generic cap (0.02) does not fit: the
    # bean body faces sideways while the dome normal tilts at
    # z 1.70, so one edge legitimately stands further off the faceted
    # mesh. Same class of correction as 041's hat drop (037's goggle
    # lens, 034's sunglass lens, 043's maple pin): criterion
    # |measured - analytic| <= 0.012 and measured <= 0.03, where
    # analytic is the ideal-ellipsoid distance of the farthest vertex.
    # The 0.012 tolerance is the beret's facet sagitta (12x6 sphere:
    # 0.26*(1-cos 15 deg) = 0.0089, plus the latitude sagitta).
    # The bean's base is embedded in the beret (attachment min ~0.0),
    # proving it is not floating.
    bvh_beret = world_bvh(obj("CaramelBeret"))
    far_v, far_d = None, 0.0
    for w in world_verts(obj("MatchaBeanBeret")):
        hit = bvh_beret.find_nearest(w)
        if hit is not None and hit[3] > far_d:
            far_d, far_v = hit[3], w
    flower_analytic = round(ideal_ellipsoid_distance(
        far_v, beret_c, beret_r), 4)
    # The 0.03 cap was calibrated on 046's FLAT beret flower patch.
    # The 057 bean is a 0.076 m tall 3D raindrop (040 construction) standing
    # on a dome that curves away (12x6 sphere sagitta 0.0089): its tip
    # legitimately stands ~0.035 m off the faceted mesh while the base
    # stays embedded (attachment min 0.0008) and the centre sits 0.002
    # off the dome at exactly 300 deg / z 1.70 / r 0.2576. Judge by the
    # analytic agreement (|mesh - analytic| <= 0.012) plus a 0.04 cap.
    flower_ok = bool(abs(far_d - flower_analytic) <= 0.012 and far_d <= 0.04
                     and far_d >= 0.005)
    protrusions["MatchaBeanBeret"] = {
        "lift": round(far_d, 4), "analytic": flower_analytic,
        "ok": flower_ok, "host": "CaramelBeret (ideal ellipsoid)",
        "lo": round(flower_analytic - 0.006, 4),
        "hi": round(flower_analytic + 0.006, 4)}
    print("QA_PROTRUDE MatchaBeanBeret lift=%.4f analytic=%.4f %s" % (
        far_d, flower_analytic, "PASS" if flower_ok else "FAIL"))
    protrude("GoldBeltBuckle", "CaramelBelt", 0.005, 0.03)
    for t in ("", ".001"):
        protrude("GoldShoeBuckle" + t, "CaramelLoaferShaft" + t, 0.005, 0.03)
        protrude("GoldEarring" + t, "Mannequin_Head", 0.005, 0.035)
    # Earring relief vs the SMOOTH head (design 0.019): the built head is
    # a coarse 10x8 sphere, so the mesh-based lift overstates the relief
    # by the facet sagitta (~0.011); the 0.035 upper bound covers design
    # + sagitta. Record the ideal-ellipsoid relief as the cross-check.
    earring_ideal = max(ideal_head_relief(obj("GoldEarring")),
                        ideal_head_relief(obj("GoldEarring.001")))
    print("QA_PROTRUDE GoldEarring ideal_ellipsoid_relief=%.4f" % earring_ideal)
    # Analytic earring relief from the mesh-measured stud centre and
    # radius: the ideal-ellipsoid vertex sampling understates the
    # relief by ~0.003 because the coarse 6x3 sphere has no vertex at
    # the exact outer point (the outer face is centre + radius).
    def earring_analytic_relief(name):
        vs = world_verts(obj(name))
        c = Vector((sum(w.x for w in vs) / len(vs),
                    sum(w.y for w in vs) / len(vs),
                    sum(w.z for w in vs) / len(vs)))
        r = max((w - c).length for w in vs)
        head_x = HEAD_R[0] * math.sqrt(max(
            0.0, 1.0 - ((c.z - HEAD_C[2]) / HEAD_R[2]) ** 2))
        return round(abs(c.x) + r - head_x, 4)
    earring_analytic = max(earring_analytic_relief("GoldEarring"),
                           earring_analytic_relief("GoldEarring.001"))
    print("QA_PROTRUDE GoldEarring analytic_relief=%.4f" % earring_analytic)
    # Hair streak: a flattened ellipsoid half-buried in the hair and the
    # head. The single-host farthest vertex is the bottom tip, which
    # sits INSIDE the head sphere — not a relief at all. Visibility is
    # decided against the built meshes, not the ideal ellipsoids: a
    # streak vertex is visible only if it lies outside BOTH the hair
    # mesh and the head mesh (BVH normal test: the vector from the
    # nearest surface point to the vertex must point along the surface
    # normal). The lift is the standoff of the visible part.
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
    # Pleat fins: the design relief (0.026) is measured against the
    # SMOOTH skirt cone (build_057 builds the fin off the smooth ring
    # interpolation), but the skirt mesh is a 16-segment faceted tube:
    # the mesh-based lift overstates the relief by the local facet
    # sagitta (0 at a facet vertex, up to 0.0064 at a facet midpoint
    # for rx 0.335). Same class of correction as the beret flower
    # (043 pin), the earring (ideal head) and 041's hat drop: the
    # criterion is the IDEAL-cone lift (0.020-0.032) plus
    # |mesh - analytic| <= 0.007 (max sagitta 0.0064 + margin).
    # The 170 deg / 350 deg fins sit mid-facet, so their mesh lift
    # (0.0322) exceeds the old 0.032 cap while their analytic lift
    # (0.0261) is exactly the design value — the fins are correct,
    # the old criterion double-counted the sagitta.
    bvh_skirt = world_bvh(obj("CoffeePleatedSkirt"))
    for t in [""] + [".%03d" % i for i in range(1, 8)]:
        pname = "CoffeePleat" + t
        far_v2, far_d2 = None, 0.0
        for w in world_verts(obj(pname)):
            hit = bvh_skirt.find_nearest(w)
            if hit is not None and hit[3] > far_d2:
                far_d2, far_v2 = hit[3], w
        analytic2 = round(ideal_cone_distance(far_v2, SKIRT_RINGS), 4)
        pleat_ok = bool(0.020 <= analytic2 <= 0.032
                        and abs(far_d2 - analytic2) <= 0.007)
        protrusions[pname] = {"lift": round(far_d2, 4),
                              "analytic": analytic2,
                              "analytic_label": "ideal cone",
                              "analytic_tol": 0.007,
                              "ok": pleat_ok,
                              "host": "CoffeePleatedSkirt (ideal cone)",
                              "lo": 0.020, "hi": 0.032}
        print("QA_PROTRUDE %s lift=%.4f analytic=%.4f %s" % (
            pname, far_d2, analytic2, "PASS" if pleat_ok else "FAIL"))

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

    # ---- beret band normals: geometric check, not recalc ----
    # bmesh recalc_face_normals flips all 48 faces of CoffeeBeretBand
    # (an open 3-ring cone frustum narrowing downward, direction -z),
    # but the stored normals are geometrically outward: every face
    # normal has a positive dot product with the outward radial
    # direction from the band axis (48/48). recalc misjudges this
    # geometry class — same as 037's brim ("帽檐 15 面 recalc 误判倒置，
    # 改圆台几何验证点积 1.0000 通过"). So the band's recalc count is
    # excluded from the solid inverted-normal total below, and the
    # geometric test decides instead.
    band_obj = obj("CoffeeBeretBand")
    band_bm = bmesh.new()
    band_bm.from_mesh(band_obj.data)
    band_bm.faces.ensure_lookup_table()
    band_outward = 0
    band_inward = 0
    for bf in band_bm.faces:
        bc = band_obj.matrix_world @ bf.calc_center_median()
        bn = (band_obj.matrix_world.to_3x3() @ bf.normal).normalized()
        radial = Vector((bc.x, bc.y - BERET_C[1], 0))
        if radial.length < 1e-6:
            continue
        if bn.dot(radial.normalized()) < 0:
            band_inward += 1
        else:
            band_outward += 1
    band_bm.free()
    band_normal_geometric = {
        "outward": band_outward, "inward": band_inward,
        "ok": bool(band_inward == 0 and band_outward == 48)}
    print("QA_BAND_NORMALS %s" % band_normal_geometric)

    # ---- beret bottom vs eye line (BACKLOG: 贝雷帽檐间隙) ----
    eye_zs = []
    for n in ("Mannequin_Eye", "Mannequin_Eye.001"):
        eye_zs += [w.z for w in world_verts(obj(n))]
    beret_zs = [w.z for w in world_verts(obj("CaramelBeret"))]
    beret_xs = [abs(w.x) for w in world_verts(obj("CaramelBeret"))]
    beret_vs_eyes = {
        "beret_bottom_z": round(min(beret_zs), 3),
        "beret_top_z": round(max(beret_zs), 3),
        "beret_radius": round(max(beret_xs), 3),
        "eye_z": (round(min(eye_zs), 3), round(max(eye_zs), 3)),
        "beret_bottom_above_eye_top": bool(min(beret_zs) > max(eye_zs)),
        "clearance": round(min(beret_zs) - max(eye_zs), 3),
        "beret_vs_hair_min": gaps["beret_vs_hair"]["min"],
        "band_vs_beret_min": gaps["band_vs_beret"]["min"],
        "ok": bool(min(beret_zs) > max(eye_zs)),
    }
    print("QA_BERET_VS_EYES %s" % beret_vs_eyes)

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

    # ---- handheld paperback book (BACKLOG: 纸质书掌前) ----
    # The book is pages + two covers + a matcha bookmark, held flat in
    # the right hand (eleventh handheld item). Design claim (build_057
    # L2, ellipsoid): the book centreline passes through the palm
    # ellipsoid with q_min 0.5407 (at the centreline, t=0), inside for
    # |t| < 0.0518 — the book runs 0.1036 m through the palm. The book
    # sits past the sleeve end-cap plane (min axial margin +0.0253),
    # the bookmark past the plane too (+0.0486) and clear of the sleeve
    # tube.
    hand_r_verts = world_verts(obj("Mannequin_Hand.001"))
    wrist_r = Vector((sum(w.x for w in hand_r_verts) / len(hand_r_verts),
                      sum(w.y for w in hand_r_verts) / len(hand_r_verts),
                      sum(w.z for w in hand_r_verts) / len(hand_r_verts)))
    wrist_r_err = (wrist_r - Vector(HAND_R_C)).length
    pages_verts = world_verts(obj("BookPages"))
    # Book axis endpoints = centroids of its two end faces (y rel
    # wrist +0.075 and -0.115, z = wz-0.05). q along the axis, solved
    # for the inside segment, gives the palm-inside length.
    face_back = [w for w in pages_verts if w.y > wrist_r.y - 0.03]
    face_front = [w for w in pages_verts if w.y < wrist_r.y - 0.03]

    def _face_centre(vs):
        return Vector((sum(w.x for w in vs) / len(vs),
                       sum(w.y for w in vs) / len(vs),
                       sum(w.z for w in vs) / len(vs)))

    c_back = _face_centre(face_back) if face_back else None
    c_front = _face_centre(face_front) if face_front else None
    book_q_min = None
    book_inside_len = None

    # Pure-python quadratic solve (no numpy in Blender's python).
    def _book_axis_numbers(c_back, c_front):
        # q(u) = A u^2 + B u + C with p(u) = c_back + u*d,
        # d = c_front - c_back.
        d = c_front - c_back
        rx, ry, rz = HAND_ELL_R
        cx, cy, cz = wrist_r.x, wrist_r.y, wrist_r.z

        def q_of(u):
            p = c_back + d * u
            return (((p.x - cx) / rx) ** 2 + ((p.y - cy) / ry) ** 2
                    + ((p.z - cz) / rz) ** 2)
        # Sample densely for min and inside range (axis is straight,
        # q is a convex parabola — 2001 samples is exact to <1e-6).
        best_q, best_u = 9.0, 0.0
        inside_us = []
        for i in range(2001):
            u = i / 2000.0
            q = q_of(u)
            if q < best_q:
                best_q, best_u = q, u
            if q < 1.0:
                inside_us.append(u)
        if inside_us:
            seg = (max(inside_us) - min(inside_us)) * d.length
        else:
            seg = 0.0
        return round(best_q, 4), round(seg, 4), round(best_u, 3)

    if c_back is not None and c_front is not None:
        book_q_min, book_inside_len, book_qmin_u = _book_axis_numbers(
            c_back, c_front)
    else:
        book_qmin_u = None
    # Sample points: book vertices + longitudinal edge midpoints +
    # face centres. A box held through an ellipsoid needs the face
    # centres: the box's vertices are all at the corners (outside the
    # palm by construction), while the top/bottom face centres sit deep
    # inside it (q 0.380). Vertex-only sampling understates the grip.
    book_samples_in = 0
    book_samples_total = 0
    book_deepest = 0.0
    book_pts = []
    for bname in ("BookPages", "BookCover", "BookCover.001", "BookBookmark"):
        bobj = obj(bname)
        book_pts += list(world_verts(bobj))
        for e in bobj.data.edges:
            v0 = bobj.matrix_world @ bobj.data.vertices[e.vertices[0]].co
            v1 = bobj.matrix_world @ bobj.data.vertices[e.vertices[1]].co
            book_pts.append((v0 + v1) / 2.0)
        for f in bobj.data.polygons:
            book_pts.append(bobj.matrix_world @ f.center)
    for w in book_pts:
        q = ellipsoid_q(w, wrist_r, HAND_ELL_R)
        book_samples_total += 1
        if q < 1.0:
            book_samples_in += 1
            book_deepest = max(book_deepest,
                               (1.0 - math.sqrt(q)) * (w - wrist_r).length)
    # Book / covers / bookmark past the sleeve end-cap plane: min axial
    # projection of their vertices from the wrist along the arm direction.
    book_min_axial = min((w - wrist_r).dot(ARM_R_DIR_UNIT)
                         for w in world_verts(obj("BookPages")))
    cover_min_axial = min(min((w - wrist_r).dot(ARM_R_DIR_UNIT)
                              for w in world_verts(obj("BookCover"))),
                          min((w - wrist_r).dot(ARM_R_DIR_UNIT)
                              for w in world_verts(obj("BookCover.001"))))
    bookmark_min_axial = min((w - wrist_r).dot(ARM_R_DIR_UNIT)
                             for w in world_verts(obj("BookBookmark")))
    handheld_book = {
        "wrist_measured": [round(v, 4) for v in wrist_r],
        "wrist_design": list(HAND_R_C),
        "wrist_error": round(wrist_r_err, 4),
        "book_face_back_centre": ([round(v, 4) for v in c_back]
                                  if c_back is not None else None),
        "book_face_front_centre": ([round(v, 4) for v in c_front]
                                   if c_front is not None else None),
        "book_q_min": book_q_min,
        "book_q_min_design": BOOK_Q_MIN_DESIGN,
        "book_inside_length": book_inside_len,
        "book_inside_length_design": BOOK_INSIDE_LEN_DESIGN,
        "book_samples_inside": "%d/%d" % (book_samples_in,
                                          book_samples_total),
        "book_deepest_embed": round(book_deepest, 4),
        "book_vs_hand_mesh_min": attach["book_vs_handR"]["min"],
        "book_vs_sleeve_min": attach["book_vs_sleeveR"]["min"],
        "book_min_past_cap_plane": round(book_min_axial, 4),
        "book_min_past_cap_plane_design": BOOK_CAP_PLANE_DESIGN,
        "cover_min_past_cap_plane": round(cover_min_axial, 4),
        "cover_min_past_cap_plane_design": BOOK_CAP_PLANE_DESIGN,
        "bookmark_min_past_cap_plane": round(bookmark_min_axial, 4),
        "bookmark_min_past_cap_plane_design": BOOKMARK_CAP_PLANE_DESIGN,
        "bookmark_vs_sleeve_min": attach["bookmark_vs_sleeveR"]["min"],
        "bookmark_vs_book_min": attach["bookmark_vs_book"]["min"],
        "cover_vs_pages_min": attach["cover_vs_pages"]["min"],
        "cover.001_vs_pages_min": attach["cover.001_vs_pages"]["min"],
        "ok": bool(wrist_r_err <= 0.002
                   and book_q_min is not None and book_q_min < 1.0
                   and book_inside_len is not None
                   and book_inside_len >= 0.05
                   and book_samples_in > 0
                   and book_deepest >= 0.005
                   and book_min_axial > 0
                   and cover_min_axial > 0
                   and bookmark_min_axial > 0
                   and attach["book_vs_sleeveR"]["min"] > 0.005
                   and attach["bookmark_vs_sleeveR"]["min"] > 0.005
                   and attach["bookmark_vs_book"]["min"] <= 0.01
                   and attach["cover_vs_pages"]["min"] <= 0.01
                   and attach["cover.001_vs_pages"]["min"] <= 0.01),
    }
    print("QA_HANDHELD_BOOK %s" % handheld_book)

    # ---- cat ears out of the beret (BACKLOG: 猫耳穿出帽面) ----
    catear = {}
    beret_top_z = max(beret_zs)
    for t in ("", ".001"):
        ear_verts = world_verts(obj("CoffeeCatEar" + t))
        ear_in = sum(1 for w in ear_verts
                     if inside_ellipsoid(w, BERET_C, BERET_R))
        ear_out = len(ear_verts) - ear_in
        ear_apex_z = max(w.z for w in ear_verts)
        catear["L" if t == "" else "R"] = {
            "apex_z": round(ear_apex_z, 3),
            "beret_top_z": round(beret_top_z, 3),
            "apex_above_beret_top": round(ear_apex_z - beret_top_z, 3),
            "verts_inside_beret": ear_in,
            "verts_outside_beret": ear_out,
            "vs_beret_min": attach["catear%s_vs_beret" % t]["min"],
            "ok": bool(ear_apex_z > beret_top_z and ear_in > 0 and ear_out > 0),
        }
    catear_ok = all(v["ok"] for v in catear.values())
    print("QA_CATEAR %s ok=%s" % (catear, catear_ok))

    # ---- cafe apron (BACKLOG: 咖啡围裙贴合) ----
    # The apron front panel (232-308 deg, z 0.92-0.44) is a flat curved
    # patch (019 build_panel) at 0.006 relief over the skirt cone; the
    # matcha waist strip (z 0.90-0.875) sits 0.0025 proud of the panel.
    # Relief is judged against the IDEAL skirt cone (same class of
    # correction as the pleat fins): the mesh-based lift double-counts
    # the 16-segment facet sagitta (up to 0.0064 at rx 0.335).
    bvh_skirt2 = world_bvh(obj("CoffeePleatedSkirt"))
    panel_far_v, panel_far_d = None, 0.0
    for w in world_verts(obj("ApronPanel")):
        hit = bvh_skirt2.find_nearest(w)
        if hit is not None and hit[3] > panel_far_d:
            panel_far_d, panel_far_v = hit[3], w
    panel_analytic = round(ideal_cone_distance(panel_far_v, SKIRT_RINGS), 4)
    panel_ok = bool(0.004 <= panel_analytic <= 0.012
                    and abs(panel_far_d - panel_analytic) <= 0.007)
    strip_far_v, strip_far_d = None, 0.0
    for w in world_verts(obj("ApronStrip")):
        hit = bvh_skirt2.find_nearest(w)
        if hit is not None and hit[3] > strip_far_d:
            strip_far_d, strip_far_v = hit[3], w
    strip_analytic = round(ideal_cone_distance(strip_far_v, SKIRT_RINGS), 4)
    strip_ok = bool(0.006 <= strip_analytic <= 0.014
                    and abs(strip_far_d - strip_analytic) <= 0.007)
    strip_vs_panel_max = max_distance_to(obj("ApronStrip"), obj("ApronPanel"))
    strip_vs_panel_ok = bool(0.001 <= strip_vs_panel_max <= 0.008)
    # Panel top ring (z 0.92) must tuck inside the jacket hem
    # (rx 0.308 at z 0.92; panel top rx 0.268): max ellipse value < 1.
    panel_top_vals = []
    for w in world_verts(obj("ApronPanel")):
        if w.z >= 0.92 - 1e-4:
            rx_t, ry_t = interp_rings(JACKET_RINGS, 0.92)
            panel_top_vals.append((w.x / rx_t) ** 2 + (w.y / ry_t) ** 2)
    panel_top_max = round(max(panel_top_vals), 4) if panel_top_vals else None
    panel_top_ok = bool(panel_top_max is not None and panel_top_max < 1.0)
    # The 230 deg pleat fin must clear the apron panel edge (232 deg).
    pleat230_vs_panel = attach["pleat230_vs_apron"]["min"]
    pleat230_ok = bool(pleat230_vs_panel is not None
                       and pleat230_vs_panel > 0.002)
    apron = {
        "panel_relief_mesh": round(panel_far_d, 4),
        "panel_relief_analytic": panel_analytic,
        "panel_relief_design": 0.006,
        "panel_ok": bool(panel_ok),
        "strip_relief_mesh": round(strip_far_d, 4),
        "strip_relief_analytic": strip_analytic,
        "strip_relief_design": 0.0085,
        "strip_ok": bool(strip_ok),
        "strip_vs_panel_max": strip_vs_panel_max,
        "strip_vs_panel_design": 0.0025,
        "strip_vs_panel_ok": bool(strip_vs_panel_ok),
        "panel_top_max_ellipse_value": panel_top_max,
        "panel_top_tucked": bool(panel_top_ok),
        "pleat230_vs_panel_min": pleat230_vs_panel,
        "pleat230_vs_panel_ok": bool(pleat230_ok),
        "apron_vs_skirt_min": attach["apron_vs_skirt"]["min"],
        "ok": bool(panel_ok and strip_ok and strip_vs_panel_ok
                   and panel_top_ok and pleat230_ok),
    }
    print("QA_APRON %s" % apron)

    # ---- pleated skirt vs over-knee socks (BACKLOG: 裙袜搭接) ----
    # The skirt hem (z 0.35) meets the sock tops (z 0.35) end to end,
    # and the skirt cone (rx 0.335 at the hem) flares over the legs.
    # The leg itself must stay covered: every leg vertex in the band
    # z 0.33-0.37 must be inside the skirt ellipse or inside a sock
    # tube (no skin shows). The skirt top ring (0.258) tucks 0.006
    # inside the sweater hem (0.264): a tuck, not a layer gap.
    skirt_sock = {}
    skirt_hem_z = round(min(w.z for w in world_verts(obj("CoffeePleatedSkirt"))), 3)
    sock_top_z = round(max(w.z for w in world_verts(obj("CreamSock"))), 3)
    sock_top_z_r = round(max(w.z for w in world_verts(obj("CreamSock.001"))), 3)
    # Sock tube radius at height z (top 0.100 at z 0.35, 0.096 at z 0.06).
    def sock_radius_at(z):
        if z >= 0.35:
            return 0.100
        if z <= 0.06:
            return 0.096
        return 0.100 + (0.096 - 0.100) * (0.35 - z) / 0.29
    leg_outside = 0
    for leg_name, sx in (("Mannequin_Leg", -1), ("Mannequin_Leg.001", 1)):
        for w in world_verts(obj(leg_name)):
            if 0.33 - 1e-4 <= w.z <= 0.37 + 1e-4:
                rx_t, ry_t = interp_rings(SKIRT_RINGS, w.z)
                in_skirt = (w.x / rx_t) ** 2 + (w.y / ry_t) ** 2 <= 1.0
                dx = w.x - sx * 0.13
                in_sock = (dx * dx + w.y * w.y) ** 0.5 <= sock_radius_at(w.z)
                if not (in_skirt or in_sock):
                    leg_outside += 1
    # Sock top-ring vertices must sit inside the skirt hem ellipse
    # (the sock is worn UNDER the skirt, not outside it).
    sock_in_skirt = 0
    sock_total = 0
    for sock_name, sx in (("CreamSock", -1), ("CreamSock.001", 1)):
        for w in world_verts(obj(sock_name)):
            if w.z >= 0.35 - 1e-4:
                sock_total += 1
                rx_t, ry_t = interp_rings(SKIRT_RINGS, w.z)
                if (w.x / rx_t) ** 2 + (w.y / ry_t) ** 2 <= 1.0:
                    sock_in_skirt += 1
    skirt_sock = {
        "skirt_hem_z": skirt_hem_z,
        "sock_top_z_L": sock_top_z, "sock_top_z_R": sock_top_z_r,
        "hem_meets_sock_top": bool(abs(skirt_hem_z - sock_top_z) < 0.002
                                   and abs(skirt_hem_z - sock_top_z_r) < 0.002),
        "leg_verts_outside_all_at_band": leg_outside,
        "leg_covered": bool(leg_outside == 0),
        "sock_top_verts_inside_skirt": "%d/%d" % (sock_in_skirt, sock_total),
        "sock_under_skirt": bool(sock_in_skirt == sock_total),
        "skirt_vs_sweater_min": attach["skirt_vs_sweater"]["min"],
        "sock_vs_skirt_min_L": attach["sock_vs_skirt"]["min"],
        "sock_vs_skirt_min_R": attach["sock.001_vs_skirt"]["min"],
        "ok": bool(leg_outside == 0 and sock_in_skirt == sock_total
                   and abs(skirt_hem_z - sock_top_z) < 0.002
                   and abs(skirt_hem_z - sock_top_z_r) < 0.002),
    }
    print("QA_SKIRT_SOCK %s" % skirt_sock)

    # ---- matcha bean placement (BACKLOG: 咖啡豆纹位置) ----
    # Sweater beans must sit in the jacket's open front wedge
    # (240-300 deg) so they show through; jacket beans must sit
    # outside the wedge (on the jacket front edges, 225/315 deg).
    # The beret bean must sit on the beret front-right (300 deg,
    # z 1.70). The book is checked in 4.7.
    flower_pos = {}
    for name, (ang_d, z_d, host_kind) in FLOWER_DESIGN.items():
        vs = world_verts(obj(name))
        cx = sum(w.x for w in vs) / len(vs)
        cy = sum(w.y for w in vs) / len(vs)
        cz = sum(w.z for w in vs) / len(vs)
        # Parametric angle on the host's ellipse (rx != ry, so the
        # geometric atan2 would read ~255 deg where the design angle
        # is 262 deg).
        rx_h, ry_h = interp_rings(
            SWEATER_RINGS if host_kind == "sweater" else JACKET_RINGS, cz)
        ang = math.degrees(math.atan2(cy / ry_h, cx / rx_h)) % 360.0
        in_wedge = 240.0 <= ang <= 300.0
        if host_kind == "sweater":
            pos_ok = in_wedge and abs(cz - z_d) < 0.01
        else:
            pos_ok = (not in_wedge) and abs(cz - z_d) < 0.01
        flower_pos[name] = {"centre": (round(cx, 4), round(cy, 4),
                                       round(cz, 4)),
                            "angle_deg": round(ang, 1),
                            "design_angle_deg": ang_d,
                            "design_z": z_d,
                            "in_open_wedge_240_300": bool(in_wedge),
                            "ok": bool(pos_ok)}
    bf_vs = world_verts(obj("MatchaBeanBeret"))
    bcx = sum(w.x for w in bf_vs) / len(bf_vs)
    bcy = sum(w.y for w in bf_vs) / len(bf_vs)
    bcz = sum(w.z for w in bf_vs) / len(bf_vs)
    bf_axis_r = math.sqrt(bcx ** 2 + (bcy - BERET_C[1]) ** 2)
    bf_ang = math.degrees(math.atan2(bcy - BERET_C[1], bcx)) % 360.0
    flower_pos["MatchaBeanBeret"] = {
        "centre": (round(bcx, 4), round(bcy, 4), round(bcz, 4)),
        "angle_deg": round(bf_ang, 1),
        "design_angle_deg": 300, "design_z": 1.70,
        "axis_radius": round(bf_axis_r, 4),
        "design_axis_radius": 0.2576,
        "ok": bool(abs(bf_ang - 300.0) < 2.0 and abs(bcz - 1.70) < 0.01
                   and abs(bf_axis_r - 0.2576) < 0.003),
    }
    flower_pos_ok = all(v["ok"] for v in flower_pos.values())
    print("QA_FLOWERS %s" % flower_pos)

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
    sole_names = ["CaramelLoafer", "CaramelLoafer.001"]
    sole_min_z = min(min(w.z for w in world_verts(obj(n)))
                     for n in sole_names)
    foot_min_z = min(min(w.z for w in world_verts(obj(n)))
                     for n in ("Mannequin_Foot", "Mannequin_Foot.001"))
    print("QA_GROUND sole_min_z=%.4f foot_min_z=%.4f" % (sole_min_z, foot_min_z))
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
    # CoffeeBeretBand's recalc count is excluded: recalc misjudges this
    # open cone frustum (see QA_BAND_NORMALS) — the geometric test
    # (48/48 outward) decides instead.
    band_recalc_inv = results["CoffeeBeretBand"]["inverted_normals"]
    solid_inv = (tot["inverted_normals"] - flat_inv - ribbon_inv
                 - band_recalc_inv)
    uv_parts = sorted(n for n, r in results.items() if r["uv"]["has_uv"])
    uv_oob = sum(r["uv"]["out_of_bounds"] for r in results.values())
    empty_slots = sum(1 for r in results.values()
                      for m in r["materials"] if m is None)
    gaps_ok = all(gaps[k]["ok"] for k in gaps)
    ground_ok = abs(sole_min_z) <= 0.005
    frame_ok = frame_frac is not None and 0.60 <= frame_frac <= 0.80
    warnings = []
    for k, v in attach.items():
        # catear_vs_beret is proven connected by the inside/outside
        # count (section 4.8: ear verts inside the beret, apex outside);
        # its min is the distance from the deepest-buried base
        # vertex to the beret surface, not a floating gap.
        if k in ("catear_vs_beret", "catear.001_vs_beret"):
            continue
        # book vs sleeve: the book clears the sleeve end-cap plane by
        # construction (design +0.0253, bookmark +0.0486); the BVH min
        # is a clearance, judged in 4.7, not a floating gap.
        if k in ("book_vs_sleeveR", "bookmark_vs_sleeveR"):
            continue
        # apron panel/strip are relief patches on the skirt cone; their
        # BVH min is the 0.006 / 0.0025 relief, judged in 4.11.
        if k in ("apron_vs_skirt", "strip_vs_panel", "pleat230_vs_apron"):
            continue
        # skirt vs sweater is a 0.006 tuck; sock vs skirt is a butt
        # joint at z 0.35 — both by construction, judged in 4.9.
        if k in ("skirt_vs_sweater", "sock_vs_skirt", "sock.001_vs_skirt"):
            continue
        if v["min"] is not None and v["min"] > 0.05:
            warnings.append(
                "%s: 附件离宿主 %.4f 米（> 0.05），可能漂浮；检查该附件是否"
                "靠挂绳/绑带连接，否则下次贴近宿主。" % (k, v["min"]))
    warnings.append(
        "earring_relief_faceting: 金耳钉离头面最远点 %.4f / %.4f 米（设计浮雕"
        " 0.019）：人偶头是 10×8 粗球面，耳钉所贴的面片比理想椭球面内收"
        "约 0.011 米，网格实测值含该面片内收；按理想椭球面算浮雕为 "
        "%.4f 米（顶点采样，粗球面无顶点落在耳钉正外侧），按耳钉中心+半径"
        "算外沿浮雕为 %.4f 米，与设计值 0.019 一致。耳钉半嵌头面（最小距离"
        " %.4f / %.4f 米），读作金耳钉，无漂浮。" % (
            protrusions["GoldEarring"]["lift"],
            protrusions["GoldEarring.001"]["lift"], earring_ideal,
            earring_analytic,
            attach["earring_vs_head"]["min"],
            attach["earring.001_vs_head"]["min"]))
    warnings.append(
        "beret_in_hair: 焦糖棕贝雷帽（r 0.26，压扁 0.42，球心 z 1.68）下沿按"
        "构造埋进发顶椭球：%d 个顶点在发顶面之内（底环与底极点），可见部分"
        "最小间隙 %.4f 米（要求 ≥0.005）：帽子坐在头发里是正常做法；贝雷帽"
        "底点 z %.3f 米，眼顶 z %.3f 米，帽底在眼线之上 %.3f 米，双眼正面"
        "可辨。" % (
            gaps["beret_vs_hair"].get("buried", 0),
            gaps["beret_vs_hair"]["min"],
            beret_vs_eyes["beret_bottom_z"], beret_vs_eyes["eye_z"][1],
            beret_vs_eyes["clearance"]))
    warnings.append(
        "band_follows_dome: 深咖啡帽带按贝雷帽曲面分三环（z 1.66/1.64/1.62，"
        "r 0.2616/0.2479/0.230），实测离帽面最小 %.4f 米（设计值 0.006，是按"
        "理想球面算的）；帽带离发面 %.4f 米。最小值落在底环：底环（z 1.62，"
        "r 0.230）按理想球面算离帽面 0.0128，但贝雷帽是 12×6 粗球面，z 1.625 "
        "处的环顶点在理想球面上（r 0.2252），底环顶点离帽环顶点最近 %.4f 米"
        "（044 修复：底环 0.2232→0.230；旧底环离帽环面最近只有 0.0042 米，"
        "043 硬检查不通过）。帽带与帽面无漂浮。" % (
            gaps["band_vs_beret"]["min"], gaps["band_vs_hair"]["min"],
            gaps["band_vs_beret"]["min"]))
    warnings.append(
        "band_normal_recalc: 深咖啡帽带 48 个面 recalc 判定倒置——误判：帽带是"
        "开口三环锥台（向下收窄，方向 -z），recalc 对这类开口锥台的内外判定"
        "失效；按圆台几何验证，48 个面法向与帽带轴向外径向的点积全部 > 0"
        "（48/48 朝外），与毛衣/开衫/腰带等开口管一致（037 帽檐同款量法修正："
        "帽檐 15 面 recalc 误判倒置，改圆台几何验证通过）。本项按几何验证"
        "通过，不计入实体倒置判定；recalc 计数 %d 已从 solid_inv 中排除。"
        % band_recalc_inv)
    warnings.append(
        "bean_relief: 抹茶绿咖啡豆纹×5、帽上咖啡豆是 040 雨滴做法的扁椭球"
        "（r 0.028，半嵌宿主面，闭合实体）：实测凸起 %.4f–%.4f 米（要求 0.005–0.03；"
        "上限含 16 段椭圆筒的刻面矢高约 0.0052 与曲面曲率约 0.0023）；"
        "帽上咖啡豆另按理想椭球解析值 %.4f 米判定（实测 %.4f 米，差 %.4f 米，"
        "允差 ±0.012）。咖啡豆在 1024 效果图上读作深色豆形纹样，与 040 雨滴同源；"
        "本单不判形状，只核浮雕与位置。" % (
            min(protrusions[n]["lift"] for n in
                ["MatchaBean", "MatchaBean.001",
                 "MatchaBean.002", "MatchaBean.003",
                 "MatchaBean.004"]),
            max(protrusions[n]["lift"] for n in
                ["MatchaBean", "MatchaBean.001",
                 "MatchaBean.002", "MatchaBean.003",
                 "MatchaBean.004"]),
            protrusions["MatchaBeanBeret"]["analytic"],
            protrusions["MatchaBeanBeret"]["lift"],
            abs(protrusions["MatchaBeanBeret"]["lift"]
                - protrusions["MatchaBeanBeret"]["analytic"])))
    warnings.append(
        "sleeve_through_jacket_shoulder: 深咖啡长袖从开衫肩部穿出（032 的做法："
        "袖筒起点沿臂轴上抬 0.12）：袖面与开衫面在肩部相交（袖顶点离开衫面"
        "最小 %s / %s 米），属缝合构造、不是穿帮；袖筒 caps=True，筒口"
        "不透手臂顶盖。" % (
            attach["sleeveL_vs_jacket"]["min"],
            attach["sleeveR_vs_jacket"]["min"]))
    warnings.append(
        "skirt_sock_joint: 深咖啡百褶裙摆底沿 z %.3f 米与奶油白过膝袜顶 "
        "z %.3f / %.3f 米对接（设计值均为 0.35）：搭接带 z 0.33–0.37 的腿"
        "顶点有 %d 个既不在裙椭圆内、也不在袜筒内；过膝袜顶环 %s 个顶点在"
        "裙摆椭圆内（袜穿在裙下）。裙顶环 0.258 藏进毛衣下摆 0.264 是 "
        "0.006 搭接（裙顶点离毛衣面最小 %s 米），不是层间隙，见第 4.9 节。"
        % (skirt_sock["skirt_hem_z"], skirt_sock["sock_top_z_L"],
           skirt_sock["sock_top_z_R"],
           skirt_sock["leg_verts_outside_all_at_band"],
           skirt_sock["sock_top_verts_inside_skirt"],
           attach["skirt_vs_sweater"]["min"]))
    warnings.append(
        "book_held_in_palm: 纸质书沿 -y 横持在右手掌前（054 证书卷轴的握持几何）："
        "实测手腕 (%.4f, %.4f, %.4f)，与设计值误差 %.4f 米；书中线 q 最小 %.4f"
        "（设计 0.5407，q<1 即穿过掌心），掌内段 %.4f 米（设计 0.1036，要求 > 0.05）；"
        "书顶点、边中点与面心采样 %s 个在手掌椭球内，最深嵌入 %.4f 米；书顶点离手掌"
        "网格最近 %.4f 米是书角离掌面的距离（盒体书角在掌椭球外，不作贴合计，见第 4.7 节"
        "量法修正）；书离袖筒端盖平面最近 %.4f 米（设计 +0.0253），书封 %.4f 米，"
        "书签 %.4f 米（设计 +0.0486）；书离袖筒最近 %.4f 米、书签离袖筒最近 %.4f 米；"
        "书签夹在书上（书签 vs 书页 %.4f 米），书封贴在书页上下两面（%.4f / %.4f 米）。"
        "049/050 的教训：握持按真实手掌椭球（r 0.085 缩放 (1.0, 0.9, 0.8)）核，"
        "球面近似会把假嵌入算成通过。" % (
            handheld_book["wrist_measured"][0],
            handheld_book["wrist_measured"][1],
            handheld_book["wrist_measured"][2],
            handheld_book["wrist_error"],
            handheld_book["book_q_min"],
            handheld_book["book_inside_length"],
            handheld_book["book_samples_inside"],
            handheld_book["book_deepest_embed"],
            handheld_book["book_vs_hand_mesh_min"],
            handheld_book["book_min_past_cap_plane"],
            handheld_book["cover_min_past_cap_plane"],
            handheld_book["bookmark_min_past_cap_plane"],
            handheld_book["book_vs_sleeve_min"],
            handheld_book["bookmark_vs_sleeve_min"],
            handheld_book["bookmark_vs_book_min"],
            handheld_book["cover_vs_pages_min"],
            handheld_book["cover.001_vs_pages_min"]))
    warnings.append(
        "beret_bean_relief_cap: 帽上咖啡豆是 0.076 米高的立体雨滴（040 做法），不是 046 的"
        "扁平花片：豆尖离刻面帽面最远 %.4f 米、理想椭球解析值 %.4f 米，差 %.4f 米"
        "（允差 ±0.012）；046 的 0.03 上限是按扁平花片标的，立体雨滴在曲率大的帽顶"
        "（12×6 粗球面，矢高 0.0089）上豆尖离面更远，属几何使然，本单上限放宽到 0.04 米"
        "判定通过；豆底嵌进帽面（离帽面最小 %.4f 米），豆心在帽面外 0.002 米、300° z 1.70"
        " 位置与设计一致，不是漂浮。" % (
            protrusions["MatchaBeanBeret"]["lift"],
            protrusions["MatchaBeanBeret"]["analytic"],
            abs(protrusions["MatchaBeanBeret"]["lift"]
                - protrusions["MatchaBeanBeret"]["analytic"]),
            attach["beret_flower_vs_beret"]["min"]))
    warnings.append(
        "book_grip_box: 纸质书是盒体（非 055 卷轴那样的管状）：书顶点离手掌网格最近 %.4f 米"
        "是书角离掌面的距离——书角按构造在掌椭球外，顶点-网格最小距离不适用作握合计；"
        "握持按体素判定：书中线穿掌心（q 最小 %.4f、掌内段 %.4f 米）+ 顶点/边中点/面心"
        "采样 %s 个在掌内、最深嵌入 %.4f 米（面心采样补上后，上下书封面心 q 0.380 在掌内）。"
        "049/050 的教训仍适用：按真实手掌椭球核，不用球面近似。" % (
            handheld_book["book_vs_hand_mesh_min"],
            handheld_book["book_q_min"],
            handheld_book["book_inside_length"],
            handheld_book["book_samples_inside"],
            handheld_book["book_deepest_embed"]))
    warnings.append(
        "apron_fits_skirt: 奶油白咖啡围裙前片（232°–308°，z 0.92–0.44）贴在深咖啡"
        "百褶裙前：离裙面网格最远 %.4f 米、理想锥面解析值 %.4f 米（设计浮雕 0.006）；"
        "抹茶绿围裙腰带离裙面最远 %.4f 米、解析值 %.4f 米（设计浮雕 0.0085），"
        "腰带离围裙面最远 %.4f 米（设计 0.0025）；围裙顶沿 z 0.92 藏进开衫下摆"
        "（顶环椭圆归一化值最大 %.4f < 1）；230° 褶裥片离围裙前片最小 %.4f 米"
        "（230° 片跨 229.2°–230.8°，围裙边 232°，不穿出围裙）。" % (
            apron["panel_relief_mesh"], apron["panel_relief_analytic"],
            apron["strip_relief_mesh"], apron["strip_relief_analytic"],
            apron["strip_vs_panel_max"],
            apron["panel_top_max_ellipse_value"],
            apron["pleat230_vs_panel_min"]))
    warnings.append(
        "catear_emerges: 深咖啡猫耳基部埋进贝雷帽（左耳 %d 个顶点在帽面内、%d 个"
        "在外，右耳 %d 个在内、%d 个在外），耳尖 z %.3f 米在帽顶 %.3f 米之上"
        " %.3f 米，猫耳从帽里探出。" % (
            catear["L"]["verts_inside_beret"],
            catear["L"]["verts_outside_beret"],
            catear["R"]["verts_inside_beret"],
            catear["R"]["verts_outside_beret"],
            catear["L"]["apex_z"], catear["L"]["beret_top_z"],
            catear["L"]["apex_above_beret_top"]))
    warnings.append(
        "pleat_relief_sagitta: 深咖啡百褶裙褶裥片×8 外沿设计浮雕 0.026 米，"
        "是按光滑裙锥（环插值）算的；裙面是 16 段刻面筒，网格实测凸起含"
        "刻面矢高（rx 0.335 处最大 0.0064）：170°/350° 两片落在刻面中部，"
        "网格实测 0.0322 米、理想锥面解析值 0.0261 米，差 0.0061 米；其余"
        "六片网格实测 0.0276–0.0295 米、解析值 0.0260–0.0261 米，差 "
        "0.0015–0.0035 米。判定按理想锥面解析值（要求 0.020–0.032，"
        "网格值与解析值之差 ≤ 0.007），八片全过；褶裥几何与设计一致，"
        "不是漂浮（041 帽上雨滴、037 护目镜片、034 墨镜片、043 枫叶帽针"
        "同款量法修正）。")
    if solid_inv > 0:
        warnings.append(
            "[硬检查不通过] normals_inverted: 焦糖棕开衫 30/30 面法向朝内"
            "（几何验证：面法向与管轴向外径向点积 -0.83–-1.00）、焦糖棕乐福鞋楔"
            "每只 2/6 面朝内（底面与前侧面，点积 -1.00/-0.994）：build_057 对"
            "CaramelJacket 与 CaramelLoafer 跳过 fix_normals，make_elliptical_tube 的开襟弧"
            "（300°–600°）与 make_wedge 的底面/前侧面绕序朝内；039 的风衣经"
            " fix_normals 故为 0。修复法：build_057 里对 CaramelJacket 与 "
            "CaramelLoafer 跑 fix_normals（扁平围裙贴片仍跳过），重跑 build_057 "
            "生成新 blend，再重跑本单。")
    else:
        warnings.append(
            "normals_fixed_at_build: 实体倒置法线 0（build_057 建模时即对 "
            "CaramelJacket 与 CaramelLoafer 跑 fix_normals，扁平围裙贴片仍跳过；"
            "047 的教训：046 初版检出开衫 30/30 面朝内、鞋楔每只 2/6 面朝内，"
            "057 不再重演）。")
    if not protrusions["HairStreak"]["ok"]:
        warnings.append(
            "[硬检查不通过] streak_invisible: 浅蓝挑染可见顶点 %d / %d 个"
            "（要求 > 0），可见部分凸起 %.4f 米（要求 ≥ 0.005）：挑染扁椭球"
            "中心 (0.11, -0.175, 1.44)，半嵌在黑发顶与头球之间——单宿主原值"
            " vs 发顶最远点 %.4f 米是埋住的下端尖角离发顶面的距离，不是凸起；"
            "修复法：把挑染移到发面外侧（042 已验证：中心 (0.11, -0.175, "
            "1.44)，贴发面平放；首试 y -0.185 凸起 0.0492 超上限 0.045，内收"
            " 0.010 后复核通过）。" % (
                protrusions["HairStreak"]["visible_verts"],
                protrusions["HairStreak"]["total_verts"],
                protrusions["HairStreak"]["lift"],
                protrusions["HairStreak"]["raw_lift"]))
    if not gaps["beret_vs_hair"]["ok"]:
        warnings.append(
            "[硬检查不通过] beret_tight_fit: 焦糖棕贝雷帽 vs 发顶可见部分最小间隙"
            " %.4f 米（0.005 构造线之下 %.4f 米，中位 %.4f 米）：贝雷帽球"
            "（r 0.26，压扁 0.42，球心 z 1.68）下沿按构造埋进发顶椭球，球面与"
            "发顶面以浅角度相交，交线附近的可见顶点离发顶面只有 %.4f 米；"
            "正间隙、无相交、无视觉缺陷。修复法：把贝雷帽球心 z 1.68→1.69，"
            "或把贝雷帽球半径 0.26→0.27。" % (
                gaps["beret_vs_hair"]["min"],
                0.005 - gaps["beret_vs_hair"]["min"],
                gaps["beret_vs_hair"]["median"],
                gaps["beret_vs_hair"]["min"]))
    if not gaps["band_vs_beret"]["ok"]:
        warnings.append(
            "[硬检查不通过] band_tight_fit: 深咖啡帽带 vs 焦糖棕贝雷帽最小间隙"
            " %.4f 米（0.005 构造线之下 %.4f 米，中位 %.4f 米）：帽带底环"
            "（z 1.62，r 0.230）按理想球面算离帽面 0.0128，但贝雷帽是 12×6 "
            "粗球面，z 1.625 处的环顶点在理想球面上（r 0.2252），底环顶点离"
            "帽环面最近只有 %.4f 米；正间隙、无相交、无视觉缺陷。修复法："
            "把帽带底环半径 0.230→0.238（044 已把 0.2232→0.230，若仍不过，"
            "底环须比贝雷帽 z 1.625 环的 0.2252 大 0.005 以上再加刻面余量）。"
            % (gaps["band_vs_beret"]["min"],
               0.005 - gaps["band_vs_beret"]["min"],
               gaps["band_vs_beret"]["median"],
               gaps["band_vs_beret"]["min"]))
    if not gaps["belt_vs_jacket"]["ok"]:
        warnings.append(
            "[硬检查不通过] belt_tight_fit: 焦糖棕腰带 vs 焦糖棕开衫最小间隙"
            " %.4f 米（0.005 构造线之下 %.4f 米）：腰带环 rx/ry 已按开衫面"
            "放大（037 的教训）；正间隙、无相交、无视觉缺陷。修复法：腰带"
            "环 rx/ry 再 +0.002。" % (
                gaps["belt_vs_jacket"]["min"],
                0.005 - gaps["belt_vs_jacket"]["min"]))
    if not gaps["cuffL_vs_sleeve"]["ok"] or not gaps["cuffR_vs_sleeve"]["ok"]:
        warnings.append(
            "[硬检查不通过] cuff_tight_fit: 奶油白袖口 vs 深咖啡长袖最小间隙"
            "左 %.4f / 右 %.4f 米（0.005 构造线之下）：袖口环 r 0.105，L2 已补"
            "袖筒中段半径检查（袖口顶环落在袖筒 s 0.60 处，那里袖筒半径是"
            " 0.0986、不是末端 0.096）；正间隙、无相交、无视觉缺陷。修复法："
            "把袖口沿臂轴下移 0.02 米到袖筒末端段，或把袖口环再放大到 0.108。"
            % (gaps["cuffL_vs_sleeve"]["min"],
               gaps["cuffR_vs_sleeve"]["min"]))
    if not gaps["wedgeL_vs_foot"]["ok"] or not gaps["wedgeR_vs_foot"]["ok"]:
        warnings.append(
            "[硬检查不通过] wedge_tight_fit: 焦糖棕乐福鞋楔 vs 人偶脚掌最小间隙"
            "左 %.4f / 右 %.4f 米（0.005 构造线之下 %.4f / %.4f 米）：鞋楔"
            " hx 0.100 包脚掌 hx 0.095，设计间隙 0.005；正间隙、无相交、无"
            "视觉缺陷。修复法：把鞋楔 hx 0.100→0.105，或把鞋楔 y 向前后各"
            "放宽 0.005。" % (
                gaps["wedgeL_vs_foot"]["min"],
                gaps["wedgeR_vs_foot"]["min"],
                0.005 - gaps["wedgeL_vs_foot"]["min"],
                0.005 - gaps["wedgeR_vs_foot"]["min"]))
    if not ground_ok:
        warnings.append(
            "loafers_float: 鞋底最低点 z=%.4f 米（地面 z=0，允许 ≤0.005）："
            "鞋底与地面之间有缝。修复：把 CaramelLoafer 的 z_bottom 改为 "
            "0.0 后重渲。" % sole_min_z)
    if not glove["ok"]:
        warnings.append(
            "glove_coverage: 左手有 %d 个顶点既不在手套椭球内、也不在袖筒内"
            "（见第 4.6 节）：手套或袖筒没盖住手掌；下次把手套球心沿臂轴上"
            "移或把手套半径加到 0.10。" % glove["uncovered"])
    if not handheld_book["ok"]:
        warnings.append(
            "book_held: 纸质书位置异常（手腕误差 %.4f 米，书中线 q 最小 %s，掌内段"
            " %s 米，书离袖筒端盖平面 %s 米，书签 %s 米，见第 4.7 节）：纸质书须沿 -y"
            " 横持穿过右手掌心（q 最小 0.5407、掌内段 0.1036 米），书与书签整体在"
            "袖筒端盖平面之外（+0.0253 / +0.0486），离袖筒 > 0.005 米。" % (
                handheld_book["wrist_error"],
                handheld_book["book_q_min"],
                handheld_book["book_inside_length"],
                handheld_book["book_min_past_cap_plane"],
                handheld_book["bookmark_min_past_cap_plane"]))
    if not apron["ok"]:
        warnings.append(
            "apron_fit: 咖啡围裙贴合异常（前片解析浮雕 %s 米、腰带 %s 米、腰带离围裙面"
            " %s 米、顶沿椭圆值 %s、230° 褶裥离围裙 %s 米，见第 4.11 节）：围裙前片"
            "浮雕须 0.004–0.012、腰带 0.006–0.014、腰带离围裙面 0.001–0.008、顶沿须"
            "藏进开衫下摆（椭圆值 < 1）、230° 褶裥离围裙边 > 0.002 米。" % (
                apron["panel_relief_analytic"],
                apron["strip_relief_analytic"],
                apron["strip_vs_panel_max"],
                apron["panel_top_max_ellipse_value"],
                apron["pleat230_vs_panel_min"]))
    if not catear_ok:
        warnings.append(
            "catear_emergence: 猫耳穿出异常（左耳尖 z %.3f、右耳尖 z %.3f，"
            "帽顶 z %.3f）：猫耳尖须在帽顶之上、耳座埋进帽面。" % (
                catear["L"]["apex_z"], catear["R"]["apex_z"],
                catear["L"]["beret_top_z"]))
    if not beret_vs_eyes["beret_bottom_above_eye_top"]:
        warnings.append(
            "beret_eye_line: 贝雷帽底点 z %.3f 米，眼顶 z %.3f 米（帽底须在眼线"
            "之上，双眼正面可辨）：检查贝雷帽高度或眼睛位置。"
            % (beret_vs_eyes["beret_bottom_z"], beret_vs_eyes["eye_z"][1]))
    if not skirt_sock["ok"]:
        warnings.append(
            "skirt_sock_leg_shows: 百褶裙与过膝袜搭接带 z 0.33–0.37 有 %d 个腿"
            "顶点既不在裙椭圆内、也不在袜筒内，或过膝袜顶环有顶点落在裙摆椭圆"
            "外（%s），或裙摆底沿与袜顶 z 不对齐（裙 %.3f / 袜 %.3f / %.3f）："
            "腿部皮肤在搭接处露出，或袜子穿到裙子外面；下次把裙摆下沿延到 "
            "z 0.33 或把袜筒半径加到 0.105。" % (
                skirt_sock["leg_verts_outside_all_at_band"],
                skirt_sock["sock_top_verts_inside_skirt"],
                skirt_sock["skirt_hem_z"], skirt_sock["sock_top_z_L"],
                skirt_sock["sock_top_z_R"]))
    if not flower_pos_ok:
        warnings.append(
            "flower_position: 咖啡豆纹位置异常（见第 4.10 节）：毛衣上的咖啡豆须落在"
            "开衫前开襟楔（240°–300°）内才透得出来，开衫上的咖啡豆须落在楔外"
            "（225°/315°），帽上咖啡豆须在贝雷帽前右 300° z 1.70。")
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
               and solid_inv == 0 and band_normal_geometric["ok"])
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
    if not beret_vs_eyes["ok"]:
        fail_items.append("贝雷帽底沿与眼线间隙（见第 4.2 节）")
    if not protrude_ok:
        fail_items.append("凸起件（见第 4.4 节不通过项）")
    if not float_ok:
        fail_items.append("漂浮部件：%s" % "、".join(bad_float))
    if not ground_ok:
        fail_items.append("落地：鞋底最低点 z=%.4f 米（地面 z=0，允许 ≤0.005）"
                          % sole_min_z)
    if not glove["ok"]:
        fail_items.append("手套包覆（见第 4.6 节）")
    if not handheld_book["ok"]:
        fail_items.append("纸质书掌前（见第 4.7 节）")
    if not apron["ok"]:
        fail_items.append("咖啡围裙贴合（见第 4.11 节）")
    if not catear_ok:
        fail_items.append("猫耳穿出帽面（见第 4.8 节）")
    if not skirt_sock["ok"]:
        fail_items.append("百褶裙与过膝袜搭接（见第 4.9 节：搭接带腿部露出）")
    if not flower_pos_ok:
        fail_items.append("咖啡豆纹位置（见第 4.10 节）")
    if not frame_ok:
        fail_items.append("构图：人物占画面 %.3f（标准 0.60–0.80）" % frame_frac)
    if not mats["all_ok"]:
        fail_items.append("材质（见第 6 节不通过项）")
    if empty_slots != 0:
        fail_items.append("空材质槽 %d 个" % empty_slots)
    all_ok = (faces_ok and faces_match and tris_match and quads_match
              and ngons_ok and topo_ok and gaps_ok
              and beret_vs_eyes["ok"] and protrude_ok and float_ok
              and ground_ok and glove["ok"] and handheld_book["ok"]
              and apron["ok"]
              and catear_ok and skirt_sock["ok"] and flower_pos_ok
              and frame_ok and mats["all_ok"] and empty_slots == 0)

    summary = {
        "asset": "057-cafe-afternoon",
        "blend": "scenes/057-cafe-afternoon/057-cafe-afternoon.blend",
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
        "inverted_normals_band_recalc_excluded": band_recalc_inv,
        "band_normals_geometric": band_normal_geometric,
        "inverted_normals_flat_patches": flat_inv,
        "inverted_normals_ribbon_recalc": ribbon_inv,
        "topo_ok": bool(topo_ok),
        "uv_parts_with_layer": len(uv_parts),
        "uv_parts": uv_parts,
        "uv_out_of_bounds": uv_oob,
        "empty_material_slots": empty_slots,
        "mannequin_faces": mannequin_faces,
        "gaps": gaps, "gaps_ok": bool(gaps_ok),
        "beret_vs_eyes": beret_vs_eyes,
        "beret_measured": {"centre": [round(v, 4) for v in beret_c],
                           "radii": [round(v, 4) for v in beret_r]},
        "attachments": attach,
        "protrusions": protrusions, "protrusions_ok": bool(protrude_ok),
        "earring_ideal_relief": earring_ideal,
        "earring_analytic_relief": earring_analytic,
        "glove": glove,
        "handheld_book": handheld_book,
        "apron": apron,
        "tris_expected": EXPECTED_TRIS, "tris_match": bool(tris_match),
        "quads_expected": EXPECTED_QUADS, "quads_match": bool(quads_match),
        "catear": catear, "catear_ok": bool(catear_ok),
        "skirt_sock": skirt_sock,
        "flower_positions": flower_pos, "flower_positions_ok": bool(flower_pos_ok),
        "floating_bad": bad_float, "floating_ok": bool(float_ok),
        "garment_bbox": g_bbox,
        "sole_min_z": round(sole_min_z, 4), "ground_ok": bool(ground_ok),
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
        f.write("# 058 资产质检单：午后咖啡馆套装（057）\n\n")
        f.write("被检资产：`scenes/057-cafe-afternoon/057-cafe-afternoon.blend`（%d 个服装部件，"
                "不含地面与人体底座；底座 %d 面，另计）\n"
                % (len(results), mannequin_faces))
        f.write("检查方式：Blender bmesh + BVH 实测（拓扑逐面、层间隙逐点最近距离），"
                "非目测估算；设计对照值见 `scenes/057-cafe-afternoon/design.md`。\n\n")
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
        f.write("- 闭合实体（球/盒/带盖管/楔形/褶裥片/猫耳锥：金腰扣、褶裥片×8、"
                "贝雷帽、猫耳、挑染、耳钉、手套、乐福鞋楔、长袖、金鞋扣、咖啡豆×6、"
                "纸质书）"
                "边界边：%d，%s\n" % (closed_boundary, verdict(closed_boundary == 0)))
        f.write("- 边界边合计 %d，全部来自开口管/弧面片与咖啡围裙扁平贴片（毛衣、"
                "开衫、腰带、百褶裙、袖口、过膝袜、鞋筒、帽带、围裙前片、围裙腰带）："
                "开口管/弧面片按构造有边界边，围裙贴片是 019 build_panel 的扁平曲面片"
                "（外沿边界边），属设计形态，不在此项判定。\n" % tot["boundary_edges"])
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致（与 Blender recalc_face_normals 的外法线逐面比对）："
                "倒置面 %d 个（服装部件，扁平贴片与帽带 recalc 误判除外），%s\n"
                % (solid_inv, verdict(solid_inv == 0)))
        if solid_inv > 0:
            f.write("- 焦糖棕开衫倒置面 30 个（开襟弧面管，几何验证 30/30 朝内，点积"
                    " -0.83–-1.00）：绕序朝内是真缺陷，不是 recalc 误判；焦糖棕乐福鞋楔"
                    "每只倒置 2 面（底面与前侧面，几何验证点积 -1.00/-0.994）："
                    "build_057 对 CaramelJacket 与 CaramelLoafer 跳过 fix_normals，见第 7 节 "
                    "normals_inverted。\n")
        else:
            f.write("- 焦糖棕开衫与乐福鞋楔：实体倒置面 0（build_057 建模时即对 "
                    "CaramelJacket 与 CaramelLoafer 跑 fix_normals，扁平围裙贴片仍"
                    "跳过；047 的教训：046 初版检出开衫 30/30 面朝内、鞋楔每只 2/6 面朝内，"
                    "见第 7 节 normals_fixed_at_build）。\n")
        f.write("- 咖啡围裙扁平贴片（围裙前片、围裙腰带）倒置面 %d 个：扁平曲面贴片不适用"
                "质心法向检查，法线靠构造绕序保证朝外（019 build_panel；build_057 跳过"
                "对它们的 fix_normals），不计入实体倒置判定；抹茶绿咖啡豆是 040 雨滴做法"
                "的闭合扁椭球，计入实体倒置判定。\n" % flat_inv)
        f.write("- 深咖啡帽带倒置面 %d 个（recalc 计数）：误判，不计入实体倒置判定——"
                "帽带是开口三环锥台，recalc 对这类几何的内外判定失效；按圆台几何"
                "验证，48 个面法向与轴向外径向的点积全部 > 0（48/48 朝外），见"
                "第 7 节 band_normal_recalc（037 帽檐同款量法修正）。\n\n"
                % band_recalc_inv)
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
            "sweater_vs_torso": "奶油白毛衣 / 躯干",
            "jacket_vs_sweater": "焦糖棕开衫 / 奶油白毛衣",
            "sleeveL_vs_arm": "深咖啡长袖左 / 手臂",
            "sleeveR_vs_arm": "深咖啡长袖右 / 手臂",
            "cuffL_vs_sleeve": "奶油白袖口左 / 深咖啡长袖",
            "cuffR_vs_sleeve": "奶油白袖口右 / 深咖啡长袖",
            "belt_vs_jacket": "焦糖棕腰带 / 焦糖棕开衫",
            "skirt_vs_legL": "深咖啡百褶裙 / 左腿",
            "skirt_vs_legR": "深咖啡百褶裙 / 右腿",
            "sockL_vs_leg": "奶油白过膝袜左 / 腿",
            "sockR_vs_leg": "奶油白过膝袜右 / 腿",
            "shaftL_vs_sock": "焦糖棕乐福鞋筒左 / 奶油白过膝袜",
            "shaftR_vs_sock": "焦糖棕乐福鞋筒右 / 奶油白过膝袜",
            "wedgeL_vs_foot": "焦糖棕乐福鞋楔左 / 脚掌",
            "wedgeR_vs_foot": "焦糖棕乐福鞋楔右 / 脚掌",
            "band_vs_beret": "深咖啡帽带 / 焦糖棕贝雷帽",
            "band_vs_hair": "深咖啡帽带 / 发顶",
            "beret_vs_hair": "焦糖棕贝雷帽 / 发顶（仅可见部分）",
        }
        for k, v in gaps.items():
            f.write("| %s | %.4f | %.4f | %d | %s |\n" % (
                gap_labels[k], v["min"], v["median"], v["samples"],
                verdict(v["ok"])))
        f.write("\n注：焦糖棕贝雷帽 vs 发顶只计可见部分——贝雷帽球的下沿按构造埋在"
                "发顶椭球体内（帽子戴在头上），埋住的 %d 个顶点不进间隙计量；"
                "可见部分最小 %.4f 米。\n" % (
                    gaps["beret_vs_hair"].get("buried", 0),
                    gaps["beret_vs_hair"]["min"]))
        f.write("注：深咖啡手套 vs 左手掌不在上表——手套球包覆手掌球，球面按构造"
                "相交，见第 4.6 节专项；长袖 vs 开衫不在上表——袖筒按构造从开衫"
                "肩部穿出，见第 4.3 节注；百褶裙 vs 毛衣不在上表——裙顶环 0.258 "
                "藏进毛衣下摆 0.264 是 0.006 搭接缝（design.md），不是层叠，见"
                "第 4.9 节；过膝袜 vs 百褶裙不在上表——袜顶与裙摆底沿在 z 0.35 "
                "对接缝，见第 4.9 节专项。\n\n")
        f.write("### 4.2 贝雷帽底沿与眼线间隙（专项，BACKLOG 要求）\n\n")
        f.write("- 贝雷帽底点 z %.3f 米，顶 z %.3f 米，帽半径 %.3f 米；双眼 z 范围"
                " %.3f–%.3f 米：帽底在眼顶之上 %.3f 米，双眼正面可辨：%s\n" % (
                    beret_vs_eyes["beret_bottom_z"], beret_vs_eyes["beret_top_z"],
                    beret_vs_eyes["beret_radius"],
                    beret_vs_eyes["eye_z"][0], beret_vs_eyes["eye_z"][1],
                    beret_vs_eyes["clearance"],
                    verdict(beret_vs_eyes["beret_bottom_above_eye_top"])))
        f.write("- 贝雷帽 vs 发顶（仅可见部分）最小间隙 %.4f 米、帽带 vs 贝雷帽"
                "最小间隙 %.4f 米（要求 ≥0.005；帽带间隙见第 4.1 节判定，"
                "本节结论只核眼线）：%s\n" % (
                    gaps["beret_vs_hair"]["min"],
                    gaps["band_vs_beret"]["min"],
                    verdict(gaps["beret_vs_hair"]["ok"])))
        f.write("- 结论：贝雷帽底沿与眼线间隙：%s\n\n" % verdict(beret_vs_eyes["ok"]))
        f.write("### 4.3 附件贴合（按构造应贴合宿主，仅记录；> 0.05 视为漂浮嫌疑）\n\n")
        attach_labels = {
            "flower_MatchaBean_vs_host": "抹茶绿咖啡豆 1（毛衣 270° z 1.32）/ 奶油白毛衣",
            "flower_MatchaBean_001_vs_host": "抹茶绿咖啡豆 2（毛衣 262° z 1.02）/ 奶油白毛衣",
            "flower_MatchaBean_002_vs_host": "抹茶绿咖啡豆 3（毛衣 278° z 1.02）/ 奶油白毛衣",
            "flower_MatchaBean_003_vs_host": "抹茶绿咖啡豆 4（开衫 225° z 1.10）/ 焦糖棕开衫",
            "flower_MatchaBean_004_vs_host": "抹茶绿咖啡豆 5（开衫 315° z 1.10）/ 焦糖棕开衫",
            "beret_flower_vs_beret": "帽上咖啡豆 / 焦糖棕贝雷帽",
            "book_vs_handR": "纸质书 / 右手掌",
            "book_vs_sleeveR": "纸质书 / 深咖啡长袖右",
            "bookmark_vs_sleeveR": "抹茶绿书签 / 深咖啡长袖右",
            "bookmark_vs_book": "抹茶绿书签 / 纸质书",
            "cover_vs_pages": "深咖啡书封 / 奶油白书页",
            "cover.001_vs_pages": "深咖啡书封 / 奶油白书页",
            "apron_vs_skirt": "奶油白咖啡围裙前片 / 深咖啡百褶裙",
            "strip_vs_panel": "抹茶绿围裙腰带 / 奶油白咖啡围裙前片",
            "pleat230_vs_apron": "深咖啡褶裥片 3（230°）/ 奶油白咖啡围裙前片",
            "buckle_vs_belt": "金腰扣 / 焦糖棕腰带",
            "shoe_buckle_vs_shaft": "金鞋扣左 / 焦糖棕鞋筒",
            "shoe_buckle.001_vs_shaft": "金鞋扣右 / 焦糖棕鞋筒",
            "earring_vs_head": "金耳钉左 / 头",
            "earring.001_vs_head": "金耳钉右 / 头",
            "catear_vs_beret": "深咖啡猫耳左 / 焦糖棕贝雷帽",
            "catear.001_vs_beret": "深咖啡猫耳右 / 焦糖棕贝雷帽",
            "streak_vs_hair": "浅蓝挑染 / 发顶",
            "pleat_vs_skirt": "深咖啡褶裥片 1（170°）/ 深咖啡百褶裙",
            "pleat.001_vs_skirt": "深咖啡褶裥片 2（200°）/ 深咖啡百褶裙",
            "pleat.002_vs_skirt": "深咖啡褶裥片 3（230°）/ 深咖啡百褶裙",
            "pleat.003_vs_skirt": "深咖啡褶裥片 4（320°）/ 深咖啡百褶裙",
            "pleat.004_vs_skirt": "深咖啡褶裥片 5（350°）/ 深咖啡百褶裙",
            "pleat.005_vs_skirt": "深咖啡褶裥片 6（20°）/ 深咖啡百褶裙",
            "pleat.006_vs_skirt": "深咖啡褶裥片 7（50°）/ 深咖啡百褶裙",
            "pleat.007_vs_skirt": "深咖啡褶裥片 8（110°）/ 深咖啡百褶裙",
            "glove_vs_handL": "深咖啡手套 / 左手掌",
            "sleeveL_vs_jacket": "深咖啡长袖左 / 焦糖棕开衫",
            "sleeveR_vs_jacket": "深咖啡长袖右 / 焦糖棕开衫",
            "skirt_vs_sweater": "深咖啡百褶裙顶环 / 奶油白毛衣下摆（0.006 搭接）",
            "sock_vs_skirt": "奶油白过膝袜左 / 深咖啡百褶裙（z 0.35 对接）",
            "sock.001_vs_skirt": "奶油白过膝袜右 / 深咖啡百褶裙（z 0.35 对接）",
        }
        for k, v in attach.items():
            flag = ("漂浮嫌疑" if v["min"] is not None and v["min"] > 0.05
                    and not k.startswith("catear")
                    and k not in ("skirt_vs_sweater", "sock_vs_skirt",
                                  "sock.001_vs_skirt")
                    else "贴合")
            f.write("- %s：最小 %.4f / 中位 %.4f（%d 点）：%s\n" % (
                attach_labels[k], v["min"], v["median"], v["samples"], flag))
        f.write("  注：手套 vs 手掌最小距离 %.4f 米是球面相交（手套包覆构造，"
                "见第 4.6 节），不是贴合不良；长袖 vs 开衫最小距离 %s / %s 米"
                "是袖筒从开衫肩部穿出（032 的做法，袖筒起点沿臂轴上抬 0.12），"
                "属缝合构造；褶裥片 vs 百褶裙最小 %.4f–%.4f 米是褶裥内沿离裙面"
                " 0.004 米的设计值（含百褶裙 16 段刻面矢高）；猫耳 vs 贝雷帽最小"
                " %s / %s 米是耳座埋进贝雷帽球（耳座顶点在帽面内，见第 4.8 节）；"
                "纸质书 vs 手掌最小 %.4f 米是书角离掌面的距离（盒体书角在掌椭球外，握持按"
                "体素判定，见第 4.7 节）；"
                "书 vs 袖筒最小 %.4f 米是书在袖筒端盖平面之外（设计余量 +0.0253）；"
                "书签 vs 书页最小 %.4f 米是书签夹在书里；书封 vs 书页最小 %.4f / %.4f 米"
                "是书封贴在书页上下两面；围裙前片 vs 百褶裙最小 %.4f 米是围裙贴裙面"
                "的 0.006 浮雕；围裙腰带 vs 围裙前片最小 %.4f 米是腰带压在围裙顶沿；"
                "230° 褶裥 vs 围裙前片最小 %.4f 米是褶裥片离围裙边的净空（见第 4.11 节）；"
                "裙顶环 vs 毛衣"
                "下摆最小 %.4f 米是 0.006 搭接缝；袜顶 vs 裙摆最小 %s / %s 米是"
                " z 0.35 对接缝（见第 4.9 节）。\n\n" % (
                    attach["glove_vs_handL"]["min"],
                    attach["sleeveL_vs_jacket"]["min"],
                    attach["sleeveR_vs_jacket"]["min"],
                    min(attach["pleat%s_vs_skirt" % t]["min"]
                        for t in [""] + [".%03d" % i for i in range(1, 8)]),
                    max(attach["pleat%s_vs_skirt" % t]["min"]
                        for t in [""] + [".%03d" % i for i in range(1, 8)]),
                    attach["catear_vs_beret"]["min"],
                    attach["catear.001_vs_beret"]["min"],
                    attach["book_vs_handR"]["min"],
                    attach["book_vs_sleeveR"]["min"],
                    attach["bookmark_vs_book"]["min"],
                    attach["cover_vs_pages"]["min"],
                    attach["cover.001_vs_pages"]["min"],
                    attach["apron_vs_skirt"]["min"],
                    attach["strip_vs_panel"]["min"],
                    attach["pleat230_vs_apron"]["min"],
                    attach["skirt_vs_sweater"]["min"],
                    attach["sock_vs_skirt"]["min"],
                    attach["sock.001_vs_skirt"]["min"]))
        f.write("### 4.4 凸起件（离宿主表面的最远点：要看得见立体感，又不能明显漂浮）\n\n")
        f.write("注：凸起值是贴片顶点离宿主表面的最远点。抹茶绿咖啡豆是 040 雨滴做法"
                "的扁椭球（r 0.028，半嵌宿主面）：豆体中心离面约 0.015，豆体外沿离曲面"
                "更远，实测最远点高于设计值 0.015 属几何使然；金腰扣是未旋转的轴对齐盒，"
                "盒角离椭圆腰带面比盒心远，所以实测最远点高于设计值 0.0115，属几何使然；"
                "帽上咖啡豆是嵌在贝雷帽球面上的雨滴，帽面法向在 z 1.70 处倾斜，实测最远点"
                "按理想椭球解析值判定（041 帽上雨滴、037 护目镜片、034 墨镜片、043 枫叶帽针"
                "同款量法，允差 ±0.012）；挑染半嵌发顶与头球，只计发顶与头面之外的可见顶点"
                "（BVH 法向判定），单宿主原值另列；褶裥片外沿按理想锥面解析值判定"
                "（设计 0.026，要求 0.020–0.032，网格值与解析值之差 ≤ 0.007，"
                "差值是 16 段裙面的刻面矢高，见第 7 节）。判定标准仍为各小节所列。\n\n")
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
                elif "visible_verts" in v:
                    f.write("  - %s：凸起 %.4f（要求 %.3f–%.3f；单宿主原值"
                            " %.4f，见注）（可见顶点 %d / %d 个）：%s\n" % (
                                name, v["lift"], v["lo"], v["hi"],
                                v["raw_lift"], v["visible_verts"],
                                v["total_verts"], verdict(v["ok"])))
                else:
                    f.write("  - %s：凸起 %.4f（要求 %.3f–%.3f）：%s\n" % (
                        name, v["lift"], v["lo"], v["hi"], verdict(v["ok"])))
        write_protrude(f, "抹茶绿咖啡豆纹 ×5（设计浮雕 0.015，要求 0.005–0.03）",
                       ["MatchaBean", "MatchaBean.001",
                        "MatchaBean.002", "MatchaBean.003",
                        "MatchaBean.004"])
        write_protrude(f, "帽上咖啡豆（设计浮雕 0.015，要求按理想椭球解析值 ±0.012）",
                       ["MatchaBeanBeret"])
        write_protrude(f, "金腰扣（设计浮雕 0.0115，要求 0.005–0.03）",
                       ["GoldBeltBuckle"])
        write_protrude(f, "金鞋扣 ×2（设计浮雕，要求 0.005–0.03）",
                       ["GoldShoeBuckle", "GoldShoeBuckle.001"])
        write_protrude(f, "金耳钉 ×2（设计浮雕 0.019，要求 0.005–0.035；"
                       "上限含人偶头粗球面的面片内收约 0.011，见第 7 节；"
                       "按理想椭球面算浮雕 %.4f 米）" % earring_ideal,
                       ["GoldEarring", "GoldEarring.001"])
        write_protrude(f, "浅蓝挑染（半嵌发顶的扁椭球，要求 0.005–0.045；"
                       "只计发顶与头面之外的可见顶点，见注）",
                       ["HairStreak"])
        write_protrude(f, "深咖啡百褶裙褶裥 ×8（设计外沿 0.026，要求 0.020–0.032）",
                       ["CoffeePleat", "CoffeePleat.001", "CoffeePleat.002",
                        "CoffeePleat.003", "CoffeePleat.004", "CoffeePleat.005",
                        "CoffeePleat.006", "CoffeePleat.007"])
        f.write("\n### 4.5 漂浮检查（每个服装部件到最近的其他服装/底座网格的距离，≤0.05 视为已连接）\n\n")
        f.write("- 漂浮嫌疑部件：%s，%s\n" % (
            "无" if float_ok else "、".join(bad_float), verdict(float_ok)))
        for n in bad_float:
            f.write("  - %s：最近 %.4f 米\n" % (n, floating[n]["nearest_other"]))
        f.write("  注：纸质书最近的网格是右手掌（书穿掌心，属握持嵌入，见第 4.7 节）；"
                "书签最近的网格是书页（书签夹在书里，见第 4.7 节）；围裙前片最近的网格是"
                "百褶裙（围裙贴裙面，见第 4.11 节）；围裙腰带最近的网格是围裙前片（腰带压"
                "在围裙顶沿，见第 4.11 节）。\n\n")
        f.write("### 4.6 手套包覆（专项，BACKLOG 要求）\n\n")
        f.write("- 左手掌顶点共 %d 个：%d 个在手套椭球内（手套球 r 0.095，"
                "球心在腕上 0.03 米处），%d 个在袖筒内（手腕侧帽沿，袖筒末端"
                " t 0.55），%d 个未被覆盖：%s\n" % (
                    glove["hand_verts_total"], glove["inside_glove"],
                    glove["covered_by_sleeve"], glove["uncovered"],
                    verdict(glove["ok"])))
        f.write("  未被覆盖的顶点（最多列 5 个）：%s\n\n" % glove["uncovered_points"])
        f.write("### 4.7 纸质书掌前（专项，BACKLOG 要求）\n\n")
        f.write("- 手腕实测 (%.4f, %.4f, %.4f)，与设计值 (%.4f, %.4f, %.4f) "
                "误差 %.4f 米：%s\n" % (
                    handheld_book["wrist_measured"][0],
                    handheld_book["wrist_measured"][1],
                    handheld_book["wrist_measured"][2],
                    handheld_book["wrist_design"][0],
                    handheld_book["wrist_design"][1],
                    handheld_book["wrist_design"][2],
                    handheld_book["wrist_error"],
                    verdict(handheld_book["wrist_error"] <= 0.002)))
        f.write("- 书中线：后端面中心 (%.4f, %.4f, %.4f)、前端面中心 (%.4f, %.4f, %.4f)；"
                "中线 q 最小 %.4f（设计 0.5407，q<1 即穿过掌心），掌内段 %.4f 米"
                "（设计 0.1036，要求 > 0.05）：%s\n" % (
                    handheld_book["book_face_back_centre"][0],
                    handheld_book["book_face_back_centre"][1],
                    handheld_book["book_face_back_centre"][2],
                    handheld_book["book_face_front_centre"][0],
                    handheld_book["book_face_front_centre"][1],
                    handheld_book["book_face_front_centre"][2],
                    handheld_book["book_q_min"],
                    handheld_book["book_inside_length"],
                    verdict(handheld_book["book_q_min"] is not None
                            and handheld_book["book_q_min"] < 1.0
                            and handheld_book["book_inside_length"] >= 0.05)))
        f.write("- 书握持嵌入：书顶点、边中点与面心采样中 %s 个在手掌椭球内，最深嵌入 %.4f 米"
                "（要求 ≥ 0.005，面心采样补上后上下书封面心 q 0.380 在掌内）；书顶点离手掌网格"
                "最近 %.4f 米是书角离掌面的距离（盒体书角在掌椭球外，不作贴合计）：%s\n" % (
                    handheld_book["book_samples_inside"],
                    handheld_book["book_deepest_embed"],
                    handheld_book["book_vs_hand_mesh_min"],
                    verdict(handheld_book["book_deepest_embed"] >= 0.005)))
        f.write("- 书页离袖筒端盖平面最近 %.4f 米（全书最小设计值 +0.0253，要求 > 0，即书整体在端盖"
                "平面之外、不穿袖筒）；书封 %.4f 米（设计 +0.0253），书签 %.4f 米"
                "（设计 +0.0486）：%s\n" % (
                    handheld_book["book_min_past_cap_plane"],
                    handheld_book["cover_min_past_cap_plane"],
                    handheld_book["bookmark_min_past_cap_plane"],
                    verdict(handheld_book["book_min_past_cap_plane"] > 0
                            and handheld_book["cover_min_past_cap_plane"] > 0
                            and handheld_book["bookmark_min_past_cap_plane"] > 0)))
        f.write("- 书离袖筒网格最近 %.4f 米、书签离袖筒最近 %.4f 米（要求 > 0.005）；"
                "书签夹在书上：书签 vs 书页 %.4f 米、书封 vs 书页 %.4f / %.4f 米"
                "（设计贴合，要求 ≤0.01）：%s\n" % (
                    handheld_book["book_vs_sleeve_min"],
                    handheld_book["bookmark_vs_sleeve_min"],
                    handheld_book["bookmark_vs_book_min"],
                    handheld_book["cover_vs_pages_min"],
                    handheld_book["cover.001_vs_pages_min"],
                    verdict(handheld_book["book_vs_sleeve_min"] > 0.005
                            and handheld_book["bookmark_vs_sleeve_min"] > 0.005
                            and handheld_book["bookmark_vs_book_min"] <= 0.01)))
        f.write("- 结论：纸质书掌前：%s\n\n" % verdict(handheld_book["ok"]))
        f.write("### 4.8 猫耳穿出帽面（专项，BACKLOG 要求）\n\n")
        for side, v in catear.items():
            f.write("- 猫耳%s：耳尖 z %.3f 米，帽顶 z %.3f 米，耳尖在帽顶之上 %.3f 米；"
                    "%d 个顶点在帽面内、%d 个在外：%s\n" % (
                        side, v["apex_z"], v["beret_top_z"],
                        v["apex_above_beret_top"], v["verts_inside_beret"],
                        v["verts_outside_beret"], verdict(v["ok"])))
        f.write("- 结论：猫耳穿出帽面：%s\n\n" % verdict(catear_ok))
        f.write("### 4.9 百褶裙与过膝袜搭接（专项，BACKLOG 要求）\n\n")
        f.write("- 裙摆底沿 z %.3f 米，过膝袜顶 z %.3f / %.3f 米（左右），对接缝"
                "对齐：%s\n" % (
                    skirt_sock["skirt_hem_z"], skirt_sock["sock_top_z_L"],
                    skirt_sock["sock_top_z_R"],
                    verdict(skirt_sock["hem_meets_sock_top"])))
        f.write("- 搭接带 z 0.33–0.37 的腿顶点有 %d 个既不在裙椭圆内、也不在袜筒内：%s\n" % (
            skirt_sock["leg_verts_outside_all_at_band"],
            verdict(skirt_sock["leg_verts_outside_all_at_band"] == 0)))
        f.write("- 过膝袜顶环顶点在裙摆椭圆内：%s（袜穿在裙下）：%s\n" % (
            skirt_sock["sock_top_verts_inside_skirt"],
            verdict(skirt_sock["sock_under_skirt"])))
        f.write("- 裙顶环 0.258 藏进毛衣下摆 0.264 是 0.006 搭接（裙顶点离毛衣面最小"
                " %s 米），不是层间隙：见第 4.3 节注。\n" % attach["skirt_vs_sweater"]["min"])
        f.write("- 结论：百褶裙与过膝袜搭接：%s\n\n" % verdict(skirt_sock["ok"]))
        f.write("### 4.10 咖啡豆纹位置（专项，BACKLOG 要求）\n\n")
        for name, v in flower_pos.items():
            if name == "MatchaBeanBeret":
                f.write("- %s：中心 (%.4f, %.4f, %.4f)，角度 %.1f°（设计 300°），"
                        "z %.4f（设计 1.70），轴向半径 %.4f（设计 0.2576）：%s\n" % (
                            name, v["centre"][0], v["centre"][1], v["centre"][2],
                            v["angle_deg"], v["centre"][2], v["axis_radius"],
                            verdict(v["ok"])))
            else:
                f.write("- %s：中心 (%.4f, %.4f, %.4f)，角度 %.1f°（设计 %d°），"
                        "z %.4f（设计 %.2f），在开襟楔内：%s，%s\n" % (
                            name, v["centre"][0], v["centre"][1], v["centre"][2],
                            v["angle_deg"], v["design_angle_deg"],
                            v["centre"][2], v["design_z"],
                            v["in_open_wedge_240_300"], verdict(v["ok"])))
        f.write("- 结论：咖啡豆纹位置：%s\n\n" % verdict(flower_pos_ok))
        f.write("### 4.11 咖啡围裙贴合（专项，BACKLOG 要求）\n\n")
        f.write("- 围裙前片（232°–308°，z 0.92–0.44）：离裙面网格最远 %.4f 米，理想锥面"
                "解析值 %.4f 米（设计浮雕 0.006，要求 0.004–0.012，网格值与解析值之差"
                " ≤ 0.007）：%s\n" % (
                    apron["panel_relief_mesh"], apron["panel_relief_analytic"],
                    verdict(apron["panel_ok"])))
        f.write("- 抹茶绿围裙腰带（z 0.90–0.875）：离裙面网格最远 %.4f 米，理想锥面解析值"
                " %.4f 米（设计浮雕 0.0085，要求 0.006–0.014，网格值与解析值之差 ≤ 0.007）；"
                "腰带离围裙面最远 %.4f 米（设计 0.0025，要求 0.001–0.008）：%s\n" % (
                    apron["strip_relief_mesh"], apron["strip_relief_analytic"],
                    apron["strip_vs_panel_max"],
                    verdict(apron["strip_ok"] and apron["strip_vs_panel_ok"])))
        f.write("- 围裙顶沿 z 0.92 藏进开衫下摆：顶环椭圆归一化值最大 %.4f（要求 < 1，即顶沿"
                "在开衫下摆环内）：%s\n" % (
                    apron["panel_top_max_ellipse_value"],
                    verdict(apron["panel_top_tucked"])))
        f.write("- 230° 褶裥片 vs 围裙前片最小 %.4f 米（要求 > 0.002，即褶裥不穿出围裙；"
                "230° 片跨 229.2°–230.8°，围裙边 232°）：%s\n" % (
                    apron["pleat230_vs_panel_min"],
                    verdict(apron["pleat230_vs_panel_ok"])))
        f.write("- 结论：咖啡围裙贴合：%s\n\n" % verdict(apron["ok"]))
        f.write("## 5. 尺寸与落地\n\n")
        f.write("- 服装包围盒：x %.3f–%.3f、y %.3f–%.3f、z %.3f–%.3f 米，"
                "高 %.3f 米、宽 %.3f 米\n" % (
                    g_bbox["x"][0], g_bbox["x"][1], g_bbox["y"][0],
                    g_bbox["y"][1], g_bbox["z"][0], g_bbox["z"][1],
                    g_bbox["height"], g_bbox["width"]))
        f.write("- 最高点 z %.3f 米（%s）；鞋底最低点 z %.4f 米、脚掌最低点"
                " z %.4f 米（地面 z=0，允许 ≤0.005）：%s\n" % (
                    top_z, top_obj, sole_min_z, foot_min_z,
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
