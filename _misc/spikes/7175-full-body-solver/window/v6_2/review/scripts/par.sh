#!/bin/bash
# REVIEW v6.2: par.sh <jobs file> [N parallel]   each line: <tag> <code: delivered|proto|patch> <rule> <blend> <script> [args...]; runs run.sh with PUPPET_CODE / PUPPET_RV62_RULE set, N at a time
RV=$PUPPET_WORK/window/v6_2/review
N=${2:-4}
run_one() {
  tag=$1; code=$2; rule=$3; bl=$4; sc=$5; shift 5
  case $code in delivered) CD=$PUPPET_WORK/window/v6_2/code;; proto) CD=$RV/proto;; patch) CD=$RV/code_patch_full;; *) CD=$code;; esac
  PUPPET_CODE=$CD PUPPET_RV62_RULE=$rule bash $RV/scripts/run.sh $tag $bl $sc "$@"
}
while read -r line; do
  [ -z "$line" ] && continue; case "$line" in \#*) continue;; esac
  while [ $(jobs -r | wc -l) -ge $N ]; do sleep 1; done
  run_one $line &
done < "$1"
wait
