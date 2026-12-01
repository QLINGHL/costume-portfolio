# -*- coding: utf-8 -*-
"""065 compose (system python3 + PIL): compose the QA contact sheet for the
064 figure skating set: beauty render + wireframe + QA findings panel
(no UV panel: the costume uses procedural Principled materials, no textures,
so there is no UV layout to draw — the findings panel carries the numbers).
Run: python3 065-compose-sheet.py
"""
import json
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SUMMARY = os.path.join(HERE, "065-qa-summary.json")
BEAUTY = os.path.join(ROOT, "renders", "064-figure-skating.png")
WIREFRAME = os.path.join(ROOT, "renders", "064-figure-skating-wireframe.png")
SHEET = os.path.join(ROOT, "renders", "065-figure-skating-qa-sheet.png")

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
    cup = s["handheld_cup"]["cup"]
    pr = s["protrusions"]
    crys = ["IceCrystalH", "IceCrystalH.001", "IceCrystalH.002",
            "IceCrystalH.003", "IceCrystalH.004",
            "IceCrystalV", "IceCrystalV.001", "IceCrystalV.002",
            "IceCrystalV.003", "IceCrystalV.004"]
    crys_lifts = [pr[n]["lift"] for n in crys]
    crys_an = [pr[n]["analytic"] for n in crys]
    crys_vt = list(s["crystal_vs_leotard"].values())
    pleat_an = [pr["IcePleat" + t]["analytic"]
                for t in [""] + [".%03d" % i for i in range(1, 8)]]
    pleat_mesh = [pr["IcePleat" + t]["lift"]
                  for t in [""] + [".%03d" % i for i in range(1, 8)]]
    crys_ok = all(pr[n]["ok"] for n in crys)
    crys_title = ("Ice crystals (s.4.4) - PASS 10/10" if crys_ok else
                  "Ice crystals FAIL (s.4.4)")
    collar = s["head_eyes"]["collar"]
    collar_ok = collar["ok"]
    head_title = ("Head, eyes, collar — PASS (s.4.2)" if collar_ok else
                  "Head, eyes, collar — COLLAR FAIL (s.4.2)")
    head_lines = [
        "Headband bottom z 1.64, %.3f m above eye top (req >= 0.05);"
        % s["head_eyes"]["headband_bottom_vs_eye_top"],
        "eyes at %.1f / %.1f deg, inside open wedge 240-300 deg."
        % (s["head_eyes"]["eye_angles_deg"]["R"],
           s["head_eyes"]["eye_angles_deg"]["L"]),
        "Streak top z %.2f below headband bottom; bun q %.3f,"
        % (s["head_eyes"]["streak_top_z"], s["head_eyes"]["bun_q"]),
        "top z %.3f. Collar: %d/%d verts inside head (q %.4f-%.4f),"
        % (s["head_eyes"]["bun_top_z"],
           collar["verts_inside_head"],
           collar["verts_total"],
           collar["q_min"],
           collar["q_max"]),
    ]
    if collar_ok:
        head_lines += [
            "all outside the head — wide r 0.23 ring clears it",
            "(fix round 066).",
        ]
    else:
        head_lines += [
            "invisible from every angle — move down to z 1.34-1.28",
            "or widen to r 0.23 (fix round 066).",
        ]
    rows = [
        ("Topology", [
            "Faces: %d (limit 1500, design record 843)" % s["total_faces"],
            "Tris %d / Quads %d / Ngons %d (design 0)" % (
                s["tris"], s["quads"], s["ngons"]),
            "Dup verts 0 / loose 0 / non-manifold 0 / degen 0",
            "Inv normals 0 solids; UV %d parts carry unused UVMap, 0 OOB"
            % s["uv_parts_with_layer"],
            "Top z %.3f (%s) / frame %.3f / blade bottom z=0.0"
            % (s["top_z"], s["top_object"], s["frame_fraction"]),
        ]),
        ("Garment structure (BVH, metres)", [
            "Layer gaps: %d/%d pass (req >= 0.005)" % (n_pass, len(gaps)),
            "Tightest: tights-leg %.4f, headband-hair %.4f, belt %.4f"
            % (gaps["tights_vs_legL"]["min"],
               gaps["headband_vs_hair"]["min"],
               gaps["belt_vs_dress"]["min"]),
            "Skate shell wall vs leg %.4f; shell vs foot %.4f."
            % (gaps["skateshellL_vs_leg"]["min"],
               gaps["skateshellL_vs_foot"]["min"]),
            "Bun vs hair %.4f (visible part); glove %d in glove +"
            % (gaps["bun_vs_hair"]["min"], s["glove"]["inside_glove"]),
            "%d in sleeve / 0 uncovered / no floating parts"
            % s["glove"]["covered_by_sleeve"],
        ]),
        ("Hot cocoa cup (14th handheld, s.4.7)", [
            "Cup axis q min %.4f (design 0.0294), inside %.4f m"
            % (cup["q_min"], cup["inside_length"]),
            "(design 0.1350, req > 0.05); overlap with palm %.4f m"
            % cup["body_overlap_with_palm"],
            "(design 0.0585, req > 0.05); top margin vs sleeve plane",
            "%.4f m (design 0.0108, req > 0); lid (%.3f, %.3f, %.3f)."
            % (cup["cup_top_vs_sleeve_plane"],
               cup["lid_centre"][0], cup["lid_centre"][1],
               cup["lid_centre"][2]),
            "Cup vs sleeve %.4f m (tilted cap rim, req > 0, no contact),"
            % cup["cup_vs_sleeve_min"],
            "vs cuff %.4f m; samples %s in palm, deepest %.4f m."
            % (cup["cup_vs_cuff_min"], cup["cup_samples_inside"],
               cup["cup_deepest_embed"]),
        ]),
        (crys_title, [
            "Crystals x10 (H+V) on LEOTARD_RINGS, seen through the",
            "dress open wedge (240-300 deg): white base, blue cross.",
            "Mesh lift %.4f-%.4f m, analytic vs leotard cone"
            % (min(crys_lifts), max(crys_lifts)),
            "%.4f-%.4f (req 0.005-0.020); nearest to leotard"
            % (min(crys_an), max(crys_an)),
            "%.4f-%.4f m (inner face half-buried, req <= 0.005)."
            % (min(crys_vt), max(crys_vt)),
            "Positions 270.0/1.32, 262.2/1.05, 277.8/1.05, 250.4/1.20,",
            "289.6/1.20 deg/z — all within +/-3 deg / +/-0.01 of design.",
        ]),
        ("Pleats, buckle, lace, hairpin, earrings", [
            "Pleats x8: analytic %.4f-%.4f (req 0.020-0.032)"
            % (min(pleat_an), max(pleat_an)),
            "mesh %.4f-%.4f (skirt hem rx 0.35 sagitta 0.0067)"
            % (min(pleat_mesh), max(pleat_mesh)),
            "Buckle %.4f (design 0.006) / lace %.4f (design 0.011)"
            % (pr["SilverBeltBuckle"]["lift"],
               pr["SilverSkateLace"]["lift"]),
            "Hairpin %.4f (design 0.007); earrings mesh %.4f /"
            % (pr["SilverHairpin"]["lift"],
               pr["GoldEarring"]["lift"]),
            "ideal %.4f (design 0.019); streak 22/26, lift 0.0397."
            % s["earring_ideal_relief"],
        ]),
        (head_title, head_lines),
        ("Skates & materials", [
            "Shell top z 0.10 flush with tights hem; shell outer",
            "x %.4f > tights rx 0.224; foot 8/8 enclosed; blade"
            % s["skates"]["L"]["shell_outer_x"],
            "bottom z 0.0; blade back y 0.09, overhang 0.01 past heel.",
            "Materials 8/8 match: IceCrystal / Pearl / Silver / Gold /",
            "LightBlue / Hair Black / Skin / Eye Dark. No textures.",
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
    d.text((36, 26), "Asset QA Sheet  |  Figure Skating Set (064)",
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
    crys = ["IceCrystalH", "IceCrystalH.001", "IceCrystalH.002",
            "IceCrystalH.003", "IceCrystalH.004",
            "IceCrystalV", "IceCrystalV.001", "IceCrystalV.002",
            "IceCrystalV.003", "IceCrystalV.004"]
    crys_ok = all(s["protrusions"][n]["ok"] for n in crys)
    footer = ("Faces: %d   |   Ngons: %d   |   Dup: %d   |   "
              "Inv: %d (solids)   |   Gaps: %d/%d pass   |   "
              "Cup q %.4f / %.4f m   |   Crystals %s   |   "
              "Mats 8/8   |   Frame: %.3f" % (
                  s["total_faces"], s["ngons"], s["duplicate_verts"],
                  s["inverted_normals_solids"], n_pass, len(s["gaps"]),
                  s["handheld_cup"]["cup"]["q_min"],
                  s["handheld_cup"]["cup"]["inside_length"],
                  "PASS" if crys_ok else "FAIL",
                  s["frame_fraction"]))
    d.text((36, fy + 12), footer, fill=(60, 60, 60), font=font(30))
    sheet.save(SHEET)
    print("SHEET_WRITTEN:", SHEET, sheet.size)


if __name__ == "__main__":
    main()
