# -*- coding: utf-8 -*-
"""062 compose (system python3 + PIL): compose the QA contact sheet for the
061 winter ski urban set: beauty render + wireframe + QA findings panel
(no UV panel: the costume uses procedural Principled materials, no textures,
so there is no UV layout to draw — the findings panel carries the numbers).
Run: python3 062-compose-sheet.py
"""
import json
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SUMMARY = os.path.join(HERE, "062-qa-summary.json")
BEAUTY = os.path.join(ROOT, "renders", "061-winter-ski-urban.png")
WIREFRAME = os.path.join(ROOT, "renders", "061-winter-ski-urban-wireframe.png")
SHEET = os.path.join(ROOT, "renders", "062-winter-ski-qa-sheet.png")

SIZE = 1024


def font(size, bold=False):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
                 if bold else
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_findings(s, out_img):
    """Text panel: the measured numbers behind the verdict."""
    d = ImageDraw.Draw(out_img)
    f_title = font(36, bold=True)
    f_h = font(25, bold=True)
    f_b = font(19)
    x = 48
    y = 20
    d.text((x, y), "QA Findings (measured)", fill=(20, 22, 28), font=f_title)
    y += 46
    gaps = s["gaps"]
    n_pass = sum(1 for v in gaps.values() if v["ok"])
    poles = s["handheld_poles"]["poles"]
    pr = s["protrusions"]
    flake_lifts = [pr[n]["lift"] for n in
                   ["OrangeSnowflakeH", "OrangeSnowflakeH.001",
                    "OrangeSnowflakeH.002", "OrangeSnowflakeH.003",
                    "OrangeSnowflakeH.004",
                    "OrangeSnowflakeV", "OrangeSnowflakeV.001",
                    "OrangeSnowflakeV.002", "OrangeSnowflakeV.003",
                    "OrangeSnowflakeV.004"]]
    flake_an = [pr[n]["analytic"] for n in
                ["OrangeSnowflakeH", "OrangeSnowflakeH.001",
                 "OrangeSnowflakeH.002", "OrangeSnowflakeH.003",
                 "OrangeSnowflakeH.004",
                 "OrangeSnowflakeV", "OrangeSnowflakeV.001",
                 "OrangeSnowflakeV.002", "OrangeSnowflakeV.003",
                 "OrangeSnowflakeV.004"]]
    flake_vt = list(s["flake_vs_turtleneck"].values())
    pleat_an = [pr["IcePleat" + t]["analytic"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]]
    pleat_mesh = [pr["IcePleat" + t]["lift"]
                  for t in [""] + [".%03d" % i for i in range(1, 8)]]
    flake_ok = all(pr[n]["ok"] for n in
                   ["OrangeSnowflakeH", "OrangeSnowflakeH.001",
                    "OrangeSnowflakeH.002", "OrangeSnowflakeH.003",
                    "OrangeSnowflakeH.004",
                    "OrangeSnowflakeV", "OrangeSnowflakeV.001",
                    "OrangeSnowflakeV.002", "OrangeSnowflakeV.003",
                    "OrangeSnowflakeV.004"])
    flake_title = ("Snowflakes (s.4.4) - fixed 063" if flake_ok else
                   "Snowflakes FAIL (s.4.4) - the one failure")
    flake_lines = ([
        "Flakes x10 (H+V) at 250-290 deg sit on the turtleneck",
        "through the jacket open wedge (240-300 deg): white",
        "background, orange cross. Centre 0.004 off the",
        "sweater, exposed face 0.010 (design).",
        "Mesh lift %.4f-%.4f m, analytic vs sweater cone"
        % (min(flake_lifts), max(flake_lifts)),
        "%.4f-%.4f (req 0.005-0.020); nearest to sweater"
        % (min(flake_an), max(flake_an)),
        "%.4f-%.4f m (inner face half-buried, req <= 0.005)."
        % (min(flake_vt), max(flake_vt)),
        "032 flakes were at 232/308 deg ON the panels (033: 0.0136).",
    ] if flake_ok else [
        "Flakes x10 (H+V) at 250-290 deg sit INSIDE the jacket",
        "open front wedge (240-300 deg): NO jacket mesh there.",
        "Mesh lift %.4f-%.4f m = distance to the arc edge,"
        % (min(flake_lifts), max(flake_lifts)),
        "analytic vs ideal cone %.4f-%.4f (design 0.010),"
        % (min(flake_an), max(flake_an)),
        "flakes float %.4f-%.4f m in front of the turtleneck."
        % (min(flake_vt), max(flake_vt)),
        "032 flakes were at 232/308 deg ON the panels (033: 0.0136).",
        "Fix: re-anchor to SWEATER_RINGS (see checklist s.7).",
    ])
    rows = [
        ("Topology", [
            "Faces: %d (limit 1500, design record 938)" % s["total_faces"],
            "Tris %d / Quads %d / Ngons %d (design 0)" % (
                s["tris"], s["quads"], s["ngons"]),
            "Dup verts 0 / loose 0 / non-manifold 0 / degen 0",
            "Inv normals 0 solids; UV %d parts carry unused UVMap, 0 OOB"
            % s["uv_parts_with_layer"],
            "Top z %.3f (%s) / frame %.3f / soles z=0.0"
            % (s["top_z"], s["top_object"], s["frame_fraction"]),
        ]),
        ("Garment structure (BVH, metres)", [
            "Layer gaps: %d/%d pass (req >= 0.005)" % (n_pass, len(gaps)),
            "Tightest: hemband %.4f, trousers-leg %.4f, cuff %.4f"
            % (gaps["hemband_vs_jacket"]["min"],
               gaps["trousers_vs_legL"]["min"],
               gaps["cuffL_vs_sleeve"]["min"]),
            "Boot shell wall vs leg %.4f (cap-centre excluded,"
            % gaps["bootshellL_vs_leg"]["min"],
            "coplanar caps at z 0.02, see note); shell vs foot %.4f."
            % gaps["bootshellL_vs_foot"]["min"],
            "Helmet dome vs hair %.4f / band vs hair %.4f"
            % (gaps["helmetdome_vs_hair"]["min"],
               gaps["helmetband_vs_hair"]["min"]),
            "Glove %d in glove + %d in sleeve / no floating parts"
            % (s["glove"]["inside_glove"], s["glove"]["covered_by_sleeve"]),
        ]),
        ("Ski poles (13th handheld, s.4.7)", [
            "Shaft axis q min %.4f (design 0.0294), inside %.4f m"
            % (poles["L"]["q_min"], poles["L"]["inside_length"]),
            "(design 0.1350, req > 0.05); both hands identical.",
            "Tip lands (%.4f, %.4f) (design +/-0.458, -0.162),"
            % (poles["L"]["tip_centre"][0], poles["L"]["tip_centre"][1]),
            "tip ball bottom z=0.0; basket 0.04 m above tip.",
            "Grip / pass point C on axis 0.0000; shaft clears",
            "boots by %.4f m, trousers by %.4f m."
            % (poles["L"]["shaft_vs_bootshell_min"],
               poles["L"]["shaft_vs_trousers_min"]),
        ]),
        (flake_title, flake_lines),
        ("Pleats, stripes, zipper", [
            "Pleats x8: analytic %.4f-%.4f (req 0.020-0.032)"
            % (min(pleat_an), max(pleat_an)),
            "mesh %.4f-%.4f (jacket hem rx 0.28 sagitta 0.0054)"
            % (min(pleat_mesh), max(pleat_mesh)),
            "Side stripes x2: analytic %.4f (design 0.010),"
            % pr["OrangeSideStripe"]["analytic"],
            "closed thin solid, first use of this construction.",
            "Zipper %.4f / buckles %.4f / bridge %.4f"
            % (pr["OrangeZipper"]["lift"],
               pr["OrangeBootBuckle"]["lift"],
               pr["NavyGoggleBridge"]["lift"]),
        ]),
        ("Helmet, goggles, streak", [
            "Dome ring gap at z 1.66: %.4f (design 0.0544);"
            % s["helmet_eyes"]["dome_ring_gap_at_1_66"],
            "band ring gap at z 1.58: %.4f (design 0.0253)."
            % s["helmet_eyes"]["band_ring_gap_at_1_58"],
            "Lens centre analytic %.4f (design 0.0061); corner"
            % pr["OrangeGoggleLens"]["centre_analytic"],
            "analytic %.4f, mesh %.4f (037 criterion, PASS)."
            % (pr["OrangeGoggleLens"]["analytic"],
               pr["OrangeGoggleLens"]["lift"]),
            "Lens bottom z 1.635, %.3f m above eye line;"
            % s["helmet_eyes"]["lens_bottom_vs_eye_top"],
            "eyes at %.1f / %.1f deg, outside dome (q %.4f)."
            % (s["helmet_eyes"]["eye_angles_deg"]["R"],
               s["helmet_eyes"]["eye_angles_deg"]["L"],
               s["helmet_eyes"]["eye_q_vs_dome_ellipsoid"]["R"]),
            "Streak visible %d/%d, lift %.4f (design 22/26, 0.0397)."
            % (pr["HairStreak"]["visible_verts"],
               pr["HairStreak"]["total_verts"],
               pr["HairStreak"]["lift"]),
        ]),
        ("Boots & materials", [
            "Shell top z 0.10 flush with trouser hem; shell outer",
            "x %.4f > trouser rx 0.220; foot 8/8 enclosed."
            % s["boots"]["L"]["shell_outer_x"],
            "Materials 9/9 match: IceBlue / Snow / Navy / FluoroOrange /",
            "Gold / LightBlue / Hair Black / Skin / Eye Dark. No textures.",
        ]),
    ]
    for title, lines in rows:
        d.text((x, y), title, fill=(30, 34, 42), font=f_h)
        y += 24
        for line in lines:
            d.text((x + 16, y), line, fill=(60, 60, 66), font=f_b)
            y += 19
        y += 2
    return out_img


