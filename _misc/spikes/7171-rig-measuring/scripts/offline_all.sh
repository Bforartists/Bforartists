#!/bin/bash
# offline part (plain python, seconds): v2 re-analysis, scoring, labelling, switch reports, tables. Needs the collections in results/ (devF_*, heldF_*).
W=/d/bfa_spikes_work/7171-measure; cd $W
DEV="sky rigify mixamo"; HELD="cartoon bm_jack bm_jill mrb doll rain"
python code/reanalyse.py measure_v2 devF devV2 $DEV >/dev/null
python code/reanalyse.py measure_v2 heldF heldV2 $HELD >/dev/null
python code/score.py devF $DEV | grep "^=="; python code/score.py heldF $HELD | grep "^=="
python code/score.py devV2 $DEV | grep "^=="; python code/score.py heldV2 $HELD | grep "^=="
python code/label.py devF $DEV; python code/label.py heldF $HELD
python code/switch_report.py devF $DEV; python code/switch_report.py heldF $HELD
python code/make_tables.py > results/TABLES.md
python code/variants.py measure_v2 heldF $HELD > results/VARIANTS_heldout.txt; python code/variants.py measure_v2 devF $DEV > results/VARIANTS_dev.txt
echo offline done
