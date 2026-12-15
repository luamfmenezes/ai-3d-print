"""Cross-section of a sliced G-code: every extrusion crossing a vertical plane, drawn as bead rectangles.
usage: python3 generate_section_from_gcode.py in.gcode out.png [title] [--axis x|y] [--at <mm>]
Default plane: x = centre of the tallest object (the part that reaches above 1.2 mm), so it cuts through its middle.
"""
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from generate_preview_from_gcode import COLORS, DEFAULT, parse  # noqa: E402

LW, LH = 0.42, 0.2  # bead width and layer height (mm)


def main():
    args = sys.argv[1:]
    axis, at = "x", None
    if "--axis" in args:
        i = args.index("--axis"); axis = args[i + 1]; del args[i:i + 2]
    if "--at" in args:
        i = args.index("--at"); at = float(args[i + 1]); del args[i:i + 2]
    g, out = args[0], args[1]
    title = args[2] if len(args) > 2 else "Corte"
    segs = [s for s in parse(g) if s[5] not in ("Custom", "Skirt")]
    a, b = (0, 1) if axis == "x" else (1, 0)  # a: cut coordinate, b: coordinate along the section
    tall = [s for s in segs if s[4] > 1.25]
    if at is None:
        vals = [s[a] for s in tall] + [s[a + 2] for s in tall]
        at = (min(vals) + max(vals)) / 2
    lo_b = min(min(s[b], s[b + 2]) for s in tall)
    hi_b = max(max(s[b], s[b + 2]) for s in tall)

    beads = []  # (u, z, w, type)
    for s in segs:
        p0, p1 = s[a], s[a + 2]
        q0, q1 = s[b], s[b + 2]
        z = s[4]
        if abs(p1 - p0) > 1e-6 and min(p0, p1) <= at <= max(p0, p1):
            t = (at - p0) / (p1 - p0)
            u = q0 + t * (q1 - q0)
            beads.append((u, z, LW, s[5]))
        elif abs(p0 - at) < LW / 2 and abs(p1 - at) < LW / 2:  # runs along the plane
            beads.append(((q0 + q1) / 2, z, abs(q1 - q0) + LW, s[5]))
    beads = [x for x in beads if lo_b - 2 <= x[0] <= hi_b + 2]

    zmax = max(x[1] for x in beads)
    W, H = 1800, 620
    margin = 60
    sc = (W - 2 * margin) / (hi_b - lo_b + 4)
    sz = sc * 3  # vertical scale x3 so layers can be read
    base_y = H - 140
    img = Image.new("RGB", (W, H), (36, 40, 52))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 22)
        big = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 30)
    except OSError:
        font = big = ImageFont.load_default()

    def X(u):
        return margin + (u - lo_b + 2) * sc

    def Y(z):
        return base_y - z * sz

    for u, z, w, t in sorted(beads, key=lambda x: x[1]):
        col = COLORS.get(t, DEFAULT)
        d.rectangle([X(u - w / 2), Y(z), X(u + w / 2), Y(z - LH)], fill=col, outline=(30, 30, 30))
    # mm ruler
    for mm in range(0, int(hi_b - lo_b) + 1, 10):
        x = X(lo_b + mm)
        d.line([x, base_y + 10, x, base_y + 20], fill=(160, 160, 170), width=2)
        d.text((x - 10, base_y + 24), f"{mm}", fill=(160, 160, 170), font=font)
    d.text((30, 20), title, fill=(240, 240, 240), font=big)
    d.text((30, 60), f"plano {axis} = {at:.1f} mm do G-code; altura x3 para ler as camadas; regua em mm",
           fill=(180, 180, 190), font=font)
    used = []
    for x in beads:
        if x[3] not in used:
            used.append(x[3])
    for i, t in enumerate(used):
        px, py = 30 + i * 260, H - 50
        d.rectangle([px, py + 4, px + 18, py + 22], fill=COLORS.get(t, DEFAULT))
        d.text((px + 26, py), t, fill=(220, 220, 220), font=font)
    img.save(out)
    print(len(beads), "beads; zmax", zmax)


if __name__ == "__main__":
    main()
