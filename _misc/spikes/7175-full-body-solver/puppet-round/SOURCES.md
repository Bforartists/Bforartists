# Sources for FINDINGS_PUPPET_ROUND.md

Paths are relative to the puppet research folder. Abbreviations used below.

| Short | File |
|---|---|
| R1 | `PUPPET_REPORT.md` (version 1 tester) |
| RV1 | `review_method/REVIEW.md` (review of version 1) |
| R2 | `v2/PUPPET_REPORT_V2.md` (version 2 tester) |
| RV2 | `v2/review/REVIEW.md` (review of version 2) |
| R3 | `v3/PUPPET_REPORT_V3.md` (version 3 kit and Rigify reference) |
| G3 | `v3/MAP_GUIDE.md` |
| E-mx, E-arp, E-cr, E-rc | `v3_engines/<mixamo, arp, cloudrig, rigcreator>/ENGINE_PUPPET.md` (engine tester reports) |
| V-mx, V-arp, V-cr, V-rc | `v3_engines/<mixamo, arp, cloudrig, rigcreator>/review/REVIEW.md` (engine reviews) |

"Table" and "section" refer to headings inside the named file. Labels such as N1, D1, K1, R1 or F1 inside an entry are the defect or fix numbers used in the named review; R1 to R7 as fixes (version 1 review) are not the report abbreviation R1. Result files named in a review (for example `out/starts_v2.json`) sit beside that review and are the origin of the review's number.

## Section 1 (Terms)

| Item | Source |
|---|---|
| Puppet, map, press pose, relative write, absolute write | R3 "What v3 is" (F1 row); G3 "Terms", "Fields"; RV2 "Fixes applied to a copy" (F1, F2); RV1 "Findings" 1 |
| Touch test, start, user-made pose | RV2 "Terms" and "What changes" 1; R3 "Reference table: rig-level tests" |
| Pin, pinned foot moved, target miss | G3 "pins"; V-arp "Terms"; R3 "Pinned parts and target miss" |
| IK target gap | V-mx "Causes" 1; V-arp "Causes" 1 |
| Write mode | R2 "Write modes" table |
| Remembered pose, state key | R2 "What v2 changes" (remembered pose row); RV2 "What changes" 7; R3 F2 row |
| Return magnet | R2 "Drift" (return magnet paragraph); RV2 "What changes" 6 |
| Read bone | V-arp "The map, joint by joint"; V-cr "Every honest map" (maps LIKO, PJO) |
| Fit shift, skinned mesh error, lag, drift | R2 "Definitions"; R1 "How it was done" |
| Write every move, write on release | R1 "How it was done" (Part 2 variants a and b); R2 "Window: corrected clock" |
| Gain, clamp | G3 "fk"; R3 "Pinned parts" (limit_clamp_deg, 2 deg) |
| Character height 1788 mm, Mixamo 1854 mm | R1 header; E-mx header |

## Section 2 (Short answer)

