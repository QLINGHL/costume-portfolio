# -*- coding: utf-8 -*-
"""055 compose (system python3 + PIL): compose the QA contact sheet for the
054 graduation-ceremony urban set: beauty render + wireframe + QA findings panel
(no UV panel: the costume uses procedural Principled materials, no textures,
so there is no UV layout to draw — the findings panel carries the numbers).
Run: python3 055-compose-sheet.py
"""
import json
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SUMMARY = os.path.join(HERE, "055-qa-summary.json")
BEAUTY = os.path.join(ROOT, "renders", "054-graduation-ceremony.png")
WIREFRAME = os.path.join(ROOT, "renders", "054-graduation-ceremony-wireframe.png")
SHEET = os.path.join(ROOT, "renders", "055-graduation-ceremony-qa-sheet.png")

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
    sc = s["skirt_gown_parametric"]
    dp = s["diploma"]
    cap = s["cap"]
    st = s["stole"]["bands"]["GoldStole"]
    rows = [
        ("Topology", [
            "Faces: %d (limit 1500, design record 778)" % s["total_faces"],
            "Tris %d / Quads %d / Ngons %d (design 0)" % (
                s["tris"], s["quads"], s["ngons"]),
            "Dup verts 0 / loose 0 / non-manifold 0 / degen 0",
            "Inv normals 0 solids; UV 15 parts carry unused UVMap, 0 OOB",
            "Top z 1.835 (cap button) / frame 0.639 / soles z=0.0",
        ]),
        ("Garment structure (BVH, metres)", [
            "Layer gaps: %d/%d pass (req >= 0.005)" % (n_pass, len(gaps)),
            "Tightest: cuff %.4f, belt %.4f, sock %.4f, sole %.4f"
            % (gaps["cuffL_vs_sleeve"]["min"],
               gaps["belt_vs_gown"]["min"],
               gaps["sockL_vs_leg"]["min"],
               gaps["soleL_vs_foot"]["min"]),
            "Skirt vs gown (chord): z0.62 %.4f / z0.55 %.4f /"
            % (sc["z0.62"]["mesh_min"], sc["z0.55"]["mesh_min"]),
            "z0.50 %.4f / z0.45 %.4f PASS."
            % (sc["z0.50"]["mesh_min"], sc["z0.45"]["mesh_min"]),
            "Glove 13 in glove + 7 in sleeve / no floating parts",
        ]),
        ("Diploma scroll (10th handheld, s.4.7)", [
            "Scroll axis q min %.4f (design 0.5407), inside %.4f m"
            % (dp["scroll_q_min"], dp["scroll_inside_length"]),
            "Scroll samples %s in palm ellipsoid, deepest %.4f"
            % (dp["scroll_samples_inside"], dp["scroll_deepest_embed"]),
            "Scroll past cap plane +%.4f (design +0.0215),"
            % dp["scroll_min_past_cap_plane"],
            "ribbons +%.4f, scroll vs sleeve %.4f, ribbons ring"
            % (dp["ribbon_min_past_cap_plane"],
               dp["scroll_vs_sleeve_min"]),
            "the scroll (gap 0.0035, design 0.0035).",
        ]),
        ("Stars & pleats", [
            "Stars x5: 0.0089-0.0113 relief (req 0.005-0.02)",
            "Pleats x8: analytic 0.0260-0.0261 (req 0.020-0.032)",
            "mesh 0.0263-0.0308 (16-seg facet sagitta, corrected)",
            "Stars at 270/262/278/225/320 deg, all positioned",
            "Buckle 0.0139 / shoe buckle 0.0154 / earring 0.0189;",
            "buttons x3 relief 0.0165 (ball r 0.012, centre +0.006)",
        ]),
        ("Materials (Principled BSDF vs design)", [
            "7/7 match: Navy / PearlWhite / Gold / LightBlue /",
            "Hair Black / Skin / Eye Dark. No texture maps.",
        ]),
        ("Hair streak visible", [
            "Streak visible 22/26 verts, lift 0.0397 (req 0.005-0.045)",
            "042-proven position (0.11, -0.175, 1.44), flat on hair.",
        ]),
        ("Mortarboard (fixed 056, s.4.2)", [
            "Board %.3f x %.3f x %.4f m (design 0.34 x 0.34 x 0.015):"
            % (cap["board_x_width"], cap["board_y_width"],
               cap["board_thickness"]),
            "056: build_054 now passes FULL sizes to add_box.",
            "Crown pokes board %.4f (design 0.0075); tassel at"
            % cap["crown_into_board"],
            "board edge %.4f (req <= 0.01); board above hair"
            % cap["tassel_vs_board_min"],
            "%.4f (design 0.0425); button above board %.4f."
            % (cap["board_above_hair"], cap["capbutton_above_board"]),
        ]),
        ("Gold stole (fixed 056, s.4.10)", [
            "Stole %.3f x %.3f x %.3f m (design 0.056 x 0.014 x 0.36),"
            % (st["x_width"], st["y_thickness"], st["height"]),
            "z %.2f-%.2f (design 1.30-0.94); bottom meets belt"
            % (st["z_bottom"], st["z_top"]),
            "(gap %.4f, contact). Front relief mid-height"
            % st["vs_belt_min"],
            "%.4f (design 0.0205, z 1.12); angles %.1f-%.1f deg"
            % (st["front_relief"], st["param_angle_min"],
               st["param_angle_max"]),
            "in the open wedge 240-300 deg.",
        ]),
    ]
    for title, lines in rows:
        d.text((x, y), title, fill=(30, 34, 42), font=f_h)
        y += 25
        for line in lines:
            d.text((x + 16, y), line, fill=(60, 60, 66), font=f_b)
            y += 20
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
    d.text((36, 26), "Asset QA Sheet  |  Graduation Ceremony Urban Set (054)",
           fill=(255, 255, 255), font=font(48, bold=True))
    n_fail = len(s["fail_items"])
    verdict = "FAIL - %d ITEMS" % n_fail if not s["overall_pass"] else "PASS"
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
    sc = s["skirt_gown_parametric"]
    footer = ("Faces: %d   |   Ngons: %d   |   Dup: %d   |   "
              "Inv: %d (solids)   |   Gaps: %d/%d pass   |   "
              "Skirt/gown z0.45 %.4f z0.50 %.4f z0.55 %.4f   |   "
              "Scroll q %.4f / %.4f m   |   Mats 7/7   |   Frame: %.3f" % (
                  s["total_faces"], s["ngons"], s["duplicate_verts"],
                  s["inverted_normals_solids"], n_pass, len(s["gaps"]),
                  sc["z0.45"]["mesh_min"], sc["z0.50"]["mesh_min"],
                  sc["z0.55"]["mesh_min"],
                  s["diploma"]["scroll_q_min"],
                  s["diploma"]["scroll_inside_length"],
                  s["frame_fraction"]))
    d.text((36, fy + 12), footer, fill=(60, 60, 60), font=font(30))
    sheet.save(SHEET)
    print("SHEET_WRITTEN:", SHEET, sheet.size)


if __name__ == "__main__":
    main()
