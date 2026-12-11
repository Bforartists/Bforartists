#!/bin/bash
# REVIEW v6: trunk_rv.py on the bipeds: v5.3 (waist, knee only: no grab API), v6, patch, v6 with the bow map option
source $PUPPET_WORK/window/v6_0/review/kit/scripts/rigs.sh
mkdir -p $RV/out/trunk
for RG in ${RIGS:-plain rigify arp mixamo cloudrig}; do
  MA=""; [ "${MP[$RG]}" != "-" ] && MA="map=${MP[$RG]}"
  ( bash $RV/scripts/rr.sh tr53_$RG ${BL[$RG]} v53 $RV/scripts/trunk_rv.py ${KD[$RG]} $RV/out/trunk/${RG}_v53.json mode=${MD[$RG]} $MA only=W,K
    bash $RV/scripts/rr.sh tr6_$RG ${BL[$RG]} v6 $RV/scripts/trunk_rv.py ${KD[$RG]} $RV/out/trunk/${RG}_v6.json mode=${MD[$RG]} $MA
    bash $RV/scripts/rr.sh trp_$RG ${BL[$RG]} patch $RV/scripts/trunk_rv.py ${KD[$RG]} $RV/out/trunk/${RG}_patch.json mode=${MD[$RG]} $MA
    bash $RV/scripts/rr.sh trbow_$RG ${BL[$RG]} v6 $RV/scripts/trunk_rv.py ${KD[$RG]} $RV/out/trunk/${RG}_v6bow.json mode=${MD[$RG]} $MA only=W bow=1 ) &
done
wait; echo TRUNK_DONE
