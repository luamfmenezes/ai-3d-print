"""Generate SolidCraft batch scripts for the manicure organizer project.

usage: python3 gen.py   -> writes itens.json and propostas.json next to this file
Items are low-poly envelopes with dimensions from the Scaniverse scan (see ../README.md, Medidas).
Each proposal = one box body + item bodies placed inside (to check fit with inspect.interference).
World: X right, Y back, Z up, mm. Proposal k sits at X offset k*OFF.
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))

# ---- item dimensions (mm) -------------------------------------------------------------
LIXA = dict(L=175, W=19, T=4)            # nail file
PINCA = dict(L=95, W=10, T=8, n=6)       # tweezers (envelope: closed tip, open back)
ESM = dict(body=26, body_h=45, cap_d=16, cap_h=20)   # nail polish: square body + cap, total 65
ESM_H = ESM["body_h"] + ESM["cap_h"]
GRAMPO = dict(L=92, W=48, T=10)          # bobby-pin bag
ALIC = dict(L=107, W=85, T=12)           # cuticle nipper, handles open (spring)
C = 1.5                                  # clearance per side

COL = dict(lixa="#d9a441", pinca="#b9bcc2", esm="#e27fa6", grampo="#3a4a5a", alic="#1f8a8f", box="#f2efe9")

cmds = []
def add(cmd, **p):
    cmds.append({"command": cmd, "params": p})

def box(name, x0, y0, z0, lx, ly, lz, op="new", targets=None):
    p = dict(length=lx, width=ly, height=lz, corner=[x0, y0, z0], operation=op, name=name)
    if op in ("new",):
        p["body_name"] = name
    if targets:
        p["targets"] = targets
    add("solid.box", **p)

def cyl(name, base, d, h, axis="Z", op="new", targets=None):
    p = dict(diameter=d, height=h, base=base, axis=axis, operation=op, name=name)
    if op == "new":
        p["body_name"] = name
    if targets:
        p["targets"] = targets
    add("solid.cylinder", **p)

def color(bodies, key, opacity=None):
    p = dict(bodies=bodies, color=COL[key])
    if opacity is not None:
        p["opacity"] = opacity
    add("appearance.assign", **p)

# ---- items -------------------------------------------------------------------------------
def lixa(name, x0, y0, z0, orient="x"):
    """orient: x / y (lying, long along X / Y), z (standing on its end, wide face along X)."""
    L, W, T = LIXA["L"], LIXA["W"], LIXA["T"]
    dims = {"x": (L, W, T), "y": (W, L, T), "z": (W, T, L)}[orient]
    box(name, x0, y0, z0, *dims)
    color([name], "lixa")

def pincas(prefix, x0, y0, z0, orient="y", n=None, pitch=None, rows=1, row_pitch=10):
    """n tweezers side by side. orient y: lying, long along Y, side by side along X.
    orient z: standing tips up, side by side along X (thickness along Y)."""
    n = n or PINCA["n"]
    L, W, T = PINCA["L"], PINCA["W"], PINCA["T"]
    names = []
    per_row = -(-n // rows)
    for i in range(n):
        nm = f"{prefix} {i+1}"
        r, j = divmod(i, per_row)
        if orient == "y":
            box(nm, x0 + i * (pitch or W), y0, z0, W, L, 6)          # lying on the flat side: arms spread ~6 mm
        else:  # z
            box(nm, x0 + j * (pitch or W), y0 + r * row_pitch, z0, W, T, L)
        names.append(nm)
    color(names, "pinca")

def esmalte(name, x0, y0, z0, orient="z"):
    """x0,y0,z0 = min corner of the envelope. z: standing. y: lying, cap toward +Y."""
    b, bh, cd, ch = ESM["body"], ESM["body_h"], ESM["cap_d"], ESM["cap_h"]
    if orient == "z":
        box(name, x0, y0, z0, b, b, bh)
        cyl(name + " tampa", [x0 + b / 2, y0 + b / 2, z0 + bh], cd, ch)
    else:
        box(name, x0, y0, z0, b, bh, b)
        cyl(name + " tampa", [x0 + b / 2, y0 + bh, z0 + b / 2], cd, ch, axis="Y")
    add("solid.combine", target=name, tools=[name + " tampa"], operation="join", name=name + " uniao")
    color([name], "esm")

def grampos(name, x0, y0, z0, orient="y"):
    L, W, T = GRAMPO["L"], GRAMPO["W"], GRAMPO["T"]
    dims = {"x": (L, W, T), "y": (W, L, T), "z": (W, T, L)}[orient]
    box(name, x0, y0, z0, *dims)
    color([name], "grampo")

ALIC_UV = [(-8, 0), (8, 0), (11, 30), (42.5, 107), (30.5, 107), (0, 45), (-30.5, 107), (-42.5, 107), (-11, 30)]

def alicate(name, tip, u_dir, v_dir):
    """Flat V outline (tip at v=0, handles open at v=107, width 85), extruded T along u x v.
    tip = world point of the tip centre on the plane; u_dir across, v_dir from tip to handles."""
    add("sketch.create", plane={"origin": tip, "x_dir": u_dir, "y_dir": v_dir}, name=name + " perfil")
    add("sketch.line", points=[list(p) for p in ALIC_UV], closed=True)
    add("sketch.finish")
    add("solid.extrude", distance=ALIC["T"], operation="new", body_name=name, name=name)
    color([name], "alic")


def build_items():
    global cmds
    cmds = []
    lixa("Lixa", 0, 160, 0, "x")
    pincas("Pinca", 0, 40, 0, "y")
    esmalte("Esmalte", 80, 60, 0, "z")
    grampos("Grampos", 130, 40, 0, "y")
    alicate("Alicate", [240, 40, 0], [1, 0, 0], [0, 1, 0])
    return cmds

# ---- proposals -----------------------------------------------------------------------------
OFF = 260

def p1(ox):
    """P1 Bandeja com rebaixos: everything lying in pockets of a 16 mm plate; polish stands in a square hole."""
    B = "P1 Bandeja"
    H, b, w = 16, 4, 3
    X, Y = 195, 186
    box(B, ox, 0, 0, X, Y, H)
    # col 1: lixa along Y
    lx0 = ox + b
    box("P1 rebaixo lixa", lx0, b, H - 6, 22, 178, 7, "cut", [B])
    # col 2: alicate (tip front... pocket 88 x 110) at back, grampos 95 x 51 in front
    c2 = lx0 + 22 + w
    box("P1 rebaixo alicate", c2 + 3.5, 72, H - 14, 88, 110, 15, "cut", [B])
    box("P1 rebaixo grampos", c2, 18, H - 12, 95, 51, 13, "cut", [B])
    # col 3: pincas 64 x 98 at back, polish hole 29 x 29 in front
    c3 = c2 + 95 + w
    box("P1 rebaixo pincas", c3, 84, H - 10, 64, 98, 11, "cut", [B])
    box("P1 furo esmalte", c3 + 17.5, 52, H - 14, 29, 29, 15, "cut", [B])
    color([B], "box")
    # items
    lixa("P1 Lixa", lx0 + C, b + C, H - 6, "y")
    alicate("P1 Alicate", [c2 + 3.5 + 44, 72 + C, H - 14], [1, 0, 0], [0, 1, 0])
    grampos("P1 Grampos", c2 + C, 18 + C, H - 12, "x")
    pincas("P1 Pinca", c3 + 2, 84 + C, H - 10, "y")
    esmalte("P1 Esmalte", c3 + 17.5 + C, 52 + C, H - 14, "z")
    return dict(name=B, size=[X, Y, H])

def p2(ox):
    """P2 Tudo em pe: 173 x 53 x 60 block, every item standing in its own slot."""
    B = "P2 Vertical"
    H, w = 60, 3
    X, Y = 173, 53
    box(B, ox, 0, 0, X, Y, H)
    yb = w + 29 + w            # back row starts here (front row is 29 deep)
    # back row: alicate 88 x 15 | lixa 22 x 7 | grampos 51 x 13, depth 57
    x = ox + w
    box("P2 fenda alicate", x, yb, 3, 88, 15, H, "cut", [B]); xa = x; x += 88 + w
    box("P2 fenda lixa", x, yb + 4, 3, 22, 7, H, "cut", [B]); xl = x; x += 22 + w
    box("P2 fenda grampos", x, yb + 1, 3, 51, 13, H, "cut", [B]); xg = x
    # front row: pincas cup 64 x 24 (depth 50), 3 polish holes 29 x 29 (depth 30)
    x = ox + w
    box("P2 copo pincas", x, w + 2.5, 10, 64, 24, H, "cut", [B]); xp = x; x += 64 + w
    xe = []
    for i in range(3):
        box(f"P2 furo esmalte {i+1}", x, w, 30, 29, 29, H, "cut", [B]); xe.append(x); x += 29 + w
    color([B], "box")
    # items: alicate standing handles down (tip up)
    alicate("P2 Alicate", [xa + 44, yb + C, 3 + ALIC["L"]], [1, 0, 0], [0, 0, -1])   # normal = x * -z = +y
    lixa("P2 Lixa", xl + C, yb + 4 + C / 2, 3, "z")
    grampos("P2 Grampos", xg + C, yb + 1 + C, 3, "z")
    pincas("P2 Pinca", xp + 2, w + 2.5 + 8, 10, "z")   # 6 in one row, 64 x 24 cup
    esmalte("P2 Esmalte", xe[0] + C, w + C, 30, "z")
    return dict(name=B, size=[X, Y, H])

def p3(ox):
    """P3 Degraus: low front tray (18) with flat alicate + grampos, tall back block (55) with
    standing lixa, pincas and 2 polishes."""
    B = "P3 Degraus"
    b, w = 4, 3
    X = 150
    Yf = b + 110 + w            # front tray depth 117
    Yb = 37                     # back block depth
    box(B, ox, 0, 0, X, Yf, 18)
    box("P3 bloco", ox, Yf, 0, X, Yb, 55, "join", [B])
    # front pockets
    box("P3 rebaixo alicate", ox + b, b, 4, 88, 110, 20, "cut", [B])
    box("P3 rebaixo grampos", ox + b + 88 + w, b, 6, 51, 95, 20, "cut", [B])
    # back row (y from Yf + 4): lixa 22 x 7, pincas 40 x 24, esmalte 29 x 29 x2
    yb = Yf + 4
    x = ox + b + 2
    box("P3 fenda lixa", x, yb + 11, 5, 22, 7, 60, "cut", [B]); xl = x; x += 22 + w
    box("P3 copo pincas", x, yb + 2.5, 10, 40, 24, 60, "cut", [B]); xp = x; x += 40 + w
    xe = []
    for i in range(2):
        box(f"P3 furo esmalte {i+1}", x, yb, 27, 29, 29, 60, "cut", [B]); xe.append(x); x += 29 + w
    color([B], "box")
    alicate("P3 Alicate", [ox + b + 44, b + C, 4], [1, 0, 0], [0, 1, 0])
    grampos("P3 Grampos", ox + b + 88 + w + C, b + C, 6, "y")
    lixa("P3 Lixa", xl + C, yb + 11 + C / 2, 5, "z")
    pincas("P3 Pinca", xp + 2, yb + 2.5 + 2, 10, "z", pitch=11, rows=2)   # 2 rows of 3 in a 40 x 24 cup
    esmalte("P3 Esmalte", xe[0] + C, yb + C, 27, "z")
    return dict(name=B, size=[X, Yf + Yb, 55])

def p4(ox):
    """P4 Estojo com tampa: closed case, everything lying, thin walls + dividers, separate lid."""
    B = "P4 Estojo"
    t, d = 2.4, 2.0              # wall, divider
    inner_h = 28
    X = t + 22 + d + 95 + d + 64 + t      # 189.8
    Y = t + 178 + t                        # 182.8
    H = 2 + inner_h
    box(B, ox, 0, 0, X, Y, H)
    # cavity then add dividers back
    box("P4 cavidade", ox + t, t, 2, X - 2 * t, Y - 2 * t, H, "cut", [B])
    c1 = ox + t; c2 = c1 + 22 + d; c3 = c2 + 95 + d
    box("P4 divisoria 1", c1 + 22, t, 2, d, 178, 20, "join", [B])
    box("P4 divisoria 2", c2 + 95, t, 2, d, 178, 20, "join", [B])
    box("P4 divisoria 3", c2, t + 51, 2, 95, d, 20, "join", [B])       # grampos | alicate
    box("P4 divisoria 4", c3, t + 68, 2, 64, d, 20, "join", [B])       # esmalte | pincas
    color([B], "box")
    # lid: plate 3 mm + lip 2 mm that fits inside walls (0.3 clearance), shown lifted 15 mm
    L = "P4 Tampa"
    zl = H + 15
    box(L, ox, 0, zl, X, Y, 3)
    box("P4 aba tampa", ox + t + 0.3, t + 0.3, zl - 2, X - 2 * t - 0.6, Y - 2 * t - 0.6, 2, "join", [L])
    box("P4 aba oca", ox + t + 2.3, t + 2.3, zl - 2.5, X - 2 * t - 4.6, Y - 2 * t - 4.6, 2.5, "cut", [L])
    add("appearance.assign", bodies=[L], color=COL["box"], opacity=0.35)
    # items
    lixa("P4 Lixa", c1 + C, t + C, 2, "y")
    grampos("P4 Grampos", c2 + C, t + C, 2, "x")
    alicate("P4 Alicate", [c2 + 47.5, t + 51 + d + C, 2], [1, 0, 0], [0, 1, 0])
    esmalte("P4 Esmalte", c3 + 19, t + C, 2, "y")
    pincas("P4 Pinca", c3 + 2, t + 68 + d + C, 2, "y")
    return dict(name=B, size=[X, Y, H + 3])

def p5(ox):
    """P5 Redondo: Ø118 x 60 cylinder caddy, everything standing."""
    B = "P5 Redondo"
    H = 60
    cx, cy = ox + 59, 59
    cyl(B, [cx, cy, 0], 118, H)
    box("P5 fenda alicate", cx - 44, cy + 14.5, 5, 88, 15, H, "cut", [B])
    box("P5 fenda grampos", cx - 47.5, cy - 6.5, 5, 51, 13, H, "cut", [B])
    box("P5 fenda lixa", cx + 14, cy - 3.5, 5, 22, 7, H, "cut", [B])
    box("P5 copo pincas", cx - 38, cy - 38, 15, 36, 24, H, "cut", [B])
    box("P5 furo esmalte", cx + 22 - 14.5, cy - 26 - 14.5, 32, 29, 29, H, "cut", [B])
    color([B], "box")
    alicate("P5 Alicate", [cx, cy + 14.5 + C, 5 + ALIC["L"]], [1, 0, 0], [0, 0, -1])
    grampos("P5 Grampos", cx - 47.5 + C, cy - 6.5 + C, 5, "z")
    lixa("P5 Lixa", cx + 14 + C, cy - 3.5 + C / 2, 5, "z")
    pincas("P5 Pinca", cx - 38 + 1.5, cy - 38 + 2, 15, "z", pitch=11, rows=2)   # 2 rows of 3 in a 36 x 24 cup
    esmalte("P5 Esmalte", cx + 22 - 13, cy - 26 - 13, 32, "z")
    return dict(name=B, size=[118, 118, H])

def p6(ox):
    """P6 Modular: one open bin per item (wall 2, floor 1.6), loose in a drawer or side by side."""
    t, f, g = 2.0, 1.6, 4.0
    bins = []
    def bin_(name, x0, y0, ix, iy, h):
        box(name, x0, y0, 0, ix + 2 * t, iy + 2 * t, h)
        box(name + " oco", x0 + t, y0 + t, f, ix, iy, h, "cut", [name])
        color([name], "box")
        bins.append(name)
        return x0 + t, y0 + t
    ax, ay = bin_("P6 Bin lixa", ox, 0, 22, 178, 12)
    lixa("P6 Lixa", ax + C, ay + C, f, "y")
    x = ox + 26 + g
    ax, ay = bin_("P6 Bin alicate", x, 0, 88, 110, 20)
    alicate("P6 Alicate", [ax + 44, ay + C, f], [1, 0, 0], [0, 1, 0])
    gx, gy = bin_("P6 Bin grampos", x, 114 + g, 95, 51, 16)
    grampos("P6 Grampos", gx + C, gy + C, f, "x")
    x2 = x + 99 + g
    px, py = bin_("P6 Bin pincas", x2, 0, 64, 98, 14)
    pincas("P6 Pinca", px + 2, py + C, f, "y")
    ex, ey = bin_("P6 Copo esmalte", x2, 102 + g, 29, 29, 35)
    esmalte("P6 Esmalte", ex + C, ey + C, f, "z")
    return dict(name="P6 Modular", size=None, bins=bins)


def build_proposals():
    global cmds
    cmds = []
    info = []
    for k, fn in enumerate([p1, p2, p3, p4, p5, p6]):
        info.append(fn(k * OFF))
    return cmds, info


if __name__ == "__main__":
    json.dump({"commands": build_items()}, open(os.path.join(HERE, "itens.json"), "w"), indent=1)
    c, info = build_proposals()
    json.dump({"commands": c}, open(os.path.join(HERE, "propostas.json"), "w"), indent=1)
    print(len(c), "proposal steps;", json.dumps(info))
