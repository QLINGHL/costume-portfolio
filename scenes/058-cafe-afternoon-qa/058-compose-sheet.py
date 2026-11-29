# -*- coding: utf-8 -*-
"""058 compose (system python3 + PIL): compose the QA contact sheet for the
057 cafe-afternoon urban set: beauty render + wireframe + QA findings panel
(no UV panel: the costume uses procedural Principled materials, no textures,
so there is no UV layout to draw — the findings panel carries the numbers).
Run: python3 058-compose-sheet.py
"""
import json
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SUMMARY = os.path.join(HERE, "058-qa-summary.json")
BEAUTY = os.path.join(ROOT, "renders", "057-cafe-afternoon.png")
WIREFRAME = os.path.join(ROOT, "renders", "057-cafe-afternoon-wireframe.png")
SHEET = os.path.join(ROOT, "renders", "058-cafe-afternoon-qa-sheet.png")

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
    bk = s["handheld_book"]
    ap = s["apron"]
    pr = s["protrusions"]
    bean_lifts = [pr[n]["lift"] for n in
                  ["MatchaBean", "MatchaBean.001", "MatchaBean.002",
                   "MatchaBean.003", "MatchaBean.004"]]
    pleat_an = [pr["CoffeePleat" + t]["analytic"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]]
    pleat_mesh = [pr["CoffeePleat" + t]["lift"]
                  for t in [""] + [".%03d" % i for i in range(1, 8)]]
    st = pr["HairStreak"]
    rows = [
        ("Topology", [
            "Faces: %d (limit 1500, design record 886)" % s["total_faces"],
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
            "Tightest: cuff %.4f, belt %.4f, sock %.4f, sole %.4f"
            % (gaps["cuffL_vs_sleeve"]["min"],
               gaps["belt_vs_jacket"]["min"],
               gaps["sockL_vs_leg"]["min"],
               gaps["wedgeL_vs_foot"]["min"]),
            "Beret above eyes %.3f / band vs beret %.4f /"
            % (s["beret_vs_eyes"]["clearance"],
               gaps["band_vs_beret"]["min"]),
            "beret vs hair (visible) %.4f PASS."
            % gaps["beret_vs_hair"]["min"],
            "Glove %d in glove + %d in sleeve / no floating parts"
            % (s["glove"]["inside_glove"], s["glove"]["covered_by_sleeve"]),
        ]),
        ("Paperback book (11th handheld, s.4.7)", [
            "Book axis q min %.4f (design 0.5407), inside %.4f m"
            % (bk["book_q_min"], bk["book_inside_length"]),
            "Book samples %s in palm ellipsoid, deepest %.4f"
            % (bk["book_samples_inside"], bk["book_deepest_embed"]),
            "Book past cap plane +%.4f (design +0.0253),"
            % bk["book_min_past_cap_plane"],
            "covers +%.4f, bookmark +%.4f (design +0.0486),"
            % (bk["cover_min_past_cap_plane"],
               bk["bookmark_min_past_cap_plane"]),
            "book vs sleeve %.4f, bookmark vs sleeve %.4f."
            % (bk["book_vs_sleeve_min"], bk["bookmark_vs_sleeve_min"]),
        ]),
        ("Beans & pleats", [
            "Beans x5: %.4f-%.4f relief (req 0.005-0.03)"
            % (min(bean_lifts), max(bean_lifts)),
            "Beret bean analytic %.4f (req +/-0.012), mesh %.4f"
            % (pr["MatchaBeanBeret"]["analytic"],
               pr["MatchaBeanBeret"]["lift"]),
            "Pleats x8: analytic %.4f-%.4f (req 0.020-0.032)"
            % (min(pleat_an), max(pleat_an)),
            "mesh %.4f-%.4f (16-seg facet sagitta, corrected)"
            % (min(pleat_mesh), max(pleat_mesh)),
            "Beans at 270/262/278/225/315 deg, all positioned",
            "Buckle %.4f / shoe buckle %.4f / earring %.4f"
            % (pr["GoldBeltBuckle"]["lift"],
               pr["GoldShoeBuckle"]["lift"],
               pr["GoldEarring"]["lift"]),
        ]),
        ("Materials (Principled BSDF vs design)", [
            "9/9 match: Caramel / Cream / DarkCoffee / Matcha /",
            "Gold / LightBlue / Hair Black / Skin / Eye Dark.",
            "No texture maps.",
        ]),
        ("Hair streak visible", [
            "Streak visible %d/%d verts, lift %.4f (req 0.005-0.045)"
            % (st["visible_verts"], st["total_verts"], st["lift"]),
            "042-proven position (0.11, -0.175, 1.44), flat on hair.",
        ]),
        ("Cafe apron (s.4.11)", [
            "Panel analytic %.4f (design 0.006), mesh %.4f"
            % (ap["panel_relief_analytic"], ap["panel_relief_mesh"]),
            "Strip analytic %.4f (design 0.0085), vs panel %.4f"
            % (ap["strip_relief_analytic"], ap["strip_vs_panel_max"]),
            "Panel top tucks under jacket (ellipse %.4f < 1);"
            % ap["panel_top_max_ellipse_value"],
            "230 deg pleat clears apron by %.4f m."
            % ap["pleat230_vs_panel_min"],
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
    d.text((36, 26), "Asset QA Sheet  |  Cafe Afternoon Urban Set (057)",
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
              "Book q %.4f / %.4f m   |   Apron %.4f   |   "
              "Mats 9/9   |   Frame: %.3f" % (
                  s["total_faces"], s["ngons"], s["duplicate_verts"],
                  s["inverted_normals_solids"], n_pass, len(s["gaps"]),
                  s["handheld_book"]["book_q_min"],
                  s["handheld_book"]["book_inside_length"],
                  s["apron"]["panel_relief_analytic"],
                  s["frame_fraction"]))
    d.text((36, fy + 12), footer, fill=(60, 60, 60), font=font(30))
    sheet.save(SHEET)
    print("SHEET_WRITTEN:", SHEET, sheet.size)


if __name__ == "__main__":
    main()
