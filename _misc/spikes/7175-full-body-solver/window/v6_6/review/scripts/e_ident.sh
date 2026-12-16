#!/bin/bash
# RV66 reviewer (item E): sim-clock identity runs, pulls (pull2 incl. the skin grabs) + task battery (tasks), old solver files vs merged files
cd $PUPPET_WORK/window/v6_6/review
K=$PWD/kit/code; O=$PWD/kit/code_oldsolver
PL=thigh_out_free,thigh_out,thigh_fwd,thigh_back,shin_back,shin_fwd,shin_out,uarm_up,uarm_back,uarm_fwd,elbow_fwd,elbow_up,elbow_back,spine_fwd,spine_back,spine_side,thighdot_out_free,thighskin_out_free,thighskin_out,thighskin_fwd,thighskin_back,uarmskin_up,uarmskin_back,uarmskin_up_free
bash scripts/rl.sh old_off  $O pull2,tasks -- pulls2=$PL &
bash scripts/rl.sh new_off  $K pull2,tasks -- pulls2=$PL &
bash scripts/rl.sh old_pri  $O pull2,tasks PUPPET_TUNING=1 PUPPET_PRIORITY=1 -- pulls2=$PL &
bash scripts/rl.sh new_s1r0 $K pull2,tasks PUPPET_TUNING=1 PUPPET_PRIORITY=1 PUPPET_SOFT_LIMITS=1 PUPPET_L1_ROOT=0 -- pulls2=$PL &
wait
bash scripts/rl.sh new_s1   $K pull2,tasks PUPPET_TUNING=1 PUPPET_PRIORITY=1 PUPPET_SOFT_LIMITS=1 -- pulls2=$PL &
bash scripts/rl.sh new_s05  $K pull2,tasks PUPPET_TUNING=1 PUPPET_PRIORITY=1 PUPPET_SOFT_LIMITS=0.5 -- pulls2=$PL &
bash scripts/rl.sh new_s0   $K pull2,tasks PUPPET_TUNING=1 PUPPET_PRIORITY=1 PUPPET_SOFT_LIMITS=0 -- pulls2=$PL &
bash scripts/rl.sh new_s05f $K pull2,tasks PUPPET_TUNING=1 PUPPET_PRIORITY=1 PUPPET_SOFT_LIMITS=0.5 PUPPET_L1_FAST=1 -- pulls2=$PL &
wait
echo ALL_DONE
