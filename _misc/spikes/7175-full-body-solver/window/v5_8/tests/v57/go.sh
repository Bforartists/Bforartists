#!/bin/bash
# go.sh <tag> <plain|rigify> <script in tests/v57> [args after "--" besides code dir/kind]  -> raw output in tests/out/v57
W=$PUPPET_WORK/window/v5_8; TG=$1; K=$2; SC=$3; shift 3
mkdir -p $W/tests/out/v57
if [ $K = plain ]; then RF=$W/tests/rigs/plain_A.blend; else RF=$W/tests/rigs/rigify__biped_light.blend; fi
bash $W/tests/rv/rr.sh $TG $RF $W/tests/v57/$SC $W/code $K $W/tests/out/v57 $TG "$@"
