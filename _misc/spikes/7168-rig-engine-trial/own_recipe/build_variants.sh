#!/bin/bash
# cost experiments: patches on the driver variant. run from this folder.
P=<work>/own_recipe; S=<rigs>/
cd $P
b(){ # name spec srcfile patch...
  n=$1; spec=$2; src=$3; shift 3
  args=""; for p in "$@"; do args="$args --patch patches/$p.json"; done
  ./run.sh $S/$src.blend $P/build_rig.py --spec specs/$spec.json --switch driver --name "own2 $n" --out $P/blend/variants/$n.blend $args 2>&1 | grep -E "BUILD_REPORT|Error|Trace|line " | cut -c1-700
}
b leg_bendy_tangent leg_single rigify__leg_single leg_bendy_tangent
b leg_bendy_relative leg_single rigify__leg_single leg_bendy_relative
b arm_bendy_tangent arm rigify__biped_light arm_bendy_tangent
b arm_bendy_relative arm rigify__biped_light arm_bendy_relative
b leg_parent_switch leg_single rigify__leg_single leg_parent_switch
b leg_tweaks leg_single rigify__leg_single leg_tweaks
b leg_bendy_parent_switch leg_single rigify__leg_single leg_bendy_tangent leg_parent_switch
