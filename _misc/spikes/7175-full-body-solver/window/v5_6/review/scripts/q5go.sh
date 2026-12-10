#!/bin/bash
# q5go.sh <name> <launch.json> : q5l.py on a copy of the launch file's blend, code = CODE or v5_6 code
W=$PUPPET_WORK/window/v5_6
CD=${CODE:-$W/code}
BL=$(python -c "import json,os,sys;L=json.load(open(sys.argv[1]));b=L['blend'];print(b if os.path.isabs(b) else os.path.join(os.path.dirname(sys.argv[1]),b))" "$2")
bash $W/review/scripts/rr.sh q5_$1 "$BL" $W/review/scripts/q5l.py $CD "$2" $W/review/out/q5 $1
