#!/bin/bash
# solo timing run: one process at a time
cd $PUPPET_WORK/variety/tube
Sd=$(pwd)/scripts
for s in T12 SN C2 C1 C3 C4; do bash run.sh tasks_$s rig/$s.blend $Sd/t_tasks.py $s tag=base; done
echo ALLDONE
