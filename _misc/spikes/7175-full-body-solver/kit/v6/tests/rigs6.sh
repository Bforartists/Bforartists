#!/bin/bash
# rigs6.sh : defines RIG_<name>=(blend map kind mode); sourced by battery scripts
W=$PUPPET_WORK/puppet-round
declare -A BL MP KD MD
BL[plain]=$PUPPET_WORK/plain-chains/blends/A.blend; MP[plain]=-; KD[plain]=plain; MD[plain]=fk
BL[rigify]=$PUPPET_RIGS/rigify__biped_light.blend; MP[rigify]=$W/v6/code/maps/rigify__biped_light__readorg.json; KD[rigify]=rigify; MD[rigify]=fk
BL[arp]=$W/variety/arp/rig/arp_light_fk.blend; MP[arp]=$W/variety/arp/maps/arp_light_fk_ankle80.json; KD[arp]=arp; MD[arp]=keep
BL[mixamo]=$W/variety/mixamo/rig/mixamo__biped_light_IKstored_original.blend; MP[mixamo]=$W/variety/mixamo/maps/mixamo_puppet.json; KD[mixamo]=mixamo; MD[mixamo]=keep
BL[cloudrig]=$W/variety/cloudrig/rig/cloudrig__biped_light_stored.blend; MP[cloudrig]=$W/variety/cloudrig/maps/cloudrig__biped_light__LIKORch_tw.json; KD[cloudrig]=cloudrig; MD[cloudrig]=keep
BL[rigcreator]=$W/variety/rigcreator/rig/rigcreator__biped_light.blend; MP[rigcreator]=$W/variety/rigcreator/maps/rc_read.json; KD[rigcreator]=rigcreator; MD[rigcreator]=keep
