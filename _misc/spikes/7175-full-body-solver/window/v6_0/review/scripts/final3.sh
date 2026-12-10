#!/bin/bash
cd $PUPPET_WORK/window/v6_0/review/scripts
P=$PUPPET_WORK/window/v6_0/review/code_patch; O=$PUPPET_WORK/window/v6_0/code; T=../../tests/rigs
export PUPPET_RV_BUDGET=0
(PUPPET_CODE=$P bash run.sh ff2_pn $T/plain_A.blend f2_combine.py plain ../out/f2_patch replace_nla) & (PUPPET_CODE=$O bash run.sh rbl_o $T/rigify__biped_light.blend blind.py rigify ../out/rigify_blind overlap tag=_orig) & (PUPPET_CODE=$P bash run.sh rbl_p $T/rigify__biped_light.blend blind.py rigify ../out/rigify_blind overlap tag=_patch) & wait
echo FINAL3 DONE
