"""v3: P2A enlarged (3 alicates, 5 lixas, 3 saquinhos de grampos, 6 pincas, 3 esmaltes), cut in 3 slices by two
planes parallel to XZ through the middle of each row of pockets (opening a slice exposes half of every pocket).
5 versions = 5 ways to hold the slices together:
  E1 Imas     6x3 mm magnets (pockets on both faces) + 4 mm alignment pins in the end walls
  E2 Base     slices drop into a base tray with a 10 mm rim (0.3 clearance)
  E3 Cauda    dovetails hidden in the floor (open at the bottom, 2 mm cap): lift the outer slices off the middle one
  E4 Trilhos  2 T-rails (separate parts) in T-slots under all slices: slide the slices apart along Y
  E5 Anel     base tray (6 mm rim) below + a ring that sits in a 2.5 mm step around the top
usage: python3 gen4.py -> build/v3_E1..E5.json (assembled with items on y=0, exploded without items on y=ROW2)
"""
import json, os
import gen2 as g

HERE = os.path.dirname(os.path.abspath(__file__))
X, Y, H, R = 187, 83, 62, 10
Y1, Y2 = 20, 58                      # cut planes (middle of the front row 5..35 and of the back row 38..78)
OFFX, ROW2 = 260, 220
RECT = dict(pinc=(10, 8, 64, 24), esm0=(77, 5, 30, 30), esm1=(110, 5, 30, 30), esm2=(143, 5, 30, 30),
            alic=(10, 38, 88, 40), lixa=(101, 38, 22, 40), gramp=(126, 38, 51, 40))
RAD = dict(pinc=4, esm0=6, esm1=6, esm2=6, alic=4, lixa=3, gramp=4)
FLOOR = dict(pinc=12, esm0=32, esm1=32, esm2=32, alic=12, lixa=12, gramp=12)

def add(c, **p): g.cmds.append({"command": c, "params": p})

def cyl_y(name, x, y, z, d, h, op, targets):
    g.cyl(name, [x, y, z], d, h, axis="Y", op=op, targets=targets)

def poly_xy(name, z0, pts, h, op, targets=None):
    add("sketch.create", plane="XY", offset=z0, name=name + " sk")
    add("sketch.line", points=[[round(a, 3), round(b, 3)] for a, b in pts], closed=True)
    add("sketch.finish")
    p = dict(distance=h, operation=op, name=name)
    if op == "new": p["body_name"] = name
    if targets: p["targets"] = targets
    add("solid.extrude", **p)

def ring(name, outer, inner, z0, h, op, targets=None):
    add("sketch.create", plane="XY", offset=z0, name=name + " sk")
    for (x, y, lx, ly, r) in (outer, inner):
        add("sketch.rectangle.rounded", p0=[x, y], p1=[x + lx, y + ly], radius=r)
    add("sketch.finish")
    p = dict(distance=h, operation=op, name=name)
    if op == "new": p["body_name"] = name
    if targets: p["targets"] = targets
    add("solid.extrude", **p)

def slices(pre, ox, oy, z0=0):
    """block with pockets, split into Frente / Meio / Tras"""
    F, M, T = f"{pre} Frente", f"{pre} Meio", f"{pre} Tras"
    g.rr(F, ox, oy, z0, X, Y, H, R)
    g.fillet(F + " borda", [ox + X / 2, oy, z0 + H], 3)
    for k, (x, y, lx, ly) in RECT.items():
        g.rr(f"{pre} bolso {k}", ox + x, oy + y, z0 + FLOOR[k], lx, ly, 100, RAD[k], "cut", [F])
    add("solid.split_body", body=F, plane={"origin": [0, oy + Y1, 0], "normal": [0, 1, 0]},
        keep_name_at=[ox + 5, oy + 10, z0 + 5], body_name=M, name=pre + " corte 1")
    add("solid.split_body", body=M, plane={"origin": [0, oy + Y2, 0], "normal": [0, 1, 0]},
        keep_name_at=[ox + 5, oy + 40, z0 + 5], body_name=T, name=pre + " corte 2")
    g.color([F, M, T], "box")
    return F, M, T

