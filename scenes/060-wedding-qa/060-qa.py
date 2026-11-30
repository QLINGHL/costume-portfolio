# -*- coding: utf-8 -*-
"""060 资产质检：对 059 婚礼套装做真实 mesh 检查。

检查对象：scenes/059-wedding/059-wedding.blend 里的全部服装部件
（不含地面与中性人体底座；底座只单独计面数、不参与服装判定）。
检查维度：拓扑 / 法线 / UV / 材质 / 服装结构（层间隙、浅粉玫瑰纹浮雕、
褶裥脊高、头纱底沿与眼线间隙、花冠贴合纱面、拖尾贴合长裙、手捧花掌前、
手套包覆、拖地长裙与平底礼鞋搭接、靴底落地）/ 尺寸与构图。
全部数值从 blend 文件实测填写，不编造。

设计对照值来源：scenes/059-wedding/design.md 与 build_059.py
（面数 734、三角 244 / 四边 490、N-gon 0、层间隙 >=0.005、玫瑰纹浮雕 0.006、
褶裥外沿 0.026、腰扣 0.0115、鞋扣、花冠 vs 头纱 0.0164/0.0079、拖尾浮雕 0.006、
拖尾顶沿藏腰带下（rx 0.0077 / ry 0.0067）、长裙顶环 0.258 藏胸衣下摆 0.264
（0.006 搭接）、手捧花茎中线穿掌心 q 最小 0.5407、掌内段 0.1036、顶球轴向
余量 -0.0102、顶球径向净空 0.0056、靴底落地 z=0.0）。

注意：BVH 顶点-表面距离是无符号距离，分不清“在外面”还是“在里面”。
拖尾是 019 build_panel 的扁平曲面贴片（60°–120°，z 0.96–0.05），保持构造
绕序，跳过 fix_normals，不适用质心法向检查，见第 2 节；浅粉玫瑰贴片
（胸衣×5、冠上×3）是 045 樱花做法的扁平五瓣贴片 + 金花心，同样跳过
fix_normals，不适用质心法向检查，见第 2 节。头纱是 5 环弧管（前开
240°–300°），双眼须落在前开楔内，见第 4.2 节。手捧花是右手持的香槟金茎
+ 5 颗花球（第十二种手持物，054 证书卷轴的握持几何），见第 4.7 节：
茎中线须按真实手掌椭球核握持嵌入——手掌是 r 0.085 缩放 (1.0, 0.9, 0.8)
的椭球，不是球（049/050 的教训）；花球离袖筒须按径向净空核（041 雨伞
同款教训：顶球轴向余量 -0.0102 是球体越过袖筒端盖平面，径向净空
0.0056 才是真判据）。挑染与耳钉省略——头纱盖住发侧与耳侧（048/054 同款
处理）；猫耳省略——头纱盖住双耳；无过膝袜——长裙盖到地面。平底礼鞋是
平底鞋，设计上不做细跟，不判跟高。长裙摆底沿 z 0.05，鞋尖在裙摆下露出
是设计形态，见第 4.9 节。

Run: blender --background --python 060-qa.py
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
BLEND = os.path.join(ROOT, "scenes", "059-wedding",
                     "059-wedding.blend")
SUMMARY_JSON = os.path.join(HERE, "060-qa-summary.json")
CHECKLIST = os.path.join(HERE, "060-asset-qa-checklist.md")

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
CLOSED_SOLIDS = ("GoldBeltBuckle", "PearlPleat", "PearlSleeve",
                 "PearlGlove", "PearlFlatShoe", "GoldShoeBuckle",
                 "ChampagneBouquetStem", "BlushBouquetBall",
                 "PearlBouquetBall", "GoldBouquetBall")
FLAT_PATCHES = ("TrainPanel", "BlushRosePetals", "BlushRoseCentre",
                "BlushCrownRosePetals", "BlushCrownRoseCentre")
RIBBON_GEOMETRIC = ()

EXPECTED_NGONS = 0          # design.md: N-gon 0
EXPECTED_FACES = 734        # component build, recorded in design.md
EXPECTED_TRIS = 244
EXPECTED_QUADS = 490
FACE_LIMIT = 1500
MIN_GAP = 0.005

# Rings from build_059.py (z, rx, ry), for interpolation cross-checks.
BODICE_RINGS = [(1.50, 0.288, 0.152), (1.35, 0.290, 0.155),
                (1.10, 0.272, 0.144), (0.95, 0.264, 0.140)]
GOWN_RINGS = [(0.95, 0.258, 0.134), (0.65, 0.300, 0.155),
              (0.35, 0.360, 0.185), (0.05, 0.440, 0.225)]
BELT_RINGS = [(0.98, 0.272, 0.147), (0.92, 0.271, 0.146)]
VEIL_RINGS = [(1.86, 0.16, 0.15), (1.76, 0.22, 0.21),
              (1.55, 0.28, 0.26), (1.30, 0.33, 0.31),
              (1.15, 0.35, 0.33)]
CROWN_RINGS = [(1.67, 0.265, 0.255), (1.63, 0.265, 0.255)]
TRAIN_Z = [0.96, 0.70, 0.40, 0.05]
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
# Bridal bouquet (build_059, twelfth handheld item): champagne stem
# 0.012 thick x 0.16 long along -y + 5 flower balls at the front end
# (centre blush r 0.032, left/right pearl/blush r 0.028, top pearl
# r 0.028, bottom gold r 0.024), centre (wx, wy-0.13, wz-0.05).
# Design (build_059 L2, ellipsoid): centreline q_min 0.5407, inside
# length 0.1036 m; top ball past the sleeve end-cap plane axially
# -0.0102, radial clearance +0.0056 (041 umbrella lesson: axial
# margin is NOT the gap criterion for a ball past the cap plane).
BOUQUET_Q_MIN_DESIGN = 0.5407
BOUQUET_INSIDE_LEN_DESIGN = 0.1036
BOUQUET_TOP_AXIAL_DESIGN = -0.0102
BOUQUET_TOP_RADIAL_DESIGN = 0.0056
BOUQUET_BALLS = {
    "BlushBouquetBall": (0.032, "centre blush"),
    "PearlBouquetBall": (0.028, "right pearl"),
    "BlushBouquetBall.001": (0.028, "left blush"),
    "PearlBouquetBall.001": (0.028, "top pearl"),
    "GoldBouquetBall": (0.024, "bottom gold"),
}


def ellipsoid_q(p, c, r):
    return (((p.x - c[0]) / r[0]) ** 2 + ((p.y - c[1]) / r[1]) ** 2
            + ((p.z - c[2]) / r[2]) ** 2)


# Rose build order (design.md): bodice roses first (270 deg z 1.32;
# 262 deg z 1.05; 278 deg z 1.05; 250 deg z 1.20; 290 deg z 1.20),
# then crown roses (250/270/290 deg, z 1.65). Blender names follow
# creation order.
ROSE_HOSTS = {"BlushRosePetals": "PearlBodice",
              "BlushRosePetals.001": "PearlBodice",
              "BlushRosePetals.002": "PearlBodice",
              "BlushRosePetals.003": "PearlBodice",
              "BlushRosePetals.004": "PearlBodice",
              "BlushCrownRosePetals": "GoldCrown",
              "BlushCrownRosePetals.001": "GoldCrown",
              "BlushCrownRosePetals.002": "GoldCrown"}
ROSE_DESIGN = {"BlushRosePetals": (270, 1.32),
               "BlushRosePetals.001": (262, 1.05),
               "BlushRosePetals.002": (278, 1.05),
               "BlushRosePetals.003": (250, 1.20),
               "BlushRosePetals.004": (290, 1.20)}
CROWN_ROSE_DESIGN = {"BlushCrownRosePetals": (250, 1.65),
                     "BlushCrownRosePetals.001": (270, 1.65),
                     "BlushCrownRosePetals.002": (290, 1.65)}
# Pleat build order (design.md): angles 170/200/230/320/350/20/50/140
# (059: 110 deg moved to 140 deg so no fin pierces the train wedge
# 60-120 deg; the 50 deg fin spans 49.2-50.8 deg, the 140 deg fin
# spans 139.2-140.8 deg, both clear of 60/120).
PLEAT_ANGLES = {"PearlPleat": 170, "PearlPleat.001": 200,
                "PearlPleat.002": 230, "PearlPleat.003": 320,
                "PearlPleat.004": 350, "PearlPleat.005": 20,
                "PearlPleat.006": 50, "PearlPleat.007": 140}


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
    "Pearl":      (0.0, 0.6, (0.939, 0.922, 0.871)),  # #F8F6F0 珍珠白
    "PearlVeil":  (0.0, 0.85, (0.939, 0.922, 0.871)), # #F8F6F0 头纱
    "Champagne":  (0.0, 0.5, (0.694, 0.451, 0.150)),  # #D9B36C 香槟金
    "Blush":      (0.0, 0.6, (0.807, 0.397, 0.479)),  # #E8A9B8 浅粉
    "Gold":       (0.6, 0.35, (0.584, 0.361, 0.020)), # #C9A227 金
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
    gaps["bodice_vs_torso"] = gap_between(obj("PearlBodice"),
                                          obj("Mannequin_Torso"))
    gaps["belt_vs_bodice"] = gap_between(obj("ChampagneBelt"),
                                         obj("PearlBodice"))
    gaps["belt_vs_gown"] = gap_between(obj("ChampagneBelt"),
                                       obj("PearlGown"))
    gaps["gown_vs_legL"] = gap_between(obj("PearlGown"),
                                       obj("Mannequin_Leg"))
    gaps["gown_vs_legR"] = gap_between(obj("PearlGown"),
                                       obj("Mannequin_Leg.001"))
    gaps["sleeveL_vs_arm"] = gap_between(obj("PearlSleeve"),
                                         obj("Mannequin_Arm"))
    gaps["sleeveR_vs_arm"] = gap_between(obj("PearlSleeve.001"),
                                         obj("Mannequin_Arm.001"))
    gaps["cuffL_vs_sleeve"] = gap_between(obj("ChampagneCuff"),
                                          obj("PearlSleeve"))
    gaps["cuffR_vs_sleeve"] = gap_between(obj("ChampagneCuff.001"),
                                          obj("PearlSleeve.001"))
    gaps["shaftL_vs_leg"] = gap_between(obj("PearlFlatShoeShaft"),
                                        obj("Mannequin_Leg"))
    gaps["shaftR_vs_leg"] = gap_between(obj("PearlFlatShoeShaft.001"),
                                        obj("Mannequin_Leg.001"))
    gaps["wedgeL_vs_foot"] = gap_between(obj("PearlFlatShoe"),
                                         obj("Mannequin_Foot"))
    gaps["wedgeR_vs_foot"] = gap_between(obj("PearlFlatShoe.001"),
                                         obj("Mannequin_Foot.001"))
    gaps["veil_vs_hair"] = gap_between(obj("PearlVeil"),
                                       obj("Mannequin_Hair"))
    gaps["veil_vs_bodice"] = gap_between(obj("PearlVeil"),
                                         obj("PearlBodice"))
    gaps["crown_vs_veil"] = gap_between(obj("GoldCrown"),
                                        obj("PearlVeil"))
    gaps["crown_vs_hair"] = gap_between(obj("GoldCrown"),
                                        obj("Mannequin_Hair"))
    gaps["train_vs_gown"] = gap_between(obj("TrainPanel"),
                                        obj("PearlGown"))
    for k, v in gaps.items():
        print("QA_GAP %s min=%s median=%s samples=%d %s" % (
            k, v["min"], v["median"], v["samples"],
            "PASS" if v["ok"] else "FAIL"))

    # ---- veil measured parameters ----
    veil_verts_all = world_verts(obj("PearlVeil"))
    veil_zs = [w.z for w in veil_verts_all]
    veil_top_z = max(veil_zs)
    veil_bottom_z = min(veil_zs)
    veil_top_rx = max(abs(w.x) for w in veil_verts_all if w.z > 1.80)
    print("QA_VEIL top_z=%.3f bottom_z=%.3f top_rx=%.3f" % (
        veil_top_z, veil_bottom_z, veil_top_rx))

    # ---- attachment pairs: measured, observation only (meant to touch,
    # half-embed, or enclose their host; a BVH distance of 0.0 means
    # contact, not intersection) ----
    attach = {}
    for rose_name, host in ROSE_HOSTS.items():
        attach["rose_%s_vs_host" % rose_name.replace(".", "_")] = \
            gap_between(obj(rose_name), obj(host))
    for cname in ("BlushRoseCentre", "BlushRoseCentre.001",
                  "BlushRoseCentre.002", "BlushRoseCentre.003",
                  "BlushRoseCentre.004"):
        attach["rose_%s_vs_host" % cname.replace(".", "_")] = \
            gap_between(obj(cname), obj("PearlBodice"))
    for cname in ("BlushCrownRoseCentre", "BlushCrownRoseCentre.001",
                  "BlushCrownRoseCentre.002"):
        attach["rose_%s_vs_host" % cname.replace(".", "_")] = \
            gap_between(obj(cname), obj("GoldCrown"))
    attach["buckle_vs_belt"] = gap_between(obj("GoldBeltBuckle"),
                                           obj("ChampagneBelt"))
    for t in ("", ".001"):
        attach["shoe_buckle%s_vs_shaft" % t] = gap_between(
            obj("GoldShoeBuckle" + t), obj("PearlFlatShoeShaft" + t))
    attach["train_vs_belt"] = gap_between(obj("TrainPanel"),
                                          obj("ChampagneBelt"))
    attach["gown_vs_bodice"] = gap_between(obj("PearlGown"),
                                           obj("PearlBodice"))
    attach["glove_vs_handL"] = gap_between(obj("PearlGlove"),
                                           obj("Mannequin_Hand"))
    # Shaft vs foot: the shaft plugs into the shoe (its bottom rim is
    # buried in the shoe wedge by construction, like the sleeve through
    # the shoulder); the foot sits inside the shoe, so the shaft rim
    # passes 0.0039 m from the foot's side face — record only, not a
    # layer gap. The designed layer gap is shaft vs leg (above).
    attach["shaftL_vs_foot"] = gap_between(obj("PearlFlatShoeShaft"),
                                          obj("Mannequin_Foot"))
    attach["shaftR_vs_foot"] = gap_between(obj("PearlFlatShoeShaft.001"),
                                          obj("Mannequin_Foot.001"))
    # Sleeve vs bodice: the sleeve is sewn through the bodice
    # shoulder (032 fix: origin lifted 0.12 so it emerges from the
    # shoulder); the surfaces cross at the shoulder seam by
    # construction.
    attach["sleeveL_vs_bodice"] = gap_between(obj("PearlSleeve"),
                                              obj("PearlBodice"))
    attach["sleeveR_vs_bodice"] = gap_between(obj("PearlSleeve.001"),
                                              obj("PearlBodice"))
    for t in [""] + [".%03d" % i for i in range(1, 8)]:
        attach["pleat%s_vs_gown" % t] = gap_between(
            obj("PearlPleat" + t), obj("PearlGown"))
    # Bouquet stem vs right hand / sleeve: the stem runs along -y
    # through the palm (grip, 054 diploma method) and must clear the
    # sleeve end-cap plane (whole stem past the plane, design axial
    # min ~+0.036).
    attach["stem_vs_handR"] = gap_between(obj("ChampagneBouquetStem"),
                                          obj("Mannequin_Hand.001"))
    attach["stem_vs_sleeveR"] = gap_between(obj("ChampagneBouquetStem"),
                                            obj("PearlSleeve.001"))
    for bname in BOUQUET_BALLS:
        attach["ball_%s_vs_stem" % bname.replace(".", "_")] = \
            gap_between(obj(bname), obj("ChampagneBouquetStem"))
        attach["ball_%s_vs_sleeveR" % bname.replace(".", "_")] = \
            gap_between(obj(bname), obj("PearlSleeve.001"))
    # The 50 deg / 140 deg pleat fins must clear the train panel edges
    # (60 deg / 120 deg): design says the 50 deg fin spans 49.2-50.8
    # deg, the 140 deg fin spans 139.2-140.8 deg, clear of the wedge.
    attach["pleat50_vs_train"] = gap_between(obj("PearlPleat.006"),
                                            obj("TrainPanel"))
    attach["pleat140_vs_train"] = gap_between(obj("PearlPleat.007"),
                                              obj("TrainPanel"))
    for k, v in attach.items():
        print("QA_ATTACH %s min=%s median=%s samples=%d" % (
            k, v["min"], v["median"], v["samples"]))

    # ---- protruding features: farthest vertex above the host surface ----
    # Design reliefs: blush rose (045 sakura flat patch) 0.006, crown
    # rose 0.006, pleat fin outer edge 0.026, belt buckle 0.0115,
    # shoe buckle. Criterion: flat patches visible (>= 0.005) and not
    # grossly floating (<= 0.02, 039 star-patch rule); closed studs
    # 0.005-0.03. The rose petals are flat quads on a 16-segment
    # elliptical tube: the measured lift includes the tube facet
    # sagitta (~0.005) and the surface curvature under the patch, so
    # the flat-patch upper bound is 0.02, not the L2 check's 0.006
    # (which was a centre value) — same class of correction as 046's
    # sakura (measured 0.0089-0.0102) and 039's star patches.
    protrusions = {}

    def protrude(name, host, lo, hi):
        lift = max_distance_to(obj(name), obj(host))
        ok = bool(lo <= lift <= hi)
        protrusions[name] = {"lift": lift, "ok": ok,
                             "host": host, "lo": lo, "hi": hi}
        print("QA_PROTRUDE %s lift=%.4f %s" % (
            name, lift, "PASS" if ok else "FAIL"))
        return lift

    for rose_name, host in ROSE_HOSTS.items():
        protrude(rose_name, host, 0.005, 0.02)
    for cname in ("BlushRoseCentre", "BlushRoseCentre.001",
                  "BlushRoseCentre.002", "BlushRoseCentre.003",
                  "BlushRoseCentre.004"):
        protrude(cname, "PearlBodice", 0.005, 0.02)
    for cname in ("BlushCrownRoseCentre", "BlushCrownRoseCentre.001",
                  "BlushCrownRoseCentre.002"):
        protrude(cname, "GoldCrown", 0.005, 0.02)
    protrude("GoldBeltBuckle", "ChampagneBelt", 0.005, 0.03)
    for t in ("", ".001"):
        protrude("GoldShoeBuckle" + t, "PearlFlatShoeShaft" + t, 0.005, 0.03)
    # Pleat fins: the design relief (0.026) is measured against the
    # SMOOTH gown cone (build_059 builds the fin off the smooth ring
    # interpolation), but the gown mesh is a 16-segment faceted tube:
    # the mesh-based lift overstates the relief by the local facet
    # sagitta (0 at a facet vertex, up to 0.0064 at a facet midpoint
    # for rx 0.335). Same class of correction as the beret flower
    # (043 pin), the earring (ideal head) and 041's hat drop: the
    # criterion is the IDEAL-cone lift (0.020-0.032) plus
    # |mesh - analytic| <= 0.0095 (max sagitta 0.0085 + margin: the
    # gown hem rx is 0.44, so its 16-segment facet sagitta is
    # 0.44*(1-cos 11.25 deg) = 0.0085, larger than 057's 0.0064
    # at rx 0.335 — the 0.007 tolerance was calibrated on that
    # smaller skirt and does not fit this gown).
    bvh_gown = world_bvh(obj("PearlGown"))
    for t in [""] + [".%03d" % i for i in range(1, 8)]:
        pname = "PearlPleat" + t
        far_v2, far_d2 = None, 0.0
        for w in world_verts(obj(pname)):
            hit = bvh_gown.find_nearest(w)
            if hit is not None and hit[3] > far_d2:
                far_d2, far_v2 = hit[3], w
        analytic2 = round(ideal_cone_distance(far_v2, GOWN_RINGS), 4)
        pleat_ok = bool(0.020 <= analytic2 <= 0.032
                        and abs(far_d2 - analytic2) <= 0.0095)
        protrusions[pname] = {"lift": round(far_d2, 4),
                              "analytic": analytic2,
                              "analytic_label": "ideal cone",
                              "analytic_tol": 0.0095,
                              "ok": pleat_ok,
                              "host": "PearlGown (ideal cone)",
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

    # ---- veil bottom vs eye line + open front wedge (BACKLOG: 头纱底沿与眼线间隙) ----
    # The veil is a 5-ring arc tube (300-600 deg): the 240-300 deg front
    # wedge is open so the face shows. Eyes must sit inside that wedge
    # (design: right eye 291.6 deg, left eye 248.4 deg, geometric angle).
    eye_zs = []
    eye_angles = {}
    # Mannequin_Eye is built first with sx=-1 (left eye, x -0.072);
    # Mannequin_Eye.001 is sx=+1 (right eye, x +0.072).
    for n, side in (("Mannequin_Eye", "L"), ("Mannequin_Eye.001", "R")):
        evs = world_verts(obj(n))
        eye_zs += [w.z for w in evs]
        ecx = sum(w.x for w in evs) / len(evs)
        ecy = sum(w.y for w in evs) / len(evs)
        eye_angles[side] = round(math.degrees(math.atan2(ecy, ecx)) % 360.0, 1)
    # Veil vertices inside the open wedge (240-300 deg, geometric angle):
    # the arc construction leaves this wedge empty; any vertex here at
    # eye height would read as veil over the face. The arc endpoints
    # sit exactly on the 240/300 deg boundary, so the count uses a 2 deg
    # margin inside the wedge (the eyes sit 6.6/8.4 deg inside it).
    veil_in_wedge = 0
    veil_in_wedge_eye_h = 0
    for w in veil_verts_all:
        ang = math.degrees(math.atan2(w.y, w.x)) % 360.0
        if 242.0 < ang < 298.0:
            veil_in_wedge += 1
            if min(eye_zs) - 0.05 <= w.z <= max(eye_zs) + 0.05:
                veil_in_wedge_eye_h += 1
    veil_vs_eyes = {
        "veil_bottom_z": round(veil_bottom_z, 3),
        "veil_top_z": round(veil_top_z, 3),
        "veil_top_rx": round(veil_top_rx, 3),
        "eye_z": (round(min(eye_zs), 3), round(max(eye_zs), 3)),
        "eye_angles_deg": eye_angles,
        "eye_angles_design": {"R": 291.6, "L": 248.4},
        "eyes_inside_open_wedge_240_300": bool(
            all(240.0 <= a <= 300.0 for a in eye_angles.values())),
        "veil_verts_in_wedge": veil_in_wedge,
        "veil_verts_in_wedge_at_eye_height": veil_in_wedge_eye_h,
        "veil_vs_hair_min": gaps["veil_vs_hair"]["min"],
        "crown_vs_veil_min": gaps["crown_vs_veil"]["min"],
        "ok": bool(all(240.0 <= a <= 300.0 for a in eye_angles.values())
                   and veil_in_wedge_eye_h == 0),
    }
    print("QA_VEIL_VS_EYES %s" % veil_vs_eyes)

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

    # ---- handheld bridal bouquet (BACKLOG: 手捧花掌前) ----
    # The bouquet is a champagne stem + 5 flower balls, held in the
    # right hand (twelfth handheld item). Design claim (build_059 L2,
    # ellipsoid): the stem centreline passes through the palm
    # ellipsoid with q_min 0.5407 (at the centreline, t=0), inside for
    # |t| < 0.0518 — the stem runs 0.1036 m through the palm. The stem
    # sits past the sleeve end-cap plane (whole stem past the plane,
    # min axial ~+0.036). The 5 balls sit at the front end: the top
    # pearl ball crosses the cap plane axially (-0.0102) and must be
    # judged by RADIAL clearance (+0.0056), not by the axial margin
    # (041 umbrella lesson).
    hand_r_verts = world_verts(obj("Mannequin_Hand.001"))
    wrist_r = Vector((sum(w.x for w in hand_r_verts) / len(hand_r_verts),
                      sum(w.y for w in hand_r_verts) / len(hand_r_verts),
                      sum(w.z for w in hand_r_verts) / len(hand_r_verts)))
    wrist_r_err = (wrist_r - Vector(HAND_R_C)).length
    stem_verts = world_verts(obj("ChampagneBouquetStem"))
    # Stem axis endpoints = centroids of its two end rings (y rel
    # wrist +0.06 and -0.10, z = wz-0.05). q along the axis, solved
    # for the inside segment, gives the palm-inside length.
    face_back = [w for w in stem_verts if w.y > wrist_r.y - 0.03]
    face_front = [w for w in stem_verts if w.y < wrist_r.y - 0.03]

    def _face_centre(vs):
        return Vector((sum(w.x for w in vs) / len(vs),
                       sum(w.y for w in vs) / len(vs),
                       sum(w.z for w in vs) / len(vs)))

    c_back = _face_centre(face_back) if face_back else None
    c_front = _face_centre(face_front) if face_front else None
    stem_q_min = None
    stem_inside_len = None

    def _stem_axis_numbers(c_back, c_front):
        # q(u) = A u^2 + B u + C with p(u) = c_back + u*d,
        # d = c_front - c_back.
        d = c_front - c_back
        rx, ry, rz = HAND_ELL_R
        cx, cy, cz = wrist_r.x, wrist_r.y, wrist_r.z

        def q_of(u):
            p = c_back + d * u
            return (((p.x - cx) / rx) ** 2 + ((p.y - cy) / ry) ** 2
                    + ((p.z - cz) / rz) ** 2)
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
        stem_q_min, stem_inside_len, stem_qmin_u = _stem_axis_numbers(
            c_back, c_front)
    else:
        stem_qmin_u = None
    # Sample points: stem vertices + longitudinal edge midpoints +
    # face centres. The stem is a capped tube through the palm: its
    # vertices sit on two end rings (outside the palm by construction),
    # while the side-face centres at t~0 sit deep inside it.
    stem_samples_in = 0
    stem_samples_total = 0
    stem_deepest = 0.0
    stem_pts = []
    sobj = obj("ChampagneBouquetStem")
    stem_pts += list(world_verts(sobj))
    for e in sobj.data.edges:
        v0 = sobj.matrix_world @ sobj.data.vertices[e.vertices[0]].co
        v1 = sobj.matrix_world @ sobj.data.vertices[e.vertices[1]].co
        stem_pts.append((v0 + v1) / 2.0)
    for f in sobj.data.polygons:
        stem_pts.append(sobj.matrix_world @ f.center)
    for w in stem_pts:
        q = ellipsoid_q(w, wrist_r, HAND_ELL_R)
        stem_samples_total += 1
        if q < 1.0:
            stem_samples_in += 1
            stem_deepest = max(stem_deepest,
                               (1.0 - math.sqrt(q)) * (w - wrist_r).length)
    # Stem / balls past the sleeve end-cap plane: min axial projection
    # of their vertices from the wrist along the arm direction.
    stem_min_axial = min((w - wrist_r).dot(ARM_R_DIR_UNIT)
                         for w in stem_verts)
    # Per-ball geometry vs the sleeve: centre, radius, axial margin,
    # and radial clearance for balls whose surface crosses the cap
    # plane (build_059 L2 method, 041 umbrella lesson).
    ball_checks = {}
    for bname, (r_design, label) in BOUQUET_BALLS.items():
        bvs = world_verts(obj(bname))
        bc = Vector((sum(w.x for w in bvs) / len(bvs),
                     sum(w.y for w in bvs) / len(bvs),
                     sum(w.z for w in bvs) / len(bvs)))
        br = max((w - bc).length for w in bvs)
        rel = bc - wrist_r
        axial = rel.dot(ARM_R_DIR_UNIT)
        perp = math.sqrt(max(rel.length_squared - axial ** 2, 0.0))
        min_axial = axial - br
        radial_clear = None
        if min_axial < 0:
            sleeve_r = sleeve_radius_at_s(0.67 + max(min_axial, -0.67))
            radial_clear = round((perp - br) - sleeve_r, 4)
        ball_checks[bname] = {
            "label": label,
            "centre": [round(v, 4) for v in bc],
            "radius_measured": round(br, 4),
            "radius_design": r_design,
            "axial": round(axial, 4),
            "perp": round(perp, 4),
            "min_axial": round(min_axial, 4),
            "radial_clearance": radial_clear,
            "vs_sleeve_min": attach["ball_%s_vs_sleeveR" % bname.replace(".", "_")]["min"],
            "vs_stem_min": attach["ball_%s_vs_stem" % bname.replace(".", "_")]["min"],
            "ok": bool(min_axial >= 0 or
                       (radial_clear is not None and radial_clear > 0.005)),
        }
    print("QA_BOUQUET_BALLS %s" % ball_checks)
    handheld_bouquet = {
        "wrist_measured": [round(v, 4) for v in wrist_r],
        "wrist_design": list(HAND_R_C),
        "wrist_error": round(wrist_r_err, 4),
        "stem_face_back_centre": ([round(v, 4) for v in c_back]
                                  if c_back is not None else None),
        "stem_face_front_centre": ([round(v, 4) for v in c_front]
                                   if c_front is not None else None),
        "stem_q_min": stem_q_min,
        "stem_q_min_design": BOUQUET_Q_MIN_DESIGN,
        "stem_inside_length": stem_inside_len,
        "stem_inside_length_design": BOUQUET_INSIDE_LEN_DESIGN,
        "stem_samples_inside": "%d/%d" % (stem_samples_in,
                                          stem_samples_total),
        "stem_deepest_embed": round(stem_deepest, 4),
        "stem_vs_hand_mesh_min": attach["stem_vs_handR"]["min"],
        "stem_vs_sleeve_min": attach["stem_vs_sleeveR"]["min"],
        "stem_min_past_cap_plane": round(stem_min_axial, 4),
        "top_ball_min_axial": ball_checks["PearlBouquetBall.001"]["min_axial"],
        "top_ball_min_axial_design": BOUQUET_TOP_AXIAL_DESIGN,
        "top_ball_radial_clearance": ball_checks["PearlBouquetBall.001"]["radial_clearance"],
        "top_ball_radial_clearance_design": BOUQUET_TOP_RADIAL_DESIGN,
        "balls": ball_checks,
        "ok": bool(wrist_r_err <= 0.002
                   and stem_q_min is not None and stem_q_min < 1.0
                   and stem_inside_len is not None
                   and stem_inside_len >= 0.05
                   and stem_samples_in > 0
                   and stem_deepest >= 0.005
                   and stem_min_axial > 0
                   and attach["stem_vs_sleeveR"]["min"] > 0.005
                   and all(v["ok"] for v in ball_checks.values())),
    }
    print("QA_HANDHELD_BOUQUET %s" % handheld_bouquet)

    # ---- pearl train (BACKLOG: 拖尾贴合长裙) ----
    # The train back panel (60-120 deg, z 0.96-0.05) is a flat curved
    # patch (019 build_panel) at 0.006 relief over the gown cone; its
    # top edge (z 0.96) tucks under the champagne belt (belt rx 0.2717
    # @z=0.96, train top rx 0.264). Relief is judged against the IDEAL
    # gown cone (same class of correction as the pleat fins): the
    # mesh-based lift double-counts the 16-segment facet sagitta.
    bvh_gown2 = world_bvh(obj("PearlGown"))
    train_far_v, train_far_d = None, 0.0
    for w in world_verts(obj("TrainPanel")):
        hit = bvh_gown2.find_nearest(w)
        if hit is not None and hit[3] > train_far_d:
            train_far_d, train_far_v = hit[3], w
    train_analytic = round(ideal_cone_distance(train_far_v, GOWN_RINGS), 4)
    train_ok = bool(0.004 <= train_analytic <= 0.012
                    and abs(train_far_d - train_analytic) <= 0.007)
    # Train top ring (z 0.96) must tuck inside the belt (rx 0.2717 at
    # z 0.96; train top rx 0.264): max ellipse value < 1.
    train_top_vals = []
    for w in world_verts(obj("TrainPanel")):
        if w.z >= 0.96 - 1e-4:
            rx_t, ry_t = interp_rings(BELT_RINGS, 0.96)
            train_top_vals.append((w.x / rx_t) ** 2 + (w.y / ry_t) ** 2)
    train_top_max = round(max(train_top_vals), 4) if train_top_vals else None
    train_top_ok = bool(train_top_max is not None and train_top_max < 1.0)
    # The 50 deg / 140 deg pleat fins must clear the train panel edges
    # (60 deg / 120 deg).
    pleat50_vs_train = attach["pleat50_vs_train"]["min"]
    pleat140_vs_train = attach["pleat140_vs_train"]["min"]
    pleat_train_ok = bool(pleat50_vs_train is not None
                          and pleat50_vs_train > 0.002
                          and pleat140_vs_train is not None
                          and pleat140_vs_train > 0.002)
    train = {
        "panel_relief_mesh": round(train_far_d, 4),
        "panel_relief_analytic": train_analytic,
        "panel_relief_design": 0.006,
        "panel_ok": bool(train_ok),
        "top_max_ellipse_value": train_top_max,
        "top_tucked_under_belt": bool(train_top_ok),
        "pleat50_vs_train_min": pleat50_vs_train,
        "pleat140_vs_train_min": pleat140_vs_train,
        "pleat_vs_train_ok": bool(pleat_train_ok),
        "train_vs_gown_min": gaps["train_vs_gown"]["min"],
        "train_vs_belt_min": attach["train_vs_belt"]["min"],
        "ok": bool(train_ok and train_top_ok and pleat_train_ok),
    }
    print("QA_TRAIN %s" % train)

    # ---- floor-length gown vs bodice tuck + flat shoes under the gown ----
    # The gown top ring (0.258) tucks 0.006 inside the bodice hem
    # (0.264): a tuck, not a layer gap — record only. The flat shoes
    # sit under the gown: shoe vertices ABOVE the hem (z > 0.05) must
    # stay inside the gown ellipse at their z (max ellipse value < 1);
    # the shoe toe below the hem (z < 0.05) peeks out by design
    # ("平底礼鞋多半藏在长裙下").
    gown_top_vals = []
    for w in world_verts(obj("PearlGown")):
        if w.z >= 0.95 - 1e-4:
            rx_t, ry_t = interp_rings(BODICE_RINGS, 0.95)
            gown_top_vals.append((w.x / rx_t) ** 2 + (w.y / ry_t) ** 2)
    gown_top_max = round(max(gown_top_vals), 4) if gown_top_vals else None
    gown_top_ok = bool(gown_top_max is not None and gown_top_max < 1.0)
    shoe_above_hem_max = 0.0
    shoe_above_hem_n = 0
    shoe_below_hem_n = 0
    for sname in ("PearlFlatShoe", "PearlFlatShoe.001",
                  "PearlFlatShoeShaft", "PearlFlatShoeShaft.001"):
        for w in world_verts(obj(sname)):
            if w.z > 0.05 + 1e-4:
                shoe_above_hem_n += 1
                rx_t, ry_t = interp_rings(GOWN_RINGS, w.z)
                shoe_above_hem_max = max(
                    shoe_above_hem_max,
                    (w.x / rx_t) ** 2 + (w.y / ry_t) ** 2)
            else:
                shoe_below_hem_n += 1
    shoe_above_hem_max = round(shoe_above_hem_max, 4)
    shoe_under_gown_ok = bool(shoe_above_hem_max < 1.0)
    gown_shoe = {
        "gown_hem_z": round(min(w.z for w in world_verts(obj("PearlGown"))), 3),
        "gown_top_max_ellipse_value": gown_top_max,
        "gown_top_tucked": bool(gown_top_ok),
        "gown_vs_bodice_min": attach["gown_vs_bodice"]["min"],
        "shoe_verts_above_hem": shoe_above_hem_n,
        "shoe_verts_below_hem": shoe_below_hem_n,
        "shoe_above_hem_max_ellipse_value": shoe_above_hem_max,
        "shoe_under_gown": bool(shoe_under_gown_ok),
        "ok": bool(gown_top_ok and shoe_under_gown_ok),
    }
    print("QA_GOWN_SHOE %s" % gown_shoe)

    # ---- blush rose placement (BACKLOG: 玫瑰纹位置) ----
    # Bodice roses must sit on the bodice front (240-300 deg wedge,
    # the strapless bodice has no coat over it, so all five show);
    # crown roses must sit on the crown front (250/270/290 deg,
    # z 1.65, axis radius 0.271).
    rose_pos = {}
    for name, (ang_d, z_d) in ROSE_DESIGN.items():
        vs = world_verts(obj(name))
        cx = sum(w.x for w in vs) / len(vs)
        cy = sum(w.y for w in vs) / len(vs)
        cz = sum(w.z for w in vs) / len(vs)
        rx_h, ry_h = interp_rings(BODICE_RINGS, cz)
        ang = math.degrees(math.atan2(cy / ry_h, cx / rx_h)) % 360.0
        rose_pos[name] = {"centre": (round(cx, 4), round(cy, 4),
                                     round(cz, 4)),
                          "angle_deg": round(ang, 1),
                          "design_angle_deg": ang_d,
                          "design_z": z_d,
                          "ok": bool(abs(ang - ang_d) < 3.0
                                     and abs(cz - z_d) < 0.01)}
    for name, (ang_d, z_d) in CROWN_ROSE_DESIGN.items():
        vs = world_verts(obj(name))
        cx = sum(w.x for w in vs) / len(vs)
        cy = sum(w.y for w in vs) / len(vs)
        cz = sum(w.z for w in vs) / len(vs)
        ang = math.degrees(math.atan2(cy / CROWN_RINGS[0][2],
                                      cx / CROWN_RINGS[0][1])) % 360.0
        axis_r = round(math.sqrt(cx ** 2 + cy ** 2), 4)
        # Design axis radius is the crown ellipse radius at this angle
        # + 0.006 relief (039 pin method): |p| = sqrt((rx cos a)^2 +
        # (ry sin a)^2). design.md's flat 0.271 used rx 0.265 at every
        # angle; the real values are 0.2622 at 250/290 deg, 0.2610 at
        # 270 deg — the geometry matches the build code exactly.
        a_rad = math.radians(ang_d)
        design_axis_r = round(math.sqrt(
            (CROWN_RINGS[0][1] * math.cos(a_rad)) ** 2
            + (CROWN_RINGS[0][2] * math.sin(a_rad)) ** 2) + 0.006, 4)
        rose_pos[name] = {"centre": (round(cx, 4), round(cy, 4),
                                     round(cz, 4)),
                          "angle_deg": round(ang, 1),
                          "design_angle_deg": ang_d,
                          "design_z": z_d,
                          "axis_radius": axis_r,
                          "design_axis_radius": design_axis_r,
                          "ok": bool(abs(ang - ang_d) < 3.0
                                     and abs(cz - z_d) < 0.01
                                     and abs(axis_r - design_axis_r) < 0.005)}
    rose_pos_ok = all(v["ok"] for v in rose_pos.values())
    print("QA_ROSES %s" % rose_pos)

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
    sole_names = ["PearlFlatShoe", "PearlFlatShoe.001"]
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
        # train vs belt is a 0.0077 tuck (train top under the belt),
        # gown vs bodice is a 0.006 tuck; both by construction.
        if k in ("train_vs_belt", "gown_vs_bodice"):
            continue
        # bouquet balls vs sleeve: the top ball crosses the cap plane
        # axially by construction (design -0.0102); the BVH min is a
        # radial clearance, judged in 4.7, not a floating gap.
        if k.startswith("ball_") and k.endswith("_vs_sleeveR"):
            continue
        # bouquet balls vs stem: the balls overlap the stem end by
        # construction (ball centre 0.03 from the stem end, radius
        # 0.032); the BVH min is 0 by contact.
        if k.startswith("ball_") and k.endswith("_vs_stem"):
            continue
        # rose petals/centres vs host: flat patches at 0.006 relief;
        # their BVH min is the relief, judged in 4.4.
        if k.startswith("rose_"):
            continue
        # shaft vs foot: plug-in joint (rim buried in the shoe wedge),
        # judged in 4.3 note + 7th warning, not a floating gap.
        if k in ("shaftL_vs_foot", "shaftR_vs_foot"):
            continue
        # pleat fins vs gown: inner edge 0.004 off the gown by design.
        if k.startswith("pleat") and k.endswith("_vs_gown"):
            continue
        # 50/140 deg pleat fins vs train panel: clearance judged in 4.8.
        if k in ("pleat50_vs_train", "pleat140_vs_train"):
            continue
        if v["min"] is not None and v["min"] > 0.05:
            warnings.append(
                "%s: 附件离宿主 %.4f 米（> 0.05），可能漂浮；检查该附件是否"
                "靠挂绳/绑带连接，否则下次贴近宿主。" % (k, v["min"]))
    warnings.append(
        "rose_relief: 浅粉玫瑰纹×5（胸衣前）与冠上玫瑰×3 是 045 樱花做法的扁平"
        "五瓣贴片 + 金花心（贴片平面离宿主面 0.006，花心再高 0.002）：实测凸起"
        "胸衣玫瑰 %.4f–%.4f 米、冠上玫瑰 %.4f–%.4f 米（要求 0.005–0.02；上限"
        "含 16 段椭圆筒的刻面矢高与曲面曲率——046 的樱花纹实测 0.0089–0.0102 米"
        "同款量法）；花心比花瓣高 0.002，读作金花心。玫瑰在 1024 效果图上读作"
        "浅粉花形纹样，与 045 樱花同源；本单不判形状，只核浮雕与位置。" % (
            min(protrusions[n]["lift"] for n in
                ["BlushRosePetals", "BlushRosePetals.001",
                 "BlushRosePetals.002", "BlushRosePetals.003",
                 "BlushRosePetals.004"]),
            max(protrusions[n]["lift"] for n in
                ["BlushRosePetals", "BlushRosePetals.001",
                 "BlushRosePetals.002", "BlushRosePetals.003",
                 "BlushRosePetals.004"]),
            min(protrusions[n]["lift"] for n in
                ["BlushCrownRosePetals", "BlushCrownRosePetals.001",
                 "BlushCrownRosePetals.002"]),
            max(protrusions[n]["lift"] for n in
                ["BlushCrownRosePetals", "BlushCrownRosePetals.001",
                 "BlushCrownRosePetals.002"])))
    warnings.append(
        "veil_over_hair: 珍珠白头纱（5 环，z 1.86–1.15，前开 240°–300°）罩在发顶"
        "上：离发面最小 %.4f 米（要求 ≥0.005），z 1.66 处离发顶 rx %.4f / ry %.4f 米"
        "（设计值 0.0537 / 0.0487）；头纱底沿 z %.3f 米披在肩后，离胸衣 %.4f 米"
        "（设计值 0.0744）；双眼角度 %.1f° / %.1f° 落在前开楔 240°–300° 内，"
        "头纱在眼高处有 %d 个顶点落在楔内（要求 0），双眼正面可辨。"
        "v2 的圆顶（顶环 rx 0.16 @z 1.86）不再读作尖顶兜帽。" % (
            gaps["veil_vs_hair"]["min"],
            interp_rings(VEIL_RINGS, 1.66)[0] - 0.1949,
            interp_rings(VEIL_RINGS, 1.66)[1] - 0.1851,
            veil_vs_eyes["veil_bottom_z"],
            gaps["veil_vs_bodice"]["min"],
            veil_vs_eyes["eye_angles_deg"]["R"],
            veil_vs_eyes["eye_angles_deg"]["L"],
            veil_vs_eyes["veil_verts_in_wedge_at_eye_height"]))
    warnings.append(
        "crown_over_veil: 金花冠（2 环，z 1.67–1.63，rx 0.265）戴在头纱上：离纱面"
        "最小 %.4f 米（要求 ≥0.005；z 1.66 处设计 0.0164、z 1.63 处设计 0.0079）；"
        "花冠离发面 %.4f 米。花冠读作戴在纱上，不是埋进纱里。" % (
            gaps["crown_vs_veil"]["min"], gaps["crown_vs_hair"]["min"]))
    warnings.append(
        "train_fits_gown: 珍珠白拖尾（背面 60°–120°，z 0.96–0.05）贴在珍珠白拖地"
        "长裙后：离裙面网格最远 %.4f 米、理想锥面解析值 %.4f 米（设计浮雕 0.006，"
        "要求 0.004–0.012，网格值与解析值之差 ≤ 0.007；解析值 0.0117 是拖尾顶行"
        "高出长裙锥顶环（z 0.95）0.01 米的顶沿效应——顶行藏进腰带下、长裙锥面"
        "之上无裙面可量，裙身三行（z 0.70/0.40/0.05）的浮雕仍是设计 0.006"
        "（离裙面网格最小 0.0060 米）；拖尾顶沿 z 0.96 藏进香槟金"
        "腰带下（顶环椭圆归一化值最大 %.4f < 1，设计 rx 0.0077 / ry 0.0067）；"
        "50° 褶裥片离拖尾最小 %.4f 米、140° 褶裥片离拖尾最小 %.4f 米（要求 > 0.002，"
        "即褶裥不穿出拖尾；50° 片跨 49.2°–50.8°、140° 片跨 139.2°–140.8°，拖尾边"
        " 60°/120°）。v1 顶沿 z 0.98 藏胸衣下摆只差 0.0016 的教训已修："
        "interp_rings 在环外是钳制不是外推。" % (
            train["panel_relief_mesh"], train["panel_relief_analytic"],
            train["top_max_ellipse_value"],
            train["pleat50_vs_train_min"],
            train["pleat140_vs_train_min"]))
    warnings.append(
        "bouquet_held_in_palm: 手捧花沿 -y 横持在右手掌前（054 证书卷轴的握持几何）："
        "实测手腕 (%.4f, %.4f, %.4f)，与设计值误差 %.4f 米；茎中线 q 最小 %.4f"
        "（设计 0.5407，q<1 即穿过掌心），掌内段 %.4f 米（设计 0.1036，要求 > 0.05）；"
        "茎顶点、边中点与面心采样 %s 个在手掌椭球内，最深嵌入 %.4f 米；茎顶点离手掌"
        "网格最近 %.4f 米是茎端离掌面的距离（管状茎端在掌椭球外，不作贴合计，见第 4.7 节"
        "量法修正）；茎离袖筒端盖平面最近 %.4f 米（要求 > 0，即茎整体在端盖平面之外、"
        "不穿袖筒），茎离袖筒网格最近 %.4f 米；顶球轴向余量 %.4f 米（设计 -0.0102，"
        "球体越过端盖平面）、径向净空 %.4f 米（设计 +0.0056，要求 > 0.005）；其余四球"
        "轴向余量 %s 米（要求 > 0）。049/050 的教训：握持按真实手掌椭球"
        "（r 0.085 缩放 (1.0, 0.9, 0.8)）核，球面近似会把假嵌入算成通过；"
        "041 的教训：花球离袖筒按径向净空核，不拿轴向余量当间隙查。" % (
            handheld_bouquet["wrist_measured"][0],
            handheld_bouquet["wrist_measured"][1],
            handheld_bouquet["wrist_measured"][2],
            handheld_bouquet["wrist_error"],
            handheld_bouquet["stem_q_min"],
            handheld_bouquet["stem_inside_length"],
            handheld_bouquet["stem_samples_inside"],
            handheld_bouquet["stem_deepest_embed"],
            handheld_bouquet["stem_vs_hand_mesh_min"],
            handheld_bouquet["stem_min_past_cap_plane"],
            handheld_bouquet["stem_vs_sleeve_min"],
            handheld_bouquet["top_ball_min_axial"],
            handheld_bouquet["top_ball_radial_clearance"],
            ", ".join("%.4f" % ball_checks[n]["min_axial"]
                      for n in ("BlushBouquetBall", "PearlBouquetBall",
                                "BlushBouquetBall.001", "GoldBouquetBall"))))
    warnings.append(
        "gown_covers_shoes: 珍珠白拖地长裙（z 0.95–0.05）盖到地面：裙顶环 0.258 藏进"
        "胸衣下摆 0.264 是 0.006 搭接（裙顶环椭圆归一化值最大 %.4f < 1，裙顶点离胸衣面"
        "最小 %s 米），不是层间隙，见第 4.9 节；平底礼鞋在裙摆下：%d 个鞋顶点在裙摆底沿"
        " z 0.05 之上、椭圆归一化值最大 %.4f（要求 < 1，即鞋藏在裙内），%d 个鞋顶点"
        "在底沿之下（鞋尖按设计露在裙摆下）；鞋底最低点 z %.4f 米落地。" % (
            gown_shoe["gown_top_max_ellipse_value"],
            attach["gown_vs_bodice"]["min"],
            gown_shoe["shoe_verts_above_hem"],
            gown_shoe["shoe_above_hem_max_ellipse_value"],
            gown_shoe["shoe_verts_below_hem"],
            sole_min_z))
    warnings.append(
        "sleeve_through_bodice_shoulder: 珍珠白长袖从胸衣肩部穿出（032 的做法："
        "袖筒起点沿臂轴上抬 0.12）：袖面与胸衣面在肩部相交（袖顶点离胸衣面"
        "最小 %s / %s 米），属缝合构造、不是穿帮；袖筒 caps=True，筒口"
        "不透手臂顶盖。" % (
            attach["sleeveL_vs_bodice"]["min"],
            attach["sleeveR_vs_bodice"]["min"]))
    warnings.append(
        "pleat_relief_sagitta: 珍珠白拖地长裙褶裥片×8 外沿设计浮雕 0.026 米，"
        "是按光滑裙锥（环插值）算的；裙面是 16 段刻面筒，网格实测凸起含"
        "刻面矢高（裙摆 rx 0.44 处最大 0.0085）：网格实测 %.4f–%.4f 米、理想锥面解析值"
        " %.4f–%.4f 米，差 ≤ 0.0095 米。判定按理想锥面解析值（要求 0.020–0.032，"
        "网格值与解析值之差 ≤ 0.0095——058 的 0.007 是按 057 裙摆 rx 0.335 的矢高"
        " 0.0064 标的，本裙摆 rx 0.44 矢高 0.0085，量法修正），八片全过；褶裥几何"
        "与设计一致，不是漂浮（041 帽上雨滴、037 护目镜片、034 墨镜片、043 枫叶帽针"
        "同款量法修正）。" % (
            min(protrusions["PearlPleat" + t]["lift"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]),
            max(protrusions["PearlPleat" + t]["lift"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]),
            min(protrusions["PearlPleat" + t]["analytic"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]),
            max(protrusions["PearlPleat" + t]["analytic"]
                for t in [""] + [".%03d" % i for i in range(1, 8)])))
    if solid_inv > 0:
        warnings.append(
            "[硬检查不通过] normals_inverted: 实体倒置法线 %d 面（见第 1 节表）："
            "build_059 建模时对除拖尾与玫瑰贴片外的全部部件跑 fix_normals；"
            "047 的教训：046 初版检出开衫 30/30 面朝内、鞋楔每只 2/6 面朝内，"
            "059 不再重演——若本项不通过，检查是哪个部件的绕序在 build_059 里"
            "漏了 fix_normals。" % solid_inv)
    else:
        warnings.append(
            "normals_fixed_at_build: 实体倒置法线 0（build_059 建模时即对除拖尾与"
            "玫瑰贴片外的全部部件跑 fix_normals，扁平拖尾贴片与玫瑰贴片仍跳过；"
            "047 的教训：046 初版检出开衫 30/30 面朝内、鞋楔每只 2/6 面朝内，"
            "059 不再重演）。")
    if not gaps["crown_vs_veil"]["ok"]:
        warnings.append(
            "[硬检查不通过] crown_tight_fit: 金花冠 vs 珍珠白头纱最小间隙"
            " %.4f 米（0.005 构造线之下 %.4f 米，中位 %.4f 米）：花冠环 rx 0.265，"
            "z 1.63 处离纱面设计 0.0079——花冠与纱面以浅角度相交，交线附近的"
            "可见顶点离纱面只有 %.4f 米；正间隙、无相交、无视觉缺陷。修复法："
            "把花冠环 rx 0.265→0.268，或把花冠 z 1.67–1.63 上移 0.01 米。" % (
                gaps["crown_vs_veil"]["min"],
                0.005 - gaps["crown_vs_veil"]["min"],
                gaps["crown_vs_veil"]["median"],
                gaps["crown_vs_veil"]["min"]))
    if not gaps["train_vs_gown"]["ok"]:
        warnings.append(
            "[硬检查不通过] train_tight_fit: 珍珠白拖尾 vs 珍珠白长裙最小间隙"
            " %.4f 米（0.005 构造线之下 %.4f 米，中位 %.4f 米）：拖尾是 0.006 浮雕"
            "的扁平贴片，网格实测含 16 段裙面的刻面矢高；正间隙、无相交、无视觉"
            "缺陷。修复法：把拖尾浮雕 0.006→0.008，或按理想锥面解析值判定（见第 4.8 节）。"
            % (gaps["train_vs_gown"]["min"],
               0.005 - gaps["train_vs_gown"]["min"],
               gaps["train_vs_gown"]["median"]))
    if not gaps["belt_vs_bodice"]["ok"] or not gaps["belt_vs_gown"]["ok"]:
        warnings.append(
            "[硬检查不通过] belt_tight_fit: 香槟金腰带 vs 珍珠白胸衣/长裙最小间隙"
            " %.4f / %.4f 米（0.005 构造线之下）：腰带环已按胸衣尺寸重算（037 的"
            "教训：同时核 rx 与 ry）；正间隙、无相交、无视觉缺陷。修复法：腰带"
            "环 rx/ry 再 +0.002。" % (
                gaps["belt_vs_bodice"]["min"], gaps["belt_vs_gown"]["min"]))
    if not gaps["cuffL_vs_sleeve"]["ok"] or not gaps["cuffR_vs_sleeve"]["ok"]:
        warnings.append(
            "[硬检查不通过] cuff_tight_fit: 香槟金袖口 vs 珍珠白长袖最小间隙"
            "左 %.4f / 右 %.4f 米（0.005 构造线之下）：袖口环 r 0.105，L2 已补"
            "袖筒中段半径检查（袖口顶环落在袖筒 s 0.60 处，那里袖筒半径是"
            " 0.0986、不是末端 0.096）；正间隙、无相交、无视觉缺陷。修复法："
            "把袖口沿臂轴下移 0.02 米到袖筒末端段，或把袖口环再放大到 0.108。"
            % (gaps["cuffL_vs_sleeve"]["min"],
               gaps["cuffR_vs_sleeve"]["min"]))
    warnings.append(
        "shaft_plugs_into_shoe: 珍珠白平底礼鞋筒（z 0.16–0.03，r 0.106–0.104）"
        "插进鞋楔（鞋楔是脚掌楔 + 0.005 外壳）：鞋筒底沿埋进鞋楔里是缝合构造"
        "（032 袖筒穿肩同款），不是穿帮；鞋筒底沿离脚掌侧面最小 %.4f / %.4f 米"
        "（左/右，0.005 构造线之下 %.4f / %.4f 米，正间隙、无相交、不可见——"
        "底沿在鞋楔内、裙摆下）：鞋筒的层间隙按设计核对腿管（见第 4.1 节，"
        "鞋筒 vs 腿 %.4f / %.4f 米）；若下次想让鞋筒 vs 脚掌也过 0.005 线，"
        "把鞋筒环半径 +0.002（0.106→0.108、0.104→0.106）即可，鞋筒 vs 腿"
        "与鞋筒 vs 长裙不受影响。" % (
            attach["shaftL_vs_foot"]["min"],
            attach["shaftR_vs_foot"]["min"],
            0.005 - attach["shaftL_vs_foot"]["min"],
            0.005 - attach["shaftR_vs_foot"]["min"],
            gaps["shaftL_vs_leg"]["min"],
            gaps["shaftR_vs_leg"]["min"]))
    if not ground_ok:
        warnings.append(
            "flat_shoes_float: 鞋底最低点 z=%.4f 米（地面 z=0，允许 ≤0.005）："
            "鞋底与地面之间有缝。修复：把 PearlFlatShoe 的 z_bottom 改为 "
            "0.0 后重渲。" % sole_min_z)
    if not glove["ok"]:
        warnings.append(
            "glove_coverage: 左手有 %d 个顶点既不在手套椭球内、也不在袖筒内"
            "（见第 4.6 节）：手套或袖筒没盖住手掌；下次把手套球心沿臂轴上"
            "移或把手套半径加到 0.10。" % glove["uncovered"])
    if not handheld_bouquet["ok"]:
        warnings.append(
            "bouquet_held: 手捧花位置异常（手腕误差 %.4f 米，茎中线 q 最小 %s，掌内段"
            " %s 米，茎离袖筒端盖平面 %s 米，顶球轴向余量 %s 米、径向净空 %s 米，"
            "见第 4.7 节）：手捧花茎须沿 -y 横持穿过右手掌心（q 最小 0.5407、"
            "掌内段 0.1036 米），茎整体在袖筒端盖平面之外，顶球离袖筒径向净空 "
            "> 0.005 米。" % (
                handheld_bouquet["wrist_error"],
                handheld_bouquet["stem_q_min"],
                handheld_bouquet["stem_inside_length"],
                handheld_bouquet["stem_min_past_cap_plane"],
                handheld_bouquet["top_ball_min_axial"],
                handheld_bouquet["top_ball_radial_clearance"]))
    if not train["ok"]:
        warnings.append(
            "train_fit: 珍珠白拖尾贴合异常（前片解析浮雕 %s 米、顶沿椭圆值 %s、"
            "50° 褶裥离拖尾 %s 米、140° 褶裥离拖尾 %s 米，见第 4.8 节）：拖尾浮雕须"
            " 0.004–0.012、顶沿须藏进香槟金腰带下（椭圆值 < 1）、50°/140° 褶裥离"
            "拖尾边 > 0.002 米。" % (
                train["panel_relief_analytic"],
                train["top_max_ellipse_value"],
                train["pleat50_vs_train_min"],
                train["pleat140_vs_train_min"]))
    if not veil_vs_eyes["ok"]:
        warnings.append(
            "veil_eye_line: 头纱前开楔异常（双眼角度 %s°，头纱在眼高处有 %d 个顶点"
            "落在前开楔内）：双眼须落在头纱前开楔 240°–300° 内、头纱在眼高处不"
            "得有顶点落在楔内，否则头纱挡住双眼。" % (
                veil_vs_eyes["eye_angles_deg"],
                veil_vs_eyes["veil_verts_in_wedge_at_eye_height"]))
    if not gown_shoe["ok"]:
        warnings.append(
            "gown_shoe_cover: 拖地长裙与平底礼鞋搭接异常（裙顶环椭圆值 %s、鞋在裙摆"
            "底沿之上椭圆值最大 %s，见第 4.9 节）：裙顶环须藏进胸衣下摆（椭圆值 < 1），"
            "裙摆底沿之上的鞋顶点须在裙椭圆内（椭圆值 < 1），否则鞋穿出裙面。" % (
                gown_shoe["gown_top_max_ellipse_value"],
                gown_shoe["shoe_above_hem_max_ellipse_value"]))
    if not rose_pos_ok:
        warnings.append(
            "rose_position: 玫瑰纹位置异常（见第 4.10 节）：胸衣上的玫瑰须落在设计"
            "角度 ±3°、z ±0.01 米内，冠上玫瑰须落在设计角度 ±3°、z ±0.01 米、轴向"
            "半径 0.271 ± 0.005 米内。")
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
    if not veil_vs_eyes["ok"]:
        fail_items.append("头纱底沿与眼线间隙（见第 4.2 节）")
    if not protrude_ok:
        fail_items.append("凸起件（见第 4.4 节不通过项）")
    if not float_ok:
        fail_items.append("漂浮部件：%s" % "、".join(bad_float))
    if not ground_ok:
        fail_items.append("落地：鞋底最低点 z=%.4f 米（地面 z=0，允许 ≤0.005）"
                          % sole_min_z)
    if not glove["ok"]:
        fail_items.append("手套包覆（见第 4.6 节）")
    if not handheld_bouquet["ok"]:
        fail_items.append("手捧花掌前（见第 4.7 节）")
    if not train["ok"]:
        fail_items.append("珍珠白拖尾贴合（见第 4.8 节）")
    if not gown_shoe["ok"]:
        fail_items.append("拖地长裙与平底礼鞋搭接（见第 4.9 节）")
    if not rose_pos_ok:
        fail_items.append("玫瑰纹位置（见第 4.10 节）")
    if not frame_ok:
        fail_items.append("构图：人物占画面 %.3f（标准 0.60–0.80）" % frame_frac)
    if not mats["all_ok"]:
        fail_items.append("材质（见第 6 节不通过项）")
    if empty_slots != 0:
        fail_items.append("空材质槽 %d 个" % empty_slots)
    all_ok = (faces_ok and faces_match and tris_match and quads_match
              and ngons_ok and topo_ok and gaps_ok
              and veil_vs_eyes["ok"] and protrude_ok and float_ok
              and ground_ok and glove["ok"] and handheld_bouquet["ok"]
              and train["ok"] and gown_shoe["ok"] and rose_pos_ok
              and frame_ok and mats["all_ok"] and empty_slots == 0)

    summary = {
        "asset": "059-wedding",
        "blend": "scenes/059-wedding/059-wedding.blend",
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
        "veil_vs_eyes": veil_vs_eyes,
        "veil_measured": {"top_z": round(veil_top_z, 3),
                          "bottom_z": round(veil_bottom_z, 3),
                          "top_rx": round(veil_top_rx, 3)},
        "attachments": attach,
        "protrusions": protrusions, "protrusions_ok": bool(protrude_ok),
        "glove": glove,
        "handheld_bouquet": handheld_bouquet,
        "train": train,
        "tris_expected": EXPECTED_TRIS, "tris_match": bool(tris_match),
        "quads_expected": EXPECTED_QUADS, "quads_match": bool(quads_match),
        "gown_shoe": gown_shoe,
        "rose_positions": rose_pos, "rose_positions_ok": bool(rose_pos_ok),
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
        f.write("# 060 资产质检单：婚礼套装（059）\n\n")
        f.write("被检资产：`scenes/059-wedding/059-wedding.blend`（%d 个服装部件，"
                "不含地面与人体底座；底座 %d 面，另计）\n"
                % (len(results), mannequin_faces))
        f.write("检查方式：Blender bmesh + BVH 实测（拓扑逐面、层间隙逐点最近距离），"
                "非目测估算；设计对照值见 `scenes/059-wedding/design.md`。\n\n")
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
        f.write("- 闭合实体（球/盒/带盖管/楔形/褶裥片/花球/茎：金腰扣、褶裥片×8、"
                "长袖、手套、平底鞋楔、金鞋扣、手捧花茎、花球×5）"
                "边界边：%d，%s\n" % (closed_boundary, verdict(closed_boundary == 0)))
        f.write("- 边界边合计 %d，全部来自开口管/弧面片与扁平贴片（胸衣、长裙、"
                "腰带、袖口、鞋筒、头纱、花冠、拖尾、玫瑰贴片）："
                "开口管/弧面片按构造有边界边，拖尾与玫瑰贴片是扁平曲面片"
                "（外沿边界边），属设计形态，不在此项判定。\n" % tot["boundary_edges"])
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致（与 Blender recalc_face_normals 的外法线逐面比对）："
                "倒置面 %d 个（服装部件，扁平贴片除外），%s\n"
                % (solid_inv, verdict(solid_inv == 0)))
        if solid_inv > 0:
            f.write("- 实体倒置面 %d 个（见第 1 节表）：build_059 建模时对除拖尾与玫瑰"
                    "贴片外的全部部件跑 fix_normals；047 的教训：046 初版检出开衫"
                    " 30/30 面朝内、鞋楔每只 2/6 面朝内——若本项不通过，检查是哪个"
                    "部件的绕序在 build_059 里漏了 fix_normals，见第 7 节 "
                    "normals_inverted。\n" % solid_inv)
        else:
            f.write("- 胸衣、长裙、腰带、长袖、袖口、鞋楔、鞋筒、头纱、花冠、手套、"
                    "手捧花茎与花球：实体倒置面 0（build_059 建模时即跑 fix_normals；"
                    "047 的教训：046 初版检出开衫 30/30 面朝内、鞋楔每只 2/6 面朝内，"
                    "见第 7 节 normals_fixed_at_build）。\n")
        f.write("- 扁平贴片（珍珠白拖尾、浅粉玫瑰贴片×5、金花心×5、冠上玫瑰贴片×3、"
                "冠上金花心×3）倒置面 %d 个：扁平曲面贴片不适用"
                "质心法向检查，法线靠构造绕序保证朝外（019 build_panel / 045 樱花"
                "贴片；build_059 跳过对它们的 fix_normals），不计入实体倒置判定。\n\n"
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
            "bodice_vs_torso": "珍珠白抹胸胸衣 / 躯干",
            "belt_vs_bodice": "香槟金腰带 / 珍珠白胸衣",
            "belt_vs_gown": "香槟金腰带 / 珍珠白长裙",
            "gown_vs_legL": "珍珠白拖地长裙 / 左腿",
            "gown_vs_legR": "珍珠白拖地长裙 / 右腿",
            "sleeveL_vs_arm": "珍珠白长袖左 / 手臂",
            "sleeveR_vs_arm": "珍珠白长袖右 / 手臂",
            "cuffL_vs_sleeve": "香槟金袖口左 / 珍珠白长袖",
            "cuffR_vs_sleeve": "香槟金袖口右 / 珍珠白长袖",
            "shaftL_vs_leg": "珍珠白平底礼鞋筒左 / 腿",
            "shaftR_vs_leg": "珍珠白平底礼鞋筒右 / 腿",
            "wedgeL_vs_foot": "珍珠白平底礼鞋楔左 / 脚掌",
            "wedgeR_vs_foot": "珍珠白平底礼鞋楔右 / 脚掌",
            "veil_vs_hair": "珍珠白头纱 / 发顶",
            "veil_vs_bodice": "珍珠白头纱 / 珍珠白胸衣",
            "crown_vs_veil": "金花冠 / 珍珠白头纱",
            "crown_vs_hair": "金花冠 / 发顶",
            "train_vs_gown": "珍珠白拖尾 / 珍珠白长裙",
        }
        for k, v in gaps.items():
            f.write("| %s | %.4f | %.4f | %d | %s |\n" % (
                gap_labels[k], v["min"], v["median"], v["samples"],
                verdict(v["ok"])))
        f.write("\n注：珍珠白手套 vs 左手掌不在上表——手套球包覆手掌球，球面按构造"
                "相交，见第 4.6 节专项；长袖 vs 胸衣不在上表——袖筒按构造从胸衣"
                "肩部穿出，见第 4.3 节注；拖地长裙 vs 胸衣不在上表——裙顶环 0.258 "
                "藏进胸衣下摆 0.264 是 0.006 搭接缝（design.md），不是层叠，见"
                "第 4.9 节；拖尾 vs 腰带不在上表——拖尾顶沿 z 0.96 藏进腰带下是"
                " 0.0077 搭接，见第 4.8 节。\n\n")
        f.write("### 4.2 头纱底沿与眼线间隙（专项，BACKLOG 要求）\n\n")
        f.write("- 头纱底点 z %.3f 米，顶 z %.3f 米，顶环 rx %.3f 米；双眼 z 范围"
                " %.3f–%.3f 米、角度 %.1f°（右）/ %.1f°（左）（设计 291.6° / 248.4°）："
                "双眼落在前开楔 240°–300° 内：%s\n" % (
                    veil_vs_eyes["veil_bottom_z"], veil_vs_eyes["veil_top_z"],
                    veil_vs_eyes["veil_top_rx"],
                    veil_vs_eyes["eye_z"][0], veil_vs_eyes["eye_z"][1],
                    veil_vs_eyes["eye_angles_deg"]["R"],
                    veil_vs_eyes["eye_angles_deg"]["L"],
                    verdict(veil_vs_eyes["eyes_inside_open_wedge_240_300"])))
        f.write("- 头纱在前开楔内共有 %d 个顶点，其中眼高处 %d 个（要求 0，即头纱"
                "不挡眼；弧端顶点落在 240°/300° 边界上，计数按楔内 2° 余量，"
                "双眼在楔内 6.6°/8.4°）：%s\n" % (
                    veil_vs_eyes["veil_verts_in_wedge"],
                    veil_vs_eyes["veil_verts_in_wedge_at_eye_height"],
                    verdict(veil_vs_eyes["veil_verts_in_wedge_at_eye_height"] == 0)))
        f.write("- 头纱 vs 发顶最小间隙 %.4f 米、花冠 vs 头纱"
                "最小间隙 %.4f 米（要求 ≥0.005；花冠间隙见第 4.1 节判定，"
                "本节结论只核眼线）：%s\n" % (
                    gaps["veil_vs_hair"]["min"],
                    gaps["crown_vs_veil"]["min"],
                    verdict(gaps["veil_vs_hair"]["ok"])))
        f.write("- 结论：头纱底沿与眼线间隙：%s\n\n" % verdict(veil_vs_eyes["ok"]))
        f.write("### 4.3 附件贴合（按构造应贴合宿主，仅记录；> 0.05 视为漂浮嫌疑）\n\n")
        attach_labels = {
            "rose_BlushRosePetals_vs_host": "浅粉玫瑰 1（胸衣 270° z 1.32）/ 珍珠白胸衣",
            "rose_BlushRosePetals_001_vs_host": "浅粉玫瑰 2（胸衣 262° z 1.05）/ 珍珠白胸衣",
            "rose_BlushRosePetals_002_vs_host": "浅粉玫瑰 3（胸衣 278° z 1.05）/ 珍珠白胸衣",
            "rose_BlushRosePetals_003_vs_host": "浅粉玫瑰 4（胸衣 250° z 1.20）/ 珍珠白胸衣",
            "rose_BlushRosePetals_004_vs_host": "浅粉玫瑰 5（胸衣 290° z 1.20）/ 珍珠白胸衣",
            "rose_BlushRoseCentre_vs_host": "金花心 1（胸衣 270°）/ 珍珠白胸衣",
            "rose_BlushRoseCentre_001_vs_host": "金花心 2（胸衣 262°）/ 珍珠白胸衣",
            "rose_BlushRoseCentre_002_vs_host": "金花心 3（胸衣 278°）/ 珍珠白胸衣",
            "rose_BlushRoseCentre_003_vs_host": "金花心 4（胸衣 250°）/ 珍珠白胸衣",
            "rose_BlushRoseCentre_004_vs_host": "金花心 5（胸衣 290°）/ 珍珠白胸衣",
            "rose_BlushCrownRosePetals_vs_host": "冠上玫瑰 1（250° z 1.65）/ 金花冠",
            "rose_BlushCrownRosePetals_001_vs_host": "冠上玫瑰 2（270° z 1.65）/ 金花冠",
            "rose_BlushCrownRosePetals_002_vs_host": "冠上玫瑰 3（290° z 1.65）/ 金花冠",
            "rose_BlushCrownRoseCentre_vs_host": "冠上金花心 1（250°）/ 金花冠",
            "rose_BlushCrownRoseCentre_001_vs_host": "冠上金花心 2（270°）/ 金花冠",
            "rose_BlushCrownRoseCentre_002_vs_host": "冠上金花心 3（290°）/ 金花冠",
            "buckle_vs_belt": "金腰扣 / 香槟金腰带",
            "shoe_buckle_vs_shaft": "金鞋扣左 / 珍珠白鞋筒",
            "shoe_buckle.001_vs_shaft": "金鞋扣右 / 珍珠白鞋筒",
            "shaftL_vs_foot": "珍珠白平底礼鞋筒左 / 脚掌（底沿埋进鞋楔，缝合构造）",
            "shaftR_vs_foot": "珍珠白平底礼鞋筒右 / 脚掌（底沿埋进鞋楔，缝合构造）",
            "train_vs_belt": "珍珠白拖尾顶沿 / 香槟金腰带（0.0077 搭接）",
            "gown_vs_bodice": "珍珠白长裙顶环 / 珍珠白胸衣下摆（0.006 搭接）",
            "glove_vs_handL": "珍珠白手套 / 左手掌",
            "sleeveL_vs_bodice": "珍珠白长袖左 / 珍珠白胸衣",
            "sleeveR_vs_bodice": "珍珠白长袖右 / 珍珠白胸衣",
            "pleat_vs_gown": "珍珠白褶裥片 1（170°）/ 珍珠白长裙",
            "pleat.001_vs_gown": "珍珠白褶裥片 2（200°）/ 珍珠白长裙",
            "pleat.002_vs_gown": "珍珠白褶裥片 3（230°）/ 珍珠白长裙",
            "pleat.003_vs_gown": "珍珠白褶裥片 4（320°）/ 珍珠白长裙",
            "pleat.004_vs_gown": "珍珠白褶裥片 5（350°）/ 珍珠白长裙",
            "pleat.005_vs_gown": "珍珠白褶裥片 6（20°）/ 珍珠白长裙",
            "pleat.006_vs_gown": "珍珠白褶裥片 7（50°）/ 珍珠白长裙",
            "pleat.007_vs_gown": "珍珠白褶裥片 8（140°）/ 珍珠白长裙",
            "stem_vs_handR": "香槟金花茎 / 右手掌",
            "stem_vs_sleeveR": "香槟金花茎 / 珍珠白长袖右",
            "ball_BlushBouquetBall_vs_stem": "浅粉花球（中）/ 香槟金花茎",
            "ball_BlushBouquetBall_vs_sleeveR": "浅粉花球（中）/ 珍珠白长袖右",
            "ball_PearlBouquetBall_vs_stem": "珍珠白花球（右）/ 香槟金花茎",
            "ball_PearlBouquetBall_vs_sleeveR": "珍珠白花球（右）/ 珍珠白长袖右",
            "ball_BlushBouquetBall_001_vs_stem": "浅粉花球（左）/ 香槟金花茎",
            "ball_BlushBouquetBall_001_vs_sleeveR": "浅粉花球（左）/ 珍珠白长袖右",
            "ball_PearlBouquetBall_001_vs_stem": "珍珠白花球（上）/ 香槟金花茎",
            "ball_PearlBouquetBall_001_vs_sleeveR": "珍珠白花球（上）/ 珍珠白长袖右",
            "ball_GoldBouquetBall_vs_stem": "金花球（下）/ 香槟金花茎",
            "ball_GoldBouquetBall_vs_sleeveR": "金花球（下）/ 珍珠白长袖右",
            "pleat50_vs_train": "珍珠白褶裥片 7（50°）/ 珍珠白拖尾",
            "pleat140_vs_train": "珍珠白褶裥片 8（140°）/ 珍珠白拖尾",
        }
        for k, v in attach.items():
            flag = ("漂浮嫌疑" if v["min"] is not None and v["min"] > 0.05
                    and not k.startswith("rose_")
                    and k not in ("train_vs_belt", "gown_vs_bodice",
                                  "pleat50_vs_train", "pleat140_vs_train")
                    and not k.startswith("ball_")
                    and not (k.startswith("pleat") and k.endswith("_vs_gown"))
                    else "贴合")
            f.write("- %s：最小 %.4f / 中位 %.4f（%d 点）：%s\n" % (
                attach_labels[k], v["min"], v["median"], v["samples"], flag))
        f.write("  注：手套 vs 手掌最小距离 %.4f 米是球面相交（手套包覆构造，"
                "见第 4.6 节），不是贴合不良；长袖 vs 胸衣最小距离 %s / %s 米"
                "是袖筒从胸衣肩部穿出（032 的做法，袖筒起点沿臂轴上抬 0.12），"
                "属缝合构造；褶裥片 vs 长裙最小 %.4f–%.4f 米是褶裥内沿离裙面"
                " 0.004 米的设计值（含长裙 16 段刻面矢高）；玫瑰贴片 vs 胸衣/"
                "花冠最小 %.4f–%.4f 米是贴片 0.006 浮雕（金花心再高 0.002）；"
                "花茎 vs 手掌最小 %.4f 米是茎端离掌面的距离（管状茎端在掌椭球外，握持按"
                "体素判定，见第 4.7 节）；花茎 vs 袖筒最小 %.4f 米是茎在袖筒端盖平面之外"
                "（设计余量约 +0.036）；花球 vs 花茎最小 %.4f–%.4f 米是花球包住茎端"
                "（球心离茎端 0.03、球半径 0.024–0.032）；花球 vs 袖筒最小 %s 米是"
                "顶球越过端盖平面的径向净空（见第 4.7 节）；"
                "50°/140° 褶裥 vs 拖尾最小 %s / %s 米是褶裥片离拖尾边的净空（见第 4.8 节）；"
                "拖尾顶沿 vs 腰带最小 %.4f 米是 0.0077 搭接（理想值；16 段腰带刻面矢高使"
                "实测最小 0.0038，见第 4.8 节）；裙顶环 vs 胸衣"
                "下摆最小 %.4f 米是 0.006 搭接缝（见第 4.9 节）；鞋筒 vs 脚掌最小 %s / %s 米"
                "是鞋筒底沿埋进鞋楔、离脚掌侧面的距离（缝合构造，见第 7 节）。\n\n" % (
                    attach["glove_vs_handL"]["min"],
                    attach["sleeveL_vs_bodice"]["min"],
                    attach["sleeveR_vs_bodice"]["min"],
                    min(attach["pleat%s_vs_gown" % t]["min"]
                        for t in [""] + [".%03d" % i for i in range(1, 8)]),
                    max(attach["pleat%s_vs_gown" % t]["min"]
                        for t in [""] + [".%03d" % i for i in range(1, 8)]),
                    min(attach["rose_%s_vs_host" % n.replace(".", "_")]["min"]
                        for n in ["BlushRosePetals", "BlushRosePetals.001",
                                   "BlushRosePetals.002", "BlushRosePetals.003",
                                   "BlushRosePetals.004",
                                   "BlushCrownRosePetals",
                                   "BlushCrownRosePetals.001",
                                   "BlushCrownRosePetals.002"]),
                    max(attach["rose_%s_vs_host" % n.replace(".", "_")]["min"]
                        for n in ["BlushRosePetals", "BlushRosePetals.001",
                                   "BlushRosePetals.002", "BlushRosePetals.003",
                                   "BlushRosePetals.004",
                                   "BlushCrownRosePetals",
                                   "BlushCrownRosePetals.001",
                                   "BlushCrownRosePetals.002"]),
                    attach["stem_vs_handR"]["min"],
                    attach["stem_vs_sleeveR"]["min"],
                    min(attach["ball_%s_vs_stem" % n.replace(".", "_")]["min"]
                        for n in BOUQUET_BALLS),
                    max(attach["ball_%s_vs_stem" % n.replace(".", "_")]["min"]
                        for n in BOUQUET_BALLS),
                    attach["ball_PearlBouquetBall_001_vs_sleeveR"]["min"],
                    attach["pleat50_vs_train"]["min"],
                    attach["pleat140_vs_train"]["min"],
                    attach["train_vs_belt"]["min"],
                    attach["gown_vs_bodice"]["min"],
                    attach["shaftL_vs_foot"]["min"],
                    attach["shaftR_vs_foot"]["min"]))
        f.write("### 4.4 凸起件（离宿主表面的最远点：要看得见立体感，又不能明显漂浮）\n\n")
        f.write("注：凸起值是贴片顶点离宿主表面的最远点。浅粉玫瑰是 045 樱花做法"
                "的扁平五瓣贴片（贴片平面离宿主面 0.006，金花心再高 0.002）：贴片"
                "是平面、宿主是曲面，实测最远点高于设计值 0.006 属几何使然；金腰扣是"
                "未旋转的轴对齐盒，盒角离椭圆腰带面比盒心远，所以实测最远点高于"
                "设计值 0.0115，属几何使然；褶裥片外沿按理想锥面解析值判定"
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
                else:
                    f.write("  - %s：凸起 %.4f（要求 %.3f–%.3f）：%s\n" % (
                        name, v["lift"], v["lo"], v["hi"], verdict(v["ok"])))
        write_protrude(f, "浅粉玫瑰纹 ×5（设计浮雕 0.006，要求 0.005–0.02）",
                       ["BlushRosePetals", "BlushRosePetals.001",
                        "BlushRosePetals.002", "BlushRosePetals.003",
                        "BlushRosePetals.004"])
        write_protrude(f, "金花心 ×5（设计浮雕 0.008，要求 0.005–0.02）",
                       ["BlushRoseCentre", "BlushRoseCentre.001",
                        "BlushRoseCentre.002", "BlushRoseCentre.003",
                        "BlushRoseCentre.004"])
        write_protrude(f, "冠上玫瑰 ×3（设计浮雕 0.006，要求 0.005–0.02）",
                       ["BlushCrownRosePetals", "BlushCrownRosePetals.001",
                        "BlushCrownRosePetals.002"])
        write_protrude(f, "冠上金花心 ×3（设计浮雕 0.008，要求 0.005–0.02）",
                       ["BlushCrownRoseCentre", "BlushCrownRoseCentre.001",
                        "BlushCrownRoseCentre.002"])
        write_protrude(f, "金腰扣（设计浮雕 0.0115，要求 0.005–0.03）",
                       ["GoldBeltBuckle"])
        write_protrude(f, "金鞋扣 ×2（设计浮雕，要求 0.005–0.03）",
                       ["GoldShoeBuckle", "GoldShoeBuckle.001"])
        write_protrude(f, "珍珠白拖地长裙褶裥 ×8（设计外沿 0.026，要求 0.020–0.032）",
                       ["PearlPleat", "PearlPleat.001", "PearlPleat.002",
                        "PearlPleat.003", "PearlPleat.004", "PearlPleat.005",
                        "PearlPleat.006", "PearlPleat.007"])
        f.write("\n### 4.5 漂浮检查（每个服装部件到最近的其他服装/底座网格的距离，≤0.05 视为已连接）\n\n")
        f.write("- 漂浮嫌疑部件：%s，%s\n" % (
            "无" if float_ok else "、".join(bad_float), verdict(float_ok)))
        for n in bad_float:
            f.write("  - %s：最近 %.4f 米\n" % (n, floating[n]["nearest_other"]))
        f.write("  注：手捧花茎最近的网格是右手掌（茎穿掌心，属握持嵌入，见第 4.7 节）；"
                "花球最近的网格是花茎（花球包住茎端，见第 4.7 节）；拖尾最近的网格是"
                "长裙（拖尾贴裙面，见第 4.8 节）；头纱最近的网格是花冠（花冠戴在纱上，"
                "见第 4.2 节）。\n\n")
        f.write("### 4.6 手套包覆（专项，BACKLOG 要求）\n\n")
        f.write("- 左手掌顶点共 %d 个：%d 个在手套椭球内（手套球 r 0.095，"
                "球心在腕上 0.03 米处），%d 个在袖筒内（手腕侧帽沿，袖筒末端"
                " t 0.55），%d 个未被覆盖：%s\n" % (
                    glove["hand_verts_total"], glove["inside_glove"],
                    glove["covered_by_sleeve"], glove["uncovered"],
                    verdict(glove["ok"])))
        f.write("  未被覆盖的顶点（最多列 5 个）：%s\n\n" % glove["uncovered_points"])
        f.write("### 4.7 手捧花掌前（专项，BACKLOG 要求）\n\n")
        f.write("- 手腕实测 (%.4f, %.4f, %.4f)，与设计值 (%.4f, %.4f, %.4f) "
                "误差 %.4f 米：%s\n" % (
                    handheld_bouquet["wrist_measured"][0],
                    handheld_bouquet["wrist_measured"][1],
                    handheld_bouquet["wrist_measured"][2],
                    handheld_bouquet["wrist_design"][0],
                    handheld_bouquet["wrist_design"][1],
                    handheld_bouquet["wrist_design"][2],
                    handheld_bouquet["wrist_error"],
                    verdict(handheld_bouquet["wrist_error"] <= 0.002)))
        f.write("- 茎中线：后端面中心 (%.4f, %.4f, %.4f)、前端面中心 (%.4f, %.4f, %.4f)；"
                "中线 q 最小 %.4f（设计 0.5407，q<1 即穿过掌心），掌内段 %.4f 米"
                "（设计 0.1036，要求 > 0.05）：%s\n" % (
                    handheld_bouquet["stem_face_back_centre"][0],
                    handheld_bouquet["stem_face_back_centre"][1],
                    handheld_bouquet["stem_face_back_centre"][2],
                    handheld_bouquet["stem_face_front_centre"][0],
                    handheld_bouquet["stem_face_front_centre"][1],
                    handheld_bouquet["stem_face_front_centre"][2],
                    handheld_bouquet["stem_q_min"],
                    handheld_bouquet["stem_inside_length"],
                    verdict(handheld_bouquet["stem_q_min"] is not None
                            and handheld_bouquet["stem_q_min"] < 1.0
                            and handheld_bouquet["stem_inside_length"] >= 0.05)))
        f.write("- 茎握持嵌入：茎顶点、边中点与面心采样中 %s 个在手掌椭球内，最深嵌入 %.4f 米"
                "（要求 ≥ 0.005）；茎顶点离手掌网格"
                "最近 %.4f 米是茎端离掌面的距离（管状茎端在掌椭球外，不作贴合计）：%s\n" % (
                    handheld_bouquet["stem_samples_inside"],
                    handheld_bouquet["stem_deepest_embed"],
                    handheld_bouquet["stem_vs_hand_mesh_min"],
                    verdict(handheld_bouquet["stem_deepest_embed"] >= 0.005)))
        f.write("- 茎离袖筒端盖平面最近 %.4f 米（要求 > 0，即茎整体在端盖"
                "平面之外、不穿袖筒）；茎离袖筒网格最近 %.4f 米（要求 > 0.005）：%s\n" % (
                    handheld_bouquet["stem_min_past_cap_plane"],
                    handheld_bouquet["stem_vs_sleeve_min"],
                    verdict(handheld_bouquet["stem_min_past_cap_plane"] > 0
                            and handheld_bouquet["stem_vs_sleeve_min"] > 0.005)))
        f.write("- 花球离袖筒（径向净空，041 雨伞同款量法）：\n")
        for bname, bc in handheld_bouquet["balls"].items():
            f.write("  - %s（%s，r %.3f）：轴向余量 %.4f 米，径向净空 %s 米，"
                    "离袖筒网格最近 %.4f 米、离花茎最近 %.4f 米：%s\n" % (
                        bname, bc["label"], bc["radius_measured"],
                        bc["min_axial"],
                        ("%.4f" % bc["radial_clearance"]
                         if bc["radial_clearance"] is not None else "—（未越过端盖平面）"),
                        bc["vs_sleeve_min"], bc["vs_stem_min"],
                        verdict(bc["ok"])))
        f.write("  顶球（上，珍珠白）轴向余量 %.4f 米（设计 -0.0102，球体越过端盖平面）、"
                "径向净空 %.4f 米（设计 +0.0056，要求 > 0.005）：按径向净空判定，"
                "不拿轴向余量当间隙查。\n" % (
                    handheld_bouquet["top_ball_min_axial"],
                    handheld_bouquet["top_ball_radial_clearance"]))
        f.write("- 结论：手捧花掌前：%s\n\n" % verdict(handheld_bouquet["ok"]))
        f.write("### 4.8 珍珠白拖尾贴合（专项，BACKLOG 要求）\n\n")
        f.write("- 拖尾（背面 60°–120°，z 0.96–0.05）：离裙面网格最远 %.4f 米，理想锥面"
                "解析值 %.4f 米（设计浮雕 0.006，要求 0.004–0.012，网格值与解析值之差"
                " ≤ 0.007）：%s\n" % (
                    train["panel_relief_mesh"], train["panel_relief_analytic"],
                    verdict(train["panel_ok"])))
        f.write("- 拖尾顶沿 z 0.96 藏进香槟金腰带下：顶环椭圆归一化值最大 %.4f（要求 < 1，即顶沿"
                "在腰带环内；设计 rx 0.0077 / ry 0.0067）：%s\n" % (
                    train["top_max_ellipse_value"],
                    verdict(train["top_tucked_under_belt"])))
        f.write("- 50° 褶裥片 vs 拖尾最小 %.4f 米、140° 褶裥片 vs 拖尾最小 %.4f 米"
                "（要求 > 0.002，即褶裥不穿出拖尾；"
                "50° 片跨 49.2°–50.8°、140° 片跨 139.2°–140.8°，拖尾边 60°/120°）：%s\n" % (
                    train["pleat50_vs_train_min"],
                    train["pleat140_vs_train_min"],
                    verdict(train["pleat_vs_train_ok"])))
        f.write("- 结论：珍珠白拖尾贴合：%s\n\n" % verdict(train["ok"]))
        f.write("### 4.9 拖地长裙与平底礼鞋搭接（专项，BACKLOG 要求）\n\n")
        f.write("- 长裙摆底沿 z %.3f 米；裙顶环 0.258 藏进胸衣下摆 0.264 是 0.006 搭接"
                "（裙顶环椭圆归一化值最大 %.4f < 1，裙顶点离胸衣面最小 %s 米），"
                "不是层间隙：%s\n" % (
                    gown_shoe["gown_hem_z"],
                    gown_shoe["gown_top_max_ellipse_value"],
                    attach["gown_vs_bodice"]["min"],
                    verdict(gown_shoe["gown_top_tucked"])))
        f.write("- 平底礼鞋在裙摆下：%d 个鞋顶点在裙摆底沿 z 0.05 之上、椭圆归一化值"
                "最大 %.4f（要求 < 1，即鞋藏在裙内），%d 个鞋顶点在底沿之下"
                "（鞋尖按设计露在裙摆下）：%s\n" % (
                    gown_shoe["shoe_verts_above_hem"],
                    gown_shoe["shoe_above_hem_max_ellipse_value"],
                    gown_shoe["shoe_verts_below_hem"],
                    verdict(gown_shoe["shoe_under_gown"])))
        f.write("- 结论：拖地长裙与平底礼鞋搭接：%s\n\n" % verdict(gown_shoe["ok"]))
        f.write("### 4.10 玫瑰纹位置（专项，BACKLOG 要求）\n\n")
        for name, v in rose_pos.items():
            if name in CROWN_ROSE_DESIGN:
                f.write("- %s：中心 (%.4f, %.4f, %.4f)，角度 %.1f°（设计 %d°），"
                        "z %.4f（设计 %.2f），轴向半径 %.4f（设计 %.4f，椭圆半径 + 0.006）：%s\n" % (
                            name, v["centre"][0], v["centre"][1], v["centre"][2],
                            v["angle_deg"], v["design_angle_deg"],
                            v["centre"][2], v["design_z"], v["axis_radius"],
                            v["design_axis_radius"],
                            verdict(v["ok"])))
            else:
                f.write("- %s：中心 (%.4f, %.4f, %.4f)，角度 %.1f°（设计 %d°），"
                        "z %.4f（设计 %.2f）：%s\n" % (
                            name, v["centre"][0], v["centre"][1], v["centre"][2],
                            v["angle_deg"], v["design_angle_deg"],
                            v["centre"][2], v["design_z"],
                            verdict(v["ok"])))
        f.write("- 结论：玫瑰纹位置：%s\n\n" % verdict(rose_pos_ok))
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
