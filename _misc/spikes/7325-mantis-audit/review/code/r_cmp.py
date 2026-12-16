# SPDX-License-Identifier: GPL-3.0-or-later
# Review of #7325: compares the frame captures of r_graph2.py (plain Python). Largest matrix element difference per armature over all
# frames and bones, largest bone head difference in mm, largest mesh vertex difference in mm; and how much the pose really moves
# over the frames (so a 0 is not a 0 from a rig that never moved).
import json, sys, os, glob

R = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
make = json.load(open(os.path.join(R, "g2_make_bfa.json")))
ref = make["poses_on"]


def cmp(a, b):
    out = {}
    for f in a:
        for arm in a[f]:
            o = out.setdefault(arm, [0.0, 0.0, 0])
            if arm not in b.get(f, {}):
                o[2] += 1
                continue
            if arm == "__mesh__":
                for p, q in zip(a[f][arm], b[f][arm]):
                    o[1] = max(o[1], 1000 * max(abs(p[i] - q[i]) for i in range(3)))
                continue
            for bone, A in a[f][arm].items():
                B = b[f][arm].get(bone)
                if B is None:
                    o[2] += 1
                    continue
                o[0] = max(o[0], max(abs(A[r][c] - B[r][c]) for r in range(4) for c in range(4)))
                o[1] = max(o[1], 1000 * max(abs(A[r][3] - B[r][3]) for r in range(3)))
    return out


def motion(a):
    """largest head travel of any bone between frame 1 and the other frames (mm), per armature"""
    out = {}
    f0 = a["1"]
    for f in a:
        for arm in a[f]:
            if arm == "__mesh__":
                m = max(1000 * max(abs(p[i] - q[i]) for i in range(3)) for p, q in zip(f0[arm], a[f][arm]))
            else:
                m = max(1000 * max(abs(a[f][arm][bn][r][3] - f0[arm][bn][r][3]) for r in range(3)) for bn in a[f][arm])
            out[arm] = max(out.get(arm, 0.0), m)
    return out


print("motion over the frames (mm):", {k: round(v, 1) for k, v in motion(ref).items()})
rows = {}
for f in sorted(glob.glob(os.path.join(R, "g2_check_*.json"))):
    d = json.load(open(f))
    c = cmp(ref, d["poses"])
    rows[os.path.basename(f)] = c
    print(os.path.basename(f), {k: (round(v[0], 9), round(v[1], 6), "missing %d" % v[2]) for k, v in c.items()})
    i = d["inspect"]
    print("   texts", i["texts"], "autoexec_fail", i["autoexec_fail"], "| trees", i["node_groups"], "| addons with mantis", [a for a in i["addons"] if "mantis" in a], "| mantis modules", i["mantis_modules"])
    print("   handlers", {k: v for k, v in i["handlers"].items() if v})
    print("   drivers", [(x["type"], x["expr"], x["simple"], x["valid"]) for arm in i["drivers"].values() for x in arm])
    print("   expression flags", {k: (v["simple"], v["valid"]) for k, v in d["expression_flags"].items()})
json.dump(dict(motion=motion(ref), rows=rows), open(os.path.join(R, "g2_compare.json"), "w"), indent=1)
