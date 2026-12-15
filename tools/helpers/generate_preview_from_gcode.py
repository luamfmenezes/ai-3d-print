"""Render a sliced G-code as a PNG preview (iso view + top view), coloured by feature type.
usage: python3 generate_preview_from_gcode.py in.gcode out.png [title]
"""
import math
import re
import sys

from PIL import Image, ImageDraw, ImageFont

COLORS = {
    "Outer wall": (255, 140, 0),
    "Inner wall": (255, 214, 102),
    "Overhang wall": (230, 80, 80),
    "Sparse infill": (178, 34, 34),
    "Internal solid infill": (160, 60, 200),
    "Top surface": (230, 60, 60),
    "Bottom surface": (90, 160, 230),
    "Ironing": (60, 200, 120),
    "Bridge": (60, 120, 220),
    "Skirt": (120, 120, 120),
    "Brim": (120, 120, 120),
    "Gap infill": (255, 255, 255),
}
DEFAULT = (200, 200, 200)


def parse(path):
    segs = []  # (x0,y0,x1,y1,z,type)
    x = y = z = 0.0
    e_abs = True
    e = 0.0
    typ = "?"
    num = re.compile(r"([XYZEF])(-?[\d.]+)")
    for line in open(path, errors="ignore"):
        if line.startswith(";TYPE:"):
            typ = line[6:].strip()
            continue
        if line.startswith("M83"):
            e_abs = False
        elif line.startswith("M82"):
            e_abs = True
        if not (line.startswith("G1 ") or line.startswith("G0 ") or line.startswith("G2") or line.startswith("G3")):
            continue
        code = line.split(";", 1)[0]
        vals = dict(num.findall(code))
        nx = float(vals.get("X", x))
        ny = float(vals.get("Y", y))
        nz = float(vals.get("Z", z))
        extr = False
        if "E" in vals:
            ev = float(vals["E"])
            de = ev - e if e_abs else ev
            if e_abs:
                e = ev
            extr = de > 0
        if extr and (nx != x or ny != y):
            segs.append((x, y, nx, ny, nz, typ))
        x, y, z = nx, ny, nz
    return segs


def render(segs, out, title):
    xs = [s[0] for s in segs] + [s[2] for s in segs]
    ys = [s[1] for s in segs] + [s[3] for s in segs]
    zmax = max(s[4] for s in segs)
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    span = max(max(xs) - min(xs), max(ys) - min(ys))

    W, H = 1600, 900
    img = Image.new("RGB", (W, H), (36, 40, 52))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 22)
        big = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 30)
    except OSError:
        font = big = ImageFont.load_default()

    # iso view (left)
    s_iso = 900 / (span * 1.45)
    c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))
    zk = 2.0  # mild vertical exaggeration so a thin part reads as 3D

    def iso(px, py, pz):
        u = ((px - cx) - (py - cy)) * c30
        v = ((px - cx) + (py - cy)) * s30
        return 440 + u * s_iso, 470 - v * s_iso - pz * zk * s_iso

    for x0, y0, x1, y1, z, t in sorted(segs, key=lambda s: s[4]):
        base = COLORS.get(t, DEFAULT)
        shade = 0.55 + 0.45 * (z / zmax)
        col = tuple(int(c * shade) for c in base)
        d.line([iso(x0, y0, z), iso(x1, y1, z)], fill=col, width=2)

    # top view (right)
    s_top = 700 / span
    ox, oy = 1200, 470
    for x0, y0, x1, y1, z, t in sorted(segs, key=lambda s: s[4]):
        col = COLORS.get(t, DEFAULT)
        d.line([(ox + (x0 - cx) * s_top, oy - (y0 - cy) * s_top),
                (ox + (x1 - cx) * s_top, oy - (y1 - cy) * s_top)], fill=col, width=1)

    d.text((30, 20), title, fill=(240, 240, 240), font=big)
    d.text((30, 60), "esquerda: vista 3D (altura exagerada 2x)   direita: vista de cima", fill=(180, 180, 190), font=font)
    used = []
    for s in segs:
        if s[5] not in used:
            used.append(s[5])
    lx, ly = 30, H - 40 - 30 * ((len(used) + 2) // 3)
    for i, t in enumerate(used):
        px, py = lx + (i % 3) * 330, ly + (i // 3) * 30
        d.rectangle([px, py + 4, px + 18, py + 22], fill=COLORS.get(t, DEFAULT))
        d.text((px + 26, py), t, fill=(220, 220, 220), font=font)
    img.save(out)


if __name__ == "__main__":
    g, o = sys.argv[1], sys.argv[2]
    title = sys.argv[3] if len(sys.argv) > 3 else g
    segs = [s for s in parse(g) if s[5] not in ("Custom", "Skirt")]
    print(len(segs), "segments")
    render(segs, o, title)
