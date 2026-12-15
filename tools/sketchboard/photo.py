"""Normalize a phone photo: rotate upright (EXIF orientation), keep it full size for measuring,
and write a lighter copy for the board.
usage: python3 photo.py <in> <original_out.jpg> <board_out.jpg>
prints JSON: {"size": [w, h], "preview": [w, h], "focal_mm": .., "focal_35mm": ..}
"""
import json
import subprocess
import sys
import tempfile

from PIL import Image, ImageOps

src, original, board = sys.argv[1:4]

try:
    im = Image.open(src)
    im.load()
except Exception:
    # HEIC and friends: let macOS convert first
    tmp = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False).name
    subprocess.run(["sips", "-s", "format", "jpeg", src, "--out", tmp], check=True, capture_output=True)
    im = Image.open(tmp)
    im.load()

exif = im.getexif()
sub = exif.get_ifd(0x8769) if exif else {}
focal = sub.get(0x920A)  # FocalLength
focal35 = sub.get(0xA405)  # FocalLengthIn35mmFilm
up = ImageOps.exif_transpose(im).convert("RGB")
if exif and 0x0112 in exif:
    del exif[0x0112]  # orientation is now baked in
up.save(original, "JPEG", quality=95, exif=exif.tobytes() if exif else b"")

prev = up.copy()
prev.thumbnail((1800, 1800))
prev.save(board, "JPEG", quality=85)

print(json.dumps({
    "size": list(up.size),
    "preview": list(prev.size),
    "focal_mm": float(focal) if focal else None,
    "focal_35mm": int(focal35) if focal35 else None,
}))
