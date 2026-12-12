#!/bin/bash
# RV65: var_all.sh <CODEDIR> <LABEL>: the 6 variety rigs and the 2 scenes start and work (reg/scripts/var.py, from the v6.3 review), each on a COPY
D=$PUPPET_WORK/puppet-round; RV=$D/v6_5_window/review; V=$D/variety; SC=$D/v6_5_window/scenes; C=$1; L=$2
r() { bash $RV/scripts/run1.sh $C var_${L}_$1 $3 $D/v6_4_window/review/reg/scripts/var.py $2 $L; }
r arp $V/arp/launch.json $V/arp/rig/arp_light_fk.blend &
r mixamo $V/mixamo/launch.json $V/mixamo/rig/mixamo__biped_light_IKstored_original.blend &
r cloudrig $V/cloudrig/launch.json $V/cloudrig/rig/cloudrig__biped_light_stored.blend &
r rigcreator $V/rigcreator/launch.json $V/rigcreator/rig/rigcreator__biped_light.blend &
wait
r quadruped $V/quadruped/review/launch_auto2.json $V/quadruped/rig/dog_plain.blend &
r tube $V/tube/review/launch_T12_review.json $V/tube/rig/T12.blend &
r wall $SC/launch_tentacle_wall.json $SC/tentacle_wall.blend &
r steps $SC/launch_biped_steps.json $SC/biped_steps.blend &
wait; echo VARDONE
