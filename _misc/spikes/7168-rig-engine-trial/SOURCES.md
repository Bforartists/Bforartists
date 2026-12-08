# Sources for FINDINGS_ENGINE_TRIAL.md

All paths are relative to the record folder. "Tester" = `engines/<e>/ENGINE_TRIAL.md` (or `own_recipe/OWN_RECIPE.md`); "Review" = `engines/<e>/review/REVIEW.md` (own: `own_recipe/review/REVIEW.md`). Where both exist the Review figure is the one used. Harness method: `method/HARNESS_REPORT.md` and `method/REVIEW.md`. Engine folders: rigify, arp, cloudrig, rigcreator, mixamo, own.

## Section 1 (terms) and section 3 (method)

| Figure or statement | File and place |
|---|---|
| Hop rule (parents free, IK chain depends on target, property read one hop to a leaf), goal at most 4 | `method/REVIEW.md`, section 4 instruction 6 and F1 "Which definition fits"; `engines/mixamo/review/REVIEW.md`, section 3 first paragraph |
| Depsgraph serial steps (D1) definition and "at least as large as B" | `method/REVIEW.md`, F1 table rows D1/D2 and the paragraph after it |
| Bendy handles not counted as hops, "+handles" | `own_recipe/review/REVIEW.md`, finding "What changes" 3 and section 3 table header; `method/HARNESS_REPORT.md` section 1B (full view) |
| Light rig rule, four options in the issue's words, "does the result work with no script... Rebuild keep animation" | Tracker issue #7168 text ("Problem", "What we decide", "How") |
| Rig description items asked in #7167 | Tracker issue #7167 text ("What we decide", "Keep in mind") |
| Harness sections A to F and what they count | `method/HARNESS_REPORT.md` section 1 (A to F); verdict labels `method/REVIEW.md` F5 and section 3 fix 6 |
| Same motion (leg IK/FK amounts, biped additions) | `method/REVIEW.md` section 4 instruction 5 |
| Rebuild protocol steps | `method/REVIEW.md` section 4 instruction 7; the test instructions (not included, see README), item 5 |
| Limits of the harness | `method/HARNESS_REPORT.md` section 4; `method/REVIEW.md` F2, F5, F6, F7 |
| Files used per engine | the test instructions (not included, see README), "Files"; Tester of each engine, header and "Files" sections; `engines/rigcreator/ENGINE_TRIAL.md` intro; `engines/mixamo/ENGINE_TRIAL.md` section 1 |
| Arm motions not equal across engines | `engines/cloudrig/review/REVIEW.md` F8; `engines/arp/review/REVIEW.md` R8; `engines/mixamo/review/REVIEW.md` section 5 configs table |
| Timing pending | All Testers "Not checked" (timings); `own_recipe/OWN_RECIPE.md` section 8 |

## Section 4 (light biped, leg, other files)

