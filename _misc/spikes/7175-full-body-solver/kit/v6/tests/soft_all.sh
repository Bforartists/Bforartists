#!/bin/bash
# soft_all.sh <label> <code dir> : the hand-made start tests (t_soft6.py) on Rigify, CloudRig, Mixamo FK copy and the plain biped
W=$PUPPET_WORK/puppet-round; V=$W/v6; L=$1; CD=$2; mkdir -p $V/results/soft
bash $V/tests/run6.sh soft_${L}_rig $PUPPET_RIGS/rigify__biped_light.blend $CD $V/tests/t_soft6.py rigify $V/results/soft/rigify_$L.json map=$V/code/maps/rigify__biped_light__readorg.json mode=fk
bash $V/tests/run6.sh soft_${L}_cl $W/variety/cloudrig/rig/cloudrig__biped_light_stored.blend $CD $V/tests/t_soft6.py cloudrig $V/results/soft/cloudrig_$L.json map=$W/variety/cloudrig/maps/cloudrig__biped_light__LIKOR.json mode=keep
bash $V/tests/run6.sh soft_${L}_mx $W/variety/mixamo/rig/mixamo__biped_light_FK.blend $CD $V/tests/t_soft6.py mixamo $V/results/soft/mixamo_$L.json map=$W/variety/mixamo/maps/mixamo_puppet.json mode=fk
bash $V/tests/run6.sh soft_${L}_pl $PUPPET_WORK/plain-chains/blends/A.blend $CD $V/tests/t_soft6.py plain $V/results/soft/plain_$L.json
bash $V/tests/run6.sh soft_${L}_dog $W/variety/quadruped/rig/dog_plain.blend $CD $V/tests/t_soft6.py dog $V/results/soft/dog_$L.json map=$W/variety/quadruped/review/maps/dog_auto2_final.json mode=fk
