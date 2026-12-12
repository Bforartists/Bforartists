#!/bin/bash
# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# RVS1 batch A (sequential): recorded sessions on the builder's window copy with the review build.
R=${NS1_ROOT:?NS1_ROOT is not set (the step1 folder)}/review; RUN="bash $R/scripts/rvs_run.sh"
OPT="scales=1.0,0.6,1.4 rounds=2 ops=1 holds=1"
for k in plain rigify tentacle steps; do $RUN sess $k shadow A_sh_$k copy default rec=1 $OPT; done
for rep in 1 2; do for k in plain rigify tentacle steps; do
  if [ $rep = 1 ]; then ORD="0 1"; else ORD="1 0"; fi
  for m in $ORD; do $RUN sess $k $m A_m${m}_${k}_r$rep copy default rec=1 $OPT; done
done; done
# mode 1 under CPU load: 14 busy processes of my own (16 logical CPUs), stopped by PID afterwards
PY=${BFORARTISTS_PYTHON:?BFORARTISTS_PYTHON is not set (python.exe of the build)}
PIDS=""; for i in $(seq 1 14); do $PY -c "while True: pass" & PIDS="$PIDS $!"; done
echo "burners: $PIDS" > $R/out/runs/burners.txt
for k in plain rigify tentacle steps; do $RUN sess $k 1 A_m1_${k}_load copy default rec=1 $OPT; done
for k in plain rigify; do $RUN sess $k 0 A_m0_${k}_load copy default rec=1 $OPT; done
for p in $PIDS; do kill $p 2>/dev/null; done
echo BATCH_A_DONE
