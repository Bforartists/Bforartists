#!/bin/bash
. $PUPPET_WORK/window/v6_3/review/reg/scripts/env.sh
# V62: the cases outside the base matrix: a hold that cannot be met (the break is said), a body-control edit (hips), an edit followed by a bake, the pie entry (finding 11), the v6.1 baseline of the same edit.
cd $S; T=$S/p62/t1_extra.py
bash $S/run1.sh $CODE $LB p62_x_break_hips $SCN/biped_steps.blend $T steps break mixamorig:Hips 15 250 move
bash $S/run1.sh $CODE $LB p62_x_break_leg $SCN/biped_steps.blend $T steps break mixamorig:RightLeg 15 90 autokey
bash $S/run1.sh $CODE $LB p62_x_bake_t $SCN/tentacle_wall.blend $T tentacle bake_edit t10 27 30 autokey
bash $S/run1.sh $CODE $LB p62_x_bake_s $SCN/biped_steps.blend $T steps bake_edit mixamorig:RightUpLeg 15 30 autokey
for k in tentacle steps; do B=$SCN/$( [ $k = steps ] && echo biped_steps || echo tentacle_wall).blend; bash $S/run1.sh $CODE $LB p62_pie_$k $B p62/t3_pie.py $k; done
# the same edit on the v6.1 code (what the animator saw before)
for a in "tentacle $SCN/tentacle_wall.blend t10 27" "steps $SCN/biped_steps.blend mixamorig:RightUpLeg 15"; do set -- $a
  for d in 15 45; do bash $S/run1.sh $V61CODE $LB p62_base61_$1_$d $2 p62/base61.py $1 $3 $4 $d; done; done
grep -h "BASE61" $LOGS/p62_base61_*.log
