#!/bin/bash
# chk.sh <label> <kit> : check_map.py on the maps, results/chk/<label>_<map>/check_map.json
W=$PUPPET_WORK/puppet-round; RV=$W/v6_1; LB=$1; KIT=$2
run() { tag=$1; blend=$2; map=$3; mkdir -p $RV/results/chk/${LB}_$tag/t; bash $RV/tests/rr.sh chk_${LB}_$tag $blend $KIT $RV/code/run_headless.py check $map $RV/results/chk/${LB}_$tag $RV/results/chk/${LB}_$tag/t > /dev/null & }
RF=$PUPPET_RIGS/rigify__biped_light.blend
run rigify_def $RF $RV/code/maps/rigify__biped_light.json
run rigify_readorg $RF $RV/code/maps/rigify__biped_light__readorg.json
RC=$W/variety/rigcreator
run rc_read $RC/rig/rigcreator__biped_light.blend $RC/maps/rc_read.json
run rc_spine1 $RC/rig/rigcreator__biped_light.blend $RC/maps/rc_spine1.json
run rc_fixspine $RC/rig/rigcreator__biped_light.blend $RC/maps/rc_fixspine.json
run rc_deformread $RC/rig/rigcreator__biped_light.blend $W/v6/review/auto_check/out/maps/rc_deformread.json
run arp $W/variety/arp/rig/arp_light_fk.blend $W/variety/arp/maps/arp_light_fk_ankle80.json
run mixamo $W/variety/mixamo/rig/mixamo__biped_light_IKstored_original.blend $W/variety/mixamo/maps/mixamo_puppet.json
CR=$W/variety/cloudrig
run cloudrig_LIKORch_tw $CR/rig/cloudrig__biped_light_stored.blend $CR/maps/cloudrig__biped_light__LIKORch_tw.json
run cloudrig_LIKOR $CR/rig/cloudrig__biped_light_stored.blend $CR/maps/cloudrig__biped_light__LIKOR.json
run cloudrig_LIKORfix $CR/rig/cloudrig__biped_light_stored.blend $CR/maps/cloudrig__biped_light__LIKORfix.json
wait
