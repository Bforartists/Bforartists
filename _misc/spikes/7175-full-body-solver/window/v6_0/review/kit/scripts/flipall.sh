#!/bin/bash
# flipall.sh <label> <guards> <rigs...> [k=v]: the flip sweep of flip.py
source $PUPPET_WORK/window/v6_0/review/kit/scripts/rigs.sh
LB=$1; GD=$2; shift 2; mkdir -p $RV/out/flip
RIGS=(); while [ $# -gt 0 ] && [[ "$1" != *=* ]]; do RIGS+=($1); shift; done
for RG in ${RIGS[@]}; do local_MA=""; [ "${MP[$RG]}" != "-" ] && local_MA="map=${MP[$RG]}"
  bash $RV/scripts/rr.sh ${LB}_$RG ${BL[$RG]} v61 $RV/scripts/flip.py ${KD[$RG]} $RV/out/flip/${LB}_$RG.json mode=${MD[$RG]} $local_MA guards=$GD "$@" & done
wait
