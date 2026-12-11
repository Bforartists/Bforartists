#!/bin/bash
# r_hl.sh <plain|rigify> <tag> [map file name]: tests_headless.py of the v5.7 code (CODE overrides) on a copy of the test rig, results into review/out/r_hl_<tag>
W=$PUPPET_WORK/window/v6_2; K=$1; TAG=$2; CD=${CODE:-$W/code}
if [ $K = plain ]; then RIG=$W/tests/rigs/plain_A.blend; else RIG=$W/tests/rigs/rigify__biped_light.blend; fi
[ -n "$3" ] && export PUPPET_RIG_MAP=$3
U=$W/review/tmp/r_hl_$TAG; rm -rf $U; mkdir -p $U/ures $W/review/out/r_hl_$TAG $W/review/logs; cp $RIG $U/rig.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U/ures TEMP=$U TMP=$U
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $U/rig.blend --python-exit-code 1 --python $CD/tests_headless.py -- $K $W/review/out/r_hl_$TAG > $W/review/logs/r_hl_$TAG.log 2>&1
rc=$?; rm -rf $U; echo "exit $rc ($TAG) code=$CD"
