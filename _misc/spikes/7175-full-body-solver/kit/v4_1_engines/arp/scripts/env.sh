#!/bin/bash
# common settings for this folder (engine arp)
export V=$PUPPET_WORK/puppet-round
export W=$V/v4_1_engines/arp
export RIG=$PUPPET_RIGS/arp__biped_light.blend
export PYTHONDONTWRITEBYTECODE=1
export BFA="$BFORARTISTS/bin/bforartists.exe"
# run_kit step: rt <ver v3|v41> <tag> <map> <test> [opts]  -> results/<ver>_<mapname>_<tag>/
rt() {
  local ver=$1 tag=$2 map=$3 test=$4; shift 4
  local code=$V/v4_1/code; if [ "$ver" = v3 ]; then export PUPPET_CODE=$V/v3/code; else export PUPPET_CODE=$V/v4_1/code; fi
  local N=${ver}_${tag}; mkdir -p $W/results/$N $W/tmp/$N
  BLENDER_USER_RESOURCES=$W/userres_$N TEMP=$W/tmp TMP=$W/tmp "$BFA" -b --factory-startup -t 1 "$RIG" --python-exit-code 1 --python ${RTPY:-$code/rig_tests.py} -- $test $W/maps/$map.json $W/results/$N $W/tmp/$N "$@" > $W/logs/$N.log 2>&1
  echo "exit $? $N"
}
