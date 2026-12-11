#!/bin/bash
. $PUPPET_WORK/window/v6_3/review/reg/scripts/env.sh
# V62 item 2: the bake never sits between the animator and their keys. Raw: tests/out/p62_b_*, $LOGS/p62_b_*.log
cd $S; T=$S/p62/t2_bake.py; BIN="$BFORARTISTS/bin/bforartists.exe"
for k in tentacle steps; do
  if [ $k = tentacle ]; then B=$SCN/tentacle_wall.blend; else B=$SCN/biped_steps.blend; fi
  for c in never_both save leave modifier; do bash $S/run1.sh $CODE $LB p62_b_${k}_$c $B $T $k $c; done
  bash $S/run1.sh $CODE $LB p62_b_${k}_reload $OUT/p62_b_${k}_save/saved_baked.blend $T $k reload $OUT/p62_b_${k}_save/saved_baked.json
  RV_BAKE=0 bash $S/run1.sh $CODE $LB p62_b_${k}_remap0 $B $T $k remap; RV_BAKE=1 bash $S/run1.sh $CODE $LB p62_b_${k}_remap1 $B $T $k remap
  # the saved files opened in plain Bforartists (no add-on): live, baked, stale
  for f in live baked stale; do
    U=$TMP0/plain_${k}_$f; rm -rf $U; mkdir -p $U/ures $OUT/p62_b_${k}_plain_$f; cp $OUT/p62_b_${k}_save/saved_$f.blend $U/f.blend
    J=$OUT/p62_b_${k}_save/plain_args.json; BONE=$(python -c "import json;print(json.load(open('$J'))['bone'])"); END=$(python -c "import json;print(json.load(open('$J'))['end'])"); a=$(python -c "import json;print(json.load(open('$J'))['a'])"); e=$(python -c "import json;print(json.load(open('$J'))['e'])")
    BLENDER_USER_RESOURCES=$U/ures TEMP=$U TMP=$U PYTHONDONTWRITEBYTECODE=1 "$BIN" -b --factory-startup -t 1 $U/f.blend --python-exit-code 1 --python p62/open_plain.py -- $OUT/p62_b_${k}_plain_$f plain_$f "$BONE" $END $a $e > $LOGS/p62_b_${k}_plain_$f.log 2>&1; echo "exit $? plain_$k_$f"; rm -rf $U
  done
done
grep -h -E "SUMMARY|OPEN61" $LOGS/p62_b_*.log
