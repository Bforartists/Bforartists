#!/bin/bash
# full retarget matrix for Bulletproof Retarget and Retarget (KBS). Raw results land in results/<tool>__<src>__<tgt>*.json
cd /d/bfa_spikes_work/7180-addon-comparison
S="D:\bfa_spikes_work\7180-addon-comparison\scripts"
for pair in "mixamo_walk rigify FK" "mixamo_walk rigify IK_LEGS" "mixamo_walk jack FK" "m2m_walk rigify FK" "m2m_walk rigify IK_LEGS" "m2m_walk ch29 FK" "m2m_walk jack FK" "m2m_run rigify FK" "mixamo_walk ch29 FK" "mixamo_walk m2mhuman FK"; do
  scripts/run_bf.sh "$S\rt_bulletproof.py" $pair 2>&1 | grep -E "^RESULT|Traceback" | cut -c1-250
done
for pair in "mixamo_walk rigify" "mixamo_walk jack" "m2m_walk rigify" "m2m_walk ch29" "m2m_walk jack" "m2m_run rigify" "mixamo_walk ch29" "mixamo_walk m2mhuman"; do
  scripts/run_bf.sh "$S\rt_retarget.py" $pair x x 2>&1 | grep -E "^RESULT|Traceback" | cut -c1-250
done