| Bullet | Source |
|---|---|
| FK fit 0.00, 0.004, 0.003 mm | R3 "Reference table: the v2 steps"; E-mx table row 14; E-arp table row 14 |
| Round trip 0.0000 mm | R1 "T3 round trip"; R2 "Round trip through keys" |
| IK keys hold 0.01 to 0.16 mm; FK keys slip 19 to 20 mm | R1 T4; R2 "Foot hold over time"; E-mx row 18; E-arp row 18; E-cr row 18; E-rc row 18 |
| Map effort 10 to 40 minutes | E-mx "How long the map took"; E-arp same; E-cr same; E-rc same |
| Tester map choice part of failure | V-arp "Verdict", table row "upper arm joint bone"; V-cr "Verdict"; V-rc "Verdict"; V-mx "Verdict" (map right) |
| Location zeroed 30 to 54 mm | V-mx "New defects" N1; V-arp "New defects" D1; V-rc "New defects" N1 |
| Body rotation reset, poles 321 mm | V-mx N2; V-arp D2 and "What changes" row 3; V-cr K2; V-rc N2 |
| Euler and quaternion, 401 to 2109 mm | V-mx N3; V-arp D3; V-cr K3 and "Starts the tester did not try"; V-rc N3q and Keys table |
| Touch results 0.025, 0.0045, 0.0051 mm | E-mx row 4; E-arp row 4; E-rc row 4 |
| Pin failures 88 to 91 mm, rig alone 89.4, 92.7 | V-mx "Causes" 1 table; V-arp "What changes" row 5; V-cr section 4 table |
| Drift 64 to 453 mm | E-rc row 11 (crouch 64.0); E-cr row 11 (reach+crouch 452.5, crouch 66.4); E-arp row 11; E-mx row 11 |
| Magnet bit for bit, 30 mm off-path 93 to 103 mm | E-mx row 12; E-arp row 12; E-cr row 12; E-rc row 12; V-arp "What holds" |
| Limits stop hips drag 43 to 89 mm | V-mx "What changes" (49.4); V-arp "What changes" (43.3, 88.8); V-rc "Causes" 5 (56.8) |
| Read bone: 22.37 to 0.035 deg, 0.002 mm | V-arp "What changes" row 6; V-cr "What changes" (twist row) |
| CloudRig spine, 0.25 mm and 0.00 touch | V-cr "Verdict", "What changes", section 3 table |
| Rig Creator spine1, 32.7 to 0.015 mm | V-rc "What changes" and "Causes" 1 table |
| Rig Creator IK state, 0.007 mm, 0.45 mm, 152 to 1108 mm | V-rc "Add-on on" tables |
| Speed 17, 55, 132 ms; 14 to 21 ms; 5.5 times | R2 "Window: corrected clock"; RV2 "What changes" 4; V-rc "What this rig teaches" (cost paragraph) |
| Format limits | G3 "What the format cannot express"; V-mx, V-arp, V-cr, V-rc "What the map could not say" sections |

## Section 3 (What was tested and how)

| Item | Source |
|---|---|
| Build, headless flags, window run counts | R1 header and "Part 2 setup"; RV1 header and last paragraph (seven runs); R2 header (two window runs); RV2 header (one window run); R3 header; all engine reports first paragraph |
| Version 1 description, R1 to R7 | R1 "How it was done"; RV1 "Required fixes before the engine runs" |
| Version 2 description | R2 "Summary" and "What v2 changes" |
| Defects D1 to D9, F1, F2 | RV2 "New defects", "Fixes applied to a copy" |
| Version 3 description, C3, rig-level tests, 171 starts | R3 "What v3 is", "Reference table: rig-level tests" |
| Per-rig tester and reviewer | Header of each E-* and V-* file; R3 "The review's own scripts on v3 code"; V-arp "What holds" (22 files identical) |
| 12 CloudRig map variants | V-cr map table and Files |
| Test definitions | R1 "Definitions"; R2 "Definitions"; R3 section titles; G3 "Running things" |

## Section 4 (Results per rig table)

