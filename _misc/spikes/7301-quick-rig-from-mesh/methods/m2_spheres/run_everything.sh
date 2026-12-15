#!/bin/bash
# full default run, scores, pictures, Detail comparison, stability runs
cd $RIG_WORK/wp_l_quickrig/methods/m2_spheres
rm -rf out/pics out/*.json out/stab_* out/det_*
bash run_bfa.sh run_all.py > tmp/full.log 2>&1
python score_all.py > out/scores.txt
python draw_pics.py > /dev/null
for d in 0.2 0.6 0.9; do bash run_bfa.sh run_all.py --names duck_rubber,tree_bare,glove_hand --detail $d --tag det_$d > tmp/det.log 2>&1; python score_all.py out/det_$d > out/det_$d/scores.txt; python draw_pics.py --dir out/det_$d > /dev/null; done
M=duck_rubber,tree_bare,tentacle,octopus,glove_hand,snake_coiled,teddy_biped,balloon_dog,hose_loop,cactus
for x in rotzx s0.1 s10 subdiv; do bash run_bfa.sh run_all.py --names $M --xform $x --tag stab_$x > tmp/stab.log 2>&1; python score_all.py out/stab_$x > out/stab_$x/scores.txt; done
echo ALLDONE > out/ALLDONE
