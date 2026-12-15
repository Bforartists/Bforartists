#!/bin/bash
# run_everything.sh - the full record run: all 20 meshes (timed alone), Detail comparison, stability. About 12 minutes.
cd "$(dirname "$0")"
rm -f out/timing*.json
./run_all.sh > tmp/run_all.log 2>&1
for t in "0.2 d020" "0.8 d080" "1.0 d100"; do set -- $t; ./run_bfa.sh run_all.py duck_rubber tree_bare glove_hand teddy_biped octopus --param detail=$1 --tag $2 > /dev/null 2>&1; done
./run_bfa.sh run_stability.py tentacle duck_rubber glove_hand octopus teddy_biped snake_coiled tree_bare > tmp/stab.log 2>&1
echo done > tmp/everything.done
