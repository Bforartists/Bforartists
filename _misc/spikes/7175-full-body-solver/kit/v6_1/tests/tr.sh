#!/bin/bash
# tr.sh <label> <kit> <rig> [only=..] [extra k=v]  -> results/trunk/<rig>_<label>.json
source $PUPPET_WORK/kit/v6_1/tests/rigs.sh
LB=$1; KIT=$2; RG=$3; shift 3
MA=""; [ "${MP[$RG]}" != "-" ] && MA="map=${MP[$RG]}"
bash $RV/tests/rr.sh tr_${LB}_$RG ${BL[$RG]} $KIT $RV/tests/trunk_rv.py ${KD[$RG]} $RV/results/trunk/${RG}_${LB}.json mode=${MD[$RG]} $MA "$@"
