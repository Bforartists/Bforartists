#!/bin/bash
S=$PUPPET_WORK/window/v6_0/review/kit/scripts
export PUPPET_TUNING=1
for w in 0 0.001 0.003 0.01 0.03 0.3 300; do export PUPPET_CHEST_HOLD_W=$w; bash $S/feelall.sh fd$w FD,FC; done
