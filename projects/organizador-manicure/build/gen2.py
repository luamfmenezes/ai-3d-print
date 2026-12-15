"""v1: 4 versions of P2 (tudo em pe) and 4 of P3 (degraus), more finished than v0.

usage: python3 gen2.py  -> build/v1_<id>.json, one batch per version (run each into the same design)
Grid: P2 versions on row y=0, P3 versions on row y=OFFY, column k at x = k*OFFX.
  A  arredondado: rounded block, R3 rim fillet, rounded pockets (+ finger notches on P3)
  B  aberto: thin-wall tubes (1.6 mm) of different heights on a base plate / thin-wall tray
  C  fechado no topo: P2 = tub + removable deck with cut-outs; P3 = lid over the flat tray
  D  inclinado: back-row slots leaning back 15 deg, chamfered rim; P3 also rounded pocket floors
Items are low-poly envelopes (alicate 111 long after validation on the board). Checked with inspect.interference.
"""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
C = 1.5
TH = math.radians(15)
U = (math.sin(TH), math.cos(TH))       # (y, z) up the tilted slot
N = (math.cos(TH), -math.sin(TH))      # (y, z) across the slot (thickness)
ALIC_L = 111
ALIC_UV = [(-8, 0), (8, 0), (11, 30), (42.5, ALIC_L), (30.5, ALIC_L), (0, 45), (-30.5, ALIC_L), (-42.5, ALIC_L), (-11, 30)]
ESM_B, ESM_BH, ESM_CD, ESM_CH = 26, 45, 16, 20
COL = dict(lixa="#d9a441", pinca="#b9bcc2", esm="#e27fa6", grampo="#3a4a5a", alic="#1f8a8f", box="#eeeae2", lid="#cfd8dc")
OFFX, OFFY = 260, 260

cmds = []
def add(c, **p): cmds.append({"command": c, "params": p})

def color(bodies, key, opacity=None):
    p = dict(bodies=bodies if isinstance(bodies, list) else [bodies], color=COL[key])
    if opacity is not None: p["opacity"] = opacity
    add("appearance.assign", **p)

def box(name, x0, y0, z0, lx, ly, lz, op="new", targets=None):
    p = dict(length=lx, width=ly, height=lz, corner=[x0, y0, z0], operation=op, name=name)
    if op == "new": p["body_name"] = name
    if targets: p["targets"] = targets
    add("solid.box", **p)

def cyl(name, base, d, h, axis="Z", op="new", targets=None):
    p = dict(diameter=d, height=h, base=base, axis=axis, operation=op, name=name)
    if op == "new": p["body_name"] = name
    if targets: p["targets"] = targets
    add("solid.cylinder", **p)

def rr(name, x0, y0, z0, lx, ly, h, r, op="new", targets=None):
    """rounded-rectangle prism, corner (x0,y0), from z0 up h"""
    add("sketch.create", plane="XY", offset=z0, name=name + " sk")
    add("sketch.rectangle.rounded", p0=[x0, y0], p1=[x0 + lx, y0 + ly], radius=r)
    add("sketch.finish")
    p = dict(distance=h, operation=op, name=name)
    if op == "new": p["body_name"] = name
    if targets: p["targets"] = targets
    add("solid.extrude", **p)

def ring(name, x0, y0, z0, lx, ly, r, width, h, targets):
    add("sketch.create", plane="XY", offset=z0, name=name + " sk")
    add("sketch.rectangle.rounded", p0=[x0, y0], p1=[x0 + lx, y0 + ly], radius=r)
    add("sketch.rectangle.rounded", p0=[x0 + width, y0 + width], p1=[x0 + lx - width, y0 + ly - width], radius=max(r - width, 0.5))
    add("sketch.finish")
    add("solid.extrude", distance=h, operation="join", targets=targets, name=name)

