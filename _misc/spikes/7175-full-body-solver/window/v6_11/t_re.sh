# t_re.sh <rig>: the re-entry cache checks (code/re_test.py) ALONE in one self-quitting window (V611 RE-5). RE_OFF=1 = cache off (before numbers), RE_TIME_ONLY=1 = timing part only
mkdir -p logs screens   # the folders the run writes to (added for the published copy)
export MARRY_TEST="$(cygpath -w $PWD/screens)" MARRY_TAG=$1 RE_ONLY=1
timeout 900 powershell -NoProfile -ExecutionPolicy Bypass -File try.ps1 -Rig $1 -SelfTestSeconds 800 > logs/tre_$1.txt 2>&1
grep -hE "^MT\||PUPPET ERROR|Error|line [0-9]+, in|^RE\|" $(ls -t logs/user_*.txt | head -2) | grep -v Syntax | cut -c1-700 | head -200
