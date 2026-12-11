#!/bin/bash
# RV64: hl.sh <CODEDIR> <TAG> <plain|rigify> [native mode 1|shadow]  tests_headless.py of CODEDIR on a COPY of the rig; out review/out/<TAG>, log review/logs/hl_<TAG>.log
RV=$PUPPET_WORK/window/v6_4/review; W=$PUPPET_WORK/window/v6_4; CODE=$1; TAG=$2; K=$3; NM=$4
RIG=$W/tests/rigs/plain_A.blend; [ $K = rigify ] && RIG=$W/tests/rigs/rigify__biped_light.blend
U=$RV/tmp/h_$TAG; rm -rf $U $RV/out/$TAG; mkdir -p $U $RV/out/$TAG $RV/logs; cp $RIG $U/rig.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U TEMP=$U TMP=$U; unset PUPPET_RMB
PRE=()
if [ -n "$NM" ]; then N=$PUPPET_NATIVE_REVIEW
  export PUPPET_NATIVE=$NM PUPPET_NATIVE_DIR=$N/build/patched PUPPET_SHIM=$N/patch/shim PUPPET_NATIVE_CODE=$CODE PUPPET_NATIVE_LOG=$RV/logs/native_$TAG.log PUPPET_NATIVE_BUDGET=none
  PRE=(--python $N/patch/launcher/native_boot.py); fi
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $U/rig.blend --python-exit-code 1 "${PRE[@]}" --python $CODE/tests_headless.py -- $K $RV/out/$TAG > $RV/logs/hl_$TAG.log 2>&1
rc=$?; rm -rf $U; echo "exit $rc ($TAG)"
