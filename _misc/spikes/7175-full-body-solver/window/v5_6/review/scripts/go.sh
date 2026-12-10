#!/bin/bash
# go.sh <tag> <plain|rigify> <script.py> [args...] -> rr.sh with the v5.6 test rig of that kind (a copy is used); args: code dir (v5_6 unless CODE is set), kind, out dir, then the rest
W=$PUPPET_WORK/window/v5_6
TG=$1; K=$2; SC=$3; shift 3
if [ $K = plain ]; then RF=$W/tests/rigs/plain_A.blend; else RF=$W/tests/rigs/rigify__biped_light.blend; fi
CD=${CODE:-$W/code}
bash $W/review/scripts/rr.sh $TG $RF $W/review/scripts/$SC $CD $K $W/review/out "$@"
