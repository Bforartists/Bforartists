"""Own script. Makes the three maps of this run from the tester's v3 map and the review's LIKO map (both read only).
T     = the tester's v3 map, unchanged (gains 2 on spine1 / spine2).
LIKO  = the review's best map, unchanged (limb, neck, head joints named on the ORG bones as `bone`; v4.1 `check` refuses non-deform joint bones without `read`).
LIKOR = honest LIKO: every joint LIKO moved to an ORG bone keeps the tester's deform bone as `bone` and gets the ORG bone as `read`."""
import json, sys, os
V3 = sys.argv[1]; LIKO = sys.argv[2]; OUT = sys.argv[3]
t = json.load(open(V3)); l = json.load(open(LIKO))
json.dump(t, open(os.path.join(OUT, "cloudrig__biped_light__T.json"), "w"), indent=1)
json.dump(l, open(os.path.join(OUT, "cloudrig__biped_light__LIKO.json"), "w"), indent=1)
r = json.loads(json.dumps(l)); n = 0
for j, e in r["joints"].items():
    tb = t["joints"][j]
    if e["bone"] != tb["bone"]:
        assert e["end"] == tb["end"]
        e["read"] = e["bone"]; e["bone"] = tb["bone"]; n += 1
r["note"] = "HONEST LIKO: as the review's LIKO, but joints on ORG bones use `read` (v4.1) and keep the deform bone as `bone`"
json.dump(r, open(os.path.join(OUT, "cloudrig__biped_light__LIKOR.json"), "w"), indent=1)
print("joints with read:", n)
