#!/bin/bash
# trunk_all.sh <label> <code dir> [rigs...] : t_trunk6.py (waist, twist, grab point) on the biped rigs
source $PUPPET_WORK/kit/v6/tests/rigs6.sh
V=$PUPPET_WORK/kit/v6; L=$1; CD=$2; shift 2; RIGS=${@:-plain rigify arp mixamo cloudrig rigcreator}
mkdir -p $V/results/trunk
for RG in $RIGS; do
  MAPARG=""; [ "${MP[$RG]}" != "-" ] && MAPARG="map=${MP[$RG]}"
  bash $V/tests/run6.sh trunk_${L}_$RG ${BL[$RG]} $CD $V/tests/t_trunk6.py ${KD[$RG]} $V/results/trunk/${RG}_$L.json mode=${MD[$RG]} $MAPARG $EXTRA
done
