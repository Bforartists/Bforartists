#!/bin/bash
# usage: lv.sh <backend> <script> <tag> <blend in blend/> [extra,args]   one live window (run_one.ps1: own process, watchdog on its PID); prints the failed checks, the result and error lines
cd "$RIG_WORK/7382_asset_entry"
rm -f "results/live/$3_$1.json"
powershell -NoProfile -ExecutionPolicy Bypass -File run_one.ps1 -Backend $1 -Script $2 -Tag $3 -Blend $4 ${5:+-Extra $5} > "logs/run_$3_$1.txt" 2>&1
python - "$1" "$3" <<'PY'
import json,sys,os,re
be,tag=sys.argv[1:]
p="results/live/%s_%s.json"%(tag,be)
if os.path.exists(p):
    d=json.load(open(p)); c=d["checks"]
    print(tag,be,"all_ok=%s checks %d/%d"%(d.get("all_ok"),sum(x["ok"] for x in c),len(c)),(d.get("error") or "")[-300:])
    for x in c:
        if not x["ok"]: print("   FAIL",json.dumps(x,default=str)[:300])
else: print(tag,be,"NO RESULT")
for f in ("logs/win_%s_%s.out.txt"%(tag,be),"logs/win_%s_%s.err.txt"%(tag,be)):
    if os.path.exists(f):
        n=[l for l in open(f,errors="replace").read().splitlines() if re.search(r"Traceback|Error",l)]
        if n: print("   log",os.path.basename(f),len(n),n[:3])
PY