| Row | Rigify | Mixamo | Auto-Rig Pro | CloudRig | Rig Creator |
|---|---|---|---|---|---|
| Map effort | R3 "Map corrections" (4 corrections, first check 4 problems) | E-mx "How long the map took", "Map corrections" | E-arp "How long the map took", "Every map correction" | E-cr "How long the map took", "Map corrections"; V-cr "Every honest map I tried" | E-rc "How long the map took", "Map corrections"; V-rc "What changes" row 1 |
| FK fit | R3 v2 steps table (0.00); R2 "Fit shift, FK" (17.2 deg) | E-mx row 14 | E-arp row 14; V-arp "What changes" row 6 (0.035 deg) | E-cr row 14; V-cr "Every honest map" table (10.23, PJO 0.00) | E-rc row 14; V-rc "Causes" 1 table |
| Skinned mesh | R3 v2 steps table (18.12) | E-mx row 14 | E-arp row 14 | E-cr row 14 | E-rc row 14; V-rc "What changes" row 4 |
| IK fit as found | R3 v2 steps table (28.29, 0.52) | E-mx row 15 | E-arp row 15 | E-cr row 15 (tester map, kit); V-cr "Every honest map" table (IK state columns, best map) | V-rc "Add-on on" table (30.28, 13.61) |
| Touch, kit starts | R3 touch table (89.19, 171) | E-mx row 4 (159 starts) | E-arp row 4 (148) | E-cr row 4 (112.25); V-cr section 3 table (0.23, 151 starts) | E-rc row 4 (78); V-rc "Causes" 1 table (0.0057, 81) |
| Touch, wider starts | RV2 "What changes" 1 and "Fixes" table (18 starts, 0.00) | V-mx "What changes" row 1 and "Starts the tester did not try" | V-arp "What changes" rows 2 and 3 | V-cr section 5 table (143.66 / 540.85, 65.43 / 182.31) | V-rc "Blind spots" table |
| Pinned feet | R3 pinned table (0.01 / 0.45) | E-mx row 6 | E-arp row 6 | E-cr row 6; V-cr section 3 table | E-rc row 6; V-rc "Add-on on" table |
| Target miss | R3 pinned table | E-mx row 7 | E-arp row 7 | E-cr row 7; V-cr "What changes" | E-rc row 7; V-rc "What changes" |
| Hips-drag cause | R3 pinned table note (foot Y, 88.8) | V-mx "Causes" 1 | V-arp "Causes" 1 | V-cr section 4 | V-rc "Causes" 4 and 5 |
| Stretch off | R3 stretch table (96.8, 150.3); RV2 "What changes" 2 (115.9) | E-mx row 10 | E-arp row 10 | E-cr row 10 | E-rc row 10 (not run) |
| Puppet drift | R3 drift table (97.7 / 29.8 / 128.6 / 32.8) | E-mx row 11 | E-arp row 11 | E-cr row 11 | E-rc row 11 |
| Rig drift, re-read | R3 text under drift table (94.5 / 60.0) | E-mx row 13 | E-arp row 13 | E-cr row 13; V-cr section 3 table (220.9 / 16.1) | E-rc row 13 |
| Lag | R3 v2 steps table (29.46) | E-mx row 16 | E-arp row 16 | E-cr row 16 | E-rc row 16 |
| Foot hold | R2 "Foot hold over time" (0.15, 18.99); V-arp "What changes" row 7 (103.24) | E-mx row 18; V-mx "What changes" (107.05) | E-arp row 18 | E-cr row 18 | E-rc row 18 |
| What the map could not say | R3 "What the format cannot express" via G3; RV1 sections 9; R3 touch table notes | V-mx "What this rig teaches"; E-mx "What the format could not express" | V-arp "What the map could not say"; E-arp "What could not be mapped" | V-cr "What the format could not say"; E-cr "What could not be mapped" | V-rc "What this rig teaches"; E-rc "What could not be mapped" |

## Section 5 (Defects of the tool)

