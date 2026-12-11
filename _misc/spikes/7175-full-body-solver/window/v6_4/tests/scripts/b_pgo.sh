#!/bin/bash
# b_pgo.sh <tag> <plain|rigify|tube> <script.py> [args]: the Feature B patch (review/code_patch_b/code) on a copy of the rig, raw output into review/out/b_patch
W=$PUPPET_WORK/window/v6_4; TG=$1; K=$2; SC=$3; shift 3
case $K in plain) RF=$W/tests/rigs/plain_A.blend;; rigify) RF=$W/tests/rigs/rigify__biped_light.blend;; tube) RF=$PUPPET_WORK/variety/tube/rig/T12.blend;; esac
mkdir -p $W/review/out/b_patch
bash $W/review/scripts/rr.sh $TG "$RF" $W/review/scripts/$SC $W/review/code_patch_b/code $K $W/review/out/b_patch $TG "$@"