| Figure | File and place |
|---|---|
| Rigify biped 222 / 35 / 209 / 113, hops 13 (12), 25 of 35, depsgraph 30; leg 49 / 6 / 50 / 19, 9 (9), 6 of 6, 20; hand 101 / 21 / 76 / 40, 7 (7), 15 of 21; dog 283 / 46 / 263 / 146, 14 (14), 35 of 46 | `engines/rigify/ENGINE_TRIAL.md`, "Table per file" (four tables); confirmed `engines/rigify/review/REVIEW.md`, Verdict "What holds" |
| Rigify contents (22 bendy, tweaks, no face or fingers) | `engines/rigify/ENGINE_TRIAL.md`, biped and leg table "content" row |
| Auto-Rig Pro biped 338 / 72 / 256 / 194, 7 (5), 54 of 72, depsgraph 17; leg 85 / 21 / 59 / 53, 7 (6), 19 of 21, 17; hand 102 / 25 / 66 / 43, 7 (5), 21 of 25; dog 500 / 128 / 310 / 271, 7 (2), 38 of 128 | `engines/arp/ENGINE_TRIAL.md`, sections 2.1 and 2.2; confirmed `engines/arp/review/REVIEW.md`, "Depth (B)" table |
| Auto-Rig Pro contents (fingers 40 control bones, 15 twist, 18 bendy, 65 reference bones); 72 of 128 dog deform bones unweighted | `engines/arp/ENGINE_TRIAL.md` section 2.1 content table; `engines/arp/review/REVIEW.md`, "Size (A)" table and "Content-list correction" |
| 30 of 53 leg display drivers (Auto-Rig Pro) | `engines/arp/ENGINE_TRIAL.md` section 2.1 and 2.3 "Driver purposes" |
| CloudRig biped 242 / 29 / 208 / 264, 10 (8), 26 of 29, depsgraph 20; leg 53 / 6 / 48 / 53, 7 (7), 6 of 6, 18; hand 142 / 24 / 96 / 159, 6 (6), 24 of 24; dog 278 / 35 / 229 / 300, 10 (8), 28 of 35 | `engines/cloudrig/review/REVIEW.md`, section 1.1 table; `engines/cloudrig/ENGINE_TRIAL.md`, four "Table:" sections for depsgraph |
| CloudRig contents (16 twist-split, 37 hidden tweaks) and 35 of 53 / 172 of 264 bendy drivers | `engines/cloudrig/ENGINE_TRIAL.md`, biped table "content" and "What the drivers are for" |
| Rig Creator template 962 / 188 / 848 / 250, 12 (9), 172 of 188, depsgraph 23; contents (face 102, fingers 38, 78 twist, 139 bendy, 177 base bones) | `engines/rigcreator/ENGINE_TRIAL.md`, "Table: biped_light" |
| Rig Creator leg 12 / 4 / 6 / 0, 3 (2), depsgraph 6; hand 42 / 21 / 21 / 0, 2 (2); dog 76 / 30 / 38 / 0, 5 (3), 2 of 30 | `engines/rigcreator/ENGINE_TRIAL.md`, tables leg_single, hand_realistic, quad_dog |
| Mixamo rig biped 98 / 25 / 84 / 100, 5 (3), 6 of 25, depsgraph 13; heavy 168 / 65 / 114 / 100, 5 (4), 6 of 65; cut leg 29 / 6 / 26 / 32, 5 (4.5), 3 of 6; engine-made leg 31 / 6 / 28 / 32 | `engines/mixamo/ENGINE_TRIAL.md` section 0 table and section 3; `engines/mixamo/review/REVIEW.md` section 3 table |
| Mixamo contents; 84 of 100 shape drivers | `engines/mixamo/ENGINE_TRIAL.md` section 2 and section 0 "Drivers" |
| Own v2 biped 74 / 27 / 50 / 0 or 14, 4 (3), 0 over 4, depsgraph 8; leg 22 / 6 / 15 / 0 or 4, 4 (3), 8 | `own_recipe/review/REVIEW.md`, section 3 table; `own_recipe/OWN_RECIPE.md`, section 2 table |
| Own contents | `own_recipe/OWN_RECIPE.md` sections 1, 5, 6 |
| "Mixamo shallowest because deform bones copy one bone" | `engines/mixamo/review/REVIEW.md` section 8 ("1 hop from every deform bone") |

## Section 5 (lightest by own options)

