# Puppet Pose v6.1 regression battery (headless only, review/reg)

Scripts: review\reg\scripts (hl.sh, cmp.py, detail.py, var.py, var.sh, vsum.py). Raw: review\reg\out (var_summary.txt, cmp_*.txt, per-run folders), logs: review\reg\logs. No window, no GPU, copies of blends only, tmp copies deleted (review\reg\tmp is empty).
Code: v61 = v6_1_window\code. patch = review\code_patch. The two differ in only two files: puppet_v60_build.py and puppet_v61_live.py.

## Job 1: tests_headless.py (4 runs, all exit 0)

| run | tracebacks | leaves |
|---|---|---|
| v61 plain | 0 | 1158 (ref v6.0: 1155) |
| patch plain | 0 | 1158 |
| v61 rigify | 0 | 1213 (ref: 1207) |
| patch rigify | 0 | 1210 |

New leaves vs the v6.0 reference: plain +3, rigify +6, all in 11_flick_tick_by_tick (tick count). Nothing missing.

Boolean / string leaves that differ:

| comparison | plain | rigify |
|---|---|---|
| v61 vs v6.0 ref | 0 | 4 (3b_cancel_while_pending: pending_at_cancel and all_were_pending False->True; 10_detail foot_R flick and head flick pending_at_end False->True) |
| patch vs v61 | 0 | 2 (10_detail foot_R flick and head flick pending_at_end True->False) |

All differing booleans are "pending" flags of wall-clock sections (a drag still pending or not when the clock stops). The patch run flips the same two the other way, so they are run to run noise.

Numeric leaves that differ, by section (largest absolute difference):

| section | v61 vs ref plain | v61 vs ref rigify | patch vs v61 plain | patch vs v61 rigify |
|---|---|---|---|---|
| wall-clock: 3b, 7, 11 flick, 12 far release, 14 erratic, 15 budget, 16 release early, 17 fades, 19 | up to 109 (flick), 81 (16), 73 (3b), 18 (14) | up to 104 (flick), 66 (16), 61 (3b), 58 (14), 47 (14 ms) | up to 54 (flick), 81 (16), 6 (14) | up to 51 (16), 57 (14), 36 (flick), 38 (14 ms), 23 (17) |
| 2 pins across drags | 1 leaf, 0.00007 | 16 leaves, 0.055 | 2 leaves, 0.0001 | 16 leaves, 0.015 |
| 2b pin placed after drag | 0.0001 | 0.0001 | 0.000006 | 0.0015 |
| 6 switch effects | none | 0.019 | none | 0.004 |
| 8 switches while dragging, worst jump | 0.0013 | 0.0024 | 0.0012 | 0.061 (8), 0.012 (worst jump) |
| 9 pin across undo | none | 0.088 | none | 0.087 |
| 10 out and back (joint, mesh mm) | none | 0.001 | none | 0.001 |
| 10 immediate joint mm | none | 34.7 (1 leaf, flick still pending) | none | 34.7 |
| 15 carry modes | 0.08 (hang) | 0.005 | 0.04 | 0.0045 |
| 20 pins through undo/redo | 0.002 | 0.0004 | 0.002 | 0.0003 |
| 21 pin vs marker vs rig | 0.011 | 0.002 | 0.019 | 0.004 |

Sections that differ beyond the known wall-clock list: only 10_immediate_joint_mm / 10_detail on rigify (a flick still pending when the clock stops; 34.7 mm, in v61 vs ref and in patch vs v61), and 15_carry_modes hang (0.08 mm, depends on the step budget). Every other deterministic section is below 0.1 mm. The patch shows no difference that the v61-vs-reference run does not also show.

## Job 2: variety battery (each launch its own process; 0 errors in every step, 0 tracebacks in all log files)

Hold error = max distance of the contact joint from its place on the first held frame, scrubbing whole and quarter frames. Contact: PIN_LOC on at frame 3, hips (or base) moved 30 mm forward at frame 12 with Auto key on, then off at 12, so frames 3..11 are held. v61 and patch numbers are identical unless two are shown (v61 / patch).

