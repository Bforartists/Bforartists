#!/bin/bash
# RV64: the builder's p64 battery and the v6.3 pie scripts on CODEDIR (each on a COPY of the blend); outputs review/out/<LABEL>_*
W=$PUPPET_WORK/window/v6_4; RV=$W/review; T=$W/tests; C=$1; L=$2; unset PUPPET_RMB
r() { bash $RV/scripts/run1.sh "$C" "$@"; }
P64_KIND=steps r ${L}_ctx_steps $W/scenes/biped_steps.blend $T/p64/t_ctx.py &
P64_KIND=tentacle r ${L}_ctx_tentacle $W/scenes/tentacle_wall.blend $T/p64/t_ctx.py &
r ${L}_panel $W/scenes/biped_steps.blend $T/p64/t_panel_km.py &
RV_KIND=steps r ${L}_rv64_steps $W/scenes/biped_steps.blend $RV/scripts/t_rv64.py &
RV_KIND=tentacle r ${L}_rv64_tentacle $W/scenes/tentacle_wall.blend $RV/scripts/t_rv64.py &
wait
for k in plain rigify tentacle; do R=$T/rigs/plain_A.blend; [ $k = rigify ] && R=$T/rigs/rigify__biped_light.blend; [ $k = tentacle ] && R=$W/scenes/tentacle_wall.blend
  PUPPET_RMB=pie P61_KIND=$k r ${L}_pie_$k $R $T/p61/t2_pie.py & done
PUPPET_RMB=pie r ${L}_pie63 $W/scenes/biped_steps.blend $T/p63/pie63.py &
wait; echo P64DONE