| Figure | File and place |
|---|---|
| Rigify L4 42 / 40 / 15 / 8; B4 176 / 154 / 66 / 9; B2 192 / 169 / 97 / 12; FK-only leg 14 / 8 / 0 / 2, biped 82 / 46 / 0 / 4 | `engines/rigify/review/REVIEW.md`, "Lightest rigs Rigify can generate by itself" table |
| Rigify stages with no option; biped extra hops from parent-switch list | `engines/rigify/review/REVIEW.md`, finding R5 table and "What changes" 3, R6 |
| Auto-Rig Pro lightest 57 / 59 / 53 / 7; biped 210 / 208 / 184 / 7; 203 with spine count 1; toes removal took 28 bones | `engines/arp/review/REVIEW.md`, "Changes" 5, "Depth (B)" last row, finding R3 |
| Limb Options TypeError and stand-in | `engines/arp/review/REVIEW.md`, "Changes" 1, finding R2 |
| CloudRig lightest leg 35 / 30 / 16 / 5 (31 / 27 / 13 / 5); biped 160 / 138 / 58 / 8 (144 / 126 / 46 / 8); step list; floor causes; 3.9 deg foot offset | `engines/cloudrig/review/REVIEW.md`, section 1.2 and F3, F4 |
| Rig Creator chain generator and stretch toggle; dog 5 hops cause | `engines/rigcreator/ENGINE_TRIAL.md` depth section; `engines/rigcreator/review/REVIEW.md` "Changes" 8 |
| Mixamo engine-made leg 31 / 28 / 32 / 5; legs-only 60 / 56 / 64 / 5; hand edits 4 hops depsgraph 9, 3 hops, leg 31 / 25 / 5 / 3; 0.075 mm; options only set default | `engines/mixamo/review/REVIEW.md`, section 3 table and bullets |
| Own leg 22 / 15 / 0 / 4 and biped 74 / 50 / 0 / 4; cost of each hop | `own_recipe/OWN_RECIPE.md`, section 2 "Which requirement costs which hop" |

## Section 6 (rebuild)

| Figure | File and place |
|---|---|
| Rigify button results (action unassigned, NLA 0, 0 actions saved, 35.4 / 8.9, 29.8 / 16.6, biped 70.0 mm / 20.0 deg, dog 40.6 mm, 15 hand finger controls, 17 renamed bones, 4 curves, 73 entries, 229.5 mm) | `engines/rigify/review/REVIEW.md`, "Rebuild through the button" table, findings R1, R4; `engines/rigify/ENGINE_TRIAL.md`, "Rebuild result" tables and finding 5 |
| Rigify wrapper (about 400 lines, 0.000 to 0.001 mm, renames, 3.6 to 51.5 mm, 25.0 mm, failed maps 126.9 and 56.6 mm, 9 of 9, baseline 38 to 226 kB, two-way fallback) | `engines/rigify/review/REVIEW.md`, "Rebuild through the wrapper" table, R1, R2, R3 |
| Auto-Rig Pro Match to Rig behaviour, reset B-Bone 4 to 1, IK stretch 0.37 to 0.993, shape scale 2 to 1, renamed reference skipped, dog lips 27 mm / 120 deg, right side follows | `engines/arp/review/REVIEW.md`, "Changes" 1, 2, 7 and the "What survives a press" paragraph; `engines/arp/ENGINE_TRIAL.md` section 4.1 remarks |
| Auto-Rig Pro wrapper results (rename back, 84 to 0.005, 104 to 0.001, 49 vs 17 mm) | `engines/arp/review/REVIEW.md`, "Wrapper around the engine's rebuild" table and the Rebuild table rows |
| Unscaled-armature action unlink (read only) | `engines/arp/review/REVIEW.md`, wrapper table row 1 |
| CloudRig button results (841 / 801 mm, 28.7 / 3.5, 50.1 / 35.0, NLA 203 / 250 mm, 106 / 100 mm, 365 mm, 180 to 534 mm, 418 to 784 mm, 73 vertices 210 mm, 177 deg 85 / 96 mm) | `engines/cloudrig/review/REVIEW.md`, "Changes" 1 and section 1.3 table |
| CloudRig what the engine keeps; wrapper about 330 lines and what it did not restore | `engines/cloudrig/review/REVIEW.md`, section 1.3 last paragraphs, F2 |
| Rig Creator Reset Armature 9.08 / 5.7 / 0.006 mm, 206 of 207, wrapper 0.0, 0.445 mm; chain rerun 12 to 20 bones, 203.0 mm / 30.0 deg; chain wrapper results; weights 24.9 mm | `engines/rigcreator/review/REVIEW.md`, "Changes" 6 and "Rebuild" tables; `engines/rigcreator/ENGINE_TRIAL.md`, "Rebuild" table |
| Mixamo button results (poll false, Zero Out 100 drivers, Reconnect 29.8 / 59.7 mm, 6 widgets per press) | `engines/mixamo/review/REVIEW.md`, section 1 operator table |
| Mixamo strip-and-press (action unassigned, 829 mm / 92 deg) | `engines/mixamo/ENGINE_TRIAL.md`, section 5 protocol table |
| Mixamo wrapper (nine steps, 0.008 / 0.0002 mm, 194 mm, 0.012 mm, 42.5 mm, 0.004 mm, widgets 23 to 31) | `engines/mixamo/review/REVIEW.md`, section 1 wrapper steps and table |
| Own builder deletes actions; 70-line wrapper; 4 of 4 drivers lost; 318 mm; 42.5 mm | `own_recipe/review/REVIEW.md`, finding F8 |
| Common wrapper needs (IDs, manifest) | `engines/rigify/review/REVIEW.md` R1 ("stable id per metarig bone", JSON string); `engines/cloudrig/review/REVIEW.md` F2 (persistent id, manifest); `engines/mixamo/review/REVIEW.md` section 1 steps 4 to 6; `engines/arp/review/REVIEW.md` wrapper table; `engines/rigcreator/review/REVIEW.md` chain table note on naming rule |

