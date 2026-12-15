"""v2: 5 versions of P2A (tudo em pe, arredondado) that come apart for cleaning.

usage: python3 gen3.py -> build/v2_<id>.json (one batch per version; assembled with items on row y=0,
       exploded without items on row y=ROW2)
  D1 Rack     plain rounded tub + lift-out rack (deck with cut-outs, spine, end plates, floor plate, pedestals)
  D2 Copos    block with 7 removable liner cups hanging by a lip flush in a counterbore
  D3 Manga    bottomless sleeve lifts off a base tray; pedestals on the base hold pincas/esmalte height
  D4 Modulos  front and back modules joined by 2 vertical dovetails (hidden under a 5 mm top cap)
  D5 Inserto  thin rounded shell + one-piece insert of thin cups hanging from a top plate
Fit clearances: drop-in parts 0.4 mm/side, liners 0.3, dovetail 0.25 normal. Items as in gen2 (alicate 111).
"""
import json, os
import gen2 as g

HERE = os.path.dirname(os.path.abspath(__file__))
H, R, RIM = 62, 10, 3
RAD = g.RAD
ROW2 = 200
OFFX = 260

def add(c, **p): g.cmds.append({"command": c, "params": p})

def grow(rect, d):
    x, y, lx, ly = rect
    return (x - d, y - d, lx + 2 * d, ly + 2 * d)

def rr_rect(name, rect, z0, h, r, op="new", targets=None):
    x, y, lx, ly = rect
    g.rr(name, x, y, z0, lx, ly, h, r, op, targets)

def poly(name, z0, pts, h, op, targets=None):
    add("sketch.create", plane="XY", offset=z0, name=name + " sk")
    add("sketch.line", points=[[round(a, 3), round(b, 3)] for a, b in pts], closed=True)
    add("sketch.finish")
    p = dict(distance=h, operation=op, name=name)
    if op == "new": p["body_name"] = name
    if targets: p["targets"] = targets
    add("solid.extrude", **p)

def tub(name, ox, oy, X, Y, wall=2):
    g.rr(name, ox, oy, 0, X, Y, H, R)
    g.fillet(name + " borda", [ox + X / 2, oy, H], 1.5)      # R <= wall-0.5: R3 turned the 2 mm wall into a bullnose
    g.rr(name + " cavidade", ox + wall, oy + wall, wall, X - 2 * wall, Y - 2 * wall, 100, R - wall, "cut", [name])
    g.color(name, "box")

FLOORS_A = dict(alic=3, lixa=3, gramp=3, pinc=12, esm0=32, esm1=32, esm2=32)

# ------------------------------------------------------------------ D1
def D1(ox, oy, dz=0, items=True):
    r, X, Y = g.p2_rects(ox, oy, 5, 3)
    T, K = "D1 Cuba", "D1 Rack"
    tub(T, ox, oy, X, Y)
    c, w = 2.4, 1.6                       # rack outline 0.4 inside the 2 mm wall
    ix, iy, ilx, ily = ox + c, oy + c, X - 2 * c, Y - 2 * c
    g.rr(K, ix, iy, 2 + dz, ilx, ily, 3, R - c)                                   # floor plate z 2..5
    for nm, x in (("ponta esq", ix), ("ponta dir", ix + ilx - w)):
        g.box(f"{K} {nm}", x, iy + 8, 5 + dz, w, ily - 16, 53, "join", [K])          # end plates
    g.box(K + " espinha", ix + w, oy + 5 + 30 + 0.7, 5 + dz, ilx - 2 * w, w, 53, "join", [K])
    g.rr(K + " deck", ix, iy, 58 + dz, ilx, ily, 4, R - c, "join", [K])
    g.fillet(K + " borda deck", [ox + X / 2, iy, 62 + dz], 1)
    for k, rect in r.items():
        rr_rect(f"{K} furo {k}", rect, 57 + dz, 6, RAD[k], "cut", [K])
    x, y, lx, ly = r["pinc"]; g.box(K + " pedestal pincas", x, y, 5 + dz, lx, ly, 7, "join", [K])
    for i in range(3):
        x, y, lx, ly = r[f"esm{i}"]; g.box(f"{K} pedestal esmalte {i}", x, y, 5 + dz, lx, ly, 27, "join", [K])
    g.color(K, "lid")
    if items:
        g.p2_items("D1", r, dict(FLOORS_A, alic=5, lixa=5, gramp=5))
    return [T, K]

