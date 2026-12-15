"""Inspect a mesh (3D scan or exported model), render shaded views with dimensions, convert to STL in mm.

usage:
  python3 generate_preview_from_mesh.py <mesh> [--png out.png] [--views iso,front,top,right] [--size 700]
         [--units auto|mm|cm|m] [--to-stl out.stl] [--thumb out.png --thumb-size 300] [--title "..."]

Reads .stl (ascii/binary), .obj, .ply (ascii / binary little-endian, faces optional), .usdz/.usda/.usdc
(via macOS `usdcat`). Prints JSON: format, vertices, triangles, units (guessed), bbox and size in mm.
Units: phone scanners (3d Scanner App, Polycam, Scaniverse, Object Capture) write metres; 'auto' takes
metres when the biggest side is under 10 units, else mm. Pass --units to be sure.
Views are orthographic: front looks along +Y (X right, Z up), top looks down -Z, right looks along -X;
the file's own up axis is kept (OBJ/glTF/USD scans are usually Y-up: pass --y-up to turn Y into Z).
"""
import argparse
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

import numpy as np


# ---------------------------------------------------------------- readers
def read_stl(path):
    data = open(path, "rb").read()
    if len(data) >= 84:
        n = struct.unpack("<I", data[80:84])[0]
        if 84 + n * 50 == len(data):
            rec = np.frombuffer(data[84:], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), count=n)
            v = rec["v"].reshape(-1, 3).astype(float)
            return v, np.arange(len(v)).reshape(-1, 3)
    txt = data.decode("ascii", "ignore")
    v = np.array(re.findall(r"vertex\s+(\S+)\s+(\S+)\s+(\S+)", txt), float)
    return v, np.arange(len(v)).reshape(-1, 3)


def read_obj(path):
    vs, fs = [], []
    for line in open(path, errors="ignore"):
        if line.startswith("v "):
            vs.append(line.split()[1:4])
        elif line.startswith("f "):
            idx = [int(t.split("/")[0]) for t in line.split()[1:]]
            idx = [i - 1 if i > 0 else len(vs) + i for i in idx]
            fs += [[idx[0], idx[k], idx[k + 1]] for k in range(1, len(idx) - 1)]
    return np.array(vs, float), np.array(fs, int).reshape(-1, 3)


PLY_T = {"char": "i1", "uchar": "u1", "short": "i2", "ushort": "u2", "int": "i4", "uint": "u4", "float": "f4", "double": "f8",
         "int8": "i1", "uint8": "u1", "int16": "i2", "uint16": "u2", "int32": "i4", "uint32": "u4", "float32": "f4", "float64": "f8"}


def read_ply(path):
    f = open(path, "rb")
    header, elems = [], []
    while True:
        line = f.readline().decode("ascii", "ignore").strip()
        header.append(line)
        if line.startswith("element"):
            _, name, n = line.split()
            elems.append({"name": name, "n": int(n), "props": []})
        elif line.startswith("property"):
            elems[-1]["props"].append(line.split()[1:])
        elif line == "end_header":
            break
    fmt = next(l.split()[1] for l in header if l.startswith("format"))
    V, F = None, []
    if fmt == "ascii":
        rest = f.read().decode("ascii", "ignore").split("\n")
        i = 0
        for el in elems:
            rows = rest[i:i + el["n"]]
            i += el["n"]
            if el["name"] == "vertex":
                names = [p[-1] for p in el["props"]]
                ix = [names.index(c) for c in "xyz"]
                V = np.array([[float(r.split()[k]) for k in ix] for r in rows])
            elif el["name"] == "face":
                for r in rows:
                    t = list(map(int, r.split()))
                    F += [[t[1], t[k], t[k + 1]] for k in range(2, t[0] + 1)]
    else:
        end = "<" if "little" in fmt else ">"
        for el in elems:
            if all(p[0] != "list" for p in el["props"]):
                dt = np.dtype([(p[1], end + PLY_T[p[0]]) for p in el["props"]])
                arr = np.frombuffer(f.read(dt.itemsize * el["n"]), dt, count=el["n"])
                if el["name"] == "vertex":
                    V = np.stack([arr["x"], arr["y"], arr["z"]], 1).astype(float)
            else:  # faces: list uchar int vertex_indices (+ maybe other scalar props)
                props = el["props"]
                for _ in range(el["n"]):
                    for p in props:
                        if p[0] == "list":
                            cnt = struct.unpack(end + PLY_T[p[1]], f.read(np.dtype(PLY_T[p[1]]).itemsize))[0]
                            dt = np.dtype(end + PLY_T[p[2]])
                            idx = np.frombuffer(f.read(dt.itemsize * cnt), dt)
                            if el["name"] == "face":
                                F += [[idx[0], idx[k], idx[k + 1]] for k in range(1, cnt - 1)]
                        else:
                            f.read(np.dtype(PLY_T[p[0]]).itemsize)
    return V, np.array(F, int).reshape(-1, 3)


