#!/bin/bash
# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Shared by run_quick.sh and run_full.sh (round 14). run_one NAME KIND SCRIPT [VAR=value ...]
#   KIND   win = windowed (--enable-event-simulate), bg = background (-b)
#   VAR    FLOAT=1, WALK=EDIT, SEED=21, GLOBALOFF=1 / GOFF=1 (profile with Global Undo off, no --factory-startup), UISCALE=1.5 ...
# Prints ONE line per script: name, pass / fail counts, wall seconds. A script that prints no summary counts as FAILED: the summary is the
# line "RESULT SUMMARY <name>: N pass, M fail" (proto tests) or, for the round trip tests that print only PASS / FAIL lines, at least one
# PASS line and no FAIL line. Exit codes: a timeout (124) or a crash fails the script; the final "TOTAL" line has the wall time and the
# count of failed scripts, and the caller exits non-zero when it is not 0.
cd /d/bfa_wt/paint-spike
EXE=${BFA_EXE:-bfa_build_windows_Lite_x64_vc17_Release/bin/bforartists.exe}
PL=D:/bfa_wt/paint-spike/src/_misc/spikes/paint-01-image-layers
LOGD=${BFA_LOG_DIR:-tmp_r14b/out/run}
export BFA_TEST_OUT=${BFA_TEST_OUT:-D:\\bfa_wt\\paint-spike\\tmp_r14b\\out\\run}
mkdir -p "$LOGD"
NFAIL=0
NRUN=0
T_START=$(date +%s)

run_one() {
  local name=$1 kind=$2 script=$3
  shift 3
  local fs="--factory-startup" res=D:/bfa_wt/paint-spike/tmp_join/user_res_r14
  local env_args=("$@")
  for a in "${env_args[@]}"; do
    if [ "$a" = "GOFF=1" ] || [ "$a" = "GLOBALOFF=1" ]; then fs=""; res=D:/bfa_wt/paint-spike/tmp_join/user_res_r14_goff; fi
  done
  local flags="--enable-event-simulate"
  [ "$kind" = "bg" ] && flags="-b"
  local t0=$(date +%s)
  # run in the background and watch: a crashed windowed Blender does NOT exit (it hangs after writing its crash file), so a crash is
  # detected from the log and the process tree is stopped at once instead of waiting for the timeout. Only the process started here is stopped.
  # the exit code goes through a file: `wait` on a job that ended just before it returned 127 once (rt_v7_pull_twice, 15 December)
  rm -f "$LOGD/$name.rc"
  ( env BLENDER_USER_RESOURCES=$res "${env_args[@]}" $EXE $flags $fs ${PREPY:+--python $PREPY} --python "$script" > "$LOGD/$name.log" 2>&1; echo $? > "$LOGD/$name.rc" ) &
  local pid=$! waited=0 rc=0
  while kill -0 $pid 2>/dev/null; do
    sleep 1
    waited=$((waited + 1))
    if grep -aq "^Writing: .*crash.txt" "$LOGD/$name.log"; then
      sleep 1; taskkill //F //T //PID $(cat /proc/$pid/winpid 2>/dev/null || echo $pid) > /dev/null 2>&1; rc=99; break
    fi
    if [ $waited -ge ${TMO:-900} ]; then
      taskkill //F //T //PID $(cat /proc/$pid/winpid 2>/dev/null || echo $pid) > /dev/null 2>&1; rc=124; break
    fi
  done
  wait $pid 2>/dev/null
  if [ $rc -eq 0 ]; then rc=$(cat "$LOGD/$name.rc" 2>/dev/null || echo 98); fi
  local t1=$(date +%s)
  local pass fail summ
  summ=$(grep -a "SUMMARY .*: [0-9]* pass, [0-9]* fail" "$LOGD/$name.log" | tail -1)
  if [ -n "$summ" ]; then
    pass=$(echo "$summ" | sed 's/.*: \([0-9]*\) pass.*/\1/')
    fail=$(echo "$summ" | sed 's/.* pass, \([0-9]*\) fail.*/\1/')
  else
    pass=$(grep -ac "^PASS\|^RESULT PASS" "$LOGD/$name.log")
    fail=$(grep -ac "^FAIL\|^RESULT FAIL" "$LOGD/$name.log")
    [ "$pass" = "0" ] && [ "$fail" = "0" ] && pass=-1
  fi
  local status=ok
  # a crash of the program (Windows exception handler of the build prints "Error   : EXCEPTION_..." and writes a crash file; its exit code is 1,
  # the same as a script that ends with sys.exit(1)) fails the script even when checks passed before it
  if grep -aq "^Error *: EXCEPTION_\|Writing: .*crash.txt\|^Blender crashed" "$LOGD/$name.log"; then status="FAILED (crash)"
  elif grep -aq "^Traceback (most recent call last)" "$LOGD/$name.log"; then status="FAILED (uncaught exception)"
  elif [ "$pass" = "-1" ]; then status="FAILED (no summary)"; elif [ "$fail" != "0" ]; then status="FAILED ($fail checks)"; elif [ $rc -ne 0 ] && [ $rc -ne 1 ]; then status="FAILED (exit $rc)"; fi
  [ "$status" != "ok" ] && NFAIL=$((NFAIL + 1))
  NRUN=$((NRUN + 1))
  printf "%-44s pass %-5s fail %-4s %5ss  %s\n" "$name" "$pass" "$fail" $((t1 - t0)) "$status"
}

finish() {
  local t=$(( $(date +%s) - T_START ))
  echo "TOTAL: $NRUN scripts, $NFAIL failed, wall time ${t}s ($((t / 60)) min)"
  [ $NFAIL -eq 0 ]
}
