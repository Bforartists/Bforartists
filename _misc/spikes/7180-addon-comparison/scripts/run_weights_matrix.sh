#!/bin/bash
cd /d/bfa_spikes_work/7180-addon-comparison
S="D:\bfa_spikes_work\7180-addon-comparison\scripts\w_weights.py"
for ch in mannequin ch29 ch29+w jack; do for cond in clean holes loose flipped; do
  scripts/run_bf.sh "$S" $ch $cond 2>&1 | grep -E "^RESULT|Traceback" | cut -c1-300
done; done
