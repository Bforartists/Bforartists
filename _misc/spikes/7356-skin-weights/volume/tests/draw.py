# What it is: tiny own drawing code with numpy: PNG writer, line plots, z-buffered mesh pictures (issue #7356).
# Must never: need anything beyond numpy and the standard library.
import struct, zlib
import numpy as np

FONT = {c: np.array([int(b) for b in bits]).reshape(5, 3) for c, bits in {
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111",
    "4": "101101111001001", "5": "111100111001111", "6": "111100111101111", "7": "111001001001001",
    "8": "111101111101111", "9": "111101111001111", ".": "000000000000010", "-": "000000111000000",
    "%": "101001010100101", " ": "000000000000000", "a": "000011101101011", "b": "100100110101110",
    "c": "000011100100011", "d": "001001011101011", "e": "000111111100011", "g": "011101111001110",
    "h": "100100110101101", "i": "010000010010010", "k": "100101110110101", "l": "010010010010001",
    "m": "000101111111101", "n": "000110101101101", "o": "000010101101010", "p": "000110101110100",
    "r": "000101110100100", "s": "000011110011110", "t": "010111010010011", "u": "000101101101011",
    "v": "000101101101010", "w": "000101111111101", "x": "000101010101101", "y": "000101011001110",
    "f": "011010111010010", "=": "000111000111000", "j": "001000001101010", "q": "000011101011001",
    "z": "000111010100111"}.items()}

COLOURS = [(40, 90, 200), (220, 120, 20), (30, 150, 80), (200, 40, 60), (130, 70, 180), (100, 100, 100)]


