#!/bin/bash
D=$PUPPET_WORK/puppet-round; REG=$D/v6_1_window/review/reg/scripts; V=$D/variety; S=$D/v6_1_window/scenes
for c in v61 patch; do
PV_A=14 PV_B=22 bash $REG/var.sh $c steps2 $S/launch_biped_steps.json $S/biped_steps.blend
PV_A=42 PV_B=52 bash $REG/var.sh $c wall2 $S/launch_tentacle_wall.json $S/tentacle_wall.blend
done
