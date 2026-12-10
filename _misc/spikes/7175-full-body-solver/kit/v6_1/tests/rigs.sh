#!/bin/bash
# REVIEW v6: the six bipeds (same files and maps as the builder's rigs6.sh; the Rigify map from the kit snapshot, identical in both kits)
W=$PUPPET_WORK/puppet-round; RV=$W/v6_1
declare -A BL MP KD MD
BL[plain]=$PUPPET_WORK/plain-chains/blends/A.blend; MP[plain]=-; KD[plain]=plain; MD[plain]=fk
BL[rigify]=$PUPPET_RIGS/rigify__biped_light.blend; MP[rigify]=$W/v6_1/code/maps/rigify__biped_light__readorg.json; KD[rigify]=rigify; MD[rigify]=fk
BL[arp]=$W/variety/arp/rig/arp_light_fk.blend; MP[arp]=$W/variety/arp/maps/arp_light_fk_ankle80.json; KD[arp]=arp; MD[arp]=keep
BL[mixamo]=$W/variety/mixamo/rig/mixamo__biped_light_IKstored_original.blend; MP[mixamo]=$W/variety/mixamo/maps/mixamo_puppet.json; KD[mixamo]=mixamo; MD[mixamo]=keep
BL[cloudrig]=$W/variety/cloudrig/rig/cloudrig__biped_light_stored.blend; MP[cloudrig]=$W/variety/cloudrig/maps/cloudrig__biped_light__LIKORch_tw.json; KD[cloudrig]=cloudrig; MD[cloudrig]=keep
BL[rigcreator]=$W/variety/rigcreator/rig/rigcreator__biped_light.blend; MP[rigcreator]=$W/variety/rigcreator/maps/rc_read.json; KD[rigcreator]=rigcreator; MD[rigcreator]=keep
BL[mixamofk]=$W/variety/mixamo/rig/mixamo__biped_light_FK.blend; MP[mixamofk]=$W/variety/mixamo/maps/mixamo_puppet.json; KD[mixamofk]=mixamo; MD[mixamofk]=fk
# dh.sh <label> <kit> <rig> <tests> [k=v ...]: the deterministic harness on one rig; results in review/out/<label>/
dh() { local LB=$1 KIT=$2 RG=$3 TS=$4; shift 4; local O=$RV/results/$LB; mkdir -p $O; local MA=""; [ "${MP[$RG]}" != "-" ] && MA="map=${MP[$RG]}"
  bash $RV/tests/rr.sh ${LB}_$RG ${BL[$RG]} $KIT $RV/tests/dh.py ${KD[$RG]} $O $TS mode=${MD[$RG]} t17=1 tag=$RG $MA "$@"; }
