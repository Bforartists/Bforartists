#!/bin/bash
# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# RVS1 batches B (timing) and C (newest window v6.2), strictly after batch A and the fuzz (nothing else of mine runs during the timing).
R=${NS1_ROOT:?NS1_ROOT is not set (the step1 folder)}/review; RUN="bash $R/scripts/rvs_run.sh"
until grep -q BATCH_A_DONE $R/work/logs/batch_a.log 2>/dev/null && grep -q FUZZ_DONE $R/work/logs/fuzz_patched.log 2>/dev/null; do sleep 20; done
echo "B start $(date +%T) load=$(powershell -NoProfile -c '(Get-CimInstance Win32_Processor).LoadPercentage')"
# ---- B: timing, the builder's options (scales 1.0,0.6,1.4, ops=0, holds=1, rounds=1, timing=1), my build, the builder's shim; 3 repeats interleaved, the order flips per repeat
for rep in 1 2 3; do for k in plain rigify tentacle steps; do
  if [ $((rep % 2)) = 1 ]; then ORD="0 1"; else ORD="1 0"; fi
  for m in $ORD; do echo "load=$(powershell -NoProfile -c '(Get-CimInstance Win32_Processor).LoadPercentage')" > /dev/null; $RUN sess $k $m B_tm_${k}_m${m}_r$rep copy default rec=0 scales=1.0,0.6,1.4 ops=0 holds=1 rounds=1 timing=1; done
done; done
# the same with the PATCHED build + patched shim (budget none), mode 1, one repeat: the patches cost nothing?
for k in plain rigify tentacle steps; do PUPPET_SHIM=$R/patch/shim $RUN sess $k 1 B_tm_${k}_p1_r1 copy patched rec=0 scales=1.0,0.6,1.4 ops=0 holds=1 rounds=1 timing=1; done
echo "B done $(date +%T)"
# ---- C: newest window code (review/win62 = copy of <window v6.2>/code)
for k in plain rigify; do
  $RUN hl $k 0 C_hl_${k}_m0a 62 default
  $RUN hl $k 1 C_hl_${k}_m1a 62 default
  $RUN hl $k shadow C_hl_${k}_sh 62 default
  $RUN hl $k 0 C_hl_${k}_m0b 62 default
  $RUN hl $k 1 C_hl_${k}_m1b 62 default
  PUPPET_SHIM=$R/patch/shim $RUN hl $k 1 C_hl_${k}_p1 62 patched
done
for k in plain rigify tentacle steps; do
  $RUN sess $k 0 C_s_${k}_m0 62 default rec=1 scales=1.0,0.6,1.4 rounds=1 ops=1 holds=1
  $RUN sess $k shadow C_s_${k}_sh 62 default rec=1 scales=1.0,0.6,1.4 rounds=1 ops=1 holds=1
  $RUN sess $k 1 C_s_${k}_m1 62 default rec=1 scales=1.0,0.6,1.4 rounds=1 ops=1 holds=1
  PUPPET_SHIM=$R/patch/shim $RUN sess $k 1 C_s_${k}_p1 62 patched rec=1 scales=1.0,0.6,1.4 rounds=1 ops=1 holds=1
done
echo BATCH_BC_DONE
