#!/bin/bash
# sequential, solo: do-no-harm, carry modes, revisit / release-while-moving, elbow cross, and the tasks again with the improved map LIKORc
cd $PUPPET_WORK/variety/cloudrig
V=$PUPPET_WORK/variety/cloudrig; S=$V/scripts/rvw_cr.py; O=$V/results; M=$V/maps
FKB=rig/cloudrig__biped_light_FK.blend; STB=rig/cloudrig__biped_light_stored.blend
for st in stored fk; do
  if [ $st = fk ]; then B=$FKB; MODE=fk; else B=$STB; MODE=keep; fi
  bash scripts/run.sh h_$st   $B $S cloudrig $O/harm  harm   tag=${st}_LIKOR map=$M/cloudrig__biped_light__LIKOR.json mode=$MODE
  bash scripts/run.sh tg_$st  $B $S cloudrig $O/harm  toggle tag=${st}_LIKOR map=$M/cloudrig__biped_light__LIKOR.json mode=$MODE
  for cm in rigid hang room; do
    bash scripts/run.sh c_${st}_$cm $B $S cloudrig $O/carry carry carry=$cm tag=${st}_LIKOR_$cm map=$M/cloudrig__biped_light__LIKOR.json mode=$MODE
  done
  bash scripts/run.sh rv_$st  $B $S cloudrig $O/feel revisit,relmove,cross tag=${st}_LIKOR map=$M/cloudrig__biped_light__LIKOR.json mode=$MODE
done
bash scripts/run.sh t_fk_c     $FKB $S cloudrig $O/tasks tasks t17=1 tag=fk_LIKORc     map=$M/cloudrig__biped_light__LIKORc.json mode=fk
bash scripts/run.sh t_stored_c $STB $S cloudrig $O/tasks tasks t17=1 tag=stored_LIKORc map=$M/cloudrig__biped_light__LIKORc.json mode=keep
echo WAVE2_DONE
