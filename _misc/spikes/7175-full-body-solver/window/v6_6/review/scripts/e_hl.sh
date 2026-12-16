#!/bin/bash
# RV66 reviewer (item E): tests_headless.py (the kit's run_hl battery) with the env of a NORMAL window start (soft limits on, 0.5), at 1.0, the old priority solver, and the patched kit; v6.5p code as before
cd $PUPPET_WORK/window/v6_6/review
K=$PWD/kit/code; O=$PWD/kit/code_oldsolver; V=$PWD/kit_rv/code; P5=$PUPPET_WORK/puppet-round/v6_5p_window/code
for rg in plain rigify; do
  ( PUPPET_TUNING=1 PUPPET_PRIORITY=1 bash scripts/hl.sh $K $rg m_s05_$rg ) &
  ( PUPPET_TUNING=1 PUPPET_PRIORITY=1 PUPPET_SOFT_LIMITS=1 bash scripts/hl.sh $K $rg m_s1_$rg ) &
  ( PUPPET_TUNING=1 PUPPET_PRIORITY=1 bash scripts/hl.sh $O $rg old_pri_$rg ) &
  ( PUPPET_TUNING=1 PUPPET_PRIORITY=1 PUPPET_L1_FAST=1 bash scripts/hl.sh $V $rg rv_s05f_$rg ) &
  ( bash scripts/hl.sh $P5 $rg v65p_$rg ) &
  wait
done
echo HL_DONE
