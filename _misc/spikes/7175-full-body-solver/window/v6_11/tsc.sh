# tsc.sh <rig>: only the scale checks (V611SC_ONLY), V611SC_FULL=1 for every part
mkdir -p logs screens   # the folders the run writes to (added for the published copy)
export LOOK_TEST=1 MARRY_TEST="$(cygpath -w $PWD/screens)" MARRY_TAG=$1 V611SC_ONLY=1
timeout 900 powershell -NoProfile -ExecutionPolicy Bypass -File try.ps1 -Rig $1 -SelfTestSeconds 800 > logs/tsc_$1.txt 2>&1
grep -hE "^MT\||BRIDGE|PUPPET ERROR|Error|line [0-9]+, in|Traceback" $(ls -t logs/user_*.txt | head -1) | grep -v Syntax | cut -c1-700 | head -300
