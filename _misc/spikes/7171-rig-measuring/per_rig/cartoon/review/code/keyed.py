"""Reviewer: is 'keyed in an existing action' a signal for the animator's control? Uses results/probe_<rig>.json (live) + the dumped qualifying lists.
Output results/keyed.txt"""
import json, rk
lines = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s); lines.append(s)
def keyed_set(k, moving_only=False):
    d = json.load(open(rk.OUT + "probe_%s.json" % k)); S = set()
    for a in d["actions"]:
        for n, v in a["keyed"].items():
            if v["moving"] or not moving_only: S.add(n)
    return S, d
for k in rk.RIGS:
    S, d = keyed_set(k); f = rk.load(k)
    if not S: P("%-8s no keyed pose bones in any loaded action%s" % (k, " (data-block load: actions not loaded, NOT CHECKED)" if "libraries.load" in d["open"].get("opened_via", "") else "")); continue
    tc = [m["truth"] for m in f["jm"].values() if m["truth"] and not m["virtual"]]
    tk = [c for c in tc if c in S]
    # among scored lists: keyed non-truth candidates that would compete
    comp = set()
    for j, m in f["jm"].items():
        if m["bone"] and not m["virtual"]:
            for s in f["allq"].get(m["bone"]) or []:
                if s["ctrl"] in S and s["ctrl"] != m["truth"]: comp.add(s["ctrl"])
    P("%-8s keyed bones %d; truth controls keyed %d of %d (%s); NOT keyed: %s; keyed non-truth competitors in scored lists: %s" % (k, len(S), len(tk), len(tc), ",".join(sorted(set(tk))), ",".join(sorted(set(tc) - S)), sorted(comp)))
P("")
KEY = lambda S: dict(extra=lambda f, b, s: dict(keyed=0 if s["ctrl"] in S else 1))
for k in ("sky", "cartoon", "rain"):
    S, _ = keyed_set(k)
    for nm, o in (("V0", rk.V0), ("RC", rk.RC), ("RD", rk.RD)):
        a0, r0 = rk.score(k, o)
        a1, r1 = rk.score(k, "keyed," + o, scen=KEY(S))
        ch = [(j, t, x, y) for (j, t, x, _), (_, _, y, _) in zip(r0, r1) if x != y]
        P("%-8s %s: A %d -> keyed-first %d ; changed picks: %s" % (k, nm, a0, a1, "; ".join("%s truth %s: %s -> %s" % c for c in ch)))
# cartoon, alternative target: the animator's control in the file as shipped (IK on): hand -> hand_ik, foot -> foot_ik
P("\ncartoon, alternative truth = the IK controls the file's actions key (hand_L/R -> hand_ik.*, foot_L/R -> foot_ik.*; uarm/farm/thigh/shin have no rotational animator control in IK):")
S, _ = keyed_set("cartoon"); f = rk.load("cartoon")
alt = {"hand_L": "hand_ik.L", "hand_R": "hand_ik.R", "foot_L": "foot_ik.L", "foot_R": "foot_ik.R"}
for nm, o, sc in (("RC", rk.RC, None), ("keyed+RC", "keyed," + rk.RC, KEY(S)), ("RD", rk.RD, None), ("keyed+RD", "keyed," + rk.RD, KEY(S))):
    out = []
    for j, ik in alt.items():
        L = rk.rank(f, f["jm"][j]["bone"], o, scen=sc); names = [s["ctrl"] for s in L]
        out.append("%s: pick %s, %s rank %s (state %s)" % (j, names[0] if names else None, ik, names.index(ik) if ik in names else "not qualifying", [s["state"] for s in L if s["ctrl"] == ik][:1]))
    P("  %-9s %s" % (nm, " | ".join(out)))
open(rk.OUT + "keyed.txt", "w").write("\n".join(lines) + "\n")
