#!/bin/bash
D=$PUPPET_WORK/puppet-round; REG=$D/v6_1_window/review/reg/scripts; V=$D/variety; S=$D/v6_1_window/scenes
for c in v61 patch; do
bash $REG/var.sh $c cloudrig2 $V/cloudrig/launch.json $V/cloudrig/rig/cloudrig__biped_light_stored.blend
bash $REG/var.sh $c tube2 $V/tube/review/launch_T12_review.json $V/tube/rig/T12.blend
PV_A=14 PV_B=22 bash $REG/var.sh $c steps2 $S/launch_biped_steps.json $S/biped_steps.blend
PV_A=42 PV_B=52 bash $REG/var.sh $c wall2 $S/launch_tentacle_wall.json $S/tentacle_wall.blend
done
echo ALLDONE
