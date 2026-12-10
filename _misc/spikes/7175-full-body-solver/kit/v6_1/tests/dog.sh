#!/bin/bash
# dog.sh <label> <kit> [limits]: automap on the dog with the kit, then the deterministic quadruped harness (13 tasks x routes A,B) -> results/dog/<label>
# limits (optional) = AUTOMAP_LIM override "spine:50,..." passed through the environment as AUTOMAP_LIM (see automap.py)
W=$PUPPET_WORK/puppet-round; RV=$W/v6_1; DOG=$W/variety/quadruped/rig/dog_plain.blend
LB=$1; KIT=$2; mkdir -p $RV/results/dog/$LB
bash $RV/tests/rr.sh dogam_$LB $DOG $KIT $RV/tests/am.py $RV/results/dog/$LB/automap.json dog > /dev/null
bash $RV/tests/rr.sh dog_$LB $DOG $KIT $RV/tests/qvw_det.py auto $RV/results/dog/$LB tasks map=$RV/results/dog/$LB/automap.json
