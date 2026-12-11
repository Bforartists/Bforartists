#!/bin/bash
# regress.sh <prefix>   (env PUPPET_CODE = code under test) the builder's / older pie, state, panel tests; 3 at a time
V=$PUPPET_WORK/window/v6_3; W=$V/review/item34; T=$W/scripts; P=$1; SC=$V/scenes; RG=$V/tests/rigs
cd $W
(P61_KIND=plain $T/run.sh ${P}_pie_plain $RG/plain_A.blend $T/tp61/t2_pie.py) &
(P61_KIND=rigify $T/run.sh ${P}_pie_rigify $RG/rigify__biped_light.blend $T/tp61/t2_pie.py) &
(P61_KIND=tentacle $T/run.sh ${P}_pie_tent $SC/tentacle_wall.blend $T/tp61/t2_pie.py) & wait
(P61_SCENE=steps $T/run.sh ${P}_st_steps $SC/biped_steps.blend $T/tp61/t3b_state.py) &
(P61_SCENE=tentacle $T/run.sh ${P}_st_tent $SC/tentacle_wall.blend $T/tp61/t3b_state.py) &
($T/run.sh ${P}_panel $SC/biped_steps.blend $T/tp61/t3f_panel.py) & wait
($T/run.sh ${P}_p62pie_steps $SC/biped_steps.blend $T/tp62/t3_pie.py steps) &
($T/run.sh ${P}_p62pie_tent $SC/tentacle_wall.blend $T/tp62/t3_pie.py tentacle) &
($T/run.sh ${P}_pie63 $SC/biped_steps.blend $T/tp63/pie63.py) & wait
