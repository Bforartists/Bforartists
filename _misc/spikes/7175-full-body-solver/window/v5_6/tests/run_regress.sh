#!/bin/bash
W=$PUPPET_WORK/window/v5_6; cd $W/tests
for k in rigify plain; do
  B=$W/tests/rigs/$( [ $k = plain ] && echo plain_A || echo rigify__biped_light ).blend
  ./run.sh $B $W/tests/scripts/rv_undo.py undo_$k $W/code $k $W/tests/out/undo 12 30 0
  ./run.sh $B $W/tests/scripts/rv_mode.py mode_$k $W/code $k $W/tests/out/mode
  ./run.sh $B $W/tests/scripts/rv_autokey.py autokey_$k $W/code $k $W/tests/out/autokey v55
  ./run.sh $B $W/tests/scripts/rv_clamp.py clamp_$k $W/code $k $W/tests/out/final v55
  ./run.sh $B $W/tests/scripts/rv_pinframe.py pinframe_$k $W/code $k $W/tests/out/final v55
done
echo REGRESS DONE
