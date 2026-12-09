#!/bin/bash
# usage: bash code/run_set.sh <tag> <id> [<id> ...]    runs the frozen measurer on each file in turn (one Blender per file), then prints the summary line
W="$(cd "$(dirname "$0")/.." && pwd)"   # work folder = parent of code/
TAG=$1; shift
for ID in "$@"; do
  bash $W/code/run_one.sh $ID $TAG > /dev/null 2>&1
  echo "$ID: $(grep -E '^DONE' $W/logs/${TAG}_$ID.log || echo 'NO DONE LINE - see logs/'${TAG}_$ID.log)"
  grep -E '^rig ' $W/logs/${TAG}_$ID.log | head -1
done