# ------------------------------------------------------------------ D2
def D2(ox, oy, dz=0, items=True):
    r, X, Y = g.p2_rects(ox, oy, 7, 8)       # interiors spaced 8 so liner + lip fit
    B = "D2 Bloco"
    g.rr(B, ox, oy, 0, X, Y, H, R)
    g.fillet(B + " borda", [ox + X / 2, oy, H], RIM)
    for k, rect in r.items():
        f = FLOORS_A[k]
        rr_rect(f"{B} furo {k}", grow(rect, 1.5), f, 100, RAD[k] + 1.5, "cut", [B])
        rr_rect(f"{B} rebaixo {k}", grow(rect, 3), H - 1.2, 5, RAD[k] + 3, "cut", [B])
    g.color(B, "box")
    liners = []
    for k, rect in r.items():
        f = FLOORS_A[k]; L = f"D2 Copo {k}"
        rr_rect(L, grow(rect, 1.2), f + 0.3 + dz, H - f - 0.3, RAD[k] + 1.2)
        rr_rect(L + " aba", grow(rect, 2.7), H - 1.2 + dz, 1.2, RAD[k] + 2.7, "join", [L])
        rr_rect(L + " oco", rect, f + 1.5 + dz, 100, RAD[k], "cut", [L])
        liners.append(L)
    g.color(liners, "lid")
    if items:
        g.p2_items("D2", r, {k: v + 1.5 for k, v in FLOORS_A.items()})
    return [B] + liners

# ------------------------------------------------------------------ D3
def D3(ox, oy, dz=0, items=True):
    r, X, Y = g.p2_rects(ox, oy, 5, 3)
    Bs, M = "D3 Base", "D3 Manga"
    g.rr(Bs, ox - 2, oy - 2, 0, X + 4, Y + 4, 8, R + 2)
    g.fillet(Bs + " borda", [ox + X / 2, oy - 2, 8], 2)
    g.rr(Bs + " assento", ox - 0.3, oy - 0.3, 3, X + 0.6, Y + 0.6, 10, R + 0.3, "cut", [Bs])
    x, y, lx, ly = grow(r["pinc"], -0.4); g.rr(Bs + " pedestal pincas", x, y, 3, lx, ly, 9, RAD["pinc"] - 0.4, "join", [Bs])
    for i in range(3):
        x, y, lx, ly = grow(r[f"esm{i}"], -0.4)
        g.rr(f"{Bs} pedestal esmalte {i}", x, y, 3, lx, ly, 29, RAD["esm0"] - 0.4, "join", [Bs])
    g.color(Bs, "lid")
    g.rr(M, ox, oy, 3 + dz, X, Y, H, R)
    g.fillet(M + " borda", [ox + X / 2, oy, H + 3 + dz], RIM)
    for k, rect in r.items():
        rr_rect(f"{M} furo {k}", rect, 2 + dz, 70, RAD[k], "cut", [M])
    g.color(M, "box")
    if items:
        g.p2_items("D3", r, dict(alic=3, lixa=3, gramp=3, pinc=12, esm0=32, esm1=32, esm2=32))
    return [Bs, M]

