"""Claim 1: rank of the truth body control in the uncapped body ranking (same rule as measure_v2.analyse, cap removed)."""
import sys, numpy as np; sys.path.insert(0, "."); import rv
d, arr = rv.load("heldF", "rain"); meta = d["meta"]; nd = len(meta["deform"]); R_ = meta["responses"]
ab = {b["name"]: b for b in meta["all_bones"]}; ci = {c["name"]: c for c in meta["controls"]}
def depth(n):
    k = 0; p = ab[n]["parent"]
    while p: k += 1; p = ab[p]["parent"]
    return k
body = {}
for i, r in enumerate(R_):
    if r["kind"] != "loc": continue
    ang = np.linalg.norm(arr["rot"][i], axis=1); disp = np.linalg.norm(arr["dpos"][i], axis=1)
    if not ((ang > meta["eps_r"]) | (disp > meta["eps_t"])).any(): continue
    ratio = disp / (r["step"] * meta["rig_scale"]); rigid = (np.abs(ratio - 1) < 0.2) & (ang < max(meta["eps_r"] * 5, 0.02))
    e = body.setdefault(r["ctrl"], dict(u=np.zeros(nd, bool), n=[])); e["u"] |= rigid; e["n"].append(r.get("n_all_moved", 0))
L = [dict(c=c, f=float(e["u"].mean()), n=int(np.median(e["n"])), d=depth(c)) for c, e in body.items()]
mx = max(x["f"] for x in L); big = sorted([x for x in L if x["f"] >= 0.9 * mx and x["f"] > 0], key=lambda x: (x["n"], x["d"], 0 if ci.get(x["c"], {}).get("custom_shape") else 1))
rest = sorted([x for x in L if x not in big], key=lambda x: -x["f"]); full = big + rest
out = ["uncapped body ranking length %d; top 12:" % len(full)] + ["  %2d %-22s cover %.3f nall %d" % (i + 1, x["c"], x["f"], x["n"]) for i, x in enumerate(full[:12])]
for t in ("MSTR-Pelvis", "MSTR-Pelvis_Parent"): out.append("rank of %s: %s" % (t, next(i + 1 for i, x in enumerate(full) if x["c"] == t)))
open(rv.OUT + "c1_bodyrank.txt", "w").write("\n".join(out)); print("\n".join(out))
