#!/bin/bash
cd $PUPPET_WORK/window/v6_3/tests; D=$PUPPET_WORK/window/v6_3/tests/p61
P61_SCENE=sparse_plain KEEP=1 bash run60.sh p61_mi_sparse rigs/plain_A.blend $D/t3d_misc.py
bash -c "export PYTHONDONTWRITEBYTECODE=1; mkdir -p tmp/p61_open_sparse/ures; BLENDER_USER_RESOURCES=tmp/p61_open_sparse/ures '$BFORARTISTS/bin/bforartists.exe' -b --factory-startup -t 1 --python-exit-code 1 --python $D/t3e_open.py -- out/p61_open_sparse out/p61_mi_sparse > logs/p61_open_sparse.log 2>&1"; rm -rf tmp/p61_open_sparse
for k in steps tentacle; do B=$([ $k = steps ] && echo biped_steps || echo tentacle_wall); P61_SCENE=$k bash run60.sh p61_rm_$k ../scenes/$B.blend $D/t3g_remap.py; done
for k in plain rigify tentacle; do R=$([ $k = plain ] && echo rigs/plain_A.blend || ([ $k = rigify ] && echo rigs/rigify__biped_light.blend || echo ../scenes/tentacle_wall.blend)); P61_KIND=$k bash run60.sh p61_ca_$k $R $D/t4c_ctrlalt.py; done
grep -h "MI_RESULT\|OP_RESULT\|CA_RESULT" logs/p61_mi_sparse.log logs/p61_open_sparse.log logs/p61_ca_*.log
