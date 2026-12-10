#!/bin/bash
# REVIEW v6: battery.sh <label> <kit> <mode: bud|full|real> [rigs...] [-- k=v ...]
# bud  = deterministic, budgeted: simulated clock, 1 GN iteration = the measured cost on this machine (plain 1.7 ms, control rigs 1.15 ms), write-back round 2 ms
# full = deterministic, unbudgeted: every step solved to the end (iteration cost 0.001 ms)
# real = the builder's window pattern on the wall clock (run alone)
source $PUPPET_WORK/window/v6_0/review/kit/scripts/rigs.sh
LB=$1; KIT=$2; MO=$3; shift 3
RIGS=(); while [ $# -gt 0 ] && [ "$1" != "--" ]; do RIGS+=($1); shift; done; [ "$1" == "--" ] && shift
[ ${#RIGS[@]} -eq 0 ] && RIGS=(plain rigify arp mixamo cloudrig rigcreator)
for RG in ${RIGS[@]}; do
  IT=1.15; [ $RG == plain ] && IT=1.7
  case $MO in bud) CK="clock=sim itms=$IT ovms=0 wbms=2.0";; full) CK="clock=sim itms=0.001 ovms=0 wbms=2.0";; real) CK="clock=real";; esac
  if [ $MO == real ]; then dh $LB $KIT $RG tasks,harm $CK "$@"; else dh $LB $KIT $RG tasks $CK "$@" & fi
done
wait