def yz_prism(name, x0, wx, pts, op="new", targets=None):
    """polygon in (y,z) extruded along +X from x0 by wx"""
    add("sketch.create", plane={"origin": [x0, 0, 0], "x_dir": [0, 1, 0], "y_dir": [0, 0, 1]}, name=name + " sk")
    add("sketch.line", points=[[round(a, 3), round(b, 3)] for a, b in pts], closed=True)
    add("sketch.finish")
    p = dict(distance=wx, operation=op, name=name)
    if op == "new": p["body_name"] = name
    if targets: p["targets"] = targets
    add("solid.extrude", **p)

def tilt_rect(P, t, L):
    (y, z) = P
    return [(y, z), (y + t * N[0], z + t * N[1]), (y + t * N[0] + L * U[0], z + t * N[1] + L * U[1]), (y + L * U[0], z + L * U[1])]

def fillet(name, pt, r): add("solid.fillet", edges=[pt], radius=r, name=name)
def chamfer(name, pt, d): add("solid.chamfer", edges=[pt], distance=d, name=name)

# ---------------------------------------------------------------- items
def i_lixa_up(n, x, y, z): box(n, x, y, z, 19, 4, 175); color(n, "lixa")
def i_lixa_tilt(n, x, P): yz_prism(n, x, 19, tilt_rect(P, 4, 175)); color(n, "lixa")
def i_grampos_up(n, x, y, z): box(n, x, y, z, 48, 10, 92); color(n, "grampo")
def i_grampos_flat(n, x, y, z): box(n, x, y, z, 48, 92, 10); color(n, "grampo")
def i_grampos_tilt(n, x, P): yz_prism(n, x, 48, tilt_rect(P, 10, 92)); color(n, "grampo")

def i_pincas_up(prefix, x, y, z, per_row=6, rows=1, px=10, py=10):
    names = []
    for i in range(per_row * rows):
        r, j = divmod(i, per_row); nm = f"{prefix} {i+1}"
        box(nm, x + j * px, y + r * py, z, 10, 8, 95); names.append(nm)
    color(names, "pinca")

def i_pincas_tilt(prefix, x, P, per_row=3, rows=2, px=11, row_gap=10):
    names = []
    for i in range(per_row * rows):
        r, j = divmod(i, per_row); nm = f"{prefix} {i+1}"
        Pi = (P[0] + r * row_gap * N[0], P[1] + r * row_gap * N[1])
        yz_prism(nm, x + j * px, 10, tilt_rect(Pi, 8, 95)); names.append(nm)
    color(names, "pinca")

def i_esmalte(n, x, y, z):
    box(n, x, y, z, ESM_B, ESM_B, ESM_BH)
    cyl(n + " tampa", [x + ESM_B / 2, y + ESM_B / 2, z + ESM_BH], ESM_CD, ESM_CH)
    add("solid.combine", target=n, tools=[n + " tampa"], operation="join", name=n + " uniao")
    color(n, "esm")

def i_alicate(n, tip, u, v):
    add("sketch.create", plane={"origin": tip, "x_dir": u, "y_dir": v}, name=n + " perfil")
    add("sketch.line", points=[list(p) for p in ALIC_UV], closed=True)
    add("sketch.finish")
    add("solid.extrude", distance=12, operation="new", body_name=n, name=n)
    color(n, "alic")

def alic_up(n, rect, floor):      # standing, handles down, in a 88 x 15 slot
    x, y, lx, ly = rect
    i_alicate(n, [x + lx / 2, y + C, floor + ALIC_L], [1, 0, 0], [0, 0, -1])

def alic_flat(n, rect, floor):    # lying, tip toward -Y (front)
    x, y, lx, ly = rect
    i_alicate(n, [x + lx / 2, y + (ly - ALIC_L) / 2, floor], [1, 0, 0], [0, 1, 0])

def alic_tilt(n, x_center, P, t_slot):
    # item front-bottom corner = P + (t_slot-12)/2 * N ; tip at + L*U ; handles toward -U
    off, lift = (t_slot - 12) / 2, 0.2      # lift: not coplanar with the slot floor
    Pb = (P[0] + off * N[0] + lift * U[0], P[1] + off * N[1] + lift * U[1])
    tip = (Pb[0] + ALIC_L * U[0], Pb[1] + ALIC_L * U[1])
    # plane x_dir = X, y_dir = -U  -> normal = X x (-U) = (0, U_z, -U_y) = N   (extrude toward +N)
    i_alicate(n, [x_center, tip[0], tip[1]], [1, 0, 0], [0, -U[0], -U[1]])

