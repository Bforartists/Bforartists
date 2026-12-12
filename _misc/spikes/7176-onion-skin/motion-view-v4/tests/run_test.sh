#!/bin/bash
# usage: run_test.sh <test file name without .py> <biped|rigify|tentacle> [extra args]
V1="$(cd "$(dirname "$0")/.." && pwd)"
EXE="${BFA_EXE:-$BFORARTISTS/bin/bforartists.exe}"
case "$2" in
  biped) SC="$V1/scenes/biped_walk.blend";;
  rigify) SC="$V1/scenes/rigify_arm_swing.blend";;
  tentacle) SC="$V1/scenes/tentacle_wall.blend";;
  cube) SC="";;
esac
"$EXE" -b --factory-startup ${SC:+"$SC"} --python "$V1/tests/$1.py" -- "$2" "${@:3}" 2>&1 | grep -v -E "^(Blender|Read|$)|blend  |scripts disabled" > "$V1/tests/out/${1}_$2.log"
grep -E "FAIL|==|Traceback|Error" "$V1/tests/out/${1}_$2.log"
