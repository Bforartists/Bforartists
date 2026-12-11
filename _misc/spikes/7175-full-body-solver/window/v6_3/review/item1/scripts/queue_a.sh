#!/bin/bash
cd $PUPPET_WORK/window/v6_3/review/item1
rig() { case $1 in plain) echo $PUPPET_WORK/window/v6_3/tests/rigs/plain_A.blend;; rigify) echo $PUPPET_WORK/window/v6_3/tests/rigs/rigify__biped_light.blend;; tentacle) echo $PUPPET_WORK/window/v6_3/scenes/tentacle_wall.blend;; esac; }
export -f rig
job() { k=$1; m=$2; o=$3; sc=$4; tag=$5; P_KIND=$k P_MAP=$m P_ORTHO=$o bash scripts/run1.sh $tag $(rig $k) $PUPPET_WORK/window/v6_3/review/item1/scripts/$sc; }
export -f job
cat scripts/jobs_a.txt | xargs -P 3 -L 1 bash -c 'job $0 $1 $2 $3 $4'
echo QUEUE_A_DONE > logs/queue_a.done
