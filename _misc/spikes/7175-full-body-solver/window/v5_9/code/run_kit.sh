#!/bin/bash
# The whole headless kit for one rig, one command per step (version 4: same steps as v3; rig_tests.py has the new wide starts). No window runs.
# usage: run_kit.sh <rig.blend> <map.json> <work folder> [PAR]
#   <work folder> is yours (results, logs, user resources and temp go there; nothing is written next to the code). PAR = how many Bforartists processes at once (default 3).
# Each step is one process: bforartists -b --factory-startup -t 1 <rig> --python-exit-code 1 --python <script> -- ...  (see run_bfa.sh). No --enable-autoexec.
CODE=$(cd "$(dirname "$0")" && pwd)
RIG=$1; MAP=$2; W=$3; PAR=${4:-3}
[ -z "$RIG" -o -z "$MAP" -o -z "$W" ] && { echo "usage: run_kit.sh <rig.blend> <map.json> <work folder> [PAR]"; exit 1; }
mkdir -p "$W/results" "$W/tmp" "$W/logs"
export WORK=$W PYTHONDONTWRITEBYTECODE=1
RES=$W/results; TMP=$W/tmp; LOG=$W/logs
H() { TAG=$1 "$CODE/run_bfa.sh" "$RIG" "$CODE/run_headless.py" "$2" "$MAP" "$RES" "$TMP" "${@:3}" > "$LOG/$1.log" 2>&1; echo "exit $? $1"; }     # H <tag> <test> [options]   (v2 steps)
T() { TAG=$1 "$CODE/run_bfa.sh" "$RIG" "$CODE/rig_tests.py" "$2" "$MAP" "$RES" "$TMP" "${@:3}" > "$LOG/$1.log" 2>&1; echo "exit $? $1"; }            # T <tag> <test> [options]   (v3 rig-level tests)
wait_for() { while [ "$(jobs -rp | wc -l)" -ge "$PAR" ]; do sleep 2; done; }
run() { wait_for; "$@" & }

# 0. inspect and check first (the check decides whether the rest makes sense)
TAG=i "$CODE/run_bfa.sh" "$RIG" "$CODE/inspect_rig.py" "$RES/rig_inspect.txt" > "$LOG/inspect.log" 2>&1; echo "exit $? inspect"
H c1 check; cp "$RES/check_map.json" "$RES/check_map_run.json" 2>/dev/null
HAS_IK=$(python -c "import json,sys; m=json.load(open(sys.argv[1])); print(int(any((l.get('ik') or {}).get('target') for l in m['limbs'].values()) and bool(m.get('translate'))))" "$MAP")

# v2 steps
run H f1 fit --stretch both
run H r1 roundtrip --stretch both
run H h1 hold --stretch both
[ "$HAS_IK" = "1" ] && run H w1 writer
run H t1 touch --mode fk --forms legacy,press,press_e
run H t2 touch --mode ik --stretch both --forms legacy,press,press_e
run H q1 quality --tag q --forms legacy,press,press_e
run H d1 drift --tag drift_crouch --start "crouch:0.4" --ncycles 200 --forms legacy,press,press_e
run H d1r drift --tag drift_rest --start rest --ncycles 200 --forms legacy,press,press_e
run H d1m drift --magnet --tag drift_magnet --ncycles 200 --forms legacy,press,press_e
run H d2 drift --tag rig_fk --loop rig --mode fk --memory --start "crouch:0.4" --ncycles 200 --forms press_e
run H e1 heavy

# v3 steps (rig-level, from user-made poses)
run T r_touch touch
run T r_pinned pinned
run T r_memory memory
run T r_keep keep
run T r_stretch stretch
run T r_drift drift
run T r_magnet magnet
run T r_rigdrift rigdrift
wait
echo "kit finished"
