#!/bin/bash
. $PUPPET_WORK/window/v6_3/review/reg/scripts/env.sh
# V61w item 3: state machine, edit in normal mode, leaving the tool / cancel / NLA / undo, saved files opened without the add-on
cd $S; D=$S/p61
for k in steps tentacle; do B=$([ $k = steps ] && echo biped_steps || echo tentacle_wall)
  P61_SCENE=$k bash $S/run1.sh $CODE $LB p61_st_$k $SCN/$B.blend $D/t3b_state.py
  P61_SCENE=$k bash $S/run1.sh $CODE $LB p61_ed_$k $SCN/$B.blend $D/t3c_edit.py
  P61_SCENE=$k KEEP=1 bash $S/run1.sh $CODE $LB p61_mi_$k $SCN/$B.blend $D/t3d_misc.py
done
P61_SCENE=sparse_plain bash $S/run1.sh $CODE $LB p61_mi_sparse $RIGS/plain_A.blend $D/t3d_misc.py
for k in steps tentacle sparse; do
  bash -c "export PYTHONDONTWRITEBYTECODE=1; mkdir -p $TMP0/p61_open_$k/ures; BLENDER_USER_RESOURCES=$TMP0/p61_open_$k/ures '$BFORARTISTS/bin/bforartists.exe' -b --factory-startup -t 1 --python-exit-code 1 --python $D/t3e_open.py -- $OUT/p61_open_$k $OUT/p61_mi_$k > $LOGS/p61_open_$k.log 2>&1"; rm -rf $TMP0/p61_open_$k
done
grep -h "ST_RESULT\|MI_RESULT\|ED_RESULT\|OP_RESULT" $LOGS/p61_st_*.log $LOGS/p61_ed_*.log $LOGS/p61_mi_*.log $LOGS/p61_open_*.log
