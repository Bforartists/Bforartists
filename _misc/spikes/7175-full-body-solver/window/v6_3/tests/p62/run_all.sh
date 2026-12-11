#!/bin/bash
# V62: everything of tests\p62, one after the other (nothing else running). Raw: tests\out\p62_*, logs\p62_*.log, table: tests\out\p62_SUMMARY.txt
cd $PUPPET_WORK/window/v6_3/tests
bash p62/run_base.sh > logs/run_base.out 2>&1
bash p62/run_phases.sh > logs/run_phases.out 2>&1
bash p62/run_item2.sh > logs/run_item2.out 2>&1
bash p62/run_extras.sh > logs/run_extras.out 2>&1
bash p62/run_rt.sh > logs/run_rt.out 2>&1
python p62/summarize.py > /dev/null
echo done > logs/ALLDONE62
