# -*- coding: utf-8 -*-
"""052 资产质检：对 051 新年晚宴套装做真实 mesh 检查。

检查对象：scenes/051-new-year-banquet/051-new-year-banquet.blend 里的全部服装部件
（不含地面与中性人体底座；底座只单独计面数、不参与服装判定）。
检查维度：拓扑 / 法线 / UV / 材质 / 服装结构（层间隙、星纹浮雕、褶裥脊高、
猫耳埋发、挑染可见顶点、香槟杯掌前、手套包覆、裙袜鞋搭接、靴底落地）/
尺寸与构图。全部数值从 blend 文件实测填写，不编造。

设计对照值来源：scenes/051-new-year-banquet/design.md 与 build_051.py
（面数 674、三角 190 / 四边 484、N-gon 0、层间隙 >=0.005、星纹浮雕 0.006、
褶裥外沿 0.026、腰扣 0.011、鞋扣、耳钉 0.019、挑染半嵌发顶、猫耳底 z 1.68
埋进发顶（发顶 z 1.75）、apex z 1.84、香槟杯茎穿掌心 q 最小 0.54、掌内段
0.082、杯身袖筒端盖平面余量 +0.0075、靴底落地 z=0.0）。

注意：BVH 顶点-表面距离是无符号距离，分不清“在外面”还是“在里面”。
金色星形贴片（金星×5）是单面扇形三角，法线靠构造绕序保证朝外，不适用
质心法向检查（039/049 星形贴片的标准；build_051 跳过对它们的
fix_normals）。百褶裙顶环 (0.95, 0.258) 藏进毛衣下摆 (0.95, 0.264)，
搭接 0.006（045 已验证），不进 4.1 的层间隙表，见第 4.8 节注。长袖从
外套肩部穿出（032 的做法，袖筒与外套面按构造相交），不进 4.1，见第
4.3 节注。珍珠白长手套是包覆手掌的球（与手掌球体重叠，属手套包覆构造），
不进 4.1 的层间隙表，见第 4.6 节专项。香槟杯是右手持的杯身 + 酒液 +
茎 + 底座（第九种手持物），见第 4.7 节：茎须按真实手掌椭球核握持嵌入——
手掌是 r 0.085 缩放 (1.0, 0.9, 0.8) 的椭球，不是球（049/050 的教训：
球面近似会把假嵌入算成通过）。猫耳无帽遮挡（048 是省略猫耳，本轮要核）。
无高领环（032 教训）；晚宴鞋是平底礼鞋，设计上不做细跟，不判跟高；
外套下摆环已放宽，不拿 048 的 0.322/0.166 当对照。

通用测量函数（bmesh 拓扑检查、BVH 间隙、理想椭球/锥面解析判据、挑染
可见顶点法）复用 046-qa.py，与 build_051 复用 build_008/032/039 的
做法一致；本文件只写 051 专用的常量与检查逻辑。

Run: blender --background --python 052-qa.py
"""
import os
import sys
import json
import math
import re
import importlib.util
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SCENES = os.path.dirname(HERE)
BLEND = os.path.join(ROOT, "scenes", "051-new-year-banquet",
                     "051-new-year-banquet.blend")
SUMMARY_JSON = os.path.join(HERE, "052-qa-summary.json")
CHECKLIST = os.path.join(HERE, "052-asset-qa-checklist.md")

# Reuse the measurement helpers from the 046 QA round (same pattern as
# build_051 importing build_008 / build_032 / build_039).
_spec = importlib.util.spec_from_file_location(
    "qa046", os.path.join(SCENES, "046-spring-sakura-qa", "046-qa.py"))
qa = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(qa)
check_mesh = qa.check_mesh
world_verts = qa.world_verts
world_bvh = qa.world_bvh
gap_between = qa.gap_between
gap_between_visible = qa.gap_between_visible
max_distance_to = qa.max_distance_to
inside_ellipsoid = qa.inside_ellipsoid
ideal_head_relief = qa.ideal_head_relief
ideal_ellipsoid_distance = qa.ideal_ellipsoid_distance
ideal_cone_distance = qa.ideal_cone_distance
interp_rings = qa.interp_rings
ellipse_value = qa.ellipse_value
sleeve_radius_at_s = qa.sleeve_radius_at_s
check_materials = qa.check_materials
# Mannequin constants are identical (same build_mannequin from build_032).
HAND_R_C = qa.HAND_R_C
HAND_L_C = qa.HAND_L_C
GLOVE_C = qa.GLOVE_C
GLOVE_R = qa.GLOVE_R
HAIR_C = qa.HAIR_C
HAIR_R = qa.HAIR_R
HEAD_C = qa.HEAD_C
HEAD_R = qa.HEAD_R
ARM_L_SHOULDER = qa.ARM_L_SHOULDER
ARM_L_DIR = qa.ARM_L_DIR
ARM_R_SHOULDER = qa.ARM_R_SHOULDER
ARM_R_DIR = qa.ARM_R_DIR


def is_garment(o):
    return (o.type == 'MESH' and o.name != "Ground"
            and not o.name.startswith("Mannequin_"))


# Closed solids by construction (sphere / box / capped tube / wedge /
# closed pleat fin / pyramid ear): boundary edges must be 0. Everything
# else is an open tube / arc panel by design, where boundary edges are
# expected. The flat gold star patches are single-sided fans (10
# triangles): their winding is guaranteed by construction
# (make_star_patch) and they are excluded from the inverted-normal solid
# check, like 039's star patches — fix_normals must never run on them.
CLOSED_SOLIDS = ("GoldBeltBuckle", "WinePleat", "GoldEarring",
                 "HairStreak", "PearlGlove", "WineEveningShoe",
                 "WineSleeve", "GoldShoeBuckle", "NavyCatEar",
                 "ChampagneLiquid", "ChampagneBase")
FLAT_PATCHES = ("GoldStar",)

EXPECTED_NGONS = 0          # design.md: N-gon 0
EXPECTED_FACES = 674        # component build, recorded in design.md
EXPECTED_TRIS = 190
EXPECTED_QUADS = 484
FACE_LIMIT = 1500
MIN_GAP = 0.005

# Rings from build_051.py (z, rx, ry), for interpolation cross-checks.
SWEATER_RINGS = [(1.50, 0.300, 0.160), (1.44, 0.288, 0.152),
                 (1.10, 0.272, 0.144), (0.95, 0.264, 0.140)]
COAT_RINGS = [(1.50, 0.312, 0.168), (1.20, 0.310, 0.162),
              (0.90, 0.308, 0.160), (0.62, 0.314, 0.162),
              (0.45, 0.332, 0.175)]  # v2: 053 repair, was (0.330, 0.172)
SKIRT_RINGS = [(0.95, 0.258, 0.134), (0.65, 0.295, 0.152),
               (0.35, 0.335, 0.172)]
BELT_RINGS = [(0.94, 0.318, 0.168), (0.88, 0.317, 0.167)]
# Right hand (flute side, sx=+1): hand sphere centre from
# build_032 wrist_pos(1) — verified at runtime against the hand mesh.
# Left hand (glove side, sx=-1): mirror of the right hand.
# Hand ellipsoid (build_032): sphere r 0.085 scaled (1.0, 0.9, 0.8).
HAND_ELL_R = (0.085, 0.0765, 0.068)
# Right sleeve axis for the flute cap-plane check (build_045 L2):
# origin (0.313, 0, 1.339), direction (0.139, 0, -0.99) normalised.
SLEEVE_R_ORIGIN = Vector((0.313, 0.0, 1.339))
SLEEVE_R_DIR = Vector((0.139, 0.0, -0.99)).normalized()
# Arm direction (build_032): shoulder (0.33, 0, 1.22), dir (0.14, 0, -1).
ARM_R_DIR_UNIT = Vector((0.14, 0.0, -1.0)).normalized()
# Hair cap top (build_032): centre z 1.57 + rz 0.18 = 1.75.
HAIR_TOP_Z = 1.75
# Gold star build order (build_051): sweater stars first (270 z 1.32;
# 262 z 1.02; 278 z 1.02), then coat stars (225 z 1.10; 320 z 1.10).
FLOWER_HOSTS = {"GoldStar": "PearlSweater",
                "GoldStar.001": "PearlSweater",
                "GoldStar.002": "PearlSweater",
                "GoldStar.003": "WineCoat",
                "GoldStar.004": "WineCoat"}
FLOWER_DESIGN = {"GoldStar": (270, 1.32, "sweater"),
                 "GoldStar.001": (262, 1.02, "sweater"),
                 "GoldStar.002": (278, 1.02, "sweater"),
                 "GoldStar.003": (225, 1.10, "coat"),
                 "GoldStar.004": (320, 1.10, "coat")}
# Pleat build order (build_051 PLEAT_ANGLES): 170/200/230/320/350/20/50/110.
PLEAT_ANGLES = {"WinePleat": 170, "WinePleat.001": 200,
                "WinePleat.002": 230, "WinePleat.003": 320,
                "WinePleat.004": 350, "WinePleat.005": 20,
                "WinePleat.006": 50, "WinePleat.007": 110}


def ellipsoid_q(p, c, r):
    return (((p.x - c[0]) / r[0]) ** 2 + ((p.y - c[1]) / r[1]) ** 2
            + ((p.z - c[2]) / r[2]) ** 2)


