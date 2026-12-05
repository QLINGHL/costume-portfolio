#!/usr/bin/env python3
"""Patch 2 for 093-qa.py: closed-solid comment, ball top plane check, remaining texts."""
import os

P = os.path.expanduser("~/workspace/costume-portfolio/scenes/093-winter-ice-sculpture-qa/093-qa.py")
with open(P, encoding="utf-8") as f:
    t = f.read()

def rep(old, new):
    global t
    c = t.count(old)
    assert c >= 1, "NOT FOUND: %r" % old[:80]
    t = t.replace(old, new)
    print("replaced %d x: %r" % (c, old[:70]))

# --- closed solids: finial is a sphere (closed); top ring is the open tube ---
rep("# ARE closed solids, not flat patches. The gold objective ring and\n# the gold eyepiece ring are open tubes (caps=False), so they are\n# NOT closed solids.",
    "# ARE closed solids, not flat patches. The gold lantern top ring is\n# an open tube (caps=False), so it is NOT a closed solid.")
rep('"SteelLanternRod", "IceBlueLanternBall")',
    '"SteelLanternRod", "IceBlueLanternBall", "GoldLanternFinial")')

# --- ball top plane: the ball's near end (t = BALL_CENTRE_T - BALL_R)
# must sit past the sleeve end-cap plane (build_092 L2, +0.2574).
# A ball-edge radial check does NOT apply: the ball centre is past
# the wrist plane, outside the sleeve's axial extent (092 design note).
rep("""    ball_end_rim_radial = round(max(_radial_from_arm(w)
                                    for w in ball_end_vs), 4)""",
"""    ball_end_rim_radial = round(max(_radial_from_arm(w)
                                    for w in ball_end_vs), 4)
    ball_top_c = scope_centre + scope_dir * (c_along + (BALL_CENTRE_T - BALL_R))
    ball_top_plane = round((ball_top_c - wrist_c).dot(ARM_R_DIR_UNIT), 4)""")
rep("""                  and top_rim_radial < 0.105
                  and ball_end_plane > 0.0""",
"""                  and top_rim_radial < 0.105
                  and ball_top_plane > 0.0
                  and ball_end_plane > 0.0""")
rep("""        "scope_top_rim_radial": top_rim_radial,
        "scope_top_rim_radial_design": LANTERN_TOP_RIM_RADIAL_DESIGN,""",
"""        "scope_top_rim_radial": top_rim_radial,
        "scope_top_rim_radial_design": LANTERN_TOP_RIM_RADIAL_DESIGN,
        "ball_top_plane": ball_top_plane,
        "ball_top_plane_design": LANTERN_BALL_TOP_PLANE_DESIGN,""")

# --- ball end comment ---
rep("# Ball end (objective tube end) vs the sleeve end-cap plane, the",
    "# Ball end (lantern ball far end) vs the sleeve end-cap plane, the")

# --- crystal warning texts: 5 rays -> 4 bars ---
rep("金冰晶纹×5 是中心金球+5 根 72° 放射金条做法（每朵 1 个中心金球 r 0.010、",
    "金冰晶纹×5 是中心金球+4 根 45°/135° X 形双斜金条做法（每朵 1 个中心金球 r 0.010、")
rep("球心离毛衣面 0.011、前沿浮雕 0.019 + 5 根金条 0.020×0.007×0.006、中心离晶心 0.014、",
    "球心离毛衣面 0.011、前沿浮雕 0.019 + 4 根金条 0.020×0.007×0.006、中心离晶心 0.014、")
rep("[硬检查不通过] crystal_not_attached_to_turtleneck: 金冰晶纹×5 是中心金球+5 根 72° ",
    "[硬检查不通过] crystal_not_attached_to_turtleneck: 金冰晶纹×5 是中心金球+4 根 45°/135° X 形双斜金条")
rep("放射金条做法（每朵 1 个中心金球 r 0.010、球心离毛衣面 0.011、前沿浮雕 0.019 + 5 根金条 ",
    "做法（每朵 1 个中心金球 r 0.010、球心离毛衣面 0.011、前沿浮雕 0.019 + 4 根金条 ")

# --- lantern warning: description + design numbers + ball top plane ---
rep('"藏青主灯杆 r 0.028，t -0.04..+0.22，金灯坠在近端 t -0.04..-0.025、藏青灯笼球 r 0.042，"\n        "t +0.22..+0.30，金灯顶环在灯笼球端 t 0.285..0.30）：冰灯灯杆中线穿掌心椭球 q 最小 %.4f"',
    '"钢灰灯杆 r 0.016，t -0.04..+0.22，金灯顶环在近端 t -0.04..-0.025、冰蓝灯笼球 r 0.045，"\n        "中心 t +0.26、金灯坠在灯笼球下方 t +0.31）：冰灯灯杆中线穿掌心椭球 q 最小 %.4f"')
