"""Claim 2 + 4: rescore Rain with the truth corrected to CloudRig's own convention (the _Parent twin is the control on the default FK / IK layer,
the one the FK-hinge snap and the IK-parent switch operate on), at the frozen, published, +gate and +gate+lever rules.
Lever is re-implemented here from the description in RIG_REPORT 4.3 (not imported)."""
import sys, json, numpy as np
sys.path.insert(0, "."); import rv
GATE = "shape,ik,carry,pivot,dof,mixed,nmoved,gate,nall,depth,state,pivotv,ratio"
def lever_pool(T, bone, fr=(0.15, 0.85), tol=0.12):
    meta = T["meta"]; d, arr = rv.load(*T["_key"]); names = [x["name"] for x in meta["deform"]]; b = names.index(bone)
    D = meta["deform"][b]; h = np.array(D["head"]); ax = np.array(D["tail"]) - h; L = np.linalg.norm(ax); ax = ax / L
    ci = {c["name"]: c for c in meta["controls"]}; out = {}
    for i, r in enumerate(meta["responses"]):
        if r["kind"] != "rot" or r["ctrl"] not in ci: continue
        ratio = float(np.linalg.norm(arr["rot"][i][b]) / r["step"])
        if ratio < 0.15: continue
        p = np.array(ci[r["ctrl"]]["head"]); along = float(np.dot(p - h, ax)); frac = 1 - along / L; off = np.linalg.norm((p - h) - along * ax) / L
        if not (fr[0] < frac < fr[1]) or off > 0.25 or abs(ratio - frac) >= tol: continue
        c = ci[r["ctrl"]]; k = (r["ctrl"], r["state"]); e = dict(ctrl=r["ctrl"], state=r["state"], err=abs(ratio - frac), nall=r.get("n_all_moved", 0),
                                                                 vis=0 if (c["visible_collections"] and not c["hide"]) else 1, shape=0 if c["custom_shape"] else 1)
        if k not in out or e["err"] < out[k]["err"]: out[k] = e
    return list(out.values())
def ranker(order, use_lever, lever_key=("state", "vis", "shape", "nall")):
    ks = order.split(",")
    def f(T, bone, L):
        best = min(L, key=lambda x: tuple(x[k] for k in ks))
        if use_lever and (best["mixed"] or best["pivot"]):
            pool = lever_pool(T, bone)
            if pool: return min(pool, key=lambda e: tuple(e[k] for k in lever_key))["ctrl"]
        return best["ctrl"]
    return f
for t, k in rv.RIGS: rv.table(t, k)["_key"] = (t, k)
OV_TWIN = {"uarm_L": "FK-Upperarm_Parent.L", "uarm_R": "FK-Upperarm_Parent.R", "thigh_L": "FK-Thigh_Parent.L", "thigh_R": "FK-Thigh_Parent.R", "hips": "MSTR-Pelvis_Parent"}
OV_TWIN_HIPS = dict(OV_TWIN, hips="MSTR-Hips")
lines = []
rules = [("V0 frozen", ranker(rv.ORD_V0, False)), ("V2 published", ranker(rv.ORD_V2, False)), ("V2 + gate", ranker(GATE, False)), ("V2 + gate + lever", ranker(GATE, True)),
         ("V2 + gate + lever, lever key without vis", ranker(GATE, True, ("state", "shape", "nall")))]
if __name__ != "__main__": rules = []
for nm, rk in rules:
    r = [rv.score(t, k, rk)[0] for t, k in rv.RIGS]
    a1, rows1 = rv.score("heldF", "rain", rk, OV_TWIN); a2, rows2 = rv.score("heldF", "rain", rk, OV_TWIN_HIPS)
    lines.append("%-42s all rigs %s = %d | Rain truth as published %d | Rain twins-corrected (hips=MSTR-Pelvis_Parent) %d | twins + hips=MSTR-Hips %d" % (nm, r, sum(r), r[-1], a1, a2))
    lines.append("      misses with twin truth: " + "; ".join("%s truth %s pick %s inQ=%s" % (x["joint"], x["truth"], x["pick"], x["inq"]) for x in rows1 if not x["ok"]))
# where the twins sit in the candidate lists
if __name__ == "__main__":
    T = rv.table("heldF", "rain"); ks = GATE.split(",")
    for b, tw in (("DEF-Pelvis", "MSTR-Pelvis_Parent"), ("DEF-Upperarm1.L", "FK-Upperarm_Parent.L"), ("DEF-Thigh1.L", "FK-Thigh_Parent.L")):
        L = sorted(T["fk"][b], key=lambda x: tuple(x[k] for k in ks))
        lines.append("\n%s candidates in gate order (ctrl state shape ik carry pivot dof mixed nmoved gate nall depth):" % b)
        for x in L[:8]: lines.append("   %-24s s%d %s" % (x["ctrl"], x["state"], [x[k] for k in ks[:-3]]))
    open(rv.OUT + "c2_rescore.txt", "w").write("\n".join(lines)); print("\n".join(lines))
