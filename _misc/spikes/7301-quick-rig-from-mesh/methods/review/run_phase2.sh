#!/bin/bash
# phase 2: held-out set with the three methods; combination (b) on both sets; m3 ablation (one contraction step)
R="$RIG_WORK/wp_l_quickrig/methods/review"
ORIG="$RIG_WORK/wp_l_quickrig/meshes/out"
HO="$R/heldout/out"
"$R/rerun_all.sh" "$HO" "$R/heldout/res" 3
ON=$(python -c "import json,sys;print(' '.join(json.load(open(sys.argv[1]))))" "$ORIG/manifest.json")
HN=$(python -c "import json,sys;print(' '.join(json.load(open(sys.argv[1]))))" "$HO/manifest.json")
for n in $ON; do "$R/run_bfa.sh" rerun.py --method "$R/code/combo_b/skeletonize.py" --meshdir "$ORIG" --names $n --reps 3 --out "$R/combo/b_orig" 2>&1 | grep -E "RESULT|Error|Traceback|line [0-9]"; done
for n in $HN; do "$R/run_bfa.sh" rerun.py --method "$R/code/combo_b/skeletonize.py" --meshdir "$HO" --names $n --reps 3 --out "$R/combo/b_heldout" 2>&1 | grep -E "RESULT|Error|Traceback|line [0-9]"; done
for n in $ON; do "$R/run_bfa.sh" rerun.py --method m3 --meshdir "$ORIG" --names $n --reps 1 --params '{"max_iter": 1}' --out "$R/claims/m3_ablation_iter1" 2>&1 | grep -E "RESULT|Error|Traceback|line [0-9]"; done
"$R/run_bfa.sh" classify_sheet.py --meshdir "$ORIG" --out "$R/combo/sheet_orig.json" 2>&1 | grep -E "SHEET|Error|Traceback"
"$R/run_bfa.sh" classify_sheet.py --meshdir "$HO" --out "$R/combo/sheet_heldout.json" 2>&1 | grep -E "SHEET|Error|Traceback"
echo PHASE2DONE
