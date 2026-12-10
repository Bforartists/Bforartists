#!/bin/bash
# run_launch.sh <name> <launch.json> : t8_launch.py on a copy of the launch file's blend
W=$PUPPET_WORK/window/v5_8
BL=$(python -c "import json,os,sys;L=json.load(open(sys.argv[1],encoding='utf-8'));b=L['blend'];print(b if os.path.isabs(b) else os.path.join(os.path.dirname(sys.argv[1]),b))" "$2")
bash $W/tests/run.sh L_$1 "$BL" $W/tests/t58/t8_launch.py $W/code "$2" $W/tests/out/launch $1
