#!/usr/bin/env python3
"""Structural patch part 2 for 095-qa.py: flame/fork warnings and
checklist text (sections 1/2/4.3/4.4/4.7/4.9), CLOSED_SOLIDS, attach labels.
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
    i = text.index(start)
    j = text.index(end, i)
    return text[:i] + new + text[j:]


with open(PATH, encoding="utf-8") as f:
    t = f.read()

# ---------------------------------------------------------------- CLOSED_SOLIDS
t = rep(t,
        "# Closed solids by construction (sphere / box / capped tube / wedge /\n"
        "# closed pleat fin / closed side stripe / flame ball (sphere) /\n"
        "# flame bar (box) / fork tube + ball (capped tubes)): boundary\n"
        "# edges must be 0. Everything else is an open tube / arc panel by\n"
        "# design, where boundary edges are expected. This build has NO flat\n"
        "# make_disc patches (094 design.md: no flat discs), so FLAT_PATCHES\n"
        "# is empty and every garment part runs fix_normals at build time.\n"
        "# The pleat fins and side stripes are closed thin solids, so they\n"
        "# ARE closed solids, not flat patches. The gold fork top ring is\n"
        "# an open tube (caps=False), so it is NOT a closed solid.\n"
        "CLOSED_SOLIDS = (\"TerracottaBootSole\", \"GoldBeltBuckle\",\n"
        "                 \"GoldFlameBall\", \"GoldFlameTongue\",\n"
        "                 \"TerracottaPleat\", \"TerracottaSleeve\",\n"
        "                 \"NavyGlove\", \"TerracottaBeanieDome\",\n"
        "                 \"GoldEarring\", \"HairStreak\", \"GoldBootBuckle\",\n"
        "                 \"GoldSideStripe\", \"TerracottaBootShell\",\n"
        "                 \"SteelForkRod\", \"MarshmallowBallBig\", \"GoldForkTip\")",
        "# Closed solids by construction (sphere / box / capped tube / wedge /\n"
        "# closed pleat fin / closed side stripe / flame cone (4 tris + base\n"
        "# quad) / flame ball (sphere) / flame tongue (box) / fork rod\n"
        "# (capped tube) / marshmallow balls (spheres) / fork tip (cone)):\n"
        "# boundary edges must be 0. Everything else is an open tube / arc\n"
        "# panel by design, where boundary edges are expected. This build has\n"
        "# NO flat make_disc patches (094 design.md: no flat discs), so\n"
        "# FLAT_PATCHES is empty and every garment part runs fix_normals at\n"
        "# build time. The pleat fins and side stripes are closed thin solids,\n"
        "# so they ARE closed solids, not flat patches.\n"
        "CLOSED_SOLIDS = (\"TerracottaBootSole\", \"GoldBeltBuckle\",\n"
        "                 \"GoldFlameCone\", \"GoldFlameBall\", \"GoldFlameTongue\",\n"
        "                 \"TerracottaPleat\", \"TerracottaSleeve\",\n"
        "                 \"NavyGlove\", \"TerracottaBeanieDome\",\n"
        "                 \"GoldEarring\", \"HairStreak\", \"GoldBootBuckle\",\n"
        "                 \"GoldSideStripe\", \"TerracottaBootShell\",\n"
        "                 \"SteelForkRod\", \"MarshmallowBallBig\",\n"
        "                 \"MarshmallowBallSmall\", \"GoldForkTip\")")

# ---------------------------------------------------------------- ATTACH_LIMITS comment
t = rep(t,
        '        ("flame_", 0.005),         # flame ball/bar back face ~0.001-0.004 off sweater (062)\n',
        '        ("flame_", 0.005),         # flame cone base 0.002 / ball back 0.000 / tongue back 0.002 off sweater (062)\n')

# ---------------------------------------------------------------- flame warnings
t = block(t,
          '    flame_ok_all = all(protrusions[n]["ok"] for n in FLAME_PARTS)',
          '    warnings.append(\n        "beanie_brim_pompom:',
          '    flame_ok_all = all(protrusions[n]["ok"] for n in FLAME_PARTS)\n'
          '    if flame_ok_all:\n'
          '        warnings.append(\n'
          '            "flame: 金火焰纹×5 是金锥+金球+双斜舌做法（每朵 1 个金锥底 r 0.011、"\n'
          '            "高 0.026、前沿浮雕 0.028 + 1 个锥底金球 r 0.008、球心离毛衣面 0.008、前沿浮雕 0.016 "\n'
          '            "+ 2 根 ±25° 斜舌金条 0.016×0.007×0.006、中心离焰心横向 0.014、前沿浮雕 0.008，"\n'
          '            "全线首次，按 SWEATER_RINGS 摆位：金锥底 0.002 贴毛衣面、金球后沿贴毛衣面、斜舌金条后沿 "\n'
          '            "0.002 贴毛衣面，透过陶土红长款大衣开襟看是米白底金色小火焰）：实测金锥外露面网格 "\n'
          '            "%.4f-%.4f 米、理想锥面解析值 %.4f-%.4f 米（要求解析值 0.020-0.034、网格值与解析值之差 "\n'
          '            "≤ 0.0095，差值是 16 段毛衣筒的刻面矢高）；金球外露面网格 %.4f-%.4f 米、理想锥面解析值 "\n'
          '            "%.4f-%.4f 米（要求解析值 0.005-0.024、网格值与解析值之差 ≤ 0.0095）；斜舌金条外露面网格 "\n'
          '            "%.4f-%.4f 米、理想锥面解析值 %.4f-%.4f 米（要求解析值 0.005-0.014、网格值与解析值之差 "\n'
          '            "≤ 0.0095）；金锥离米白内层最近（理想锥面解析值）%.4f-%.4f 米（锥底贴内层、已附着，要求 "\n'
          '            "≤ 0.005），金球离米白内层最近（理想锥面解析值）%.4f-%.4f 米（金球后沿贴内层、已附着，要求 "\n'
          '            "≤ 0.003），斜舌金条离米白内层最近（理想锥面解析值）%.4f-%.4f 米（后沿 0.002 贴内层、已附着，"\n'
          '            "要求 ≤ 0.005，即设计 0.002 + 0.003 裕量；"\n'
          '            "网格值金锥 %.4f-%.4f、金球 %.4f-%.4f、斜舌金条 %.4f-%.4f 米，含 16 段毛衣筒刻面矢高——刻面矢高，不是漂浮，"\n'
          '            "见第 4.4 节）；金火焰纹位置 %s。金球是 6 段球面，球面无顶点正对法向，网格外露面读作"\n'
          '            "低于设计前沿 0.016；金锥顶是单顶点，解析值即设计前沿 0.028；本单不判形状，只核浮雕与位置。" % (\n'
          '                min(protrusions[n]["lift"] for n in FLAME_CONES),\n'
          '                max(protrusions[n]["lift"] for n in FLAME_CONES),\n'
          '                min(protrusions[n]["analytic"] for n in FLAME_CONES),\n'
          '                max(protrusions[n]["analytic"] for n in FLAME_CONES),\n'
          '                min(protrusions[n]["lift"] for n in FLAME_BALLS),\n'
          '                max(protrusions[n]["lift"] for n in FLAME_BALLS),\n'
          '                min(protrusions[n]["analytic"] for n in FLAME_BALLS),\n'
          '                max(protrusions[n]["analytic"] for n in FLAME_BALLS),\n'
          '                min(protrusions[n]["lift"] for n in FLAME_TONGUES),\n'
          '                max(protrusions[n]["lift"] for n in FLAME_TONGUES),\n'
          '                min(protrusions[n]["analytic"] for n in FLAME_TONGUES),\n'
          '                max(protrusions[n]["analytic"] for n in FLAME_TONGUES),\n'
          '                min(flame_vs_turtleneck[n] for n in FLAME_CONES),\n'
          '                max(flame_vs_turtleneck[n] for n in FLAME_CONES),\n'
          '                min(flame_vs_turtleneck[n] for n in FLAME_BALLS),\n'
          '                max(flame_vs_turtleneck[n] for n in FLAME_BALLS),\n'
          '                min(flame_vs_turtleneck[n] for n in FLAME_TONGUES),\n'
          '                max(flame_vs_turtleneck[n] for n in FLAME_TONGUES),\n'
          '                min(protrusions[n]["vs_fleece_min"] for n in FLAME_CONES),\n'
          '                max(protrusions[n]["vs_fleece_min"] for n in FLAME_CONES),\n'
          '                min(protrusions[n]["vs_fleece_min"] for n in FLAME_BALLS),\n'
          '                max(protrusions[n]["vs_fleece_min"] for n in FLAME_BALLS),\n'
          '                min(protrusions[n]["vs_fleece_min"] for n in FLAME_TONGUES),\n'
          '                max(protrusions[n]["vs_fleece_min"] for n in FLAME_TONGUES),\n'
          '                "、".join("%s %.1f°/z %.2f" % (\n'
          '                    n, flame_pos[n]["angle_deg"], flame_pos[n]["centre"][2])\n'
          '                    for n in flame_pos)))\n'
          '    else:\n'
          '        warnings.append(\n'
          '            "[硬检查不通过] flame_not_attached_to_turtleneck: 金火焰纹×5 是金锥+金球+双斜舌"\n'
          '            "做法（每朵 1 个金锥底 r 0.011、高 0.026、前沿浮雕 0.028 + 1 个锥底金球 r 0.008、"\n'
          '            "球心离毛衣面 0.008、前沿浮雕 0.016 + 2 根 ±25° 斜舌金条 0.016×0.007×0.006、"\n'
          '            "中心离焰心横向 0.014、前沿浮雕 0.008，按 SWEATER_RINGS 摆位：金锥底 0.002 贴毛衣面、"\n'
          '            "金球后沿贴毛衣面、斜舌金条后沿 0.002 贴毛衣面），但实测未过：金锥离米白内层网格最远 "\n'
          '            "%.4f–%.4f 米（外露面）、最近（理想锥面解析值）%.4f–%.4f 米（锥底须贴内层、要求最近 "\n'
          '            "≤ 0.005，网格值 %.4f–%.4f 米）；金球离米白内层网格最远 %.4f–%.4f 米（外露面）、最近"\n'
          '            "（理想锥面解析值）%.4f–%.4f 米（后沿须贴内层、要求最近 ≤ 0.003，网格值 %.4f–%.4f 米）；"\n'
          '            "斜舌金条离米白内层网格最远 %.4f–%.4f 米（外露面）、最近"\n'
          '            "（理想锥面解析值）%.4f–%.4f 米（后沿须贴内层、要求最近 ≤ 0.005，即设计 0.002 + 0.003 裕量，网格值 %.4f–%.4f 米）；"\n'
          '            "理想锥面解析值金锥 %.4f–%.4f 米（要求 0.020–0.034）、金球 %.4f–%.4f 米（要求 "\n'
          '            "0.005–0.024）、斜舌金条 %.4f–%.4f 米（要求 0.005–0.014），网格值与解析值之差 ≤ 0.0095。金火焰纹在 1024 效果图上读作毛衣前金色小"\n'
          '            "火焰；本单不判形状，只核浮雕与位置。" % (\n'
          '                min(protrusions[n]["lift"] for n in FLAME_CONES),\n'
          '                max(protrusions[n]["lift"] for n in FLAME_CONES),\n'
          '                min(flame_vs_turtleneck[n] for n in FLAME_CONES),\n'
          '                max(flame_vs_turtleneck[n] for n in FLAME_CONES),\n'
          '                min(protrusions[n]["vs_fleece_min"] for n in FLAME_CONES),\n'
          '                max(protrusions[n]["vs_fleece_min"] for n in FLAME_CONES),\n'
          '                min(protrusions[n]["lift"] for n in FLAME_BALLS),\n'
          '                max(protrusions[n]["lift"] for n in FLAME_BALLS),\n'
          '                min(flame_vs_turtleneck[n] for n in FLAME_BALLS),\n'
          '                max(flame_vs_turtleneck[n] for n in FLAME_BALLS),\n'
          '                min(protrusions[n]["vs_fleece_min"] for n in FLAME_BALLS),\n'
          '                max(protrusions[n]["vs_fleece_min"] for n in FLAME_BALLS),\n'
          '                min(protrusions[n]["lift"] for n in FLAME_TONGUES),\n'
          '                max(protrusions[n]["lift"] for n in FLAME_TONGUES),\n'
          '                min(flame_vs_turtleneck[n] for n in FLAME_TONGUES),\n'
          '                max(flame_vs_turtleneck[n] for n in FLAME_TONGUES),\n'
          '                min(protrusions[n]["vs_fleece_min"] for n in FLAME_TONGUES),\n'
          '                max(protrusions[n]["vs_fleece_min"] for n in FLAME_TONGUES),\n'
          '                min(protrusions[n]["analytic"] for n in FLAME_CONES),\n'
          '                max(protrusions[n]["analytic"] for n in FLAME_CONES),\n'
          '                min(protrusions[n]["analytic"] for n in FLAME_BALLS),\n'
          '                max(protrusions[n]["analytic"] for n in FLAME_BALLS),\n'
          '                min(protrusions[n]["analytic"] for n in FLAME_TONGUES),\n'
          '                max(protrusions[n]["analytic"] for n in FLAME_TONGUES)))\n')

# ---------------------------------------------------------------- fork warnings
t = rep(t,
        '        "fork_held_in_palm: 烤棉花糖叉（第三十一种手持物，054 卷轴握持几何改 086 冰壶刷头下伸做法、"\n'
        '        "钢灰叉杆 r 0.016，t -0.04..+0.22，棉花糖小球在近端 t -0.04..-0.025、冰蓝棉花糖大球 r 0.045，"\n'
        '        "中心 t +0.26、金叉尖在棉花糖大球下方 t +0.31）：叉杆中线穿掌心椭球 q 最小 %.4f"',
        '        "fork_held_in_palm: 烤棉花糖叉（第三十一种手持物，054 卷轴握持几何改 086 冰壶刷头下伸做法、"\n'
        '        "钢灰叉杆 r 0.012，t -0.04..+0.22，雪白棉花糖大球 r 0.018，中心 t +0.26、雪白棉花糖小球 r 0.013，"\n'
        '        "中心 t +0.305、金叉尖锥底 r 0.008、高 0.020 在远端 t +0.318..+0.338）：叉杆中线穿掌心椭球 q 最小 %.4f"')
t = rep(t,
        '        "（要求 ≥ 0.005）；叉杆顶沿最大径向 %.4f 米（设计 0.0231，要求 < 0.105 袖筒壁）、棉花糖大球顶"\n'
        '        "离袖筒端盖平面 %.4f 米（设计 +0.2835，要求 > 0）、棉花糖大球端离袖筒端盖平面 %.4f 米"\n'
        '        "（设计 +0.3763，要求 > 0）、棉花糖大球端离保暖裤面椭圆归一化值 %.4f"\n'
        '        "（设计 3.887，>1 即在保暖裤面外）、棉花糖大球端 z %.4f 米（设计 0.2992）；叉杆轴向与"',
        '        "（要求 ≥ 0.005）；叉杆顶沿最大径向 %.4f 米（设计 0.0231，要求 < 0.105 袖筒壁）、棉花糖大球顶"\n'
        '        "离袖筒端盖平面 %.4f 米（设计 +0.2835，要求 > 0）、叉尖远端离袖筒端盖平面 %.4f 米"\n'
        '        "（设计 +0.3763，要求 > 0）、叉尖远端离保暖裤面椭圆归一化值 %.4f"\n'
        '        "（设计 3.887，>1 即在保暖裤面外）、叉尖远端 z %.4f 米（设计 0.2992）；叉杆轴向与"')
t = rep(t,
        '            scope["ball_top_plane"],\n'
        '            scope["ball_end_plane"],\n'
        '            scope["ball_end_trousers_q"],\n'
        '            scope["ball_end_z"],',
        '            scope["ball_top_plane"],\n'
        '            scope["tip_end_plane"],\n'
        '            scope["tip_end_trousers_q"],\n'
        '            scope["tip_end_z"],')
t = rep(t,
        '        "fork_measure_notes: 烤棉花糖叉量法说明（1 项）：① 叉杆轴线由实测叉杆网格 PCA 恢复"\n'
        '        "（叉杆是 0.26 米长、r 0.016 的带盖管，主轴即中线），过掌点 C = 腕 + (0, 0, -0.05)"',
        '        "fork_measure_notes: 烤棉花糖叉量法说明（1 项）：① 叉杆轴线由实测叉杆网格 PCA 恢复"\n'
        '        "（叉杆是 0.26 米长、r 0.012 的带盖管，主轴即中线），过掌点 C = 腕 + (0, 0, -0.05)"')
t = rep(t,
        '        "无视觉缺陷，不作不通过项（065 同款量法修正）。③ 棉花糖大球端是实测棉花糖大球网格最远端盖沿"\n'
        '        "轴线的轴点（设计 +0.3763 / q 3.887 / z 0.2992），棉花糖大球端沿最大径向 %.4f 米"\n'
        '        "（观察值：棉花糖大球挂在袖口之下、离袖筒壁较远，不按 0.105 袖筒壁考核）。" % (\n'
        '            scope["pass_point_c_off_axis"],\n'
        '            scope["scope_top_vs_sleeve_plane"],\n'
        '            min(scope["scope_vs_sleeve_min"]),\n'
        '            scope["ball_end_rim_radial"]))',
        '        "无视觉缺陷，不作不通过项（065 同款量法修正）。③ 叉尖远端是实测金叉尖锥网格最远端（锥顶）沿"\n'
        '        "轴线的轴点（设计 +0.3763 / q 3.887 / z 0.2992），叉尖远端沿最大径向 %.4f 米"\n'
        '        "（观察值：叉尖挂在袖口之下、离袖筒壁较远，不按 0.105 袖筒壁考核）。" % (\n'
        '            scope["pass_point_c_off_axis"],\n'
        '            scope["scope_top_vs_sleeve_plane"],\n'
        '            min(scope["scope_vs_sleeve_min"]),\n'
        '            scope["tip_end_rim_radial"]))')
t = rep(t,
        '            "棉花糖大球端离袖筒端盖平面 %s 米，棉花糖大球端离保暖裤面 q %s，棉花糖大球端 z %s 米，见第 4.7 节）："\n'
        '            "叉杆中线须穿掌（q 0.0294、掌内段 0.1350 米），叉杆与掌内区间重叠须 > 0.05"\n'
        '            "（设计 0.0585），叉杆顶端离袖筒端盖平面余量须 > 0.01（设计 +0.0108），叉杆顶沿"\n'
        '            "最大径向须 < 0.105（设计 0.0231）、棉花糖大球顶离袖筒端盖平面须 > 0（设计 +0.2835）、棉花糖大球端离袖筒端盖平面须 > 0（设计 +0.3763）、"\n'
        '            "棉花糖大球端须在保暖裤面外（q > 1，设计 3.887）、棉花糖大球端 z 须 ≈ 0.2992。"\n'
        '            % (\n'
        '                scope_check["q_min"],\n'
        '                scope_check["inside_length"],\n'
        '                scope_check["scope_overlap_with_palm"],\n'
        '                scope_check["scope_top_vs_sleeve_plane"],\n'
        '                scope_check["scope_top_rim_radial"],\n'
        '                scope_check["ball_end_plane"],\n'
        '                scope_check["ball_end_trousers_q"],\n'
        '                scope_check["ball_end_z"]))',
        '            "叉尖远端离袖筒端盖平面 %s 米，叉尖远端离保暖裤面 q %s，叉尖远端 z %s 米，见第 4.7 节）："\n'
        '            "叉杆中线须穿掌（q 0.0294、掌内段 0.1350 米），叉杆与掌内区间重叠须 > 0.05"\n'
        '            "（设计 0.0585），叉杆顶端离袖筒端盖平面余量须 > 0.01（设计 +0.0108），叉杆顶沿"\n'
        '            "最大径向须 < 0.105（设计 0.0231）、棉花糖大球顶离袖筒端盖平面须 > 0（设计 +0.2835）、叉尖远端离袖筒端盖平面须 > 0（设计 +0.3763）、"\n'
        '            "叉尖远端须在保暖裤面外（q > 1，设计 3.887）、叉尖远端 z 须 ≈ 0.2992。"\n'
        '            % (\n'
        '                scope_check["q_min"],\n'
        '                scope_check["inside_length"],\n'
        '                scope_check["scope_overlap_with_palm"],\n'
        '                scope_check["scope_top_vs_sleeve_plane"],\n'
        '                scope_check["scope_top_rim_radial"],\n'
        '                scope_check["tip_end_plane"],\n'
        '                scope_check["tip_end_trousers_q"],\n'
        '                scope_check["tip_end_z"]))')
t = rep(t, '    print("QA_STAR %s" % flame_pos)',
        '    print("QA_FLAME %s" % flame_pos)')

# ---------------------------------------------------------------- attach labels
t = rep(t, '"藏青叉杆 / 陶土红长袖右', '"钢灰叉杆 / 陶土红长袖右')
t = rep(t, '"藏青叉杆 / 米白袖口右', '"钢灰叉杆 / 米白袖口右')
t = rep(t, '"藏青烤棉花糖叉棉花糖大球 / 陶土红长袖右',
        '"棉花糖大球 / 陶土红长袖右')
t = rep(t, '"藏青烤棉花糖叉棉花糖大球 / 米白袖口右',
        '"棉花糖大球 / 米白袖口右')
t = rep(t,
        '        f.write("  注：金火焰纹件 vs 米白高领毛衣内层网格最小 %.4f–%.4f 米（理想锥面解析值"\n'
        '                " %.4f–%.4f 米，网格值含 16 段毛衣筒刻面矢高）是金球后沿贴内层、"\n'
        '                "金条后沿贴内层（见第 4.4 节与第 7 节）；"',
        '        f.write("  注：金火焰纹件 vs 米白高领毛衣内层网格最小 %.4f–%.4f 米（理想锥面解析值"\n'
        '                " %.4f–%.4f 米，网格值含 16 段毛衣筒刻面矢高）是金锥底贴内层、金球后沿贴内层、"\n'
        '                "斜舌金条后沿贴内层（见第 4.4 节与第 7 节）；"')

# ---------------------------------------------------------------- checklist 4.4
t = rep(t,
        '        f.write("注：凸起值是贴片顶点离宿主表面的最远点。金火焰纹是中心金球+4 根 45°/135° X 形双斜金条做法"\n'
        '                "（每朵 1 个中心金球 r 0.010、球心离毛衣面 0.011、前沿浮雕 0.019 + 4 根金条 0.020×0.007×0.006、"\n'
        '                "中心离焰心 0.014、前沿浮雕 0.010、后沿 0.004）：按毛衣环摆位、"',
        '        f.write("注：凸起值是贴片顶点离宿主表面的最远点。金火焰纹是金锥+金球+双斜舌做法"\n'
        '                "（每朵 1 个金锥底 r 0.011、高 0.026、前沿浮雕 0.028 + 1 个锥底金球 r 0.008、球心离毛衣面 0.008、"\n'
        '                "前沿浮雕 0.016 + 2 根 ±25° 斜舌金条 0.016×0.007×0.006、中心离焰心横向 0.014、前沿浮雕 0.008、后沿 0.002）：按毛衣环摆位、"')
t = rep(t,
        '        write_protrude(f, "金火焰纹 ×30 件（5 朵×（1 中心金球 + 5 金条），金球前沿 0.019、金条前沿 0.010，要求解析值 0.005–0.024）",\n'
        '                       FLAME_PARTS)',
        '        write_protrude(f, "金火焰纹 ×20 件（5 朵×（1 金锥 + 1 金球 + 2 斜舌金条），金锥前沿 0.028（要求解析值 0.020–0.034）、金球前沿 0.016（要求解析值 0.005–0.024）、斜舌金条前沿 0.008（要求解析值 0.005–0.014）",\n'
        '                       FLAME_PARTS)')

# ---------------------------------------------------------------- checklist 4.7
t = rep(t,
        '        f.write("  叉杆顶沿最大径向 %.4f 米（设计 0.0231，要求 < 0.105 袖筒壁）：%s；"\n'
        '                "棉花糖大球顶离袖筒端盖平面 %.4f 米（设计 +0.2835，要求 > 0）：%s；"\n'
        '                "棉花糖大球端离袖筒端盖平面 %.4f 米（设计 +0.3763，要求 > 0）：%s；"\n'
        '                "棉花糖大球端离保暖裤面椭圆归一化值 %.4f（设计 3.887，>1 即在保暖裤面外）：%s；"\n'
        '                "棉花糖大球端 z %.4f 米（设计 0.2992）；棉花糖大球端沿最大径向 %.4f 米（观察值）\\n" % (\n'
        '                    bc["scope_top_rim_radial"],\n'
        '                    verdict(bc["scope_top_rim_radial"] < 0.105),\n'
        '                    bc["ball_top_plane"],\n'
        '                    verdict(bc["ball_top_plane"] > 0.0),\n'
        '                    bc["ball_end_plane"],\n'
        '                    verdict(bc["ball_end_plane"] > 0.0),\n'
        '                    bc["ball_end_trousers_q"],\n'
        '                    verdict(bc["ball_end_trousers_q"] > 1.0),\n'
        '                    bc["ball_end_z"],\n'
        '                    bc["ball_end_rim_radial"]))',
        '        f.write("  叉杆顶沿最大径向 %.4f 米（设计 0.0231，要求 < 0.105 袖筒壁）：%s；"\n'
        '                "棉花糖大球顶离袖筒端盖平面 %.4f 米（设计 +0.2835，要求 > 0）：%s；"\n'
        '                "叉尖远端离袖筒端盖平面 %.4f 米（设计 +0.3763，要求 > 0）：%s；"\n'
        '                "叉尖远端离保暖裤面椭圆归一化值 %.4f（设计 3.887，>1 即在保暖裤面外）：%s；"\n'
        '                "叉尖远端 z %.4f 米（设计 0.2992）；叉尖远端沿最大径向 %.4f 米（观察值）\\n" % (\n'
        '                    bc["scope_top_rim_radial"],\n'
        '                    verdict(bc["scope_top_rim_radial"] < 0.105),\n'
        '                    bc["ball_top_plane"],\n'
        '                    verdict(bc["ball_top_plane"] > 0.0),\n'
        '                    bc["tip_end_plane"],\n'
        '                    verdict(bc["tip_end_plane"] > 0.0),\n'
        '                    bc["tip_end_trousers_q"],\n'
        '                    verdict(bc["tip_end_trousers_q"] > 1.0),\n'
        '                    bc["tip_end_z"],\n'
        '                    bc["tip_end_rim_radial"]))')

# ---------------------------------------------------------------- checklist 1/2
t = rep(t,
        '        f.write("- 闭合实体（球/盒/带盖管/楔形/褶裥片/裤侧条/金火焰纹球/金火焰纹条/叉杆/棉花糖大球/圆顶/耳钉/挑染："\n'
        '                "靴底楔、腰扣、金火焰纹球、金火焰纹条、褶裥片、长袖、手套、叉杆、棉花糖大球、圆顶、耳钉、"\n'
        '                "挑染、靴筒、靴扣、裤侧条）"\n'
        '                "边界边：%d，%s\\n" % (closed_boundary, verdict(closed_boundary == 0)))',
        '        f.write("- 闭合实体（球/盒/带盖管/楔形/褶裥片/裤侧条/金火焰纹锥/金火焰纹球/金火焰纹舌/叉杆/棉花糖球/叉尖/圆顶/耳钉/挑染："\n'
        '                "靴底楔、腰扣、金火焰纹锥、金火焰纹球、金火焰纹舌、褶裥片、长袖、手套、叉杆、棉花糖大球、棉花糖小球、叉尖、圆顶、耳钉、"\n'
        '                "挑染、靴筒、靴扣、裤侧条）"\n'
        '                "边界边：%d，%s\\n" % (closed_boundary, verdict(closed_boundary == 0)))')
t = rep(t,
        '        f.write("- 边界边合计 %d，全部来自开口管/弧面片（米白高领毛衣内层、"\n'
        '                "领口环、陶土红长款大衣、藏青腰带、米白袖口、藏青保暖裤、米白帽边、棉花糖小球、金叉尖）："\n'
        '                "开口管/弧面片按构造有边界边，属设计形态，不在此项判定。\\n" % tot["boundary_edges"])',
        '        f.write("- 边界边合计 %d，全部来自开口管/弧面片（米白高领毛衣内层、"\n'
        '                "领口环、陶土红长款大衣、藏青腰带、米白袖口、藏青保暖裤、米白帽边）："\n'
        '                "开口管/弧面片按构造有边界边，属设计形态，不在此项判定。\\n" % tot["boundary_edges"])')
t = rep(t,
        '            f.write("- 米白高领毛衣内层、陶土红长款大衣、褶裥片、长袖、袖口、藏青保暖裤、"\n'
        '                    "裤侧条、靴筒、靴底楔、圆顶、手套、叉杆与棉花糖大球/小球/叉尖：实体倒置面 0（build_094 "',
        '            f.write("- 米白高领毛衣内层、陶土红长款大衣、褶裥片、长袖、袖口、藏青保暖裤、"\n'
        '                    "裤侧条、靴筒、靴底楔、圆顶、手套、金火焰纹锥/球/舌、叉杆与棉花糖大球/小球/叉尖：实体倒置面 0（build_094 "')

with open(PATH, "w", encoding="utf-8") as f:
    f.write(t)
print("patched 095-qa.py part 2, %d chars" % len(t))
