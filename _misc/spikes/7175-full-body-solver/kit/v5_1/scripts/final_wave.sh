#!/bin/bash
# V51: the final wave on the frozen code: everything in parallel except the timing runs, which run alone afterwards
W=$PUPPET_WORK/kit/v5_1; cd $W/scripts
./run_suite.sh final $W/code final 5 > $W/logs/wave_suite.log 2>&1 &
./run_suite2.sh final $W/code final 3 > $W/logs/wave_suite2.log 2>&1 &
( cat s2_jobs_final.txt | xargs -P 3 -L1 ./run_s2.sh > $W/logs/wave_s2.log 2>&1 ) &
( cat kit_jobs_legacy.txt | PUPPET_V51=0 xargs -P 3 -L1 ./run_kit1.sh; cat kit_jobs.txt | xargs -P 3 -L1 ./run_kit1.sh; cat kit_jobs_puppet.txt | PUPPET_PRESET=puppet xargs -P 3 -L1 ./run_kit1.sh ) > $W/logs/wave_kit.log 2>&1 &
# 2.5 mm mouse steps for the pop numbers (both code versions, both rigs)
( for rig in plain rigify; do if [ $rig = plain ]; then BL=$W/rigs/plain_A.blend; else BL=$W/rigs/rigify_light.blend; fi
    PUPPET_CODE=$W/code ./run.sh final_${rig}_smooth2 $BL $W/scripts/rvx.py $rig $W/out/final smooth nfac=2 tag=smooth2
    PUPPET_CODE=$W/../v5/code ./run.sh before_${rig}_smooth2 $BL $W/scripts/rvx.py $rig $W/out/before smooth nfac=2 tag=smooth2
  done ) > $W/logs/wave_smooth2.log 2>&1 &
wait
echo WAVE1 DONE > $W/logs/wave_done.txt
# timing runs: one process at a time
for rig in plain rigify; do if [ $rig = plain ]; then BL=$W/rigs/plain_A.blend; else BL=$W/rigs/rigify_light.blend; fi
  PUPPET_CODE=$W/../v5/code ./run.sh speed_before_$rig $BL $W/scripts/rvx.py $rig $W/out/before smooth tag=smooth_speed
  PUPPET_CODE=$W/code ./run.sh speed_final_$rig $BL $W/scripts/rvx.py $rig $W/out/final smooth tag=smooth_speed
done > $W/logs/wave_speed.log 2>&1
echo ALL DONE >> $W/logs/wave_done.txt
