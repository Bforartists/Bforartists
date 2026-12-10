#!/bin/bash
# var.sh <v61|patch> <name> <launch.json> <blend>
REG=$PUPPET_WORK/window/v6_2/review/reg; W=$PUPPET_WORK/window/v6_2
CODE=$1; N=$2; LJ=$3; BL=$4; TAG=var_${CODE}_$N
if [ "$CODE" = patch ]; then export PUPPET_CODE=$W/review/code_patch_full; else export PUPPET_CODE=$W/code; fi
U=$REG/tmp/$TAG; rm -rf $U $REG/out/$TAG; mkdir -p $U/ures $REG/out/$TAG
cp "$BL" $U/rig.blend
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U/ures TEMP=$U TMP=$U
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $U/rig.blend --python-exit-code 1 --python $REG/scripts/var.py -- $REG/out/$TAG "$LJ" $CODE > $REG/logs/$TAG.log 2>&1
echo "exit $? $TAG ($PUPPET_CODE)"; grep -m1 "^RV code\|CODE" $REG/logs/$TAG.log >/dev/null
rm -rf $U
