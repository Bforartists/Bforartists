import sys, os, json, math
sys.path.insert(0, r"D:\bfa_spikes_work\7175-settings\code")
import lab, numpy as np
part = int(sys.argv[sys.argv.index("--") + 1]); nparts = int(sys.argv[sys.argv.index("--") + 2])
FULL = [("rest46 (spike)", "rest46", None), ("rest69", "rest69", None), ("anat_ankle dorsi40", "anat_ankle", 40.0), ("anat_all dorsi40", "anat_all", 40.0)]
D3ONLY = [("rest40", "rest40", None), ("rest50", "rest50", None), ("rest55", "rest55", None), ("rest60", "rest60", None),
          ("anat_ankle dorsi20", "anat_ankle", 20.0), ("anat_ankle dorsi30", "anat_ankle", 30.0), ("anat_ankle dorsi35", "anat_ankle", 35.0), ("anat_ankle dorsi45", "anat_ankle", 45.0),
          ("anat_ankle dorsi50", "anat_ankle", 50.0), ("anat_lower dorsi40", "anat_lower", 40.0), ("anat_all dorsi20", "anat_all", 20.0)]
out = {}
names = [n for i, n in enumerate(lab.SKELS) if i % nparts == part]
for name in names:
    out[name] = {}
    for label, mode, dors in FULL + D3ONLY:
        S = lab.load(name, mode=mode, ankle_dorsi=dors)
        rec = {}
        if S.rules:
            rec["rest_offsets_deg"] = {S.names[j]: {k: round(v, 1) for k, v in r[4].items()} for j, r in S.rules.items() if S.names[j].endswith(("_L",)) or S.names[j] in ("spine1", "neck")}
            A, lo, hi, act, _ = S.rules[S.idx["foot_L"]]
            rec["ankle_range_in_rest_frame_deg"] = [round(math.degrees(lo[0]), 1), round(math.degrees(hi[0]), 1)]
        for d in (("D1", "D3", "D3s", "D5") if (label, mode, dors) in FULL else ("D3", "D3s")):
            r, _, _ = lab.run_case(S, d); rec[d] = r
        out[name][label] = rec
        print(name, "|", label, "|", " ".join("%s %.1f/%.1f" % (d, rec[d]["drag_err_mm"]["mean"], rec[d]["drag_err_mm"]["max"]) for d in ("D1", "D3", "D3s", "D5") if d in rec),
              "| hits D3 %d D3s %d | range %s" % (rec["D3"]["ankle_at_limit_steps"], rec["D3s"]["ankle_at_limit_steps"], rec.get("ankle_range_in_rest_frame_deg")), flush=True)
    json.dump(out, open(r"D:\bfa_spikes_work\7175-settings\results\lab_limits_%d.json" % part, "w"), indent=1)
