#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# all headless sets of this folder. usage: headless.sh <tag> [add-on parent folder, default this one]
cd "$(dirname "$0")" || exit 1
W="$(pwd -W)"; TAG="$1"; export RV_ADDON="${2:-$W}"
mkdir -p results/posed "logs/head_$TAG" tmp
for t in t_finish t_tool t_join rh1 t_scale t_undo t_older t_mirror_op h0_register; do
  a=""; [ $t = t_older ] && a=new
  bash run_bfa.sh - tests/$t.py $a > logs/head_$TAG/$t.log 2>&1
  echo "$t exit $? pass $(grep -c 'RES PASS' logs/head_$TAG/$t.log) fail $(grep -c 'RES FAIL' logs/head_$TAG/$t.log) tb $(grep -c Traceback logs/head_$TAG/$t.log)"
done
bash run_bfa.sh - tests/t_same.py final > logs/head_$TAG/t_same.log 2>&1; echo "t_same exit $?"; grep "RES" logs/head_$TAG/t_same.log | tail -3
