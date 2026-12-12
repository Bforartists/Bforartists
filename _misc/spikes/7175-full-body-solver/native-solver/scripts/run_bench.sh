#!/bin/bash
: "${NS_WORK:?set NS_WORK to the work folder (it holds cpp, scripts, out, rigs)}"
: "${BFORARTISTS:?set BFORARTISTS to the Bforartists build folder}"
# Step 5: Python+numpy replay and C++ replay (double, float) of the same recorded instances, interleaved, 3 repeats. Machine load sampled before each block.
cd $NS_WORK
PY=$BFORARTISTS/bin/5.4/python/bin/python.exe
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NS_SCRIPTS=$NS_WORK/scripts
mkdir -p out/bench
for rep in 1 2 3; do
 for k in tentacle plain rigify; do for w in drag hold; do
  F=out/rec_$k/${k}_$w.nsd; T=out/bench/${k}_${w}_r$rep
  L=$(powershell -NoProfile -c "[math]::Round((Get-Counter '\Processor(_Total)\% Processor Time').CounterSamples.CookedValue,1)")
  echo "$k $w rep$rep load_before=$L" >> out/bench/load.log
  $PY -I scripts/replay_py.py $F ${T}_py.json 3 1 > ${T}_py.txt 2>/dev/null
  ./cpp/replay.exe $F ${T}_cpp.csv 9 0 1 > ${T}_cpp.txt
  ./cpp/replay.exe $F ${T}_cppf.csv 9 1 1 > ${T}_cppf.txt
 done; done
done
echo BENCHDONE >> out/bench/load.log
