#!/bin/bash
# t07.sh <label> <kit> <rig> [only=T07]  deterministic budgeted run of selected tasks
source $PUPPET_WORK/kit/v6_1/tests/rigs.sh
LB=$1; KIT=$2; RG=$3; shift 3
dh $LB $KIT $RG tasks clock=sim itms=$([ $RG == plain ] && echo 1.7 || echo 1.15) ovms=0 wbms=2.0 "$@"
