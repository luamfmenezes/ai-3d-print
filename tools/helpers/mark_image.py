"""Mark a photo with lettered lines / points / boxes, to ask the user "which measure is A?" on the board,
or to show what was measured. Coordinates are pixels in the input photo.

usage:
  python3 mark_image.py in.jpg out.png --line "A=x1,y1 x2,y2" --point "B=x,y" --box "C=x1,y1 x2,y2"
         [--text "A=~640 mm?"] [--crop "x1,y1 x2,y2"] [--title "Which width is A?"] [--max 1600]
Then:  node tools/sketchboard/cli.mjs image out.png --label "..."   (puts it on the board)
--text "A=..." adds a caption next to mark A (e.g. the estimate, or "?").
"""
import argparse
import re

from PIL import Image, ImageDraw, ImageFont

COLORS = [(224, 49, 49), (112, 72, 232), (25, 113, 194), (47, 158, 68), (240, 140, 0), (214, 51, 108)]


def pts(s):
    return [tuple(map(float, p.split(","))) for p in s.split()]


def named(s, i):
    m = re.match(r"^\s*([^=]+?)\s*=(.*)$", s)
    return (m.group(1), m.group(2)) if m and not re.match(r"^[\d.,\s-]+$", m.group(1)) else (chr(65 + i), s)


def font(size):
    for f in ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Helvetica.ttc"]:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src"), ap.add_argument("out")
    ap.add_argument("--line", action="append", default=[])
    ap.add_argument("--point", action="append", default=[])
    ap.add_argument("--box", action="append", default=[])
    ap.add_argument("--text", action="append", default=[])
    ap.add_argument("--crop")
    ap.add_argument("--title")
    ap.add_argument("--max", type=int, default=1600)
    a = ap.parse_args()

    im = Image.open(a.src).convert("RGB")
    ox = oy = 0
    if a.crop:
        (x1, y1), (x2, y2) = pts(a.crop)
        ox, oy = min(x1, x2), min(y1, y2)
        im = im.crop((int(ox), int(oy), int(max(x1, x2)), int(max(y1, y2))))
    k = min(1.0, a.max / max(im.size))
    if k < 1:
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    T = lambda p: ((p[0] - ox) * k, (p[1] - oy) * k)  # noqa: E731
    d = ImageDraw.Draw(im)
    w = max(3, round(max(im.size) / 300))
    f = font(max(18, round(max(im.size) / 40)))
    texts = dict(named(t, i) for i, t in enumerate(a.text))
    i = 0

    def tag(name, at, col, center=False):
        label = name + (f"  {texts[name]}" if name in texts else "")
        x, y = at
        bb = d.textbbox((0, 0), label, font=f)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        if center:
            x, y = x - tw / 2, y - th / 2
        x = min(max(4, x), im.width - tw - 12)
        y = min(max(4, y), im.height - th - 12)
        d.rounded_rectangle([x - 6, y - 4, x + tw + 6, y + th + 10], radius=6, fill=col)
        d.text((x, y), label, font=f, fill="white")

    for s in a.line:
        name, rest = named(s, i)
        col = COLORS[i % len(COLORS)]
        p, q = map(T, pts(rest))
        d.line([p, q], fill="white", width=w + 4)
        d.line([p, q], fill=col, width=w)
        dx, dy = q[0] - p[0], q[1] - p[1]
        n = (dx * dx + dy * dy) ** 0.5 or 1
        nx, ny = -dy / n * w * 4, dx / n * w * 4
        for c in (p, q):  # end ticks, like a dimension line
            d.line([(c[0] - nx, c[1] - ny), (c[0] + nx, c[1] + ny)], fill=col, width=w)
        tag(name, ((p[0] + q[0]) / 2 + nx * 2.5, (p[1] + q[1]) / 2 + ny * 2.5), col, center=True)
        i += 1
    for s in a.point:
        name, rest = named(s, i)
        col = COLORS[i % len(COLORS)]
        (x, y), = map(T, pts(rest))
        r = w * 3
        d.ellipse([x - r, y - r, x + r, y + r], outline="white", width=w + 3)
        d.ellipse([x - r, y - r, x + r, y + r], outline=col, width=w)
        tag(name, (x + r + 6, y - r), col)
        i += 1
    for s in a.box:
        name, rest = named(s, i)
        col = COLORS[i % len(COLORS)]
        p, q = map(T, pts(rest))
        box = [min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])]
        d.rectangle(box, outline="white", width=w + 4)
        d.rectangle(box, outline=col, width=w)
        tag(name, (box[0], box[1] - f.size - 18), col)
        i += 1
    if a.title:
        bar = f.size + 24
        canvas = Image.new("RGB", (im.width, im.height + bar), "white")
        canvas.paste(im, (0, bar))
        ImageDraw.Draw(canvas).text((12, 10), a.title, font=f, fill=(30, 30, 30))
        im = canvas
    im.save(a.out)
    print(a.out, im.size)


if __name__ == "__main__":
    main()