# ---------------------------------------------------------------- P2 layouts
def p2_rects(ox, oy, m, g):
    fy = oy + m
    by = fy + 30 + g
    r = {}
    x = ox + m
    r["alic"] = (x, by, 88, 15); x += 88 + g
    r["lixa"] = (x, by + 4, 22, 7); x += 22 + g
    r["gramp"] = (x, by + 1, 51, 13)
    x = ox + m
    r["pinc"] = (x, fy + 3, 64, 24); x += 64 + g
    for i in range(3):
        r[f"esm{i}"] = (x, fy, 30, 30); x += 30 + g
    X = 2 * m + max(161 + 2 * g, 154 + 3 * g)
    Y = 2 * m + 30 + g + 15
    return r, X, Y

RAD = dict(alic=4, lixa=2, gramp=4, pinc=4, esm0=6, esm1=6, esm2=6)

def p2_items(pre, r, floors):
    alic_up(pre + " Alicate", r["alic"], floors["alic"])
    x, y, _, _ = r["lixa"]; i_lixa_up(pre + " Lixa", x + C, y + C, floors["lixa"])
    x, y, _, _ = r["gramp"]; i_grampos_up(pre + " Grampos", x + C, y + C, floors["gramp"])
    x, y, _, _ = r["pinc"]; i_pincas_up(pre + " Pinca", x + 2, y + 8, floors["pinc"])
    x, y, _, _ = r["esm0"]; i_esmalte(pre + " Esmalte", x + 2, y + 2, floors["esm0"])

def P2A(ox, oy):
    B = "P2A Arredondado"; H = 62
    r, X, Y = p2_rects(ox, oy, 5, 3)
    rr(B, ox, oy, 0, X, Y, H, 10)
    fillet(B + " borda", [ox + X / 2, oy, H], 3)
    floors = dict(alic=3, lixa=3, gramp=3, pinc=12, esm0=32, esm1=32, esm2=32)
    for k, (x, y, lx, ly) in r.items():
        rr(f"{B} bolso {k}", x, y, floors[k], lx, ly, H, RAD[k], "cut", [B])
    color(B, "box")
    p2_items("P2A", r, floors)
    return dict(body=B, size=[X, Y, H])

def P2B(ox, oy):
    B = "P2B Tubos"; w = 1.6
    r, X, Y = p2_rects(ox, oy, 2.6, 2)
    rr(B, ox, oy, 0, X, Y, 3, 8)
    heights = dict(alic=58, lixa=74, gramp=52, pinc=54, esm0=30, esm1=30, esm2=30)
    for k, (x, y, lx, ly) in r.items():
        rr(f"{B} tubo {k}", x - w, y - w, 0, lx + 2 * w, ly + 2 * w, heights[k], RAD[k] + w, "join", [B])
    for k, (x, y, lx, ly) in r.items():
        rr(f"{B} oco {k}", x, y, 2, lx, ly, 100, RAD[k], "cut", [B])
    color(B, "box")
    p2_items("P2B", r, {k: 2 for k in r})
    return dict(body=B, size=[X, Y, 74])

