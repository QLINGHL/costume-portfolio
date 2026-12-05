#!/usr/bin/env python3
"""Fix remaining 090->092 values in 093-qa.py that the bulk replace could not know."""
import os

P = os.path.expanduser("~/workspace/costume-portfolio/scenes/093-winter-ice-sculpture-qa/093-qa.py")
with open(P, encoding="utf-8") as f:
    t = f.read()

def rep(old, new, n=1):
    global t
    c = t.count(old)
    assert c >= n, "NOT FOUND (%d): %r" % (c, old)
    t = t.replace(old, new)
    print("replaced %d x: %r -> %r" % (c, old[:60], new[:60]))

# --- header docstring numbers ---
rep("灯杆顶沿最大径向 0.0391、\n灯笼球端离袖筒端盖平面 +0.3395、灯笼球端离保暖裤面 q 3.680、灯笼球端\nz 0.3358", "灯杆顶沿最大径向 0.0271、灯笼球顶离袖筒端盖平面 +0.2574、\n灯笼球端离袖筒端盖平面 +0.3444、灯笼球端离保暖裤面 q 3.706、灯笼球端\nz 0.3310")
rep("金冰晶纹是中心金球+5 根 72°\n放射金条做法（每朵 1 个中心金球 r 0.010 + 5 根金条 0.020×0.007×0.006，",
    "金冰晶纹是中心金球+4 根 45°/135° X 形双斜金条做法（每朵 1 个中心金球 r 0.010 + 4 根金条 0.020×0.007×0.006，")
rep("灯杆顶沿最大径向 0.0391（须 <0.105 袖筒壁）、灯笼球端离袖筒端盖平面\n+0.3395、离保暖裤面 q 3.680、灯笼球端 z 0.3358。",
    "灯杆顶沿最大径向 0.0271（须 <0.105 袖筒壁）、灯笼球顶离袖筒端盖平面\n+0.2574、灯笼球端离袖筒端盖平面 +0.3444、离保暖裤面 q 3.706、灯笼球端 z 0.3310。")

# --- lantern constants block ---
rep("""LANTERN_DIR = (0.08, -0.25, -0.965)
LANTERN_T = (-0.04, 0.22)
BALL_T = (0.22, 0.30)
LANTERN_TOP_RIM_RADIAL_DESIGN = 0.0391
LANTERN_BALL_END_PLANE_DESIGN = 0.3395
LANTERN_BALL_END_TROUSERS_Q_DESIGN = 3.680
LANTERN_BALL_END_Z_DESIGN = 0.3358""",
"""LANTERN_DIR = (0.08, -0.25, -0.965)
ROD_T = (-0.04, 0.22)
ROD_R = 0.016
BALL_CENTRE_T = 0.26
BALL_R = 0.045
FINIAL_T = 0.31
FINIAL_R = 0.012
LANTERN_TOP_RIM_RADIAL_DESIGN = 0.0271
LANTERN_BALL_TOP_PLANE_DESIGN = 0.2574
LANTERN_BALL_END_PLANE_DESIGN = 0.3444
LANTERN_BALL_END_TROUSERS_Q_DESIGN = 3.706
LANTERN_BALL_END_Z_DESIGN = 0.3310""")
rep("LANTERN_T[0]", "ROD_T[0]")
rep("c_along + BALL_T[1]", "c_along + (FINIAL_T + FINIAL_R)")

