#!/bin/bash
# gr.sh <CODEDIR> <LABEL> : graceful switch: env off / TUNING only / TUNING+GRACEFUL / GRACEFUL only
REG=$PUPPET_WORK/window/v6_3/review/reg; P=$PUPPET_WORK/window/v6_3/tests/rigs/plain_A.blend
unset PUPPET_TUNING PUPPET_GRACEFUL
bash $REG/scripts/run1.sh $1 $2 gr_none $P $REG/scripts/gr.py
PUPPET_TUNING=1 bash $REG/scripts/run1.sh $1 $2 gr_tuning_only $P $REG/scripts/gr.py
PUPPET_TUNING=1 PUPPET_GRACEFUL=1 bash $REG/scripts/run1.sh $1 $2 gr_both $P $REG/scripts/gr.py
PUPPET_GRACEFUL=1 bash $REG/scripts/run1.sh $1 $2 gr_graceful_only $P $REG/scripts/gr.py
grep -h "^GR" $REG/logs/$2/gr_*.log
