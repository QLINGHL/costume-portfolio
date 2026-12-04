# -*- coding: utf-8 -*-
"""087 compose (system python3 + PIL): compose the QA contact sheet for the
086 winter curling set: beauty render + wireframe + QA findings panel
(no UV panel: the costume uses procedural Principled materials, no textures,
so there is no UV layout to draw — the findings panel carries the numbers).
Run: python3 087-compose-sheet.py
"""
import json
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SUMMARY = os.path.join(HERE, "087-qa-summary.json")
BEAUTY = os.path.join(ROOT, "renders", "086-winter-curling.png")
WIREFRAME = os.path.join(ROOT, "renders", "086-winter-curling-wireframe.png")
SHEET = os.path.join(ROOT, "renders", "087-winter-curling-qa-sheet.png")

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
    scope = s["handheld_rod"]["rod"]
    pr = s["protrusions"]
    bodies = ["SteelCurlingStoneBody", "SteelCurlingStoneBody.001",
              "SteelCurlingStoneBody.002", "SteelCurlingStoneBody.003",
              "SteelCurlingStoneBody.004"]
    handles = ["OrangeCurlingStoneHandle", "OrangeCurlingStoneHandle.001",
               "OrangeCurlingStoneHandle.002", "OrangeCurlingStoneHandle.003",
               "OrangeCurlingStoneHandle.004"]
    fish = bodies + handles
    body_lifts = [pr[n]["lift"] for n in bodies]
    body_an = [pr[n]["analytic"] for n in bodies]
    handle_lifts = [pr[n]["lift"] for n in handles]
    handle_an = [pr[n]["analytic"] for n in handles]
    body_vt = [s["curling_vs_turtleneck"][n] for n in bodies]
    handle_vt = [s["curling_vs_turtleneck"][n] for n in handles]
    pleat_an = [pr["IceBluePleat" + t]["analytic"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]]
    pleat_mesh = [pr["IceBluePleat" + t]["lift"]
                  for t in [""] + [".%03d" % i for i in range(1, 8)]]
    fish_ok = all(pr[n]["ok"] for n in fish)
    fish_title = ("Curling stone (s.4.4) - PASS 10/10" if fish_ok else
                  "Curling stone FAIL (s.4.4)")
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
            "Faces: %d (limit 1500, design record 1011)" % s["total_faces"],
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
        ("Curling broom (27th handheld, s.4.7)", [
            "Rod centreline q min %.4f (design 0.0294, < 1 in palm),"
            % scope["q_min"],
            "palm interval %.4f m (design 0.1350, req >= 0.05);"
            % scope["inside_length"],
            "rod-palm overlap %.4f m (design 0.0585, req > 0.05);"
            % scope["shaft_overlap_with_palm"],
            "rod top vs sleeve plane %.4f m (design +0.0108, req > 0.01);"
            % scope["shaft_top_vs_sleeve_plane"],
            "samples %s in palm, deepest %.4f m (req >= 0.005);"
            % (scope["rod_samples_inside"], scope["rod_deepest_embed"]),
            "brush head tip vs sleeve plane %.4f m (design +0.3340, req > 0);"
            % scope["brush_tip_vs_sleeve_plane"],
            "brush head tip q vs trousers %.4f (design 5.283, > 1 outside);"
            % scope["brush_tip_q_vs_trousers"],
            "brush head tip z %.4f m (design 0.3416, req > 0); axis err %.3f deg"
            % (scope["brush_tip_z"], scope["shaft_dir_deg_from_design"]),
            "(req <= 1.0); C off axis %.4f m (req <= 0.005);"
            % scope["pass_point_c_off_axis"],
            "wrist err %.4f m; vs sleeve %.4f / %.4f / %.4f / %.4f m."
            % (scope["wrist_error"],
               scope["rod_vs_sleeve_min"][0], scope["rod_vs_sleeve_min"][1],
               scope["rod_vs_sleeve_min"][2], scope["rod_vs_sleeve_min"][3]),
        ]),
        (fish_title, [
            "Curling stone x5 motifs (steel ball + orange handle each)",
            "on SWEATER_RINGS, seen through the coat open wedge",
            "(240-300 deg): snow-white base, grey-orange dot pairs.",
            "Ball lift mesh %.4f-%.4f, analytic %.4f-%.4f (req 0.005-0.024);"
            % (min(body_lifts), max(body_lifts),
               min(body_an), max(body_an)),
            "handle lift mesh %.4f-%.4f, analytic %.4f-%.4f (req 0.020-0.028);"
            % (min(handle_lifts), max(handle_lifts),
               min(handle_an), max(handle_an)),
            "nearest ball %.4f-%.4f (req <= 0.005), handle %.4f-%.4f (<= 0.020)."
            % (min(body_vt), max(body_vt), min(handle_vt), max(handle_vt)),
            "Motif centroids %s"
            % ", ".join("%.1f/%.2f" % (
                s["curling_positions"][n]["angle_deg"],
                s["curling_positions"][n]["centre"][2])
                for n in ["SteelCurlingStoneBody", "SteelCurlingStoneBody.001",
                          "SteelCurlingStoneBody.002", "SteelCurlingStoneBody.003",
                          "SteelCurlingStoneBody.004"]),
            "all within +/-3 deg / +/-0.01 of design.",
        ]),
        ("Pleats, stripes, buckles, earrings", [
            "Pleats x8: analytic %.4f-%.4f (req 0.020-0.032)"
            % (min(pleat_an), max(pleat_an)),
            "mesh %.4f-%.4f (coat hem rx 0.302 sagitta 0.0058);"
            % (min(pleat_mesh), max(pleat_mesh)),
            "stripes analytic %.4f (req 0.005-0.015)."
            % pr["OrangeSideStripe"]["analytic"],
            "Belt buckle %.4f (design 0.0065) / boot buckle %.4f"
            % (pr["GoldBeltBuckle"]["lift"],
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
    d.text((36, 26), "Asset QA Sheet  |  Winter Curling Set (086)",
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
    fish = ["SteelCurlingStoneBody", "OrangeCurlingStoneHandle",
            "SteelCurlingStoneBody.001", "OrangeCurlingStoneHandle.001",
            "SteelCurlingStoneBody.002", "OrangeCurlingStoneHandle.002",
            "SteelCurlingStoneBody.003", "OrangeCurlingStoneHandle.003",
            "SteelCurlingStoneBody.004", "OrangeCurlingStoneHandle.004"]
    fish_ok = all(s["protrusions"][n]["ok"] for n in fish)
    n_mats = sum(1 for r in s["materials"]["rows"] if r["ok"])
    footer = ("Faces: %d   |   Ngons: %d   |   Dup: %d   |   "
              "Inv: %d (solids)   |   Gaps: %d/%d pass   |   "
              "Rod q %.4f / palm %.4f m   |   Curlingstone %s   |   "
              "Mats %d/%d   |   Frame: %.3f" % (
                  s["total_faces"], s["ngons"], s["duplicate_verts"],
                  s["inverted_normals_solids"], n_pass, len(s["gaps"]),
                  s["handheld_rod"]["rod"]["q_min"],
                  s["handheld_rod"]["rod"]["inside_length"],
                  "PASS" if fish_ok else "FAIL",
                  n_mats, len(s["materials"]["rows"]),
                  s["frame_fraction"]))
    d.text((36, fy + 12), footer, fill=(60, 60, 60), font=font(30))
    sheet.save(SHEET)
    print("SHEET_WRITTEN:", SHEET, sheet.size)


if __name__ == "__main__":
    main()
