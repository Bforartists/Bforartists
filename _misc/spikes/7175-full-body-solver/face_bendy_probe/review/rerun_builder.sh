#!/bin/bash
# re-run the builder's own scripts (read only) with outputs into review/out/rerun_*
W=$PUPPET_WORK/face_bendy_probe; R=$W/review
EXE="$BFORARTISTS/bin/bforartists.exe"
run() { TAG=$1; B=$2; S=$3; shift 3; U=$R/tmp/u_$TAG; rm -rf $U; mkdir -p $U
  PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U TEMP=$U TMP=$U "$EXE" -b --factory-startup -t 1 "$B" --python-exit-code 1 --python $W/scripts/$S -- "$@" > $R/logs/$TAG.log 2>&1; echo "exit $? $TAG"; }
run rr_tail $W/rigs/bendy_tail.blend t_bendy.py tail $R/out/rerun_tail &
run rr_armfree $W/rigs/bendy_arm_free.blend t_bendy.py arm_free $R/out/rerun_arm_free &
run rr_single $W/rigs/bendy_single.blend t_bendy.py single $R/out/rerun_single &
run rr_cloud $PUPPET_WORK/variety/cloudrig/rig/cloudrig__biped_light_stored.blend t_cloud.py $R/out/rerun_cloud &
wait
run rr_faceauto $W/rigs/rigify_human_face.blend t_face_auto.py $R/out/rerun_face_auto
