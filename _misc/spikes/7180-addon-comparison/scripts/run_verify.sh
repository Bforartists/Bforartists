#!/bin/bash
# usage: run_verify.sh blender|bforartists outname
cd /d/bfa_spikes_work/7180-addon-comparison
W='D:\bfa_spikes_work\7180-addon-comparison'
args=()
for f in results/bulletproof__*.json results/retarget__*.json results/bonecraft__*.json results/ghost__*.json; do [ -f "$f" ] && args+=("$W\results\\"$(basename "$f")); done
if [ "$1" = blender ]; then scripts/run_blender.sh "$W\scripts\rt_verify.py" "$W\results\\"$2 "${args[@]}"; else scripts/run_bf.sh "$W\scripts\rt_verify.py" "$W\results\\"$2 "${args[@]}"; fi 2>&1 | grep -E "VERIFY|rror"