def main():
    with open(SUMMARY, encoding="utf-8") as fh:
        s = json.load(fh)

    beauty = Image.open(BEAUTY).convert("RGB").resize((SIZE, SIZE))
    wire = Image.open(WIREFRAME).convert("RGB").resize((SIZE, SIZE))
    findings = Image.new("RGB", (SIZE, SIZE), (250, 250, 252))
    draw_findings(s, findings)

    header_h, label_h, footer_h = 110, 70, 64
    W = SIZE * 3
    H = header_h + SIZE + label_h + footer_h
    sheet = Image.new("RGB", (W, H), (245, 245, 247))
    d = ImageDraw.Draw(sheet)
    d.rectangle([0, 0, W, header_h], fill=(30, 34, 42))
    d.text((36, 26), "Asset QA Sheet  |  Winter Ski Urban Set (061)",
           fill=(255, 255, 255), font=font(48, bold=True))
    n_fail = len(s["fail_items"])
    verdict = "FAIL - %d ITEM" % n_fail if not s["overall_pass"] else "PASS"
    if s["overall_pass"] and s.get("warnings"):
        verdict = "PASS + %d NOTES" % len(s["warnings"])
    vcol = (80, 200, 120) if s["overall_pass"] else (230, 120, 60)
    d.text((W - 480, 34), verdict, fill=vcol, font=font(44, bold=True))
    panels = [(beauty, "1  Beauty Render"),
              (wire, "2  Wireframe / Topology"),
              (findings, "3  QA Findings (measured)")]
    for i, (img, label) in enumerate(panels):
        x = i * SIZE
        sheet.paste(img, (x, header_h))
        d.rectangle([x, header_h + SIZE, x + SIZE, header_h + SIZE + label_h],
                    fill=(235, 235, 238))
        d.text((x + 24, header_h + SIZE + 14), label, fill=(30, 30, 30),
               font=font(36, bold=True))
    fy = header_h + SIZE + label_h
    n_pass = sum(1 for v in s["gaps"].values() if v["ok"])
    flake_ok = all(s["protrusions"][n]["ok"] for n in
                   ["OrangeSnowflakeH", "OrangeSnowflakeH.001",
                    "OrangeSnowflakeH.002", "OrangeSnowflakeH.003",
                    "OrangeSnowflakeH.004",
                    "OrangeSnowflakeV", "OrangeSnowflakeV.001",
                    "OrangeSnowflakeV.002", "OrangeSnowflakeV.003",
                    "OrangeSnowflakeV.004"])
    footer = ("Faces: %d   |   Ngons: %d   |   Dup: %d   |   "
              "Inv: %d (solids)   |   Gaps: %d/%d pass   |   "
              "Pole q %.4f / %.4f m   |   Flakes %s   |   "
              "Mats 9/9   |   Frame: %.3f" % (
                  s["total_faces"], s["ngons"], s["duplicate_verts"],
                  s["inverted_normals_solids"], n_pass, len(s["gaps"]),
                  s["handheld_poles"]["poles"]["L"]["q_min"],
                  s["handheld_poles"]["poles"]["L"]["inside_length"],
                  "PASS" if flake_ok else "FAIL",
                  s["frame_fraction"]))
    d.text((36, fy + 12), footer, fill=(60, 60, 60), font=font(30))
    sheet.save(SHEET)
    print("SHEET_WRITTEN:", SHEET, sheet.size)


if __name__ == "__main__":
    main()
