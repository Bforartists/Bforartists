#!/bin/bash
# usage: run.sh <v3|v4|v4L> <tag> <script.py> [args...]
# One headless Bforartists on a copy of the Rigify light biped. Own user resources and temp under review/.
RV=$PUPPET_WORK/kit/v4/review
VER=$1; TAG=$2; S=$3; shift 3
case $VER in
  v3) CODE=$PUPPET_WORK/puppet-round/v3_kit/code ;;
  v4|v4L|v4z) CODE=$PUPPET_WORK/kit/v4/code ;;
esac
export PUPPET_CODE=$CODE PUPPET_VER=$VER PYTHONDONTWRITEBYTECODE=1
[ "$VER" = "v4L" ] && export PUPPET_LIVE_LENGTHS=1
export BLENDER_USER_RESOURCES=$RV/userres_$TAG
export TEMP=$RV/tmp TMP=$RV/tmp
mkdir -p "$BLENDER_USER_RESOURCES"
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 "$RV/tmp/rig_copy.blend" --python-exit-code 1 --python "$S" -- "$@" > "$RV/logs/${TAG}_${VER}${PUPPET_DIAG:+_$PUPPET_DIAG}.log" 2>&1
echo "exit $? $TAG $VER"
