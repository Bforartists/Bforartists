#!/bin/bash
V=$PUPPET_WORK/variety/rigcreator; cd $V
export MAPFILE=$V/maps/rc_read.json
./scripts/rb.sh tasks_read $V/scripts/rvc.py rigcreator $V/results/tasks_read tasks t17=1 tag=read
export MAPFILE=$V/maps/rc_spine1.json
./scripts/rb.sh tasks_base $V/scripts/rvc.py rigcreator $V/results/tasks_base tasks t17=1 tag=base
echo ALLDONE
