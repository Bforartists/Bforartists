"""Claim 9: cost floor from the saved Rain records (heldF) and the live dependency closure (p3_deps_nobb.json, p3_deps_twist.json)."""
import json, sys, collections
sys.path.insert(0, "."); import rv
d, _ = rv.load("heldF", "rain"); meta = d["meta"]; R = meta["responses"]; cost = meta["cost"]
dep_full = json.load(open(rv.OUT + "p3_deps_twist.json"))["deps"]; dep_nobb = json.load(open(rv.OUT + "p3_deps_nobb.json"))["deps"]
ms = cost.get("ms_per_eval", None) or 12.73
live = collections.defaultdict(set)
for r in R:
    if r["moved"]: live[r["ctrl"]].add(r["state"])
ch = collections.Counter((r["ctrl"], r["state"]) for r in R)
st = collections.Counter(r["state"] for r in R)
retry = sum(1 for r in R if not r["moved"])   # each non-moving record was retried once with the other sign (RIG_REPORT 6)
L = []
L.append("saved run: records %d by state %s; non-moving records (each costs a sign retry) %d; meta.cost %s" % (len(R), dict(sorted(st.items())), retry, cost))
L.append("published evaluations = records + retries = %d" % (len(R) + retry))
or0 = sum(v for (c, s), v in ch.items() if s == 0 and 0 in live[c]); or1 = sum(v for (c, s), v in ch.items() if s == 1 and 1 in live[c]); sw = sum(v for (c, s), v in ch.items() if s >= 2)
L.append("oracle floor (nudge only channels of controls that move a deform bone in that state, no retry): state0 %d + state1 %d + per-switch states %d = %d evaluations = %.0f s at %.1f ms" % (or0, or1, sw, or0 + or1 + sw, (or0 + or1 + sw) * ms / 1000, ms))
L.append("dependency closure, all edges incl. bbone handles: %d of %d candidates, state-0 channels %d of %d" % (dep_full["n_candidates_in_closure"], dep_full["n_candidates"], dep_full["channels_state0_closure"], dep_full["channels_state0_all"]))
L.append("dependency closure, parents+constraints+non-bbone drivers: %d candidates, state-0 channels %d; live controls outside it: %s" % (dep_nobb["n_candidates_in_closure"], dep_nobb["channels_state0_closure"], dep_nobb["live_not_in_closure"]))
e = dep_nobb["channels_state0_closure"]
L.append("estimate with dependency pruning (no-bbone closure), no retry: state0 %d + state1 at most %d + per-switch %d = %d evaluations = %.0f s (+ about 26 s fixed overhead)" % (e, e, sw, 2 * e + sw, (2 * e + sw) * ms / 1000))
L.append("investigator's run (no retry + state-1 restricted): 22465 evaluations, 337 s; its state 0 pass alone is 13001")
open(rv.OUT + "c9_cost.txt", "w").write("\n".join(L)); print("\n".join(L))
