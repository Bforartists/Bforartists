"""Summary tables from out/cmp_*.json. usage: python rv_summary.py <form> <approach,...>  -> prints and writes out/summary_<form>.json"""
import sys, os, json
import numpy as np
RW = (__import__("os").environ.get("PUPPET_WORK", ".") + "/pins/review/")
form = sys.argv[1]; names = sys.argv[2].split(",")
PART_OF_NAMED = {"handR": "handR", "handL": "handL", "hips": "hips", "head": "head", "footL": "footL", "footR": "footR", "chest": "chest"}
DRAG_PART = {"RightHand.tip": "handR", "LeftHand.tip": "handL", "Hips": "hips", "Spine2": "chest", "RightFoot": "footR", "LeftFoot": "footL", "HeadTop_End.tip": "head", "LeftArm": None}
BODY = ("head", "chest", "hips", "handL", "handR", "footL", "footR")


def others(r):
    ex = set(r["parts"]); dp = DRAG_PART.get(r["drag"])
    if dp: ex.add(dp)
    if "shR" in ex or "shL" in ex: pass
    return [k for k in BODY if k not in ex]


out = {}
scen_order = ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"] + ["N%d" % i for i in range(1, 11)]
for nm in names:
    d = json.load(open(RW + "out/cmp_%s_%s.json" % (form, nm)))
    by = {}
    for r in d["records"]: by.setdefault(r["scen"], []).append(r)
    out[nm] = {}
    for s in scen_order:
        rs = by.get(s, [])
        if not rs: continue
        miss = np.array([r["miss_mm"] for r in rs]); pin = np.array([r["pin_max_mm"] for r in rs])
        rest = np.array([max([r["move"][k] for k in others(r)] or [0]) for r in rs])
        ratio = np.array([max([r["move"][k] for k in others(r)] or [0]) / max(r["drag_travel_mm"], 1.0) for r in rs])
        out[nm][s] = dict(n=len(rs), miss_max=float(miss.max()), miss_med=float(np.median(miss)), n_over10=int((miss > 10).sum()), pin_max=float(pin.max()),
                          head=float(max(r["move"]["head"] for r in rs)), chest=float(max(r["move"]["chest"] for r in rs)), hips=float(max(r["move"]["hips"] for r in rs)),
                          handL=float(max(r["move"]["handL"] for r in rs)), feet=float(max(max(r["move"]["footL"], r["move"]["footR"]) for r in rs if "footL" not in r["parts"] or True)),
                          rest_max=float(rest.max()), rest_med=float(np.median(rest)), ratio_max=float(ratio.max()), ratio_med=float(np.median(ratio)),
                          head_turn=float(max(r["head_turn_deg"] for r in rs)), ms=float(np.mean([r["ms"] for r in rs])), ms_max=float(max(r["ms_max"] for r in rs)),
                          per=[dict(label=r["label"], miss=round(r["miss_mm"], 1), rest=round(max([r["move"][k] for k in others(r)] or [0]), 0),
                                    move={k: round(v) for k, v in r["move"].items()}, at_limit=r["at_limit"], stages=r.get("stages")) for r in rs])
json.dump(out, open(RW + "out/summary_%s.json" % form, "w"), indent=1)
for s in scen_order:
    print("\n== %s (%s)" % (s, form))
    print("%-6s %9s %8s %4s %6s %6s %6s %6s %6s %6s %7s %6s %6s %5s" % ("appr", "miss max", "med", ">10", "pin", "head", "chest", "hips", "handL", "feet", "rest", "ratio", "hturn", "ms"))
    for nm in names:
        if s not in out[nm]: continue
        o = out[nm][s]
        print("%-6s %9.1f %8.1f %4d %6.2f %6.0f %6.0f %6.0f %6.0f %6.0f %7.0f %6.2f %6.1f %5.1f" % (nm, o["miss_max"], o["miss_med"], o["n_over10"], o["pin_max"], o["head"], o["chest"], o["hips"], o["handL"], o["feet"], o["rest_max"], o["ratio_max"], o["head_turn"], o["ms"]))
