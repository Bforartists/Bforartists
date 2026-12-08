# Sources for the figures in FINDINGS_ROUND2.md

Short names: `ER` = `engines/<engine>/ENGINE_REPORT.md` (the tester). `RV` = `engines/<engine>/review/REVIEW.md` (the reviewer). `PREP` = `PREP_REPORT.md`. `TG` = `TRUTH_GUIDE.md`. `RP` = `RUN_PLAN.md`. `FIRST` = the first test's findings file (in its own record, not copied here). Section names are the headings in the named file. Where the reviewer and the tester differ, the findings use the reviewer's figure; the line says so.

Format: `findings section / item / figure -> file, section`.

## Section 1 (short answer)

1. Aim of the test (controlled file, five engines, no ARP or CloudRig base rigs in the first test) -> FIRST "What was done" and "Not in the test set"; RP "2. Which files".
2. "12 to 21 joints right on the light biped" -> the strict row of 3.1 (RC 12 to 14, ARP 21 of 21 real, Rigify 20, Mixamo 18, CloudRig 15).
3. "Differences of 1 to 3 joints on one engine" -> section 4 table (CloudRig 15, 15, 12, 15).
4. Joint corrections 0 to 7, ARP 5 other corrections -> 3.1 rows "Joints to correct", "Other items"; ARP RV "What an animator would correct by hand".
5. Rigify 1 joint plus 20 other items -> Rigify RV "6. What an animator would correct on `biped_light`" (21 items, 1 joint).
6. CloudRig 7 joints, 2 IK targets, 4 poles, 11 false IK targets, 40 false poles, 14 switch properties -> CloudRig RV "2.5 What an animator would correct on `biped_light`".
7. ARP 21 of 21 real joints -> ARP RV "Verdict", "Corrected score table".
8. Three proposals shown to hurt -> Mixamo RV "The tester's proposals" (P3); Rigify RV "7. The tester's proposal, tried" (P1 on reversed chains); Rig Creator RV "The tester's proposals" (B).
9. Rig Creator two states -> Rig Creator RV Verdict "Changes" 1 and 2, finding 1.
10. Draft overturn rates 2 % to 16 % -> section 6 table below.

## Section 2 (test set and method)

- 79 rigs: 18 + 18 + 18 + 18 + 7 -> RP "2. Which files"; `ER` titles (Rig Creator: 7 human, 11 generator chains: Rig Creator ER Summary).
- Versions: Auto-Rig Pro 3.72.37 (ARP ER title); CloudRig 2.2.34 (CloudRig ER title); Rig Creator 1.5.3 (RC ER title); Mixamo add-on 1.2.3 (Mixamo ER title).
- Frozen measurer hash prefix `5a8c264d` -> `code/frozen/SHA256.txt`; PREP "1.1 Frozen code".
- Files measured: Rigify 10: 3 from the preparation (`biped_light`, `leg_single`, `quad_dog`, PREP line 3) plus 7 new; `engines/rigify/results/` holds 10 `mF_*.json`. The tester's "11 Rigify files (3 prepared, 8 new)" (ER title, Summary, section 7) is a miscount; ARP 10 (ARP ER Summary); CloudRig 10 (CloudRig ER title); Rig Creator 18 (RC ER title); Mixamo 5 (Mixamo ER title). Total 53 of 79.
- Bit-identical repeat runs, 3 Rigify files -> PREP "1.3"; Rigify ER header; reviewers' reruns: Rigify RV "3. Post-run checks", ARP RV "6. Post-run checks", CloudRig RV "2.3", Rig Creator RV "Post-run checks", Mixamo RV "Verdict" and "6. Post-run checks".
- Computing time: Rigify largest 17 s (Rigify ER Summary; 16.7 s in the table); ARP 37.4 s (ARP ER table, `quad_dog`); CloudRig 138.3 s (CloudRig ER table, `head_stylized`); Rig Creator 26.0 to 60.0 s (Rig Creator ER table 1a); Mixamo 1.5 to 4.4 s (Mixamo ER table).
- Posing check thresholds (0.2 rad; 0.8 to 1.25; 8 % of height; 0.1) -> TG "5. How to verify a truth table: pose it".
- Weights automatic, not cleaned -> PREP "Mesh" row of 1.4.
- Mixamo skeletons carry Mixamo's names, not Mixamo's skinning -> Mixamo ER Summary and Files; RP.
- Definitions of strict, any route, qualifying list -> TG "1. What the earlier experiment used"; RP "4. What each per-engine tester writes".
- Joint lists per subject type -> TG "4. Beyond bipeds".

