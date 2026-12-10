#!/bin/bash
# twsuite.sh <label> <kit> : item 2 cases on the six bipeds (parallel)
source $PUPPET_WORK/kit/v6_1/tests/rigs.sh
LB=$1; KIT=$2; shift 2
C=${CASES:-s20h:side:hips:20,s50h:side:hips:50,s100h:side:hips:100,s150h:side:hips:150,s150f:side:feet:150,a40h:arc:hips:40,a40f:arc:feet:40,s150b:side:hips:150:back,s150u:side:hips:150:up,s100fw:side:hips:100:fwd}
for RG in plain rigify arp mixamo cloudrig rigcreator; do bash $RV/tests/tc.sh $LB $KIT $RG cases=$C "$@" > /dev/null & done; wait
python $RV/tests/q.py $(for RG in plain rigify arp mixamo cloudrig rigcreator; do echo $RV/results/trunk/${RG}_$LB.json; done)