def items(pre, ox, oy, z0=0):
    C = g.C
    x, y, _, _ = RECT["alic"]; f = FLOOR["alic"] + z0
    for i, off in enumerate((1.5, 14, 26.5)):
        g.i_alicate(f"{pre} Alicate {i+1}", [ox + x + 44, oy + y + off, f + g.ALIC_L], [1, 0, 0], [0, 0, -1])
    x, y, _, _ = RECT["lixa"]
    for i, off in enumerate((2, 10, 18, 26, 34)):
        g.i_lixa_up(f"{pre} Lixa {i+1}", ox + x + C, oy + y + off, FLOOR["lixa"] + z0)
    x, y, _, _ = RECT["gramp"]
    for i, off in enumerate((1.5, 14.5, 27.5)):
        g.i_grampos_up(f"{pre} Grampos {i+1}", ox + x + C, oy + y + off, FLOOR["gramp"] + z0)
    x, y, _, _ = RECT["pinc"]; g.i_pincas_up(f"{pre} Pinca", ox + x + 2, oy + y + 8, FLOOR["pinc"] + z0)
    for i in range(3):
        x, y, _, _ = RECT[f"esm{i}"]; g.i_esmalte(f"{pre} Esmalte {i+1}", ox + x + 2, oy + y + 2, FLOOR["esm0"] + z0)

N_ITEMS = 3 + 5 + 3 + 6 + 3

def base_tray(name, ox, oy, rim):
    g.rr(name, ox - 2.4, oy - 2.4, 0, X + 4.8, Y + 4.8, rim + 2, R + 2.4)
    g.fillet(name + " borda", [ox + X / 2, oy - 2.4, rim + 2], 1.5)
    g.rr(name + " assento", ox - 0.3, oy - 0.3, 2, X + 0.6, Y + 0.6, 50, R + 0.3, "cut", [name])
    g.color(name, "lid")

# ---------------------------------------------------------------- versions
def E1(ox, oy):
    F, M, T = slices("E1", ox, oy)
    for c, A, B, mags, pins in ((Y1, F, M, [(42, 6), (125, 16), (158, 16)], [(5, 50), (180, 50)]),
                                (Y2, M, T, [(54, 6), (150, 6)], [(5, 50), (182, 50)])):
        for i, (x, z) in enumerate(mags):
            cyl_y(f"{A} ima {c} {i}", ox + x, oy + c - 3.2, z, 6.2, 3.2, "cut", [A])
            cyl_y(f"{B} ima {c} {i}", ox + x, oy + c, z, 6.2, 3.2, "cut", [B])
        for i, (x, z) in enumerate(pins):
            cyl_y(f"{A} pino {c} {i}", ox + x, oy + c - 3, z, 4, 7, "join", [A])
            cyl_y(f"{B} furo pino {c} {i}", ox + x, oy + c, z, 4.4, 4.6, "cut", [B])
    return [F, M, T], {F: [0, -30, 0], T: [0, 30, 0]}, 0

def E2(ox, oy):
    Bs = "E2 Base"
    base_tray(Bs, ox, oy, 10)
    F, M, T = slices("E2", ox, oy, 2)
    return [Bs, F, M, T], {F: [0, -25, 45], M: [0, 0, 45], T: [0, 25, 45]}, 2

def dovetail(pre, M, A, ox, oy, c, s, xs):
    """male on M protruding toward s (-1 = front, +1 = back) into A; female in A open at the bottom"""
    for i, xc in enumerate(xs):
        xc += ox; cc = oy + c
        poly_xy(f"{M} cauda {c} {i}", 0, [(xc - 7.4, cc + 4 * s), (xc + 7.4, cc + 4 * s), (xc + 5, cc - 0.1 * s),
                                           (xc + 5, cc - 1.1 * s), (xc - 5, cc - 1.1 * s), (xc - 5, cc - 0.1 * s)], 9, "join", [M])
        poly_xy(f"{A} encaixe {c} {i}", -1, [(xc - 7.84, cc + 4.25 * s), (xc + 7.84, cc + 4.25 * s),
                                              (xc + 4.99, cc - 0.6 * s), (xc - 4.99, cc - 0.6 * s)], 11, "cut", [A])

