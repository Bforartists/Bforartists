#!/bin/bash
# the wizard live on every test rig, one window at a time. usage: run_w.sh <backend>
cd "$RIG_WORK/7382_asset_entry"
B=$1
r() { tag=$1; rig=$2; shift 2; powershell -NoProfile -ExecutionPolicy Bypass -File run_one.ps1 -Backend $B -Script live_w.py -Tag $tag -Blend wz_$rig.blend -Extra "$(IFS=,; echo $rig,$*)" 2>&1 | grep -E "CHECK FAIL|Trace|Error|COUNTS|all_ok|not found" | cut -c1-500; }
r w_arm arm
r w_tail tail
r w_leg leg
r w_hindleg hindleg
r w_wing wing
r w_neck neck redo
r w_insect insect
r w_propose wing propose
