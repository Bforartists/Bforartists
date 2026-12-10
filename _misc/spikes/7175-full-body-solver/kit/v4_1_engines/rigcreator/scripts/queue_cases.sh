#!/bin/bash
W=$PUPPET_WORK/kit/v4_1_engines/rigcreator
M=$W/maps/rigcreator__biped_light__
G=rest,loc,bodyturn,scale,knee,feet,pitch
( RC_MAP=${M}spine1.json $W/scripts/run_one.sh cases_v3_spine1 v3 cases.py $G; RC_MAP=${M}tester.json $W/scripts/run_one.sh cases_v3_tester v3 cases.py $G ) &
( RC_MAP=${M}spine1.json $W/scripts/run_one.sh cases_v41_spine1 v4_1 cases.py $G; RC_MAP=${M}tester.json $W/scripts/run_one.sh cases_v41_tester v4_1 cases.py $G; PUPPET_LIVE_LENGTHS=1 RC_MAP=${M}spine1.json $W/scripts/run_one.sh cases_v41_spine1_live v4_1 cases.py $G ) &
wait
echo done > $W/logs/cases_done.txt
