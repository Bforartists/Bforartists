#!/bin/bash
# solo sequential battery on the plain quadruped: variants auto / c1 / plain (final)
S=$PUPPET_WORK/variety/quadruped
cd $S
for v in plain c1 auto; do
  case $v in auto) MP=$S/maps/dog_plain_auto.json; KIND=auto;; c1) MP=$S/maps/dog_plain_c1.json; KIND=plain;; plain) MP=$S/maps/dog_plain.json; KIND=plain;; esac
  scripts/run.sh b_${v}_tasks rig/dog_plain.blend $S/scripts/qvw.py $KIND $S/out/$v tasks map=$MP tag=tasks
  scripts/run.sh b_${v}_misc rig/dog_plain.blend $S/scripts/qvw.py $KIND $S/out/$v revisit,toggle,harm map=$MP tag=misc
  for c in rigid hang room; do
    scripts/run.sh b_${v}_carry_$c rig/dog_plain.blend $S/scripts/qvw.py $KIND $S/out/$v carry map=$MP tag=carry_$c carry=$c
  done
done
echo BATTERY_DONE