| Subsection | Figures and where |
|---|---|
| 5.1 Location zeroed | Mixamo 50.0, 30.0, 40.0 mm, 201 vs 157, patched copy 0.000 and 0.03 to 1.48: V-mx N1 row and "Starts the tester did not try". Auto-Rig Pro 53.6 mm: V-arp "What changes" row 2, D1. Rig Creator 30.8 to 33.3, 30 mm: V-rc "Blind spots" table, N1. Rigify free location: V-mx N1 row ("Rigify's mapped FK controls also have free location"); V-arp D list note "Whether Rigify's FK controls have free location was not checked"; Rigify lock flags: V-mx `out/rigify_locks.log` |
| 5.2 Body rotation | Mixamo 30 deg, 67, 147 to 293, 71.5 / 87.8, patched 0.42 / 0.59: V-mx N2 and "Starts the tester did not try". Auto-Rig Pro 35 deg, 321 mm: V-arp "What changes" row 3, D2. CloudRig 65 / 182, 144 / 541: V-cr section 5 table, K2. Rig Creator 25.6 to 96.1, 129 to 191, 114.5: V-rc N2 and "Blind spots" table. Rigify code reading: V-cr K2 |
| 5.3 Euler and quaternion | Mixamo -175, 506 / 578, 1609 / 2023: V-mx N3. Auto-Rig Pro 6.0 to 59.2 deg, 94 to 890 mm, 3.7 to 4.8: V-arp "What changes" row 4, D3. CloudRig 401 mm: V-cr section 5 table, K3. Rig Creator 1409 to 1442, 1853, 2109, 172 deg: V-rc keys table, N3q. Rigify controls (head XYZ, shoulders YXZ): V-mx N3 row |
| 5.4 Blended switch | Mixamo: V-mx N5 row and "Starts the tester did not try". Auto-Rig Pro: V-arp D6 and "Starts the tester did not try" table. Rig Creator float, mixed not checked: V-rc "Not checked" |
| 5.5 IK gap | Mixamo table: V-mx "Causes" 1 table and "What changes" row 3. Auto-Rig Pro: V-arp "What changes" row 5. CloudRig: V-cr section 4 table. Rig Creator 88.9 mm (hips miss) and 0.45 mm (pinned foot): V-rc "Add-on on" table and the paragraph under it ("no gap problem"); `review/out/kit_on_ik/pinned_rig_pinned.json`. Rigify 0.45: R3 pinned table. Stretch on: V-arp row 5; V-cr section 5 table. Snap fix: V-arp row 5 ("up to 90 mm of mesh"); V-mx "Causes" 1 (3 to 32 deg, 45.54, 56.84). Arm gap: V-arp row 5 last sentence; V-mx "What changes" row on hand miss |
| 5.6 Gain | V-cr K1; "Every honest map I tried" table; section 3 headline rows; "What changes" rows 1 and 2 |
| 5.7 Scale and lengths | Rig Creator: V-rc "Blind spots" table (scaled 1.15 and others), N9. Auto-Rig Pro: V-arp D7 and "Pose-changing properties" |
| 5.8 Limits | Rigify 42.9 and 40 deg: RV1 section 10. Rigify 88.8 mm: R3 pinned table text. Mixamo: V-mx "Causes" 3. Auto-Rig Pro: V-arp "What changes" rows 7 and 8, D10. Rig Creator 56.8: V-rc "Causes" 5. CloudRig boxes 0.45, 0.4 rad: V-cr "Remaining small misses" |
| 5.9 Read clamp, straight knee | Mixamo 82.6, 23.9, 49.1: V-mx "Causes" 2 and "Starts the tester did not try". Auto-Rig Pro 31.64: V-arp "Starts the tester did not try" table. Rig Creator 86.8, 72.5, 89.1, 1.47, 62.2, 43.1: V-rc "Causes" 4, N10. Rigify 8.83: R3 touch table |
| 5.10 Deform read bones | Rigify twist: RV1 section 6; R2 "Fit shift, FK" table (17.2 deg); RV2 section 3 (27.0). Auto-Rig Pro: V-arp "What changes" rows 6 and 7 (22.37, 0.035, 0.14, 76 to 34, 90 to 37), D11. CloudRig: V-cr "What changes" row on twist (3.0 of 30, 137, 245, 0.002, 0.12, 0.15). Rig Creator 12.2 deg, eyes: V-rc "Causes" 2 and 3. Check refusal: V-arp D9; V-cr K5 |
| 5.11 Flip-mode absolute write | Rigify: R3 "Open items" 2. Mixamo: V-mx N6 |
| 5.12 Beyond reach | Rigify v2: RV2 "What changes" 8 table. Rigify v3: R3 "Open items" 1. Auto-Rig Pro: V-arp "What changes" row 9 (knee). CloudRig 30.0: E-cr "What failed" 6. Rig Creator 30.0: E-rc row 20. Knee jump at move 0: RV2 "What changes" 8 |
| 5.13 Drift and magnet | Version 1 pull to rest: RV1 findings 1 and 8. Version 2 default: R2 "Drift" paragraphs and tables; RV2 "What holds" row on drift. Other rigs: section 4 sources. Magnet cache and off-path: RV2 "What changes" 6; R3 "Return magnet"; E-mx row 12; E-arp row 12; E-cr row 12; E-rc row 12. Through the rig: R3 under drift table |
| 5.14 Other defects | Rest prior and orientation pins: RV1 findings 1 (100 to 470); R2 summary (189 to 503). Starts losing over 1 mm: R3 touch text (95); E-arp row 4 (90 of 148); E-cr row 4 (77 of 144); E-rc row 4 (34 of 78); E-mx row 4 (48). F1 numbers: RV2 "Fixes" table. State key: RV2 "What changes" 7; V-arp D5; V-cr "What changes" row on memory; R3 remembered pose table (213). IK stretch: RV1 finding 2; RV2 "What changes" 2; R3 stretch table. Lag: R2 lag row. Undo: R2 "Undo steps per drag". Hard-coded biped: RV1 finding 9; RV2 "What is still hard-coded". Writer: R2 "Writer: parentless controls"; E-mx row 21; E-arp row 21; E-cr row 21. Unlisted body controls: R3 touch table "What is not 0.00" |

## Section 6 (Defects of the tests)

