#!/bin/bash
# attribution checks: v3, v41, v41 with the same-basis skip off (PUPPET_SAMEB=0), live lengths on, limits opened, tester map
RV=$PUPPET_WORK/kit/v4_1_engines/arp/review
M=$PUPPET_WORK/kit/v4_1_engines/arp/maps
bash $RV/scripts/run.sh v3 m_v3 t_misc.py &
bash $RV/scripts/run.sh v41 m_v41 t_misc.py &
PUPPET_SAMEB=0 bash $RV/scripts/run.sh v41 m_v41_sameb0 t_misc.py &
wait
PUPPET_LIVE_LENGTHS=1 bash $RV/scripts/run.sh v41 m_v41_LL t_misc.py &
PUPPET_DIAG=nolimits bash $RV/scripts/run.sh v41 m_v41_nolim t_misc.py &
PUPPET_MAP=$M/arp__tester.json bash $RV/scripts/run.sh v41 m_v41_tester t_misc.py &
PUPPET_MAP=$M/arp__tester.json bash $RV/scripts/run.sh v3 m_v3_tester t_misc.py &
wait; echo misc done
