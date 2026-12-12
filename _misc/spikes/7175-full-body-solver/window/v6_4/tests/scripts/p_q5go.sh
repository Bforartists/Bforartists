#!/bin/bash
# r_q5go.sh <name> : r_q5l.py on a copy of the launch file's blend, code = CODE or v5_7 code
W=$PUPPET_WORK/window/v6_4
CD=${CODE:-$W/code}; LJ=$(bash $W/review/scripts/lj.sh $1)
BL=$(python -c "import json,os,sys;L=json.load(open(sys.argv[1],encoding='utf-8'));b=L['blend'];print(b if os.path.isabs(b) else os.path.join(os.path.dirname(sys.argv[1]),b))" "$LJ")
bash $W/review/scripts/rr.sh p_q5_$1 "$BL" $W/review/scripts/r_q5l.py $CD "$LJ" $W/review/out/p_q5 $1
