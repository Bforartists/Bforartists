#!/bin/bash
# the whole headless set on the final code (no window, no GPU)
cd "$(dirname "$0")/../.."; export PYTHONDONTWRITEBYTECODE=1
W="$(pwd -W)"
[ -d fix/addons/base/bfa_rigging ] || { mkdir -p fix/addons/base; cp -r baseline_bfa_rigging fix/addons/base/bfa_rigging; }
mkdir -p reg3d/base/tmp reg3d/new/tmp
for t in h0_register t_multi t_build t_parents t_planes t_guards t_fix t_perf; do bash run_bfa.sh - tests/$t.py > fix/logs/$t.log 2>&1; echo $t $?; done
EXE="$BLENDER"
BLENDER_USER_RESOURCES="$W/userres_plain" TEMP="$W/tmp" TMP="$W/tmp" "$EXE" -b -Y --factory-startup --python-exit-code 1 --python tests/plain_check.py > fix/logs/plain_check.log 2>&1; echo plain $?
RV_ADDON="$W/fix/addons/base" bash run_bfa.sh - tests/t_same.py base > fix/logs/same_base.log 2>&1; echo same_base $?
bash run_bfa.sh - tests/t_same.py new > fix/logs/same_new.log 2>&1; echo same_new $?
bash run_bfa.sh - tests/t_ab3d.py new > fix/logs/ab3d_new.log 2>&1; echo ab3d_new $?
RV_ADDON="$W/fix/addons/base" bash run_bfa.sh - tests/t_ab3d.py base > fix/logs/ab3d_base.log 2>&1; echo ab3d_base $?
python -I tests/ab3d_cmp.py > fix/logs/ab3d_compare.log 2>&1; echo ab3d_cmp $?
rm -rf reg3d/new/bfa_rigging; cp -r bfa_rigging reg3d/new/bfa_rigging
rm -f reg3d/*/results/m*.json reg3d/*/results/a1*.json reg3d/*/results/g1*.json
bash tests/run_reg3d.sh base > fix/logs/reg3d_base.log 2>&1
bash tests/run_reg3d.sh new > fix/logs/reg3d_new.log 2>&1
python -I tools/compare_results.py reg3d/base/results reg3d/new/results > fix/logs/reg3d_compare.log 2>&1; echo reg3d $?
for h in tune holdout; do bash run_bfa.sh - tests/real.py fix $h > fix/logs/real_${h}_fix.log 2>&1; echo real $h $?; done
bash fix/run_num.sh fix .
python -I fix/tools/numbers.py > fix/logs/num.log 2>&1; echo num $?
echo HEAD DONE
