V6 tests (all headless: bforartists.exe -b --factory-startup, a COPY of the rig file, own user resources and temp under v6/tmp, no add-on run, scripts disabled).
run6.sh <tag> <blend> <code dir> <script> [args]   one headless run on a copy; log in results/logs/<tag>.log
rigs6.sh                    the six biped rigs (plain, rigify readorg, arp, mixamo IK stored, cloudrig stored, rigcreator): blend, map, kind, mode
h6.py                       the window call pattern harness (v5_3/review/scripts/rvw.py, copied, generalised to any biped by the map): tasks T01-T17, harm, fade, carry, revisit, relmove, cross
battery6.sh / sum6.py       run h6.py tasks,harm on one rig with one kit; summary table
cmp6.py / bis6.py           per task comparison of two result sets
t_soft6.py / soft_all.sh    item 1: poses made by hand (outside the limits, off the hinge plane, twisted trunk): read gap, touch, 10 mm and 150 mm drags
t_trunk6.py / trunk_all.sh  items 2-4: waist (W1 W2 W3), shoulder twist (SH), grab point twist (TW), nose (HD), forearm roll (FR), knee (KN)
t_chain6.py                 items 5-6: chain bend distribution, wide angle reach, fade of a switched off pin and the release jump
t_ik6.py                    item 7: pinned IK foot on a stretched leg
qvw6.py                     the quadruped harness of the quadruped review (qvw_r.py, copied): 13 dog tasks
mkmap6.py / t_stages6.py    the automatic map (automap.py) written for a file / the staged groups derived for a file
chk6.sh                     item 9: check_map.py on a copy of a rig (file md5 before / after)
t_pics6.py / draw6.py       pictures
final_rest.sh               the runs of the final tables other than the battery
Deterministic runs (tuning): PUPPET_TUNING=1 PUPPET_BUDGET_MS=300 PUPPET_BUDGET_MS_RIGGED=300 (every step solves fully, the result does not depend on machine load).
