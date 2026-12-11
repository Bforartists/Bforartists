#!/bin/bash
cd $PUPPET_WORK/window/v6_0/review/scripts
P=$PUPPET_WORK/window/v6_0/review/code_patch; T=../../tests/rigs; WK=$PUPPET_WORK/window/v6_0/review/work
export PUPPET_CODE=$P PUPPET_RV_BUDGET=0
for s in row overlap first; do bash run.sh fbl_$s $T/plain_A.blend blind.py plain ../out/final_blind $s & done; wait
for s in root rot unpin; do bash run.sh fbl_$s $T/plain_A.blend blind.py plain ../out/final_blind $s & done; wait
(bash run.sh ftl_steps $WK/biped_steps_rv.blend tail.py steps ../out/final_tail) & (bash run.sh fed_t_undo $WK/tentacle_wall_rv.blend edit.py tentacle ../out/final_edit undo policy=ALWAYS) & (bash run.sh fed_s_undo $WK/biped_steps_rv.blend edit.py steps ../out/final_edit undo policy=ALWAYS) & wait
(bash run.sh fed_s_rotA $WK/biped_steps_rv.blend edit.py steps ../out/final_edit rotkey policy=ALWAYS) & (bash run.sh fed_s_ret $WK/biped_steps_rv.blend edit.py steps ../out/final_edit retime6b) & wait
echo FINAL2 DONE
