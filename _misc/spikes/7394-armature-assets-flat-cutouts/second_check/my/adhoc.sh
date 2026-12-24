#!/bin/bash
P="$(cd "$(dirname "$0")" && pwd -W)"
bash "$P/both.sh" m_drop.py > "$P/drop_p.log" 2>&1
bash "$P/both.sh" m_build.py > "$P/build_p.log" 2>&1
export RV_ADDON="$P/../code_patched" RV_TAG=_patched
for s in simple new hard; do bash "$P/run.sh" - "$P/bt/tests/f_finder.py" $s > "$P/bt/f_${s}_patched.log" 2>&1; done
bash "$P/run.sh" - "$P/bt/tests/t_build.py" > "$P/bt/t_build_patched.log" 2>&1
bash "$P/run.sh" - "$P/bt/tests/t_parents.py" > "$P/bt/t_parents_patched.log" 2>&1
bash "$P/run.sh" - "$P/bt/tests/t_ab3d.py" new > "$P/bt/ab3d_patched.log" 2>&1
export RV_TAG=
export RV_ADDON="$P/../../baseline"; bash "$P/run.sh" - "$P/bt/tests/t_ab3d.py" base > "$P/bt/ab3d_base.log" 2>&1
unset RV_ADDON RV_TAG
for s in simple new hard; do bash "$P/run.sh" - "$P/bt/tests/f_finder.py" $s > "$P/bt/f_$s.log" 2>&1; done
bash "$P/run.sh" - "$P/bt/tests/t_ab3d.py" new > "$P/bt/ab3d_new.log" 2>&1
echo done
