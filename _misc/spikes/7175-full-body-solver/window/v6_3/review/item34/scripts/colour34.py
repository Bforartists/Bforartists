"""REVIEW v6.3 item 4: CIEDE2000 / CIE76 of the marker colours, drag line, hover and the default theme colours. pure python. usage: python colour34.py [out.json]"""
import math, json, sys, itertools
def lin(c): return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
def lab(rgb):
    r, g, b = (lin(c) for c in rgb[:3])
    X = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b; Y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b; Z = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b
    f = lambda t: t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116
    fx, fy, fz = f(X / 0.95047), f(Y), f(Z / 1.08883); return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))
def de76(a, b): return math.dist(lab(a), lab(b))
def de00(c1, c2):
    L1, a1, b1 = lab(c1); L2, a2, b2 = lab(c2); C1 = math.hypot(a1, b1); C2 = math.hypot(a2, b2); Cm = (C1 + C2) / 2
    G = 0.5 * (1 - math.sqrt(Cm ** 7 / (Cm ** 7 + 25 ** 7))); a1p, a2p = (1 + G) * a1, (1 + G) * a2; C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h = lambda b, a: (math.degrees(math.atan2(b, a)) + 360) % 360 if (a or b) else 0.0
    h1p, h2p = h(b1, a1p), h(b2, a2p); dLp = L2 - L1; dCp = C2p - C1p
    if C1p * C2p == 0: dhp = 0
    else:
        dhp = h2p - h1p
        if dhp > 180: dhp -= 360
        elif dhp < -180: dhp += 360
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp / 2)); Lbp = (L1 + L2) / 2; Cbp = (C1p + C2p) / 2
    if C1p * C2p == 0: hbp = h1p + h2p
    elif abs(h1p - h2p) <= 180: hbp = (h1p + h2p) / 2
    else: hbp = (h1p + h2p + 360) / 2 if h1p + h2p < 360 else (h1p + h2p - 360) / 2
    T = 1 - 0.17 * math.cos(math.radians(hbp - 30)) + 0.24 * math.cos(math.radians(2 * hbp)) + 0.32 * math.cos(math.radians(3 * hbp + 6)) - 0.20 * math.cos(math.radians(4 * hbp - 63))
    dth = 30 * math.exp(-(((hbp - 275) / 25) ** 2)); Rc = 2 * math.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7)); Sl = 1 + 0.015 * (Lbp - 50) ** 2 / math.sqrt(20 + (Lbp - 50) ** 2); Sc = 1 + 0.045 * Cbp; Sh = 1 + 0.015 * Cbp * T; Rt = -math.sin(math.radians(2 * dth)) * Rc
    return math.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))
def hexc(h): h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
def over(fg, a, bg): return tuple(fg[i] * a + bg[i] * (1 - a) for i in range(3))
BG = hexc("666666"); BG2 = hexc("404040")
THEME = {"theme object_selected f15800": hexc("f15800"), "theme object_active ffaa40": hexc("ffaa40"), "theme bone_pose 50c8ff (a 0.31 over bg)": over(hexc("50c8ff"), 0x50 / 255, BG), "theme bone_pose_active 8cffff (a 0.31)": over(hexc("8cffff"), 0x50 / 255, BG),
         "theme bone_solid c8c8c8": hexc("c8c8c8"), "view bg 666666": BG, "view bg gradient 404040": BG2, "white outline": (1, 1, 1)}
def table(M, extra, pairs=None):
    """M: marker colours (name -> rgb); extra: other colours. returns the rows"""
    allc = dict(M); allc.update(extra); rows = []
    for (n1, c1), (n2, c2) in itertools.combinations(allc.items(), 2): rows.append((round(de00(c1, c2), 1), round(de76(c1, c2), 1), n1, n2))
    return sorted(rows)
if __name__ == "__main__":
    import importlib.util
    spec = importlib.util.spec_from_file_location("cand", sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    rows = table(m.MARKS, dict(m.OTHERS, **THEME)); out = dict(rows=rows)
    pairs = [(a, b) for a, b in m.LIVE_REC]; out["live_vs_recorded"] = [(a, b, round(de00(m.MARKS[a], m.MARKS[b]), 1), round(de76(m.MARKS[a], m.MARKS[b]), 1)) for a, b in pairs]
    mm = [r for r in rows if r[2] in m.MARKS and r[3] in m.MARKS]; out["marker_vs_marker_min"] = mm[:6]; out["all_closest"] = rows[:12]
    json.dump(out, open(sys.argv[2], "w"), indent=1)
    print("live/recorded pairs (dE00, dE76):"); [print("  %-40s %-40s %5.1f %5.1f" % x) for x in out["live_vs_recorded"]]
    print("closest marker/marker:"); [print("  %5.1f %5.1f  %s | %s" % r) for r in mm[:6]]
    print("closest of all:"); [print("  %5.1f %5.1f  %s | %s" % r) for r in rows[:12]]
