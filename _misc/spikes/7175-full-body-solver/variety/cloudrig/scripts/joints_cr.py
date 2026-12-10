"""VAR knee / elbow bend of the end poses (evaluated rig joints in the caps files): bend angle (deg, 0 = straight), and for a knee its heading: sign of (knee offset from the hip-ankle line) . forward (character faces -Y)"""
import sys, json, numpy as np
tags = sys.argv[1:]
for tag in tags:
    kind = "rigify" if "rigify" in tag else "cloudrig"
    z = np.load("results/tasks/caps_%s_v53_%s.npz" % (kind, tag)); names = list(z["names"]); ix = {n: i for i, n in enumerate(names)}
    keys = sorted(set(k.split("|")[0] for k in z.files if "|P1" in k))
    fwd = np.array([0, -1.0, 0]); out = []
    def bend(P, a, b, c): u = P[b] - P[a]; v = P[c] - P[b]; return float(np.degrees(np.arccos(np.clip(u @ v / np.linalg.norm(u) / np.linalg.norm(v), -1, 1))))
    def head(P, h, k, a):
        d = P[a] - P[h]; d /= np.linalg.norm(d); off = (P[k] - P[h]) - ((P[k] - P[h]) @ d) * d; off[2] = 0.0
        return float(off @ fwd * 1000.0)
    print("== %s" % tag)
    for k in keys:
        if not k.endswith("_A"): continue
        P0 = z[k + "|P0"].astype(float); P1 = z[k + "|P1"].astype(float)
        row = []
        for side in "LR":
            kn = "shin_" + side; th = "thigh_" + side; ft = "foot_" + side; el = "farm_" + side; ua = "uarm_" + side; hd = "hand_" + side
            row.append("%s knee %3.0f->%3.0f deg (fwd %+4.0f->%+4.0f mm) elbow %3.0f->%3.0f" % (side, bend(P0, ix[th], ix[kn], ix[ft]), bend(P1, ix[th], ix[kn], ix[ft]), head(P0, ix[th], ix[kn], ix[ft]), head(P1, ix[th], ix[kn], ix[ft]), bend(P0, ix[ua], ix[el], ix[hd]), bend(P1, ix[ua], ix[el], ix[hd])))
        print(k, " | ".join(row))