# --- crystal motif comment + lists: 5 rays -> 4 bars, renumbered ---
rep("""# Gold crystal motifs (build_092): 5 motifs x (1 gold crystal ball
# + 5 gold crystal rays), first time in the line.
# Build order: motif 0 (270, 1.32) = GoldIceCrystalBall +
# GoldIceCrystalBar/.001/.002/.003/.004, motif 1 (262, 1.05) = .001 ball +
# rays .005/.006/.007/.008/.009, motif 2 (278, 1.05) = .002 ball +
# rays .010/.011/.012/.013/.014, motif 3 (250, 1.20) = .003 ball +
# rays .015/.016/.017/.018/.019, motif 4 (290, 1.20) = .004 ball +
# rays .020/.021/.022/.023/.024.""",
"""# Gold ice-crystal motifs (build_092): 5 motifs x (1 gold crystal ball
# + 4 gold crystal bars at 45/135 deg, X shape), first time in the line.
# Build order: motif 0 (270, 1.32) = GoldIceCrystalBall +
# GoldIceCrystalBar/.001/.002/.003, motif 1 (262, 1.05) = .001 ball +
# bars .004/.005/.006/.007, motif 2 (278, 1.05) = .002 ball +
# bars .008/.009/.010/.011, motif 3 (250, 1.20) = .003 ball +
# bars .012/.013/.014/.015, motif 4 (290, 1.20) = .004 ball +
# bars .016/.017/.018/.019.""")
rep("""CRYSTAL_MOTIFS = [
    (["GoldIceCrystalBall", "GoldIceCrystalBar", "GoldIceCrystalBar.001",
      "GoldIceCrystalBar.002", "GoldIceCrystalBar.003", "GoldIceCrystalBar.004"], 270, 1.32),
    (["GoldIceCrystalBall.001", "GoldIceCrystalBar.005", "GoldIceCrystalBar.006",
      "GoldIceCrystalBar.007", "GoldIceCrystalBar.008", "GoldIceCrystalBar.009"], 262, 1.05),
    (["GoldIceCrystalBall.002", "GoldIceCrystalBar.010", "GoldIceCrystalBar.011",
      "GoldIceCrystalBar.012", "GoldIceCrystalBar.013", "GoldIceCrystalBar.014"], 278, 1.05),
    (["GoldIceCrystalBall.003", "GoldIceCrystalBar.015", "GoldIceCrystalBar.016",
      "GoldIceCrystalBar.017", "GoldIceCrystalBar.018", "GoldIceCrystalBar.019"], 250, 1.20),
    (["GoldIceCrystalBall.004", "GoldIceCrystalBar.020", "GoldIceCrystalBar.021",
      "GoldIceCrystalBar.022", "GoldIceCrystalBar.023", "GoldIceCrystalBar.024"], 290, 1.20),
]""",
"""CRYSTAL_MOTIFS = [
    (["GoldIceCrystalBall", "GoldIceCrystalBar", "GoldIceCrystalBar.001",
      "GoldIceCrystalBar.002", "GoldIceCrystalBar.003"], 270, 1.32),
    (["GoldIceCrystalBall.001", "GoldIceCrystalBar.004", "GoldIceCrystalBar.005",
      "GoldIceCrystalBar.006", "GoldIceCrystalBar.007"], 262, 1.05),
    (["GoldIceCrystalBall.002", "GoldIceCrystalBar.008", "GoldIceCrystalBar.009",
      "GoldIceCrystalBar.010", "GoldIceCrystalBar.011"], 278, 1.05),
    (["GoldIceCrystalBall.003", "GoldIceCrystalBar.012", "GoldIceCrystalBar.013",
      "GoldIceCrystalBar.014", "GoldIceCrystalBar.015"], 250, 1.20),
    (["GoldIceCrystalBall.004", "GoldIceCrystalBar.016", "GoldIceCrystalBar.017",
      "GoldIceCrystalBar.018", "GoldIceCrystalBar.019"], 290, 1.20),
]""")
rep("CRYSTAL_RAYS", "CRYSTAL_BARS")
rep("# Crystal ray: flat box", "# Crystal bar: flat box")
rep("    # Gold crystal motifs: 5 motifs x (1 gold crystal ball\n    # + 5 gold crystal rays) anchored on the snow",
    "    # Gold ice-crystal motifs: 5 motifs x (1 gold crystal ball\n    # + 4 gold crystal bars at 45/135 deg) anchored on the snow")

