"""Per switch (custom property read by drivers that reach a constraint influence): which controls become live / dead when it is flipped, and whether IK controls are among them.
Offline from a result JSON. usage: python switch_report.py <tag> <rig>...  -> results/switches_<tag>_<rig>.json and a short print"""
import json, sys
R = "D:/bfa_spikes_work/7171-measure/results/"; OUT = "D:/bfa_spikes_work/7171-measure/per_rig/rigify/review/results/"
tag = sys.argv[1]
for k in sys.argv[2:]:
    r = json.load(open(R + "%s_%s.json" % (tag, k))); m = r["meta"]; a = r["analysis"]
    rec = m["responses"]
    live = {}
    for x in rec:
        if x["kind"] != "rot": continue
        live.setdefault(x["state"], {})
        live[x["state"]][x["ctrl"]] = live[x["state"]].get(x["ctrl"], False) or x["moved"]
    ik0 = {i["ctrl"] for i in a["ik_candidates"] if i["kind"] == "ik_end" and i["state"] == 0}
    ik_any = {i["ctrl"] for i in a["ik_candidates"] if i["kind"] == "ik_end"}
    out = []
    for sw in m["switches"]:
        if sw["kind"] != "prop" or sw.get("state_id") is None: 
            out.append(dict(owner=sw.get("owner"), name=sw.get("name"), kind=sw["kind"], note="not measured per state (" + ("transform-channel switch: detected only" if sw["kind"] != "prop" else "flip changes no constraint influence") + ")", src=sw["src"])); continue
        st = sw["state_id"]; l0 = live.get(0, {}); lk = live.get(st, {})
        newly_live = sorted(c for c in lk if lk[c] and not l0.get(c, False)); newly_dead = sorted(c for c in lk if (not lk[c]) and l0.get(c, False))
        ik_dead = [c for c in newly_dead if c in ik_any]; ik_live = [c for c in newly_live if c in ik_any]
        fk_like = len(newly_live) + len(newly_dead) > 0
        cls = "IK/FK-like (IK controls swap with other controls)" if (ik_dead or ik_live) else ("swaps live controls, no IK control involved" if (newly_live and newly_dead) else ("changes which controls are live" if fk_like else "no change in which controls are live"))
        out.append(dict(owner=sw["owner"][1] if sw["owner_kind"] == "bone" else "(object)", prop=sw["name"], default=sw["value"], alt=sw["alt"], n_driven_constraints=len(sw["influences"]),
                        newly_live=newly_live[:8], n_newly_live=len(newly_live), newly_dead=newly_dead[:8], n_newly_dead=len(newly_dead), ik_controls_dead_when_flipped=ik_dead, ik_controls_live_when_flipped=ik_live, classification=cls,
                        default_state_has_live_ik_controls=bool(ik_dead) or bool(set(ik0) & set(c for c in l0 if l0[c]))))
    json.dump(out, open(OUT + "switches_%s_%s.json" % (tag, k), "w"), indent=1, default=str)
    ikfk = [o for o in out if o.get("classification", "").startswith("IK/FK")]
    print("==", k, "switches", len(out), "IK/FK-like", len(ikfk), [(o["owner"], o["prop"], o["default"], "->", o["alt"], "(IK dead when flipped)" if o["ik_controls_dead_when_flipped"] else "(IK live when flipped)") for o in ikfk][:8])
