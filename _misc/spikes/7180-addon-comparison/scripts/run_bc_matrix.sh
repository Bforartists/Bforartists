#!/bin/bash
cd /d/bfa_spikes_work/7180-addon-comparison
S="D:\bfa_spikes_work\7180-addon-comparison\scripts"
for pair in "mixamo_walk rigify" "mixamo_walk jack" "mixamo_walk bcrig" "mixamo_walk ch29" "mixamo_walk m2mhuman" "m2m_walk rigify" "m2m_walk jack" "m2m_walk bcrig" "m2m_walk ch29" "m2m_run bcrig"; do
  scripts/run_bf.sh "$S\rt_bonecraft.py" $pair 2>&1 | grep -E "^RESULT|Traceback" | cut -c1-250
done
