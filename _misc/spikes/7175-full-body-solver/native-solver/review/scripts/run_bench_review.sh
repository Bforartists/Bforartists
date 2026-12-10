#!/bin/bash
: "${NS_WORK:?set NS_WORK to the work folder (it holds cpp, scripts, out, rigs)}"
: "${BFORARTISTS:?set BFORARTISTS to the Bforartists build folder}"
# REVIEW timing run <tag>: per file, Python replay (builder's replay_py.py harness: times sol.solve only, 3 passes, median per call) and C++ (rebuilt
# replay_rv.exe, 9 passes; and the review's dump.exe, 9 passes, as a cross-check of the C++ timer), single thread, interleaved; CPU load sampled before each file.
W=$NS_WORK; RV=$W/review; TG=$1; O=$RV/out/bench_$TG; mkdir -p $O
PY=$BFORARTISTS/bin/5.4/python/bin/python.exe
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NS_SCRIPTS=$W/scripts
echo "start $(date -Iseconds)" > $O/load.log
for F in $W/out/rec_tentacle/tentacle_drag.nsd $W/out/rec_tentacle/tentacle_hold.nsd $W/out/rec_plain/plain_drag.nsd $W/out/rec_plain/plain_hold.nsd $W/out/rec_rigify/rigify_drag.nsd $W/out/rec_rigify/rigify_hold.nsd \
         $RV/out/rvrec_plain/plain_hold3.nsd $RV/out/rvrec_rigify/rigify_hold3.nsd; do
  b=$(basename $(dirname $F))_$(basename $F .nsd)
  L=$(powershell -NoProfile -c "(Get-CimInstance Win32_Processor).LoadPercentage")
  echo "$b load_before=$L $(date -Iseconds)" >> $O/load.log
  $PY -I $W/scripts/replay_py.py $F $O/${b}_py.json 3 1 > $O/${b}_py.txt 2>/dev/null
  $RV/cpp/replay_rv.exe $F $O/${b}_cpp.csv 9 0 1 > $O/${b}_cpp.txt
  $RV/cpp/dump.exe $F $O/${b}_dump.bin 9 0 > /dev/null
  [ -x $RV/cpp/dump_fast.exe ] && $RV/cpp/dump_fast.exe $F $O/${b}_fast.bin 9 0 > /dev/null
  [ -x $RV/cpp/dump_avx2.exe ] && $RV/cpp/dump_avx2.exe $F $O/${b}_avx2.bin 9 0 > /dev/null
done
# fresh drags incl. grab: C++ (grab build) and Python
for F in $RV/out/rvrec_plain/plain_drag.nsd $RV/out/rvrec_rigify/rigify_drag.nsd $RV/out/rvrec_tentacle/tentacle_drag.nsd; do
  b=$(basename $(dirname $F))_$(basename $F .nsd)
  $PY -I $W/scripts/replay_py.py $F $O/${b}_py.json 3 1 > $O/${b}_py.txt 2>/dev/null
  $RV/cpp/dump_grab.exe $F $O/${b}_dump.bin 9 0 > /dev/null
done
echo "done $(date -Iseconds)" >> $O/load.log
