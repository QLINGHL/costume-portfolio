#!/usr/bin/env python3
"""Adapt 093 QA scripts (092 ice sculpture) into 095 QA scripts (094 fireside).

Mechanical pass only: names, colours, counts, design constants.
Structural blocks (flame motif loop, fork section, DESIGN_MATS values,
flame/fork warning text) are rewritten afterwards by patch_095.py.
"""
import os

SRC_DIR = os.path.expanduser(
    "~/workspace/costume-portfolio/scenes/093-winter-ice-sculpture-qa")
DST_DIR = os.path.expanduser(
    "~/workspace/costume-portfolio/scenes/095-winter-fireside-qa")
os.makedirs(DST_DIR, exist_ok=True)

# (old, new) in order. Longer / more specific first.
REPL = [
    ("winter-ice-sculpture", "winter-fireside"),
    ("Winter Ice Sculpture", "Winter Fireside"),
    ("冬日冰雕展套装", "冬日壁炉夜话套装"),
    ("ice-sculpture", "fireside"),
    ("GoldIceCrystalBall", "GoldFlameBall"),
    ("GoldIceCrystalBar", "GoldFlameTongue"),
    ("SteelLanternRod", "SteelForkRod"),
    ("IceBlueLanternBall", "MarshmallowBallBig"),
    ("GoldLanternTopRing", "MarshmallowBallSmall"),
    ("GoldLanternFinial", "GoldForkTip"),
    ("092", "094"),
    ("093", "095"),
    ("Sapphire", "Terracotta"),
    ("SnowWhite", "Cream"),
    ("Snow", "Cream"),
    ("CRYSTAL_", "FLAME_"),
    ("Crystal", "Flame"),
    ("crystal", "flame"),
    ("LANTERN", "FORK"),
    ("Lantern", "Fork"),
    ("lantern", "fork"),
    ("宝石蓝", "陶土红"),
    ("雪白", "米白"),
    ("冰灯灯杆", "叉杆"),
    ("冰灯", "烤棉花糖叉"),
    ("灯杆", "叉杆"),
    ("灯笼球", "棉花糖大球"),
    ("金灯顶环", "棉花糖小球"),
    ("灯顶环", "小球"),
    ("灯坠", "叉尖"),
    ("冰晶", "火焰"),
    ("晶心", "焰心"),
    ("小 X 晶", "小火焰"),
    ("冰雕展", "壁炉夜话"),
    ("第三十种", "第三十一种"),
    ("1079", "1039"),
    ("280", "304"),
    ("799", "735"),
    ("0.2574", "0.2835"),
    ("0.3444", "0.3763"),
    ("3.706", "3.887"),
    ("0.3310", "0.2992"),
    ("0.0271", "0.0231"),
]

for src_name, dst_name in (("093-qa.py", "095-qa.py"),
                           ("093-compose-sheet.py", "095-compose-sheet.py")):
    with open(os.path.join(SRC_DIR, src_name), encoding="utf-8") as f:
        text = f.read()
    for old, new in REPL:
        text = text.replace(old, new)
    with open(os.path.join(DST_DIR, dst_name), "w", encoding="utf-8") as f:
        f.write(text)
    print("wrote", dst_name, len(text), "chars")

# Report suspicious leftovers in the adapted qa.py
qa = os.path.join(DST_DIR, "095-qa.py")
with open(qa, encoding="utf-8") as f:
    lines = f.read().splitlines()
for pat in ("092", "093", "Sapphire", "Snow", "Lantern", "lantern", "Crystal",
            "crystal", "IceBlue", "ice-sculpture", "1079", "冰晶", "冰灯",
            "灯笼", "灯杆", "宝石蓝", "雪白", "0.2574", "0.3444", "3.706",
            "0.3310", "0.0271"):
    hits = [i + 1 for i, l in enumerate(lines) if pat in l]
    if hits:
        print("LEFTOVER %-12s lines %s" % (pat, hits[:12]))
