"""Estimate real sizes from pixels in a photo, with an error bar.

Two modes (pixel coordinates are in the ORIGINAL photo, e.g. boards/<b>/uploads/*.jpg):

1) scale: one or more known lengths lying in the same plane as what you measure, roughly facing the camera
   python3 measure.py photo.jpg --ref "812,1990 2410,1985=300mm" --seg "A=900,400 2300,410" --seg "B=..."

2) plane: four corners of a known rectangle on the plane (A4 sheet 210x297, a door, a tile, a TV of known size).
   Corrects perspective, so the photo can be at an angle. Order: top-left, top-right, bottom-right, bottom-left.
   python3 measure.py photo.jpg --plane "x,y x,y x,y x,y=210x297mm" --seg "A=..." [--rectify out.png]

Lengths: mm, cm or m (e.g. "=30cm", "=1.2m"). --click-px is how far off a picked point may be (default 3 px).
Prints a table with each length and its ± (1 sigma) from pick error; out-of-plane depth is NOT in the ± (see notes).
--json prints machine-readable output instead.
"""
import argparse
import json
import math
import re
import sys

import numpy as np

UNIT = {"mm": 1.0, "cm": 10.0, "m": 1000.0}


def parse_pts(s):
    return [tuple(map(float, p.split(","))) for p in s.replace(";", " ").split()]


def parse_len(s):
    m = re.fullmatch(r"\s*([\d.]+)\s*(mm|cm|m)?\s*", s.replace(",", "."))
    if not m:
        raise SystemExit(f"bad length: {s!r} (use e.g. 300mm, 30cm, 1.2m)")
    return float(m.group(1)) * UNIT[m.group(2) or "mm"]


def parse_named(s, default):
    name, _, rest = s.partition("=") if re.match(r"^\s*[A-Za-z_][\w ]*=", s) else ("", "", s)
    return (name.strip() or default), rest


def homography(src, dst):
    """3x3 H with dst ~ H @ src (DLT, >= 4 points)."""
    A = []
    for (x, y), (u, v) in zip(src, dst):
        A.append([-x, -y, -1, 0, 0, 0, u * x, u * y, u])
        A.append([0, 0, 0, -x, -y, -1, v * x, v * y, v])
    _, _, vt = np.linalg.svd(np.asarray(A))
    H = vt[-1].reshape(3, 3)
    return H / H[2, 2]


