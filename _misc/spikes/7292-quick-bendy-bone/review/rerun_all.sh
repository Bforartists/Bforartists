#!/bin/bash
# Review of #7292: re-runs the builder's headless tests unchanged on the original and on the patched add-on.
cd "$(dirname "$0")"
for w in orig patched; do
  for t in t2_bend t3_stretch t4_options t5_undo t6_remove t_chains t_edit_grow t8_register; do
    ./run_head.sh bfa - tests/run_builder.py $t $w > logs/rerun_${t}_$w.log 2>&1; echo "$t $w exit $?"
  done
done
