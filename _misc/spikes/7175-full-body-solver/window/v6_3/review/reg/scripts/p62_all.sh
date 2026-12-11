#!/bin/bash
# p62_all.sh <CODEDIR> <LABEL> : run_base, run_phases, run_item2, run_extras, run_rt on the code dir
export CODE=$1 LB=$2; . $PUPPET_WORK/window/v6_3/review/reg/scripts/env.sh
bash $BAT/run_base.sh > $LOGS/run_base.out 2>&1 &
bash $BAT/run_phases.sh > $LOGS/run_phases.out 2>&1 &
bash $BAT/run_item2.sh > $LOGS/run_item2_p62.out 2>&1 &
bash $BAT/run_extras.sh > $LOGS/run_extras.out 2>&1 &
wait
bash $BAT/run_rt.sh > $LOGS/run_rt.out 2>&1
echo P62DONE