## Section 3.1 (light biped table)

Strict:
- Rigify 20 (tester 21) -> Rigify RV "Corrected score table", row `biped_light`; tester: Rigify ER table 1.
- ARP 21 of 21 real plus 1 virtual, 22 of 22 as scored -> ARP RV "Verdict" and "Corrected score table".
- CloudRig 15 (tester 15), one trivial joint -> CloudRig RV "1. Corrected score table" and note; CloudRig ER table notes.
- Rig Creator 14 (reviewer's table, clavicle `.002`), 12 (tester's table) -> Rig Creator RV "Corrected score tables", Human template rows 1 to 3.
- Mixamo 18 (tester 17) -> Mixamo RV "Corrected score table".

Any route:
- Rigify 21 -> Rigify RV table, "reviewer valid" column (21); tester any route 21 (Rigify ER table).
- ARP 22 -> ARP ER table, Strict, valid, any route equal ("Notes on the columns"); ARP RV "Effect on scores: none".
- CloudRig 19 -> CloudRig RV "1. Corrected score table", any route.
- Rig Creator 20 -> Rig Creator RV table row "review, clavicle = .002, FK", any route.
- Mixamo 20 -> Mixamo RV "Corrected score table", Any route.

Truth control in the qualifying list:
- Rigify 21 -> Rigify ER table (`biped_light`, "in qual"). The Rigify reviewer's table of proposals (Rigify RV section 7) gives 22 for the four humans because its scorer (`review/code/rscore.py`) counts a joint with no truth control as held; the data are the same. The findings state the tester's 21 and explain the 22.
- ARP 22 -> ARP ER table, Qualifying.
- CloudRig 20 -> CloudRig RV "1. Corrected score table".
- Rig Creator 21 (reviewer's table), 19 (tester's) -> Rig Creator RV table, "truth in qualifying" column.
- Mixamo 22 -> Mixamo RV "Corrected score table".

Joints to correct:
- Rigify 2 strict, 1 lenient -> Rigify RV "Corrected score table" (Hand corrections line) and "6. What an animator would correct".
- ARP 0 joints -> ARP RV "What an animator would correct by hand" (21 joint controls need none).
- CloudRig 7 -> CloudRig RV "1. Corrected score table" (joints an animator must fix) and 2.5.
- Rig Creator 2 -> Rig Creator RV "Hand corrections on the biped", row 1.
- Mixamo 4 -> Mixamo RV "What an animator would correct by hand".

IK targets found: Rigify 4 of 4 (Rigify RV Verdict "Holds"); ARP 0 of 4 (ARP RV Verdict); CloudRig 2 of 4 (CloudRig ER table; CloudRig RV Verdict "arm IK-end miss"); Rig Creator 0 of 4 (Rig Creator RV table); Mixamo 2 of 4 (Mixamo RV Verdict).

Poles found: Rigify 0 of 4 (Rigify RV Verdict); ARP 4 of 4 (ARP RV Verdict); CloudRig 0 of 4 (CloudRig RV Verdict); Rig Creator 0 of 4 stored, 4 of 4 in the IK state (Rig Creator RV table, row "stand-in group, add-on state"); Mixamo 4 of 4 (Mixamo RV).

IK/FK switches found: Rigify 4 of 4 (Rigify RV Verdict); ARP 4 of 4 (ARP RV); CloudRig 5 of 5 (CloudRig RV Verdict; CloudRig ER table, "four limbs plus `Spine_ik`" in Summary); Rig Creator 0 of 4 (Rig Creator RV); Mixamo 4 of 4 (Mixamo RV).