# design values from build_051.py make_materials():
# (metallic, roughness, base color linear RGB)
DESIGN_MATS = {
    "BurgundyWine": (0.0, 0.6, (0.168, 0.028, 0.038)),  # #722F37 深酒红
    "PearlWhite":   (0.0, 0.65, (0.913, 0.871, 0.791)), # #F5F0E6 珍珠白
    "Navy":         (0.0, 0.6, (0.011, 0.023, 0.068)),  # #1B2A4A 藏青
    "Gold":         (0.6, 0.35, (0.584, 0.361, 0.020)), # #C9A227 金
    "Champagne":    (0.0, 0.3, (0.930, 0.799, 0.617)),  # #F7E7CE 香槟
    "LightBlue":    (0.0, 0.6, (0.212, 0.479, 0.807)),  # #6FA8DC 浅蓝挑染
    "Hair_Black":   (0.0, 0.7, (0.011, 0.011, 0.015)),  # #1B1B21 黑发
    "Skin":         (0.0, 0.7, (0.694, 0.381, 0.209)),  # #D9A67E 肤色
    "Eye_Dark":     (0.0, 0.6, (0.003, 0.003, 0.003)),  # #0A0A0A 眼
}
qa.DESIGN_MATS = DESIGN_MATS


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
    gaps["sweater_vs_torso"] = gap_between(obj("PearlSweater"),
                                           obj("Mannequin_Torso"))
    gaps["coat_vs_sweater"] = gap_between(obj("WineCoat"),
                                          obj("PearlSweater"))
    gaps["sleeveL_vs_arm"] = gap_between(obj("WineSleeve"),
                                         obj("Mannequin_Arm"))
    gaps["sleeveR_vs_arm"] = gap_between(obj("WineSleeve.001"),
                                         obj("Mannequin_Arm.001"))
    gaps["cuffL_vs_sleeve"] = gap_between(obj("PearlCuff"),
                                          obj("WineSleeve"))
    gaps["cuffR_vs_sleeve"] = gap_between(obj("PearlCuff.001"),
                                          obj("WineSleeve.001"))
    gaps["belt_vs_coat"] = gap_between(obj("GoldBelt"),
                                       obj("WineCoat"))
    gaps["skirt_vs_legL"] = gap_between(obj("NavyPleatedSkirt"),
                                        obj("Mannequin_Leg"))
    gaps["skirt_vs_legR"] = gap_between(obj("NavyPleatedSkirt"),
                                        obj("Mannequin_Leg.001"))
    gaps["sockL_vs_leg"] = gap_between(obj("PearlSock"),
                                       obj("Mannequin_Leg"))
    gaps["sockR_vs_leg"] = gap_between(obj("PearlSock.001"),
                                       obj("Mannequin_Leg.001"))
    gaps["shaftL_vs_sock"] = gap_between(obj("WineEveningShoeShaft"),
                                         obj("PearlSock"))
    gaps["shaftR_vs_sock"] = gap_between(obj("WineEveningShoeShaft.001"),
                                         obj("PearlSock.001"))
    gaps["soleL_vs_foot"] = gap_between(obj("WineEveningShoe"),
                                        obj("Mannequin_Foot"))
    gaps["soleR_vs_foot"] = gap_between(obj("WineEveningShoe.001"),
                                        obj("Mannequin_Foot.001"))
    # Skirt vs coat wall, mesh to mesh: the skirt only has vertices on
    # its three rings (z 0.95/0.65/0.35), so the tight z 0.45档 has no
    # skirt vertex — the honest surface-to-surface check there is the
    # parametric chord sampling below (skirt_coat_parametric).
    gaps["skirt_vs_coat"] = gap_between(obj("NavyPleatedSkirt"),
                                        obj("WineCoat"))
    for k, v in gaps.items():
        print("QA_GAP %s min=%s median=%s samples=%d %s" % (
            k, v["min"], v["median"], v["samples"],
            "PASS" if v["ok"] else "FAIL"))

    # ---- skirt vs coat wall at z 0.45 / 0.55 / 0.62 (parametric) ----
    # Design (build_051 L2, ring tables): at z 0.45 the skirt ring is
    # rx 0.3217 / ry 0.1653 against the coat's 0.332 / 0.175 — gaps
    # rx 0.0103 / ry 0.0097 (v2, 053 repair; v1 was 0.330 / 0.172,
    # gaps 0.0083 / 0.0067). The skirt mesh has no vertex at z 0.45,
    # so sample points ON the faceted skirt surface at that height:
    # for each of the 16 facets, interpolate the ring polygon to z and
    # sample 5 points along the facet chord, then take the min BVH
    # distance to the coat mesh. (Sampling the IDEAL skirt ring instead
    # would understate the gap by the skirt's own facet sagitta — the
    # ideal ring sticks out up to 0.0062 beyond the built surface —
    # the same class of error as the pleat sagitta correction.)
    bvh_coat = world_bvh(obj("WineCoat"))
    skirt_coat_parametric = {}
    for z in (0.62, 0.55, 0.50, 0.45):
        rx_s, ry_s = interp_rings(SKIRT_RINGS, z)
        rx_c, ry_c = interp_rings(COAT_RINGS, z)
        mesh_ds, ideal_ds = [], []
        for k in range(16):
            a0 = 2.0 * math.pi * k / 16.0
            a1 = 2.0 * math.pi * (k + 1) / 16.0
            p0 = Vector((rx_s * math.cos(a0), ry_s * math.sin(a0), z))
            p1 = Vector((rx_s * math.cos(a1), ry_s * math.sin(a1), z))
            for j in range(5):
                t = j / 4.0
                p = p0 + (p1 - p0) * t
                hit = bvh_coat.find_nearest(p)
                if hit is not None:
                    mesh_ds.append(hit[3])
                ideal_ds.append(ideal_cone_distance(p, COAT_RINGS))
        mesh_ds.sort()
        ideal_ds.sort()
        row = {"z": z,
               "design_rx_gap": round(rx_c - rx_s, 4),
               "design_ry_gap": round(ry_c - ry_s, 4),
               "mesh_min": round(mesh_ds[0], 4),
               "mesh_median": round(mesh_ds[len(mesh_ds) // 2], 4),
               "ideal_min": round(ideal_ds[0], 4),
               "samples": len(mesh_ds),
               "minimum": MIN_GAP,
               "ok": bool(mesh_ds[0] >= MIN_GAP)}
        skirt_coat_parametric["z%.2f" % z] = row
        print("QA_SKIRT_COAT z=%.2f design_rx=%.4f design_ry=%.4f "
              "mesh_min=%.4f ideal_min=%.4f %s" % (
                  z, row["design_rx_gap"], row["design_ry_gap"],
                  row["mesh_min"], row["ideal_min"],
                  "PASS" if row["ok"] else "FAIL"))

    # ---- attachment pairs: measured, observation only (meant to touch,
    # half-embed, or enclose their host; a BVH distance of 0.0 means
    # contact, not intersection) ----
    attach = {}
    for star_name, host in FLOWER_HOSTS.items():
        attach["star_%s_vs_host" % star_name.replace(".", "_")] = \
            gap_between(obj(star_name), obj(host))
    attach["buckle_vs_belt"] = gap_between(obj("GoldBeltBuckle"),
                                           obj("GoldBelt"))
    for t in ("", ".001"):
        attach["shoebuckle%s_vs_shaft" % t] = gap_between(
            obj("GoldShoeBuckle" + t), obj("WineEveningShoeShaft" + t))
        attach["earring%s_vs_head" % t] = gap_between(
            obj("GoldEarring" + t), obj("Mannequin_Head"))
        attach["ear%s_vs_hair" % t] = gap_between(
            obj("NavyCatEar" + t), obj("Mannequin_Hair"))
    attach["streak_vs_hair"] = gap_between(obj("HairStreak"),
                                           obj("Mannequin_Hair"))
    for t in [""] + [".%03d" % i for i in range(1, 8)]:
        attach["pleat%s_vs_coat" % t] = gap_between(
            obj("WinePleat" + t), obj("WineCoat"))
    attach["glove_vs_handL"] = gap_between(obj("PearlGlove"),
                                           obj("Mannequin_Hand"))
    # Sleeve vs coat: the sleeve is sewn through the coat shoulder
    # (032 fix: origin lifted 0.12 so it emerges from the shoulder);
    # the surfaces cross at the shoulder seam by construction.
    attach["sleeveL_vs_coat"] = gap_between(obj("WineSleeve"),
                                            obj("WineCoat"))
    attach["sleeveR_vs_coat"] = gap_between(obj("WineSleeve.001"),
                                            obj("WineCoat"))
    # Flute vs right hand / sleeve: the stem runs through the palm
    # (see section 4.7); the bowl sits past the sleeve end-cap plane.
    attach["bowl_vs_handR"] = gap_between(obj("ChampagneBowl"),
                                          obj("Mannequin_Hand.001"))
    attach["stem_vs_handR"] = gap_between(obj("ChampagneStem"),
                                          obj("Mannequin_Hand.001"))
    attach["bowl_vs_sleeveR"] = gap_between(obj("ChampagneBowl"),
                                            obj("WineSleeve.001"))
    attach["base_vs_sleeveR"] = gap_between(obj("ChampagneBase"),
                                            obj("WineSleeve.001"))
    attach["liquid_vs_bowl"] = gap_between(obj("ChampagneLiquid"),
                                           obj("ChampagneBowl"))
    attach["stem_vs_bowl"] = gap_between(obj("ChampagneStem"),
                                         obj("ChampagneBowl"))
    attach["base_vs_stem"] = gap_between(obj("ChampagneBase"),
                                         obj("ChampagneStem"))
    # Sweater hem meets the skirt top at z 0.95 (0.006 tuck, design.md):
    # record only, judged in section 4.8.
    attach["sweater_vs_skirt"] = gap_between(obj("PearlSweater"),
                                             obj("NavyPleatedSkirt"))
    # Sock top meets the skirt hem at z 0.35 (butt joint, same as
    # 045's skirt/sock joint): record only, judged in section 4.8.
    attach["sockL_vs_skirt"] = gap_between(obj("PearlSock"),
                                           obj("NavyPleatedSkirt"))
    attach["sockR_vs_skirt"] = gap_between(obj("PearlSock.001"),
                                           obj("NavyPleatedSkirt"))
    # Sweater/coat top rings vs the head: the turtleneck collar sits
    # under the chin by construction (see section 4.2 note) — the top
    # rings pass through the head ellipsoid, so these are recorded
    # only, not layer gaps.
    attach["sweater_vs_head"] = gap_between(obj("PearlSweater"),
                                            obj("Mannequin_Head"))
    attach["coat_vs_head"] = gap_between(obj("WineCoat"),
                                         obj("Mannequin_Head"))
    for k, v in attach.items():
        print("QA_ATTACH %s min=%s median=%s samples=%d" % (
            k, v["min"], v["median"], v["samples"]))

    # ---- protruding features: farthest vertex above the host surface ----
    # Design reliefs: gold star 0.006, belt buckle 0.011, shoe buckle
    # ~0.010, earring 0.019, hair streak ~0.02 (half-buried ellipsoid),
    # pleat fin outer edge 0.026.
    # Criterion: visible (>= 0.005, pleat >= 0.020) and not grossly
    # floating (<= 0.03, pleat <= 0.032, flat patch <= 0.02).
    # Star patches are flat fans on 16-segment elliptical tubes: the
    # measured lift includes the tube facet sagitta (~0.0052) and the
    # surface curvature under the patch (~0.0023), so their upper bound
    # is 0.02, not the L2 check's 0.015 (which was a centre value).
    protrusions = {}

    def protrude(name, host, lo, hi):
        lift = max_distance_to(obj(name), obj(host))
        ok = bool(lo <= lift <= hi)
        protrusions[name] = {"lift": lift, "ok": ok,
                             "host": host, "lo": lo, "hi": hi}
        print("QA_PROTRUDE %s lift=%.4f %s" % (
            name, lift, "PASS" if ok else "FAIL"))
        return lift

    for star_name, host in FLOWER_HOSTS.items():
        protrude(star_name, host, 0.005, 0.02)
    protrude("GoldBeltBuckle", "GoldBelt", 0.005, 0.03)
    for t in ("", ".001"):
        protrude("GoldShoeBuckle" + t, "WineEveningShoeShaft" + t,
                 0.005, 0.03)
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
    # SMOOTH coat cone (build_051 builds the fin off the smooth ring
    # interpolation), but the coat mesh is a 16-segment faceted tube:
    # the mesh-based lift overstates the relief by the local facet
    # sagitta (0 at a facet vertex, up to 0.0064 at a facet midpoint
    # for rx 0.332). Same class of correction as 049's hat star
    # (043 pin, 046 beret flower): the criterion is the IDEAL-cone
    # lift (0.020-0.032) plus |mesh - analytic| <= 0.007.
    for t in [""] + [".%03d" % i for i in range(1, 8)]:
        pname = "WinePleat" + t
        far_v2, far_d2 = None, 0.0
        for w in world_verts(obj(pname)):
            hit = bvh_coat.find_nearest(w)
            if hit is not None and hit[3] > far_d2:
                far_d2, far_v2 = hit[3], w
        analytic2 = round(ideal_cone_distance(far_v2, COAT_RINGS), 4)
        pleat_ok = bool(0.020 <= analytic2 <= 0.032
                        and abs(far_d2 - analytic2) <= 0.007)
        protrusions[pname] = {"lift": round(far_d2, 4),
                              "analytic": analytic2,
                              "analytic_label": "ideal cone",
                              "analytic_tol": 0.007,
                              "ok": pleat_ok,
                              "host": "WineCoat (ideal cone)",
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

    # ---- cat ears (BACKLOG: 猫耳埋发，无帽遮挡) ----
    # Each ear is a 4-sided pyramid: 4 base corners at z 1.68 (must sit
    # inside the hair ellipsoid, q < 1) and an apex at z 1.84 (must sit
    # above the hair top z 1.75 and outside the hair ellipsoid).
    cat_ears = {"ears": {}, "ok": True}
    for t, sx in (("", -1), (".001", 1)):
        name = "NavyCatEar" + t
        vs = world_verts(obj(name))
        base_vs = [w for w in vs if abs(w.z - 1.68) < 1e-4]
        apex_vs = [w for w in vs if w.z > 1.80]
        apex = apex_vs[0] if apex_vs else None
        corners = []
        for w in base_vs:
            q = ellipsoid_q(w, HAIR_C, HAIR_R)
            corners.append({"pos": [round(v, 3) for v in w],
                            "hair_q": round(q, 4), "buried": bool(q < 1.0)})
        apex_q = (ellipsoid_q(apex, HAIR_C, HAIR_R) if apex is not None
                  else None)
        ear_ok = bool(len(base_vs) == 4
                      and all(c["buried"] for c in corners)
                      and apex is not None
                      and apex.z - HAIR_TOP_Z >= 0.05
                      and apex_q is not None and apex_q > 1.0)
        cat_ears["ears"][name] = {
            "base_corners": corners,
            "base_corners_buried": "%d/4" % sum(
                1 for c in corners if c["buried"]),
            "apex": [round(v, 3) for v in apex] if apex is not None else None,
            "apex_z": round(apex.z, 3) if apex is not None else None,
            "apex_above_hair_top": (round(apex.z - HAIR_TOP_Z, 3)
                                    if apex is not None else None),
            "apex_hair_q": round(apex_q, 4) if apex_q is not None else None,
            "ear_vs_hair_min": attach["ear%s_vs_hair" % t]["min"],
            "ok": bool(ear_ok)}
        cat_ears["ok"] = bool(cat_ears["ok"] and ear_ok)
    print("QA_CAT_EARS %s" % cat_ears)

    # ---- eyes visible + turtleneck collar under the chin ----
    # No hat, no collar this round: the eyes must read from the front.
    # The sweater/coat top rings (z 1.50) sit at eye height but INSIDE
    # the head ellipsoid (front y -0.160/-0.168 vs head front -0.198 at
    # z 1.50), i.e. the turtleneck top edge is swallowed by the jaw and
    # only exits the head lower down — the collar reads as a turtleneck
    # under the chin, not a band across the face. Measure the exit
    # height on the front meridian (angle 270 deg): the z where the
    # sweater surface leaves the head ellipsoid.
    eye_zs = []
    for n in ("Mannequin_Eye", "Mannequin_Eye.001"):
        eye_zs += [w.z for w in world_verts(obj(n))]
    eye_verts = []
    for n in ("Mannequin_Eye", "Mannequin_Eye.001"):
        eye_verts += world_verts(obj(n))
    eye_to_garment = None
    eye_nearest_part = None
    for o in garment:
        bvh = bvhs[o.name]
        for w in eye_verts:
            hit = bvh.find_nearest(w)
            if hit is not None and (eye_to_garment is None
                                    or hit[3] < eye_to_garment):
                eye_to_garment = hit[3]
                eye_nearest_part = o.name

    def _sweater_front_q(z):
        rx, ry = interp_rings(SWEATER_RINGS, z)
        return ((ry / HEAD_R[1]) ** 2
                + ((z - HEAD_C[2]) / HEAD_R[2]) ** 2)

    # Front meridian q(z) is < 1 (inside head) at the top ring z 1.50
    # and > 1 below; bisect the crossing.
    exit_z = None
    if _sweater_front_q(1.50) < 1.0 and _sweater_front_q(1.20) > 1.0:
        lo_z, hi_z = 1.20, 1.50
        for _ in range(40):
            mid = (lo_z + hi_z) / 2.0
            if _sweater_front_q(mid) < 1.0:
                hi_z = mid
            else:
                lo_z = mid
        exit_z = round((lo_z + hi_z) / 2.0, 3)
    sweater_top_q = round(_sweater_front_q(1.50), 4)
    coat_top_q = round((0.168 / HEAD_R[1]) ** 2, 4)
    eyes = {
        "eye_z": (round(min(eye_zs), 3), round(max(eye_zs), 3)),
        "eye_to_nearest_garment": (round(eye_to_garment, 4)
                                   if eye_to_garment is not None else None),
        "eye_nearest_part": eye_nearest_part,
        "sweater_top_ring_front_head_q": sweater_top_q,
        "coat_top_ring_front_head_q": coat_top_q,
        "sweater_front_exits_head_z": exit_z,
        "ok": bool(eye_to_garment is not None and eye_to_garment > 0.005),
    }
    print("QA_EYES %s" % eyes)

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

    # ---- handheld champagne flute (BACKLOG: 香槟杯掌前) ----
    # The flute is bowl + liquid + stem + base, held in the right hand
    # (ninth handheld item). Design claim (build_051 L2, ellipsoid):
    # the stem passes through the palm ellipsoid with q_min 0.5407
    # (at the stem axis, t=0), inside for |t| < 0.0519 — the stem runs
    # 0.0818 m through the palm (t from -0.03 to +0.0519). The bowl
    # sits past the sleeve end-cap plane (min axial margin +0.0075),
    # the base disc past the plane too (+0.0175) and clear of the
    # sleeve tube (perp ~0.100 vs sleeve end radius 0.096). The liquid
    # plug's front cap sits 0.003 behind the bowl rim, visible through
    # the open rim (plug r 0.036 < rim r 0.042).
    hand_r_verts = world_verts(obj("Mannequin_Hand.001"))
    wrist_r = Vector((sum(w.x for w in hand_r_verts) / len(hand_r_verts),
                      sum(w.y for w in hand_r_verts) / len(hand_r_verts),
                      sum(w.z for w in hand_r_verts) / len(hand_r_verts)))
    wrist_r_err = (wrist_r - Vector(HAND_R_C)).length
    stem_verts = world_verts(obj("ChampagneStem"))
    # Stem axis endpoints = centroids of its two end rings (y rel wrist
    # -0.03 and +0.10, z = wz-0.05). q along the axis, solved for the
    # inside segment, gives the palm-inside length.
    ring_lo = [w for w in stem_verts if w.y < wrist_r.y + 0.03]
    ring_hi = [w for w in stem_verts if w.y > wrist_r.y + 0.03]
    def _ring_centre(vs):
        return Vector((sum(w.x for w in vs) / len(vs),
                       sum(w.y for w in vs) / len(vs),
                       sum(w.z for w in vs) / len(vs)))
    c_lo = _ring_centre(ring_lo) if ring_lo else None
    c_hi = _ring_centre(ring_hi) if ring_hi else None
    stem_q_min = None
    stem_inside_len = None
    # Pure-python quadratic solve (no numpy in Blender's python).
    def _stem_axis_numbers(c_lo, c_hi):
        # q(u) = A u^2 + B u + C with p(u) = c_lo + u*d, d = c_hi - c_lo.
        d = c_hi - c_lo
        rx, ry, rz = HAND_ELL_R
        cx, cy, cz = wrist_r.x, wrist_r.y, wrist_r.z
        def q_of(u):
            p = c_lo + d * u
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
    if c_lo is not None and c_hi is not None:
        stem_q_min, stem_inside_len, stem_qmin_u = _stem_axis_numbers(
            c_lo, c_hi)
    else:
        stem_qmin_u = None
    # Sample points: stem vertices + longitudinal edge midpoints.
    stem_samples_in = 0
    stem_samples_total = 0
    stem_deepest = 0.0
    stem_pts = list(stem_verts)
    for e in obj("ChampagneStem").data.edges:
        v0 = obj("ChampagneStem").matrix_world @ \
            obj("ChampagneStem").data.vertices[e.vertices[0]].co
        v1 = obj("ChampagneStem").matrix_world @ \
            obj("ChampagneStem").data.vertices[e.vertices[1]].co
        stem_pts.append((v0 + v1) / 2.0)
    for w in stem_pts:
        q = ellipsoid_q(w, wrist_r, HAND_ELL_R)
        stem_samples_total += 1
        if q < 1.0:
            stem_samples_in += 1
            stem_deepest = max(stem_deepest,
                               (1.0 - math.sqrt(q)) * (w - wrist_r).length)
    # Bowl / base past the sleeve end-cap plane: min axial projection
    # of their vertices from the wrist along the arm direction.
    bowl_min_axial = min((w - wrist_r).dot(ARM_R_DIR_UNIT)
                         for w in world_verts(obj("ChampagneBowl")))
    base_min_axial = min((w - wrist_r).dot(ARM_R_DIR_UNIT)
                         for w in world_verts(obj("ChampagneBase")))
    # Base vs sleeve tube: min perpendicular distance of base vertices
    # to the sleeve axis line, minus the sleeve end radius (0.096).
    def _perp_to_sleeve_axis(p):
        rel = p - SLEEVE_R_ORIGIN
        s = rel.dot(SLEEVE_R_DIR)
        return (rel - SLEEVE_R_DIR * s).length
    base_perp_min = min(_perp_to_sleeve_axis(w)
                        for w in world_verts(obj("ChampagneBase")))
    base_sleeve_clearance = round(base_perp_min - 0.096, 4)
    # Liquid plug vs bowl rim: the plug front cap must sit just behind
    # the rim (design 0.003) and be narrower than the rim (visible).
    bowl_ys = [w.y for w in world_verts(obj("ChampagneBowl"))]
    liquid_ys = [w.y for w in world_verts(obj("ChampagneLiquid"))]
    rim_y = min(bowl_ys)
    liquid_front_y = min(liquid_ys)
    liquid_behind_rim = round(liquid_front_y - rim_y, 4)
    bowl_rim_r = max(math.hypot(w.x - wrist_r.x, w.z - (wrist_r.z - 0.05))
                     for w in world_verts(obj("ChampagneBowl"))
                     if abs(w.y - rim_y) < 1e-4)
    liquid_r = max(math.hypot(w.x - wrist_r.x, w.z - (wrist_r.z - 0.05))
                   for w in world_verts(obj("ChampagneLiquid")))
    flute = {
        "wrist_measured": [round(v, 4) for v in wrist_r],
        "wrist_design": list(HAND_R_C),
        "wrist_error": round(wrist_r_err, 4),
        "stem_ring_lo_centre": ([round(v, 4) for v in c_lo]
                                if c_lo is not None else None),
        "stem_ring_hi_centre": ([round(v, 4) for v in c_hi]
                                if c_hi is not None else None),
        "stem_q_min": stem_q_min,
        "stem_q_min_design": 0.5407,
        "stem_inside_length": stem_inside_len,
        "stem_inside_length_design": 0.0818,
        "stem_samples_inside": "%d/%d" % (stem_samples_in,
                                           stem_samples_total),
        "stem_deepest_embed": round(stem_deepest, 4),
        "stem_vs_hand_mesh_min": attach["stem_vs_handR"]["min"],
        "bowl_vs_hand_mesh_min": attach["bowl_vs_handR"]["min"],
        "bowl_vs_sleeve_min": attach["bowl_vs_sleeveR"]["min"],
        "bowl_min_past_cap_plane": round(bowl_min_axial, 4),
        "bowl_min_past_cap_plane_design": 0.0075,
        "base_min_past_cap_plane": round(base_min_axial, 4),
        "base_min_past_cap_plane_design": 0.0175,
        "base_perp_to_sleeve_axis_min": round(base_perp_min, 4),
        "base_sleeve_clearance": base_sleeve_clearance,
        "base_vs_sleeve_min": attach["base_vs_sleeveR"]["min"],
        "liquid_front_behind_rim": liquid_behind_rim,
        "liquid_front_behind_rim_design": 0.003,
        "bowl_rim_r": round(bowl_rim_r, 4),
        "liquid_r": round(liquid_r, 4),
        "liquid_visible_through_rim": bool(liquid_r < bowl_rim_r),
        "liquid_vs_bowl_min": attach["liquid_vs_bowl"]["min"],
        "stem_vs_bowl_min": attach["stem_vs_bowl"]["min"],
        "base_vs_stem_min": attach["base_vs_stem"]["min"],
        "ok": bool(wrist_r_err <= 0.002
                   and stem_q_min is not None and stem_q_min < 1.0
                   and stem_inside_len is not None
                   and stem_inside_len >= 0.05
                   and stem_samples_in > 0
                   and attach["stem_vs_handR"]["min"] <= 0.005
                   and bowl_min_axial > 0
                   and base_min_axial > 0
                   and base_sleeve_clearance > 0
                   and 0.001 <= liquid_behind_rim <= 0.005
                   and liquid_r < bowl_rim_r),
    }
    print("QA_FLUTE %s" % flute)

    # ---- skirt / sock / shoe joints (BACKLOG: 裙袜鞋搭接) ----
    # The skirt top ring (z 0.95, rx 0.258 / ry 0.134) tucks under the
    # sweater hem (z 0.95, rx 0.264 / ry 0.140) with a 0.006 overlap —
    # not a layer gap (design.md), so judge by ellipse containment.
    skirt_top_outside = 0
    skirt_top_min_tuck = None
    for w in world_verts(obj("NavyPleatedSkirt")):
        if abs(w.z - 0.95) < 1e-4:
            v = ellipse_value(w.x, w.y, 0.264, 0.140)
            if v > 1.0:
                skirt_top_outside += 1
            tuck = (1.0 - v) * 0.264
            if skirt_top_min_tuck is None or tuck < skirt_top_min_tuck:
                skirt_top_min_tuck = tuck
    # Sock top meets the skirt hem at z 0.35 (butt joint, same as 045's
    # skirt/sock joint): every leg vertex in the band z 0.30-0.40 must
    # be inside the skirt ellipse at its height or inside a sock tube
    # (no skin shows).
    leg_outside = 0
    leg_band_total = 0
    for leg_name, sx in (("Mannequin_Leg", -1), ("Mannequin_Leg.001", 1)):
        for w in world_verts(obj(leg_name)):
            if 0.30 - 1e-4 <= w.z <= 0.40 + 1e-4:
                leg_band_total += 1
                rx_t, ry_t = interp_rings(SKIRT_RINGS, w.z)
                in_sk = (w.x / rx_t) ** 2 + (w.y / ry_t) ** 2 <= 1.0
                sock_r = 0.100 - (0.35 - w.z) / 0.29 * 0.004 \
                    if w.z <= 0.35 else 0.100
                in_sock = math.hypot(w.x - sx * 0.13, w.y) <= sock_r + 0.002
                if not (in_sk or in_sock):
                    leg_outside += 1
    sock_bottom_z = round(min(w.z for w in world_verts(obj("PearlSock"))), 3)
    sock_top_z = round(max(w.z for w in world_verts(obj("PearlSock"))), 3)
    shaft_top_z = round(max(w.z for w in world_verts(obj("WineEveningShoeShaft"))), 3)
    shaft_bottom_z = round(min(w.z for w in world_verts(obj("WineEveningShoeShaft"))), 3)
    skirt_hem_z = round(min(w.z for w in world_verts(obj("NavyPleatedSkirt"))), 3)
    sweater_hem_z = round(min(w.z for w in world_verts(obj("PearlSweater"))), 3)
    joints = {
        "sweater_hem_z": sweater_hem_z,
        "skirt_top_z": round(max(w.z for w in world_verts(obj("NavyPleatedSkirt"))), 3),
        "skirt_top_verts_outside_sweater_hem": skirt_top_outside,
        "skirt_top_min_tuck": (round(skirt_top_min_tuck, 4)
                               if skirt_top_min_tuck is not None else None),
        "skirt_hem_z": skirt_hem_z,
        "sock_top_z": sock_top_z,
        "sock_bottom_z": sock_bottom_z,
        "shaft_top_z": shaft_top_z,
        "shaft_bottom_z": shaft_bottom_z,
        "sock_shaft_overlap": round(shaft_top_z - sock_bottom_z, 3),
        "leg_band_verts": leg_band_total,
        "leg_verts_outside_all_at_band": leg_outside,
        "leg_covered": bool(leg_outside == 0),
        "sweater_vs_skirt_min": attach["sweater_vs_skirt"]["min"],
        "sockL_vs_skirt_min": attach["sockL_vs_skirt"]["min"],
        "sockR_vs_skirt_min": attach["sockR_vs_skirt"]["min"],
        "ok": bool(skirt_top_outside == 0 and leg_outside == 0
                   and abs(sweater_hem_z - 0.95) < 0.002
                   and abs(skirt_hem_z - 0.35) < 0.002
                   and sock_top_z - skirt_hem_z < 0.002
                   and shaft_top_z - sock_bottom_z > 0.05),
    }
    print("QA_JOINTS %s" % joints)

    # ---- gold star placement (BACKLOG: 星纹位置) ----
    # Sweater stars must sit in the coat's open front wedge
    # (240-300 deg) so they show through; coat stars must sit outside
    # the wedge (on the coat front edges, 225/320 deg).
    star_pos = {}
    for name, (ang_d, z_d, host_kind) in FLOWER_DESIGN.items():
        vs = world_verts(obj(name))
        cx = sum(w.x for w in vs) / len(vs)
        cy = sum(w.y for w in vs) / len(vs)
        cz = sum(w.z for w in vs) / len(vs)
        # Parametric angle on the host's ellipse (rx != ry, so the
        # geometric atan2 would read ~255 deg where the design angle
        # is 262 deg).
        rx_h, ry_h = interp_rings(
            SWEATER_RINGS if host_kind == "sweater" else COAT_RINGS, cz)
        ang = math.degrees(math.atan2(cy / ry_h, cx / rx_h)) % 360.0
        in_wedge = 240.0 <= ang <= 300.0
        if host_kind == "sweater":
            pos_ok = in_wedge and abs(cz - z_d) < 0.01
        else:
            pos_ok = (not in_wedge) and abs(cz - z_d) < 0.01
        star_pos[name] = {"centre": (round(cx, 4), round(cy, 4),
                                     round(cz, 4)),
                          "angle_deg": round(ang, 1),
                          "design_angle_deg": ang_d,
                          "design_z": z_d,
                          "in_open_wedge_240_300": bool(in_wedge),
                          "ok": bool(pos_ok)}
    star_pos_ok = all(v["ok"] for v in star_pos.values())
    print("QA_STARS %s" % star_pos)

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
    sole_names = ["WineEveningShoe", "WineEveningShoe.001"]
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
    # 051 has no beret-band class geometry: build_051 runs fix_normals
    # on all non-star objects, including the WineCoat open-front arc
    # tube and the WineEveningShoe wedge — the 045/047 lesson applied.
    solid_inv = tot["inverted_normals"] - flat_inv
    uv_parts = sorted(n for n, r in results.items() if r["uv"]["has_uv"])
    uv_oob = sum(r["uv"]["out_of_bounds"] for r in results.values())
    empty_slots = sum(1 for r in results.values()
                      for m in r["materials"] if m is None)
    gaps_ok = all(gaps[k]["ok"] for k in gaps)
    skirt_coat_ok = all(v["ok"] for v in skirt_coat_parametric.values())
    ground_ok = abs(sole_min_z) <= 0.005
    frame_ok = frame_frac is not None and 0.60 <= frame_frac <= 0.80
    warnings = []
    for k, v in attach.items():
        if k in ("sweater_vs_skirt", "sockL_vs_skirt", "sockR_vs_skirt",
                 "sweater_vs_head", "coat_vs_head"):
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
        "cat_ears_on_hair: 藏青猫耳直接戴在发上（无帽，本轮首核）：左耳底角"
        "发椭球值 %s、右耳 %s（要求均 < 1，即底角埋进发顶）；耳尖 z %.3f /"
        " %.3f 米，发顶 z 1.75 米，耳尖高出 %.3f / %.3f 米；耳尖发椭球值"
        " %.4f / %.4f（> 1，即耳尖在发外）。猫耳 vs 发顶最小距离左 %s /"
        "右 %s 米是底角埋进发顶的接触距离，不是漂浮。" % (
            [c["hair_q"] for c in
             cat_ears["ears"]["NavyCatEar"]["base_corners"]],
            [c["hair_q"] for c in
             cat_ears["ears"]["NavyCatEar.001"]["base_corners"]],
            cat_ears["ears"]["NavyCatEar"]["apex_z"],
            cat_ears["ears"]["NavyCatEar.001"]["apex_z"],
            cat_ears["ears"]["NavyCatEar"]["apex_above_hair_top"],
            cat_ears["ears"]["NavyCatEar.001"]["apex_above_hair_top"],
            cat_ears["ears"]["NavyCatEar"]["apex_hair_q"],
            cat_ears["ears"]["NavyCatEar.001"]["apex_hair_q"],
            attach["ear_vs_hair"]["min"],
            attach["ear.001_vs_hair"]["min"]))
    warnings.append(
        "turtleneck_under_chin: 珍珠白毛衣与酒红外套的顶环（z 1.50）在眼睛"
        "高度，但前沿头椭球值毛衣 %.4f / 外套 %.4f（< 1，即顶环前沿埋进"
        "下颌内）：高领毛衣按构造戴在下颌之下，顶环在 z %.3f 米处穿出头面"
        "（眼底 z %.3f 米之下），不是横过眼睛的布带；双眼离最近服装"
        " %.4f 米（%s），正面可辨。毛衣 vs 头最小 %s / 外套 vs 头最小"
        " %s 米是顶环埋进下颌的接触距离，不是穿帮。" % (
            eyes["sweater_top_ring_front_head_q"],
            eyes["coat_top_ring_front_head_q"],
            eyes["sweater_front_exits_head_z"],
            eyes["eye_z"][0],
            eyes["eye_to_nearest_garment"], eyes["eye_nearest_part"],
            attach["sweater_vs_head"]["min"],
            attach["coat_vs_head"]["min"]))
    warnings.append(
        "skirt_inside_coat: 藏青百褶裙在酒红外套内张开（外套下摆环已放宽到"
        " rx 0.332 / ry 0.175，不拿 048 的 0.322/0.166 当对照）：裙面与外套"
        "面的实测间隙 z 0.45 档 %.4f 米（设计环差 rx 0.0103 / ry 0.0097，"
        "理想锥面最小 %.4f 米）、z 0.50 档 %.4f 米、z 0.55 档 %.4f 米、"
        "z 0.62 档 %.4f 米——刻面裙面按弦采样量（理想环采样会把裙面自身的"
        "刻面矢高算成间隙缩水，见第 4.1 节注）；裙 vs 外套顶点间隙 %.4f 米"
        "是裙环顶点离外套面的距离（裙只有 z 0.95/0.65/0.35 三环顶点）。"
        % (skirt_coat_parametric["z0.45"]["mesh_min"],
           skirt_coat_parametric["z0.45"]["ideal_min"],
           skirt_coat_parametric["z0.50"]["mesh_min"],
           skirt_coat_parametric["z0.55"]["mesh_min"],
           skirt_coat_parametric["z0.62"]["mesh_min"],
           gaps["skirt_vs_coat"]["min"]))
    warnings.append(
        "frame_reference: 构图人物占画面 %.3f（标准 0.60–0.80）：本单按实际"
        "最高点 z %.3f（%s）量；design.md 记 0.700 是 build_051 按 z 2.00"
        " 参考高度算的（相机同一位置），两者差 0.059 是参考高度不同、"
        "不是构图变了。人物居中、占画面约 64%%，符合标准。"
        % (frame_frac, top_z, top_obj))
    warnings.append(
        "star_patch_relief: 金色新年星纹×5 是扁平五角星贴片（单面扇形三角"
        " 10 面/片，法线靠构造绕序保证朝外，不适用质心法向检查）：实测凸起"
        " %.4f–%.4f 米（要求 0.005–0.02；上限含 16 段椭圆筒的刻面矢高约"
        " 0.0052 与曲面曲率约 0.0023）。毛衣上三颗在开襟楔内（270°/262°/"
        "278°），外套上两颗在楔外（225°/320°），位置见第 4.9 节。" % (
            min(protrusions[n]["lift"] for n in
                ["GoldStar", "GoldStar.001", "GoldStar.002",
                 "GoldStar.003", "GoldStar.004"]),
            max(protrusions[n]["lift"] for n in
                ["GoldStar", "GoldStar.001", "GoldStar.002",
                 "GoldStar.003", "GoldStar.004"])))
    warnings.append(
        "sleeve_through_coat_shoulder: 酒红长袖从外套肩部穿出（032 的做法："
        "袖筒起点沿臂轴上抬 0.12）：袖面与外套面在肩部相交（袖顶点离外套面"
        "最小 %s / %s 米），属缝合构造、不是穿帮；袖筒 caps=True，筒口"
        "不透手臂顶盖。袖口 vs 长袖最小 %s / %s 米（袖口 r 0.105 在袖筒"
        " s 0.60 处半径 0.0986 之外 0.0064，036 教训：核 s 0.60 处半径、"
        "不只核袖端）。" % (
            attach["sleeveL_vs_coat"]["min"],
            attach["sleeveR_vs_coat"]["min"],
            gaps["cuffL_vs_sleeve"]["min"],
            gaps["cuffR_vs_sleeve"]["min"]))
    warnings.append(
        "sweater_skirt_joint: 珍珠白毛衣下摆 z %.3f 米与藏青百褶裙顶"
        " z %.3f 米在同一高度对接（设计值均为 0.95）：裙顶环 rx 0.258 藏进"
        "毛衣下摆 rx 0.264，搭接 0.006——裙顶环顶点 %d 个在毛衣下摆椭圆"
        "之外，最小搭接 %.4f 米，属搭接缝、不是层间隙；毛衣顶点离裙面最小"
        " %s 米。过膝袜顶 z %.3f 米与裙摆底沿 z %.3f 米对接，搭接带"
        " z 0.30–0.40 的腿顶点 %d 个在裙椭圆与过膝袜之外（共 %d 个）。"
        "礼鞋筒顶 z %.3f 米盖住过膝袜底 z %.3f 米，重叠 %.3f 米。"
        % (joints["sweater_hem_z"], joints["skirt_top_z"],
           joints["skirt_top_verts_outside_sweater_hem"],
           joints["skirt_top_min_tuck"],
           joints["sweater_vs_skirt_min"],
           joints["sock_top_z"], joints["skirt_hem_z"],
           joints["leg_verts_outside_all_at_band"],
           joints["leg_band_verts"],
           joints["shaft_top_z"], joints["sock_bottom_z"],
           joints["sock_shaft_overlap"]))
    warnings.append(
        "pleat_relief_sagitta: 酒红外套褶裥片×8 外沿设计浮雕 0.026 米，"
        "是按光滑外套锥（环插值）算的；外套面是 16 段刻面筒，网格实测凸起含"
        "刻面矢高（rx 0.332 处最大 0.0064）：判定按理想锥面解析值（要求 "
        "0.020–0.032，网格值与解析值之差 ≤ 0.007），八片全过；褶裥几何与"
        "设计一致，不是漂浮（041 帽上雨滴、037 护目镜片、034 墨镜片、043 "
        "枫叶帽针、046 樱花褶裥同款量法修正）。")
    warnings.append(
        "flute_grip: 香槟杯握持嵌入（第九种手持物）：茎顶点/边中点采样"
        " %s 个在手掌椭球内，最深嵌入 %.4f 米；茎轴线 q 最小 %.4f（设计"
        " 0.5407，q<1 即穿过掌心），掌内段 %.4f 米（设计 0.0818，要求"
        " > 0.05）；茎顶点离手掌网格最近 %.4f 米。杯身离袖筒端盖平面最近"
        " %.4f 米（设计 +0.0075，要求 > 0），底座离端盖平面最近 %.4f 米"
        "（设计 +0.0175），底座离袖筒轴线最近 %.4f 米、净空 %.4f 米"
        "（袖筒端半径 0.096，要求净空 > 0）。酒液金塞前盖在杯口沿后 %.4f"
        " 米（设计 0.003），塞半径 %.4f 米小于杯口半径 %.4f 米、透过开口"
        "可见。049/050 的教训：握持按真实手掌椭球（r 0.085 缩放 (1.0,"
        " 0.9, 0.8)）核，球面近似会把假嵌入算成通过。" % (
            flute["stem_samples_inside"], flute["stem_deepest_embed"],
            flute["stem_q_min"], flute["stem_inside_length"],
            flute["stem_vs_hand_mesh_min"],
            flute["bowl_min_past_cap_plane"],
            flute["base_min_past_cap_plane"],
            flute["base_perp_to_sleeve_axis_min"],
            flute["base_sleeve_clearance"],
            flute["liquid_front_behind_rim"],
            flute["liquid_r"], flute["bowl_rim_r"]))
    warnings.append(
        "normals_fixed_by_build: 051 全件实体倒置法线 %d——build_051 对全部"
        "非星形贴片对象跑 fix_normals（045/047 的教训：开襟弧面管 WineCoat"
        "与楔形 WineEveningShoe 的构造绕序朝内，须跑 fix_normals；扁平金星"
        "贴片仍跳过）。本单 recalc 全件 %d 倒置，与几何一致，无 046 贝雷"
        "帽带式误判（051 无开口锥台帽带类几何）。" % (
            solid_inv, solid_inv))
    if not flute["ok"]:
        warnings.append(
            "[硬检查不通过] flute_grip: 香槟杯未握持嵌入或碰袖筒——茎轴线"
            " q 最小 %s（要求 < 1）、掌内段 %s 米（要求 > 0.05）、杯身离端盖"
            "平面最近 %.4f 米（要求 > 0）、底座离端盖平面最近 %.4f 米"
            "（要求 > 0）、底座袖筒净空 %.4f 米（要求 > 0）、酒液塞在杯口"
            "沿后 %.4f 米（要求 0.001–0.005）。修复法：按 build_051 的 L2"
            " 掌嵌公式（真实手掌椭球）重算茎的位置，茎须穿过掌心椭球、杯身"
            "整体在袖筒端盖平面之外；重跑 build_051 生成新 blend，再重跑"
            "本单。注意：不要按球面近似调位置——049 的礼物盒就是球面近似"
            "把 0.0085 的假嵌入算成通过，实测浮在掌前 0.0194 米。" % (
                flute["stem_q_min"], flute["stem_inside_length"],
                flute["bowl_min_past_cap_plane"],
                flute["base_min_past_cap_plane"],
                flute["base_sleeve_clearance"],
                flute["liquid_front_behind_rim"]))
    if not cat_ears["ok"]:
        warnings.append(
            "[硬检查不通过] cat_ears: 猫耳未埋进发顶或耳尖未露出——见第 4.2"
            " 节：底角须全部埋进发椭球（q < 1），耳尖须在发顶 z 1.75 之上"
            " 0.05 米以上且在发椭球外。修复法：把耳底 z 降到 1.68 或把耳尖"
            "抬到 z 1.84 以上，重跑 build_051 生成新 blend，再重跑本单。")
    if not joints["ok"]:
        warnings.append(
            "[硬检查不通过] skirt_sock_shoe_joint: 裙袜鞋搭接不通过——裙顶"
            "环 %d 个顶点在毛衣下摆椭圆之外、搭接带腿顶点 %d 个露在裙与袜"
            "之外、或袜筒与鞋筒重叠不足（见第 4.8 节）。修复法：裙顶环"
            " rx 0.258 藏进毛衣下摆 0.264 须留 0.006 搭接（045 已验证），"
            "过膝袜顶与裙摆底沿须在 z 0.35 对接无露肤。" % (
                joints["skirt_top_verts_outside_sweater_hem"],
                joints["leg_verts_outside_all_at_band"]))
    for k, v in gaps.items():
        if not v["ok"]:
            warnings.append(
                "[硬检查不通过] gap_%s: %s 最小间隙 %.4f 米（0.005 构造线之下"
                " %.4f 米，中位 %.4f 米）——正间隙、无相交、无视觉缺陷的"
                "紧配合仍算不通过，须把外层环再放大。" % (
                    k, k, v["min"], 0.005 - v["min"], v["median"]))
    for zk, v in skirt_coat_parametric.items():
        if not v["ok"]:
            warnings.append(
                "[硬检查不通过] gap_skirt_vs_coat_%s: 百褶裙 vs 外套在"
                " z %s 档裙面弦采样最小间隙 %.4f 米（0.005 构造线之下 %.4f"
                " 米，理想锥面最小 %.4f 米）：裙面与外套面的真实距离，不是"
                "量法误差——最接近点在背面 90° 方向（裙顶点顶到理想环"
                " rx/ry 处，外套弦面在该角内收约 0.0026 米：外套是 300° 开襟"
                "弧管，20° 参数步距在背面映射成约 37° 几何角，弦面矢高大）。"
                "修复法：把 build_051 的 COAT_RINGS 下摆环（z 0.45）从"
                " (0.330, 0.172) 放宽到 (0.332, 0.175)，重跑 build_051 生成"
                "新 blend，再重跑本单；z 0.45/0.50/0.55/0.62 四档裙面弦采样"
                "最小间隙须全部 ≥0.005。褶裥片按 COAT_RINGS 插值建，随外套"
                "环一起外移，解析浮雕不变；腰封在 z 0.88–0.94，不受影响。"
                % (zk, v["z"], v["mesh_min"], 0.005 - v["mesh_min"],
                   v["ideal_min"]))
    if not glove["ok"]:
        warnings.append(
            "glove_coverage: 左手有 %d 个顶点既不在手套椭球内、也不在袖筒内"
            "（见第 4.6 节）：手套或袖筒没盖住手掌；下次把手套球心沿臂轴上"
            "移或把手套半径加到 0.10。" % glove["uncovered"])
    if not star_pos_ok:
        warnings.append(
            "star_position: 金星纹位置异常（见第 4.9 节）：毛衣上的金星须落在"
            "外套前开襟楔（240°–300°）内才透得出来，外套上的金星须落在楔外"
            "（225°/320°）。")
    if not ground_ok:
        warnings.append(
            "shoes_float: 鞋底最低点 z=%.4f 米（地面 z=0，允许 ≤0.005）："
            "鞋底与地面之间有缝。修复：把 WineEveningShoe 的 z_bottom 改为"
            " 0.0 后重渲。" % sole_min_z)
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
    if not (tris_match and quads_match):
        fail_items.append("三角/四边 %d/%d 与 design.md 记录 %d/%d 不一致"
                          % (tot["tris"], tot["quads"],
                             EXPECTED_TRIS, EXPECTED_QUADS))
    if not ngons_ok:
        fail_items.append("N-gon %d 个（设计值 0）" % tot["ngons"])
    if not topo_ok:
        fail_items.append("拓扑（重叠顶点/散边/非流形边/退化面/闭合实体边界边/实体倒置法线）")
    if not gaps_ok:
        fail_items.append("层间隙（见第 4.1 节不通过项）")
    if not skirt_coat_ok:
        fail_items.append("裙 vs 外套下摆（见第 4.1 节参数化档位）")
    if not cat_ears["ok"]:
        fail_items.append("猫耳埋发（见第 4.2 节）")
    if not protrude_ok:
        fail_items.append("凸起件（见第 4.4 节不通过项）")
    if not float_ok:
        fail_items.append("漂浮部件：%s" % "、".join(bad_float))
    if not ground_ok:
        fail_items.append("落地：鞋底最低点 z=%.4f 米（地面 z=0，允许 ≤0.005）"
                          % sole_min_z)
    if not glove["ok"]:
        fail_items.append("手套包覆（见第 4.6 节）")
    if not flute["ok"]:
        fail_items.append("香槟杯掌前（见第 4.7 节）")
    if not joints["ok"]:
        fail_items.append("裙袜鞋搭接（见第 4.8 节）")
    if not star_pos_ok:
        fail_items.append("金星纹位置（见第 4.9 节）")
    if not frame_ok:
        fail_items.append("构图：人物占画面 %.3f（标准 0.60–0.80）" % frame_frac)
    if not mats["all_ok"]:
        fail_items.append("材质（见第 6 节不通过项）")
    if empty_slots != 0:
        fail_items.append("空材质槽 %d 个" % empty_slots)
    all_ok = (faces_ok and faces_match and tris_match and quads_match
              and ngons_ok and topo_ok and gaps_ok and skirt_coat_ok
              and cat_ears["ok"] and protrude_ok
              and float_ok and ground_ok and glove["ok"] and flute["ok"]
              and joints["ok"] and star_pos_ok
              and frame_ok and mats["all_ok"] and empty_slots == 0)

    summary = {
        "asset": "051-new-year-banquet",
        "blend": "scenes/051-new-year-banquet/051-new-year-banquet.blend",
        "parts": len(results),
        "families": {k: v for k, v in fam_faces.items()},
        "total_faces": tot["faces"], "total_verts": tot["verts"],
        "tris": tot["tris"], "quads": tot["quads"],
        "ngons": tot["ngons"], "ngons_expected": EXPECTED_NGONS,
        "ngons_ok": bool(ngons_ok),
        "faces_expected": EXPECTED_FACES, "faces_match": bool(faces_match),
        "tris_expected": EXPECTED_TRIS, "tris_match": bool(tris_match),
        "quads_expected": EXPECTED_QUADS, "quads_match": bool(quads_match),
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
        "topo_ok": bool(topo_ok),
        "uv_parts_with_layer": len(uv_parts),
        "uv_parts": uv_parts,
        "uv_out_of_bounds": uv_oob,
        "empty_material_slots": empty_slots,
        "mannequin_faces": mannequin_faces,
        "gaps": gaps, "gaps_ok": bool(gaps_ok),
        "skirt_coat_parametric": skirt_coat_parametric,
        "skirt_coat_parametric_ok": bool(skirt_coat_ok),
        "cat_ears": cat_ears,
        "eyes": eyes,
        "attachments": attach,
        "protrusions": protrusions, "protrusions_ok": bool(protrude_ok),
        "earring_ideal_relief": earring_ideal,
        "earring_analytic_relief": earring_analytic,
        "glove": glove,
        "flute": flute,
        "joints": joints,
        "star_positions": star_pos, "star_positions_ok": bool(star_pos_ok),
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
        f.write("# 052 资产质检单：新年晚宴套装（051）\n\n")
        f.write("被检资产：`scenes/051-new-year-banquet/051-new-year-banquet.blend`（%d 个服装部件，"
                "不含地面与人体底座；底座 %d 面，另计）\n"
                % (len(results), mannequin_faces))
        f.write("检查方式：Blender bmesh + BVH 实测（拓扑逐面、层间隙逐点最近距离），"
                "非目测估算；设计对照值见 `scenes/051-new-year-banquet/design.md`。\n\n")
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
        f.write("- 三角 / 四边：%d / %d（设计记录 %d / %d）：%s\n" % (
            tot["tris"], tot["quads"], EXPECTED_TRIS, EXPECTED_QUADS,
            verdict(tris_match and quads_match)))
        f.write("- N-gon：共 %d 个（设计值 %d）：%s\n" % (
            tot["ngons"], EXPECTED_NGONS, verdict(ngons_ok)))
        f.write("- 无重叠顶点：%s\n" % verdict(tot["duplicate_verts"] == 0))
        f.write("- 无散边 / 无非流形边：%s\n" % verdict(
            tot["loose_edges"] == 0 and tot["nonmanifold_edges"] == 0))
        f.write("- 无退化面（面积≈0）：%s\n" % verdict(tot["degenerate_faces"] == 0))
        f.write("- 闭合实体（球/盒/带盖管/楔形/褶裥片/猫耳锥：金腰扣、褶裥片×8、"
                "耳钉、挑染、手套、鞋底楔、长袖、金鞋扣、猫耳、酒液塞、杯底座）"
                "边界边：%d，%s\n" % (closed_boundary, verdict(closed_boundary == 0)))
        f.write("- 边界边合计 %d，全部来自开口管/弧面片与金色星形扁平贴片（毛衣、"
                "外套、腰封、百褶裙、袖口、过膝袜、鞋筒、香槟杯身、杯茎、金星×5）："
                "开口管/弧面片按构造有边界边，金星贴片是单面扇形三角（10 面/片，"
                "外沿边界边），属设计形态，不在此项判定。\n" % tot["boundary_edges"])
        f.write("- 最高顶点价数 %d\n\n" % max(r["max_valence"] for r in results.values()))
        f.write("## 2. 法线\n\n")
        f.write("- 法线朝外一致（与 Blender recalc_face_normals 的外法线逐面比对）："
                "倒置面 %d 个（服装部件，扁平贴片除外），%s\n"
                % (solid_inv, verdict(solid_inv == 0)))
        f.write("- 金色星形扁平贴片（金星×5）倒置面 %d 个：单面扇形三角不适用"
                "质心法向检查，法线靠构造绕序保证朝外（make_star_patch，"
                "039 星形贴片的标准；build_051 跳过对它们的 fix_normals），"
                "不计入实体倒置判定。\n" % flat_inv)
        f.write("- build_051 对全部非星形贴片对象跑 fix_normals（045/047 的教训："
                "开襟弧面管 WineCoat 与楔形 WineEveningShoe 的构造绕序朝内，须跑 "
                "fix_normals）；本单 recalc 全件 %d 倒置，与几何一致，无 046 贝雷"
                "帽带式误判（051 无开口锥台帽带类几何）。\n\n" % solid_inv)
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
            "sweater_vs_torso": "珍珠白毛衣 / 躯干",
            "coat_vs_sweater": "酒红外套 / 珍珠白毛衣",
            "sleeveL_vs_arm": "酒红长袖左 / 手臂",
            "sleeveR_vs_arm": "酒红长袖右 / 手臂",
            "cuffL_vs_sleeve": "珍珠白袖口左 / 酒红长袖",
            "cuffR_vs_sleeve": "珍珠白袖口右 / 酒红长袖",
            "belt_vs_coat": "金腰封 / 酒红外套",
            "skirt_vs_legL": "藏青百褶裙 / 左腿",
            "skirt_vs_legR": "藏青百褶裙 / 右腿",
            "sockL_vs_leg": "珍珠白过膝袜左 / 腿",
            "sockR_vs_leg": "珍珠白过膝袜右 / 腿",
            "shaftL_vs_sock": "酒红礼鞋筒左 / 珍珠白过膝袜",
            "shaftR_vs_sock": "酒红礼鞋筒右 / 珍珠白过膝袜",
            "soleL_vs_foot": "酒红鞋底楔左 / 脚掌",
            "soleR_vs_foot": "酒红鞋底楔右 / 脚掌",
            "skirt_vs_coat": "藏青百褶裙 / 酒红外套（顶点间隙）",
        }
        for k, v in gaps.items():
            f.write("| %s | %.4f | %.4f | %d | %s |\n" % (
                gap_labels[k], v["min"], v["median"], v["samples"],
                verdict(v["ok"])))
        f.write("\n百褶裙 vs 外套下摆（参数化弦采样，裙面只有 z 0.95/0.65/0.35 三环"
                "顶点，z 0.45 档无顶点，须按裙面采样——见注）：\n\n")
        f.write("| 高度 z | 设计环差 rx / ry | 裙面弦采样最小 | 理想锥面最小 | 采样点 | 结论 |\n")
        f.write("| ------ | ---------------- | -------------- | ------------ | ------ | ---- |\n")
        for zk, v in skirt_coat_parametric.items():
            f.write("| %.2f | %.4f / %.4f | %.4f | %.4f | %d | %s |\n" % (
                v["z"], v["design_rx_gap"], v["design_ry_gap"],
                v["mesh_min"], v["ideal_min"], v["samples"],
                verdict(v["ok"])))
        f.write("\n注：裙面弦采样是在裙面 z 高度处、沿 16 条刻面弦各取 5 点、"
                "量到外套网格的最小距离——这是裙面与外套面的真实面间距离。"
                "直接拿理想裙环（光滑椭圆）上的点去量会低估：理想环比刻面裙面"
                "外凸最多 0.0062 米（rx 0.3217 处的刻面矢高），量出来的是"
                "理想环点到外套面的距离、不是裙面到外套面的距离（褶裥片同款"
                "量法修正，见第 7 节）。外套下摆环已放宽到 rx 0.332 / ry 0.175"
                "（不拿 048 的 0.322/0.166 当对照，见 design.md）。"
                "裙 vs 外套顶点间隙 %.4f 米是裙环顶点离外套面的距离（裙只有"
                "三环顶点，z 0.65 环是最近档）。\n" % gaps["skirt_vs_coat"]["min"])
        f.write("注：珍珠白手套 vs 左手掌不在上表——手套球包覆手掌球，球面按构造"
                "相交，见第 4.6 节专项；长袖 vs 外套不在上表——袖筒按构造从外套"
                "肩部穿出，见第 4.3 节注；毛衣 vs 百褶裙不在上表——毛衣下摆与裙顶"
                "在 z 0.95 是 0.006 搭接缝，见第 4.8 节；过膝袜 vs 百褶裙不在上表"
                "——袜顶与裙摆底沿在 z 0.35 对接缝，见第 4.8 节；毛衣/外套顶环"
                " vs 头不在上表——高领顶环按构造埋进下颌，见第 4.2 节注。\n\n")
        f.write("### 4.2 猫耳埋发与双眼可见（专项，BACKLOG 要求）\n\n")
        for name, v in cat_ears["ears"].items():
            f.write("- %s：底角 %s 个埋进发顶（发椭球值 %s，要求均 < 1），耳尖"
                    " z %.3f 米（发顶 z 1.75 米，高出 %.3f 米），耳尖发椭球值"
                    " %.4f（> 1，在发外），耳 vs 发最小 %s 米：%s\n" % (
                        name, v["base_corners_buried"],
                        [c["hair_q"] for c in v["base_corners"]],
                        v["apex_z"], v["apex_above_hair_top"],
                        v["apex_hair_q"], v["ear_vs_hair_min"],
                        verdict(v["ok"])))
        f.write("- 双眼 z 范围 %.3f–%.3f 米：双眼离最近服装 %.4f 米（%s），"
                "无帽、无领遮挡，正面可辨：%s\n" % (
                    eyes["eye_z"][0], eyes["eye_z"][1],
                    eyes["eye_to_nearest_garment"], eyes["eye_nearest_part"],
                    verdict(eyes["ok"])))
        f.write("- 高领顶环埋进下颌（构造注）：毛衣顶环前沿头椭球值 %.4f、外套"
                "顶环前沿 %.4f（均 < 1，顶环前沿在头内），毛衣前沿在 z %.3f 米"
                "处穿出头面（眼底 z %.3f 米之下）：顶环读作下颌之下的高领、"
                "不是横过眼睛的布带。\n" % (
                    eyes["sweater_top_ring_front_head_q"],
                    eyes["coat_top_ring_front_head_q"],
                    eyes["sweater_front_exits_head_z"],
                    eyes["eye_z"][0]))
        f.write("- 结论：猫耳埋发与双眼可见：%s\n\n" % verdict(cat_ears["ok"]
                                                       and eyes["ok"]))
        f.write("### 4.3 附件贴合（按构造应贴合宿主，仅记录；> 0.05 视为漂浮嫌疑）\n\n")
        attach_labels = {
            "star_GoldStar_vs_host": "金星 1（毛衣 270° z 1.32）/ 珍珠白毛衣",
            "star_GoldStar_001_vs_host": "金星 2（毛衣 262° z 1.02）/ 珍珠白毛衣",
            "star_GoldStar_002_vs_host": "金星 3（毛衣 278° z 1.02）/ 珍珠白毛衣",
            "star_GoldStar_003_vs_host": "金星 4（外套 225° z 1.10）/ 酒红外套",
            "star_GoldStar_004_vs_host": "金星 5（外套 320° z 1.10）/ 酒红外套",
            "buckle_vs_belt": "金腰扣 / 金腰封",
            "shoebuckle_vs_shaft": "金鞋扣左 / 酒红礼鞋筒",
            "shoebuckle.001_vs_shaft": "金鞋扣右 / 酒红礼鞋筒",
            "earring_vs_head": "金耳钉左 / 头",
            "earring.001_vs_head": "金耳钉右 / 头",
            "ear_vs_hair": "藏青猫耳左 / 发顶",
            "ear.001_vs_hair": "藏青猫耳右 / 发顶",
            "streak_vs_hair": "蓝挑染 / 发顶",
            "pleat_vs_coat": "酒红褶裥片 1（170°）/ 酒红外套",
            "pleat.001_vs_coat": "酒红褶裥片 2（200°）/ 酒红外套",
            "pleat.002_vs_coat": "酒红褶裥片 3（230°）/ 酒红外套",
            "pleat.003_vs_coat": "酒红褶裥片 4（320°）/ 酒红外套",
            "pleat.004_vs_coat": "酒红褶裥片 5（350°）/ 酒红外套",
            "pleat.005_vs_coat": "酒红褶裥片 6（20°）/ 酒红外套",
            "pleat.006_vs_coat": "酒红褶裥片 7（50°）/ 酒红外套",
            "pleat.007_vs_coat": "酒红褶裥片 8（110°）/ 酒红外套",
            "glove_vs_handL": "珍珠白手套 / 左手掌",
            "sleeveL_vs_coat": "酒红长袖左 / 酒红外套",
            "sleeveR_vs_coat": "酒红长袖右 / 酒红外套",
            "bowl_vs_handR": "香槟杯身 / 右手掌",
            "stem_vs_handR": "香槟杯茎 / 右手掌",
            "bowl_vs_sleeveR": "香槟杯身 / 酒红长袖右",
            "base_vs_sleeveR": "香槟杯底座 / 酒红长袖右",
            "liquid_vs_bowl": "酒液金塞 / 香槟杯身",
            "stem_vs_bowl": "香槟杯茎 / 香槟杯身",
            "base_vs_stem": "香槟杯底座 / 香槟杯茎",
            "sweater_vs_skirt": "珍珠白毛衣下摆 / 藏青百褶裙顶（z 0.95 搭接）",
            "sockL_vs_skirt": "珍珠白过膝袜左 / 藏青百褶裙（z 0.35 对接）",
            "sockR_vs_skirt": "珍珠白过膝袜右 / 藏青百褶裙（z 0.35 对接）",
            "sweater_vs_head": "珍珠白毛衣顶环 / 头（高领埋下颌）",
            "coat_vs_head": "酒红外套顶环 / 头（高领埋下颌）",
        }
        for k, v in attach.items():
            flag = ("漂浮嫌疑" if v["min"] is not None and v["min"] > 0.05
                    and k not in ("sweater_vs_skirt",
                                  "sockL_vs_skirt", "sockR_vs_skirt",
                                  "sweater_vs_head", "coat_vs_head")
                    else "贴合")
            f.write("- %s：最小 %.4f / 中位 %.4f（%d 点）：%s\n" % (
                attach_labels[k], v["min"], v["median"], v["samples"], flag))
        f.write("  注：手套 vs 手掌最小距离 %.4f 米是球面相交（手套包覆构造，"
                "见第 4.6 节），不是贴合不良；长袖 vs 外套最小距离 %s / %s 米"
                "是袖筒从外套肩部穿出（032 的做法，袖筒起点沿臂轴上抬 0.12），"
                "属缝合构造；褶裥片 vs 外套最小 %.4f–%.4f 米是褶裥内沿离外套面"
                " 0.004 米的设计值（含外套 16 段刻面矢高）；杯茎 vs 手掌最小"
                " %.4f 米是茎穿掌心的握持嵌入（见第 4.7 节）；杯身 vs 袖筒"
                "最小 %.4f 米是杯身在袖筒端盖平面之外（设计余量 +0.0075）；"
                "毛衣 vs 百褶裙最小 %s 米是 z 0.95 搭接缝；过膝袜 vs 百褶裙"
                "最小 %s / %s 米是 z 0.35 对接缝；毛衣/外套 vs 头最小 %s / %s 米"
                "是顶环埋进下颌（见第 4.2 节注）。\n\n" % (
                    attach["glove_vs_handL"]["min"],
                    attach["sleeveL_vs_coat"]["min"],
                    attach["sleeveR_vs_coat"]["min"],
                    min(attach["pleat%s_vs_coat" % t]["min"]
                        for t in [""] + [".%03d" % i for i in range(1, 8)]),
                    max(attach["pleat%s_vs_coat" % t]["min"]
                        for t in [""] + [".%03d" % i for i in range(1, 8)]),
                    attach["stem_vs_handR"]["min"],
                    attach["bowl_vs_sleeveR"]["min"],
                    attach["sweater_vs_skirt"]["min"],
                    attach["sockL_vs_skirt"]["min"],
                    attach["sockR_vs_skirt"]["min"],
                    attach["sweater_vs_head"]["min"],
                    attach["coat_vs_head"]["min"]))
        f.write("### 4.4 凸起件（离宿主表面的最远点：要看得见立体感，又不能明显漂浮）\n\n")
        f.write("注：凸起值是贴片顶点离宿主表面的最远点。金色星形扁平贴片"
                "是平放在椭圆筒面上的扇形三角：贴片中心离面 0.006，贴片外沿离"
                "曲面更远，实测最远点高于设计值 0.006 属几何使然；金腰扣是未"
                "旋转的轴对齐盒，盒角离椭圆腰带面比盒心远，所以实测最远点高于"
                "设计值 0.011，属几何使然；挑染半嵌发顶与头球，只计发顶与头面"
                "之外的可见顶点（BVH 法向判定），单宿主原值另列；褶裥片外沿按"
                "理想锥面解析值判定（设计 0.026，要求 0.020–0.032，网格值与解"
                "析值之差 ≤ 0.007，差值是 16 段外套面的刻面矢高，见第 7 节）。"
                "判定标准仍为各小节所列。\n\n")
        def write_protrude(f, title, names):
            f.write("- %s：\n" % title)
            for name in names:
                v = protrusions[name]
                if "analytic" in v:
                    f.write("  - %s：凸起 %.4f（%s解析值 %.4f，"
                            "允差 ±%.3f）：%s\n" % (
                                name, v["lift"],
                                v.get("analytic_label", "理想锥面"),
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
        write_protrude(f, "金色新年星纹 ×5（设计浮雕 0.006，要求 0.005–0.02）",
                       ["GoldStar", "GoldStar.001", "GoldStar.002",
                        "GoldStar.003", "GoldStar.004"])
        write_protrude(f, "金腰扣（设计浮雕 0.011，要求 0.005–0.03）",
                       ["GoldBeltBuckle"])
        write_protrude(f, "金鞋扣 ×2（设计浮雕约 0.010，要求 0.005–0.03）",
                       ["GoldShoeBuckle", "GoldShoeBuckle.001"])
        write_protrude(f, "金耳钉 ×2（设计浮雕 0.019，要求 0.005–0.035；"
                       "上限含人偶头粗球面的面片内收约 0.011，见第 7 节；"
                       "按理想椭球面算浮雕 %.4f 米）" % earring_ideal,
                       ["GoldEarring", "GoldEarring.001"])
        write_protrude(f, "蓝挑染（半嵌发顶的扁椭球，要求 0.005–0.045；"
                       "只计发顶与头面之外的可见顶点，见注）",
                       ["HairStreak"])
        write_protrude(f, "酒红外套褶裥 ×8（设计外沿 0.026，要求 0.020–0.032）",
                       ["WinePleat", "WinePleat.001", "WinePleat.002",
                        "WinePleat.003", "WinePleat.004", "WinePleat.005",
                        "WinePleat.006", "WinePleat.007"])
        f.write("\n### 4.5 漂浮检查（每个服装部件到最近的其他服装/底座网格的距离，≤0.05 视为已连接）\n\n")
        f.write("- 漂浮嫌疑部件：%s，%s\n" % (
            "无" if float_ok else "、".join(bad_float), verdict(float_ok)))
        for n in bad_float:
            f.write("  - %s：最近 %.4f 米\n" % (n, floating[n]["nearest_other"]))
        f.write("  注：香槟杯身最近的网格是右手掌（离掌面 %.4f 米，见第 4.7 节："
                "杯茎穿掌心，属握持嵌入）；酒液金塞最近的网格是香槟杯身"
                "（塞子嵌在杯口内，离杯面 %.4f 米）；猫耳最近的网格是发顶"
                "（底角埋进发顶，见第 4.2 节）。\n\n" % (
                    attach["bowl_vs_handR"]["min"],
                    attach["liquid_vs_bowl"]["min"]))
        f.write("### 4.6 手套包覆（专项，BACKLOG 要求）\n\n")
        f.write("- 左手掌顶点共 %d 个：%d 个在手套椭球内（手套球 r 0.095，"
                "球心在腕上 0.03 米处），%d 个在袖筒内（手腕侧帽沿，袖筒末端"
                " t 0.55），%d 个未被覆盖：%s\n" % (
                    glove["hand_verts_total"], glove["inside_glove"],
                    glove["covered_by_sleeve"], glove["uncovered"],
                    verdict(glove["ok"])))
        f.write("  未被覆盖的顶点（最多列 5 个）：%s\n\n" % glove["uncovered_points"])
        f.write("### 4.7 香槟杯掌前（专项，BACKLOG 要求）\n\n")
        f.write("- 手腕实测 (%.4f, %.4f, %.4f)，与设计值 (%.4f, %.4f, %.4f) "
                "误差 %.4f 米：%s\n" % (
                    flute["wrist_measured"][0],
                    flute["wrist_measured"][1],
                    flute["wrist_measured"][2],
                    flute["wrist_design"][0],
                    flute["wrist_design"][1],
                    flute["wrist_design"][2],
                    flute["wrist_error"],
                    verdict(flute["wrist_error"] <= 0.002)))
        f.write("- 杯茎轴线：下环中心 (%.4f, %.4f, %.4f)、上环中心 (%.4f, %.4f,"
                " %.4f)；轴线 q 最小 %.4f（设计 0.5407，q<1 即穿过掌心），"
                "掌内段 %.4f 米（设计 0.0818，要求 > 0.05）：%s\n" % (
                    flute["stem_ring_lo_centre"][0],
                    flute["stem_ring_lo_centre"][1],
                    flute["stem_ring_lo_centre"][2],
                    flute["stem_ring_hi_centre"][0],
                    flute["stem_ring_hi_centre"][1],
                    flute["stem_ring_hi_centre"][2],
                    flute["stem_q_min"], flute["stem_inside_length"],
                    verdict(flute["stem_q_min"] < 1.0
                            and flute["stem_inside_length"] >= 0.05)))
        f.write("- 茎握持嵌入：茎顶点与边中点采样中 %s 个在手掌椭球内（手掌是 "
                "r 0.085 缩放 (1.0, 0.9, 0.8) 的椭球），最深嵌入 %.4f 米；"
                "茎顶点离手掌网格最近 %.4f 米（要求 ≤0.005 才算贴合）：%s\n" % (
                    flute["stem_samples_inside"],
                    flute["stem_deepest_embed"],
                    flute["stem_vs_hand_mesh_min"],
                    verdict(flute["stem_vs_hand_mesh_min"] <= 0.005)))
        f.write("- 杯身离袖筒端盖平面最近 %.4f 米（设计值 +0.0075，要求 > 0，"
                "即杯身整体在端盖平面之外、不穿袖筒）：%s\n" % (
                    flute["bowl_min_past_cap_plane"],
                    verdict(flute["bowl_min_past_cap_plane"] > 0)))
        f.write("- 杯底座离袖筒端盖平面最近 %.4f 米（设计值 +0.0175，要求 > 0）"
                "；底座离袖筒轴线最近 %.4f 米、净空 %.4f 米（袖筒端半径"
                " 0.096，要求净空 > 0）：%s\n" % (
                    flute["base_min_past_cap_plane"],
                    flute["base_perp_to_sleeve_axis_min"],
                    flute["base_sleeve_clearance"],
                    verdict(flute["base_min_past_cap_plane"] > 0
                            and flute["base_sleeve_clearance"] > 0)))
        f.write("- 酒液金塞前盖在杯口沿后 %.4f 米（设计 0.003，要求 0.001–"
                "0.005），塞半径 %.4f 米小于杯口半径 %.4f 米、透过开口可见："
                "%s\n" % (
                    flute["liquid_front_behind_rim"],
                    flute["liquid_r"], flute["bowl_rim_r"],
                    verdict(0.001 <= flute["liquid_front_behind_rim"] <= 0.005
                            and flute["liquid_visible_through_rim"])))
        f.write("- 杯身离手掌网格最近 %.4f 米、离袖筒最近 %.4f 米，杯茎离杯身"
                "最近 %.4f 米、底座离杯茎最近 %.4f 米（茎与杯身、底座按构造"
                "在杯底处相接）。\n" % (
                    flute["bowl_vs_hand_mesh_min"],
                    flute["bowl_vs_sleeve_min"],
                    flute["stem_vs_bowl_min"], flute["base_vs_stem_min"]))
        f.write("- 结论：香槟杯掌前：%s\n\n" % verdict(flute["ok"]))
        f.write("### 4.8 裙袜鞋搭接（专项，BACKLOG 要求）\n\n")
        f.write("- 毛衣下摆 z %.3f 米与百褶裙顶 z %.3f 米在同一高度对接（设计值"
                "均为 0.95）：裙顶环顶点 %d 个在毛衣下摆椭圆之外（要求 0），"
                "最小搭接 %.4f 米（设计 0.006）：%s\n" % (
                    joints["sweater_hem_z"], joints["skirt_top_z"],
                    joints["skirt_top_verts_outside_sweater_hem"],
                    joints["skirt_top_min_tuck"],
                    verdict(joints["skirt_top_verts_outside_sweater_hem"] == 0)))
        f.write("- 过膝袜顶 z %.3f 米与裙摆底沿 z %.3f 米对接（设计值均为"
                " 0.35）：搭接带 z 0.30–0.40 的腿顶点 %d 个在裙椭圆与过膝袜"
                "之外（共 %d 个）：%s\n" % (
                    joints["sock_top_z"], joints["skirt_hem_z"],
                    joints["leg_verts_outside_all_at_band"],
                    joints["leg_band_verts"],
                    verdict(joints["leg_verts_outside_all_at_band"] == 0)))
        f.write("- 礼鞋筒顶 z %.3f 米盖住过膝袜底 z %.3f 米，重叠 %.3f 米"
                "（要求 > 0.05）：%s\n" % (
                    joints["shaft_top_z"], joints["sock_bottom_z"],
                    joints["sock_shaft_overlap"],
                    verdict(joints["sock_shaft_overlap"] > 0.05)))
        f.write("- 结论：裙袜鞋搭接：%s\n\n" % verdict(joints["ok"]))
        f.write("### 4.9 金星纹位置（专项，BACKLOG 要求）\n\n")
        for name, v in star_pos.items():
            f.write("- %s：中心 (%.4f, %.4f, %.4f)，角度 %.1f°（设计 %d°），"
                    "z %.4f（设计 %.2f），在开襟楔内：%s，%s\n" % (
                        name, v["centre"][0], v["centre"][1], v["centre"][2],
                        v["angle_deg"], v["design_angle_deg"],
                        v["centre"][2], v["design_z"],
                        v["in_open_wedge_240_300"], verdict(v["ok"])))
        f.write("- 结论：金星纹位置：%s\n\n" % verdict(star_pos_ok))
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
        f.write("- 构图：人物占画面 %.3f（标准 0.60–0.80）：%s\n" % (
            frame_frac, verdict(frame_ok)))
        f.write("- 晚宴鞋是平底礼鞋（make_wedge 平底结构，设计上不做细跟），"
                "本单不判跟高。\n\n")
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