## Section 7 (add-on off, drivers, snapping, parent switching)

| Figure | File and place |
|---|---|
| Rigify add-on on/off 0.0 on four files; UI script contents; use_module | `engines/rigify/review/REVIEW.md` R7; `engines/rigify/ENGINE_TRIAL.md`, "Add-on on and off" |
| Rigify finalize script `exec()` | `engines/rigify/review/REVIEW.md`, R2 item 5 |
| Auto-Rig Pro on/off 0.0, 145 operators, 195 properties, handler | `engines/arp/review/REVIEW.md` R5; `engines/arp/ENGINE_TRIAL.md` section 5 |
| CloudRig on/off 0.0, `cloudrig.py` operators, switches on `Properties` bone | `engines/cloudrig/review/REVIEW.md` F6; `engines/cloudrig/ENGINE_TRIAL.md`, "Add-on on and off" |
| Rig Creator on/off table (0.44 mm, 254.6 mm / 81.8 deg, 173 bones, 72.9 mm face) and 12 of 21 controls | `engines/rigcreator/ENGINE_TRIAL.md`, "Add-on on and off" and summary 3; `engines/rigcreator/review/REVIEW.md` "Holds" and finding 1 |
| Mixamo on/off 0.0, auto-snap 197.13 / 0.0038 mm, 12 snap operators | `engines/mixamo/review/REVIEW.md` sections 2 and 4 table; `engines/mixamo/ENGINE_TRIAL.md` section 6 |
| Own v2 not run for E and F | `own_recipe/OWN_RECIPE.md`, section 8 |
| Driver verdicts (Rigify 19/113/40/146; ARP 53/194/43/271; CloudRig 53/264/159/300; Mixamo 32/100/100; own 0/4/14) | Tester tables of each engine (sections named above); `engines/arp/review/REVIEW.md` "Changes" 4; `engines/cloudrig/review/REVIEW.md` section 1.4 and F5 |
| Rig Creator 250 unresolved without the add-on, 229 respond and 21 stale with it, same in the add-on's asset | `engines/rigcreator/review/REVIEW.md`, "Drivers of the template" table, "Changes" 1 |
| Mixamo generic snap 0.0038 / 0.057 / 0.062 mm | `engines/mixamo/review/REVIEW.md`, section 4 table and method |
| Own snap operator 40 lines, 0.02 / 0.05 / 0.012 mm, 122 mm with parent switch, pole rule code | `own_recipe/OWN_RECIPE.md` section 1 "Snap data"; `own_recipe/review/REVIEW.md` F1 |
| Rigify stretch 0.977, 27.2 / 14.9 mm, 0.051 / 0.011 mm, 3.7 percent | `own_recipe/review/REVIEW.md`, F1 table; `own_recipe/OWN_RECIPE.md` section 5 stretch row |
| CloudRig arm "IK mismatched with FK" | `engines/cloudrig/review/REVIEW.md` F5 |
| Rig Creator `LEGS_IKAFK_L` returned FINISHED, changed nothing | `engines/rigcreator/ENGINE_TRIAL.md`, "Add-on on and off" last paragraph |
| Parent switch methods per engine | `engines/rigify/ENGINE_TRIAL.md` option 4 notes; `engines/cloudrig/ENGINE_TRIAL.md` driver groups table; `engines/arp/ENGINE_TRIAL.md` section 5 and 7; `engines/rigcreator/review/REVIEW.md` int/enum note; `engines/mixamo/review/REVIEW.md` "Smaller corrections"; `own_recipe/OWN_RECIPE.md` section 5 |
| Keep-transform 122.5 / 231.5 mm / 33.5 deg, 0.0005 mm, 1.04 deg, 15 lines | `own_recipe/review/REVIEW.md`, F6 table and text |
| Hop effect of parent switches (4 to 5; 38 deform bones) | `own_recipe/review/REVIEW.md`, F7 |

