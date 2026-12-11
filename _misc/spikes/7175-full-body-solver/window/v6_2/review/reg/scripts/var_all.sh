#!/bin/bash
D=$PUPPET_WORK/puppet-round; REG=$D/v6_2_window/review/reg/scripts; V=$D/variety; S=$D/v6_2_window/scenes
for c in ${TAGS:-v62 patch}; do
bash $REG/var.sh $c arp $V/arp/launch.json $V/arp/rig/arp_light_fk.blend
bash $REG/var.sh $c mixamo $V/mixamo/launch.json $V/mixamo/rig/mixamo__biped_light_IKstored_original.blend
bash $REG/var.sh $c cloudrig $V/cloudrig/launch.json $V/cloudrig/rig/cloudrig__biped_light_stored.blend
bash $REG/var.sh $c rigcreator $V/rigcreator/launch.json $V/rigcreator/rig/rigcreator__biped_light.blend
bash $REG/var.sh $c quadruped $V/quadruped/review/launch_auto2.json $V/quadruped/rig/dog_plain.blend
bash $REG/var.sh $c tube $V/tube/review/launch_T12_review.json $V/tube/rig/T12.blend
bash $REG/var.sh $c wall $S/launch_tentacle_wall.json $S/tentacle_wall.blend
bash $REG/var.sh $c steps $S/launch_biped_steps.json $S/biped_steps.blend
done
echo ALLDONE