def read_usd(path):
    out = tempfile.NamedTemporaryFile(suffix=".usda", delete=False).name
    subprocess.run(["usdcat", "--flatten", path, "-o", out], check=True, capture_output=True)
    txt = open(out, errors="ignore").read()
    mpu = re.search(r"metersPerUnit\s*=\s*([\d.e-]+)", txt)
    Vs, Fs, off = [], [], 0
    for m in re.finditer(r"def Mesh\b.*?\n\s*}\s*\n", txt, re.S):
        block = m.group(0)
        pts = re.search(r"point3f\[\] points\s*=\s*\[(.*?)\]", block, re.S)
        if not pts:
            continue
        v = np.array(re.findall(r"\(([^,()]+),\s*([^,()]+),\s*([^,()]+)\)", pts.group(1)), float)
        cnt = re.search(r"int\[\] faceVertexCounts\s*=\s*\[(.*?)\]", block, re.S)
        idx = re.search(r"int\[\] faceVertexIndices\s*=\s*\[(.*?)\]", block, re.S)
        if cnt and idx:
            c = list(map(int, cnt.group(1).replace(",", " ").split()))
            ii = list(map(int, idx.group(1).replace(",", " ").split()))
            k = 0
            for n in c:
                Fs += [[off + ii[k], off + ii[k + j], off + ii[k + j + 1]] for j in range(1, n - 1)]
                k += n
        Vs.append(v)
        off += len(v)
    if not Vs:
        raise SystemExit("no mesh found in USD file")
    meters = float(mpu.group(1)) if mpu else 0.01  # USD default is centimetres
    return np.concatenate(Vs), np.array(Fs, int).reshape(-1, 3), meters * 1000  # also: scale to mm


