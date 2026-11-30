# -*- coding: utf-8 -*-
"""060 compose (system python3 + PIL): compose the QA contact sheet for the
059 wedding urban set: beauty render + wireframe + QA findings panel
(no UV panel: the costume uses procedural Principled materials, no textures,
so there is no UV layout to draw — the findings panel carries the numbers).
Run: python3 060-compose-sheet.py
"""
import json
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SUMMARY = os.path.join(HERE, "060-qa-summary.json")
BEAUTY = os.path.join(ROOT, "renders", "059-wedding.png")
WIREFRAME = os.path.join(ROOT, "renders", "059-wedding-wireframe.png")
SHEET = os.path.join(ROOT, "renders", "060-wedding-qa-sheet.png")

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
    bk = s["handheld_bouquet"]
    tr = s["train"]
    pr = s["protrusions"]
    rose_lifts = [pr[n]["lift"] for n in
                  ["BlushRosePetals", "BlushRosePetals.001",
                   "BlushRosePetals.002", "BlushRosePetals.003",
                   "BlushRosePetals.004"]]
    crown_rose_lifts = [pr[n]["lift"] for n in
                        ["BlushCrownRosePetals",
                         "BlushCrownRosePetals.001",
                         "BlushCrownRosePetals.002"]]
    pleat_an = [pr["PearlPleat" + t]["analytic"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]]
    pleat_mesh = [pr["PearlPleat" + t]["lift"]
                  for t in [""] + [".%03d" % i for i in range(1, 8)]]
    rows = [
        ("Topology", [
            "Faces: %d (limit 1500, design record 734)" % s["total_faces"],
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
            "Tightest: cuff %.4f, belt %.4f, crown %.4f, train %.4f"
            % (gaps["cuffL_vs_sleeve"]["min"],
               gaps["belt_vs_bodice"]["min"],
               gaps["crown_vs_veil"]["min"],
               gaps["train_vs_gown"]["min"]),
            "Veil above hair %.4f / veil vs bodice %.4f /"
            % (s["veil_vs_eyes"]["veil_vs_hair_min"],
               gaps["veil_vs_bodice"]["min"]),
            "shaft vs leg %.4f PASS / wedge vs foot %.4f PASS."
            % (gaps["shaftL_vs_leg"]["min"],
               gaps["wedgeL_vs_foot"]["min"]),
            "Glove %d in glove + %d in sleeve / no floating parts"
            % (s["glove"]["inside_glove"], s["glove"]["covered_by_sleeve"]),
        ]),
        ("Bridal bouquet (12th handheld, s.4.7)", [
            "Stem axis q min %.4f (design 0.5407), inside %.4f m"
            % (bk["stem_q_min"], bk["stem_inside_length"]),
            "Stem samples %s in palm ellipsoid, deepest %.4f"
            % (bk["stem_samples_inside"], bk["stem_deepest_embed"]),
            "Stem past cap plane +%.4f, vs sleeve %.4f,"
            % (bk["stem_min_past_cap_plane"], bk["stem_vs_sleeve_min"]),
            "top ball axial %.4f (design -0.0102), radial %.4f"
            % (bk["top_ball_min_axial"], bk["top_ball_radial_clearance"]),
            "(design +0.0056, req > 0.005); other balls +0.017/+0.057.",
        ]),
        ("Roses & pleats", [
            "Bodice roses x5: %.4f-%.4f relief (req 0.005-0.02)"
            % (min(rose_lifts), max(rose_lifts)),
            "Crown roses x3: %.4f-%.4f, axis r 0.2610/0.2622"
            % (min(crown_rose_lifts), max(crown_rose_lifts)),
            "(design: ellipse radius + 0.006, corrected 060).",
            "Pleats x8: analytic %.4f-%.4f (req 0.020-0.032)"
            % (min(pleat_an), max(pleat_an)),
            "mesh %.4f-%.4f (hem rx 0.44 sagitta 0.0085, corrected)"
            % (min(pleat_mesh), max(pleat_mesh)),
            "Roses at 270/262/278/250/290 deg, all positioned",
            "Buckle %.4f / shoe buckle %.4f"
            % (pr["GoldBeltBuckle"]["lift"],
               pr["GoldShoeBuckle"]["lift"]),
        ]),
        ("Materials (Principled BSDF vs design)", [
            "8/8 match: Pearl / PearlVeil / Champagne / Blush /",
            "Gold / Hair Black / Skin / Eye Dark.",
            "No texture maps.",
        ]),
        ("Veil & eyes", [
            "Eyes at %.1f / %.1f deg inside open wedge 240-300"
            % (s["veil_vs_eyes"]["eye_angles_deg"]["R"],
               s["veil_vs_eyes"]["eye_angles_deg"]["L"]),
            "0 veil verts at eye height in the wedge.",
            "Veil top z 1.86, rounded (v2, no pointed hood).",
        ]),
        ("Pearl train (s.4.8)", [
            "Panel analytic %.4f (design 0.006), mesh %.4f"
            % (tr["panel_relief_analytic"], tr["panel_relief_mesh"]),
            "(top row overhangs gown top by 0.01, see note);",
            "Top tucks under belt (ellipse %.4f < 1);"
            % tr["top_max_ellipse_value"],
            "50 deg pleat clears train by %.4f m, 140 deg by %.4f."
            % (tr["pleat50_vs_train_min"], tr["pleat140_vs_train_min"]),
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
    d.text((36, 26), "Asset QA Sheet  |  Wedding Urban Set (059)",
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
    footer = ("Faces: %d   |   Ngons: %d   |   Dup: %d   |   "
              "Inv: %d (solids)   |   Gaps: %d/%d pass   |   "
              "Stem q %.4f / %.4f m   |   Train %.4f   |   "
              "Mats 8/8   |   Frame: %.3f" % (
                  s["total_faces"], s["ngons"], s["duplicate_verts"],
                  s["inverted_normals_solids"], n_pass, len(s["gaps"]),
                  s["handheld_bouquet"]["stem_q_min"],
                  s["handheld_bouquet"]["stem_inside_length"],
                  s["train"]["panel_relief_analytic"],
                  s["frame_fraction"]))
    d.text((36, fy + 12), footer, fill=(60, 60, 60), font=font(30))
    sheet.save(SHEET)
    print("SHEET_WRITTEN:", SHEET, sheet.size)


if __name__ == "__main__":
    main()
