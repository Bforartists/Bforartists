#!/bin/bash
# Blender part (headless, ~15 min, rain alone is ~10 min): Rigify rig, guess.py runs, extras, measurements with the FROZEN measurer, step study, library tests, hash test.
W=/d/bfa_spikes_work/7171-measure; cd $W
scripts/bf.sh make_rigify code/make_rigify.py
for k in sky rigify mixamo rain cartoon mrb doll bm_jack bm_jill; do scripts/bf.sh g_$k code/run_guess.py $k; done
python code/make_extras.py sky rigify mixamo rain cartoon mrb doll bm_jack bm_jill
for k in sky rigify mixamo; do scripts/run_one.sh devF measure_frozen $k; done
scripts/run_heldout.sh
for k in sky mixamo rigify; do scripts/bf.sh step_$k code/step_study.py $k measure D:/bfa_spikes_work/7171-measure/results/stepstudy_$k.json; done
for k in sky rigify; do scripts/bf.sh lib_$k code/lib_test.py $k measure_frozen libF; done
scripts/bf.sh hash_sky code/hash_test.py sky
for k in cartoon rigify; do scripts/run_one.sh nohide measure_frozen $k --no-hide; done
