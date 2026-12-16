#!/bin/bash
# builds the review's held-out shapes headless (out/, dump/), private user/temp folders under review/rr
R="$RIG_WORK/wp_l_quickrig/7301_round2/review"
export BLENDER_USER_RESOURCES="$R/rr/run/user"; export TEMP="$R/rr/tmp"; export TMP="$R/rr/tmp"; export PYTHONDONTWRITEBYTECODE=1
"$BFORARTISTS" -b -Y --factory-startup --python-exit-code 1 --python "$R/heldout3/build_heldout3.py" -- "$@"
