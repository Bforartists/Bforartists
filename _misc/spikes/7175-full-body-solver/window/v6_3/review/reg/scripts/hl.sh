#!/bin/bash
# hl.sh <CODEDIR> <LABEL> <plain|rigify> [PUPPET_CODE override for the importer]   -> out/<LABEL>/hl_<kind>, logs/<LABEL>/hl_<kind>.log
REG=$PUPPET_WORK/window/v6_3/review/reg; CODE=$1; LB=$2; K=$3
RIG=$PUPPET_WORK/window/v6_3/tests/rigs/plain_A.blend; [ $K = rigify ] && RIG=$PUPPET_WORK/window/v6_3/tests/rigs/rigify__biped_light.blend
TG=hl_$K; U=$REG/tmp/$LB/$TG; O=$REG/out/$LB/$TG; rm -rf $U $O; mkdir -p $U $O $REG/logs/$LB; cp $RIG $U/rig.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U TEMP=$U TMP=$U PUPPET_CODE=$CODE
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $U/rig.blend --python-exit-code 1 --python $REG/scripts/hl_wrap.py -- $CODE $K $O > $REG/logs/$LB/$TG.log 2>&1
rc=$?; [ -z "$KEEP" ] && rm -rf $U; echo "exit $rc $LB/$TG"
