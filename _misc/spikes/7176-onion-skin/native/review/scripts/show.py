import json, sys, glob, os
R = r"D:\bfa_spikes_work\7176-native\review\results"
drop = set(sys.argv[2:])
for p in sorted(glob.glob(os.path.join(R, sys.argv[1]))):
    d = json.load(open(p))
    print("==", os.path.basename(p))
    for s in d.get("steps", []):
        s = {k: v for k, v in s.items() if k not in drop}
        print("  ", json.dumps(s, default=str)[:900])
    for k, v in d.items():
        if k != "steps":
            print("   ", k, json.dumps(v, default=str)[:400])
