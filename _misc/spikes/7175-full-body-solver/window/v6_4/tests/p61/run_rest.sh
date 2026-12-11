#!/bin/bash
# V61w: rigify pole (4d), flip guard (4a), sidebar rows, ctrl/alt on dots (in item 1)
cd $PUPPET_WORK/window/v6_4/tests; D=$PUPPET_WORK/window/v6_4/tests/p61
bash run60.sh p61_rg rigs/rigify__biped_light.blend $D/t4d_rigify.py
P61_KIND=plain bash run60.sh p61_flip_plain rigs/plain_A.blend $D/t4a_flip.py
P61_KIND=rigify bash run60.sh p61_flip_rigify rigs/rigify__biped_light.blend $D/t4a_flip.py
bash run60.sh p61_pn ../scenes/biped_steps.blend $D/t3f_panel.py
grep -h "RG_RESULT\|FLIP_RESULT\|PN_RESULT" logs/p61_rg.log logs/p61_flip_*.log logs/p61_pn.log
