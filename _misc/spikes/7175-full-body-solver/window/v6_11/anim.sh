# anim.sh <rig> [shot]: the animation pass (V611 AN): window with simulated events, Auto key on, shot A (and B on body_male), measurements into anim_out/. Not part of t.sh (long).
mkdir -p logs screens   # the folders the run writes to (added for the published copy)
export ANIM_TEST=1 ANIM_SHOT=${2:-A} MARRY_TEST="$(cygpath -w $PWD/screens)" MARRY_TAG=$1 ANIM_OUT="$(cygpath -w $PWD/anim_out)"
mkdir -p anim_out
timeout 1500 powershell -NoProfile -ExecutionPolicy Bypass -File try.ps1 -Rig $1 -SelfTestSeconds 1300 > logs/anim_$1.txt 2>&1
grep -hE "^MT\||PUPPET ERROR|Error|line [0-9]+, in" $(ls -t logs/user_*.txt | head -2) | grep -v Syntax | cut -c1-300 | head -200
