#!/bin/bash
# usage: run_harness.sh <blend> <config> <out.json> [--only A,B,D] ; single thread, harness_v2 unchanged (copy in harness_v2_copy.py)
P=<work>/own_recipe
cd $P
f="$1"; c="$2"; o="$3"; shift 3
BEXTRA="-t 1" ./run.sh "$f" $P/harness_v2_copy.py $c $o --work $P/tmp "$@"