def P2C(ox, oy):
    B, D = "P2C Base", "P2C Tampa vazada"; H, t = 64, 2
    r, X, Y = p2_rects(ox, oy, 4, 3)
    rr(B, ox, oy, 0, X, Y, H, 8)
    fillet(B + " borda", [ox + X / 2, oy, H], 1.5)
    rr(B + " cavidade", ox + t, oy + t, t, X - 2 * t, Y - 2 * t, H, 6, "cut", [B])
    ring(B + " apoio tampa", ox + t - 0.5, oy + t - 0.5, H - 5, X - 2 * t + 1, Y - 2 * t + 1, 6.5, 2.5, 2, [B])
    # pedestals so short items stick out of the deck
    x, y, lx, ly = r["pinc"]; box(B + " pedestal pincas", x, y, t, lx, ly, 12 - t, "join", [B])
    for i in range(3):
        x, y, lx, ly = r[f"esm{i}"]; box(f"{B} pedestal esmalte {i}", x, y, t, lx, ly, 32 - t, "join", [B])
    color(B, "box")
    # deck (separate print), 0.3 clearance to the walls, sits on the ledge at H-3
    rr(D, ox + t + 0.3, oy + t + 0.3, H - 3, X - 2 * t - 0.6, Y - 2 * t - 0.6, 3, 5.7)
    fillet(D + " borda", [ox + X / 2, oy + t + 0.3, H], 1)
    for k, (x, y, lx, ly) in r.items():
        rr(f"{D} furo {k}", x, y, H - 4, lx, ly, 6, RAD[k], "cut", [D])
    color(D, "lid")
    floors = dict(alic=t, lixa=t, gramp=t, pinc=12, esm0=32, esm1=32, esm2=32)
    p2_items("P2C", r, floors)
    return dict(body=B, size=[X, Y, H])

def P2D(ox, oy):
    B = "P2D Inclinado"; H = 62; m, g = 5, 3
    r, X, _ = p2_rects(ox, oy, m, g)
    y0 = oy + m + 30 + g           # front-bottom of the tilted slots
    z0 = 7
    tslot = dict(alic=15, lixa=7, gramp=13)
    back = max(y0 + t / math.cos(TH) + (H - z0) * math.tan(TH) for t in tslot.values())
    Y = round(back - oy + 5, 1)
    rr(B, ox, oy, 0, X, Y, H, 10)
    chamfer(B + " chanfro", [ox + X / 2, oy, H], 3)
    for k, t in tslot.items():
        x, _, lx, _ = r[k]
        yz_prism(f"{B} fenda {k}", x, lx, tilt_rect((y0, z0), t, 120), "cut", [B])
    floors = dict(pinc=12, esm0=32, esm1=32, esm2=32)
    for k in ["pinc", "esm0", "esm1", "esm2"]:
        x, y, lx, ly = r[k]
        rr(f"{B} bolso {k}", x, y, floors[k], lx, ly, H, RAD[k], "cut", [B])
    color(B, "box")
    x, _, lx, _ = r["alic"]; alic_tilt("P2D Alicate", x + lx / 2, (y0, z0), 15)
    x, _, _, _ = r["lixa"]; i_lixa_tilt("P2D Lixa", x + C, (y0 + 1.5 * N[0], z0 + 1.5 * N[1]))
    x, _, _, _ = r["gramp"]; i_grampos_tilt("P2D Grampos", x + C, (y0 + 1.5 * N[0], z0 + 1.5 * N[1]))
    x, y, _, _ = r["pinc"]; i_pincas_up("P2D Pinca", x + 2, y + 8, 12)
    x, y, _, _ = r["esm0"]; i_esmalte("P2D Esmalte", x + 2, y + 2, 32)
    return dict(body=B, size=[X, Y, H])

# ---------------------------------------------------------------- P3
def p3_back_x(ox, X, widths):
    gap = (X - sum(widths)) / (len(widths) + 1)
    xs, x = [], ox + gap
    for w in widths:
        xs.append(x); x += w + gap
    return xs

