#!/bin/bash
# go.sh <tag> <plain|rigify|launch name> <script.py> [args...] -> rr.sh on a copy of the rig; args passed: code dir (CODE or v5_7 code), kind, out dir, tag, rest
W=$PUPPET_WORK/window/v6_3; VR=$PUPPET_WORK/variety
TG=$1; K=$2; SC=$3; shift 3
case $K in
 plain) RF=$W/tests/rigs/plain_A.blend;;
 rigify) RF=$W/tests/rigs/rigify__biped_light.blend;;
 *) LJ=$(bash $W/review/scripts/lj.sh $K); RF=$(python -c "import json,sys;print(json.load(open(sys.argv[1],encoding='utf-8'))['blend'])" "$LJ");;
esac
CD=${CODE:-$W/code}
bash $W/review/scripts/rr.sh $TG "$RF" $W/review/scripts/$SC $CD $K $W/review/out $TG "$@"
