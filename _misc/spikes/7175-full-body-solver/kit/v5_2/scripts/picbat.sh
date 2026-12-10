#!/bin/bash
# V52: caps for the picture sheets: both code versions, both rigs
W=$PUPPET_WORK/kit/v5_2
for v in "p52 $W/code"; do set -- $v
  for k in plain rigify; do
    ( PUPPET_CODE=$2 bash $W/scripts/run.sh pic_$1_$k $k $W/scripts/rv51.py $W/out/pic_${1}_$k pics,reachpic,toggpic,carry,knee tag=pic > /dev/null 2>&1 ) &
  done
done
wait; echo picbat_done