Body control: Rigify `torso` right (Rigify RV 4, "Root and body"); ARP `c_traj` wrong, truth `c_root_master.x`, a measurer fault (ARP RV "2. Body control"); CloudRig `TORSO-Spine` right (CloudRig RV 1, "Body control `TORSO-Spine`: right on all four"); Rig Creator `Root_hip` right (Rig Creator RV Verdict "Changes" 4); Mixamo `Ctrl_Hips` right (Mixamo RV Verdict).

Limb pairs: Rigify 0 of 8 (PREP 1.3); ARP 0 of 8 (ARP RV table); CloudRig 59 pairs found, not scored (CloudRig ER "8. Not checked"); Rig Creator 71 pairs found, not scored (Rig Creator ER 1b notes: "71 on the human file"); Mixamo 0 of 8 (Mixamo RV table).

Other items:
- Rigify: 4 poles, 6 false IK targets, 10 joints at state 1, knee/elbow aim controls -> Rigify RV "6." and "4. Engine facts" ("Knee/elbow aim when the pole is off").
- ARP: 5, 13 with mirror -> ARP RV table (Hand corrections) and "What an animator would correct by hand"; 12 of 21 joints at state 1 -> ARP RV "7. Wrong switch state".
- CloudRig: 13, 11 false IK targets, 40 false poles, 14 switch properties -> CloudRig RV "2.5".
- Rig Creator: 14 joints plus 4 plus 4 plus 4; 10 joints plus 4 -> Rig Creator RV "Hand corrections on the biped" rows 3 and 4.
- Mixamo: 2 arm IK targets, 12 false IK targets, 3 to 6 false poles -> Mixamo RV "What an animator would correct by hand" (12 false IK ends, 3 to 6 false poles; Mixamo ER "Other numbers").

Notes under the table:
- ARP "one visible control per joint with gain 1" and "perfect score is a property of this engine" -> ARP RV "On the perfect score".
- CloudRig "22 minus any route" is 3 -> CloudRig RV 1 ("22 minus any route" column).
- Rig Creator clavicle two readings -> Rig Creator RV "3. Truth table" and ER section 2 (choices to challenge).
- Mixamo `Ctrl_Hips_Free` fails on the male body -> Mixamo RV Verdict "Changes" 1.
- Rigify `spine_fk` valid for the hips, `torso` valid -> Rigify RV "1. Truth tables".

## Section 3.2 (what the reviews changed)

- Rigify rows -> Rigify RV Verdict, "Corrected score table", section 1 (inconsistent convention), section 2 (hips flip test "`code/rmeasure_pre.py` ... 15.6 mm"), section 4 (knee/elbow aim).
- ARP rows -> ARP RV Verdict "Changes"; findings 2, 3, 4, 5, 7; "Corrected engine facts" (head follow); finding 1 (37 entries).
- CloudRig rows -> CloudRig RV Verdict "Numbers or explanations that change", 2.2 table.
- Rig Creator rows -> Rig Creator RV Verdict "Changes" 1 to 7; "12 of 22 joints" in finding 1; "strict 4" scored against FK, 12 against IK in Verdict 5; poles 11 of 16 in Verdict 6 and the chain table.
- Mixamo rows -> Mixamo RV Verdict "Changes".
- "Reviewer-checked scope" -> Rigify RV "What I could not check"; ARP RV "What I could not check"; CloudRig RV "4. Not checked"; Rig Creator RV "Chain FK scores" and "Not checked"; Mixamo RV "1. Truth tables".

## Section 3.3 (other subjects, tester's numbers)

- Rigify rows (all columns except "Reviewer") -> Rigify ER "1. Table" (file rows) and its counts line; "Reviewer" column -> Rigify RV "Corrected score table".
- ARP rows -> ARP ER "Table"; "Reviewer" -> ARP RV "Corrected score table" and "What I could not check".
- CloudRig rows -> CloudRig ER "2. Table"; "Reviewer" -> CloudRig RV "1. Corrected score table" and "4. Not checked" (`leg_single` re-posed, 6 claims hold).
- Rig Creator human rows -> Rig Creator ER table 1a; reviewer's 14 / 20 / 21 on every body -> Rig Creator RV "Human template" notes ("The other six human bodies give the same answers (14 / 20 / 21 / 21 with my table)").
- Rig Creator chain rows -> Rig Creator ER table 1b; "144 of 144", "36 of 36", "18 of 18" -> Rig Creator ER Summary; reviewer's re-posing (22 of 22 `quad_dog`, 44 of 44 `wing_dragon`) -> Rig Creator RV "Chain FK scores".
- "Five parts" against six listed -> Rig Creator ER 3b ("Body control wrong on the five parts ... Right on the other 6 files") against Rig Creator ER table 1b (six wrong, five right).
- Mixamo rows -> Mixamo ER "Table"; reviewer columns -> Mixamo RV "Corrected score table".

