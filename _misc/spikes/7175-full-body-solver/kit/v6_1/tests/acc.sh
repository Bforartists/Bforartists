#!/bin/bash
# acc.sh <label> <kit> <rig...>: acc.py (hand-made pose acceptance) -> results/acc/<rig>_<label>.json
source $PUPPET_WORK/kit/v6_1/tests/rigs.sh
LB=$1; KIT=$2; shift 2
for RG in "$@"; do MA=""; [ "${MP[$RG]}" != "-" ] && MA="map=${MP[$RG]}"
 bash $RV/tests/rr.sh acc_${LB}_$RG ${BL[$RG]} $KIT $RV/tests/acc.py ${KD[$RG]} $RV/results/acc/${RG}_$LB.json mode=${MD[$RG]} $MA > /dev/null & done; wait
