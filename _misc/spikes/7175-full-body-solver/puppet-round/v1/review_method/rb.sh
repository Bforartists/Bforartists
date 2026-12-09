#!/bin/bash
# usage: rb.sh <blend> <script> [args...]   (review runs; own user resources and temp)
W=<work>/v1/review_method
export BLENDER_USER_RESOURCES=$W/userres
export TEMP=$W/tmp TMP=$W/tmp
B=$1; S=$2; shift 2
"<bforartists>/bin/bforartists.exe" -b --factory-startup "$B" --python-exit-code 1 --python "$S" -- "$@"