## Section 3.4 (continuity)

- First test figures (17 to 19 of 22, 189 of 198, defects 1, 2, 3, 4, 10, spines, pass mark) -> FIRST "Short answer", "Ranking rules", "Defects found in the measurer".
- Rigify 10 joints at state 1 -> Rigify RV "6."; ARP 12 of 21 -> ARP RV "7."
- Mirror pairs 0 of 8 -> PREP 1.3 (Rigify); ARP RV table; Mixamo RV table.
- Spines -> Rigify ER section 3 (`spine1`); CloudRig ER section 4 (`spine1`, `spine2`); Rig Creator ER 3a (`spine1`).

## Section 4 (body against template)

- Table of strict scores per engine -> Rigify RV (20 x 4); ARP ER table and RV (22 x 4, 21 of 21); CloudRig RV table 1 (15, 15, 12, 15); Rig Creator ER 1a (12 x 7) and RV (14); Mixamo RV table (18 x 5).
- ARP weighted deform bones 63 and 69, evaluations 3203 and 3131 -> ARP RV "8. Body against template".
- Rigify hips: 20.0 and 17.9 mm, 4.4 and 16.7 mm, 15.6 mm, 16 mm, 0.36 m -> Rigify RV section 5 and section 2 table (row "hips flip").
- CloudRig male: 30.2 degrees (light 0.0, female 18.0), 0.886 against 0.9, 0.259 against 0.25, 116 against 115, 114 against 115 -> CloudRig RV Verdict (male foot, male hand) and 2.2.
- CloudRig arm IK targets 4/4 male and female, 2/4 light and heavy -> CloudRig ER table; Mixamo 4/4 and 2/4 -> Mixamo ER table; orientation as the deciding factor -> Mixamo RV "Body against template" and finding 3; CloudRig RV "2.4 Body against template".
- Mixamo hips 0.070, 0.072, 0.092 -> Mixamo RV finding 1 and "Body against template".
- Rig Creator hips 0.072 and 0.089 to 0.090 -> Rig Creator RV Verdict "Changes" 7; spine1 `Root_move` / `Root_hip`, 15.0 mm, 1.1 to 4.4 mm -> Rig Creator ER 3a and section 5.
- Animals -> Rigify ER section 6 and ARP ER "Across the subjects".

## Section 5 (why the measurer misses)

