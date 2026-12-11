#!/bin/bash
S=$PUPPET_WORK/window/v6_0/review/kit/scripts
export PUPPET_TUNING=1
for w in 0.001 0.003 0.01 0.03 300; do export PUPPET_CHEST_HOLD_W=$w; bash $S/battery.sh budhw_$w v61 bud rigify cloudrig; done
