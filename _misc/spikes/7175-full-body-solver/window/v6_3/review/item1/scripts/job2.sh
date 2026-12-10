#!/bin/bash
# job.sh <variant A|B|C> <kind> <ortho 0|1> <script> <tag>   A = delivered code, v6.2 mapping; B = delivered code, v6.3 mapping; C = patched code (code_dev -> code), v6.3 mapping
cd $PUPPET_WORK/window/v6_3/review/item1
V=$1; k=$2; o=$3; sc=$4; tag=$5; [ -n "$6" ] && export $(echo "$6" | tr ";" " ")
case $k in plain) R=$PUPPET_WORK/window/v6_3/tests/rigs/plain_A.blend;; rigify) R=$PUPPET_WORK/window/v6_3/tests/rigs/rigify__biped_light.blend;; tentacle) R=$PUPPET_WORK/window/v6_3/scenes/tentacle_wall.blend;; esac
case $V in A) CODE=$PUPPET_WORK/window/v6_3/review/item1/code_orig; M=old;; B) CODE=$PUPPET_WORK/window/v6_3/review/item1/code_orig; M=new;; C) CODE=$PUPPET_WORK/window/v6_3/review/item1/code_dev; M=new;; D) CODE=$PUPPET_WORK/window/v6_3/review/item1/code_dev; M=old;; E) CODE=$PUPPET_WORK/window/v6_3/review/item1/code_orig; M=env;; F) CODE=$PUPPET_WORK/window/v6_3/review/item1/code_dev; M=env;; H) CODE=$PUPPET_WORK/window/v6_3/review/code_patch_full; M=new;; I) CODE=$PUPPET_WORK/window/v6_3/review/code_patch_full; M=env;; G) CODE=$PUPPET_WORK/window/v6_2/code; M=env;; esac
export CODE; P_KIND=$k P_MAP=$M P_ORTHO=$o bash scripts/run1.sh ${tag} $R $PUPPET_WORK/window/v6_3/review/item1/scripts/$sc
