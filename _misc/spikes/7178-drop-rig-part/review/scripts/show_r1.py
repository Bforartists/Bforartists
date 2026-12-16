"""Prints the R1 table (plain Python, no Bforartists). args: <r1 json>"""
import json, sys
d = json.load(open(sys.argv[1]))
print("frames", json.dumps(d["frames"]))
print("proportion diff mm", d.get("proportion_diff_mm"))
print("rays", d["rays"]["n"], "even", d["rays"]["even"], "hist", d["rays"]["hit_count_hist"], "alternating", d["rays"]["alternating_in_out"])
print("inside", d["inside_asset_template"], "objects", d["chosen_body_objects"], "timing", d["timing_ms"])
f = lambda x: "-" if x is None else "%.1f" % x
for k, r in d["table"].items():
    fl = r["floor"]
    print("%-38s floor %s/%s/%s  exact %s/%s/%s  jit med %s/%s/%s  max %s/%s/%s  states %s  thick_sh %s" % (
        k, *(f(fl[j]["total"]) if fl[j] else "miss" for j in ("shoulder", "elbow", "wrist")),
        *(f(r["exact"]["err"].get(j)) for j in ("shoulder", "elbow", "wrist")),
        *(f(r["jitter"][j]["median"]) for j in ("shoulder", "elbow", "wrist")),
        *(f(r["jitter"][j]["max"]) for j in ("shoulder", "elbow", "wrist")), r["states"],
        f(fl["shoulder"]["thickness_mm"]) if fl["shoulder"] else "-"))
for k, r in d["right_arm_exact"].items():
    print("RIGHT %-28s %s %s %s" % (k, r["state"], r["side"], {j: round(v, 1) for j, v in r["err"].items()}))
