#!/bin/bash
W=$PUPPET_WORK/kit/v4_1_engines/rigcreator; S=$W/scripts/run_rt.sh
for L in 0 1; do
  PUPPET_LIVE_LENGTHS=$L $S rt_v41_pinned_unwr_live$L v4_1 kit pinned spine1 --only "unwritten"
  PUPPET_LIVE_LENGTHS=$L $S rt_v41_touch_unwr_live$L v4_1 kit touch spine1 --only "unwritten"
done
echo done > $W/logs/unwr_done.txt
