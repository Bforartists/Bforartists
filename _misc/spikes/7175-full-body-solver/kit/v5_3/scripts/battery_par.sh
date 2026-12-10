#!/bin/bash
# parallel battery (pose numbers; timings from the solo battery): usage battery_par.sh <label> <v52|v53>  -> out/par_<label>/
S=$PUPPET_WORK/kit/v5_3; cd $S/scripts; L=$1; V=$2; O=$S/out/par_$L; mkdir -p $O
J=$O/jobs.txt; : > $J
for K in plain rigify; do
  echo "bash rr.sh ${L}_set_$K $K $V $S/scripts/rv53r.py $O settle,harm52 tag=set" >> $J
  echo "bash rr.sh ${L}_tog_$K $K $V $S/scripts/rv53r.py $O toggles tag=tog" >> $J
  echo "bash rr.sh ${L}_misc_$K $K $V $S/scripts/rv53r.py $O pinoff,limbmid,overshoot tag=misc" >> $J
  echo "bash rr.sh ${L}_fee_$K $K $V $S/scripts/rv51.py $O feel,revisit,cross tag=fee" >> $J
  echo "bash rr.sh ${L}_rvp_$K $K $V $S/scripts/rvp.py $O harm tag=rvp" >> $J
done
if [ $V = v53 ]; then for K in plain rigify; do
  echo "bash rr.sh ${L}_os_$K $K $V $S/scripts/rv53r.py $O oldstep,relcap tag=os" >> $J
  echo "bash rr.sh ${L}_hips_$K $K $V $S/scripts/rv53r.py $O hips extra=$S/scripts/x_hips.py tag=hips" >> $J
done; fi
cat $J | xargs -P 10 -I{} bash -c "{}"
echo par_done $L