# --- DESIGN_MATS: 092 palette ---
rep('''DESIGN_MATS = {
    "Sapphire":      (0.0, 0.6, (0.147, 0.072, 0.323)),  # 宝石蓝 #6B4C9A
    "SnowWhite":   (0.0, 0.6, (0.888, 0.913, 0.956)),  # #F2F5FA 雪白
    "Navy":        (0.0, 0.6, (0.014, 0.023, 0.058)),  # 藏青（061 已验证）
    "Gold":        (0.6, 0.35, (0.584, 0.361, 0.020)), # 金（080 已验证）
    "BlueStreak":  (0.0, 0.6, (0.212, 0.479, 0.807)),  # 蓝挑染（072 已验证）
    "Hair_Black":  (0.0, 0.7, (0.011, 0.011, 0.015)),  # #1B1B21 黑发
    "Skin":        (0.0, 0.7, (0.694, 0.381, 0.209)),  # #D9A67E 肤色
    "Eye_Dark":    (0.0, 0.6, (0.003, 0.003, 0.003)),  # #0A0A0A 眼
}''',
'''DESIGN_MATS = {
    "Sapphire":    (0.0, 0.6, (0.018, 0.093, 0.381)),  # 宝石蓝 #2456A6
    "SnowWhite":   (0.0, 0.6, (0.888, 0.913, 0.956)),  # #F2F5FA 雪白
    "Navy":        (0.0, 0.6, (0.014, 0.023, 0.058)),  # 藏青（061 已验证）
    "Gold":        (0.6, 0.35, (0.584, 0.361, 0.020)), # 金（080 已验证）
    "BlueStreak":  (0.0, 0.6, (0.212, 0.479, 0.807)),  # 蓝挑染（072 已验证）
    "IceBlue":     (0.0, 0.35, (0.212, 0.658, 0.932)), # 冰蓝 #7FD4F7 灯笼球
    "SteelGray":   (0.5, 0.45, (0.254, 0.275, 0.314)), # 钢灰 #8A8F98 灯杆
    "Hair_Black":  (0.0, 0.7, (0.011, 0.011, 0.015)),  # #1B1B21 黑发
    "Skin":        (0.0, 0.7, (0.694, 0.381, 0.209)),  # #D9A67E 肤色
    "Eye_Dark":    (0.0, 0.6, (0.003, 0.003, 0.003)),  # #0A0A0A 眼
}''')

# --- lantern section comments (handheld check) ---
rep("# Lantern (build_092, twenty-ninth handheld item): a navy\n# main tube (r 0.028, t -0.04..+0.22) through the palm along\n# d=(0.08, -0.25, -0.965) from the pass point C=(wx, wy, wz-0.05),\n# a wider navy objective ball (r 0.042, t 0.22..0.30) at the far end,\n# a gold objective ring (r 0.044, t 0.285..0.30) and a gold eyepiece\n# ring (r 0.030, t -0.04..-0.025) at the near end. Design\n# (build_092 L2, quadratic against the true palm ellipsoid): tube\n# centreline q_min 0.0294, inside the palm for 0.1350 m, lantern\n# overlaps the palm interval by 0.0585 m (051 rule: > 0.05), tube\n# top end past the sleeve end-cap plane +0.0108 (051 rule: > 0.01,\n# the cuff end), tube top rim max radial 0.0391 (centre radial +\n# tube r 0.028, < 0.105 the sleeve wall), ball end past the sleeve\n# end-cap plane +0.3395, ball end vs trousers ellipse q 3.680,\n# ball end z 0.3358.\n# The grip is judged on the tube axis recovered from the built tube\n# mesh (PCA — the tube is a 0.26 m long capped tube, so the dominant\n# axis is the centreline), same rod method as the 071 lantern;\n# the ball-end position is judged on real built-mesh vertices.",
    "# Lantern (build_092, thirtieth handheld item): a steel rod\n# (r 0.016, t -0.04..+0.22) through the palm along\n# d=(0.08, -0.25, -0.965) from the pass point C=(wx, wy, wz-0.05),\n# an ice-blue lantern ball (r 0.045, centre t +0.26) at the far end,\n# a gold top ring (r 0.020, t -0.04..-0.025) at the near end and a\n# gold finial ball (r 0.012, t +0.31) below the lantern ball. Design\n# (build_092 L2, quadratic against the true palm ellipsoid): rod\n# centreline q_min 0.0294, inside the palm for 0.1350 m, lantern\n# overlaps the palm interval by 0.0585 m (051 rule: > 0.05), rod\n# top end past the sleeve end-cap plane +0.0108 (051 rule: > 0.01,\n# the cuff end), rod top rim max radial 0.0271 (centre radial +\n# rod r 0.016, < 0.105 the sleeve wall), ball top past the sleeve\n# end-cap plane +0.2574, ball end past the sleeve end-cap plane\n# +0.3444, ball end vs trousers ellipse q 3.706, ball end z 0.3310.\n# The grip is judged on the rod axis recovered from the built rod\n# mesh (PCA — the rod is a 0.26 m long capped tube, so the dominant\n# axis is the centreline), same rod method as the 070 telescope;\n# the ball-end position is judged on real built-mesh vertices.")