def load(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".stl":
        return (*read_stl(path), None)
    if ext == ".obj":
        return (*read_obj(path), None)
    if ext == ".ply":
        return (*read_ply(path), None)
    if ext in (".usdz", ".usda", ".usdc", ".usd"):
        return read_usd(path)
    raise SystemExit(f"unsupported: {ext} (glb/gltf/3mf: insert straight into SolidCraft with file.insert_mesh)")


def write_stl(path, V, F):
    tri = V[F].astype("<f4")
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    rec = np.zeros(len(F), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    rec["n"], rec["v"] = n, tri
    with open(path, "wb") as f:
        f.write(b"generate_preview_from_mesh".ljust(80, b" "))
        f.write(struct.pack("<I", len(F)))
        f.write(rec.tobytes())


# ---------------------------------------------------------------- render
VIEWS = {  # right vector, up vector (screen); view direction = up x right
    "front": ((1, 0, 0), (0, 0, 1)),
    "back": ((-1, 0, 0), (0, 0, 1)),
    "right": ((0, 1, 0), (0, 0, 1)),
    "left": ((0, -1, 0), (0, 0, 1)),
    "top": ((1, 0, 0), (0, 1, 0)),
    "bottom": ((1, 0, 0), (0, -1, 0)),
    "iso": ((0.7071, -0.7071, 0), (-0.4082, -0.4082, 0.8165)),
}


def render(V, F, view, size, color=(112, 72, 232), bg=(255, 255, 255), dims=True, label=True):
    from PIL import Image, ImageDraw, ImageFont
    r, u = np.array(VIEWS[view][0], float), np.array(VIEWS[view][1], float)
    fwd = np.cross(u, r)  # pointing into the screen
    P = np.stack([V @ r, V @ u], 1)
    depth = V @ fwd
    lo, hi = P.min(0), P.max(0)
    span = max(hi - lo) or 1
    pad = 0.12 * size if dims else 0.06 * size
    k = (size - 2 * pad) / span
    S = (P - lo) * k
    S[:, 1] = size - pad - S[:, 1] - (size - 2 * pad - (hi[1] - lo[1]) * k) / 2
    S[:, 0] += pad + (size - 2 * pad - (hi[0] - lo[0]) * k) / 2
    im = Image.new("RGB", (size, size), bg)
    d = ImageDraw.Draw(im)
    if len(F):
        tri = V[F]
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        light = np.array([-0.3, -0.5, 0.8]) @ np.stack([r, u, -fwd])  # light from upper-left-front, in world
        light /= np.linalg.norm(light)
        shade = 0.35 + 0.65 * np.abs(n @ light)
        order = np.argsort(-depth[F].mean(1))  # far first
        if len(order) > 400000:
            order = order[:: len(order) // 400000 + 1]
        col = np.asarray(color)
        for i in order:
            c = tuple(int(x) for x in col * shade[i])
            d.polygon([tuple(S[j]) for j in F[i]], fill=c)
    else:  # point cloud
        for x, y in S[:: max(1, len(S) // 200000)]:
            d.point((x, y), fill=color)
    try:
        f = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", max(12, size // 36))
    except OSError:
        f = ImageFont.load_default()
    if dims:
        w, h = hi - lo
        x0, x1 = pad + (size - 2 * pad - w * k) / 2, pad + (size - 2 * pad + w * k) / 2
        y0, y1 = size - pad - (size - 2 * pad + h * k) / 2, size - pad - (size - 2 * pad - h * k) / 2
        dc = (224, 49, 49)
        d.line([(x0, y1 + pad * 0.35), (x1, y1 + pad * 0.35)], fill=dc, width=2)
        d.text(((x0 + x1) / 2, y1 + pad * 0.42), f"{w:.1f} mm", font=f, fill=dc, anchor="ma")
        d.line([(x0 - pad * 0.35, y0), (x0 - pad * 0.35, y1)], fill=dc, width=2)
        d.text((x0 - pad * 0.42, (y0 + y1) / 2), f"{h:.1f}", font=f, fill=dc, anchor="rm")
    if label:
        d.text((8, 6), view, font=f, fill=(90, 90, 90))
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mesh")
    ap.add_argument("--png")
    ap.add_argument("--views", default="iso,front,top,right")
    ap.add_argument("--size", type=int, default=700)
    ap.add_argument("--units", default="auto", choices=["auto", "mm", "cm", "m", "in"])
    ap.add_argument("--y-up", action="store_true", help="the file is Y-up (most scans / OBJ / USD): turn it to Z-up")
    ap.add_argument("--to-stl")
    ap.add_argument("--thumb")
    ap.add_argument("--thumb-size", type=int, default=300)
    ap.add_argument("--title")
    a = ap.parse_args()

    V, F, usd_scale = load(a.mesh)
    if V is None or not len(V):
        raise SystemExit("no vertices")
    raw = V.max(0) - V.min(0)
    if a.units != "auto":
        scale, units = {"mm": 1, "cm": 10, "m": 1000, "in": 25.4}[a.units], a.units
    elif usd_scale:
        scale, units = usd_scale, f"usd metersPerUnit→ x{usd_scale:g}"
    else:
        scale, units = (1000, "m (guessed)") if raw.max() < 10 else (1, "mm (guessed)")
    V = V * scale
    if a.y_up:
        V = V[:, [0, 2, 1]] * np.array([1, -1, 1])
    lo, hi = V.min(0), V.max(0)
    info = {"file": a.mesh, "vertices": int(len(V)), "triangles": int(len(F)), "units": units,
            "bbox_min_mm": np.round(lo, 2).tolist(), "bbox_max_mm": np.round(hi, 2).tolist(),
            "size_mm": np.round(hi - lo, 2).tolist()}

    if a.to_stl:
        if not len(F):
            raise SystemExit("point cloud: no faces to write (insert it with pointcloud.insert instead)")
        write_stl(a.to_stl, V, F)
        info["stl"] = a.to_stl
    if a.png:
        from PIL import Image, ImageDraw
        views = [v.strip() for v in a.views.split(",") if v.strip()]
        ims = [render(V, F, v, a.size, dims=v != "iso") for v in views]  # iso sizes are projections: misleading
        cols = 2 if len(ims) > 1 else 1
        rows = (len(ims) + cols - 1) // cols
        top = 40 if a.title else 0
        sheet = Image.new("RGB", (cols * a.size, rows * a.size + top), "white")
        for i, im in enumerate(ims):
            sheet.paste(im, ((i % cols) * a.size, top + (i // cols) * a.size))
        dd = ImageDraw.Draw(sheet)
        if a.title:
            from PIL import ImageFont
            try:
                tf = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 24)
            except OSError:
                tf = None
            dd.text((10, 8), a.title, fill=(30, 30, 30), font=tf)
        sheet.save(a.png)
        info["png"] = a.png
    if a.thumb:
        render(V, F, "iso", a.thumb_size, color=(200, 200, 205), bg=(32, 32, 36), dims=False, label=False).save(a.thumb)
        info["thumb"] = a.thumb
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    main()
