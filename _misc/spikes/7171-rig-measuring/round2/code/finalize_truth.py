"""plain python: merge posing-check results into a draft truth table; fails loudly if a claim and its check disagree.
usage: python finalize_truth.py <draft.json> <verify.json> <out.json>"""
import json, sys
T = json.load(open(sys.argv[1])); V = json.load(open(sys.argv[2])); bad = []
for j, e in T["joints"].items():
    for kind in ("fk", "ik"):
        ent = e.get(kind)
        if not ent: continue
        ent["verified"] = {}
        for c in ([ent["primary"]] if ent.get("primary") else []) + ent.get("valid", []) + ent.get("partial", []) + ent.get("reject", []):
            r = V["%s|%s|%s" % (j, kind, c)]
            ent["verified"][c] = dict(claimed_as=r["claimed_as"], passes=r["passes"], axes_ok="".join(r["axes_ok"]), all_free_axes_ok=r["all_free_axes_ok"])
            want = r["claimed_as"] != "reject"
            if r["passes"] != want: bad.append((j, kind, c, r["claimed_as"], r["passes"]))
T["ik_limb_checks"] = {k.split("|", 1)[1]: dict(ctrl=v["ctrl"], passes=v["passes"], best_axis=v["best_axis"]) for k, v in V.items() if k.startswith("ik_limb|")}
for k, v in T["ik_limb_checks"].items():
    if not v["passes"]: bad.append(("ik_limb", k))
T["verification"] = dict(method="code/verify_truth.py: rotate the control 0.2 rad about each free local axis, switches as stated; turns >=0.8..1.25 of the angle, head within 8 % of height of the axis, deform ancestors < 0.1; IK limbs: translate end/pole 0.05 m",
                         disagreements=bad)
json.dump(T, open(sys.argv[3], "w"), indent=1)
print("claims that disagree with the posing check:", bad)
