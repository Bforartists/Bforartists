#!/bin/bash
# tc.sh <label> <kit> <rig> cases=a:side:hips:150,...   -> results/trunk/<rig>_<label>.json  (tw_cases.py)
source $PUPPET_WORK/kit/v6_1/tests/rigs.sh
LB=$1; KIT=$2; RG=$3; shift 3
MA=""; [ "${MP[$RG]}" != "-" ] && MA="map=${MP[$RG]}"
bash $RV/tests/rr.sh tc_${LB}_$RG ${BL[$RG]} $KIT $RV/tests/tw_cases.py ${KD[$RG]} $RV/results/trunk/${RG}_${LB}.json mode=${MD[$RG]} $MA "$@"
