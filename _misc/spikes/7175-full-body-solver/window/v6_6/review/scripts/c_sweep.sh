#!/bin/bash
# RV66 reviewer (item C): the strength swept 0 -> 1 -> 0 (0.05 every 2 mouse events) while a pull is held past the limit, merged solver vs the reviewer's patched solver.
# move = the mouse keeps moving; still = the mouse stops, only the wheel turns (patched: sw_dirty=1 = the patched window re-solves the same target at a wheel step)
cd $PUPPET_WORK/window/v6_6/review
K=$PWD/kit/code; V=$PWD/kit_rv/code; E="PUPPET_TUNING=1 PUPPET_PRIORITY=1"
for pull in thigh_out_free thighskin_out_free thighskin_out uarmskin_up; do
  bash scripts/rl.sh swm_${pull}_merged $K sweep $E -- sw_pull=$pull sw_mode=move &
  bash scripts/rl.sh swm_${pull}_rv $V sweep $E PUPPET_L1_FAST=1 -- sw_pull=$pull sw_mode=move &
  wait
done
for pull in thigh_out_free thighskin_out; do
  bash scripts/rl.sh sws_${pull}_merged $K sweep $E -- sw_pull=$pull sw_mode=still &
  bash scripts/rl.sh sws_${pull}_rv $V sweep $E PUPPET_L1_FAST=1 -- sw_pull=$pull sw_mode=still sw_dirty=1 &
  wait
done
echo SWEEP_DONE