def P3_solid(tag, ox, oy, closed=False):
    """A (arredondado + notches) and C (lid over the flat tray)"""
    B = f"P3{tag} " + ("Fechado" if closed else "Arredondado")
    X, b, Yb, Hb = 150, 4, 37, 55
    Hf = 22 if closed else 18
    Yf = b + 114 + 3
    rr(B, ox, oy, 0, X, Yf + 15, Hf, 10)
    fillet(B + " borda frente", [ox + X / 2, oy, Hf], 3)      # before the block joins: the chain stays one loop
    rr(B + " bloco", ox, oy + Yf, 0, X, Yb, Hb, 10, "join", [B])
    fillet(B + " borda bloco", [ox + X / 2, oy + Yf + Yb, Hb], 3)
    top = Hf
    if closed:
        top = Hf - 3
        rr(B + " assento tampa", ox + 3, oy + 3, top, X - 6, Yf - 6, 10, 7, "cut", [B])
    fa, fg = top - 14, top - 12
    ra = (ox + b, oy + b, 88, 114); rg = (ox + b + 88 + 3, oy + b, 51, 95)
    # R <= 5.1 so the item's corners (1.5 mm from both walls) stay clear of the corner arcs
    rr(B + " bolso alicate", ra[0], ra[1], fa, 88, 114, 30, 4, "cut", [B])
    rr(B + " bolso grampos", rg[0], rg[1], fg, 51, 95, 30, 4, "cut", [B])
    if not closed:
        for nm, (x, y, lx, _), f in [("alicate", ra, fa), ("grampos", rg, fg)]:
            cyl(f"{B} entalhe {nm}", [x + lx / 2, oy + b, f], 26, 30, op="cut", targets=[B])
    xs = p3_back_x(ox, X, [22, 40, 30, 30])
    yc = oy + Yf + Yb / 2
    back = dict(lixa=(xs[0], yc - 3.5, 22, 7, 5, 2), pinc=(xs[1], yc - 12, 40, 24, 10, 4),
                esm0=(xs[2], yc - 15, 30, 30, 27, 6), esm1=(xs[3], yc - 15, 30, 30, 27, 6))
    for k, (x, y, lx, ly, f, rad) in back.items():
        rr(f"{B} furo {k}", x, y, f, lx, ly, 60, rad, "cut", [B])
    color(B, "box")
    if closed:
        L = "P3C Tampa"; zl = top + 25
        rr(L, ox + 3.3, oy + 3.3, zl, X - 6.6, Yf - 6.6, 3, 6.7)
        cyl(L + " puxador", [ox + X / 2, oy + 3.3, zl - 1], 22, 5, op="cut", targets=[L])
        color(L, "lid", 0.45)
    pre = f"P3{tag}"
    alic_flat(pre + " Alicate", ra, fa)
    i_grampos_flat(pre + " Grampos", rg[0] + C, rg[1] + C, fg)
    x, y, *_ , f, _ = back["lixa"]; i_lixa_up(pre + " Lixa", x + C, y + C, f)
    x, y, *_ , f, _ = back["pinc"]; i_pincas_up(pre + " Pinca", x + 2, y + 2, f, per_row=3, rows=2, px=11, py=10)
    x, y, *_ , f, _ = back["esm0"]; i_esmalte(pre + " Esmalte", x + 2, y + 2, f)
    return dict(body=B, size=[X, Yf + Yb, Hb])

def P3B(ox, oy):
    B = "P3B Aberto"; X, b, w = 150, 4, 1.6
    Yf = b + 114 + 3
    rr(B, ox, oy, 0, X, Yf, 18, 8)
    rr(B + " cavidade", ox + 1.8, oy + 1.8, 2, X - 3.6, Yf - 3.6, 30, 6.2, "cut", [B])
    box(B + " divisoria", ox + b + 88 + 0.7, oy + 1, 1, 1.6, Yf - 2, 13, "join", [B])
    rr(B + " base tubos", ox, oy + Yf - 2, 0, X, 36, 3, 8, "join", [B])
    xs = p3_back_x(ox, X, [22, 40, 30, 30])
    yc = oy + Yf + 16
    tubes = dict(lixa=(xs[0], yc - 3.5, 22, 7, 2, 75), pinc=(xs[1], yc - 12, 40, 24, 4, 60),
                 esm0=(xs[2], yc - 15, 30, 30, 6, 32), esm1=(xs[3], yc - 15, 30, 30, 6, 32))
    for k, (x, y, lx, ly, rad, h) in tubes.items():
        rr(f"{B} tubo {k}", x - w, y - w, 0, lx + 2 * w, ly + 2 * w, h, rad + w, "join", [B])
    for k, (x, y, lx, ly, rad, h) in tubes.items():
        rr(f"{B} oco {k}", x, y, 2, lx, ly, 100, rad, "cut", [B])
    color(B, "box")
    ra = (ox + b, oy + b, 88, 114); rg = (ox + b + 88 + 3, oy + b, 51, 95)
    alic_flat("P3B Alicate", ra, 2)
    i_grampos_flat("P3B Grampos", rg[0] + C, rg[1] + C, 2)
    x, y, *_ = tubes["lixa"]; i_lixa_up("P3B Lixa", x + C, y + C, 2)
    x, y, *_ = tubes["pinc"]; i_pincas_up("P3B Pinca", x + 2, y + 2, 2, per_row=3, rows=2, px=11, py=10)
    x, y, *_ = tubes["esm0"]; i_esmalte("P3B Esmalte", x + 2, y + 2, 2)
    return dict(body=B, size=[X, Yf + 30, 75])

