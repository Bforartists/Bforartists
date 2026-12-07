"""Reviewer: how robust are the rules to the session state the 'presented' test reads? Simulated from live collection membership (results/probe_<rig>.json).
Scenarios:
  shipped              : as measured (visible_collections, hide from the file)
  all_visible          : user shows every bone collection (bone hide flags kept)
  all_visible_unhidden : ... and unhides every bone
  truth_colls_hidden   : user hides every collection that holds a truth control (e.g. the FK layer or the animator's main layer)
  shapes_everywhere    : the rig ships custom shapes on every bone (mechanism bones included)
  no_shapes            : the rig ships no custom shapes (e.g. a plain or imported skeleton)
Output results/scenarios.txt"""
import json, rk
RULES = dict(V0=rk.V0, V2=rk.V2, RC=rk.RC, RD=rk.RD, RDp="ik,carry,pivot,present,mixed,shape,dof,nmoved,nall,depth,state,pivotv,ratio")
lines = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s); lines.append(s)
def scen(k, name):
    d = json.load(open(rk.OUT + "probe_%s.json" % k)); f = rk.load(k)
    vis = {c["name"]: c["is_visible_effectively"] for c in d["collections"]}
    tcs = {m["truth"] for m in f["jm"].values() if m["truth"]}
    hidden_by_truth = set()
    for t in tcs:
        if t in d["bones"]: hidden_by_truth |= set(d["bones"][t]["colls"])
    def ov(ctrl, ci):
        ci = dict(ci); b = d["bones"].get(ctrl, {}); colls = b.get("colls", [])
        if name == "all_visible": ci["visible_collections"] = True
        elif name == "all_visible_unhidden": ci["visible_collections"] = True; ci["hide"] = False
        elif name == "truth_colls_hidden":
            ci["visible_collections"] = any(vis[c] and c not in hidden_by_truth for c in colls) if colls else True
        elif name == "shapes_everywhere": ci["custom_shape"] = True
        elif name == "no_shapes": ci["custom_shape"] = False
        return ci
    return None if name == "shipped" else dict(ci_override=ov)
SC = ["shipped", "all_visible", "all_visible_unhidden", "truth_colls_hidden", "shapes_everywhere", "no_shapes"]
for rn, o in RULES.items():
    P("\nrule %s = %s" % (rn, o))
    P("  %-22s" % "scenario", " ".join("%7s" % k[:7] for k in rk.RIGS), "  all9")
    for sn in SC:
        sc = [rk.score(k, o, scen=scen(k, sn))[0] for k in rk.RIGS]
        P("  %-22s" % sn, " ".join("%7d" % x for x in sc), "  %d" % sum(sc))
open(rk.OUT + "scenarios.txt", "w").write("\n".join(lines) + "\n")
