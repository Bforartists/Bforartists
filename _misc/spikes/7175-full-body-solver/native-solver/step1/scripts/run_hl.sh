#!/bin/bash
# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# run_hl.sh <plain|rigify> <mode 0|1|shadow> <tag> [variant=default]  headless tests_headless.py of the PRIVATE COPY under the shim, own user resources / TEMP inside step1/work, results in step1/out/b_tests/<tag>
S=${NS1_ROOT:?NS1_ROOT is not set (the step1 folder)}; W=$S/win_copy; K=$1; MODE=$2; TAG=$3; VAR=${4:-default}
if [ $K = plain ]; then RIG=$W/tests/rigs/plain_A.blend; else RIG=$W/tests/rigs/rigify__biped_light.blend; fi
U=$S/work/tmp/hl_$TAG; rm -rf $U; mkdir -p $U/res $S/out/b_tests/$TAG $S/work/logs
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U/res TEMP=$U TMP=$U OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PUPPET_NATIVE=$MODE PUPPET_NATIVE_DIR=$S/build/$VAR PUPPET_NATIVE_LOG=$S/out/b_tests/$TAG/shadow.log
t0=$(date +%s)
"${BFORARTISTS_EXE:?BFORARTISTS_EXE is not set (bforartists executable)}" -b --factory-startup -t 1 $RIG --python-exit-code 1 --python $S/scripts/run_with_shim.py -- $W/code/tests_headless.py $K $S/out/b_tests/$TAG > $S/work/logs/hl_$TAG.log 2>&1
echo "exit $? ($TAG) $(( $(date +%s) - t0 ))s"