| launch | joints | prepare s | b joint drag 50 mm: moved mm | c skin drag: hit joint, max joint move mm | d pie pin set, cleared | e hold err mm @frame | e solved | e ms/frame mean (max) v61 / patch | f bake s v61 / patch, state | f hold err baked mm | g remove bake: track gone, blend, adiff rows |
|---|---|---|---|---|---|---|---|---|---|---|---|
| arp | 26 | 0.03 | 49.37 | foot_L, 110.8 | yes, yes | 0.096 @5.75 | 13 | 16.0 (45) / 18.9 (73) | 0.57 / 0.68, baked | 0.005 | yes, REPLACE->REPLACE, 0 |
| mixamo | 27 | 0.03 | 49.36 | foot_L, 129.0 | yes, yes | 0.011 @6.75 | 0 | 0.9 / 0.9 | 0.36, baked | 0.008 | yes, COMBINE->COMBINE, 0 |
| cloudrig | 26 | 0.03 | 49.37 | foot_L, 110.8 | yes, yes | 0.004 @9.5 | 0 | 1.4 / 1.5 | 0.57 / 0.61, state stays live (see notes) | 0.004 | no layer made, COMBINE, 0 |
| rigcreator | 27 | 0.04 | 47.43 | thigh_L, 47.5 | yes, yes | 0.096 @5.75 | 13 | 32.9 (83) / 36.6 (105) | 2.3 / 2.9, baked | 0.267 | yes, REPLACE->REPLACE, 0 |
| quadruped | 36 | 0.04 | 48.27 | DEF-front_thigh.L, 107.4 | yes, yes | 0.082 @4.25 | 25 | 18.2 (25) / 20.8 (43) | 0.32 / 0.38, baked | 0.144 | yes, COMBINE->COMBINE, 0 |
| tube T12 | 13 | 0.01 | 49.12 | t07, 57.6 | yes, yes | 0.113 @7.5 | 8 | 4.5 / 4.4 | 0.45 / 0.48, state stays live (see notes) | 0.113 | no layer made, COMBINE, 0 |
| tentacle wall, contact 3..11 | 13 | 0.01 | 49.12 | t07, 57.6 | yes, yes | **57.23 @8** | 32 | 108 (174) / 107 (144) | 6.6 / 6.8, baked | **57.23** | yes, COMBINE->COMBINE, 0 |
| tentacle wall, contact 42..51 (free part) | 13 | 0.01 | 49.12 | t07, 57.6 | yes, yes | 0.028 @47.75 | 36 | 19.4 (25) / 18.7 (23) | 3.0 / 2.9, baked | 0.237 | yes, COMBINE->COMBINE, 0 |
| biped steps, contact 3..11 (inside the scene's own left foot contact 1..11) | 30 | 0.04 | 2.95 | mixamorig:LeftUpLeg, 20.9 | pin NOT set, cleared yes | 0.038 @1.25 | 3 | 12.2 (24) / 12.1 (20) | 49.7 / 38.1, baked | 0.577 | yes, COMBINE->COMBINE, 0 |
| biped steps, contact 14..21 (free part) | 30 | 0.04 | 2.95 | mixamorig:LeftUpLeg, 20.9 | yes, yes | 0.824 @21 | 30 | 131 (290) / 113 (198) | 12.9 / 12.9, baked | 0.822 | yes, COMBINE->COMBINE, 0 |

Notes:
- Hold error above 1 mm: only tentacle wall with contact 3..11 (57.2 mm at frame 8, same in v61 and patch). Per frame (v61): 0.0 to 0.155 mm at frames 3 to 6.5; 25.8 / 26.9 / 27.9 / 28.7 mm at 6.75, 7, 7.25, 7.5; 57.0 / 57.2 at 7.75 / 8; 29.0 / 28.0 at 8.25 / 8.5; 55.3 at 8.75; 0.007 or less from 9 to 11. The scene already has a tip contact 15..39 on the same joint, so this test puts two contacts on one joint with a gap of 3 frames. The same chain without the wall animation holds to 0.113 mm, and the wall at frames 42..51 holds to 0.028 mm. The baked scrub gives the same 57.2 mm, so the bake copies it. Not investigated further.
- Other hold errors: largest are steps 0.82 mm (frame 21), rigcreator baked 0.27 mm. None above 1 mm.
- Bake on cloudrig and tube (both codes): bake_blocking returned ok, status "up to date", 3 of 9 slices, but state is "live" afterwards, no NLA track, layer keys 0. The expected state "baked" did not happen in these 2 launches. Hold error there is 0.004 and 0.113 mm, so the live solve already holds. Remove bake then has no layer and nothing to remove.
- Steps, contact 3..11: frame 3 is inside the scene's own left foot contact (1..11), so the toggle at 3 ended that contact (it became 1..2, off key 3), and the pie pin at frame 1 (inside the contact) was not set. That is the scene's design, not an error. The 14..21 row and the wall 42..51 row use free frames.
- Remove bake: layer track gone and action blend type unchanged in every launch where a bake was made. Animator action rows (rv.adiff before bake vs after remove) = 0 in every launch for both codes.
- Skin drag joint moves are larger than the 50 mm target because the touched section moves as a whole; not compared with a reference.

### v61 vs patch (job 2)
Every measured number except timing is identical between v61 and patch: joint moves, skin drag moves, pin results, hold errors (including 57.231), solved counts, bake state, baked hold errors, remove-bake rows. Only timing differs: ms per frame in the patch is 3 to 20 percent higher in arp, rigcreator and quadruped, equal or lower in the others; bake time differs by 0.1 to 0.6 s, and the first steps run was 49.7 s (v61) vs 38.1 s (patch) while the second run was 12.9 s vs 12.9 s. Single runs, not repeated.

## Job 3: launcher dry runs
launch_user_window.ps1 -DryRun on -Rig plain, -Rig rigify and all 8 launch json files: all 10 printed "DRY RUN would start: ... launch_user.py -- <kind> ...", a working copy path and a launch json path. File listing of v6_1_window\session and v6_1_window\tmp before and after: identical (neither folder exists, none was created). Output in out\dryrun.txt. -Rig plain and -Rig rigify read <work>/plain-chains/blends\A.blend and <rigs>\rigify__biped_light.blend (outside v6_1_window; the script checks they exist and did not throw).

## Job 4: stale paths (v6_0_window / v5_9_window), excluding review, tests\out, logs, tmp, *.blend, __pycache__
Runtime (code, launchers, launch json, scenes json, TRY_ME.md): 0 hits.
Test helper scripts (not used by the window at runtime):
- tests\p61\run_hl_v60ref.sh:3 sets W0 to v6_0_window (intended, builds the v6.0 reference).
- tests\rv\go.sh:3 uses v5_9_window.
- tests\rv\rr.sh:4 uses v5_9_window\tests\rv_run.
Historical mentions: FIX_REPORT_V5_9.md:5, FIX_REPORT_V6_0.md:3, FIX_REPORT_V6_1W.md:71.
Seen outside the asked pattern: code\run_bfa.sh points to wp_d_puppet\v5..., code\launch_window.ps1 to wp_d_puppet\v2... (old kit launchers, not used by launch_user_window.ps1). KIT_FILES.txt line 1 says "v6.0" for the v6.1 kit (text only).
