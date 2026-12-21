# t.sh <rig>: the builder's window check on one rig
mkdir -p logs screens   # the folders the run writes to (added for the published copy)
# V611 (F2): time out raised (the bend and final-slice parts joined the chain): 1500 s outer, the window quits itself by 1300 s
export LOOK_TEST=1 MARRY_TEST="$(cygpath -w $PWD/screens)" MARRY_TAG=$1
timeout 1500 powershell -NoProfile -ExecutionPolicy Bypass -File try.ps1 -Rig $1 -SelfTestSeconds 1300 > logs/t_$1.txt 2>&1   # V611 (M): one window run now holds four parts (A, v6.10, B, C)
grep -hE "^MT\||BRIDGE|PUPPET ERROR|Error|line [0-9]+, in" $(ls -t logs/user_*.txt | head -2) | grep -v Syntax | cut -c1-250 | head -200