## Section 8 (silent failures)

| Item | File and place |
|---|---|
| Rigify items | `engines/rigify/review/REVIEW.md`, R1, R3, R4; `engines/rigify/ENGINE_TRIAL.md` summary 5, 6, 7 |
| Auto-Rig Pro items | `engines/arp/review/REVIEW.md`, "Changes" 1, 2, 7, "Corrected tables" Rebuild rows, wrapper table, R2 |
| CloudRig items | `engines/cloudrig/review/REVIEW.md`, "Changes" 1, F1, F4, F5 |
| Rig Creator items | `engines/rigcreator/review/REVIEW.md`, "Changes" 1, 4, 6 and finding 5; `engines/rigcreator/ENGINE_TRIAL.md` summary 5 |
| Mixamo items | `engines/mixamo/review/REVIEW.md`, "Changes" 7, section 1 table, section 2 "Caution" |
| Own items | `own_recipe/review/REVIEW.md`, F1, F7, F8, F9, section 2 "Parts the reviewer wrote", "What had to be worked around" |

## Section 9 (licence)

| Item | File and place |
|---|---|
| Rigify GPL-2.0-or-later, 0.6.10 | `engines/rigify/review/REVIEW.md` R9; `engines/rigify/ENGINE_TRIAL.md` header and option 4 |
| Auto-Rig Pro licence texts, asset split, purchase terms not checked | `engines/arp/review/REVIEW.md` R4; `engines/arp/ENGINE_TRIAL.md` section 7 Licence |
| CloudRig GPL-3.0-or-later, 106 of 111 files, copyright line, Bforartists GPL-3 as a whole, extension not bundled | `engines/cloudrig/review/REVIEW.md` F9 and F6; `engines/cloudrig/ENGINE_TRIAL.md` option 4 notes |
| Rig Creator licence | `engines/rigcreator/ENGINE_TRIAL.md`, option 4 Licence; reviewer scope note in `engines/rigcreator/review/REVIEW.md` last line ("licence texts... not in this review's scope") |
| Mixamo licence | `engines/mixamo/review/REVIEW.md` section 6 and "Smaller corrections"; `engines/mixamo/ENGINE_TRIAL.md` section 8 Licence |
| Shipping without add-on | Section 7 sources above; `engines/rigcreator/ENGINE_TRIAL.md` option 4 last bullet |
| Rigify text block size 69 to 93 kB | `engines/rigify/ENGINE_TRIAL.md`, per-file tables "text blocks" |

