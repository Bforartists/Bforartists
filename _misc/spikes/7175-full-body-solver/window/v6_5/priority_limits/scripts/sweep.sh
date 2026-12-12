#!/bin/bash
# K1: sweep.sh "label:VAR=v,VAR=v" ...   runs the configurations in parallel (each 2 processes), then prints their scores against OFF
P=$PUPPET_WORK/window/v6_5/priority_limits
for spec in "$@"; do
  lb=${spec%%:*}; vars=${spec#*:}; envs=(); IFS=',' read -ra kv <<< "$vars"; for x in "${kv[@]}"; do [ -n "$x" ] && envs+=("$x"); done
  ( bash $P/scripts/runk.sh $lb "${envs[@]}" > /dev/null 2>&1 ) &
done
wait
cd $P; for spec in "$@"; do lb=${spec%%:*}; python scripts/k_score.py off $lb | sed "s/^$lb /$lb [${spec#*:}] /"; done
