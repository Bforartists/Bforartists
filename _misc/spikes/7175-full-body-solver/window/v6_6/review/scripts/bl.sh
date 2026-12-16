#!/bin/bash
# RV66 reviewer: bl.sh <code dir> <rig: plain|rigify|tube|<path.blend>> <script.py> <out dir> [VAR=val ...] [-- script args]   one headless Bforartists, own settings folder, env passthrough
R=$PUPPET_WORK/window/v6_6/review; CODE=$1; RG=$2; SC=$3; O=$4; shift 4
for v in $(env | grep -o '^PUPPET_[A-Z0-9_]*'); do unset $v; done
ARGS=(); mode=e
for kv in "$@"; do if [ "$kv" == "--" ]; then mode=o; continue; fi; if [ $mode == e ]; then export "$kv"; else ARGS+=("$kv"); fi; done
case $RG in plain) BL=$R/kit/tests/rigs/plain_A.blend;; rigify) BL=$R/kit/tests/rigs/rigify__biped_light.blend;; tube) BL=$R/kit/tests/rigs/T12.blend;; *) BL=$RG;; esac
TG=bl_$(basename $SC .py)_$(basename $O)_$(basename $BL .blend)_$$; T=$R/kit/tmp/$TG; mkdir -p $T/ures $O; cp "$BL" $T/rig.blend
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$T/ures TEMP=$T TMP=$T PUPPET_CODE=$CODE \
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $T/rig.blend --python-exit-code 1 --python $SC -- "${ARGS[@]}" > $O/$(basename $SC .py)_$(basename $BL .blend).log 2>&1
echo "exit $? $SC $(basename $BL) -> $O"; grep -h "^RV66" $O/$(basename $SC .py)_$(basename $BL .blend).log | cut -c1-1500
rm -rf $T
