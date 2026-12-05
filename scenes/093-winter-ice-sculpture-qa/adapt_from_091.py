#!/usr/bin/env python3
"""Adapt 091 QA scripts (090 stargazing) into 093 QA scripts (092 ice sculpture)."""
import os
import re

SRC_DIR = os.path.expanduser("~/workspace/costume-portfolio/scenes/091-winter-stargazing-qa")
DST_DIR = os.path.expanduser("~/workspace/costume-portfolio/scenes/093-winter-ice-sculpture-qa")
os.makedirs(DST_DIR, exist_ok=True)

# (old, new) in order. Longer / more specific first.
REPL = [
    ("winter-stargazing", "winter-ice-sculpture"),
    ("Winter Stargazing", "Winter Ice Sculpture"),
    ("冬日星空观测套装", "冬日冰雕展套装"),
    ("stargazing", "ice-sculpture"),
    ("090", "092"),
    ("091", "093"),
    ("GoldStarBall", "GoldIceCrystalBall"),
    ("GoldStarRay", "GoldIceCrystalBar"),
    ("NavyTelescopeTube", "SteelLanternRod"),
    ("NavyTelescopeBell", "IceBlueLanternBall"),
    ("GoldObjectiveRing", "GoldLanternTopRing"),
    ("GoldEyepieceRing", "GoldLanternFinial"),
    ("Violet", "Sapphire"),
    ("深紫罗兰", "宝石蓝"),
    ("TELESCOPE", "LANTERN"),
    ("Telescope", "Lantern"),
    ("telescope", "lantern"),
    ("five-point stars", "X-shaped crystals"),
    ("STAR_", "CRYSTAL_"),
    ("Star", "Crystal"),
    ("star", "crystal"),
    ("BELL", "BALL"),
    ("Bell", "Ball"),
    ("bell", "ball"),
    ("SCOPE_", "LANTERN_"),
    ("小星星", "小 X 晶"),
    ("金星星纹", "金冰晶纹"),
    ("星星", "冰晶"),
    ("星心", "晶心"),
    ("星纹", "冰晶纹"),
    ("望远镜", "冰灯"),
    ("物镜筒", "灯笼球"),
    ("物镜环", "灯顶环"),
    ("金目镜环", "金灯坠"),
    ("目镜环", "灯坠"),
    ("镜筒", "灯杆"),
    ("镜环", "灯环"),
    ("第二十九种", "第三十种"),
    ("1099", "1079"),
    ("272", "280"),
    ("827", "799"),
    ("handheld_scope", "handheld_lantern"),
    ("scope_held_in_palm", "lantern_held_in_palm"),
    ("scope_measure_notes", "lantern_measure_notes"),
]

for src_name, dst_name in (("091-qa.py", "093-qa.py"),
                           ("091-compose-sheet.py", "093-compose-sheet.py")):
    with open(os.path.join(SRC_DIR, src_name), encoding="utf-8") as f:
        text = f.read()
    for old, new in REPL:
        text = text.replace(old, new)
    with open(os.path.join(DST_DIR, dst_name), "w", encoding="utf-8") as f:
        f.write(text)
    print("wrote", dst_name, len(text), "chars")

# Report suspicious leftovers in the adapted qa.py
qa = os.path.join(DST_DIR, "093-qa.py")
with open(qa, encoding="utf-8") as f:
    lines = f.read().splitlines()
for pat in ("090", "091", "Violet", "Telescope", "telescope", "Star", "star",
            "Bell", "bell", "SCOPE", "星空", "望远", "星星", "1099", "272", "827",
            "stargazing", "深紫罗兰"):
    hits = [i + 1 for i, l in enumerate(lines) if pat in l]
    if hits:
        print("LEFTOVER %-12s lines %s" % (pat, hits[:12]))
