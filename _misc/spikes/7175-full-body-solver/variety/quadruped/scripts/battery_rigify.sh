#!/bin/bash
# solo sequential battery on the Rigify quadruped (final hand map)
S=$PUPPET_WORK/variety/quadruped
cd $S
MP=$S/maps/rigify_quad_dog.json; V=rigify
scripts/run.sh b_${V}_tasks rig/rigify_quad_dog_fk.blend $S/scripts/qvw.py rigify $S/out/$V tasks map=$MP tag=tasks
scripts/run.sh b_${V}_misc rig/rigify_quad_dog_fk.blend $S/scripts/qvw.py rigify $S/out/$V revisit,toggle,harm map=$MP tag=misc
for c in rigid hang room; do
  scripts/run.sh b_${V}_carry_$c rig/rigify_quad_dog_fk.blend $S/scripts/qvw.py rigify $S/out/$V carry map=$MP tag=carry_$c carry=$c
done
echo BATTERY_DONE
