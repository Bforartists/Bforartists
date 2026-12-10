#!/bin/bash
# the whole proof of review/code_patch (Feature A + B patches merged): regression and Feature A tests, outputs tagged p_ / pa_
cd $PUPPET_WORK/window/v5_7/review/scripts
export CODE=$PUPPET_WORK/window/v5_7/review/code_patch/code
bash r_hl.sh plain p_plain & bash r_hl.sh rigify p_rigify_readorg rigify__biped_light__readorg.json & bash go.sh pr_q6_plain plain r_q6r.py 20 30 & wait
bash go.sh pr_q6_rigify rigify r_q6r.py 20 30 & R_Q6_HEAVY=1 bash go.sh pr_q6h_plain plain r_q6r.py 10 30 & R_Q6_HEAVY=1 bash go.sh pr_q6h_rigify rigify r_q6r.py 10 30 & wait
bash go.sh pa_drag_plain plain a_drag.py & bash go.sh pa_drag_rigify rigify a_drag.py & bash p_q5go.sh quad & wait
for k in tube mixamo cloudrig; do bash p_q5go.sh $k & done; wait
for k in arp rigcreator; do bash p_q5go.sh $k & done; bash go.sh pa_ov_plain plain a_overlay.py & wait
for k in quad tube mixamo; do bash go.sh pa_var_$k $k a_var.py & done; wait
for k in cloudrig arp rigcreator; do bash go.sh pa_var_$k $k a_var.py & done; wait
for k in plain rigify cloudrig; do bash go.sh pa_spinepop_$k $k a_spinepop.py & done; wait
bash go.sh pa_spinepop_arp arp a_spinepop.py & bash go.sh pa_spinepop_mixamo mixamo a_spinepop.py & bash go.sh pa_pick_plain_base plain a_pick.py case=base & wait
echo ALL DONE
