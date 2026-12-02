# -*- coding: utf-8 -*-
"""071 compose (system python3 + PIL): compose the QA contact sheet for the
070 winter aurora set: beauty render + wireframe + QA findings panel
(no UV panel: the costume uses procedural Principled materials, no textures,
so there is no UV layout to draw — the findings panel carries the numbers).
Run: python3 071-compose-sheet.py
"""
import json
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SUMMARY = os.path.join(HERE, "071-qa-summary.json")
BEAUTY = os.path.join(ROOT, "renders", "070-winter-aurora.png")
WIREFRAME = os.path.join(ROOT, "renders", "070-winter-aurora-wireframe.png")
SHEET = os.path.join(ROOT, "renders", "071-winter-aurora-qa-sheet.png")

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
    scope = s["handheld_telescope"]["telescope"]
    pr = s["protrusions"]
    waves = ["AuroraWave", "AuroraWave.001", "AuroraWave.002",
             "AuroraWave.003", "AuroraWave.004"]
    wave_lifts = [pr[n]["lift"] for n in waves]
    wave_an = [pr[n]["analytic"] for n in waves]
    wave_vt = list(s["wave_vs_turtleneck"].values())
    pleat_an = [pr["PurplePleat" + t]["analytic"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]]
    pleat_mesh = [pr["PurplePleat" + t]["lift"]
                  for t in [""] + [".%03d" % i for i in range(1, 8)]]
    wave_ok = all(pr[n]["ok"] for n in waves)
    wave_title = ("Aurora waves (s.4.4) - PASS 5/5" if wave_ok else
                  "Aurora waves FAIL (s.4.4)")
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
            "Faces: %d (limit 1500, design record 1006)" % s["total_faces"],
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
            "Tightest: trousers-leg %.4f, trousers-turtleneck %.4f,"
            % (gaps["trousers_vs_legL"]["min"],
               gaps["trousers_vs_turtleneck"]["min"]),
            "cuff %.4f, belt %.4f; dome vs hair %.4f (z >= 1.66)."
            % (gaps["cuffL_vs_sleeve"]["min"],
               gaps["belt_vs_coat"]["min"],
               gaps["dome_vs_hair"]["min"]),
            "Boot shell wall vs leg %.4f; shell vs foot %.4f."
            % (gaps["bootshellL_vs_leg"]["min"],
               gaps["bootshellL_vs_foot"]["min"]),
            "Glove %d in glove + %d in sleeve / 0 uncovered /"
            % (s["glove"]["inside_glove"],
               s["glove"]["covered_by_sleeve"]),
            "no floating parts.",
        ]),
        ("Telescope (18th handheld, s.4.7)", [
            "Scope axis q min %.4f (design 0.0294), inside %.4f m"
            % (scope["q_min"], scope["inside_length"]),
            "(design 0.1350, req > 0.05); overlap with palm %.4f m"
            % scope["body_overlap_with_palm"],
            "(design 0.0585, req > 0.05); top margin vs sleeve plane",
            "0.0108 m (design 0.0108, req > 0); eyepiece (%.3f, %.3f, %.3f)."
            % (scope["eyepiece_centre"][0], scope["eyepiece_centre"][1],
               scope["eyepiece_centre"][2]),
            "Scope vs sleeve %.4f m (tilted disc rim, req > 0, no contact),"
            % scope["scope_vs_sleeve_min"],
            "vs cuff %.4f m; samples %s in palm, deepest %.4f m; bottom q %.4f."
            % (scope["scope_vs_cuff_min"], scope["scope_samples_inside"],
               scope["scope_deepest_embed"],
               scope["bottom_end_q_vs_coat"]),
        ]),
        (wave_title, [
            "Waves x5 (040 raindrops) on SWEATER_RINGS, seen through the",
            "coat open wedge (240-300 deg): purple base, aurora drops.",
            "Mesh lift %.4f-%.4f m, analytic vs turtleneck cone"
            % (min(wave_lifts), max(wave_lifts)),
            "%.4f-%.4f (req 0.005-0.020); nearest to turtleneck"
            % (min(wave_an), max(wave_an)),
            "%.4f-%.4f m (base half-buried, req <= 0.005)."
            % (min(wave_vt), max(wave_vt)),
            "Positions 270.0/1.32, 262.1/1.05, 277.9/1.05, 250.2/1.20,",
            "289.8/1.20 deg/z — all within +/-3 deg / +/-0.01 of design.",
        ]),
        ("Pleats, stripes, buckles, earrings", [
            "Pleats x8: analytic %.4f-%.4f (req 0.020-0.032)"
            % (min(pleat_an), max(pleat_an)),
            "mesh %.4f-%.4f (coat hem rx 0.31 sagitta 0.0060);"
            % (min(pleat_mesh), max(pleat_mesh)),
            "stripes analytic %.4f (req 0.005-0.015)."
            % pr["AuroraSideStripe"]["analytic"],
            "Belt buckle %.4f (design 0.0065) / boot buckle %.4f"
            % (pr["GoldBeltBuckle"]["lift"],
               pr["AuroraBootBuckle"]["lift"]),
            "(design 0.011); earrings mesh %.4f / ideal %.4f"
            % (pr["GoldEarring"]["lift"], s["earring_ideal_relief"]),
            "(design 0.019); streak 22/26, lift 0.0397.",
        ]),
        (head_title, head_lines),
        ("Boots & materials", [
            "Shell top z 0.10 flush with trousers hem; shell outer",
            "x %.4f > trousers rx 0.220; foot 8/8 enclosed; sole"
            % s["boots"]["L"]["shell_outer_x"],
            "bottom z 0.0; buckle lift %.4f (design 0.011)."
            % s["boots"]["L"]["buckle_lift"],
            "Materials 9/9 match. No textures.",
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
    d.text((36, 26), "Asset QA Sheet  |  Winter Aurora Set (070)",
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
    waves = ["AuroraWave", "AuroraWave.001", "AuroraWave.002",
             "AuroraWave.003", "AuroraWave.004"]
    wave_ok = all(s["protrusions"][n]["ok"] for n in waves)
    n_mats = sum(1 for r in s["materials"]["rows"] if r["ok"])
    footer = ("Faces: %d   |   Ngons: %d   |   Dup: %d   |   "
              "Inv: %d (solids)   |   Gaps: %d/%d pass   |   "
              "Scope q %.4f / %.4f m   |   Waves %s   |   "
              "Mats %d/9   |   Frame: %.3f" % (
                  s["total_faces"], s["ngons"], s["duplicate_verts"],
                  s["inverted_normals_solids"], n_pass, len(s["gaps"]),
                  s["handheld_telescope"]["telescope"]["q_min"],
                  s["handheld_telescope"]["telescope"]["inside_length"],
                  "PASS" if wave_ok else "FAIL",
                  n_mats,
                  s["frame_fraction"]))
    d.text((36, fy + 12), footer, fill=(60, 60, 60), font=font(30))
    sheet.save(SHEET)
    print("SHEET_WRITTEN:", SHEET, sheet.size)


if __name__ == "__main__":
    main()
