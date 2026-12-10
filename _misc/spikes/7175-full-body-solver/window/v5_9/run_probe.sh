#!/bin/bash
# usage: run_probe.sh <plain|rigify> <script>   (headless probe, own user resources)
W=$PUPPET_WORK/window/v5_9; K=$1; SCR=${2:-probe_v54.py}; CODE=${CODE:-code}
if [ $K = plain ]; then RIG=$PUPPET_WORK/plain-chains/blends/A.blend; else RIG=$PUPPET_RIGS/rigify__biped_light.blend; fi
mkdir -p $W/tmp/h_$K ${OUTD:-$W/results}
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$W/tmp/h_$K TEMP=$W/tmp/h_$K TMP=$W/tmp/h_$K
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup $RIG --python-exit-code 1 --python $W/$CODE/$SCR -- $K ${OUTD:-$W/results} 2>&1 | grep -v "^$" | tail -${3:-40}
