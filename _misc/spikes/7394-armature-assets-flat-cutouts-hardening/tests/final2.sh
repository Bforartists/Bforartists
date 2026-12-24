#!/bin/bash
cd "$(dirname "$0")/.."
bash run_bfa.sh - tests/t_build.py > logs/t_build.log 2>&1
bash run_bfa.sh - tests/t_parents.py > logs/t_parents.log 2>&1
EXE="$BLENDER"; BLENDER_USER_RESOURCES="$(pwd -W)/userres_plain" TEMP="$(pwd -W)/tmp" TMP="$(pwd -W)/tmp" "$EXE" -b -Y --factory-startup --python-exit-code 1 --python tests/plain_check.py > logs/plain_check.log 2>&1
bash run_bfa.sh - tests/t_planes.py > logs/t_planes.log 2>&1
bash run_bfa.sh - tests/t_guards.py > logs/t_guards.log 2>&1
bash run_bfa.sh - tests/t_ab3d.py new > logs/ab3d_new.log 2>&1
python tests/ab3d_cmp.py > logs/ab3d_compare.log 2>&1
python tests/ab3d_detail.py > logs/ab3d_detail.log 2>&1
bash tests/live_all.sh opengl > logs/live_all_opengl.log 2>&1
bash tests/live_all.sh vulkan > logs/live_all_vulkan.log 2>&1
echo FINAL DONE
