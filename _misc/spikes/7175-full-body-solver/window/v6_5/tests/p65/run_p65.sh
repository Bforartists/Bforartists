#!/bin/bash
# V65: the whole p65 set. Raw output tests/out/p65_*, logs tests/logs
cd $PUPPET_WORK/window/v6_5/tests; T=$PUPPET_WORK/window/v6_5/tests/p65
unset PUPPET_CODE PUPPET_RMB
bash run60.sh p65_t65 ../scenes/biped_steps.blend $T/t65.py
bash run60.sh p65_colour ../scenes/biped_steps.blend $T/colour65.py
bash p65/run_pics.sh
cd ..; bash run_hl.sh plain rv65p_final_plain & bash run_hl.sh rigify rv65p_final_rigify & wait
