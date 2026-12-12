#!/bin/bash
# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# RVS1 runner. One headless Bforartists (-b --factory-startup -t 1) on a fresh COPY of the blend, private BLENDER_USER_RESOURCES / TEMP under review/work/tmp/<tag>.
#   rvs_run.sh sess <plain|rigify|tentacle|steps> <mode 0|1|shadow> <tag> <win: copy|62> <build dir name> [rec=1|0] [session.py options ...]
#   rvs_run.sh hl   <plain|rigify>                  <mode 0|1|shadow> <tag> <win: copy|62> <build dir name>
# env passthrough: PUPPET_NATIVE_TIE_EPS, RVS_EXTRA_ENV (e.g. "PUPPET_NATIVE_DIR=..." to point at a missing folder)
S=${NS1_ROOT:?NS1_ROOT is not set (the step1 folder)}; R=$S/review
WHAT=$1; K=$2; MODE=$3; TAG=$4; WIN=$5; BUILD=$6; shift 6
if [ $WIN = copy ]; then W=$S/win_copy; else W=$R/win62; fi
case $K in plain) B=$W/tests/rigs/plain_A.blend;; rigify) B=$W/tests/rigs/rigify__biped_light.blend;; tentacle) B=$W/scenes/tentacle_wall.blend;; steps) B=$W/scenes/biped_steps.blend;; esac
[ -f $B ] || B=$S/win_copy/tests/rigs/$(basename $B)
U=$R/work/tmp/$TAG; rm -rf $U; mkdir -p $U/res $R/out/runs/$TAG $R/work/logs; cp $B $U/scene.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U/res TEMP=$U TMP=$U OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PUPPET_NATIVE=$MODE PUPPET_NATIVE_DIR=$R/build/$BUILD PUPPET_NATIVE_LOG=$R/out/runs/$TAG/shadow.log PUPPET_NATIVE_LOG_CALLS=0 PUPPET_WIN=$W PUPPET_CODE=$W/code
export PUPPET_SHIM=${PUPPET_SHIM:-$S/shim}
[ -n "$RVS_EXTRA_ENV" ] && export $RVS_EXTRA_ENV
[ "$MODE" = "unset" ] && unset PUPPET_NATIVE
EXE="${BFORARTISTS_EXE:?BFORARTISTS_EXE is not set (bforartists executable)}"
t0=$(date +%s)
if [ $WHAT = sess ]; then
  REC=$1; shift
  if [ "$REC" = "rec=1" ]; then export RVS_SESSION=$S/scripts/session.py RVS_TAG=$TAG; TGT=$R/scripts/rvs_session.py; else TGT=$S/scripts/session.py; fi
  "$EXE" -b --factory-startup -t 1 $U/scene.blend --python-exit-code 1 --python $S/scripts/run_with_shim.py -- $TGT $R/out/runs/$TAG $K tag=$TAG "$@" > $R/work/logs/$TAG.log 2>&1
else
  "$EXE" -b --factory-startup -t 1 $U/scene.blend --python-exit-code 1 --python $S/scripts/run_with_shim.py -- $W/code/tests_headless.py $K $R/out/runs/$TAG > $R/work/logs/$TAG.log 2>&1
fi
rc=$?; echo "exit $rc ($WHAT $K $MODE $TAG $WIN) $(( $(date +%s) - t0 ))s" | tee -a $R/out/runs/$TAG/run.txt
rm -rf $U
