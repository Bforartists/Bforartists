#!/bin/bash
# V62 item 1: the follow-up phases after one explicit edit (key moved by 3 frames, deleted, undo / redo, save + reload, re-entry, puppet pose on the same / the next frame, Graph Editor value edit, modal drag). Raw: tests/out/p62_ph_*, logs/p62_ph_*.log
cd $PUPPET_WORK/window/v6_2/tests; T=p62/t1_edit.py
for ph in move delete undo save reenter puppet_same puppet_next graph; do
  bash run60.sh p62_ph_tentacle_$ph ../scenes/tentacle_wall.blend $T tentacle t10 27 15 autokey $ph
  FS=15; [ $ph = move ] && FS=14   # the key moves 3 frames: 14 -> 17 (15 -> 18 would land on a key the control already has)
  bash run60.sh p62_ph_steps_$ph ../scenes/biped_steps.blend $T steps mixamorig:RightUpLeg $FS 15 autokey $ph
done
bash run60.sh p62_ph_tentacle_reopen out/p62_ph_tentacle_save/saved_edit.blend p62/t1_reopen.py tentacle out/p62_ph_tentacle_save/saved_edit.json
bash run60.sh p62_ph_steps_reopen out/p62_ph_steps_save/saved_edit.blend p62/t1_reopen.py steps out/p62_ph_steps_save/saved_edit.json
for k in tentacle steps; do for e in nokey key; do
  if [ $k = tentacle ]; then B=../scenes/tentacle_wall.blend; C="t10 27"; else B=../scenes/biped_steps.blend; C="mixamorig:RightUpLeg 15"; fi
  bash run60.sh p62_ph_modal_${k}_$e $B p62/t1_modal.py $k $C 20 $e
done; done
grep -h "SUMMARY" logs/p62_ph_*.log
