#!/bin/bash
# everything again on the final code: live (OpenGL), then headless, then the 3D regression
cd "$(dirname "$0")/.."
bash tests/live_all.sh opengl > logs/live_all_opengl.log 2>&1
for s in simple hard new; do bash run_bfa.sh - tests/f_finder.py $s > logs/f_$s.log 2>&1; done
bash run_bfa.sh - tests/t_build.py > logs/t_build.log 2>&1
bash run_bfa.sh - tests/t_parents.py > logs/t_parents.log 2>&1
EXE="$BLENDER"; BLENDER_USER_RESOURCES="$(pwd -W)/userres_plain" TEMP="$(pwd -W)/tmp" TMP="$(pwd -W)/tmp" "$EXE" -b -Y --factory-startup --python-exit-code 1 --python tests/plain_check.py > logs/plain_check.log 2>&1
bash run_bfa.sh - tests/t_guards.py > logs/t_guards.log 2>&1
bash run_bfa.sh - tests/t_perf.py > logs/t_perf.log 2>&1
rm -f reg3d/*/results/m*.json reg3d/*/results/a1*.json reg3d/*/results/g1*.json
bash tests/run_reg3d.sh base > logs/reg3d_base.log 2>&1
bash tests/run_reg3d.sh new > logs/reg3d_new.log 2>&1
python tools/compare_results.py reg3d/base/results reg3d/new/results > logs/reg3d_compare.log 2>&1
bash run_bfa.sh - tests/t_ab3d.py new > logs/ab3d_new.log 2>&1
RV_ADDON="$(pwd -W)/baseline" bash run_bfa.sh - tests/t_ab3d.py base > logs/ab3d_base.log 2>&1
python tests/ab3d_cmp.py > logs/ab3d_compare.log 2>&1
echo FINAL DONE
