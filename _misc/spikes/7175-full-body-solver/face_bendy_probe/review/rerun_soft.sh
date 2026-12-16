#!/bin/bash
# the same headless runs with the window's solver settings (soft limits on: PUPPET_TUNING=1 PUPPET_PRIORITY=1 PUPPET_L1_FAST=1, as launch_user_window.ps1 sets them)
export PUPPET_TUNING=1 PUPPET_PRIORITY=1 PUPPET_L1_FAST=1
W=$PUPPET_WORK/face_bendy_probe; R=$W/review; O=$R/out; M=$R/patch/human_face_hand_fixed.json
cd $R
./run.sh r_face.py sl_face_orig $W/rigs/rigify_human_face.blend $W/maps/human_face_hand.json $O/sl_face_orig.json 0 &
./run.sh r_face.py sl_face_fix $W/rigs/rigify_human_face.blend $M $O/sl_face_fix.json 0 &
./run.sh r_face.py sl_face_fixloc $W/rigs/rigify_human_face.blend $M $O/sl_face_fixloc.json 1 &
wait
./run.sh r_arm_ctl.py sl_armctl1 $W/rigs/bendy_arm.blend $O/sl_arm_ctl1.json 1 &
EXE="$BFORARTISTS/bin/bforartists.exe"
for w in tail arm_free single; do U=$R/tmp/u_sl_$w; rm -rf $U; mkdir -p $U; B=$W/rigs/bendy_$w.blend
 (PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U TEMP=$U TMP=$U "$EXE" -b --factory-startup -t 1 $B --python-exit-code 1 --python $W/scripts/t_bendy.py -- $w $O/sl_$w > $R/logs/sl_$w.log 2>&1; echo "exit $? sl_$w") & done
U=$R/tmp/u_sl_cloud; rm -rf $U; mkdir -p $U
(PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U TEMP=$U TMP=$U "$EXE" -b --factory-startup -t 1 $PUPPET_WORK/variety/cloudrig/rig/cloudrig__biped_light_stored.blend --python-exit-code 1 --python $W/scripts/t_cloud.py -- $O/sl_cloud > $R/logs/sl_cloud.log 2>&1; echo "exit $? sl_cloud") &
wait
