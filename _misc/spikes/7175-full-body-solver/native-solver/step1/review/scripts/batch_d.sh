#!/bin/bash
# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# RVS1 batch D, after B and C: launcher boot path, memory, clean overhead probe, patched shim under load.
S=${NS1_ROOT:?NS1_ROOT is not set (the step1 folder)}; R=$S/review; RUN="bash $R/scripts/rvs_run.sh"
EXE="${BFORARTISTS_EXE:?BFORARTISTS_EXE is not set (bforartists executable)}"; PY=${BFORARTISTS_PYTHON:?BFORARTISTS_PYTHON is not set (python.exe of the build)}
until grep -q BATCH_BC_DONE $R/work/logs/batch_bc.log 2>/dev/null; do sleep 20; done
echo "D start $(date +%T)"
# D1: the launcher's path: --python native_boot.py BEFORE the window's script (here tests_headless.py of the v6.2 copy), patched build + shim
for M in 1 unset; do TAG=D_boot_$M; U=$R/work/tmp/$TAG; rm -rf $U; mkdir -p $U/res $R/out/runs/$TAG; cp $S/win_copy/tests/rigs/plain_A.blend $U/scene.blend
  ( export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U/res TEMP=$U TMP=$U PUPPET_NATIVE=$M PUPPET_NATIVE_DIR=$R/build/patched PUPPET_SHIM=$R/patch/shim PUPPET_NATIVE_CODE=$R/win62/code PUPPET_NATIVE_LOG=$R/out/runs/$TAG/native.log PUPPET_NATIVE_BUDGET=none
    [ $M = unset ] && unset PUPPET_NATIVE
    "$EXE" -b --factory-startup -t 1 $U/scene.blend --python-exit-code 1 --python $R/patch/launcher/native_boot.py --python $R/win62/code/tests_headless.py -- plain $R/out/runs/$TAG > $R/work/logs/$TAG.log 2>&1; echo "exit $? $TAG" )
  rm -rf $U; done
# D2: memory, both builds
cd $R/work; PYTHONDONTWRITEBYTECODE=1 $PY $R/scripts/mem_rvs.py $R/build/default $R/out/a_mem_default.json; PYTHONDONTWRITEBYTECODE=1 $PY $R/scripts/mem_rvs.py $R/build/patched $R/out/a_mem_patched.json
# D3: overhead per call, quiet machine: builder's shim + review default build, and patched shim + patched build
for V in orig patched; do for K in plain rigify; do TAG=ov_${V}_$K; U=$R/work/tmp/$TAG; rm -rf $U; mkdir -p $U/res $R/out/probe
  [ $K = plain ] && B=$S/win_copy/tests/rigs/plain_A.blend || B=$S/win_copy/tests/rigs/rigify__biped_light.blend; cp $B $U/scene.blend
  if [ $V = orig ]; then SH=$S/shim; BD=$R/build/default; else SH=$R/patch/shim; BD=$R/build/patched; fi
  ( export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U/res TEMP=$U TMP=$U PUPPET_WIN=$R/win62 PUPPET_CODE=$R/win62/code PUPPET_SHIM=$SH PUPPET_NATIVE=1 PUPPET_NATIVE_DIR=$BD
    "$EXE" -b --factory-startup -t 1 $U/scene.blend --python-exit-code 1 --python $S/scripts/run_with_shim.py -- $R/scripts/probe_overhead.py $K $R/out/probe/overhead_${V}_$K.json > $R/work/logs/probe_$TAG.log 2>&1; echo "exit $? $TAG" )
  grep OVERHEAD $R/work/logs/probe_$TAG.log; rm -rf $U; done; done
# D4: patched build + shim (budget none), plain, mode 1, without and with my CPU load (14 busy processes, stopped by PID)
PUPPET_SHIM=$R/patch/shim $RUN sess plain 1 D_p1_plain_noload copy patched rec=1 scales=1.0,0.6,1.4 rounds=2 ops=1 holds=1
PIDS=""; for i in $(seq 1 14); do $PY -c "while True: pass" & PIDS="$PIDS $!"; done; echo "burners D: $PIDS" > $R/out/runs/burners_d.txt
PUPPET_SHIM=$R/patch/shim $RUN sess plain 1 D_p1_plain_load copy patched rec=1 scales=1.0,0.6,1.4 rounds=2 ops=1 holds=1
for p in $PIDS; do kill $p 2>/dev/null; done
echo BATCH_D_DONE
