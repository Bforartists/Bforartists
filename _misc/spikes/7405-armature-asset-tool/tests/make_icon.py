# SPDX-License-Identifier: GPL-2.0-or-later
# writes the tool icon bfa_rigging/icons/asset_tool.dat (triangle geometry icon: "VCO", size and start bytes, coordinates, vertex colours)
import math, os
tris, cols = [], []
def tri(a, b, c, col):
    tris.append((a, b, c)); cols.append(col)
def poly(p, col):
    for i in range(1, len(p) - 1):
        tri(p[0], p[i], p[i + 1], col)
def kite(a, b, w, col):
    dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy); px, py = -dy / L * w, dx / L * w
    m = (a[0] + 0.2 * dx, a[1] + 0.2 * dy)
    poly([a, (m[0] - px, m[1] - py), b, (m[0] + px, m[1] + py)], col)
def disc(c, r, col):
    poly([(c[0] + r * math.cos(math.tau * i / 12), c[1] + r * math.sin(math.tau * i / 12)) for i in range(12)], col)
WHITE, ORANGE = (230, 230, 230, 255), (255, 160, 50, 255)
kite((35, 40), (118, 135), 30, WHITE)
kite((118, 135), (215, 100), 24, WHITE)
disc((35, 40), 24, ORANGE); disc((118, 135), 24, ORANGE); disc((215, 100), 22, ORANGE)
poly([(163, 190), (240, 190), (240, 212), (163, 212)], WHITE)          # a plus: add an asset
poly([(190, 163), (212, 163), (212, 240), (190, 240)], WHITE)
out = bytearray(b"VCO\x00" + bytes((255, 255, 0, 0)))
for t in tris:
    for x, y in t:
        out += bytes((max(0, min(255, int(round(x)))), max(0, min(255, int(round(y))))))
for c in cols:
    out += bytes(c) * 3
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bfa_rigging", "icons", "asset_tool.dat")
open(p, "wb").write(out)
print(len(tris), "triangles", len(out), "bytes")
