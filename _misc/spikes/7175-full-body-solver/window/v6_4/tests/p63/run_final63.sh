#!/bin/bash
# final regression of v6.3 with every new setting at its default: tests_headless.py plain + rigify (compare with tests/out/rv62_final_*), the deterministic T01-T17 battery (compare with out/base62)
cd $PUPPET_WORK/window/v6_4
unset PUPPET_TUNING PUPPET_GRACEFUL
bash run_hl.sh plain rv63_final_plain > tests/logs/hl63_plain.out 2>&1 &
bash run_hl.sh rigify rv63_final_rigify > tests/logs/hl63_rigify.out 2>&1 &
cd tests/p63; K=$PUPPET_WORK/window/v6_4/code; export DH=$PUPPET_WORK/window/v6_4/tests/scripts/v6/dh.py
bash dh63.sh final63off $K plain tasks > logs/f1.out 2>&1 &
bash dh63.sh final63off $K rigify tasks > logs/f2.out 2>&1 &
wait; echo done > ../logs/ALLDONE63