5.1: 0 of 8 -> PREP 1.3, ARP RV 4, Mixamo RV 2; 59 and 71 pairs -> CloudRig ER 8, Rig Creator ER 1b; 0.02 m, 0.0358 m -> ARP RV 4 and Mixamo RV 2; 30 pairs -> ARP RV 4; 17 pairs -> Mixamo ER "Other numbers"; 7 of 8, 8 of 8 -> Mixamo RV 2.
5.2: Rigify state 1 contents -> Rigify RV 6; ARP pins, 0.050 m and 0.000 m -> ARP RV 2; coverage 0.413, 0.552, 1.0 -> ARP RV 2 table; Mixamo -> Mixamo ER section 2 "Wrong state".
5.3: 0.04 and 0.044 -> Mixamo RV 3 and CloudRig RV 2.2 table; bends 6.3, 10.9, 13.1 -> CloudRig RV 2.2 "Bend sweep"; 30 and 45 degrees -> Mixamo RV 3 table; P3 numbers -> Mixamo RV "The tester's proposals" table; ARP arms 0 of 2 -> ARP RV 3.
5.4: 0 of 27 -> ARP ER summary; geometric parents, 13 of 19 -> ARP RV 3 (19 = the files rerun offline, the seven files in the reviewer's `review/out/geo/` (ARP RV 3 table has 6 rows); counts 4+4+1+1+1+4+4), "The tester's proposals" 1; Rig Creator 0 of 4 -> Rig Creator RV 4; CloudRig tree cut (a limit of the posing check, not of the chain rule) -> CloudRig RV 2.1.
5.5: CloudRig 4 of 7, 3 joints, 0 of 242 and 24 of 452, 11 to 25, 23 to 76 -> CloudRig ER section 4 and RV section 3 ("No custom shapes"); filter numbers 15 to 19, 12 to 16 -> CloudRig RV 2.6 and Verdict; other engines 21, 22, 12, 17 to 19 -> CloudRig RV 2.6; Mixamo P2 -> Mixamo RV 5; Rigify false IK ends 6 (light, heavy), 7 (male, female), 8 (dog), 4 (bird) -> `engines/rigify/results/summary_mF_*.txt` (`false_ik_end_ctrls`); Rigify RV 6 (light biped); Mixamo 12, 3 to 6 -> Mixamo ER "Other numbers"; Rig Creator 36 of 36, `cont_spine.007`, `leg_pair` -> Rig Creator RV 4, ER 1a, 3b.
5.6: Rigify P1 numbers (22, 22, 21, 21; 21 to 22; 21 to 20; 3 to 4; 28 to 24; 28 to 22) -> Rigify RV section 7 table; Mixamo P1 -> Mixamo RV 5 and "The tester's proposals"; pivots 65 mm, 130 mm -> CloudRig RV 2.2; clavicle pivot 101 to 116 mm -> Mixamo ER section 2; rule B numbers -> Rig Creator RV "The tester's proposals".
5.7: CloudRig 0.007 to 0.012, 90 %, 74 degrees, 0.0085/0.012/0.017/0.023 -> CloudRig ER section 4, RV Verdict and 2.2; Rig Creator 0.0087, 0.156 to 0.334, 2/6/13/13 and costs -> Rig Creator ER 3b and RV "Chain rigs: poles found by translation step"; ARP 0.0208, 0.0215 -> ARP ER "Misses outside the joint score" 2.
5.8: Rigify `pole_vector`, 0.152 against 0.15 -> Rigify ER section 3 and RV 4; CloudRig 14 properties -> CloudRig RV Verdict; ARP 9 of 25, malformed path -> ARP ER "Table" notes and ARP RV "Corrected engine facts" (Poles).
5.9: Rig Creator 250, 229, 21 -> Rig Creator RV finding 2.
5.10: file lists -> Rigify ER table 1 (body column); ARP ER table; CloudRig ER table; Rig Creator ER table 1b.
5.11: Rig Creator rule A numbers -> Rig Creator RV "The tester's proposals"; Rigify P2 -> Rigify RV section 7.
5.12: CloudRig -> CloudRig ER section 4 first row and RV 2.2 first row.

## Section 6 (what the verification got wrong)

- One-axis acceptance -> Mixamo RV 1 (`axes_ok`), Rig Creator RV Verdict "Changes" 7; Rigify TG section 5 "Limits of the check".
- "Nothing upstream" empty -> Rigify RV 1 ("ORG- parent gap"), ARP RV 1, CloudRig RV 2.1, Rig Creator RV 3 and ER 7.
- Side lists -> ARP RV 1 (37 entries, 36 partial, 1 valid), Rigify RV 1, Rig Creator RV 3 (v2 249 claims, 121 flags).
- Overturn table: Rigify -> Rigify ER section 4; ARP -> ARP ER "Truth tables: draft against posing"; CloudRig -> CloudRig ER section 3; Rig Creator -> Rig Creator ER section 2; Mixamo -> Mixamo ER section 1.
- Reviewers' agreement counts -> Rigify RV 1 (20 of 22), ARP RV Verdict (21 primaries), CloudRig RV 2.1 (21 of 22), Rig Creator RV 3 (same bone and FK primary on 20 of 22 joints; the two clavicles differ in the bone choice), Mixamo RV 1 (0 disagreements on 28).
- Convention inconsistency -> Rigify RV Verdict "Inconsistent truth convention".
- Pole check on a straight limb -> CloudRig ER section 3 and section 6; dog IK check -> ARP RV 5.
- 82 to 95 more controls, 10 to 14 valid -> Rig Creator ER Summary and section 2.

## Section 7 (engine facts)

- Rigify column -> Rigify ER section 5; RV section 4 (corrections: pole, knee/elbow aim, stretch 1.30 and 1.036, spine reversed, torso and `spine_fk`, `hips` twist only).
- ARP column -> ARP ER "Engine facts"; ARP RV "Corrected engine facts" (head follow, 194 drivers, stretch, poles).
- CloudRig column -> CloudRig ER section 5; RV section 3 (corrections: `IK-Hand` dead in FK, `HipsLower-Spine`, stretch test, hinge test, deform structure).
- Rig Creator column -> Rig Creator ER section 4; RV findings 1, 2, 5 (stored values, body, left/right, dead IK controls, hips 1.5 and 0.094).
- Mixamo column -> Mixamo ER section 5; RV "Engine facts".
- "89 drivers (40 SUM, 49 simple)" -> Rigify ER section 5; "264" -> CloudRig ER summary; "100" -> Mixamo ER section 5; "250 and 229" -> Rig Creator RV finding 2.
- The twelve-point list -> derived from the table; points 4 and 10 from Rigify RV 4 and Rig Creator RV 5.

## Section 8 (Rig Creator case)

- Stored constraint values and stored property values -> Rig Creator RV finding 1; defaults -> RV finding 1 ("From the add-on source").
- 99 driven values, 12 mouth-corner values, 0.44 mm -> Rig Creator RV finding 1.
- 250, 229, 21; raw-path rewrite -> Rig Creator RV finding 2; "emulator" comparison -> Rig Creator ER 3a.
- IK-state run (poles 4/4, IK targets 0/4, switches 0/4; strict 8 on the stored-run proposal; 12 against the IK route) -> Rig Creator RV Verdict "Changes" 5, table rows 5 to 7, finding 4.
- Hand-correction table -> Rig Creator RV "Hand corrections on the biped".
- Other facts -> Rig Creator RV finding 5.

## Section 9 (plan)

- Joints to correct per engine -> same as 3.1.
- "About 65 deletions and additions" = 11 + 40 + 14 -> CloudRig RV 2.5.
- Cost 138 s, 26 to 60 s -> section 2 sources.
- "Truth control on the shortlist on 19 to 22 of 22" -> 3.1 qualifying row.
- The `kit` entry kind (#7167) -> FIRST "What this means for the plan" 6.

## Section 10 (not checked)

Merged from: Rigify ER 7 and RV "What I could not check"; ARP ER "What was not checked" and RV "What I could not check"; CloudRig ER 8 and RV 4; Rig Creator ER 7 and RV "Not checked"; Mixamo ER 8 and RV "Not checked"; PREP 2. Dropped because a reviewer checked them: ARP repeat-run determinism (ARP RV 6), the Mixamo and ARP mirror causes (Mixamo RV 2, ARP RV 4), why 24 of 25 Mixamo deform bones are tracked (Mixamo RV 6), whether the arm-end result follows the bend (Mixamo RV 3, CloudRig RV 2.2), why `FK-Foot.R` drops out of the top 12 (CloudRig RV Verdict), the Rig Creator dragon hind-leg poles (Rig Creator RV Verdict 6), a second person re-posing the light biped at 0.1 and 0.4 rad (all five RV).
- Files not run (8 per engine for Rigify, ARP, CloudRig; 2 for Mixamo) -> Rigify ER 7; ARP ER "What was not checked"; CloudRig ER 8; Mixamo ER 8.

## Section 12 (credits)

- Engine names and versions -> `ER` titles. ARP and Rig Creator are paid add-ons whose code is not copied -> no add-on file was copied into this record. Licences of the engines are not stated in the reports; the findings say so.
- Blender Studio human base meshes -> the notes that come with the controlled file (not part of this record), which list them for the four body subjects and say to check the bundle's licence text; they state no licence. The other subjects' meshes: the same notes ("in-house base meshes ... no third-party geometry", licence to confirm).
