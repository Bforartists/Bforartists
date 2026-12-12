#!/bin/bash
# RV65: the builder's t65 and p64 batteries and the v6.4 review's t_rv64 on CODEDIR (each on a COPY of the blend); outputs review/out/<LABEL>_*
W=$PUPPET_WORK/window/v6_5; RV=$W/review; T=$W/tests; C=$1; L=$2; unset PUPPET_RMB
r() { bash $RV/scripts/run1.sh "$C" "$@"; }
r ${L}_t65 $W/scenes/biped_steps.blend $T/p65/t65.py &
P64_KIND=steps r ${L}_ctx_steps $W/scenes/biped_steps.blend $T/p64/t_ctx.py &
P64_KIND=tentacle r ${L}_ctx_tentacle $W/scenes/tentacle_wall.blend $T/p64/t_ctx.py &
r ${L}_panel $W/scenes/biped_steps.blend $T/p64/t_panel_km.py &
RV_KIND=steps r ${L}_rv64_steps $W/scenes/biped_steps.blend $PUPPET_WORK/window/v6_4/review/scripts/t_rv64.py &
RV_KIND=tentacle r ${L}_rv64_tentacle $W/scenes/tentacle_wall.blend $PUPPET_WORK/window/v6_4/review/scripts/t_rv64.py &
wait; echo P65DONE
