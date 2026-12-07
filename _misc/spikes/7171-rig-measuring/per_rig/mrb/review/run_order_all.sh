#!/bin/bash
cd /d/bfa_spikes_work/7171-measure/per_rig/mrb/review
for k in doll mixamo bm_jack bm_jill cartoon sky rigify; do for m in rev settle; do
  TMO=1500 ./bf.sh ord_${m}_$k code/order_test.py $k $m; grep SUMMARY logs/ord_${m}_$k.out.txt; done; done
echo ALLDONE
