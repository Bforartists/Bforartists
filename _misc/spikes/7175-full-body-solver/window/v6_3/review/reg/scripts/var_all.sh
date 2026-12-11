#!/bin/bash
# var_all.sh <CODEDIR> <LABEL>
D=$PUPPET_WORK/puppet-round; REG=$D/v6_3_window/review/reg/scripts; V=$D/variety; SC=$D/v6_3_window/scenes; C=$1; L=$2
r() { bash $REG/var.sh $C $L "$@"; }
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