rep('"（要求 ≥ 0.005）；灯杆顶沿最大径向 %.4f 米（设计 0.0391，要求 < 0.105 袖筒壁）、灯笼球端"\n        "离袖筒端盖平面 %.4f 米（设计 +0.3395，要求 > 0）、灯笼球端离保暖裤面椭圆归一化值 %.4f"\n        "（设计 3.680，>1 即在保暖裤面外）、灯笼球端 z %.4f 米（设计 0.3358）；冰灯灯杆轴向与"',
    '"（要求 ≥ 0.005）；灯杆顶沿最大径向 %.4f 米（设计 0.0271，要求 < 0.105 袖筒壁）、灯笼球顶"\n        "离袖筒端盖平面 %.4f 米（设计 +0.2574，要求 > 0）、灯笼球端离袖筒端盖平面 %.4f 米"\n        "（设计 +0.3444，要求 > 0）、灯笼球端离保暖裤面椭圆归一化值 %.4f"\n        "（设计 3.706，>1 即在保暖裤面外）、灯笼球端 z %.4f 米（设计 0.3310）；冰灯灯杆轴向与"')
rep("""            scope["scope_top_rim_radial"],
            scope["ball_end_plane"],""",
"""            scope["scope_top_rim_radial"],
            scope["ball_top_plane"],
            scope["ball_end_plane"],""")

# --- measure notes ---
rep('"（灯杆是 0.26 米长、r 0.028 的带盖管，主轴即中线），过掌点 C = 腕 + (0, 0, -0.05)"',
    '"（灯杆是 0.26 米长、r 0.016 的带盖管，主轴即中线），过掌点 C = 腕 + (0, 0, -0.05)"')
rep('"轴线的轴点（设计 +0.3395 / q 3.680 / z 0.3358），灯笼球端沿最大径向 %.4f 米"',
    '"轴线的轴点（设计 +0.3444 / q 3.706 / z 0.3310），灯笼球端沿最大径向 %.4f 米"')

# --- fail warning text (handheld) ---
rep('"最大径向须 < 0.105（设计 0.0391）、灯笼球端离袖筒端盖平面须 > 0（设计 +0.3395）、"',
    '"最大径向须 < 0.105（设计 0.0271）、灯笼球顶离袖筒端盖平面须 > 0（设计 +0.2574）、灯笼球端离袖筒端盖平面须 > 0（设计 +0.3444）、"')
rep('"灯笼球端须在保暖裤面外（q > 1，设计 3.680）、灯笼球端 z 须 ≈ 0.3358。"',
    '"灯笼球端须在保暖裤面外（q > 1，设计 3.706）、灯笼球端 z 须 ≈ 0.3310。"')

# --- checklist 4.4 crystal text ---
rep('f.write("注：凸起值是贴片顶点离宿主表面的最远点。金冰晶纹是中心金球+5 根 72° 放射金条做法"',
    'f.write("注：凸起值是贴片顶点离宿主表面的最远点。金冰晶纹是中心金球+4 根 45°/135° X 形双斜金条做法"')
rep('"（每朵 1 个中心金球 r 0.010、球心离毛衣面 0.011、前沿浮雕 0.019 + 5 根金条 0.020×0.007×0.006、"',
    '"（每朵 1 个中心金球 r 0.010、球心离毛衣面 0.011、前沿浮雕 0.019 + 4 根金条 0.020×0.007×0.006、"')

# --- checklist 4.7 numbers + ball top plane ---
rep('f.write("  灯杆顶沿最大径向 %.4f 米（设计 0.0391，要求 < 0.105 袖筒壁）：%s；"\n                "灯笼球端离袖筒端盖平面 %.4f 米（设计 +0.3395，要求 > 0）：%s；"\n                "灯笼球端离保暖裤面椭圆归一化值 %.4f（设计 3.680，>1 即在保暖裤面外）：%s；"\n                "灯笼球端 z %.4f 米（设计 0.3358）；灯笼球端沿最大径向 %.4f 米（观察值）\\n" % (\n                    bc["scope_top_rim_radial"],\n                    verdict(bc["scope_top_rim_radial"] < 0.105),\n                    bc["ball_end_plane"],',
    'f.write("  灯杆顶沿最大径向 %.4f 米（设计 0.0271，要求 < 0.105 袖筒壁）：%s；"\n                "灯笼球顶离袖筒端盖平面 %.4f 米（设计 +0.2574，要求 > 0）：%s；"\n                "灯笼球端离袖筒端盖平面 %.4f 米（设计 +0.3444，要求 > 0）：%s；"\n                "灯笼球端离保暖裤面椭圆归一化值 %.4f（设计 3.706，>1 即在保暖裤面外）：%s；"\n                "灯笼球端 z %.4f 米（设计 0.3310）；灯笼球端沿最大径向 %.4f 米（观察值）\\n" % (\n                    bc["scope_top_rim_radial"],\n                    verdict(bc["scope_top_rim_radial"] < 0.105),\n                    bc["ball_top_plane"],\n                    verdict(bc["ball_top_plane"] > 0.0),\n                    bc["ball_end_plane"],')

with open(P, "w", encoding="utf-8") as f:
    f.write(t)
print("OK")
