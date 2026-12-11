#!/bin/bash
# V62: the regression of the final code: the p61 battery, tests_headless.py on both rigs (p62_final_*), the variety battery. Raw: tests/out/p61_*, p62_final_*, review/reg/out/var_v62_*
cd $PUPPET_WORK/window/v6_2/tests; rm -f logs/ALLDONE
bash p61/run_all.sh > logs/run_all61.out 2>&1
cd ..; bash run_hl.sh plain p62_final_plain > tests/logs/hl_run62_plain.out 2>&1; bash run_hl.sh rigify p62_final_rigify > tests/logs/hl_run62_rigify.out 2>&1
bash review/reg/scripts/var_all.sh > tests/logs/run_var.out 2>&1
echo done > tests/logs/ALLDONE_FINAL
