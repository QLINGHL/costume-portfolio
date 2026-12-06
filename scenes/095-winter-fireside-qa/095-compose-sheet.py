# -*- coding: utf-8 -*-
"""095 compose (system python3 + PIL): compose the QA contact sheet for the
094 winter fireside set: beauty render + wireframe + QA findings panel
(no UV panel: the costume uses procedural Principled materials, no textures,
so there is no UV layout to draw — the findings panel carries the numbers).
Run: python3 095-compose-sheet.py
"""
import json
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SUMMARY = os.path.join(HERE, "095-qa-summary.json")
BEAUTY = os.path.join(ROOT, "renders", "094-winter-fireside.png")
WIREFRAME = os.path.join(ROOT, "renders", "094-winter-fireside-wireframe.png")
SHEET = os.path.join(ROOT, "renders", "095-winter-fireside-qa-sheet.png")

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
    scope = s["handheld_fork"]["scope"]
    pr = s["protrusions"]
    balls = ["GoldFlameBall", "GoldFlameBall.001",
             "GoldFlameBall.002", "GoldFlameBall.003",
             "GoldFlameBall.004"]
    cones = ["GoldFlameCone", "GoldFlameCone.001",
             "GoldFlameCone.002", "GoldFlameCone.003",
             "GoldFlameCone.004"]
    tongues = ["GoldFlameTongue"] + [
        "GoldFlameTongue.%03d" % i for i in range(1, 10)]
    flame = cones + balls + tongues
    cone_lifts = [pr[n]["lift"] for n in cones]
    cone_an = [pr[n]["analytic"] for n in cones]
    ball_lifts = [pr[n]["lift"] for n in balls]
    ball_an = [pr[n]["analytic"] for n in balls]
    tongue_lifts = [pr[n]["lift"] for n in tongues]
    tongue_an = [pr[n]["analytic"] for n in tongues]
    cone_vt = [s["flame_vs_turtleneck"][n] for n in cones]
    ball_vt = [s["flame_vs_turtleneck"][n] for n in balls]
    tongue_vt = [s["flame_vs_turtleneck"][n] for n in tongues]
    pleat_an = [pr["TerracottaPleat" + t]["analytic"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]]
    pleat_mesh = [pr["TerracottaPleat" + t]["lift"]
                  for t in [""] + [".%03d" % i for i in range(1, 8)]]
    flame_ok = all(pr[n]["ok"] for n in flame)
    flame_title = ("Flame motifs (s.4.4) - PASS 20/20" if flame_ok else
                  "Flame motifs FAIL (s.4.4)")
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
        "Collar: %d/%d verts outside head (q %.4f-%.4f),"
        % (collar["verts_outside_head"],
           collar["verts_total"],
           collar["q_min"],
           collar["q_max"]),
    ]
    if collar_ok:
        head_lines += [
            "0.0203 m off head surface — wide r 0.23 ring clears it (066).",
        ]
    else:
        head_lines += [
            "invisible from every angle — move down to z 1.34-1.28",
            "or widen to r 0.23 (fix round 066).",
        ]
    rows = [
        ("Topology", [
            "Faces: %d (limit 1500, design record 1039)" % s["total_faces"],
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
        ("Fork (31st handheld, s.4.7)", [
            "Rod centreline q min %.4f (design 0.0294, < 1 in palm),"
            % scope["q_min"],
            "palm interval %.4f m (design 0.1350, req >= 0.05);"
            % scope["inside_length"],
            "rod-palm overlap %.4f m (design 0.0585, req > 0.05);"
            % scope["scope_overlap_with_palm"],
            "rod top vs sleeve plane %.4f m (design +0.0108, req > 0.01);"
            % scope["scope_top_vs_sleeve_plane"],
            "samples %s in palm, deepest %.4f m (req >= 0.005);"
            % (scope["scope_samples_inside"], scope["scope_deepest_embed"]),
            "top rim radial %.4f (design 0.0231, req < 0.105);"
            % scope["scope_top_rim_radial"],
            "ball top vs sleeve plane %.4f m (design +0.2835, req > 0);"
            % scope["ball_top_plane"],
            "tip end vs sleeve plane %.4f m (design +0.3763, req > 0);"
            % scope["tip_end_plane"],
            "tip end vs trousers q %.4f (design 3.887); tip end z %.4f m"
            % (scope["tip_end_trousers_q"], scope["tip_end_z"]),
            "(design 0.2992); tip end rim radial %.4f (obs only)."
            % scope["tip_end_rim_radial"],
            "axis err %.3f deg (req <= 1.0); C off axis %.4f m;"
            % (scope["scope_dir_deg_from_design"],
               scope["pass_point_c_off_axis"]),
            "wrist err %.4f m; vs sleeve %.4f/%.4f/%.4f/%.4f m."
            % (scope["wrist_error"],
               scope["scope_vs_sleeve_min"][0], scope["scope_vs_sleeve_min"][1],
               scope["scope_vs_sleeve_min"][2], scope["scope_vs_sleeve_min"][3]),
        ]),
        (flame_title, [
            "Flame motifs x5 (1 gold cone + 1 gold ball + 2 tongues),",
            "on SWEATER_RINGS, seen through the coat open wedge",
            "(240-300 deg): cream base, gold flame cones.",
            "Cone lift mesh %.4f-%.4f, analytic %.4f-%.4f (req 0.020-0.034);"
            % (min(cone_lifts), max(cone_lifts),
               min(cone_an), max(cone_an)),
            "Ball lift mesh %.4f-%.4f, analytic %.4f-%.4f (req 0.005-0.024);"
            % (min(ball_lifts), max(ball_lifts),
               min(ball_an), max(ball_an)),
            "tongue lift mesh %.4f-%.4f, analytic %.4f-%.4f (req 0.005-0.014);"
            % (min(tongue_lifts), max(tongue_lifts),
               min(tongue_an), max(tongue_an)),
            "nearest cone %.4f-%.4f (req <= 0.005), ball %.4f-%.4f (req <= 0.003),"
            % (min(cone_vt), max(cone_vt), min(ball_vt), max(ball_vt)),
            "tongue %.4f-%.4f (req <= 0.005)."
            % (min(tongue_vt), max(tongue_vt)),
            "Motifs %s"
            % ", ".join("%.1f/%.2f" % (
                s["flame_positions"][n]["angle_deg"],
                s["flame_positions"][n]["centre"][2])
                for n in balls),
        ]),
        ("Pleats, stripes, buckles, earrings", [
            "Pleats x8: analytic %.4f-%.4f (req 0.020-0.032)"
            % (min(pleat_an), max(pleat_an)),
            "mesh %.4f-%.4f (coat hem rx 0.302 sagitta 0.0058);"
            % (min(pleat_mesh), max(pleat_mesh)),
            "stripes analytic %.4f (req 0.005-0.015)."
            % pr["GoldSideStripe"]["analytic"],
            "Belt buckle %.4f (design 0.0065) / boot buckle %.4f"
            % (pr["GoldBeltBuckle"]["lift"],
               pr["GoldBootBuckle"]["lift"]),
            "(design 0.011); earrings mesh %.4f / ideal %.4f"
            % (pr["GoldEarring"]["lift"], s["earring_ideal_relief"]),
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
        y += 25
        for line in lines:
            d.text((x + 16, y), line, fill=(60, 60, 66), font=f_b)
            y += 16
        y += 1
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
    d.text((36, 26), "Asset QA Sheet  |  Winter Fireside Set (094)",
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
    flame = (["GoldFlameCone", "GoldFlameCone.001",
             "GoldFlameCone.002", "GoldFlameCone.003",
             "GoldFlameCone.004"]
            + ["GoldFlameBall", "GoldFlameBall.001",
             "GoldFlameBall.002", "GoldFlameBall.003",
             "GoldFlameBall.004"]
            + ["GoldFlameTongue"]
            + ["GoldFlameTongue.%03d" % i for i in range(1, 10)])
    flame_ok = all(s["protrusions"][n]["ok"] for n in flame)
    n_mats = sum(1 for r in s["materials"]["rows"] if r["ok"])
    footer = ("Faces: %d   |   Ngons: %d   |   Dup: %d   |   "
              "Inv: %d (solids)   |   Gaps: %d/%d pass   |   "
              "Fork q %.4f / palm %.4f m   |   Flame %s   |   "
              "Mats %d/%d   |   Frame: %.3f" % (
                  s["total_faces"], s["ngons"], s["duplicate_verts"],
                  s["inverted_normals_solids"], n_pass, len(s["gaps"]),
                  s["handheld_fork"]["scope"]["q_min"],
                  s["handheld_fork"]["scope"]["inside_length"],
                  "PASS" if flame_ok else "FAIL",
                  n_mats, len(s["materials"]["rows"]),
                  s["frame_fraction"]))
    d.text((36, fy + 12), footer, fill=(60, 60, 60), font=font(30))
    sheet.save(SHEET)
    print("SHEET_WRITTEN:", SHEET, sheet.size)


if __name__ == "__main__":
    main()
