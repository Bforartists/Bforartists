"""RV65 (finding 4): colour distances of the v6.5 marks, own code (not the builder's). python colour_rv65.py <out.json>
CIEDE2000 (checked on Sharma et al. 2005 pairs), D65 sRGB -> Lab. Colour-vision deficiency: Machado, Oliveira, Fernandes 2009 matrices, severity 1.0, applied in linear RGB.
Also: the colour a mark really shows in a 3D view when the shader writes sRGB values to the sRGB overlay buffer without blender_srgb_to_framebuffer_space (finding 1)."""
import json, math, sys
import numpy as np

def lin(c): c = np.asarray(c, float); return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def enc(c): c = np.clip(np.asarray(c, float), 0, 1); return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
M = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]]); WH = np.array([0.95047, 1.0, 1.08883])
def lab(srgb):
    x = M @ lin(srgb) / WH; f = np.where(x > (6 / 29) ** 3, np.cbrt(x), x / (3 * (6 / 29) ** 2) + 4 / 29)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])
def de2000(l1, l2):
    L1, a1, b1 = l1; L2, a2, b2 = l2; C1 = math.hypot(a1, b1); C2 = math.hypot(a2, b2); Cb = (C1 + C2) / 2
    G = 0.5 * (1 - math.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7))); a1p = (1 + G) * a1; a2p = (1 + G) * a2
    C1p = math.hypot(a1p, b1); C2p = math.hypot(a2p, b2)
    h1 = math.degrees(math.atan2(b1, a1p)) % 360 if C1p else 0.0; h2 = math.degrees(math.atan2(b2, a2p)) % 360 if C2p else 0.0
    dL = L2 - L1; dC = C2p - C1p
    if C1p * C2p == 0: dh = 0.0
    elif abs(h2 - h1) <= 180: dh = h2 - h1
    elif h2 - h1 > 180: dh = h2 - h1 - 360
    else: dh = h2 - h1 + 360
    dH = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dh / 2)); Lb = (L1 + L2) / 2; Cbp = (C1p + C2p) / 2
    if C1p * C2p == 0: hb = h1 + h2
    elif abs(h1 - h2) <= 180: hb = (h1 + h2) / 2
    elif h1 + h2 < 360: hb = (h1 + h2 + 360) / 2
    else: hb = (h1 + h2 - 360) / 2
    T = 1 - 0.17 * math.cos(math.radians(hb - 30)) + 0.24 * math.cos(math.radians(2 * hb)) + 0.32 * math.cos(math.radians(3 * hb + 6)) - 0.20 * math.cos(math.radians(4 * hb - 63))
    dth = 30 * math.exp(-((hb - 275) / 25) ** 2); RC = 2 * math.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7))
    SL = 1 + 0.015 * (Lb - 50) ** 2 / math.sqrt(20 + (Lb - 50) ** 2); SC = 1 + 0.045 * Cbp; SH = 1 + 0.015 * Cbp * T; RT = -math.sin(math.radians(2 * dth)) * RC
    return math.sqrt((dL / SL) ** 2 + (dC / SC) ** 2 + (dH / SH) ** 2 + RT * (dC / SC) * (dH / SH))
SHARMA = [((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485), 2.0425), ((50.0, 3.1571, -77.2803), (50.0, 0.0, -82.7485), 2.8615), ((50.0, 2.8361, -74.0200), (50.0, 0.0, -82.7485), 3.4412), ((50.0, -1.3802, -84.2814), (50.0, 0.0, -82.7485), 1.0), ((50.0, 0.0, 0.0), (50.0, -1.0, 2.0), 2.3669), ((2.0776, 0.0795, -1.1350), (0.9033, -0.0636, -0.5514), 0.9082), ((63.0109, -31.0961, -5.8663), (62.8187, -29.7946, -4.0864), 1.2630)]
CVD = dict(deuteranopia=np.array([[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]]),
           protanopia=np.array([[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]]),
           tritanopia=np.array([[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]]))
def sim(srgb, kind): return srgb if kind == "normal" else enc(CVD[kind] @ lin(srgb))
def wrong_srgb(c): return enc(c).tolist()   # finding 1: the shader's sRGB value is taken as linear and encoded again by the sRGB target
COL = {"pin live": (1.0, 0.55, 0.0), "pin recorded": (0.76, 0.23, 0.10), "lock live": (0.16, 0.38, 0.95), "lock recorded": (0.38, 0.20, 0.80),
       "hover = theme selected f15800": (0.945, 0.345, 0.0), "drag = theme active ffaa40": (1.0, 0.667, 0.251), "joint dot white": (0.95, 0.95, 0.95),
       "bone_pose 50c8ff": (0.314, 0.784, 1.0), "v6.4 pin rec red": (0.90, 0.10, 0.12), "v6.4 lock blue ring": (0.16, 0.45, 1.0)}
PAIRS = [("pin live", "pin recorded"), ("lock live", "lock recorded"), ("pin live", "lock live"), ("pin recorded", "lock recorded"), ("pin recorded", "lock live"), ("pin live", "lock recorded"),
         ("pin live", "hover = theme selected f15800"), ("pin live", "drag = theme active ffaa40"), ("pin recorded", "hover = theme selected f15800"), ("hover = theme selected f15800", "drag = theme active ffaa40"),
         ("lock live", "bone_pose 50c8ff"), ("lock recorded", "bone_pose 50c8ff")]
res = dict(sharma=[(round(de2000(a, b), 4), r) for a, b, r in SHARMA]); res["sharma_ok"] = all(abs(round(de2000(a, b), 4) - r) < 1e-3 for a, b, r in SHARMA)
res["hex"] = {k: "#%02x%02x%02x" % tuple(int(round(255 * x)) for x in v) for k, v in COL.items()}
res["hue_deg"] = {k: round(math.degrees(math.atan2(lab(v)[2], lab(v)[1])) % 360, 1) for k, v in COL.items()}
res["de2000"] = {}
for kind in ("normal", "deuteranopia", "protanopia", "tritanopia"):
    res["de2000"][kind] = {"%s | %s" % p: round(de2000(lab(sim(COL[p[0]], kind)), lab(sim(COL[p[1]], kind))), 1) for p in PAIRS}
res["shown_by_v65_sdf_in_a_3d_view"] = {k: "#%02x%02x%02x" % tuple(int(round(255 * x)) for x in wrong_srgb(v)) for k, v in COL.items() if k in ("pin live", "pin recorded", "lock live", "lock recorded", "hover = theme selected f15800", "drag = theme active ffaa40")}
res["de2000_designed_vs_shown_by_v65"] = {k: round(de2000(lab(COL[k]), lab(wrong_srgb(COL[k]))), 1) for k in res["shown_by_v65_sdf_in_a_3d_view"]}
res["de2000_shown_pairs_v65"] = {"%s | %s" % p: round(de2000(lab(wrong_srgb(COL[p[0]])), lab(wrong_srgb(COL[p[1]]))), 1) for p in PAIRS[:6]}
json.dump(res, open(sys.argv[1], "w"), indent=1); print(json.dumps(res, indent=1))
