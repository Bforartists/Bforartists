#!/bin/bash
# sequential, nothing else of mine running: the 16 tasks (+T17) x 2 routes through the window loop
cd $PUPPET_WORK/variety/cloudrig
V=$PUPPET_WORK/variety/cloudrig; S=$V/scripts/rvw_cr.py; O=$V/results/tasks; M=$V/maps
bash scripts/run.sh t_fk     rig/cloudrig__biped_light_FK.blend     $S cloudrig $O tasks t17=1 tag=fk_LIKOR     map=$M/cloudrig__biped_light__LIKOR.json mode=fk
bash scripts/run.sh t_stored rig/cloudrig__biped_light_stored.blend $S cloudrig $O tasks t17=1 tag=stored_LIKOR map=$M/cloudrig__biped_light__LIKOR.json mode=keep
bash scripts/run.sh t_rigify $PUPPET_WORK/kit/v5_3/review/rigs/rigify_light.blend $S rigify $O tasks t17=1 tag=fk_rigify mode=fk
bash scripts/run.sh t_weak   rig/cloudrig__biped_light_stored.blend $S cloudrig $O tasks t17=1 tag=stored_Tweak  map=$M/cloudrig__biped_light__T_weak.json mode=keep
echo WAVE1_DONE
