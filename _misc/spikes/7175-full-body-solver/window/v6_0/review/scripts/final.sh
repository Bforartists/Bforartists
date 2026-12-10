#!/bin/bash
# REVIEW v6.0: the final verification runs on the final patched code (exact write-down: PUPPET_RV_BUDGET=0, except the speed runs)
cd $PUPPET_WORK/window/v6_0/review/scripts
P=$PUPPET_WORK/window/v6_0/review/code_patch; T=../../tests/rigs; WK=$PUPPET_WORK/window/v6_0/review/work; SC=../../scenes
export PUPPET_CODE=$P PUPPET_RV_BUDGET=0
(bash run.sh fmk_tent $T/T12.blend mkscenes.py tentacle $WK/tentacle_wall_rv.blend) & (bash run.sh fmk_steps $T/plain_A.blend mkscenes.py steps $WK/biped_steps_rv.blend) & (bash run.sh ff2_pn $T/plain_A.blend f2_combine.py plain ../out/f2_patch replace_nla) & wait
(bash run.sh fpr_tent $WK/tentacle_wall_rv.blend promise.py tentacle ../out/final_promise) & (bash run.sh fpr_steps $WK/biped_steps_rv.blend promise.py steps ../out/final_promise) & (bash run.sh ff2_rs $T/rigify__biped_light.blend f2_combine.py rigify ../out/f2_patch replace_scale) & wait
for s in row overlap first; do bash run.sh fbl_$s $T/plain_A.blend blind.py plain ../out/final_blind $s & done; wait
for s in root rot unpin; do bash run.sh fbl_$s $T/plain_A.blend blind.py plain ../out/final_blind $s & done; wait
for F in 34 41 42; do bash run.sh fmx_$F $T/plain_A.blend matrix.py ../out/final_matrix $F pose=1 & done; wait
(bash run.sh fmx_t $SC/tentacle_wall.blend matrix.py ../out/final_matrix tent) & (bash run.sh fbd $T/plain_A.blend badge.py plain ../out/final_badge grace) & wait
unset PUPPET_RV_BUDGET
(bash run.sh fsp_row $T/plain_A.blend speed.py plain ../out/final_speed row budget=0.5 fast=1 tag=b05) & (bash run.sh fsp_steps $WK/biped_steps_rv.blend speed.py steps ../out/final_speed steps budget=0.5 fast=1 tag=b05) & (bash run.sh fsp_tent $WK/tentacle_wall_rv.blend speed.py tentacle ../out/final_speed tent budget=0.5 fast=1 tag=b05) & wait
cd ..; (bash reg/scripts/run_hl.sh $P plain hlf_plain; bash reg/scripts/run_hl.sh $P rigify hlf_rigify)
echo FINAL DONE
