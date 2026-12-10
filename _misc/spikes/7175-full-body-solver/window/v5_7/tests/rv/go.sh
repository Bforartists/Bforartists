#!/bin/bash
# go.sh <tag> <plain|rigify> <script.py> [args...]  -> rr.sh with the rig file of that kind; args after the script go after "--" (code dir first)
W=$PUPPET_WORK/window/v5_7
TG=$1; K=$2; SC=$3; shift 3
if [ $K = plain ]; then RF=$W/tests/rigs/plain_A.blend; else RF=$W/tests/rigs/rigify__biped_light.blend; fi
OUT=$W/tests/rv_run/out
bash $W/tests/rv/rr.sh $TG $RF $W/tests/rv/$SC $W/code $K $OUT "$@"
