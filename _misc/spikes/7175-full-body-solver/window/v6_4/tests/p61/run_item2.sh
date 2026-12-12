#!/bin/bash
cd $PUPPET_WORK/window/v6_4/tests; T=$PUPPET_WORK/window/v6_4/tests/p61/t2_pie.py
P61_KIND=plain bash run60.sh p61_pie_plain rigs/plain_A.blend $T
P61_KIND=rigify bash run60.sh p61_pie_rigify rigs/rigify__biped_light.blend $T
P61_KIND=tentacle bash run60.sh p61_pie_tentacle ../scenes/tentacle_wall.blend $T
grep -h "PIE_RESULT" logs/p61_pie_*.log
