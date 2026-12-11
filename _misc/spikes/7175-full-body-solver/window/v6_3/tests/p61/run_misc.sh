#!/bin/bash
# V61w item 3: state machine, edit in normal mode, leaving the tool / cancel / NLA / undo, saved files opened without the add-on
cd $PUPPET_WORK/window/v6_3/tests; D=$PUPPET_WORK/window/v6_3/tests/p61
for k in steps tentacle; do B=$([ $k = steps ] && echo biped_steps || echo tentacle_wall)
  P61_SCENE=$k bash run60.sh p61_st_$k ../scenes/$B.blend $D/t3b_state.py
  P61_SCENE=$k bash run60.sh p61_ed_$k ../scenes/$B.blend $D/t3c_edit.py
  P61_SCENE=$k KEEP=1 bash run60.sh p61_mi_$k ../scenes/$B.blend $D/t3d_misc.py
done
P61_SCENE=sparse_plain bash run60.sh p61_mi_sparse rigs/plain_A.blend $D/t3d_misc.py
for k in steps tentacle sparse; do
  bash -c "export PYTHONDONTWRITEBYTECODE=1; mkdir -p tmp/p61_open_$k/ures; BLENDER_USER_RESOURCES=tmp/p61_open_$k/ures '$BFORARTISTS/bin/bforartists.exe' -b --factory-startup -t 1 --python-exit-code 1 --python $D/t3e_open.py -- out/p61_open_$k out/p61_mi_$k > logs/p61_open_$k.log 2>&1"; rm -rf tmp/p61_open_$k
done
grep -h "ST_RESULT\|MI_RESULT\|ED_RESULT\|OP_RESULT" logs/p61_st_*.log logs/p61_ed_*.log logs/p61_mi_*.log logs/p61_open_*.log
