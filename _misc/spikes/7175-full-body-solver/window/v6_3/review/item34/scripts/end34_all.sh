#!/bin/bash
# end34_all.sh <tag-prefix> <kind> <blend>: the 10 cases, 3 processes at a time
V=$PUPPET_WORK/window/v6_3/review/item34
P=$1; K=$2; B=$3
for grp in "1 2 3" "4 5 6" "7 8 9" "10 11 12" "13"; do
  for n in $grp; do $V/scripts/run.sh ${P}_${K}_$n $B end34.py $K x $n & done; wait
done
