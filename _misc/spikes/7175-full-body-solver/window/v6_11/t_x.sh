# t_x.sh <rig>: the exit-path checks (code/r2_test.py) ALONE in one self-quitting window (V611 R2-S1, S2, S3, S7)
mkdir -p logs screens   # the folders the run writes to (added for the published copy)
export MARRY_TEST="$(cygpath -w $PWD/screens)" MARRY_TAG=$1 R2_ONLY=1
timeout 900 powershell -NoProfile -ExecutionPolicy Bypass -File try.ps1 -Rig $1 -SelfTestSeconds 800 > logs/tx_$1.txt 2>&1
grep -hE "^MT\||PUPPET ERROR|Error|line [0-9]+, in|puppet" $(ls -t logs/user_*.txt | head -2) | grep -v Syntax | cut -c1-600 | head -200
