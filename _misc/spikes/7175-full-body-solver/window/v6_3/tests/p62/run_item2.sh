#!/bin/bash
# V62 item 2: the bake never sits between the animator and their keys. Raw: tests/out/p62_b_*, logs/p62_b_*.log
cd $PUPPET_WORK/window/v6_3/tests; T=p62/t2_bake.py; BIN="$BFORARTISTS/bin/bforartists.exe"
for k in tentacle steps; do
  if [ $k = tentacle ]; then B=../scenes/tentacle_wall.blend; else B=../scenes/biped_steps.blend; fi
  for c in never_both save leave modifier; do bash run60.sh p62_b_${k}_$c $B $T $k $c; done
  bash run60.sh p62_b_${k}_reload out/p62_b_${k}_save/saved_baked.blend $T $k reload out/p62_b_${k}_save/saved_baked.json
  RV_BAKE=0 bash run60.sh p62_b_${k}_remap0 $B $T $k remap; RV_BAKE=1 bash run60.sh p62_b_${k}_remap1 $B $T $k remap
  # the saved files opened in plain Bforartists (no add-on): live, baked, stale
  for f in live baked stale; do
    U=tmp/plain_${k}_$f; rm -rf $U; mkdir -p $U/ures out/p62_b_${k}_plain_$f; cp out/p62_b_${k}_save/saved_$f.blend $U/f.blend
    J=out/p62_b_${k}_save/plain_args.json; BONE=$(python -c "import json;print(json.load(open('$J'))['bone'])"); END=$(python -c "import json;print(json.load(open('$J'))['end'])"); a=$(python -c "import json;print(json.load(open('$J'))['a'])"); e=$(python -c "import json;print(json.load(open('$J'))['e'])")
    BLENDER_USER_RESOURCES=$U/ures TEMP=$U TMP=$U PYTHONDONTWRITEBYTECODE=1 "$BIN" -b --factory-startup -t 1 $U/f.blend --python-exit-code 1 --python p62/open_plain.py -- out/p62_b_${k}_plain_$f plain_$f "$BONE" $END $a $e > logs/p62_b_${k}_plain_$f.log 2>&1; echo "exit $? plain_$k_$f"; rm -rf $U
  done
done
grep -h -E "SUMMARY|OPEN61" logs/p62_b_*.log
