"""elbow swivel over the shown frames of a captured drag: angle of the elbow around the shoulder-wrist axis (0 = elbow straight down, +90 = elbow out to the side, 180 = up, -90 = in), bend, vs exact. python elbow_swivel.py caps.npz key [every]"""
import sys, numpy as np
z = np.load(sys.argv[1]); key = sys.argv[2]; ev = int(sys.argv[3]) if len(sys.argv) > 3 else 1
names = list(z["names"]); Ps = z[key + "|Psol"]; vx = z[key + "|vx"]
up = np.array([0, 0, 1.0]); fwd = np.array([0, -1.0, 0]); right = np.cross(fwd, up)  # character right = fwd x up
side = "R" if "_R" in key or True else "L"
a, m, e = names.index("uarm_R"), names.index("farm_R"), names.index("hand_R")
def sw(P):
    d = P[e] - P[a]; d /= np.linalg.norm(d); q = P[m] - P[a]; q -= (q @ d) * d
    dn = -up - (-up @ d) * d; dn /= np.linalg.norm(dn); o = np.cross(d, dn)
    # out = the side away from the body for the right arm (character right)
    s = 1.0 if o @ right > 0 else -1.0
    u1 = np.array([q @ dn, s * (q @ o)]); ang = np.degrees(np.arctan2(u1[1], u1[0]))
    b = np.degrees(np.arccos(np.clip((P[m] - P[a]) @ (P[e] - P[m]) / np.linalg.norm(P[m] - P[a]) / np.linalg.norm(P[e] - P[m]), -1, 1)))
    return ang, b, np.linalg.norm(q) * 1000
rows = [sw(P) for P in Ps]
for f in range(0, len(Ps), ev):
    print("f%3d swivel %7.1f deg  bend %5.1f deg  elbow off-line %5.1f mm  vs_exact %6.1f  shoulder %s" % (f, rows[f][0], rows[f][1], rows[f][2], vx[f], (Ps[f][a] * 1000).round(0)))
