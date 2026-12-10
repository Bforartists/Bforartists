#!/bin/bash
# wave 1: rig-level tests on the Rigify light biped, v3 and v4 side by side (same v4/code/rig_tests.py and same starts; only PUPPET_CODE differs).
# v4L = v4 code with the optional live lengths switched on (PUPPET_LIVE_LENGTHS=1)
cd $PUPPET_WORK/kit/v4
for v in v3 v4; do
  ./run_t.sh $v touch touch &
  ./run_t.sh $v pinned pinned &
done
wait
PUPPET_LIVE_LENGTHS=1 PREFIX=v4L ./run_t.sh v4 touch touch &
PUPPET_LIVE_LENGTHS=1 PREFIX=v4L ./run_t.sh v4 pinned pinned &
for v in v3 v4; do ./run_t.sh $v keep keep & done
wait
echo wave1 done
