#!/bin/bash
# RV66 reviewer (item B): exact vs fast level solve, interleaved in one process per rig (t_perf of the builder's harness), strengths 0.25 / 0.5 / 0.75 / 1.0, reps 3, sim clock for the poses, wall time per call.
# plain and Rigify run side by side (2 processes on a 16-thread machine, nothing else of mine running)
cd $PUPPET_WORK/window/v6_6/review
K=$PWD/kit/code; PL=thigh_out_free,thigh_out,thighskin_out,thighskin_fwd,elbow_fwd,uarm_up,uarmskin_up,shin_fwd
for s in 0.25 0.5 0.75 1; do
  bash scripts/rl.sh perf_s$s $K perf PUPPET_TUNING=1 PUPPET_PRIORITY=1 PUPPET_SOFT_LIMITS=$s -- variants=exact,fast reps=3 pulls2=$PL
done
echo PERF_DONE
