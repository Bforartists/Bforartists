#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# usage: run_sweep.sh <tag> <add-on package folder of this work folder> [ids|all]   three headless processes -> results/sweep_<tag>.jsonl
W="$(cd "$(dirname "$0")" && pwd -W)"
TAG="$1"; export ADDON="$2"; IDS="${3:-all}"
mkdir -p "$W/results/parts" "$W/local"
: > "$W/results/sweep_${TAG}.jsonl"
if [ "$IDS" = "all" ]; then
  for k in 0 1 2; do : > "$W/results/parts/${TAG}_$k.jsonl"; BFA_UR="$W/userres/p$k" bash "$W/run_bfa.sh" - "$W/sweeptests/sweep.py" "$W/results/parts/${TAG}_$k.jsonl" "$k/3" > "$W/local/sweep_${TAG}_$k.log" 2>&1 & done
  wait
  cat "$W/results/parts/${TAG}_"[012].jsonl > "$W/results/sweep_${TAG}.jsonl"
else
  : > "$W/results/parts/${TAG}_0.jsonl"
  bash "$W/run_bfa.sh" - "$W/sweeptests/sweep.py" "$W/results/parts/${TAG}_0.jsonl" "$IDS" > "$W/local/sweep_${TAG}_0.log" 2>&1
  cp "$W/results/parts/${TAG}_0.jsonl" "$W/results/sweep_${TAG}.jsonl"
fi
echo "done $TAG: $(grep -c '"scen": "done"' "$W/results/sweep_${TAG}.jsonl") characters"
