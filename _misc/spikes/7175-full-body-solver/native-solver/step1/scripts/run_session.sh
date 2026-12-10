#!/bin/bash
# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# run_session.sh <plain|rigify|tentacle|steps> <mode 0|1|shadow> <tag> [variant=default] [session.py args ...]
# One headless Bforartists (-b --factory-startup -t 1) on a fresh COPY of the blend, private BLENDER_USER_RESOURCES / TEMP inside step1/work/tmp/<tag>; session.py under the shim.
S=${NS1_ROOT:?NS1_ROOT is not set (the step1 folder)}; W=$S/win_copy; K=$1; MODE=$2; TAG=$3; VAR=${4:-default}; shift 4
case $K in plain) B=$W/tests/rigs/plain_A.blend;; rigify) B=$W/tests/rigs/rigify__biped_light.blend;; tentacle) B=$W/scenes/tentacle_wall.blend;; steps) B=$W/scenes/biped_steps.blend;; esac
U=$S/work/tmp/$TAG; rm -rf $U; mkdir -p $U/res $S/out/c_sessions/$TAG $S/work/logs; cp $B $U/scene.blend
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U/res TEMP=$U TMP=$U OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PUPPET_NATIVE=$MODE PUPPET_NATIVE_DIR=$S/build/$VAR PUPPET_NATIVE_LOG=$S/out/c_sessions/$TAG/shadow.log
LOAD=$(powershell -NoProfile -c "(Get-CimInstance Win32_Processor).LoadPercentage")/procs=$(powershell -NoProfile -c "(Get-Process bforartists,blender -ErrorAction SilentlyContinue | Measure-Object).Count")
t0=$(date +%s)
"${BFORARTISTS_EXE:?BFORARTISTS_EXE is not set (bforartists executable)}" -b --factory-startup -t 1 $U/scene.blend --python-exit-code 1 --python $S/scripts/run_with_shim.py -- $S/scripts/session.py $S/out/c_sessions/$TAG $K tag=$TAG "$@" > $S/work/logs/sess_$TAG.log 2>&1
rc=$?; echo "exit $rc ($K $MODE $TAG) $(( $(date +%s) - t0 ))s cpu_load_before=$LOAD"; echo "exit $rc ($K $MODE $TAG) cpu_load_before=$LOAD" >> $S/out/c_sessions/$TAG/run.txt
rm -rf $U