## Section 10 (own recipe)

| Figure | File and place |
|---|---|
| Builder about 400 lines (408) | `own_recipe/OWN_RECIPE.md` Summary; `own_recipe/review/REVIEW.md` section 2 |
| Size and hops, slider adds no hop | `own_recipe/review/REVIEW.md` Verdict "What holds", F7 |
| 15 poses, 0.0 mm, FK leak 0.0, pole search 1666 / 466 | `own_recipe/review/REVIEW.md` F2, F3 |
| Seven parts built, digitigrade 17 bones 2 hops | `own_recipe/review/REVIEW.md` section 2 table |
| Withdrawn claims, right-arm rows | `own_recipe/review/REVIEW.md` Verdict "What changes" 1 to 4, F1, F2 |
| Foot bank 15.7 to 16.1 / 36.7 to 37.2 mm, data patch 2 bones 2 constraints per foot | `own_recipe/review/REVIEW.md` Verdict defect 5, F4 |
| Forearm twist numbers | `own_recipe/review/REVIEW.md` F5 |
| Heel roll -80 crush, volume loss, roll past 60 deg | `own_recipe/review/REVIEW.md` "Also found", F4 |
| Hop budget table | `own_recipe/review/REVIEW.md`, section 3 table |
| Production estimate 150 to 165 bones, 5 to 6 hops | `own_recipe/review/REVIEW.md`, section 4 |
| Code needed besides recipes | `own_recipe/review/REVIEW.md`, section 4 "Code option 1 needs besides recipes"; sections F1, F6, F8 |

## Section 11 (option cost table)

Every cell repeats a figure from sections 4 to 10; sources are those sections. Extra items: fork size "about 50,000 lines" (`engines/cloudrig/ENGINE_TRIAL.md` option 4 "Source size"; `engines/cloudrig/review/REVIEW.md` section 3); CloudRig and Rigify "what this engine would cost us" paragraphs (`engines/cloudrig/review/REVIEW.md` section 3; `engines/rigify/review/REVIEW.md` "What this engine would cost us"); Auto-Rig Pro cost (`engines/arp/review/REVIEW.md` "What this engine would cost us"); Rig Creator and Mixamo cost sections (same names in their reviews). "About 27 components" (`engines/cloudrig/review/REVIEW.md` section 3 "27 component modules").

## Section 12 (rig description)

| Item | Findings it rests on |
|---|---|
| 1 identity | Rigify rename numbers (`engines/rigify/ENGINE_TRIAL.md` finding 5, `engines/rigify/review/REVIEW.md` R3); CloudRig rename (`engines/cloudrig/review/REVIEW.md` 1.3 rows); ARP skip (`engines/arp/review/REVIEW.md` "Changes" 2); Mixamo skip (`engines/mixamo/review/REVIEW.md` rebuild table); Rig Creator chain rename 7 of 21 (`engines/rigcreator/review/REVIEW.md` chain table) |
| 2 switches | Rigify 35.4 mm; CloudRig 841 mm; Mixamo 829 mm; Rig Creator 254.6 mm and the rule in "The rule for a rig description and a supported rig check" item 6 |
| 3 stretch | `own_recipe/review/REVIEW.md` F1 |
| 4 both routes | `engines/mixamo/ENGINE_TRIAL.md` section 2 mechanism paragraph; `engines/arp/review/REVIEW.md` "Changes" 4; `own_recipe/OWN_RECIPE.md` section 1 bone table |
| 5 rest offsets | `engines/mixamo/review/REVIEW.md` section 4; `own_recipe/OWN_RECIPE.md` section 1 "Snap data" |
| 6 rebuild restore list | Section 6 sources; `engines/rigcreator/review/REVIEW.md` "Rebuild" first table |
| 7 weights | `engines/arp/review/REVIEW.md` wrapper table; `engines/rigify/review/REVIEW.md` R2 items 1 and 2; #7167 "Keep in mind" |
| 8 parent switching | `own_recipe/review/REVIEW.md` F6, F7 |
| 9 rotation modes | `engines/rigify/review/REVIEW.md` R4; `own_recipe/review/REVIEW.md` section 2 "Other fixed behaviour" |
| 10 mirroring | `engines/arp/ENGINE_TRIAL.md` section 4.1 remarks; `own_recipe/review/REVIEW.md` section 2 item 2 |
| 11 supported rig check | `engines/rigcreator/review/REVIEW.md`, "The rule for a rig description and a 'supported rig' check" items 1 to 6; 865 mm from "Changes" 5 |
| 12 version and baseline | `engines/rigify/review/REVIEW.md` R1 last paragraph; `engines/cloudrig/review/REVIEW.md` F2 limit (a); #7167 "What we decide" |
| 13 design rules | `own_recipe/review/REVIEW.md` F7 and section 4 item 3 |

