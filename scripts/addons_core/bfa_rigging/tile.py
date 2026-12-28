# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""The tile picture of an armature asset: a small PNG drawn in plain Python, without the GPU (it works in the
background): a dark ground, a limb of bone coloured segments with a light core, a disc at every joint, the plug in
yellow, the tip in green, a ring at every socket. Save Armature Asset uses it until a picture is captured or loaded.
"""

import zlib
import struct

BG = (40, 40, 46, 255)
BONE, CORE = (70, 80, 90, 255), (210, 210, 210, 255)
JOINT, PLUG, TIP, RING = (120, 200, 255, 255), (255, 210, 50, 255), (120, 255, 160, 255), (140, 220, 255, 255)


def project(points, sockets=(), size=128, margin=18):
    """3D points (x, y, z tuples) to tile pixels: the two axes with the largest extent (front view X/Z by preference)
    fit into the tile, centred; up is up. -> (points2d, sockets2d)"""
    allp = list(points) + list(sockets)
    if not allp:
        return [], []
    ext = [max(p[i] for p in allp) - min(p[i] for p in allp) for i in range(3)]
    order = sorted(range(3), key=lambda i: -ext[i])
    # the widest plane: the two largest extents, so that a part that zigzags front to back is not a straight line
    ax, ay = order[0], order[1]
    if ax == 2:                                 # up is up: when Z is one of them it is the vertical axis
        ax, ay = ay, 2
    lo = [min(p[i] for p in allp) for i in range(3)]
    sx = ext[ax] if ext[ax] > 1e-9 else 1e-9
    sy = ext[ay] if ext[ay] > 1e-9 else 1e-9
    s = (size - 2 * margin) / max(sx, sy, 1e-9)
    ox = (size - sx * s) / 2
    oy = (size - sy * s) / 2

    def f(p):
        return (ox + (p[ax] - lo[ax]) * s, size - (oy + (p[ay] - lo[ay]) * s))
    return [f(p) for p in points], [f(p) for p in sockets]


def write_png(path, pts2d, plug_index=0, sockets2d=(), size=128):
    img = [[BG] * size for _ in range(size)]

    def disc(cx, cy, r, col):
        for y in range(max(0, int(cy - r - 1)), min(size, int(cy + r + 2))):
            for x in range(max(0, int(cx - r - 1)), min(size, int(cx + r + 2))):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    img[y][x] = col

    def ring(cx, cy, r, col, w=2.2):
        for y in range(max(0, int(cy - r - 3)), min(size, int(cy + r + 4))):
            for x in range(max(0, int(cx - r - 3)), min(size, int(cx + r + 4))):
                d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
                if abs(d - r) <= w / 2:
                    img[y][x] = col
    for (x0, y0), (x1, y1) in zip(pts2d, pts2d[1:]):
        for i in range(201):
            t = i / 200
            disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, 5, BONE)
            disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, 2, CORE)
    for k, (x, y) in enumerate(pts2d):
        disc(x, y, 7, PLUG if k == plug_index else (TIP if k == len(pts2d) - 1 else JOINT))
    for x, y in sockets2d:
        ring(x, y, 8, RING)
    raw = b"".join(b"\x00" + bytes(v for px in row for v in px) for row in img)

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) +
                 chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    return path
