#!/bin/bash
# V64 (item 2): tests_headless.py on the plain biped with the C++ solver switched on exactly as the launcher does (-Native 1): native_boot.py first, then the test script; env as launch_user_window.ps1 sets it.
# run_native.sh <tag> [native mode 1|shadow]   -> tests/out/<tag>, tests/logs/hl_<tag>.log, native log tests/logs/native_<tag>.log
W=$PUPPET_WORK/window/v6_4; TAG=$1; MODE=${2:-1}; N=$PUPPET_NATIVE_REVIEW
U=$W/tests/tmp/h_$TAG; rm -rf $U; mkdir -p $U $W/tests/out/$TAG
export PYTHONDONTWRITEBYTECODE=1 BLENDER_USER_RESOURCES=$U TEMP=$U TMP=$U
export PUPPET_NATIVE=$MODE PUPPET_NATIVE_DIR=$N/build/patched PUPPET_SHIM=$N/patch/shim PUPPET_NATIVE_CODE=$W/code PUPPET_NATIVE_LOG=$W/tests/logs/native_$TAG.log PUPPET_NATIVE_BUDGET=none
"$BFORARTISTS/bin/bforartists.exe" -b --factory-startup -t 1 $W/tests/rigs/plain_A.blend --python-exit-code 1 --python $N/patch/launcher/native_boot.py --python $W/code/tests_headless.py -- plain $W/tests/out/$TAG > $W/tests/logs/hl_$TAG.log 2>&1
echo "exit $? ($TAG)"
