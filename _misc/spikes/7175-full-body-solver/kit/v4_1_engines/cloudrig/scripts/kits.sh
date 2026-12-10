#!/bin/bash
# usage: kits.sh <lane>   runs the frozen kits (v4.1 and v3) on the three maps, two lanes
W=$PUPPET_WORK/kit/v4_1_engines/cloudrig
C4=$PUPPET_WORK/kit/v4_1/code; C3=$PUPPET_WORK/puppet-round/v3_kit/code
RIG=$W/rig/rig_copy.blend
k() { # k <code> <map> <dir>
  $1/run_kit.sh $RIG $W/maps/cloudrig__biped_light__$2.json $W/$3 3 > $W/logs/kit_$3.log 2>&1; echo "kit exit $? $3"; }
if [ "$1" = A ]; then k $C4 T kit_v4_1_T; k $C4 LIKOR kit_v4_1_LIKOR; k $C3 T kit_v3_T; fi
if [ "$1" = B ]; then k $C4 LIKO kit_v4_1_LIKO; k $C3 LIKO kit_v3_LIKO; fi
