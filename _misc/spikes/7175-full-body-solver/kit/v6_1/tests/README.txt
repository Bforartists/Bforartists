Kit v6.1 tests (all headless, deterministic harness unless noted). Kit under test = environment PUPPET_CODE (rr.sh kit key: v53 | v6 | patch = the review snapshots, read only; v61 = ../code).
rr.sh      one headless run on a COPY of a rig file, log in results/logs
rigs.sh    the six bipeds (+ mixamofk for hand-made poses); battery.sh <label> <kit> bud|full|real [rigs]: T01-T17 window pattern (dh.py), summary: sumdh.py, table61.py, sumreal61.py
tc.sh/twsuite.sh/tw_cases.py   item 2/3/4 cases (side:hips:150 = skin point pulled straight sideways, arc, hips:chest:100 = hips dragged with the chest pinned)
tr.sh/w.sh/trunk_rv.py          the review's waist, grab and knee cases; q.py prints rows; tables61.py makes results/tables61.md; draw61.py the pictures
fade.sh fadesum.py   item 5; acc.sh acc.py   hand-made poses; chk.sh chksum.py   check_map on 11 maps (item 7)
am.py, dog.sh, dogsum.py, qvw_det.py, plainauto.sh, plainsum.py   automap, dog (13 tasks) and plain sideways-hips cases (item 6)
t07.sh t07sum.py (item 8), t_chain6.py (item 9, run by rr.sh with the tube blends), window_check/ (window v5.7 tests_headless on the new kit)
Tuning switches need PUPPET_TUNING=1 (see FIX_REPORT_V6_1.md).