| Row | Source |
|---|---|
| Starts built from the map only | V-mx N7; V-rc "N7 again"; V-arp D8; R3 "What is still not data-driven" |
| Touch looks only at current frame | V-mx N7 |
| v1, v2 touch from solver poses | RV2 "What changes" 1 and "Fit for the four engine runs?"; RV2 section 11 item 1 |
| Probe skips, moves up, stops at 12 | V-arp D8; V-rc "Blind spots" table and N7 |
| Mixamo unwritten starts in FK | V-mx "What changes" row 2 and "Causes" 5 |
| Memory test artefact | V-arp "What changes" row 1, D4 |
| CloudRig memory labels | V-cr K7; "What changes" row 5 |
| CloudRig stored state not tested | V-cr K6 |
| Rig Creator no IK starts | V-rc "What changes" row on touch starts, N7 again |
| check positions only | V-rc N11 |
| check toe_L axis | V-cr K4; E-cr "Map corrections" check quirk |
| check refuses non-deform | V-arp D9; V-cr K5 |
| Within/beyond limits blind | V-mx "What changes" row on hips miss 49.4; V-rc "Causes" 5 |
| Knee scenario | V-arp "What changes" row 9; RV2 "What changes" 8; E-cr, E-rc quality rows |
| Keep test reads drag frame | V-mx "What changes" row on keep; V-cr "What changes" row on keep |
| Retimed generated keys unreported | V-mx "What changes" (107.05); V-arp "What changes" row 7 |
| v1 rigid mesh model | RV1 finding 5 (0.4 mm) |
| v1 clock | RV1 finding 4 |
| v2 freeze-time sentence | RV2 section 10, D9 |
| Magnet reported as 0.0 | RV2 "What changes" 6 (last row) |

## Section 7 (Rig specifics)

| Subsection | Source |
|---|---|
| 7.1 Rigify | RV1 findings 2, 3, 6, 10; R2 "IK stretch report"; R3 touch table, stretch table, pinned table note |
| 7.2 Auto-Rig Pro | E-arp "What could not be mapped and why", "Engine facts"; V-arp "The map, joint by joint", "Selectable controls", "Pose-changing properties", "What changes" rows 5 to 7; D7, D11 |
| 7.3 CloudRig | V-cr section 1 (rig facts table, "Every honest map" table, results), section 2, section 4, section 6, K1 to K8; E-cr "Engine facts the code read from the bones" |
| 7.4 Rig Creator | V-rc "Add-on on" (switch facts, tables, cross-open), "Causes" 1 to 3, "The map, checked by posing", "What this rig teaches" (cost 4.6 to 5.0, 0.83 to 0.89, 4.3, 4.1, 250 against 89), "What changes" row 9; E-rc "Engine facts" |
| 7.5 Mixamo | E-mx "Engine facts the code read from the bones"; V-mx "Causes" 1, "The map, checked by posing", "Every selectable control" table |

## Section 8 (Speed)

| Item | Source |
|---|---|
| 8.1 rows | Version 1 tester: R1 Part 2 table (15.4 / 21.1, 12.8 / 19.1). Version 1 review: RV1 finding 4 table (13.5 / 17.9, 10.0 / 14.5, 31.1 / 36.3, 9.9 / 14.5, 53.6 / 69.1, 9.8 / 14.0). Version 2 tester: R2 "Window: corrected clock" table (16.8 / 21.0, 13.7 / 17.5, 55.3 / 58.1, 15.6 / 18.6, 132.2 / 142.7, 15.6 / 18.8). Version 2 reviewer: RV2 "What changes" 4 table |
| Parts of one move, redraw nothing changed, baked heavy meshes | R2 "Window: corrected clock" first row set and paragraph after the table; RV1 finding 4 (heavy mesh method) |
| 8.2 release | R2 paragraph after the window table (10.2 and 0.5 ms); RV1 finding 4 (8.8, 48 / 58, 120 / 150, undo 15 / 22 / 39); R2 (undo 25.4 / 56.0) |
| Lag | RV1 finding 5 (38.8); R2 summary R5 (25.5); R3 v2 steps table (29.46); E-mx row 16; E-arp row 16; E-cr row 16; E-rc row 16 |
| Snap on release | R2 "Fit shift, FK" table (0.0 to 0.7); RV1 finding 5 |
| Solver per step | E-mx row 20 (6.0); E-arp row 20 (5.5, p95 17.0); E-cr row 20 (6.2, 17.2); E-rc row 20 (6.6); R1 Part 2 (7.1); R2 window table (10.8) |
| 8.3 update per engine rig | R3 v2 steps table (1.1 / 12.3 / 45.4); E-mx row 22; E-arp row 22; E-cr row 22; E-rc row 22; V-rc "What this rig teaches" (cost paragraph) |
| One step 12 to 15 ms on the 962-bone rig | V-rc "What this rig teaches" (cost paragraph) |

