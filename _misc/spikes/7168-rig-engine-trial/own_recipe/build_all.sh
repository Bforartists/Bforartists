#!/bin/bash
# builds every own v2 file. run from this folder.
P=<work>/own_recipe; S=<rigs>/
cd $P
for sw in zero drv; do
 ./run.sh $S/rigify__leg_single.blend $P/build_rig.py --spec specs/leg_single.json --switch $(echo $sw | sed s/^drv$/driver/) --out $P/blend/own2__leg_single__$sw.blend 2>&1 | grep BUILD_REPORT
 ./run.sh $S/rigify__biped_light.blend $P/build_rig.py --spec specs/arm.json --switch $(echo $sw | sed s/^drv$/driver/) --out $P/blend/own2__arm__$sw.blend 2>&1 | grep BUILD_REPORT
 ./run.sh $S/rigify__biped_light.blend $P/build_rig.py --spec specs/biped_light.json --switch $(echo $sw | sed s/^drv$/driver/) --out $P/blend/own2__biped__$sw.blend 2>&1 | grep BUILD_REPORT
done
