#!/bin/bash
# plainauto.sh <label> <kit> : plain biped, automatic map (automap=2), the sideways-hips cases T03 T16 C1 C5, deterministic
source $PUPPET_WORK/kit/v6_1/tests/rigs.sh
dh $1 $2 plain tasks,carry clock=sim itms=1.7 ovms=0 wbms=2.0 automap=2 only=T03,T16,C1,C5