## Section 13 (overturned)

Each row names the tester's claim and the reviewer's number. Sources: Harness rows `method/REVIEW.md` Verdict and F1 to F3, section 2.1 and 2.2; Rigify rows `engines/rigify/review/REVIEW.md` "What changes" 1 to 4, R4, R5, R6; Auto-Rig Pro rows `engines/arp/review/REVIEW.md` "Changes" 1 to 7; CloudRig rows `engines/cloudrig/review/REVIEW.md` "Changes" 1 to 6, F5, F7, F8; Rig Creator rows `engines/rigcreator/review/REVIEW.md` "Changes" 1 to 8; Own rows `own_recipe/review/REVIEW.md` Verdict "What changes" 1 to 4 and defects 5 and 6, F9; Mixamo rows `engines/mixamo/review/REVIEW.md` "Changes" 1 to 7. The tester claims quoted come from the matching `ENGINE_TRIAL.md` or `OWN_RECIPE.md` summary.

## Section 14 (not checked)

Collected from the "Not checked" and "Unproven" lists: `engines/rigify/review/REVIEW.md` "Not checked"; `engines/arp/review/REVIEW.md` "Unproven / not checked"; `engines/cloudrig/review/REVIEW.md` "Unproven / not checked"; `engines/rigcreator/review/REVIEW.md` "Unproven" and last line; `engines/mixamo/review/REVIEW.md` section 8 "Not checked"; `own_recipe/review/REVIEW.md` section 5; `method/REVIEW.md` last paragraph; the Testers' "Not checked" sections. The open dog driver: `engines/arp/ENGINE_TRIAL.md` section 2.3 (21 "no response", 20 leg drivers plus the jaw retract scale) against `engines/arp/review/REVIEW.md` "Changes" 4 (explains 20).

## Section 15 (credits)

| Item | File and place |
|---|---|
| CloudRig copyright line | `engines/cloudrig/ENGINE_TRIAL.md`, option 4 "Licence" |
| Mixamo copyright line, README based on Adobe's add-on, Adobe service name | `engines/mixamo/review/REVIEW.md` section 6; `engines/mixamo/ENGINE_TRIAL.md` section 8 "Licence" |
| Rigify licence line | `engines/rigify/review/REVIEW.md` R9 |
| Rigify, Auto-Rig Pro, Rig Creator authors and copyright | `scripts/addons_core/rigify/__init__.py` (Bforartists source); `blender_manifest.toml` and `__init__.py` of the Auto-Rig Pro 3.72.37 and Rig Creator 1.5.3 copies used in the trial (headers and manifests only) |
| (former row) Auto-Rig Pro, Rig Creator: no author quoted in the reports | `engines/arp/review/REVIEW.md` R4; `engines/rigcreator/ENGINE_TRIAL.md` option 4 "Licence" |