def apply(H, pts):
    p = np.c_[np.asarray(pts, float), np.ones(len(pts))] @ H.T
    return p[:, :2] / p[:, 2:3]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", nargs="?")
    ap.add_argument("--ref", action="append", default=[], help='"x1,y1 x2,y2=300mm" (repeatable)')
    ap.add_argument("--plane", help='"x,y x,y x,y x,y=WxHmm" corners TL TR BR BL of a known rectangle')
    ap.add_argument("--seg", action="append", default=[], help='"A=x1,y1 x2,y2" a length to measure (repeatable)')
    ap.add_argument("--click-px", type=float, default=3.0)
    ap.add_argument("--rectify", help="plane mode: write a top-down, mm-scaled picture of the plane")
    ap.add_argument("--rectify-margin", type=float, default=0.5, help="extra area around the rectangle, as a fraction of its size")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not a.ref and not a.plane:
        ap.error("give --ref (scale mode) or --plane (perspective mode)")

    segs = []
    for i, s in enumerate(a.seg):
        name, rest = parse_named(s, chr(65 + i))
        p = parse_pts(rest)
        if len(p) != 2:
            ap.error(f"--seg needs two points: {s}")
        segs.append((name, p))

    e = a.click_px
    rng = np.random.default_rng(0)
    out = {"mode": "plane" if a.plane else "scale", "results": [], "notes": []}

    if a.plane:
        pts_s, _, size = a.plane.rpartition("=")
        quad = parse_pts(pts_s)
        if len(quad) != 4:
            ap.error("--plane needs 4 points")
        m = re.fullmatch(r"\s*([\d.]+)\s*x\s*([\d.]+)\s*(mm|cm|m)?\s*", size.replace(",", "."))
        if not m:
            ap.error("--plane size like 210x297mm")
        W, Hh = float(m.group(1)) * UNIT[m.group(3) or "mm"], float(m.group(2)) * UNIT[m.group(3) or "mm"]
        rect = [(0, 0), (W, 0), (W, Hh), (0, Hh)]
        H = homography(quad, rect)
        # check: side lengths of the quad in mm should match (sanity on corner order)
        for name, (p, q) in segs:
            mm = float(np.linalg.norm(np.subtract(*apply(H, [p, q]))))
            # Monte Carlo over pick error on the 4 corners and the 2 endpoints
            samples = []
            for _ in range(300):
                Hn = homography(np.asarray(quad) + rng.normal(0, e, (4, 2)), rect)
                pq = np.asarray([p, q]) + rng.normal(0, e, (2, 2))
                samples.append(np.linalg.norm(np.subtract(*apply(Hn, pq))))
            px = math.dist(p, q)
            out["results"].append({"name": name, "px": round(px, 1), "mm": round(mm, 1), "pm_mm": round(float(np.std(samples)), 1)})
        out["notes"].append("Plane mode: valid only for points ON the rectangle's plane. Anything sticking out of it reads wrong.")
        if a.rectify:
            from PIL import Image
            im = Image.open(a.image)
            k = max(1.0, min(4.0, 2400 / (max(W, Hh) * (1 + 2 * a.rectify_margin))))  # px per mm
            mx, my = W * a.rectify_margin, Hh * a.rectify_margin
            ow, oh = int((W + 2 * mx) * k), int((Hh + 2 * my) * k)
            out_pts = [((x + mx) * k, (y + my) * k) for x, y in rect]
            Hinv = homography(out_pts, quad)  # output px -> input px
            co = tuple((Hinv.flatten() / Hinv[2, 2])[:8])
            rim = im.transform((ow, oh), Image.PERSPECTIVE, co, Image.BICUBIC)
            from PIL import ImageDraw
            d = ImageDraw.Draw(rim)
            step = 10 if max(W, Hh) <= 400 else 50 if max(W, Hh) <= 2000 else 100
            for xmm in np.arange(-mx - (-mx % step), W + mx, step):
                X = (xmm + mx) * k
                d.line([(X, 0), (X, oh)], fill=(112, 72, 232) if xmm % (step * 5) else (224, 49, 49), width=1)
            for ymm in np.arange(-my - (-my % step), Hh + my, step):
                Y = (ymm + my) * k
                d.line([(0, Y), (ow, Y)], fill=(112, 72, 232) if ymm % (step * 5) else (224, 49, 49), width=1)
            d.text((8, 8), f"grid {step} mm (red every {step * 5} mm), {k:.2f} px/mm", fill=(224, 49, 49))
            rim.save(a.rectify)
            out["rectified"] = {"file": a.rectify, "px_per_mm": round(k, 3), "origin_px": [round(mx * k), round(my * k)]}
    else:
        refs = []
        for r in a.ref:
            pts_s, _, ln = r.rpartition("=")
            p = parse_pts(pts_s)
            if len(p) != 2:
                ap.error(f"--ref needs two points: {r}")
            px = math.dist(*p)
            refs.append({"px": px, "mm": parse_len(ln), "scale": parse_len(ln) / px})
        scales = np.array([r["scale"] for r in refs])
        s = float(scales.mean())
        rel_ref = min(math.sqrt(2) * e / r["px"] for r in refs) / math.sqrt(len(refs))
        out["mm_per_px"] = round(s, 5)
        if len(refs) > 1:
            spread = float((scales.max() - scales.min()) / s)
            out["ref_spread_pct"] = round(spread * 100, 1)
            if spread > 0.03:
                out["notes"].append(f"References disagree by {spread*100:.1f}%: perspective or they are not in the same plane. "
                                    "Prefer --plane with a known rectangle, or a photo taken square to the surface.")
        for name, (p, q) in segs:
            px = math.dist(p, q)
            rel = math.hypot(math.sqrt(2) * e / px, rel_ref)
            if len(refs) > 1:
                rel = math.hypot(rel, float(scales.std() / s))
            out["results"].append({"name": name, "px": round(px, 1), "mm": round(px * s, 1), "pm_mm": round(px * s * rel, 1)})
        out["notes"].append("Scale mode: assumes the segments are in the reference's plane and that plane faces the camera. "
                            "Depth differences scale the error: 10% farther from the camera reads ~10% smaller.")

    if a.json:
        print(json.dumps(out, indent=1))
        return
    if "mm_per_px" in out:
        print(f"scale: {out['mm_per_px']} mm/px" + (f"  (refs spread {out['ref_spread_pct']}%)" if "ref_spread_pct" in out else ""))
    print(f"{'name':<10}{'px':>9}{'mm':>10}{'±mm':>8}{'±%':>7}")
    for r in out["results"]:
        pct = 100 * r["pm_mm"] / r["mm"] if r["mm"] else 0
        print(f"{r['name']:<10}{r['px']:>9}{r['mm']:>10}{r['pm_mm']:>8}{pct:>6.1f}%")
    if "rectified" in out:
        print(f"rectified → {out['rectified']['file']} ({out['rectified']['px_per_mm']} px/mm)")
    for n in out["notes"]:
        print("note:", n)


if __name__ == "__main__":
    main()
