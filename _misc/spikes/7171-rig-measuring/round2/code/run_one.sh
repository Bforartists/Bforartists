#!/bin/bash
# usage: code/run_one.sh <id> [tag]   e.g. code/run_one.sh rigify__biped_light mF   (run from the work folder or anywhere)
W="$(cd "$(dirname "$0")/.." && pwd)"   # work folder = parent of code/
ID=$1; TAG=${2:-mF}
mkdir -p $W/tmp $W/logs $W/userres/$ID
export TEMP=$W/tmp TMP=$W/tmp BLENDER_USER_RESOURCES=$W/userres/$ID
S=$(date +%s.%N)
"${BFORARTISTS_EXE:?set to the bforartists executable}" -b --factory-startup "${RIGS_DIR:?set to the folder with the split rig files}/$ID.blend" --python "$W/code/run_master.py" --python-exit-code 1 -- $ID $TAG "${@:3}" > $W/logs/${TAG}_$ID.log 2>&1
echo "exit $? wall_s $(( $(date +%s) - ${S%.*} ))" | tee -a $W/logs/${TAG}_$ID.log
tail -3 $W/logs/${TAG}_$ID.log
