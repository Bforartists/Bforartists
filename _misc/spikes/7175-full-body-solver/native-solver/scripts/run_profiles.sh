#!/bin/bash
: "${NS_WORK:?set NS_WORK to the work folder (it holds cpp, scripts, out, rigs)}"
# Step 1 runs, one after the other (never in parallel with each other)
cd $NS_WORK
S=$NS_WORK/scripts/bf_profile.py
for rep in 1 2; do
bash scripts/run_bf.sh prof_plain_r$rep plain_A.blend $S plain passes=6
bash scripts/run_bf.sh prof_rigify_r$rep rigify__biped_light.blend $S rigify passes=6
bash scripts/run_bf.sh prof_tentacle_r$rep tentacle_wall_v61w.blend $S tentacle passes=6
done
bash scripts/run_bf.sh cprof_plain plain_A.blend $S plain passes=3 cprofile=1
bash scripts/run_bf.sh cprof_rigify rigify__biped_light.blend $S rigify passes=3 cprofile=1
bash scripts/run_bf.sh cprof_tentacle tentacle_wall_v61w.blend $S tentacle passes=3 cprofile=1
echo ALLDONE