def png(path, img):
    h, w, _ = img.shape
    raw = b"".join(b"\0" + img[y].tobytes() for y in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def text(img, x, y, s, col=(0, 0, 0), scale=2):
    for ch in s.lower():
        g = FONT.get(ch)
        if g is not None:
            big = np.kron(g, np.ones((scale, scale))) > 0
            sub = img[y:y + big.shape[0], x:x + big.shape[1]]
            sub[big[:sub.shape[0], :sub.shape[1]]] = col
        x += 4 * scale


def plot(path, series, xlabel="", ylabel="", size=(900, 520), title="", ylim=None):
    """series: list of (label, x, y, dots)."""
    w, h = size
    img = np.full((h, w, 3), 255, np.uint8)
    xs = np.concatenate([s[1] for s in series]); ys = np.concatenate([s[2] for s in series])
    x0, x1 = xs.min(), xs.max()
    y0, y1 = ylim or (min(0, ys.min()), ys.max())
    L, R, T, B = 70, 20, 50, 60
    px = lambda x: L + (x - x0) / (x1 - x0 + 1e-12) * (w - L - R)
    py = lambda y: h - B - (y - y0) / (y1 - y0 + 1e-12) * (h - T - B)
    for k in range(6):
        yy = int(py(y0 + (y1 - y0) * k / 5)); img[yy, L:w - R] = 220
        text(img, 6, yy - 5, "%.3g" % (y0 + (y1 - y0) * k / 5))
        xv = x0 + (x1 - x0) * k / 5; xx = int(px(xv))
        img[T:h - B, min(xx, w - 1)] = 220
        text(img, max(0, xx - 16), h - B + 8, "%.3g" % xv)
    for i, (label, x, y, dots) in enumerate(series):
        col = COLOURS[i % len(COLOURS)]
        P = np.stack([px(np.asarray(x, float)), py(np.clip(np.asarray(y, float), y0, y1))], 1)
        if dots:
            for a in P.astype(int):
                img[max(0, a[1] - 1):a[1] + 2, max(0, a[0] - 1):a[0] + 2] = col
        else:
            for a, b in zip(P[:-1], P[1:]):
                n = int(np.abs(b - a).max()) + 1
                for q in (a + (b - a) * np.linspace(0, 1, n)[:, None]).astype(int):
                    img[q[1] - 1:q[1] + 1, q[0]:q[0] + 2] = col
        text(img, L + 10, T + 6 + 16 * i, label, col)
    text(img, L, 14, title, (0, 0, 0))
    text(img, w // 2 - len(xlabel) * 4, h - 22, xlabel)
    text(img, 6, 32, ylabel)
    png(path, img)


def render(points, tris, colours, view="front", size=700, box=None):
    """Orthographic, z-buffered, simply shaded. colours: per point, 0..255."""
    if view == "front":   u, v, d, sd = 0, 2, 1, 1
    elif view == "side":  u, v, d, sd = 1, 2, 0, -1
    else:                 u, v, d, sd = 0, 1, 2, -1
    P = np.stack([points[:, u], points[:, v], points[:, d] * sd], 1)
    lo, hi = box if box is not None else (P[:, :2].min(0), P[:, :2].max(0))
    s = (size - 20) / max(hi - lo)
    W, H = int((hi - lo)[0] * s) + 20, int((hi - lo)[1] * s) + 20
    img = np.full((H, W, 3), 255, np.uint8)
    z = np.full((H, W), np.inf)
    Q = np.stack([(P[:, 0] - lo[0]) * s + 10, H - 10 - (P[:, 1] - lo[1]) * s, P[:, 2]], 1)
    for t in tris:
        a, b, c = Q[t]
        x0, y0 = np.floor(np.min([a[:2], b[:2], c[:2]], 0)).astype(int)
        x1, y1 = np.ceil(np.max([a[:2], b[:2], c[:2]], 0)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, W - 1), min(y1, H - 1)
        if x1 < x0 or y1 < y0:
            continue
        xx, yy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(area) < 1e-9:
            continue
        w1 = ((xx - a[0]) * (c[1] - a[1]) - (yy - a[1]) * (c[0] - a[0])) / area
        w2 = ((b[0] - a[0]) * (yy - a[1]) - (b[1] - a[1]) * (xx - a[0])) / area
        w0 = 1 - w1 - w2
        depth = w0 * a[2] + w1 * b[2] + w2 * c[2]
        hit = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6) & (depth < z[y0:y1 + 1, x0:x1 + 1])
        if not hit.any():
            continue
        n = np.cross(points[t[1]] - points[t[0]], points[t[2]] - points[t[0]])
        shade = 0.45 + 0.55 * abs(n[d]) / (np.linalg.norm(n) + 1e-20)
        col = (w0[..., None] * colours[t[0]] + w1[..., None] * colours[t[1]] + w2[..., None] * colours[t[2]]) * shade
        z[y0:y1 + 1, x0:x1 + 1][hit] = depth[hit]
        img[y0:y1 + 1, x0:x1 + 1][hit] = np.clip(col[hit], 0, 255).astype(np.uint8)
    return img


def heat(t):
    """0 blue, 0.5 green/yellow, 1 red (as weight painting shows it)."""
    t = np.clip(t, 0, 1)
    k = np.array([0, 0.25, 0.5, 0.75, 1])
    c = np.array([(40, 40, 220), (0, 200, 220), (40, 200, 40), (240, 220, 0), (230, 30, 20)], float)
    return np.stack([np.interp(t, k, c[:, i]) for i in range(3)], 1)


def bone_colours(weights):
    rng = np.random.default_rng(7)
    pal = rng.integers(40, 245, (weights.shape[1], 3)).astype(float)
    c = weights @ pal
    c[weights.sum(1) < 0.5] = 0          # no weight: black
    return c


def side_by_side(*imgs, gap=16):
    h = max(i.shape[0] for i in imgs)
    parts = []
    for i in imgs:
        parts += [np.pad(i, ((0, h - i.shape[0]), (0, 0), (0, 0)), constant_values=255), np.full((h, gap, 3), 255, np.uint8)]
    return np.concatenate(parts[:-1], 1)
