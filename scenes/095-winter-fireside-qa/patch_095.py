#!/usr/bin/env python3
"""Structural patch: adapt the mechanically-renamed 095-qa.py from the
092 ice-crystal/lantern geometry to the 094 flame/fork geometry.

Run: python3 patch_095.py   (idempotent-ish: each replacement asserts
exactly one occurrence, so a second run fails loudly instead of
double-applying)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "095-qa.py")


def rep(text, old, new, count=1):
    n = text.count(old)
    if n != count:
        print("FAIL: expected %d occurrence(s) of %r, found %d"
              % (count, old[:70], n))
        sys.exit(1)
    return text.replace(old, new)


def block(text, start, end, new):
    """Replace the span from the line containing `start` (inclusive)
    up to but not including the line containing `end`."""
    i = text.index(start)
    j = text.index(end, i)
    return text[:i] + new + text[j:]


with open(PATH, encoding="utf-8") as f:
    t = f.read()

# ---------------------------------------------------------------- docstring
t = rep(t,
        "（面数 1039、三角 304 / 四边 735、N-gon 0、层间隙 >=0.005、金火焰纹中心金球\n"
        "前沿浮雕 0.019 / 金条前沿浮雕 0.010、褶裥外沿 0.026、裤侧条外沿\n"
        "0.010、金腰扣 0.0065、靴扣 0.011、耳钉 0.019、挑染中心离发椭球 q 1.593、\n"
        "叉杆中线穿掌心椭球 q 最小 0.0294、掌内段 0.1350、叉杆与掌内区间\n"
        "重叠 0.0585、叉杆顶端离袖筒端盖平面 +0.0108、叉杆顶沿最大径向 0.0231、棉花糖大球顶离袖筒端盖平面 +0.2835、\n"
        "棉花糖大球端离袖筒端盖平面 +0.3763、棉花糖大球端离保暖裤面 q 3.887、棉花糖大球端\n"
        "z 0.2992、靴筒 r 0.123 包脚楔后角（0.118）、靴底落地 z=0.0、构图 0.700）。",
        "（面数 1039、三角 304 / 四边 735、N-gon 0、层间隙 >=0.005、金火焰纹金锥\n"
        "前沿浮雕 0.028 / 金球前沿浮雕 0.016 / 斜舌金条前沿浮雕 0.008、褶裥外沿 0.026、裤侧条外沿\n"
        "0.010、金腰扣 0.0065、靴扣 0.011、耳钉 0.019、挑染中心离发椭球 q 1.593、\n"
        "叉杆中线穿掌心椭球 q 最小 0.0294、掌内段 0.1350、叉杆与掌内区间\n"
        "重叠 0.0585、叉杆顶端离袖筒端盖平面 +0.0108、叉杆顶沿最大径向 0.0231、棉花糖大球顶离袖筒端盖平面 +0.2835、\n"
        "叉尖远端离袖筒端盖平面 +0.3763、叉尖远端离保暖裤面 q 3.887、叉尖远端\n"
        "z 0.2992、靴筒 r 0.123 包脚楔后角（0.118）、靴底落地 z=0.0、构图 0.700）。")
t = rep(t,
        "fix_normals（不像 019 扁平贴片须跳过）。金火焰纹是中心金球+4 根 45°/135° X 形双斜金条做法（每朵 1 个中心金球 r 0.010 + 4 根金条 0.020×0.007×0.006，\n"
        "全线首次）——本单按 062 雪花纹的理想锥面解析法核浮雕与位置：中心金球前沿\n"
        "浮雕 0.019（球心离毛衣面 0.011、后沿 0.001 贴毛衣）、金条前沿浮雕 0.010\n"
        "（后沿 0.004 贴毛衣），见第 4.4 节与第 7 节——本单不判形状，只核浮雕与\n"
        "位置。烤棉花糖叉是第三十一种手持物，叉杆须按真实手掌椭球核握持嵌入\n"
        "（r 0.085 缩放 (1.0, 0.9, 0.8)），054 卷轴握持几何改 086 冰壶刷头下伸做法：\n"
        "叉杆中线穿掌心椭球 q 最小 0.0294、掌内段 0.1350、叉杆与掌内区间重叠\n"
        "0.0585、叉杆顶端离袖筒端盖平面 +0.0108（049/050 的教训：球面近似会把\n"
        "假嵌入算成通过；斜杆 q 最小值不在掌心偏移点 C 取得，以二次方程实测为准）；\n"
        "叉杆顶沿最大径向 0.0231（须 <0.105 袖筒壁）、棉花糖大球顶离袖筒端盖平面\n"
        "+0.2835、棉花糖大球端离袖筒端盖平面 +0.3763、离保暖裤面 q 3.887、棉花糖大球端 z 0.2992。叉杆轴线由实测叉杆网格\n"
        "PCA 恢复，棉花糖大球端位置按实测网格顶点判。",
        "fix_normals（不像 019 扁平贴片须跳过）。金火焰纹是金锥+金球+双斜舌做法（每朵 1 个金锥\n"
        "底 r 0.011、高 0.026 + 1 个锥底金球 r 0.008 + 2 根 ±25° 斜舌金条 0.016×0.007×0.006，\n"
        "全线首次）——本单按 062 雪花纹的理想锥面解析法核浮雕与位置：金锥前沿\n"
        "浮雕 0.028（锥底离毛衣面 0.002）、金球前沿浮雕 0.016（球心离毛衣面 0.008、后沿贴毛衣）、\n"
        "斜舌金条前沿浮雕 0.008（后沿 0.002 贴毛衣），见第 4.4 节与第 7 节——本单不判形状，只核浮雕与\n"
        "位置。烤棉花糖叉是第三十一种手持物，叉杆须按真实手掌椭球核握持嵌入\n"
        "（r 0.085 缩放 (1.0, 0.9, 0.8)），054 卷轴握持几何改 086 冰壶刷头下伸做法：\n"
        "叉杆中线穿掌心椭球 q 最小 0.0294、掌内段 0.1350、叉杆与掌内区间重叠\n"
        "0.0585、叉杆顶端离袖筒端盖平面 +0.0108（049/050 的教训：球面近似会把\n"
        "假嵌入算成通过；斜杆 q 最小值不在掌心偏移点 C 取得，以二次方程实测为准）；\n"
        "叉杆顶沿最大径向 0.0231（须 <0.105 袖筒壁）、棉花糖大球顶离袖筒端盖平面\n"
        "+0.2835、叉尖远端离袖筒端盖平面 +0.3763、离保暖裤面 q 3.887、叉尖远端 z 0.2992。叉杆轴线由实测叉杆网格\n"
        "PCA 恢复，叉尖远端位置按实测网格顶点判。")

# ---------------------------------------------------------------- DESIGN_MATS
t = rep(t,
        '    "Terracotta":    (0.0, 0.6, (0.018, 0.095, 0.381)),  # 陶土红 #2456A6\n'
        '    "Cream":   (0.0, 0.6, (0.888, 0.913, 0.956)),  # #F2F5FA 米白\n',
        '    "Terracotta":    (0.0, 0.6, (0.479, 0.107, 0.040)),  # 陶土红 #B85C38\n'
        '    "Cream":   (0.0, 0.6, (0.913, 0.863, 0.768)),  # #F5EFE3 米白\n')
t = rep(t,
        '    "IceBlue":     (0.0, 0.35, (0.212, 0.658, 0.932)), # 冰蓝 #7FD4F7 棉花糖大球\n',
        '    "Marshmallow": (0.0, 0.55, (0.930, 0.896, 0.823)), # 棉花糖白 #F7F3EA\n')

# ---------------------------------------------------------------- SWEATER_RINGS
# 094 uses 032's rings: z 1.10 rx 0.272 (the 093 template had 092's 0.280,
# and the mechanical pass turned 0.280 into 0.304 by the "280"->"304" rule).
t = rep(t, "(1.10, 0.304, 0.144)", "(1.10, 0.272, 0.144)")

# ---------------------------------------------------------------- fork constants
t = block(t,
          "# Fork (build_094, thirtieth handheld item)",
          "def ellipsoid_q(p, c, r):",
          "# Fork (build_094, thirty-first handheld item): a steel fork rod\n"
          "# (r 0.012, t -0.04..+0.22) through the palm along\n"
          "# d=(0.08, -0.25, -0.965) from the pass point C=(wx, wy, wz-0.05),\n"
          "# two marshmallow balls on the rod (big r 0.018, centre t +0.26;\n"
          "# small r 0.013, centre t +0.305) and a gold fork-tip cone\n"
          "# (base r 0.008, height 0.020, t +0.318..+0.338) at the far end.\n"
          "# Design (build_094 L2, quadratic against the true palm ellipsoid):\n"
          "# rod centreline q_min 0.0294, inside the palm for 0.1350 m, fork\n"
          "# overlaps the palm interval by 0.0585 m (051 rule: > 0.05), rod\n"
          "# top end past the sleeve end-cap plane +0.0108 (051 rule: > 0.01,\n"
          "# the cuff end), rod top rim max radial 0.0231 (centre radial +\n"
          "# rod r 0.012, < 0.105 the sleeve wall), big marshmallow ball top\n"
          "# past the sleeve end-cap plane +0.2835, fork-tip end past the\n"
          "# sleeve end-cap plane +0.3763, tip end vs trousers ellipse\n"
          "# q 3.887, tip end z 0.2992.\n"
          "# The grip is judged on the rod axis recovered from the built rod\n"
          "# mesh (PCA — the rod is a 0.26 m long capped tube, so the dominant\n"
          "# axis is the centreline), same rod method as the 070 telescope;\n"
          "# the tip-end position is judged on real built-mesh vertices.\n"
          "FORK_Q_MIN_DESIGN = 0.0294\n"
          "FORK_INSIDE_LEN_DESIGN = 0.1350\n"
          "FORK_OVERLAP_DESIGN = 0.0585\n"
          "FORK_TOP_MARGIN_DESIGN = 0.0108\n"
          "FORK_DIR = (0.08, -0.25, -0.965)\n"
          "ROD_T = (-0.04, 0.22)\n"
          "ROD_R = 0.012\n"
          "BALL1_T = 0.26\n"
          "BALL1_R = 0.018\n"
          "BALL2_T = 0.305\n"
          "BALL2_R = 0.013\n"
          "TIP_T0 = 0.318\n"
          "TIP_T1 = 0.338\n"
          "TIP_R = 0.008\n"
          "FORK_TOP_RIM_RADIAL_DESIGN = 0.0231\n"
          "FORK_BALL_TOP_PLANE_DESIGN = 0.2835\n"
          "FORK_TIP_END_PLANE_DESIGN = 0.3763\n"
          "FORK_TIP_END_TROUSERS_Q_DESIGN = 3.887\n"
          "FORK_TIP_END_Z_DESIGN = 0.2992\n"
          "FORK_PARTS = [\"SteelForkRod\", \"MarshmallowBallBig\",\n"
          "                   \"MarshmallowBallSmall\", \"GoldForkTip\"]\n"
          "\n"
          "\n")

# ---------------------------------------------------------------- FLAME_MOTIFS
t = block(t,
          "# Gold ice-flame motifs (build_094)",
          "# Pleat build order (design.md)",
          "# Gold flame motifs (build_094): 5 motifs x (1 gold flame cone +\n"
          "# 1 gold flame ball + 2 gold flame tongues at +-25 deg), first time\n"
          "# in the line. Build order: motif 0 (270, 1.32) = GoldFlameCone +\n"
          "# GoldFlameBall + GoldFlameTongue/.001, motif 1 (262, 1.05) = .001 cone\n"
          "# + .001 ball + tongues .002/.003, motif 2 (278, 1.05) = .002 cone +\n"
          "# .002 ball + tongues .004/.005, motif 3 (250, 1.20) = .003 cone +\n"
          "# .003 ball + tongues .006/.007, motif 4 (290, 1.20) = .004 cone +\n"
          "# .004 ball + tongues .008/.009.\n"
          "# Flame cone: 4-sided cone, base r 0.011, height 0.026, base 0.002\n"
          "# off the turtleneck along the surface normal, tip up, front relief\n"
          "# 0.028 measured at the apex vertex. Flame ball: sphere r 0.008,\n"
          "# centre 0.008 off the surface (base 0.002 + 0.006 along the normal),\n"
          "# front relief 0.016, back of the ball touching the surface.\n"
          "# Flame tongue: flat box 0.016 long, 0.006 thick, 0.007 wide, centre\n"
          "# 0.005 off the surface (base 0.002 + 0.003), front relief 0.008,\n"
          "# back 0.002 off the surface.\n"
          "# The motif anchor is the motif centre c: the cone base is centred\n"
          "# at c and the ball is centred at c + 0.006 n — position is judged\n"
          "# on the BALL centroid, see section 4.9.\n"
          "FLAME_MOTIFS = [\n"
          "    ([\"GoldFlameCone\", \"GoldFlameBall\", \"GoldFlameTongue\",\n"
          "      \"GoldFlameTongue.001\"], 270, 1.32),\n"
          "    ([\"GoldFlameCone.001\", \"GoldFlameBall.001\", \"GoldFlameTongue.002\",\n"
          "      \"GoldFlameTongue.003\"], 262, 1.05),\n"
          "    ([\"GoldFlameCone.002\", \"GoldFlameBall.002\", \"GoldFlameTongue.004\",\n"
          "      \"GoldFlameTongue.005\"], 278, 1.05),\n"
          "    ([\"GoldFlameCone.003\", \"GoldFlameBall.003\", \"GoldFlameTongue.006\",\n"
          "      \"GoldFlameTongue.007\"], 250, 1.20),\n"
          "    ([\"GoldFlameCone.004\", \"GoldFlameBall.004\", \"GoldFlameTongue.008\",\n"
          "      \"GoldFlameTongue.009\"], 290, 1.20),\n"
          "]\n"
          "FLAME_CONES = [c[0] for c, _a, _z in FLAME_MOTIFS]\n"
          "FLAME_BALLS = [c[1] for c, _a, _z in FLAME_MOTIFS]\n"
          "FLAME_TONGUES = [n for c, _a, _z in FLAME_MOTIFS for n in c[2:]]\n"
          "FLAME_PARTS = [n for c, _a, _z in FLAME_MOTIFS for n in c]\n")

# ---------------------------------------------------------------- flame loop comment
t = block(t,
          "    # Gold ice-flame motifs: 5 motifs x (1 gold flame ball",
          "    _cone_cache = {}",
          "    # Gold flame motifs: 5 motifs x (1 gold flame cone + 1 gold flame\n"
          "    # ball + 2 gold flame tongues at +-25 deg) anchored on the cream\n"
          "    # turtleneck (063 lesson — motifs inside the open wedge must anchor\n"
          "    # on the inner layer, never on the outer layer; the coat bodice has\n"
          "    # no mesh in the 240-300 deg wedge). Flame cone: base r 0.011,\n"
          "    # height 0.026, base 0.002 off the surface, front relief 0.028\n"
          "    # measured at the apex vertex. Flame ball: r 0.008, centre 0.008\n"
          "    # off the surface, front relief 0.016, back touching the surface.\n"
          "    # Flame tongue: flat box 0.016 long, 0.006 thick, 0.007 wide,\n"
          "    # centre 0.005 off the surface, front relief 0.008, back 0.002\n"
          "    # off the surface.\n"
          "    # Near-attachment is judged on the IDEAL CONE analytic distance,\n"
          "    # not the faceted-mesh BVH distance: the sweater is a 16-segment\n"
          "    # tube, so a mesh distance carries up to ~0.0034 of facet sagitta\n"
          "    # (same class of correction as the 062/071 ideal-cone relief rule).\n"
          "    # The mesh value is still recorded in vs_fleece_min for the record.\n"
          "    #   * Cones (4-sided, apex up): the nearest approach is the base\n"
          "    #     ring — min ideal-cone distance over the 4 base vertices\n"
          "    #     (the apex is the farthest vertex, 0.028 out); the base sits\n"
          "    #     0.002 off the cone, so the near limit is 0.002 + 0.003 slack.\n"
          "    #   * Tongues (boxes): the back-face corner vertices do NOT give the\n"
          "    #     true nearest approach — the box is flat while the sweater\n"
          "    #     cone is curved, so the corners stand up to 0.0018 further\n"
          "    #     off the cone than the back-face centre. The true nearest\n"
          "    #     approach is the back-face CENTRE (box centroid minus half\n"
          "    #     the 0.006 thickness along the motif normal): ideal_cone_\n"
          "    #     distance of that point, ~0.002 — same class of correction\n"
          "    #     as the 089 choc-chip centre-based measure. The mesh min over\n"
          "    #     vertices is still recorded in vs_fleece_min.\n"
          "    #   * Balls (6-seg spheres): NO vertex points along -n — the poles\n"
          "    #     sit on world Z and the rings at +/-30 deg latitude, so the\n"
          "    #     nearest vertex is a ring vertex and understates the sphere's\n"
          "    #     reach by up to 0.0023. The true nearest approach of the\n"
          "    #     sphere surface is centre-based: ideal_cone_distance(centroid)\n"
          "    #     - r, r = max |v - centroid| measured from the mesh (0.008)\n"
          "    #     — 0.000, matching the design back offset 0.000 (touching).\n")

# ---------------------------------------------------------------- flame loop body
t = rep(t,
        "            analytic = round(ideal_cone_distance(far_v, SWEATER_RINGS), 4)\n"
        "            if bname in FLAME_BARS:\n"
        "                # Back-face centre, not a corner vertex: the box is\n"
        "                # flat, the cone is curved (see the note above).\n"
        "                _rx_h, _ry_h = interp_rings(SWEATER_RINGS, _z_d)\n"
        "                _a = math.radians(_ang_d)\n"
        "                _n = Vector((math.cos(_a) / _rx_h,\n"
        "                             math.sin(_a) / _ry_h, 0.0)).normalized()\n"
        "                _ccx = sum(w.x for w in cvs) / len(cvs)\n"
        "                _ccy = sum(w.y for w in cvs) / len(cvs)\n"
        "                _ccz = sum(w.z for w in cvs) / len(cvs)\n"
        "                _cen = Vector((_ccx, _ccy, _ccz))\n"
        "                _back = _cen - _n * 0.003\n"
        "                near_analytic = round(\n"
        "                    ideal_cone_distance(_back, SWEATER_RINGS), 4)\n"
        "            else:\n"
        "                _cx = sum(w.x for w in cvs) / len(cvs)\n"
        "                _cy = sum(w.y for w in cvs) / len(cvs)\n"
        "                _cz = sum(w.z for w in cvs) / len(cvs)\n"
        "                _cen = Vector((_cx, _cy, _cz))\n"
        "                _r = max((w - _cen).length for w in cvs)\n"
        "                near_analytic = round(\n"
        "                    ideal_cone_distance(_cen, SWEATER_RINGS) - _r, 4)\n"
        "            if bname in FLAME_BARS:\n"
        "                # Near limit = design back offset 0.004 + 0.003 slack\n"
        "                # (the same 0.003 slack the discs get over their 0.002\n"
        "                # design: 0.002 + 0.003 = 0.005). The flat box on the\n"
        "                # curved cone legitimately stands up to ~0.0014 further\n"
        "                # off at its back-face centre than the design 0.004.\n"
        "                lo, hi, near_lim = 0.005, 0.024, 0.007\n"
        "            else:  # GoldFlameBall: front 0.019, back 0.001 on the sweater\n"
        "                lo, hi, near_lim = 0.005, 0.024, 0.005\n",
        "            analytic = round(ideal_cone_distance(far_v, SWEATER_RINGS), 4)\n"
        "            _cx = sum(w.x for w in cvs) / len(cvs)\n"
        "            _cy = sum(w.y for w in cvs) / len(cvs)\n"
        "            _cz = sum(w.z for w in cvs) / len(cvs)\n"
        "            _cen = Vector((_cx, _cy, _cz))\n"
        "            if bname in FLAME_TONGUES:\n"
        "                # Back-face centre, not a corner vertex: the box is\n"
        "                # flat, the cone is curved (see the note above).\n"
        "                _rx_h, _ry_h = interp_rings(SWEATER_RINGS, _z_d)\n"
        "                _a = math.radians(_ang_d)\n"
        "                _n = Vector((math.cos(_a) / _rx_h,\n"
        "                             math.sin(_a) / _ry_h, 0.0)).normalized()\n"
        "                _back = _cen - _n * 0.003\n"
        "                near_analytic = round(\n"
        "                    ideal_cone_distance(_back, SWEATER_RINGS), 4)\n"
        "                # Tongue: front relief 0.008, back 0.002 off the\n"
        "                # surface; near limit = design back 0.002 + 0.003 slack.\n"
        "                lo, hi, near_lim = 0.005, 0.014, 0.005\n"
        "            elif bname in FLAME_CONES:\n"
        "                # Cone base ring: min ideal-cone distance over the\n"
        "                # base vertices (the apex is the farthest vertex).\n"
        "                near_analytic = round(\n"
        "                    min(ideal_cone_distance(w, SWEATER_RINGS)\n"
        "                        for w in cvs), 4)\n"
        "                # Cone: front relief 0.028 (apex), base 0.002 off the\n"
        "                # surface; near limit = design base 0.002 + 0.003 slack.\n"
        "                lo, hi, near_lim = 0.020, 0.034, 0.005\n"
        "            else:  # GoldFlameBall: front 0.016, back touching (0.000)\n"
        "                _r = max((w - _cen).length for w in cvs)\n"
        "                near_analytic = round(\n"
        "                    ideal_cone_distance(_cen, SWEATER_RINGS) - _r, 4)\n"
        "                # Ball: near limit = design back 0.000 + 0.003 slack.\n"
        "                lo, hi, near_lim = 0.005, 0.024, 0.003\n")

# ---------------------------------------------------------------- fork section comment
t = block(t,
          "    # ---- handheld fork (BACKLOG: 烤棉花糖叉掌前) ----",
          "    def _axis_numbers(axis_pt, axis_dir, wrist_c):",
          "    # ---- handheld fork (BACKLOG: 烤棉花糖叉掌前) ----\n"
          "    # The fork is the thirty-first handheld item (054 scroll grip\n"
          "    # geometry, 086 brush-head pattern for the marshmallows hanging\n"
          "    # past the wrist plane — same slanted-rod centreline as the 061\n"
          "    # ski pole, the 064 hot-cocoa cup, the 068 amazake cup, the 069\n"
          "    # thermos and the 070 telescope). Design claim (build_094 L2,\n"
          "    # quadratic against the true palm ellipsoid): the rod centreline\n"
          "    # passes through the palm ellipsoid with q_min 0.0294, inside for\n"
          "    # 0.1350 m; the fork (t -0.04..+0.338 from the pass point C)\n"
          "    # overlaps the palm interval by 0.0585 m (051 rule: > 0.05); the\n"
          "    # rod top sits 0.0108 m past the sleeve end-cap plane (051 rule:\n"
          "    # > 0.01, the cuff end); the rod top rim max radial is 0.0231 m,\n"
          "    # the big marshmallow ball top sits +0.2835 m past the sleeve\n"
          "    # end-cap plane, the fork-tip end sits +0.3763 m past the sleeve\n"
          "    # end-cap plane, the tip end vs the trousers ellipse q 3.887,\n"
          "    # the tip end z 0.2992.\n"
          "    # The axis is recovered from the built rod mesh by PCA (the rod\n"
          "    # is a 0.26 m long capped tube, so the dominant axis is the\n"
          "    # centreline); the C-point value 0.5407 is NOT the minimum for a\n"
          "    # slanted rod — the minimum is where the quadratic bottoms out\n"
          "    # (049/050 lesson).\n")
t = rep(t, "covariance matrix (rod: 0.26 m long, r 0.016 — the dominant",
        "covariance matrix (rod: 0.26 m long, r 0.012 — the dominant")
t = rep(t,
        "    # Fork spans t -0.04..+0.30 from C along d (tube -0.04..+0.22,\n"
        "    # ball +0.22..+0.30); the palm interval is [t1, t2] along the same\n"
        "    # axis from the tube centroid, so convert C into tube-centroid\n"
        "    # coords first.",
        "    # Fork spans t -0.04..+0.338 from C along d (rod -0.04..+0.22,\n"
        "    # marshmallow balls +0.242..+0.318, tip cone +0.318..+0.338); the\n"
        "    # palm interval is [t1, t2] along the same axis from the tube\n"
        "    # centroid, so convert C into tube-centroid coords first.")
t = rep(t, "    scope_hi = c_along + (FINIAL_T + FINIAL_R)",
        "    scope_hi = c_along + TIP_T1")

# ---------------------------------------------------------------- tip end block
t = rep(t,
        "    # Ball end (fork ball far end) vs the sleeve end-cap plane, the\n"
        "    # trousers ellipse and its z (build_094 L2): the ball end centre\n"
        "    # is the axis point at the max axial projection of the ball\n"
        "    # vertices; the ball end rim radial is the worst radial of the\n"
        "    # ball far-end ring vertices (observation only — the ball hangs\n"
        "    # below the sleeve, clear of the bore).\n"
        "    ball_vs = world_verts(obj(\"MarshmallowBallBig\"))\n"
        "    ball_ts = [(w - scope_centre).dot(scope_dir) for w in ball_vs]\n"
        "    t_ball_max = max(ball_ts)\n"
        "    ball_end_c = scope_centre + scope_dir * t_ball_max\n"
        "    ball_end_plane = round((ball_end_c - wrist_c).dot(ARM_R_DIR_UNIT), 4)\n"
        "    rx_p, ry_p = interp_rings(PANTS_RINGS, ball_end_c.z)\n"
        "    ball_end_q = round((ball_end_c.x / rx_p) ** 2\n"
        "                       + (ball_end_c.y / ry_p) ** 2, 4)\n"
        "    ball_end_z = round(ball_end_c.z, 4)\n"
        "    ball_end_vs = [w for w, t in zip(ball_vs, ball_ts)\n"
        "                   if t >= t_ball_max - 0.002]\n"
        "    ball_end_rim_radial = round(max(_radial_from_arm(w)\n"
        "                                    for w in ball_end_vs), 4)\n"
        "    ball_top_c = scope_centre + scope_dir * (c_along + (BALL_CENTRE_T - BALL_R))\n"
        "    ball_top_plane = round((ball_top_c - wrist_c).dot(ARM_R_DIR_UNIT), 4)\n",
        "    # Fork-tip end (gold tip cone far end) vs the sleeve end-cap plane,\n"
        "    # the trousers ellipse and its z (build_094 L2): the tip end centre\n"
        "    # is the axis point at the max axial projection of the tip cone\n"
        "    # vertices (the apex); the tip end rim radial is the worst radial\n"
        "    # of the tip far-end vertices (observation only — the tip hangs\n"
        "    # below the sleeve, clear of the bore).\n"
        "    tip_vs = world_verts(obj(\"GoldForkTip\"))\n"
        "    tip_ts = [(w - scope_centre).dot(scope_dir) for w in tip_vs]\n"
        "    t_tip_max = max(tip_ts)\n"
        "    tip_end_c = scope_centre + scope_dir * t_tip_max\n"
        "    tip_end_plane = round((tip_end_c - wrist_c).dot(ARM_R_DIR_UNIT), 4)\n"
        "    rx_p, ry_p = interp_rings(PANTS_RINGS, tip_end_c.z)\n"
        "    tip_end_q = round((tip_end_c.x / rx_p) ** 2\n"
        "                      + (tip_end_c.y / ry_p) ** 2, 4)\n"
        "    tip_end_z = round(tip_end_c.z, 4)\n"
        "    tip_end_vs = [w for w, t in zip(tip_vs, tip_ts)\n"
        "                  if t >= t_tip_max - 0.002]\n"
        "    tip_end_rim_radial = round(max(_radial_from_arm(w)\n"
        "                                   for w in tip_end_vs), 4)\n"
        "    # Big marshmallow ball top (near end of the big ball, t 0.26-0.018)\n"
        "    # vs the sleeve end-cap plane (build_094 L2).\n"
        "    ball_top_c = scope_centre + scope_dir * (c_along + (BALL1_T - BALL1_R))\n"
        "    ball_top_plane = round((ball_top_c - wrist_c).dot(ARM_R_DIR_UNIT), 4)\n")

# ---------------------------------------------------------------- scope_ok / scope_check
t = rep(t,
        "                  and ball_top_plane > 0.0\n"
        "                  and ball_end_plane > 0.0\n"
        "                  and ball_end_q > 1.0\n",
        "                  and ball_top_plane > 0.0\n"
        "                  and tip_end_plane > 0.0\n"
        "                  and tip_end_q > 1.0\n")
t = rep(t,
        '        "ball_end_plane": ball_end_plane,\n'
        '        "ball_end_plane_design": FORK_BALL_END_PLANE_DESIGN,\n'
        '        "ball_end_trousers_q": ball_end_q,\n'
        '        "ball_end_trousers_q_design": FORK_BALL_END_TROUSERS_Q_DESIGN,\n'
        '        "ball_end_z": ball_end_z,\n'
        '        "ball_end_z_design": FORK_BALL_END_Z_DESIGN,\n'
        '        "ball_end_rim_radial": ball_end_rim_radial,\n',
        '        "tip_end_plane": tip_end_plane,\n'
        '        "tip_end_plane_design": FORK_TIP_END_PLANE_DESIGN,\n'
        '        "tip_end_trousers_q": tip_end_q,\n'
        '        "tip_end_trousers_q_design": FORK_TIP_END_TROUSERS_Q_DESIGN,\n'
        '        "tip_end_z": tip_end_z,\n'
        '        "tip_end_z_design": FORK_TIP_END_Z_DESIGN,\n'
        '        "tip_end_rim_radial": tip_end_rim_radial,\n')

# ---------------------------------------------------------------- small leftovers
t = rep(t, "# Right hand (hot-chocolate mug side, sx=+1): hand sphere centre from",
        "# Right hand (fork side, sx=+1): hand sphere centre from")
t = rep(t,
        "    # Hot-chocolate mug parts vs the right sleeve / cuff: the mug top end stops\n"
        "    # 0.0108 past the sleeve end-cap plane (051 rule, +0.0108) and the\n"
        "    # mug hangs below the hand, clear of the sleeve (mug bottom rim q 1.619\n"
        "    # vs the coat, marshmallows +0.0244/+0.0205 past the plane) — clearances\n"
        "    # judged in 4.7; the BVH min must stay > 0 (no penetration, 065 probe\n"
        "    # rule for slanted handheld items).",
        "    # Fork parts vs the right sleeve / cuff: the rod top end stops\n"
        "    # 0.0108 past the sleeve end-cap plane (051 rule, +0.0108) and the\n"
        "    # fork hangs below the hand, clear of the sleeve (big marshmallow\n"
        "    # ball top +0.2835 past the plane, tip end +0.3763 past the plane)\n"
        "    # — clearances judged in 4.7; the BVH min must stay > 0 (no\n"
        "    # penetration, 065 probe rule for slanted handheld items).")
t = rep(t,
        "        # Hot-chocolate mug parts vs sleeve / cuff: the mug hangs just past the\n"
        "        # sleeve end-cap plane (051 rule, mug top +0.0108), held by\n"
        "        # the palm — the clearance is judged in 4.7, not as floating.",
        "        # Fork parts vs sleeve / cuff: the fork hangs just past the\n"
        "        # sleeve end-cap plane (051 rule, rod top +0.0108), held by\n"
        "        # the palm — the clearance is judged in 4.7, not as floating.")

with open(PATH, "w", encoding="utf-8") as f:
    f.write(t)
print("patched 095-qa.py part 1, %d chars" % len(t))
