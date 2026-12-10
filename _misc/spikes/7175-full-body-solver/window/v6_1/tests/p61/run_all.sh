#!/bin/bash
# V61w: the whole battery of tests\p61, one after the other (nothing else running: the playback numbers need a quiet machine). Raw: tests\out\p61_*, tests\logs\*.log
cd $PUPPET_WORK/window/v6_1/tests
bash p61/run_item1.sh > logs/run_item1.out 2>&1; bash p61/run_item2.sh > logs/run_item2.out 2>&1; bash p61/run_rest.sh > logs/run_rest.out 2>&1
D=$PUPPET_WORK/window/v6_1/tests/p61
for k in plain rigify tentacle; do R=$([ $k = plain ] && echo rigs/plain_A.blend || ([ $k = rigify ] && echo rigs/rigify__biped_light.blend || echo ../scenes/tentacle_wall.blend)); P61_KIND=$k bash run60.sh p61_ca_$k $R $D/t4c_ctrlalt.py; done > logs/run_ca.out 2>&1
bash run60.sh p61_nt ../scenes/biped_steps.blend $D/t4b_note.py > logs/run_nt.out 2>&1
bash p61/run_acc.sh > logs/run_acc.out 2>&1
bash p61/run_misc.sh > logs/run_misc.out 2>&1
for k in steps tentacle; do B=$([ $k = steps ] && echo biped_steps || echo tentacle_wall); P61_SCENE=$k bash run60.sh p61_rm_$k ../scenes/$B.blend $D/t3g_remap.py; done > logs/run_rm.out 2>&1
cd ..; bash run_hl.sh plain p61_final_plain > tests/logs/hl_run_plain.out 2>&1; bash run_hl.sh rigify p61_final_rigify > tests/logs/hl_run_rigify.out 2>&1
echo done > tests/logs/ALLDONE
