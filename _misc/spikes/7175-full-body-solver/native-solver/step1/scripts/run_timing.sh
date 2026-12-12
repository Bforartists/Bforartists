#!/bin/bash
# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# (d) interleaved timing runs: 3 repeats x rigs, mode 0 and 1 alternating (who goes first flips each repeat), one fresh Bforartists per run
cd "${NS1_ROOT:?NS1_ROOT is not set (the step1 folder)}"
for rep in 1 2 3; do for k in plain rigify tentacle steps; do
  if [ $((rep % 2)) = 1 ]; then ORD="0 1"; else ORD="1 0"; fi
  for m in $ORD; do bash scripts/run_session.sh $k $m tm_${k}_m${m}_r$rep default scales=1.0,0.6,1.4 ops=0 holds=1 rounds=1 timing=1; done
done; done
echo ALLDONE
