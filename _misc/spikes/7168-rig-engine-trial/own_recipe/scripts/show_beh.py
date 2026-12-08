import json,sys
for n in sys.argv[1:]:
    d=json.load(open(f"results/behaviour/{n}.json")); print("=====",n)
    for k,v in d.items():
        if k.startswith("T3_fk_rot"): continue
        print(k, json.dumps(v))
