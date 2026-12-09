import sys, os, json, math
sys.path.insert(0, r"D:\bfa_spikes_work\7175-settings\code")
import lab, numpy as np
part = int(sys.argv[sys.argv.index("--") + 1]); nparts = int(sys.argv[sys.argv.index("--") + 2])
out = {}
for name in [n for i, n in enumerate(lab.SKELS) if i % nparts == part]:
    out[name] = {}
    for dors in (40.0, 45.0, 50.0, 55.0, 60.0, 70.0):
        S = lab.load(name, mode="anat_ankle", ankle_dorsi=dors)
        rec = {}
        for d in ("D3", "D3s"):
            r, _, _ = lab.run_case(S, d, dict(scheme="soft", w_pin=3000.0, w_drag=30.0, orient_w=3000.0)); rec[d] = r
        out[name]["dorsi%d" % dors] = rec
        print(name, "| dorsi", dors, "|", " ".join("%s %.1f hits %d" % (d, rec[d]["drag_err_mm"]["mean"], rec[d]["ankle_at_limit_steps"]) for d in ("D3", "D3s")), flush=True)
    json.dump(out, open(r"D:\bfa_spikes_work\7175-settings\results\lab_limits_orient_%d.json" % part, "w"), indent=1)