## Section 9 (Rig facts the map could not carry)

| Row | Source |
|---|---|
| Joint bones, rotation bone, parent | V-arp "What the map could not say"; E-arp "How long the map took" items 1 and 2; V-rc "What this rig teaches" |
| Hinge axis | G3 "Checking each hinge axis" (5.7 deg); E-arp "Every map correction"; E-cr "Map corrections"; E-rc "Map corrections" (11.0 deg) |
| Control channels | V-mx "What this rig teaches"; V-arp "What a rig description would carry"; V-rc "What a rig description must carry" |
| Fractions, pivots | V-cr section 1 table; V-rc "Causes" 1 (130.1 mm) |
| Inert or overridden controls | V-cr section 1 table and "What the format would need"; V-mx "Every selectable control" table |
| Body controls | V-arp "The map, joint by joint"; V-arp "What the map could not say" |
| Visible collections | V-arp ("hidden collection `mch_01`"); V-rc "Blind spots" table (46 controls) |
| Switch | V-mx "What this rig teaches"; V-rc "Add-on on" |
| IK chain, reach, stretch | V-mx "What this rig teaches"; V-arp "What a rig description would carry"; V-cr section 6; V-rc "What a rig description must carry" |
| Parent spaces | V-cr section 2 (follow sliders, parent switches); V-arp "Pose-changing properties" |
| Properties that change the pose | V-arp "Pose-changing properties" (51, 22) |
| State the file opens in | V-rc "Add-on on", "What this rig teaches" |
| Aim targets | V-rc "Causes" 3 |
| Joint limits | V-mx "The map, checked by posing" (limits row); V-arp "Fairness" (two locked axes on elbow and knee controls); V-mx `out/rigify_locks.log` |
| Rest reach | V-mx "Causes" 1 (99.9 %); V-arp "Causes" 1 (841 and 840 mm) |
| Tweak controls | V-rc "What a rig description must carry" |

## Section 10 (What the reviews overturned)

| Group | Source |
|---|---|
| v1 rows | RV1 "Verdict" table; findings 1 to 10 |
| v2 rows | RV2 "Verdict", "What changes" 1 to 8, "New defects" D1 to D9, section 11 item 2 |
| Mixamo rows | V-mx "Verdict", "What changes" table, "Causes" 1 to 5 |
| Auto-Rig Pro rows | V-arp "Verdict", "What changes" table, "Causes of each failure the tester lists" |
| CloudRig rows | V-cr "Verdict", "What changes" table, section 3 and 4, "New defects" |
| Rig Creator rows | V-rc "Verdict", "What changes" table, "Causes" 1 to 6, "Add-on on" |
| Tester's own statements overturned | E-mx "What failed"; E-arp "What failed"; E-cr "Short answer", "What failed"; E-rc "Short answer", "What failed", "What an animator would notice" |

## Section 11 (Not checked)

| Item | Source |
|---|---|
| Rigify against later starts | V-arp "Not checked" (first bullet); V-mx "Not checked" (third bullet) |
| Fixes beyond diagnosis | V-mx "Not checked" (last bullet); V-arp "Not checked" (A fix for D1 to D3); V-cr "Not checked" (K1 fix) |
| Windows, GPU, real mouse, threads, heavy meshes, magnet in window | R1 "What I did not check"; R2 "Not checked"; RV2 "Not checked"; R3 "Not run" paragraph |
| Other subjects, fingers, interpolation, NLA | R2 "Not checked"; E-mx, E-arp, E-cr, E-rc "Not checked" |
| Auto-Rig Pro items | V-arp "Not checked"; E-arp "Not checked" |
| Rig Creator items | V-rc "Not checked" |
| CloudRig items | V-cr "Not checked" |
| Mixamo item | V-mx "Not checked" (combined IK start) |
| Rigify IK twist, soft ankle, limit accuracy, foot roll with unreachable target | RV1 "Not checked"; R2 "Not checked"; V-mx "Not checked" |
