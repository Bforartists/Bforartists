#!/bin/bash
. $PUPPET_WORK/window/v6_3/review/reg/scripts/env.sh
# V62 item 1: the follow-up phases after one explicit edit (key moved by 3 frames, deleted, undo / redo, save + reload, re-entry, puppet pose on the same / the next frame, Graph Editor value edit, modal drag). Raw: tests/out/p62_ph_*, $LOGS/p62_ph_*.log
cd $S; T=$S/p62/t1_edit.py
for ph in move delete undo save reenter puppet_same puppet_next graph; do
  bash $S/run1.sh $CODE $LB p62_ph_tentacle_$ph $SCN/tentacle_wall.blend $T tentacle t10 27 15 autokey $ph
  FS=15; [ $ph = move ] && FS=14   # the key moves 3 frames: 14 -> 17 (15 -> 18 would land on a key the control already has)
  bash $S/run1.sh $CODE $LB p62_ph_steps_$ph $SCN/biped_steps.blend $T steps mixamorig:RightUpLeg $FS 15 autokey $ph
done
bash $S/run1.sh $CODE $LB p62_ph_tentacle_reopen $OUT/p62_ph_tentacle_save/saved_edit.blend p62/t1_reopen.py tentacle $OUT/p62_ph_tentacle_save/saved_edit.json
bash $S/run1.sh $CODE $LB p62_ph_steps_reopen $OUT/p62_ph_steps_save/saved_edit.blend p62/t1_reopen.py steps $OUT/p62_ph_steps_save/saved_edit.json
for k in tentacle steps; do for e in nokey key; do
  if [ $k = tentacle ]; then B=$SCN/tentacle_wall.blend; C="t10 27"; else B=$SCN/biped_steps.blend; C="mixamorig:RightUpLeg 15"; fi
  bash $S/run1.sh $CODE $LB p62_ph_modal_${k}_$e $B p62/t1_modal.py $k $C 20 $e
done; done
grep -h "SUMMARY" $LOGS/p62_ph_*.log
