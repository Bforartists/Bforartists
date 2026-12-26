#!/bin/bash
# the ten script-made characters and the 21, with one add-on:  run_num.sh <tag> <folder that holds bfa_rigging>
cd "$(dirname "$0")/.."; export PYTHONDONTWRITEBYTECODE=1; A="$(cd "$2" && pwd -W)"
RV_ADDON="$A" bash run_bfa.sh - hold_script/measure.py $1 > fix/logs/ten_$1.log 2>&1; echo ten $1 $?
ALL="chibi lanky robot gown noalpha tiny_far huge_floor run_left tpose two_piece fingers two_close ape face stick pivot_in h_granny h_kid h_doll h_cheer h_sailor"
RV_TAG=_$1 RV_ADDON="$A" bash run_bfa.sh - check21/m_drop.py $ALL > fix/logs/c21_$1.log 2>&1; echo c21 $1 $?
