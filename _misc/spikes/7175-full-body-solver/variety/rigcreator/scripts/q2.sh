#!/bin/bash
V=$PUPPET_WORK/variety/rigcreator; cd $V
export MAPFILE=$V/maps/rc_read.json
S=$V/scripts/rvc2.py
( ./scripts/rb.sh w2 $S rigcreator $V/results/w2 revisit,relmove,cross tag=w2 ) &
( ./scripts/rb.sh fade $S rigcreator $V/results/fade fade tag=fade ) &
( ./scripts/rb.sh harm $S rigcreator $V/results/harm harm,toggle tag=harm ) &
wait
( ./scripts/rb.sh car_rigid $S rigcreator $V/results/carry carry carry=rigid tag=rigid ) &
( ./scripts/rb.sh car_hang $S rigcreator $V/results/carry carry carry=hang tag=hang ) &
( ./scripts/rb.sh car_room $S rigcreator $V/results/carry carry carry=room tag=room ) &
wait
echo ALLDONE
