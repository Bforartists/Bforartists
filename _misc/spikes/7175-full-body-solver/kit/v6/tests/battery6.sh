#!/bin/bash
# battery6.sh <label> <code dir> <rig> <tests> [extra k=v ...] : the biped battery (h6.py) on one rig with one kit; results in v6/results/<label>/
source $PUPPET_WORK/kit/v6/tests/rigs6.sh
V=$PUPPET_WORK/kit/v6
LB=$1; CD=$2; RG=$3; TS=$4; shift 4
OUTD=$V/results/$LB; mkdir -p $OUTD
MAPARG=""; [ "${MP[$RG]}" != "-" ] && MAPARG="map=${MP[$RG]}"
bash $V/tests/run6.sh ${LB}_$RG ${BL[$RG]} $CD $V/tests/h6.py ${KD[$RG]} $OUTD $TS mode=${MD[$RG]} t17=1 tag=$RG $MAPARG "$@"
