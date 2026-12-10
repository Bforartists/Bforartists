import json, sys, numpy as np
for f in sys.argv[1:]:
    d = json.load(open(f)); print(f)
    ex = d["extra"]; 
    pm = [e for e in ex if e["test"] == "press no move"]; es = [e for e in ex if e["test"] == "esc"]; ud = [e for e in ex if e["test"].startswith("release")]
    print(" press no move max mm", max(e["mm"] for e in pm), "n", len(pm), "| esc max mm", max(e["mm"] for e in es), "n", len(es), "| tool undo pushes max", max(e["n"] for e in ud), [e for e in ex if e["test"]=="bl_options"])
    # dead zone: exit samples = first sample after an 'in'/'in2'/'cross' sample with r<dead whose r>=dead
    worst = []
    for r in d["rows"]:
        if "seq" not in r: print("  err", r); continue
        dead = r["dead_px"]; sq = r["seq"]; steps = [s["step_mm"] for s in sq]
        exits = []; inside_prev = False
        for i, s in enumerate(sq):
            ins = s["r_px"] < dead
            if inside_prev and not ins: exits.append(i)
            inside_prev = ins
        regular = [sq[i]["step_mm"] for i in range(len(sq)) if i not in exits and sq[i]["r_px"] >= dead and (i == 0 or sq[i-1]["r_px"] >= dead)]
        ex_steps = [sq[i]["step_mm"] for i in exits]
        # bone angle change (cwo) across exit
        dcw = [abs(sq[i]["cwo"] - sq[i-1]["cwo"]) for i in exits]
        # bone angle held inside dead zone
        worst.append((r["cam"], r["bone"], r["how"], dead, len(exits), max(ex_steps) if ex_steps else None, float(np.median(regular)) if regular else None, max(regular) if regular else None, max(dcw) if dcw else None, round(r["esc_mm"], 3)))
    for w in worst: print("  ", w)
