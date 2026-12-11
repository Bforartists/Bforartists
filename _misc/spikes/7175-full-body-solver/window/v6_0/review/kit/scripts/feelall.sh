#!/bin/bash
# feelall.sh <label> <only> [env...]: feel cases on v6.1 for the four rigs (2 at a time)
source $PUPPET_WORK/window/v6_0/review/kit/scripts/rigs.sh
LB=$1; ON=$2; KIT=${3:-v61}; mkdir -p $RV/out/feel
run1() { local RG=$1; local MA=""; [ "${MP[$RG]}" != "-" ] && MA="map=${MP[$RG]}"
  bash $RV/scripts/rr.sh ${LB}_$RG ${BL[$RG]} $KIT $RV/scripts/feel.py ${KD[$RG]} $RV/out/feel/${LB}_$RG.json mode=${MD[$RG]} $MA only=$ON; }
run1 plain & run1 rigify & wait
run1 mixamo & run1 cloudrig & wait