rep("    # The lantern is the twenty-ninth handheld item (054 scroll grip\n    # geometry, 086 brush-head pattern for the ball hanging past the\n    # wrist plane — same slanted-rod centreline as the 061 ski pole,\n    # the 064 hot-cocoa cup, the 068 amazake cup, the 069 thermos and\n    # the 070 lantern). Design claim (build_092 L2, quadratic against\n    # the true palm ellipsoid): the tube centreline passes through\n    # the palm ellipsoid with q_min 0.0294, inside for 0.1350 m; the\n    # lantern (t -0.04..+0.30 from the pass point C) overlaps the\n    # palm interval by 0.0585 m (051 rule: > 0.05); the tube top sits\n    # 0.0108 m past the sleeve end-cap plane (051 rule: > 0.01, the\n    # cuff end); the tube top rim max radial is 0.0391 m, the ball end\n    # sits +0.3395 m past the sleeve end-cap plane, the ball end vs\n    # the trousers ellipse q 3.680, the ball end z 0.3358.\n    # The axis is recovered from the built tube mesh by PCA (the tube\n    # is a 0.26 m long capped tube, so the dominant axis is the\n    # centreline); the C-point value 0.5407 is NOT the minimum for a\n    # slanted tube — the minimum is where the quadratic bottoms out\n    # (049/050 lesson).",
    "    # The lantern is the thirtieth handheld item (054 scroll grip\n    # geometry, 086 brush-head pattern for the ball hanging past the\n    # wrist plane — same slanted-rod centreline as the 061 ski pole,\n    # the 064 hot-cocoa cup, the 068 amazake cup, the 069 thermos and\n    # the 070 telescope). Design claim (build_092 L2, quadratic against\n    # the true palm ellipsoid): the rod centreline passes through\n    # the palm ellipsoid with q_min 0.0294, inside for 0.1350 m; the\n    # lantern (t -0.04..+0.322 from the pass point C) overlaps the\n    # palm interval by 0.0585 m (051 rule: > 0.05); the rod top sits\n    # 0.0108 m past the sleeve end-cap plane (051 rule: > 0.01, the\n    # cuff end); the rod top rim max radial is 0.0271 m, the ball top\n    # sits +0.2574 m past the sleeve end-cap plane, the ball end sits\n    # +0.3444 m past the sleeve end-cap plane, the ball end vs\n    # the trousers ellipse q 3.706, the ball end z 0.3310.\n    # The axis is recovered from the built rod mesh by PCA (the rod\n    # is a 0.26 m long capped tube, so the dominant axis is the\n    # centreline); the C-point value 0.5407 is NOT the minimum for a\n    # slanted rod — the minimum is where the quadratic bottoms out\n    # (049/050 lesson).")
rep("        # covariance matrix (tube: 0.26 m long, r 0.028 — the dominant",
    "        # covariance matrix (rod: 0.26 m long, r 0.016 — the dominant")
rep("    # Tube top (t=-0.04 end) vs sleeve end-cap plane: the margin is\n    # the tube-top centre's offset past the wrist plane along the arm",
    "    # Rod top (t=-0.04 end) vs sleeve end-cap plane: the margin is\n    # the rod-top centre's offset past the wrist plane along the arm")
rep("    # Body check (058 sampling method): lantern tube + ball + rings\n    # vertices, edge midpoints and face centres counted against the\n    # palm ellipsoid.",
    "    # Body check (058 sampling method): lantern rod + ball + ring +\n    # finial vertices, edge midpoints and face centres counted against\n    # the palm ellipsoid.")
rep("    print(\"QA_SCOPE %s\" % scope_check)",
    "    print(\"QA_LANTERN %s\" % scope_check)")

with open(P, "w", encoding="utf-8") as f:
    f.write(t)
print("OK")