# ------------------------------------------------------------------ D4
def D4(ox, oy, dz=0, items=True):
    r, X, Y = g.p2_rects(ox, oy, 5, 3)
    for k in ("alic", "lixa", "gramp"):          # move only the back row 11 mm back (room for the dovetails)
        x, y, lx, ly = r[k]; r[k] = (x, y + 11, lx, ly)
    Y += 11
    F, T = "D4 Frente", "D4 Tras"
    ys = oy + 42
    g.rr(F, ox, oy, 0 + dz, X, ys - oy - 0.2, H, 8)          # 0.2 gap at the seam so it slides
    g.fillet(F + " borda", [ox + X / 2, oy, H + dz], RIM)
    g.rr(T, ox, ys, 0, X, oy + Y - ys, H, 8)
    g.fillet(T + " borda", [ox + X / 2, oy + Y, H], RIM)
    for i, xc in enumerate((ox + 40, ox + X - 40)):
        # male on the back module: 7.4 half-width at the tip (y=ys-4), 5 at the root, slope 0.6
        poly(f"{T} cauda {i}", 0, [(xc - 7.4, ys - 4), (xc + 7.4, ys - 4), (xc + 5, ys), (xc + 5, ys + 1), (xc - 5, ys + 1), (xc - 5, ys)], H - 5, "join", [T])
        # female in the front module: offset 0.25 normal (0.29 across), open at the bottom, 3 mm cap on top
        poly(f"{F} encaixe {i}", -1 + dz, [(xc - 7.84, ys - 4.25), (xc + 7.84, ys - 4.25), (xc + 4.99, ys + 0.5), (xc - 4.99, ys + 0.5)], H - 5 + 2, "cut", [F])   # ceiling 1 mm above the male top
    for k, rect in r.items():
        tgt = F if k.startswith(("pinc", "esm")) else T
        z = dz if tgt == F else 0
        rr_rect(f"{tgt} bolso {k}", rect, FLOORS_A[k] + z, 100, RAD[k], "cut", [tgt])
    g.color([F, T], "box")
    if items:
        g.p2_items("D4", r, FLOORS_A)
    return [F, T]

# ------------------------------------------------------------------ D5
def D5(ox, oy, dz=0, items=True):
    r, X, Y = g.p2_rects(ox, oy, 5, 3)
    S, I = "D5 Casca", "D5 Inserto"
    tub(S, ox, oy, X, Y)
    c, w = 2.4, 1.6
    g.rr(I, ox + c, oy + c, 59 + dz, X - 2 * c, Y - 2 * c, 3, R - c)
    g.fillet(I + " borda", [ox + X / 2, oy + c, 62 + dz], 1)
    floors = dict(alic=3.6, lixa=3.6, gramp=3.6, pinc=12, esm0=32, esm1=32, esm2=32)
    for k, rect in r.items():
        rr_rect(f"{I} copo {k}", grow(rect, w), floors[k] - w + dz, 59 - floors[k] + w + 0.5, RAD[k] + w, "join", [I])
    for k, rect in r.items():
        rr_rect(f"{I} oco {k}", rect, floors[k] + dz, 100, RAD[k], "cut", [I])
    g.color(I, "lid")
    if items:
        g.p2_items("D5", r, floors)
    return [S, I]

VERSIONS = [("D1", D1, 0, 70), ("D2", D2, 1, 70), ("D3", D3, 2, 75), ("D4", D4, 3, 75), ("D5", D5, 4, 75)]

if __name__ == "__main__":
    for vid, fn, k, ex in VERSIONS:
        g.cmds.clear()
        fn(k * OFFX, 0)
        n = len(g.cmds)
        fn(k * OFFX, ROW2, dz=ex, items=False)
        # exploded copy: same features, names "D1x ..." so nothing collides
        exploded = json.loads(json.dumps(g.cmds[n:]).replace(f'"{vid} ', f'"{vid}x '))
        json.dump({"commands": g.cmds[:n] + exploded}, open(os.path.join(HERE, f"v2_{vid}.json"), "w"), indent=1)
        print(vid, len(g.cmds), "steps")
