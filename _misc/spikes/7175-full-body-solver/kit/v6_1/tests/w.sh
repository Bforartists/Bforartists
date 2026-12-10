#!/bin/bash
# w.sh <label> <kit> <rig...>: the waist cases W1..W8 of trunk_rv.py
source $PUPPET_WORK/kit/v6_1/tests/rigs.sh
LB=$1; KIT=$2; shift 2
for RG in "$@"; do bash $RV/tests/tr.sh $LB $KIT $RG only=W > /dev/null & done; wait
python $RV/tests/q.py $(for RG in "$@"; do echo $RV/results/trunk/${RG}_$LB.json; done)
