#!/bin/bash
# T1 on every body, both aims. results/t1_<subject>_<aim>.json, logs/t1_<subject>_<aim>.log
cd "$(dirname "$0")/.."
for s in light heavy body_female_stylized body_male_stylized; do
  f=blend/mesh__$s.blend; [ $s = light -o $s = heavy ] && f=blend/mesh__biped_$s.blend
  for a in shoulder mid; do ./run_bfa.sh $f tests/t1_tube.py $s $a > logs/t1_${s}_$a.log 2>&1 || echo "T1 $s $a FAILED"; done
done
