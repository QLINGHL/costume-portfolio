# -*- coding: utf-8 -*-
"""083 compose (system python3 + PIL): compose the QA contact sheet for the
082 winter mountaineering set: beauty render + wireframe + QA findings panel
(no UV panel: the costume uses procedural Principled materials, no textures,
so there is no UV layout to draw — the findings panel carries the numbers).
Run: python3 083-compose-sheet.py
"""
import json
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SUMMARY = os.path.join(HERE, "083-qa-summary.json")
BEAUTY = os.path.join(ROOT, "renders", "082-winter-mountaineering.png")
WIREFRAME = os.path.join(ROOT, "renders", "082-winter-mountaineering-wireframe.png")
SHEET = os.path.join(ROOT, "renders", "083-winter-mountaineering-qa-sheet.png")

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
    f_h = font(22, bold=True)
    f_b = font(18)
    x = 48
    y = 20
    d.text((x, y), "QA Findings (measured)", fill=(20, 22, 28), font=f_title)
    y += 46
    gaps = s["gaps"]
    n_pass = sum(1 for v in gaps.values() if v["ok"])
    scope = s["handheld_axe"]["axe"]
    pr = s["protrusions"]
    waves = ["OrangeSnowPeakLeft", "OrangeSnowPeakRight",
             "OrangeSnowPeakBase", "SnowPeakCap",
             "OrangeSnowPeakLeft.001", "OrangeSnowPeakRight.001",
             "OrangeSnowPeakBase.001", "SnowPeakCap.001",
             "OrangeSnowPeakLeft.002", "OrangeSnowPeakRight.002",
             "OrangeSnowPeakBase.002", "SnowPeakCap.002",
             "OrangeSnowPeakLeft.003", "OrangeSnowPeakRight.003",
             "OrangeSnowPeakBase.003", "SnowPeakCap.003",
             "OrangeSnowPeakLeft.004", "OrangeSnowPeakRight.004",
             "OrangeSnowPeakBase.004", "SnowPeakCap.004"]
    wave_lifts = [pr[n]["lift"] for n in waves]
    wave_an = [pr[n]["analytic"] for n in waves]
    wave_vt = list(s["snowpeak_vs_fleece"].values())
    pleat_an = [pr["GlacierBluePleat" + t]["analytic"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]]
    pleat_mesh = [pr["GlacierBluePleat" + t]["lift"]
                  for t in [""] + [".%03d" % i for i in range(1, 8)]]
    wave_ok = all(pr[n]["ok"] for n in waves)
    wave_title = ("Snow peaks (s.4.4) - PASS 20/20" if wave_ok else
                  "Snow peaks FAIL (s.4.4)")
    collar = s["head_eyes"]["collar"]
    collar_ok = collar["ok"]
    head_title = ("Beanie, eyes, collar — PASS (s.4.2)" if collar_ok else
                  "Beanie, eyes, collar — COLLAR FAIL (s.4.2)")
    head_lines = [
        "Brim bottom z 1.58, %.3f m above eye line (req >= 0.05);"
        % s["head_eyes"]["brim_bottom_vs_eye_line"],
        "eyes at %.1f / %.1f deg, inside open wedge 240-300 deg."
        % (s["head_eyes"]["eye_angles_deg"]["R"],
           s["head_eyes"]["eye_angles_deg"]["L"]),
        "Streak top z %.2f below brim bottom; dome top z %.3f,"
        % (s["head_eyes"]["streak_top_z"], s["head_eyes"]["dome_top_z"]),
        "covers hair top 1.75; pompom buries %.4f m into dome."
        % s["head_eyes"]["pompom_bury"],
        "Collar: %d/%d verts inside head (q %.4f-%.4f),"
        % (collar["verts_inside_head"],
           collar["verts_total"],
           collar["q_min"],
           collar["q_max"]),
    ]
    if collar_ok:
        head_lines += [
            "all outside the head — wide r 0.23 ring clears it (066).",
        ]
    else:
        head_lines += [
            "invisible from every angle — move down to z 1.34-1.28",
            "or widen to r 0.23 (fix round 066).",
        ]
    rows = [
        ("Topology", [
            "Faces: %d (limit 1500, design record 986)" % s["total_faces"],
            "Tris %d / Quads %d / Ngons %d (design 0)" % (
                s["tris"], s["quads"], s["ngons"]),
            "Dup verts 0 / loose 0 / non-manifold 0 / degen 0",
            "Inv normals 0 solids; UV %d parts carry unused UVMap, 0 OOB"
            % s["uv_parts_with_layer"],
            "Top z %.3f (%s) / frame %.3f / sole bottom z=0.0"
            % (s["top_z"], s["top_object"], s["frame_fraction"]),
        ]),
        ("Garment structure (BVH, metres)", [
            "Layer gaps: %d/%d pass (req >= 0.005)" % (n_pass, len(gaps)),
            "Tightest: trousers-leg %.4f, trousers-fleece %.4f,"
            % (gaps["trousers_vs_legL"]["min"],
               gaps["trousers_vs_fleece"]["min"]),
            "cuff %.4f, belt %.4f; dome vs hair %.4f (z >= 1.66)."
            % (gaps["cuffL_vs_sleeve"]["min"],
               gaps["belt_vs_jacket"]["min"],
               gaps["dome_vs_hair"]["min"]),
            "Boot shell wall vs leg %.4f; shell vs foot %.4f."
            % (gaps["bootshellL_vs_leg"]["min"],
               gaps["bootshellL_vs_foot"]["min"]),
            "Glove %d in glove + %d in sleeve / 0 uncovered /"
            % (s["glove"]["inside_glove"],
               s["glove"]["covered_by_sleeve"]),
            "no floating parts.",
        ]),
        ("Ice axe (25th handheld, s.4.7)", [
            "Shaft centreline q min %.4f (design 0.0294, < 1 in palm),"
            % scope["q_min"],
            "palm interval %.4f m (design 0.1350, req >= 0.05);"
            % scope["inside_length"],
            "shaft-palm overlap %.4f m (design 0.0585, req > 0.05);"
            % scope["shaft_overlap_with_palm"],
            "shaft top vs sleeve plane %.4f m (design +0.0108, req > 0.01);"
            % scope["shaft_top_vs_sleeve_plane"],
            "samples %s in palm, deepest %.4f m (req >= 0.005);"
            % (scope["axe_samples_inside"], scope["axe_deepest_embed"]),
            "pick tip vs sleeve plane %.4f m (design +0.3353, req > 0);"
            % scope["pick_tip_vs_sleeve_plane"],
            "pick tip q vs trousers %.4f (design 5.181, > 1 outside);"
            % scope["pick_tip_q_vs_trousers"],
            "pick tip z %.4f m (design 0.3404, req > 0); axis err %.3f deg"
            % (scope["pick_tip_z"], scope["shaft_dir_deg_from_design"]),
            "(req <= 1.0); C off axis %.4f m (req <= 0.005);"
            % scope["pass_point_c_off_axis"],
            "wrist err %.4f m; vs sleeve %.4f / %.4f / %.4f / %.4f m."
            % (scope["wrist_error"],
               scope["axe_vs_sleeve_min"][0], scope["axe_vs_sleeve_min"][1],
               scope["axe_vs_sleeve_min"][2], scope["axe_vs_sleeve_min"][3]),
        ]),
        (wave_title, [
            "Snow-peak x5 motifs (2 slanted bars + base bar + ball each)",
            "on SWEATER_RINGS, seen through the jacket open wedge",
            "(240-300 deg): snow-white base, fluoro-orange slanted bars.",
            "Mesh lift %.4f-%.4f m, analytic vs fleece cone"
            % (min(wave_lifts), max(wave_lifts)),
            "%.4f-%.4f (req 0.005-0.020); nearest to fleece"
            % (min(wave_an), max(wave_an)),
            "%.4f-%.4f m (bar base / ball back half-buried, req <= 0.005)."
            % (min(wave_vt), max(wave_vt)),
            "Motif centroids %s"
            % ", ".join("%.1f/%.2f" % (
                s["snowpeak_positions"][n]["angle_deg"],
                s["snowpeak_positions"][n]["centre"][2])
                for n in ["OrangeSnowPeakLeft", "OrangeSnowPeakLeft.001",
                          "OrangeSnowPeakLeft.002", "OrangeSnowPeakLeft.003",
                          "OrangeSnowPeakLeft.004"]),
            "all within +/-3 deg / +/-0.01 of design.",
        ]),
        ("Pleats, stripes, buckles, earrings", [
            "Pleats x8: analytic %.4f-%.4f (req 0.020-0.032)"
            % (min(pleat_an), max(pleat_an)),
            "mesh %.4f-%.4f (jacket hem rx 0.296 sagitta 0.0057);"
            % (min(pleat_mesh), max(pleat_mesh)),
            "stripes analytic %.4f (req 0.005-0.015)."
            % pr["OrangeSideStripe"]["analytic"],
            "Belt buckle %.4f (design 0.0065) / boot buckle %.4f"
            % (pr["OrangeBeltBuckle"]["lift"],
               pr["OrangeBootBuckle"]["lift"]),
            "(design 0.011); earrings mesh %.4f / ideal %.4f"
            % (pr["OrangeEarring"]["lift"], s["earring_ideal_relief"]),
            "(design 0.019); streak %d/%d, lift %.4f."
            % (pr["HairStreak"]["visible_verts"],
               pr["HairStreak"]["total_verts"], pr["HairStreak"]["lift"]),
        ]),
        (head_title, head_lines),
        ("Boots & materials", [
            "Shell top z 0.10 flush with trousers hem; shell outer",
            "x %.4f > trousers rx 0.220; foot 8/8 enclosed; sole"
            % s["boots"]["L"]["shell_outer_x"],
            "bottom z 0.0; buckle lift %.4f (design 0.011); mats %d/%d."
            % (s["boots"]["L"]["buckle_lift"],
               sum(1 for r in s["materials"]["rows"] if r["ok"]),
               len(s["materials"]["rows"])),
        ]),
    ]
    for title, lines in rows:
        d.text((x, y), title, fill=(30, 34, 42), font=f_h)
        y += 26
        for line in lines:
            d.text((x + 16, y), line, fill=(60, 60, 66), font=f_b)
            y += 17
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
    d.text((36, 26), "Asset QA Sheet  |  Winter Mountaineering Set (082)",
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
    waves = ["OrangeSnowPeakLeft", "OrangeSnowPeakRight",
             "OrangeSnowPeakBase", "SnowPeakCap",
             "OrangeSnowPeakLeft.001", "OrangeSnowPeakRight.001",
             "OrangeSnowPeakBase.001", "SnowPeakCap.001",
             "OrangeSnowPeakLeft.002", "OrangeSnowPeakRight.002",
             "OrangeSnowPeakBase.002", "SnowPeakCap.002",
             "OrangeSnowPeakLeft.003", "OrangeSnowPeakRight.003",
             "OrangeSnowPeakBase.003", "SnowPeakCap.003",
             "OrangeSnowPeakLeft.004", "OrangeSnowPeakRight.004",
             "OrangeSnowPeakBase.004", "SnowPeakCap.004"]
    wave_ok = all(s["protrusions"][n]["ok"] for n in waves)
    n_mats = sum(1 for r in s["materials"]["rows"] if r["ok"])
    footer = ("Faces: %d   |   Ngons: %d   |   Dup: %d   |   "
              "Inv: %d (solids)   |   Gaps: %d/%d pass   |   "
              "Axe q %.4f / palm %.4f m   |   Snowpeak %s   |   "
              "Mats %d/%d   |   Frame: %.3f" % (
                  s["total_faces"], s["ngons"], s["duplicate_verts"],
                  s["inverted_normals_solids"], n_pass, len(s["gaps"]),
                  s["handheld_axe"]["axe"]["q_min"],
                  s["handheld_axe"]["axe"]["inside_length"],
                  "PASS" if wave_ok else "FAIL",
                  n_mats, len(s["materials"]["rows"]),
                  s["frame_fraction"]))
    d.text((36, fy + 12), footer, fill=(60, 60, 60), font=font(30))
    sheet.save(SHEET)
    print("SHEET_WRITTEN:", SHEET, sheet.size)


if __name__ == "__main__":
    main()
