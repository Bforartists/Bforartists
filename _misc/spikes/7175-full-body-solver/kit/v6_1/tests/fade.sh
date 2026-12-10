#!/bin/bash
# fade.sh <label> <kit> [rigs] : fade test (release 100 ms into the fade), simulated clock
source $PUPPET_WORK/kit/v6_1/tests/rigs.sh
LB=$1; KIT=$2; shift 2; RIGS=${@:-plain rigify}
for RG in $RIGS; do dh $LB $KIT $RG fade clock=sim itms=$([ $RG == plain ] && echo 1.7 || echo 1.15) ovms=0 wbms=2.0 fv=release3 & done; wait
