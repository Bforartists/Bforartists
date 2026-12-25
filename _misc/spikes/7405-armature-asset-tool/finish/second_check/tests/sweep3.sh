#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# the 48 characters of the earlier second check, in three processes
cd "$(dirname "$0")/../w" || exit 1
IFS=, read -ra I < ../../../7405b_join/second_check/my/ids.txt
for k in 0 1 2; do s=""; for i in "${!I[@]}"; do [ $((i%3)) = $k ] && s="$s,${I[$i]}"; done
 BFA_UR="$(pwd -W)/userres/p$k" bash run_sweep.sh fin_$k bfa_rigging "${s#,}" & done; wait
cat results/sweep_fin_[012].jsonl > results/sweep_fin.jsonl; wc -l results/sweep_fin.jsonl
