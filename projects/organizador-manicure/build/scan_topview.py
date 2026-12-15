import re, sys, numpy as np
from PIL import Image, ImageDraw
usda, tex, out = sys.argv[1:4]
txt = open(usda).read()
def arr(name, n):
    m = re.search(name + r" = \[(.*?)\]", txt, re.S)
    nums = np.array(re.findall(r"-?[\d.]+(?:e-?\d+)?", m.group(1)), float)
    return nums.reshape(-1, n) if n > 1 else nums
P = arr(r"point3f\[\] points", 3) * 1000
F = arr(r"int\[\] faceVertexIndices", 1).astype(int).reshape(-1, 3)
ST = arr(r"texCoord2f\[\] primvars:st", 2)
# Y-up -> Z-up: (x, y, z) -> (x, -z, y)
P = np.stack([P[:, 0], -P[:, 2], P[:, 1]], 1)
# fit table plane: RANSAC on vertices
rng = np.random.default_rng(0); best = None
for _ in range(400):
    a, b, c = P[rng.choice(len(P), 3, replace=False)]
    n = np.cross(b - a, c - a); 
    if np.linalg.norm(n) < 1e-6: continue
    n /= np.linalg.norm(n)
    if abs(n[2]) < 0.9: continue
    inl = np.abs((P - a) @ n) < 3
    if best is None or inl.sum() > best[0]: best = (inl.sum(), n, a)
_, n, a = best
inl = np.abs((P - a) @ n) < 3
c0 = P[inl].mean(0); u, s, vt = np.linalg.svd(P[inl] - c0); n = vt[2]
if n[2] < 0: n = -n
# rotation taking n to z
z = np.array([0, 0, 1.]); v = np.cross(n, z); cth = n @ z
Vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
R = np.eye(3) + Vx + Vx @ Vx / (1 + cth)
Q = (P - c0) @ R.T
print("table inliers", inl.sum(), "normal", n)
np.save(out + ".pts.npy", Q); np.save(out + ".faces.npy", F)
T = np.asarray(Image.open(tex).convert("RGB")); th, tw = T.shape[:2]
res = float(sys.argv[4]) if len(sys.argv) > 4 else 0.5
x0, y0 = Q[inl][:, 0].min(), Q[inl][:, 1].min(); x1, y1 = Q[inl][:, 0].max(), Q[inl][:, 1].max()
import os
if os.environ.get('CROP'): x0,y0,x1,y1=map(float,os.environ['CROP'].split(','))
G=int(os.environ.get('GRID','50'))
W, H = int((x1 - x0) / res) + 1, int((y1 - y0) / res) + 1
img = np.full((H, W, 3), 60, np.uint8); zb = np.full((H, W), -1e9)
px = (Q[:, 0] - x0) / res; py = (y1 - Q[:, 1]) / res
for f in F:
    xs, ys = px[f], py[f]
    if Q[f, 2].max() > 200 or Q[f,2].min() < -20: continue
    mnx, mxx = int(max(0, np.floor(xs.min()))), int(min(W - 1, np.ceil(xs.max())))
    mny, mxy = int(max(0, np.floor(ys.min()))), int(min(H - 1, np.ceil(ys.max())))
    if mnx > mxx or mny > mxy: continue
    gx, gy = np.meshgrid(np.arange(mnx, mxx + 1) + .5, np.arange(mny, mxy + 1) + .5)
    d = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
    if abs(d) < 1e-9: continue
    l0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / d
    l1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / d
    l2 = 1 - l0 - l1
    m = (l0 >= -1e-3) & (l1 >= -1e-3) & (l2 >= -1e-3)
    if not m.any(): continue
    zz = l0 * Q[f[0], 2] + l1 * Q[f[1], 2] + l2 * Q[f[2], 2]
    uv = l0[..., None] * ST[f[0]] + l1[..., None] * ST[f[1]] + l2[..., None] * ST[f[2]]
    iy, ix = (gy[m] - .5).astype(int), (gx[m] - .5).astype(int)
    better = zz[m] > zb[iy, ix]
    iy, ix = iy[better], ix[better]
    tu = np.clip((uv[m][better][:, 0] * tw).astype(int), 0, tw - 1)
    tv = np.clip(((1 - uv[m][better][:, 1]) * th).astype(int), 0, th - 1)
    img[iy, ix] = T[tv, tu]; zb[iy, ix] = zz[m][better]
im = Image.fromarray(img); dr = ImageDraw.Draw(im)
for gxmm in range(int(np.ceil(x0 / G)) * G, int(x1), G):
    X = (gxmm - x0) / res; dr.line([(X, 0), (X, H)], fill=(255, 255, 0) if gxmm % (5*G) == 0 else (120, 120, 0), width=1)
    (gxmm%(5*G)==0) and dr.text((X + 2, 2), str(gxmm), fill=(255, 255, 0))
for gymm in range(int(np.ceil(y0 / G)) * G, int(y1), G):
    Y = (y1 - gymm) / res; dr.line([(0, Y), (W, Y)], fill=(255, 255, 0) if gymm % (5*G) == 0 else (120, 120, 0), width=1)
    (gymm%(5*G)==0) and dr.text((2, Y + 2), str(gymm), fill=(255, 255, 0))
im.save(out + ".png"); np.save(out + ".z.npy", zb)
print("img", W, H, "res", res, "x0", x0, "y1", y1)
