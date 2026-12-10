#!/bin/bash
# REVIEW v6: trunk_rv.py on the bipeds: v5.3 (waist, knee only: no grab API), v6, patch, v6 with the bow map option
source $PUPPET_WORK/kit/v6_1/tests/rigs.sh
mkdir -p $RV/results/trunk
for RG in ${RIGS:-plain rigify arp mixamo cloudrig}; do
  MA=""; [ "${MP[$RG]}" != "-" ] && MA="map=${MP[$RG]}"
  ( bash $RV/tests/rr.sh tr53_$RG ${BL[$RG]} v53 $RV/tests/trunk_rv.py ${KD[$RG]} $RV/results/trunk/${RG}_v53.json mode=${MD[$RG]} $MA only=W,K
    bash $RV/tests/rr.sh tr6_$RG ${BL[$RG]} v6 $RV/tests/trunk_rv.py ${KD[$RG]} $RV/results/trunk/${RG}_v6.json mode=${MD[$RG]} $MA
    bash $RV/tests/rr.sh trp_$RG ${BL[$RG]} patch $RV/tests/trunk_rv.py ${KD[$RG]} $RV/results/trunk/${RG}_patch.json mode=${MD[$RG]} $MA
    bash $RV/tests/rr.sh trbow_$RG ${BL[$RG]} v6 $RV/tests/trunk_rv.py ${KD[$RG]} $RV/results/trunk/${RG}_v6bow.json mode=${MD[$RG]} $MA only=W bow=1 ) &
done
wait; echo TRUNK_DONE
