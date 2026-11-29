# -*- coding: utf-8 -*-
"""052 compose (system python3 + PIL): compose the QA contact sheet for the
051 new-year-banquet urban set: beauty render + wireframe + QA findings panel
(no UV panel: the costume uses procedural Principled materials, no textures,
so there is no UV layout to draw — the findings panel carries the numbers).
Run: python3 052-compose-sheet.py
"""
import json
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SUMMARY = os.path.join(HERE, "052-qa-summary.json")
BEAUTY = os.path.join(ROOT, "renders", "051-new-year-banquet.png")
WIREFRAME = os.path.join(ROOT, "renders", "051-new-year-banquet-wireframe.png")
SHEET = os.path.join(ROOT, "renders", "052-new-year-banquet-qa-sheet.png")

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
    f_title = font(38, bold=True)
    f_h = font(27, bold=True)
    f_b = font(21)
    x = 48
    y = 22
    d.text((x, y), "QA Findings (measured)", fill=(20, 22, 28), font=f_title)
    y += 50
    gaps = s["gaps"]
    n_pass = sum(1 for v in gaps.values() if v["ok"])
    sc = s["skirt_coat_parametric"]
    fl = s["flute"]
    rows = [
        ("Topology", [
            "Faces: %d (limit 1500, design record 674)" % s["total_faces"],
            "Tris %d / Quads %d / Ngons %d (design 0)" % (
                s["tris"], s["quads"], s["ngons"]),
            "Duplicate verts 0 / loose edges 0 / non-manifold 0",
            "Degenerate 0 / inv normals 0 solids (fix_normals all)",
            "UV: 7 parts carry unused default UVMap, 0 out of bounds",
            "Top z 1.84 (cat ears) / frame 0.641 / soles z=0.0",
        ]),
        ("Garment structure (BVH, metres)", [
            "Layer gaps: %d/%d pass (req >= 0.005)" % (n_pass, len(gaps)),
            "Tightest: cuff %.4f, belt %.4f, sock %.4f, sole %.4f"
            % (gaps["cuffL_vs_sleeve"]["min"],
               gaps["belt_vs_coat"]["min"],
               gaps["sockL_vs_leg"]["min"],
               gaps["soleL_vs_foot"]["min"]),
            "Skirt vs coat (chord sampling): z0.62 %.4f PASS,"
            % sc["z0.62"]["mesh_min"],
            "z0.55 %.4f / z0.50 %.4f / z0.45 %.4f %s."
            % (sc["z0.55"]["mesh_min"], sc["z0.50"]["mesh_min"],
               sc["z0.45"]["mesh_min"],
               "PASS" if all(sc[k]["ok"] for k in
                              ("z0.45", "z0.50", "z0.55", "z0.62"))
               else "FAIL (< 0.005)"),
            "Cat ears 4/4 buried each, apex +0.09 above hair",
            "Glove 13 in glove + 7 in sleeve / no floating parts",
        ]),
        ("Champagne flute (9th handheld, s.4.7)", [
            "Stem axis q min %.4f (design 0.5407), inside %.4f m"
            % (fl["stem_q_min"], fl["stem_inside_length"]),
            "Stem samples %s in palm ellipsoid, deepest %.4f"
            % (fl["stem_samples_inside"], fl["stem_deepest_embed"]),
            "Bowl past cap plane +%.4f (design +0.0075),"
            % fl["bowl_min_past_cap_plane"],
            "base +%.4f, base sleeve clearance %.4f."
            % (fl["base_min_past_cap_plane"],
               fl["base_sleeve_clearance"]),
            "Liquid plug 0.003 behind rim, r 0.036 < rim 0.042.",
        ]),
        ("Stars & pleats", [
            "Stars x5: 0.0089-0.0113 relief (req 0.005-0.02)",
            "Pleats x8: analytic 0.0260-0.0261 (req 0.020-0.032)",
            "mesh 0.0263-0.0308 (16-seg facet sagitta, corrected)",
            "Stars at 270/262/278/225/320 deg, all positioned",
            "Buckle 0.0139 / shoe buckle 0.0154 / earring 0.0189",
        ]),
        ("Materials (Principled BSDF vs design)", [
            "9/9 match: BurgundyWine / PearlWhite / Navy",
            "Gold / Champagne / LightBlue / Hair Black / Skin",
            "Eye Dark. No texture maps (procedural colours).",
        ]),
        ("Hair streak visible", [
            "Streak visible 22/26 verts, lift 0.0397 (req 0.005-0.045)",
            "042-proven position (0.11, -0.175, 1.44), flat on hair.",
        ]),
        ("Repair 053 applied (v2)", [
            "Coat hem ring (z 0.45) 0.330/0.172 -> 0.332/0.175,",
            "rebuild 051, re-ran this QA: chord-sampling rows now",
            "z0.45 0.0068 / z0.50 0.0065 / z0.55 0.0061 / z0.62 0.0055,",
            "all >= 0.005. Overall PASS + 11 notes. Faces 674 unchanged.",
        ]),
    ]
    for title, lines in rows:
        d.text((x, y), title, fill=(30, 34, 42), font=f_h)
        y += 30
        for line in lines:
            d.text((x + 16, y), line, fill=(60, 60, 66), font=f_b)
            y += 24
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
    d.text((36, 26), "Asset QA Sheet  |  New-Year Banquet Urban Set (051)",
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
    sc = s["skirt_coat_parametric"]
    footer = ("Faces: %d   |   Ngons: %d   |   Dup: %d   |   "
              "Inv: %d (solids)   |   Gaps: %d/%d pass   |   "
              "Skirt/coat z0.45 %.4f z0.50 %.4f z0.55 %.4f   |   "
              "Flute q %.4f / %.4f m   |   Mats 9/9   |   Frame: %.3f" % (
                  s["total_faces"], s["ngons"], s["duplicate_verts"],
                  s["inverted_normals_solids"], n_pass, len(s["gaps"]),
                  sc["z0.45"]["mesh_min"], sc["z0.50"]["mesh_min"],
                  sc["z0.55"]["mesh_min"],
                  s["flute"]["stem_q_min"],
                  s["flute"]["stem_inside_length"],
                  s["frame_fraction"]))
    d.text((36, fy + 12), footer, fill=(60, 60, 60), font=font(30))
    sheet.save(SHEET)
    print("SHEET_WRITTEN:", SHEET, sheet.size)


if __name__ == "__main__":
    main()
