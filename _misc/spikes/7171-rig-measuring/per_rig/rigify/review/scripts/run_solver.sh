#!/bin/bash
# Feeds each description in solver/tmp/desc_*.json to the copied 7175 harness on the 7171 Rigify rig. One Blender at a time.
W=/d/bfa_spikes_work/7171-measure/per_rig/rigify/review
export RIGFILE=$(cygpath -w /d/bfa_spikes_work/7171-measure/rigs/rigify_human.blend)
for f in $W/solver/tmp/desc_*.json; do
  n=$(basename $f .json); n=${n#desc_}
  export DESC=$(cygpath -w $f)
  TMO=1500 $W/scripts/bf.sh solver_$n $W/solver/code/harness.py rigify after_wide stable $(cygpath -w $W/solver/results/sol_$n.json) D1,D3,D5 1
done
unset DESC
TMO=1500 $W/scripts/bf.sh solver_7175ref $W/solver/code/harness.py rigify after_wide stable $(cygpath -w $W/solver/results/sol_7175ref.json) D1,D3,D5 1
echo all solver runs done
