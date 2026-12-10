#!/bin/bash
# usage: run.sh <v3|v41> <tag> <script-kind: rig|head|inspect|own:<file>> <map name (best|tester)> <test> [options]
# results in results/<tag>/, log in logs/<tag>.log. Headless, -b --factory-startup, own user resources under the work folder.
B=$PUPPET_WORK/puppet-round
W=$B/v4_1_engines/mixamo
export WORK=$W PYTHONDONTWRITEBYTECODE=1
V=$1; TAG=$2; KIND=$3; MAPN=$4; T=$5; shift 5
CODE41=$B/v4_1/code; CODE3=$B/v3/code
if [ "$V" = v3 ]; then export PUPPET_CODE=$CODE3; HC=$CODE3; else export PUPPET_CODE=$CODE41; HC=$CODE41; fi
MAP=$W/maps/mixamo_$MAPN.json; RIG=$W/rig/mixamo__biped_light.blend
mkdir -p $W/results/$TAG $W/tmp/$TAG
export TAG
case $KIND in
 rig) S=$CODE41/rig_tests.py;;          # always the v4.1 test file, the puppet under test comes from PUPPET_CODE
 head) S=$HC/run_headless.py;;
 own:*) S=$W/scripts/${KIND#own:};;
esac
$CODE41/run_bfa.sh $RIG $S $T $MAP $W/results/$TAG $W/tmp/$TAG "$@" > $W/logs/$TAG.log 2>&1
echo "exit $? $TAG"
