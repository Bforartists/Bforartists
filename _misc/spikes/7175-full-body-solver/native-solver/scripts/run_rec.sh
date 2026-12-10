#!/bin/bash
: "${NS_WORK:?set NS_WORK to the work folder (it holds cpp, scripts, out, rigs)}"
cd $NS_WORK
S=$NS_WORK/scripts/bf_record.py
bash scripts/run_bf.sh rec_plain plain_A.blend $S plain
bash scripts/run_bf.sh rec_rigify rigify__biped_light.blend $S rigify sub=0.125
echo ALLDONE
