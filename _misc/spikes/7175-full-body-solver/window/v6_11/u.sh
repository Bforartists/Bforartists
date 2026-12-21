# u.sh <rig>: the polish checks alone (v611u_test: U, G, K), a quick loop. U_PARTS=UI,G,K picks parts.
mkdir -p logs screens   # the folders the run writes to (added for the published copy)
export U_ONLY=1 MARRY_TEST="$(cygpath -w $PWD/screens)" MARRY_TAG=$1
timeout 900 powershell -NoProfile -ExecutionPolicy Bypass -File try.ps1 -Rig $1 -SelfTestSeconds 800 > logs/u_$1.txt 2>&1
grep -hE "^MT\||PUPPET ERROR|Error|line [0-9]+, in" $(ls -t logs/user_*.txt | head -2) | grep -v Syntax | cut -c1-420 | head -250
