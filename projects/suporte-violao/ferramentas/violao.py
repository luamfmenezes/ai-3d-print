#!/usr/bin/env python3
"""Simplified classical guitar (Di Giorgio Tarrega, ESTIMATED standard classical dims) + wall.

Guitar local frame: origin = nut, at the middle of the neck thickness.
  Z up along the neck (headstock +Z, body -Z), Y = front (+, soundboard side) / back (-), X = width.
Usage: python3 violao.py build > build.json   (bodies in local frame)
       python3 violao.py place <theta_deg> <yp> <zp> > place.json
"""
import json, math, sys

# --- estimated dimensions (mm)
NUT_W, JOINT_W = 52, 62          # neck width at nut / at body joint (12th fret)
NECK_LEN = 325                   # nut -> body joint (half of 650 scale)
SCALE = 650
FRET_FRONT, TOP_Y = 10.5, 3.5    # fretboard surface y, soundboard y
NECK_BACK = -12                  # neck back y (neck 22.5 thick incl. fretboard)
BODY_LEN, BODY_DEPTH = 485, 98
UPPER_R, LOWER_R, WAIST_HALF = 140, 182.5, 117.5
HEAD_LEN, HEAD_W, HEAD_T, HEAD_ANG = 190, 74, 19, 13
SOUNDHOLE_D = 85

def build():
    C = []
    add = lambda cmd, **p: C.append({"command": cmd, "params": p})
    zj = -NECK_LEN                      # body joint (top of body)
    zb = zj - BODY_LEN                  # bottom of body
    back = TOP_Y - BODY_DEPTH
    # body: two bouts + waist cut  (XZ sketch: sketch y = -Z)
    add("sketch.create", plane="XZ", offset=back, name="BodySketch")
    add("sketch.circle.center", center=[0, -(zj - UPPER_R)], radius=UPPER_R)
    add("sketch.circle.center", center=[0, -(zb + LOWER_R)], radius=LOWER_R)
    add("sketch.finish")
    add("solid.extrude", distance=BODY_DEPTH, name="Body", body_name="Corpo")
    zw = zj - 205; rw = 90
    add("sketch.create", plane="XZ", name="WaistSketch")
    add("sketch.circle.center", center=[WAIST_HALF + rw, -zw], radius=rw)
    add("sketch.circle.center", center=[-(WAIST_HALF + rw), -zw], radius=rw)
    add("sketch.finish")
    add("solid.extrude", through_all=True, direction="symmetric", operation="cut", name="Waist")
    # sound hole (deep pocket so it reads dark)
    add("solid.cylinder", diameter=SOUNDHOLE_D, height=70, base=[0, TOP_Y - 70, zj - 150], axis=[0, 1, 0],
        operation="cut", targets=["Corpo"], name="SoundHole")
    # neck (wood) and fretboard, tapered in width
    def trap(z0, z1, w0, w1):
        return [[-w0 / 2, -z0], [w0 / 2, -z0], [w1 / 2, -z1], [-w1 / 2, -z1]]
    add("sketch.create", plane="XZ", offset=NECK_BACK, name="NeckSketch")
    add("sketch.line", points=trap(0, zj - 6, NUT_W, JOINT_W + 0.4), closed=True)
    add("sketch.finish")
    add("solid.extrude", distance=TOP_Y - NECK_BACK, operation="new", name="Neck", body_name="Braco")
    add("solid.fillet", edges=[[NUT_W / 2 + 2.5, NECK_BACK, -160], [-(NUT_W / 2 + 2.5), NECK_BACK, -160]], radius=10, name="NeckBack")
    zfb = zj - 100
    wfb = NUT_W + (JOINT_W - NUT_W) * (-zfb) / NECK_LEN
    add("sketch.create", plane="XZ", offset=TOP_Y, name="FretboardSketch")
    add("sketch.line", points=trap(0, zfb, NUT_W, wfb), closed=True)
    add("sketch.finish")
    add("solid.extrude", distance=FRET_FRONT - TOP_Y, operation="new", name="Fretboard", body_name="Escala")
    # bridge
    add("solid.box", length=180, width=9, height=28, center=[0, TOP_Y + 4.5, -SCALE - 5], operation="new", body_name="Ponte")
    # headstock on a plane tilted back HEAD_ANG, front face through (0, 2, 0)
    a = math.radians(HEAD_ANG)
    plane = {"origin": [0, 2, 0], "x_dir": [1, 0, 0], "y_dir": [0, -math.sin(a), math.cos(a)]}
    add("sketch.create", plane=plane, name="HeadSketch")
    hw = HEAD_W / 2
    add("sketch.line", points=[[-NUT_W / 2, 0], [NUT_W / 2, 0], [hw, 22], [hw, HEAD_LEN], [-hw, HEAD_LEN], [-hw, 22]], closed=True)
    add("sketch.finish")
    add("solid.extrude", distance=HEAD_T, operation="new", name="Head", body_name="Mao")
    add("sketch.create", plane=plane, name="HeadSlots")
    add("sketch.slot.overall", p0=[17, 45], p1=[17, 170], width=15)
    add("sketch.slot.overall", p0=[-17, 45], p1=[-17, 170], width=15)
    add("sketch.finish")
    add("solid.extrude", through_all=True, direction="symmetric", operation="cut", name="Slots")
    # 6 strings: from saddle (y=14) to nut (y=11.5)
    for i in range(6):
        xn = -22 + i * 44 / 5; xb = -29 + i * 58 / 5
        v = [xn - xb, 11.5 - 14, SCALE]
        L = math.sqrt(sum(c * c for c in v))
        add("solid.cylinder", diameter=1.0 if i < 3 else 0.8, height=round(L, 3), base=[xb, 14, -SCALE],
            axis=[round(c / L, 6) for c in v], operation="new", body_name=f"Corda{i+1}")
    return C

BODIES = ["Corpo", "Braco", "Escala", "Ponte", "Mao"] + [f"Corda{i+1}" for i in range(6)]

def place(theta, yp, zp):
    return [{"command": "solid.move", "params": {"bodies": BODIES, "axis": [1, 0, 0], "angle": f"{theta} deg",
             "origin": [0, 0, 0], "translate": [0, yp, zp], "name": "PosicionaViolao"}}]

if __name__ == "__main__":
    if sys.argv[1] == "build":
        print(json.dumps({"commands": build(), "report": True}))
    else:
        print(json.dumps({"commands": place(*map(float, sys.argv[2:5])), "report": True}))