def P3D(ox, oy):
    B = "P3D Inclinado"; X, b, Yb, Hb, Hf = 166, 4, 48, 55, 18
    Yf = b + 121 + 3
    rr(B, ox, oy, 0, X, Yf + 15, Hf, 10)
    chamfer(B + " chanfro frente", [ox + X / 2, oy, Hf], 2)
    rr(B + " bloco", ox, oy + Yf, 0, X, Yb, Hb, 10, "join", [B])
    chamfer(B + " chanfro bloco", [ox + X / 2, oy + Yf + Yb, Hb], 3)
    # 5.5 mm around each item: room for the R4 floor fillet + R8 corners
    ra = (ox + b, oy + b, 96, 121); rg = (ox + b + 96 + 3, oy + b, 59, 103)
    rr(B + " bolso alicate", ra[0], ra[1], 4, 96, 121, 30, 8, "cut", [B])
    fillet(B + " fundo alicate", [ra[0] + 48, ra[1], 4], 4)
    rr(B + " bolso grampos", rg[0], rg[1], 6, 59, 103, 30, 8, "cut", [B])
    fillet(B + " fundo grampos", [rg[0] + 29.5, rg[1], 6], 4)
    xs = p3_back_x(ox, X, [22, 36, 30, 30])
    y0 = oy + Yf + 5
    yz_prism(B + " fenda lixa", xs[0], 22, tilt_rect((y0, 7), 7, 120), "cut", [B])
    yz_prism(B + " copo pincas", xs[1], 36, tilt_rect((y0, 12), 24, 120), "cut", [B])
    ye = oy + Yf + 9
    for i in (0, 1):
        rr(f"{B} furo esm{i}", xs[2 + i], ye, 27, 30, 30, 60, 6, "cut", [B])
    color(B, "box")
    i_alicate("P3D Alicate", [ra[0] + 48, ra[1] + 5, 4], [1, 0, 0], [0, 1, 0])
    i_grampos_flat("P3D Grampos", rg[0] + 5.5, rg[1] + 5.5, 6)
    i_lixa_tilt("P3D Lixa", xs[0] + C, (y0 + 1.5 * N[0], 7 + 1.5 * N[1]))
    i_pincas_tilt("P3D Pinca", xs[1] + 1.5, (y0 + 2 * N[0], 12 + 2 * N[1]))
    i_esmalte("P3D Esmalte", xs[2] + 2, ye + 2, 27)
    return dict(body=B, size=[X, Yf + Yb, Hb])

VERSIONS = [
    ("P2A", lambda: P2A(0, 0)), ("P2B", lambda: P2B(OFFX, 0)), ("P2C", lambda: P2C(2 * OFFX, 0)), ("P2D", lambda: P2D(3 * OFFX, 0)),
    ("P3A", lambda: P3_solid("A", 0, OFFY)), ("P3B", lambda: P3B(OFFX, OFFY)),
    ("P3C", lambda: P3_solid("C", 2 * OFFX, OFFY, closed=True)), ("P3D", lambda: P3D(3 * OFFX, OFFY)),
]

if __name__ == "__main__":
    for vid, fn in VERSIONS:
        cmds = []
        info = fn()
        json.dump({"commands": cmds}, open(os.path.join(HERE, f"v1_{vid}.json"), "w"), indent=1)
        print(vid, len(cmds), "steps", info)
