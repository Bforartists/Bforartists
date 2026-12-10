#!/bin/bash
W=$PUPPET_WORK/kit/v4_1_engines/rigcreator
S=$W/scripts/run_rt.sh
( for t in touchkeys dragkeys repeat; do $S rt_v41_${t}_s1 v4_1 patched $t spine1; done
  $S rt_v3p_touch_s1 v3 kit touch spine1; $S rt_v3p_pinned_s1 v3 kit pinned spine1 ) &
( for t in touchkeys dragkeys repeat; do $S rt_v3_${t}_s1 v3 patched $t spine1; done
  $S rt_v3p_touch_t v3 kit touch tester; $S rt_v3p_pinned_t v3 kit pinned tester ) &
wait; echo done > $W/logs/keys_done.txt