def E3(ox, oy):
    F, M, T = slices("E3", ox, oy)
    for c in (Y1, Y2):   # 0.2 mm gap at both cuts
        g.box(f"E3 folga {c}", ox - 1, oy + c - 0.1, -1, X + 2, 0.2, H + 2, "cut", [F, M, T])
    dovetail("E3", M, F, ox, oy, Y1, -1, (42, 125))
    dovetail("E3", M, T, ox, oy, Y2, +1, (54, 150))
    return [F, M, T], {F: [0, -15, 60], T: [0, 15, 60]}, 0

def E4(ox, oy):
    F, M, T = slices("E4", ox, oy)
    rails = []
    for i, c in enumerate((42, 147)):
        c += ox
        add("sketch.create", plane={"origin": [0, oy + Y + 1, 0], "x_dir": [1, 0, 0], "y_dir": [0, 0, 1]}, name=f"E4 ranhura {i} sk")
        add("sketch.line", points=[[c - 4.3, -1], [c + 4.3, -1], [c + 4.3, 2.2], [c + 7.3, 2.2], [c + 7.3, 5.3], [c - 7.3, 5.3], [c - 7.3, 2.2], [c - 4.3, 2.2]], closed=True)
        add("sketch.finish")
        add("solid.extrude", distance=Y + 2, operation="cut", targets=[F, M, T], name=f"E4 ranhura {i}")
        Rn = f"E4 Trilho {i+1}"
        add("sketch.create", plane={"origin": [0, oy + Y, 0], "x_dir": [1, 0, 0], "y_dir": [0, 0, 1]}, name=Rn + " sk")
        add("sketch.line", points=[[c - 4, 0.3], [c + 4, 0.3], [c + 4, 2.2], [c + 7, 2.2], [c + 7, 5], [c - 7, 5], [c - 7, 2.2], [c - 4, 2.2]], closed=True)
        add("sketch.finish")
        add("solid.extrude", distance=Y, operation="new", body_name=Rn, name=Rn)
        rails.append(Rn)
    g.color(rails, "alic")
    return [F, M, T] + rails, {F: [0, -35, 0], T: [0, 35, 0], rails[0]: [0, 0, -20], rails[1]: [0, 0, -20]}, 0

def E5(ox, oy):
    Bs, A = "E5 Base", "E5 Anel"
    base_tray(Bs, ox, oy, 6)
    F, M, T = slices("E5", ox, oy, 2)
    zt = 2 + H - 8
    ring("E5 degrau", (ox - 1, oy - 1, X + 2, Y + 2, R + 1), (ox + 2.5, oy + 2.5, X - 5, Y - 5, R - 2.5), zt, 10, "cut", [F, M, T])
    ring(A, (ox, oy, X, Y, R), (ox + 2.2, oy + 2.2, X - 4.4, Y - 4.4, R - 2.2), zt, 8, "new")
    g.fillet(A + " borda", [ox + X / 2, oy, zt + 8], 1)
    g.color(A, "alic")
    return [Bs, F, M, T, A], {A: [0, 0, 45], F: [0, -25, 20], M: [0, 0, 20], T: [0, 25, 20]}, 2

VERSIONS = [("E1", E1), ("E2", E2), ("E3", E3), ("E4", E4), ("E5", E5)]

if __name__ == "__main__":
    for k, (vid, fn) in enumerate(VERSIONS):
        g.cmds.clear()
        ox = k * OFFX
        parts, moves, z0 = fn(ox, 0)
        items(vid, ox, 0, z0)
        n = len(g.cmds)
        parts2, moves2, _ = fn(ox, ROW2)
        for b, t in moves2.items():
            add("solid.move", bodies=[b], translate=t, name=f"{b} explodido")
        exploded = json.loads(json.dumps(g.cmds[n:]).replace(f'"{vid} ', f'"{vid}x '))
        json.dump({"commands": g.cmds[:n] + exploded}, open(os.path.join(HERE, f"v3_{vid}.json"), "w"), indent=1)
        print(vid, len(g.cmds), "steps,", len(parts), "parts +", N_ITEMS, "items")
