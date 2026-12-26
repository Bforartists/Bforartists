#!/bin/bash
# after the last code change: headless flat tests, numbers, then every live set on both backends (one window at a time)
cd "$(dirname "$0")/../.."; export PYTHONDONTWRITEBYTECODE=1
for t in h0_register t_multi t_build t_parents t_planes t_guards t_fix; do bash run_bfa.sh - tests/$t.py > fix/logs/$t.log 2>&1; echo $t $?; done
EXE="$BLENDER"
BLENDER_USER_RESOURCES="$(pwd -W)/userres_plain" TEMP="$(pwd -W)/tmp" TMP="$(pwd -W)/tmp" "$EXE" -b -Y --factory-startup --python-exit-code 1 --python tests/plain_check.py > fix/logs/plain_check.log 2>&1; echo plain $?
bash run_bfa.sh - tests/t_same.py new > fix/logs/same_new.log 2>&1; echo same $?
for h in tune holdout; do bash run_bfa.sh - tests/real.py fix $h > fix/logs/real_${h}_fix.log 2>&1; echo real $h $?; done
bash fix/run_num.sh fix .
python -I fix/tools/numbers.py > fix/logs/num.log; grep "^fix" fix/logs/num.log
for b in vulkan opengl; do bash tests/live_sets.sh $b > fix/logs/live_$b.log 2>&1; bash tests/live_fix.sh $b > fix/logs/live_fix_$b.log 2>&1; echo live $b done; grep -E "RESULT.*False|CHECK FAIL|Traceback" fix/logs/live_$b.log fix/logs/live_fix_$b.log | cut -c1-200; grep -c "all_ok= True" fix/logs/live_$b.log fix/logs/live_fix_$b.log; done
echo FINAL DONE
