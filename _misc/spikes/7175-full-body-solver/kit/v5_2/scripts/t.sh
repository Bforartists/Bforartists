#!/bin/bash
# usage: t.sh tag kind test "opts" [env...]   solver-only tuning run
TG=$1; KD=$2; TS=$3; OP=$4; shift 4
env PUPPET_TUNING=1 "$@" bash $PUPPET_WORK/kit/v5_2/scripts/run.sh $TG $KD $PUPPET_WORK/kit/v5_2/scripts/rv51.py $PUPPET_WORK/kit/v5_2/out/$TG $TS so=1 $OP
