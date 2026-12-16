#!/bin/bash
# RV66 reviewer: rl.sh <label> <code dir> <tests> [VAR=val ...] [-- k=v ...]
#   runs review/scripts/rp_l.py (copy of the solver builder's harness, sim clock) on plain AND Rigify in sequence (SEQ=1) or in parallel (default)
#   output review/out/rl/<label>/r_<rig>_v53_<rig>.json ; env vars before "--", harness options after. Nothing set = solver OFF
R=$PUPPET_WORK/window/v6_6/review; RIGS=$PUPPET_WORK/window/v6_6/soft_limits_work/rigs
LB=$1; KIT=$2; TS=$3; shift 3
for v in $(env | grep -o '^PUPPET_[A-Z0-9_]*'); do unset $v; done
OPTS=(); mode=e
for kv in "$@"; do if [ "$kv" == "--" ]; then mode=o; continue; fi; if [ $mode == e ]; then export "$kv"; else OPTS+=("$kv"); fi; done
one() {
  RG=$1; O=$R/out/rl/$LB; mkdir -p $O $R/logs
  if [ $RG == plain ]; then BL=$RIGS/plain_A.blend; MA=""; IT=1.7; else BL=$RIGS/rigify__biped_light.blend; MA="map=$KIT/maps/rigify__biped_light__readorg.json"; IT=1.15; fi
  TG=rl_${LB}_$RG; T=$R/kit/tmp/$TG; rm -rf $T; mkdir -p $T/ures; cp $BL $T/rig.blend
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$T/ures TEMP=$T TMP=$T PUPPET_CODE=$KIT \
  "$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $T/rig.blend --python-exit-code 1 --python $R/scripts/rp_l.py -- $RG $O $TS mode=fk t17=1 tag=$RG clock=sim itms=$IT ovms=0 wbms=2.0 $MA "${OPTS[@]}" > $R/logs/$TG.log 2>&1
  echo "exit $? $TG"; rm -rf $T
}
if [ "$SEQ" == "1" ]; then one plain; one rigify; else one plain & one rigify & wait; fi
