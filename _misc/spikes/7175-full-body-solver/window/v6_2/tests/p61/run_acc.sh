#!/bin/bash
# V61w item 3: accuracy / scrub order / playback / bake on four scenes. Raw: tests/out/p61_acc_*, logs/p61_acc_*.log
cd $PUPPET_WORK/window/v6_2/tests; T=$PUPPET_WORK/window/v6_2/tests/p61/t3a_acc.py
P61_SCENE=tentacle bash run60.sh p61_acc_tentacle ../scenes/tentacle_wall.blend $T
P61_SCENE=steps bash run60.sh p61_acc_steps ../scenes/biped_steps.blend $T
P61_SCENE=blind_plain bash run60.sh p61_acc_blind_plain rigs/plain_A.blend $T
P61_SCENE=blind_rigify bash run60.sh p61_acc_blind_rigify rigs/rigify__biped_light.blend $T
P61_SCENE=sparse_plain bash run60.sh p61_acc_sparse rigs/plain_A.blend $T
grep -h "RV SCENE\|RV LIVE_ERR\|RV RAW_ERR\|RV SCRUB\|RV PLAYBACK\|RV BAKE \|RV BAKED_ERR\|RV LIVE_VS\|Traceback" logs/p61_acc_*.log | cut -c1-420
