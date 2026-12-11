#!/bin/bash
# V61w item 1: skin press -> drag through the window's own invoke/modal, four scenes (+ one with Auto key on). Raw: tests/out/p61_skin_*, logs/p61_skin_*.log
cd $PUPPET_WORK/window/v6_4/tests; T=$PUPPET_WORK/window/v6_4/tests/p61/t1_skin.py
P61_KIND=plain bash run60.sh p61_skin_plain rigs/plain_A.blend $T
P61_KIND=plain P61_AK=1 bash run60.sh p61_skin_plain_ak rigs/plain_A.blend $T
P61_KIND=rigify bash run60.sh p61_skin_rigify rigs/rigify__biped_light.blend $T
P61_KIND=tentacle bash run60.sh p61_skin_tentacle ../scenes/tentacle_wall.blend $T
P61_KIND=steps bash run60.sh p61_skin_steps ../scenes/biped_steps.blend $T
grep -h "SKIN_RESULT" logs/p61_skin_*.log
