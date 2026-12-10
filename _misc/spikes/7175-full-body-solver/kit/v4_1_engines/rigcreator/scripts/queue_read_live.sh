#!/bin/bash
# after the first queues: the read-bone variant of the map and the live_lengths A/B on the scale starts
W=$PUPPET_WORK/kit/v4_1_engines/rigcreator
S=$W/scripts/run_rt.sh; B=$PUPPET_WORK/puppet-round
RIG=$W/rig/rigcreator__biped_light.blend
( export WORK=$W PYTHONDONTWRITEBYTECODE=1
  mkdir -p $W/results/fit_read $W/tmp/fit_read $W/results/fit_s1 $W/tmp/fit_s1
  TAG=fit_read $B/v4_1/code/run_bfa.sh $RIG $B/v4_1/code/run_headless.py fit $W/maps/rigcreator__biped_light__spine1_read.json $W/results/fit_read $W/tmp/fit_read --stretch both > $W/logs/fit_read.log 2>&1
  $S rt_v41_touch_quick_read v4_1 kit touch spine1_read --starts quick
  $S rt_v41_pinned_quick_read v4_1 kit pinned spine1_read --starts quick
  $S rt_v41_touch_quick_s1 v4_1 kit touch spine1 --starts quick
  $S rt_v41_pinned_quick_s1 v4_1 kit pinned spine1 --starts quick ) &
( PUPPET_LIVE_LENGTHS=0 $S rt_v41_touch_scalelen_off v4_1 kit touch spine1 --starts scalelen
  PUPPET_LIVE_LENGTHS=1 $S rt_v41_touch_scalelen_on v4_1 kit touch spine1 --starts scalelen
  PUPPET_LIVE_LENGTHS=0 $S rt_v41_pinned_scalelen_off v4_1 kit pinned spine1 --starts scalelen
  PUPPET_LIVE_LENGTHS=1 $S rt_v41_pinned_scalelen_on v4_1 kit pinned spine1 --starts scalelen
  PUPPET_LIVE_LENGTHS=0 $S rt_v3p_touch_scalelen v3 kit touch spine1 --starts scalelen
  PUPPET_LIVE_LENGTHS=0 $S rt_v3p_pinned_scalelen v3 kit pinned spine1 --starts scalelen ) &
wait; echo done > $W/logs/read_live_done.txt
