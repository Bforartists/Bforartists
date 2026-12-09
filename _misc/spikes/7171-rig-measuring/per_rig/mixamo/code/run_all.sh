#!/bin/bash
P=D:/bfa_spikes_work/7171-measure/per_rig/mixamo
L="D:/LIBRARY/RIGS/Mixamo"
r() { tag=$1; f=$2; shift 2; ./bf.sh $tag $P/code/run_m.py $tag "$f" --extra-auto "$@" | grep -E "^exit|DONE|Error|Traceback|SNAP"; }
r xbot_base "$L/xbot.fbx" --guess
r xbot_scale1 "$L/xbot.fbx" --objscale=1 --rotx=90
r xbot_scale100 "$L/xbot.fbx" --objscale=100 --rotx=90
r xbot_s001_rotz37 "$L/xbot.fbx" --objscale=0.01 --rotx=90 --rotz=37
r xbot_yup "$L/xbot.fbx" --objscale=0.01 --rotx=0
r xbot_fbx001 "$L/xbot.fbx" --fbxscale=0.01
r xbot_fbx100 "$L/xbot.fbx" --fbxscale=100
r xbot_pose "$L/xbot.fbx" --pose
r xbot_pose_s1_rotz200 "$L/xbot.fbx" --pose --objscale=0.5 --rotx=90 --rotz=200
