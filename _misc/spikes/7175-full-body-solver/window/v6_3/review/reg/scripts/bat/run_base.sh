#!/bin/bash
. $PUPPET_WORK/window/v6_3/review/reg/scripts/env.sh
# V62 item 1: the base matrix: 15 and 45 degree edits on the tentacle (t10) and on the biped (thigh, shin, forearm), Auto key (one bone) and the I key (whole pose). Raw: tests/out/p62_base_*, $LOGS/p62_base_*.log
cd $S; T=$S/p62/t1_edit.py
for how in autokey whole; do for deg in 15 45; do
  bash $S/run1.sh $CODE $LB p62_base_tentacle_t10_${deg}_$how $SCN/tentacle_wall.blend $T tentacle t10 27 $deg $how base
  bash $S/run1.sh $CODE $LB p62_base_steps_thigh_${deg}_$how $SCN/biped_steps.blend $T steps mixamorig:RightUpLeg 15 $deg $how base
  bash $S/run1.sh $CODE $LB p62_base_steps_shin_${deg}_$how $SCN/biped_steps.blend $T steps mixamorig:RightLeg 15 $deg $how base
  bash $S/run1.sh $CODE $LB p62_base_steps_forearm_${deg}_$how $SCN/biped_steps.blend $T steps mixamorig:RightForeArm 11 $deg $how base
done; done
grep -h "SUMMARY" $LOGS/p62_base_*.log
