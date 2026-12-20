# k.sh <rig> [parts]: the release / keys checks of the pfix_keys pass (v611k_test): REL (B1, B2, S8), S4, KEYS (S10, S11). K_PARTS picks parts (default REL,S4,KEYS); one window run.
mkdir -p logs screens   # the folders the run writes to (added for the published copy)
export K_ONLY=1 K_PARTS=${2:-REL,S4,KEYS} MARRY_TEST="$(cygpath -w $PWD/screens)" MARRY_TAG=$1
mkdir -p k_out
timeout 1500 powershell -NoProfile -ExecutionPolicy Bypass -File try.ps1 -Rig $1 -SelfTestSeconds 1300 > logs/k_$1_${K_PARTS//,/_}.txt 2>&1
grep -hE "^MT\||PUPPET ERROR|Error|line [0-9]+, in" $(ls -t logs/user_*.txt | head -2) | grep -v Syntax | cut -c1-600 | head -300
