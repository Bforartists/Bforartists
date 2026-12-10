# Puppet Pose window edition v6.3 ("Ctrl turns the way the mouse turns") and its independent review (tracker task #7175)

Research prototype in Python, not a Bforartists feature. This folder is the ninth step of the window tool record in [`../README.md`](../README.md). It runs on solver kit v6.1 ([`../../kit/v6_1/`](../../kit/v6_1/FIX_REPORT_V6_1.md)) and follows window v6.2 ([`../v6_2/`](../v6_2/README.md)); it should be read after that one. The builder's fix report is [`FIX_REPORT_V6_3W.md`](FIX_REPORT_V6_3W.md) (with a marked note on top); the independent review is [`review/REVIEW.md`](review/REVIEW.md); the text for a hands-on try is [`TRY_ME.md`](TRY_ME.md). Index of all rounds: [`../../PUPPET_ROUNDS.md`](../../PUPPET_ROUNDS.md).

Three levels: [1. Overview](#1-overview), [2. For artists](#2-for-artists), [3. Technical details](#3-technical-details).

**State: hands-on: none recorded at staging time; nothing was seen in a real window.** Everything was measured headless (Bforartists 5.3.0 (Blender 5.4.0 Alpha core), background mode, copies of the scenes and rigs). The contact marks and the hover highlight were drawn offscreen on the GPU by the window's own drawing code (`review/item34/pictures/`); that is not a window either. Drawing in a real viewport, the pie menu, the sidebar and viewport texts, the mouse feel (the 17 px dead zone, the 135 ms hover fade), real modal transforms and the real undo system were tested through the functions the window calls, with stand-ins.

## 1. Overview

The task for window v6.3 named four items: the Ctrl and Alt drags (rotate and twist) felt inverted; the limits of a bone should give way gradually instead of the whole body following as one piece; the contact pie should have explicit entries to key, end and remove contacts (a request from the hands-on round trip with v6.2); and the contact labels, the hover highlight and the colour of recorded marks needed a calmer look (same source). Window v6.3 answers them in four items: **item 1**, Ctrl-drag turns the bone about the view direction through its joint by the angle the mouse sweeps around that joint, and Alt-drag twists so that the near side of the bone follows the mouse; **item 2**, a solver experiment for limits that give way gradually, behind a setting that is **off**; **item 3**, the right-click pie gets boxes with Key contact here, End contact here, Remove contact and Remove all contacts; **item 4**, shorter labels, a smaller hover highlight that fades, and separate colours for marks that are recorded.

An independent review rates the delivered version "ready with warnings once the review patch is in" (64 added and 38 removed code lines, every hunk marked `RV63`). **Items 1, 3 and 4 pass the headless measurements. Item 2 is not met:** the builder's design and the review's own designs were each worse than v6.2 on some pulls, so the setting stays off, and with it off the tool gives bit-identical results to v6.2. The review also found and patched a pin slip (a Ctrl or Alt turn of a shin or forearm dragged a pinned hips 66 to 82 mm), a dead zone that grew with zoom, a hover fade that hid all dots until the first hover, and a "recorded" colour that was wrong for timeless pins and for locks. The code in this folder is the patched state.

**The old test batteries were not rewritten.** On the final patch the builder's older batteries (p61 and p62) fail 32 of 1057 checks (v6.2: 6; delivered v6.3: 20). 26 of the 32 are checks of the old behaviour that v6.3 changed on purpose; 6 are stale checks that fail the same way on v6.2 ([3.7](#37-regression)).

This is research only: a Python prototype and its record, nothing outside `_misc/spikes/7175-full-body-solver/` is touched.

## 2. For artists

### What changed against v6.2

1. **Ctrl-drag (rotate) follows your mouse on the screen.** The bone turns about the view direction through its joint by the angle the mouse sweeps around that joint, so a clockwise mouse is a clockwise bone, from every camera (front, back, top, three-quarter). On a joint dot the bone that starts at that dot swings about the dot; on the skin the pivot is the joint at the start of the bone you touched. Near the joint (about 17 px, the same at every zoom after the review patch) nothing turns until the mouse is outside it, then it carries on from there without a jump. Pressing without moving changes nothing; Esc puts everything back.
2. **Alt-drag (twist) has one direction from every side.** Moving the mouse across the bone drags the near side of the bone along; when the bone points at you, a clockwise mouse is a clockwise twist. Alt is fast: 80 px across a bone gives 90 to 150 degrees of twist (review).
3. **Pins win over Ctrl and Alt (review patch).** If a pinned body cannot make the turn (a knee is a hinge, or a parent is locked), the bone turns less instead of dragging the pinned hips: a shin turns 10 of 30 degrees and the hips stay within 0.5 mm.
4. **Right-click pie on a joint: contacts are explicit.** South-west box: Key contact here (location), Key contact here (rotation), End contact here. South-east box: Remove contact, Remove all contacts on this joint, Remove all contacts (n). They work whatever Auto key says; each is one undo step; the status line says what was keyed or removed, with the frames. An entry that cannot act is greyed and says why in brackets.
5. **End contact here and P / O tell the truth about frames (review patch).** The frame you press End on is the last held one: pressed on frame 5 the label reads `1-5` and the foot is free from frame 6. P and O over a joint inside a contact do the same with Auto key on or off: after the contact's first frame they end it there, on its first frame they remove it ("it started on this frame"). Cost: a contact of one frame cannot be made through the pie any more.
6. **Look.** The label is only the frames (`12-30`, or `12-` without an end). The hover highlight is smaller, white and soft, and fades in and out in about 135 ms; the drag line is white. A pin or lock that is only live keeps its colour; once a contact key holds it on the current frame it is drawn shifted (review patch):

   | Mark | Live (session only) | Recorded (keyed) |
   |---|---|---|
   | Location pin | orange | red |
   | Rotation pin | blue | purple |
   | Locks | green | dark green |

7. **Graceful limits: an experiment, off.** `-Graceful` in the launcher turns the builder's design on. It did not beat v6.2 on every pull (it is worse on some), so it is off and only there for comparison.

### What the review found, in plain words

- **Ctrl and Alt are right now, with the patch.** 0 sign flips of the Ctrl turn from any camera, perspective or orthographic (v6.2: 64 of 172 cases flipped on the plain biped). The remaining misses are bones that point at the camera and joints with limits (a knee or elbow is a hinge and cannot take a 30 degree twist).
- **The delivered version slid the pinned body** when a shin or forearm was Ctrl-turned (66 to 82 mm); with the patch under 0.5 mm.
- **A draw bug hid all dots until the first hover** (a missing state, a KeyError in every draw before it); fixed. The "recorded" colour took every contact of the rig on any frame, so a timeless pin showed the recorded colour and locks never did; fixed.
- **The limits that give way gradually are not solved.** Pull a thigh or an arm past its limit and the whole body still starts moving in the same step and then follows almost one to one. This is v6.2 behaviour, unchanged. On Rigify an arm pulled past its limit with both feet pinned can make the head jump 45 to 110 mm in one 10 mm mouse step (plain biped up to 117 mm). The builder's experiment is worse (head jumps up to 316 mm).

![Review: how far each body part has moved when a Rigify thigh is pulled past its limit, v6.2 against the builder's design and two of the review's designs](review/pictures/rv63_item2_thigh_out_free_rigify.png)

*Measured headless by the review's pull harness (`review/scripts/rp63.py`); the picture is drawn from the measured steps.*

- **The contact marks, before and after (real GPU render, headless).** Left: as delivered (recorded pin magenta, lock blue); right: with the review patch (recorded pin red, live lock green).

![Contact marks, before (left) and after (right)](review/item34/pictures/p34_BEFORE_left_AFTER_right_zoom_inside_contact_hover50.png)

### What is still open

- **Item 2 (limits that give way gradually) is not met.** See [3.3](#33-item-2-limits-that-give-way-gradually-not-met). What a native solver would need is listed there.
- **Rigify chest pulled sideways or back with both feet pinned:** a foot pin slips 3.4 to 5.4 mm (v6.2 behaviour, unchanged).
- **The orange location pin is close to Blender's orange of a selected object** (CIEDE2000 8.0 against the active-object orange, 15.1 against the selected-object orange). Only the white outline separates them; it has to be judged on a screen.
- **Hands-on: none recorded at staging time; nothing was seen in a real window.** Whether the result is what the four items meant is open.
- **Not tested:** see [3.8](#38-not-tested-and-what-to-watch-in-a-hands-on), including the quiet held-frame timing.

## 3. Technical details

### 3.1 Files

| Where | What |
|---|---|
| `FIX_REPORT_V6_3W.md` | builder's report (with a marked note on top: the review changed items 1, 3 and 4 after it was written) |
| `TRY_ME.md` | text for a hands-on try (the post-review text; its diff against the delivered text is `review/code_patch/TRY_ME.md.diff`) |
| `review/REVIEW.md` | the independent review; `review/code_patch/*.diff` the patch alone; `review/scripts`, `review/item1/scripts`, `review/item34/scripts`, `review/reg/scripts` its scripts; `review/item2/solve_puppet_experiment.py` the solver with the review's experiments; `review/out/item2_agg.txt`, `sum_round2.txt` the tables behind item 2; `review/item1/out/TABLES.txt` item 1; `review/item34/out/colour/` the colour tables; `review/reg/logs/` the summaries of the regression runs; `review/pictures/`, `review/item34/pictures/` pictures |
| `code/` | the three window files that changed (patched state): `puppet_window.py`, `puppet_v57.py`, `solver/solve_puppet.py`. Marker comments: `# V63 (item N)` builder, `# RV63 (finding N)` review patch |
| `tests/p63/` | the builder's scripts (Ctrl and Alt proof `ctrl63.py`, pull harness `dh63.py`, pie `pie63.py`, comparison scripts); `tests/p63/out/sum_pull.txt`, `sum_ctrl.txt` tables made from the builder's raw outputs when publishing; `tests/p63/out/rv63p_final_compare.txt` the comparison of the last `tests_headless.py` run ([3.7](#37-regression)) |
| `pictures/` | the builder's pictures, matplotlib drawings made before the review. `p63_marker_colours.png` and `p63_hover_before_after.png` show the delivered colours from before the review (recorded marks magenta, purple and teal, a yellow hover highlight), not the final ones; the final colours are in the real renders in `review/item34/pictures/`. `p63_thigh_pull_plain.png` and `p63_thigh_pull_rigify.png` plot the builder's pull runs |
| `tests/p59` to `p62` and others, `scenes/` | earlier batteries kept (repointed), not repeated where equal to published files; `scenes/launch_*.json` |
| `KIT.md`, `KIT_FILES.txt` | kit version this window runs on; which copied files equal published ones and are not repeated |
| `NOT_INCLUDED.md`, `EDITS.md` | what was left out, what was edited when copying |
| launchers, `run_*.sh` | as in v6.2; paths are read from `PUPPET_WORK`, `PUPPET_RIGS`, `BFORARTISTS` |

### 3.2 Item 1: Ctrl and Alt (`puppet_v57.py`: `_screen_rotate`, `_screen_twist`, `_sweep`; `puppet_window.py`: `eye_of`, `invoke`)

- **Why v6.2 felt inverted (builder).** Ctrl was a trackball (axis = view x mouse travel, angle = travel / radius) with no relation to where the joint is on the screen: dragging right turned every bone about the vertical axis, a bone pointing up did not turn, a bone pointing away turned the other way. Alt used axis x touched point; on a joint dot the touched point is on the axis, so it fell back to axis x view and moved the far side of the bone. A press on a dot with Ctrl and no move changed the pose by 172 to 882 mm on 5 of 6 bones (877 mm Rigify, 1187 mm tentacle).
- **New mapping.** Ctrl: pivot = the joint at the start of the bone; the bone turns about the view axis through the pivot (perspective handled, the camera position is passed from the 3D view) by the angle the mouse sweeps around the pivot on the screen; the sweep is measured from the first sample outside the dead zone and unwrapped. Alt: across the view the near side follows the mouse travel; along the view a clockwise sweep is a clockwise twist; blended with sin^2 and cos^2. Switch: `PUPPET_ROT_MAP=0` (v6.2 mapping).
- **Builder's proof** (`tests/p63/ctrl63.py`, 12 cameras with a perspective stand-in; `tests/p63/out/sum_ctrl.txt`, recomputed from the raw files when publishing and equal to the fix report):

  | Rig | | Ctrl cases | sign flips | within 6 deg of 30 | median error | Alt cases | Alt wrong direction |
  |---|---|---|---|---|---|---|---|
  | plain | v6.2 | 209 | 66 | 2 | 30.5 deg | 418 | 237 |
  | plain | v6.3 delivered | 209 | 0 | 186 | 1.1 | 418 | 11 |
  | Rigify | v6.2 | 209 | 65 | 1 | 30.8 | 418 | 156 |
  | Rigify | v6.3 delivered | 209 | 0 | 176 | 1.1 | 418 | 44 |
  | tentacle | v6.2 | 120 | 55 | 4 | 50.0 | 240 | 141 |
  | tentacle | v6.3 delivered | 120 | 0 | 107 | 2.3 | 240 | 20 |

- **Review** (`review/item1/out/TABLES.txt`; real `PUPPET_OT_drag.invoke / modal`, 12 cameras, perspective and orthographic; A = v6.2 mapping, B = v6.3 delivered, C = patched):

  | rig | A: Ctrl flips / within 6 deg | B and C: flips / within 6 deg | median error B / C | Alt wrong A / B / C (perspective) |
  |---|---|---|---|---|
  | plain | 64 / 5 of 172 | 0 / 196 of 196 | 0.9 deg | 177 / 0 / 0 |
  | Rigify | 66 / 3 of 174 | 0 / 192 of 198 | 0.8 deg | 111 / 0 / 0 |
  | tentacle | 56 / 6 of 114 | 0 / 113 (B), 112 (C) of 114 | 2.0 / 2.2 deg | 120 / 1 / 0 |

  Orthographic: 0 flips; Alt wrong 0 on plain and Rigify, 7 of 154 on the tentacle (bones 25 to 30 degrees off the view axis, a 6 degree twist the wrong way; using sin^2 trades 7 to 3 there for 0 to 4 in perspective, so it was not changed). Press without move: A 871 to 1119 mm, B and C 0.0 mm. Esc 0.000 mm. The tool pushes 0 extra undo steps (a real undo needs a window). Leaving the dead zone: 0.00 mm and 0.00 degrees jump in all 219 exits, crossing the pivot included.
- **The builder's "Alt wrong 11 / 44 / 20" is mostly harness bias** (review finding 10): skin presses within 18 px of another joint's dot are a drag of that joint, and on Rigify the first spine bone does not twist itself.
- **Pin slip (review finding 11, fixed).** The two auxiliary targets of a Ctrl or Alt skin drag (the lever child's position pin and the moving rotation target) had the full pin weight 3000, which beat the animator's pins. With a pin on another joint both get a weight of 0.0005 (`HELPER_W`, `_helper_weights`, `PIN_SCALE` / `ROT_SCALE`). Slip of the pinned hips in mm, Ctrl 30 degrees:

  | joint | case | A (v6.2) | B (delivered) | C (patched) |
  |---|---|---|---|---|
  | plain forearm | pin + lock | 0.04 | 78 | 0.39 |
  | plain shin | pin + lock | 10.8 | 78 | 0.38 |
  | Rigify forearm | pin + lock | 19 | 82 | 0.35 |
  | Rigify shin | pin + lock | 11.7 | 66 | 0.07 |
  | Rigify shin | pin only | 10.6 | 73 | 0.45 |
  | Rigify shin | Alt, pin | - | 47 | 0.07 |

  Cost: a turn the pinned body cannot make now turns less (shin 10 of 30 degrees). The builder reported the locked parent turning 25 to 30 degrees in both mappings; the review measured the parent's local turn: 0.00 to 0.03 degrees in every row with a lock (LOCK rotation holds, the builder's figure was a world turn).
- **Dead zone (review finding 13, fixed).** 0.025 character heights is 68 px at 4.5x zoom. Now 17 px x UI scale, measured on the drag plane at the press. Presses that did nothing (turn under 3 degrees) at 4.5x zoom: 6 of 12 (plain, B), 0 of 12 (C).
- **`PUPPET_ROT_MAP=0` against the real v6.2 code:** the review reports 641 of 648 rows bit-equal on plain and 360 of 360 on the tentacle on the final patch; the others are within 0.5 mm (wall-clock budget).
- **Not met by design or physics (builder):** bones that point at the camera, joints with limits (knee and elbow hinges, neck and head ranges).

### 3.3 Item 2: limits that give way gradually (not met)

- **Reproduction.** A joint is swung on its sphere about the parent joint, then pulled on along the tangent in steps of 10 mm. Thigh out, nothing pinned, Rigify: the thigh reaches its stop and in the next step the limb-only miss jumps from 0.1 to 18.8 mm and **all seven groups (hips, spine, chest, neck and head, shoulders, arms, legs) start in the same step** (builder's harness `tests/p63/dh63.py`: step 47; the review's harness `review/scripts/rp63.py`: step 68. The two numbers are not comparable: the builder's pull drags the foot about the hip, the review's drags the knee about the hip, so the 10 mm mouse steps follow different paths. Both raw runs show the seven groups starting in one step). The hips then follow one to one (hips travel 283 mm by step 75, head 131, builder). The review's reading: the trunk joins on a ramp of 0.5 to 3 tolerances of the limb-only miss, so the first 10 mm step takes it from frozen to fully free; the pelvis orientation is held ten times harder than the drag, so the cheapest move left is sliding the whole body; and the limb-only solve that drives the ramp can switch basin (its miss jumped from 866 to 217 mm in one step).
- **Builder's design** (behind `PUPPET_GRACEFUL`, default off; `PUPPET_TUNING=1` needed): a soft zone before each ball joint stop, a per-group share ramp, room springs of far parts held harder at the start. Builder's numbers (`tests/p63/out/sum_pull.txt`; head step in mm, plain / Rigify):

  | pull | v6.2 | zone only | zone + share | zone + share + hold |
  |---|---|---|---|---|
  | thigh out, free | 7.1 / 59.5 | 7.7 / 244.8 | 10.2 / 244.8 | 10.0 / 244.8 |
  | thigh out, other foot pinned (not in the fix report's table) | 9.9 / 27.9 | 13.1 / 46.4 | 9.2 / 43.0 | 2.4 / 35.8 |
  | knee kick, other foot pinned | 20.6 / 3.4 | 40.2 / 14.5 | 90.9 / 16.5 | 12.8 / 16.7 |
  | elbow up, feet pinned | 82.9 / 19.1 | 55.9 / 244.1 | 577.4 / 237.4 | 219.7 / 166.8 |
  | head back, feet pinned | 10.4 / 19.6 | 10.4 / 20.0 | 10.4 / 20.1 | 19.3 / 20.2 |
  | hand far, feet pinned | 28.8 / 12.3 | 28.8 / 19.6 | 50.8 / 14.8 | 39.2 / 14.0 |

  (The fix report says "6 pulls x 2 rigs", which is what the three design runs hold, but its table has only five rows; the sixth pull, thigh out with the other foot pinned, is added here from `sum_pull.txt`. Every cell of this table was re-read from `sum_pull.txt` when publishing.)
- **The review's designs** (`review/item2/solve_puppet_experiment.py`, tables `review/out/item2_agg.txt`, `sum_round2.txt`; 16 pulls per rig, plain and Rigify). Counts are pulls better / worse than OFF (v6.2), summed over both rigs, out of 28 (14 per rig, the spine and "shin out" pulls left out; `review/scripts/agg2.py`), tolerances 3 mm for the per-step maxima and 5 mm for the miss; as printed in `item2_agg.txt`:

  | design | same-step start | order | head step | hand step | pops | final miss | worst one-step head / hand (mm) |
  |---|---|---|---|---|---|---|---|
  | OFF (= v6.2) | - | - | - | - | - | - | 117 |
  | builder (zone + share + hold 20) | 13/8 | 6/8 | 15/9 | 16/7 | 8/12 | 9/7 | 316 |
  | e1: body slides late (40 to 250 mm) | 12/1 | 0/6 | 5/8 | 8/5 | 12/5 | 0/1 | 139 |
  | e2: e1 + wide trunk ramp (15 tol) | 12/6 | 3/6 | 12/6 | 10/6 | 8/8 | 0/1 | 142 |
  | e3: e2 + far parts held 1+2 per hop, released | 15/6 | 3/7 | 17/4 | 16/3 | 6/15 | 2/3 | 84 |
  | f1: far hold 2 released, body as v6.2 | 10/2 | 1/0 | 16/3 | 14/5 | 7/13 | 2/0 | 84 |
  | g6: far hold 1, static | 8/0 | 0/1 | 15/3 | 20/3 | 12/7 | 1/8 | 63 |
  | h3: e1 + pelvis hold x0.05 + root spring x0.1 | 14/1 | 0/11 | 7/10 | 8/7 | 8/10 | 6/0 | 289 |

  (The review text says "five designs"; its own table lists six of its designs (e1, e2, e3, f1, g6, h3) next to the builder's, so seven designs are compared with OFF; `item2_agg.txt` also has an h5 row (worst step 172 mm), and the review's raw output folder holds runs of further variants that were not tabulated and are not included. The table is published as printed.) No design improves the same-step start on the example the task named (Rigify thigh out, free: 7 of 7 groups start together in every design). g6 is the gentlest (worst head or hand step 63 instead of 117 mm) but misses the mouse more on 8 pulls (Rigify thigh free: 66 instead of 38 mm) and pops more on 7; easing the pelvis hold (h series) brings pops of 290 mm.
- **Decision: OFF, no design shipped.** The patch keeps the builder's code behind `PUPPET_GRACEFUL` and adds only a why-comment (`RV63 (finding 1)`).
- **What a native solver would need (review finding 3):** prioritised (null-space or lexicographic) IK with levels pins > drag > limb > hips > spine > chest > head and a smooth hand-over between levels instead of one weighted sum; comfort zones before every joint limit as smooth barrier costs; a support model (centre of mass over the pinned feet, friction for free feet) so that sliding the body has a physical cost; a continuation variable that cannot jump (the full residual followed in time with hysteresis, not the miss of a warm-started side solve); analytic Jacobians in C++ so that multi-start is affordable and basin switches can be avoided.
- **With the setting OFF the results are bit-identical to v6.2** (checked again from the raw files when publishing): the deterministic T01 to T17 battery, the review's own run of the v6.2 code against the final patch, plain and Rigify: 2268 of 2268 arrays equal in each raw file and 173 of 173 in each caps file (`review/out/t17_v62` against `t17_fin`, compared with `tests/p63/cmp_raw.py`); all 32 pulls (16 per rig) are identical between v6.2 and v6.3 patched in every measured value; only timings, file paths and the checksum of the solver file differ (`pull_v62`, `pull_fin`; the delivered v6.3 run `base` differs from v6.2 only in the same kind of entries). The raw files of these runs (over 30 KB) are not included. The builder's own comparison of the delivered code (`base62` against `final63off`): 2268 arrays, 0 different. Not measured: the battery with the setting ON.

### 3.4 Item 3: contact pie (`PUPPET_MT_pie.draw`, `Core.key_contact`, `remove_joint_contacts`, `remove_all_contacts`)

- Slots: west pin location, east pin rotation, south clear, north lock joint, north-west lock stop, north-east lock rotation, south-west box (Key contact here location and rotation, End contact here), south-east box (Remove contact, Remove all contacts on this joint, Remove all contacts (n)). Entries that cannot act are greyed with the reason.
- **Checks that passed (review):** every pie entry and P / O is exactly one undo step (real operators, undo on, Auto key on and off, biped and tentacle); only contact-property keys plus the pose seen on the pressed frame are written, 0 animator values change; greyed entries correct at before, start, inside, end, off and after.
- **Finding 20 (fixed, the builder's proposal adopted).** After End on frame 5 the foot was on its plant on frame 5 (0.0 mm) and 6.2 mm off on frame 6, yet the label said 1-4, and End on the last frame shortened 1-11 to 1-10. The off key now goes on the next frame, so the label is a-f and frame f is truly held. Line: "LeftFoot: location contact ends at frame 5 (now 1-5)". If the contact already ends there: "the contact already ends on frame 11".
- **Finding 21 (fixed).** P / O inside a contact with Auto key on or off: end after the first frame, remove on it ("removed the contact (location 1-11) - it started on this frame"). Before, with Auto key off nothing happened; with Auto key on the first frame said only "PIN location off".
- **Finding 22:** Remove contact names what it removed (it said "contact removed" while also deleting a rotation contact). **Finding 23:** End is greyed with "(it already ends on this frame)". Kept as is: P outside a contact silently merges with a later contact.
- **Round trips with the new entries** (biped and tentacle, 6 scenarios each): repeat 0.0 mm; free frames against the raw keys 0.0 mm; animator value change 0.0 (2e-9 once, as in the old code). In 4 random sessions of 40 steps: 0 rows changed by the tool.
- **Builder's three "why off felt hard" checks:** P with Auto key off inside a contact did nothing (confirmed); P on the first frame with Auto key on removed the whole contact with a line that only said "PIN location off" (confirmed); the off frame being already free after End (not confirmed for End; the label was the fault, finding 20).

### 3.5 Item 4: look (`MARK_COLORS` in `puppet_window.py`, hover fade, `contact_numbers`)

- Label: numbers only, panel alpha 0.65 to 0.5. Hover (builder's figures): disc and ring smaller and fainter (disc 12 m at alpha 0.5 to 8.5 m at 0.26; ring 2.0 s at 0.9 to 1.2 s at 0.45; m = 1.35 x UI scale), fade `HOVER_FADE_S` = 0.135 s, a redraw only while a fade is between 0 and 1 (no timer).
- **Colours (review finding 30; the builder's recorded colours magenta, purple and teal were replaced):** live orange (1.0, 0.55, 0.0), blue (0.16, 0.45, 1.0), green (0.30, 0.85, 0.35); recorded red (0.90, 0.10, 0.12), purple (0.55, 0.10, 0.75), dark green (0.05, 0.50, 0.15). Teal and cyan were avoided because they sit on the theme's pose-bone colours. CIEDE2000, live against recorded: 29.2 / 26.6 / 26.8; closest unrelated pair red / purple 41.2; orange against the active-object orange ffaa40 8.0, against the selected-object orange f15800 15.1; red against f15800 14.3 (`review/item34/out/colour/colour_final.json`; the delta-E code was checked against the Sharma test pairs).
- **Finding 31:** the drag line, drag section and hover are white, and the bone tints follow the markers; the section tints of `puppet_v57.py` are overridden from `puppet_window.py`, so the comment at line 19 of `puppet_v57.py` is stale.
- **Finding 32 (high, fixed): hover fade.** `hover_fade["a"]` only existed after the first hover, so every draw before it raised a KeyError: no dots and no text until the mouse touched a joint. After an idle moment a new hover also started 74 % faded in. Fixed: redraws 0 in 300 idle draws, 0 in 300 draws while hovering; fade-in takes 9 redraws, fade-out 8.
- **Finding 33:** the fade state is cleared on unregister (0 timers, 0 handles). **Finding 34 (fixed):** a mark is "recorded" only when a contact key holds this frame, locks included, with one read of the keys.
- **Pictures.** The builder's GPU offscreen render crashed headless (a missing `gpu.init()`, the review found); the review's pictures are real renders of the window's own `marks()` on the GPU (`review/item34/pictures/`). The builder's `pictures/p63_marker_colours.png` and `p63_hover_before_after.png` are matplotlib drawings that show the delivered colours from before the review, not the final ones.

### 3.6 Review findings, short

| # | Finding | Result |
|---|---|---|
| 1 to 3 | item 2: why everything moves at once, designs tried, what a native solver needs | no design shipped, why-comment only |
| 10 | the builder's "Alt wrong 11 / 44 / 20" is mostly harness bias | none needed |
| 11 | pin slip when Ctrl or Alt turns a shin or forearm (66 to 82 mm) | fixed: auxiliary target weights x0.0005 with a pin |
| 12 | `_screen_basis` docstring wrong (the maths was right) | corrected |
| 13 | dead zone grows with zoom (68 px at 4.5x) | fixed: 17 px x UI scale |
| 20 | End contact here shortens the contact by a frame | fixed: off key on the next frame |
| 21 | P / O inside a contact did nothing or said too little | fixed: end or remove, always |
| 22, 23 | Remove contact text; End greyed text | fixed |
| 30, 31 | colours; drag line, hover | fixed: one `MARK_COLORS` table, white drag line |
| 32 | all dots hidden until the first hover (KeyError); marked "high" | fixed |
| 33, 34 | fade state on unregister; wrong "recorded" state | fixed |
| 40 to 42 | launcher, pre-existing pulls, performance | see 3.7 |

### 3.7 Regression

- **`tests_headless.py`, final run on the patched `code/`** (`tests/out/rv63p_final_*`; the patch was copied into `code/` at 18:18, the run is from 18:21 to 18:22; no traceback in the logs; the two rigs ran in parallel). Compared with window v6.2's final run (`rv62_final_*`) as published in [`tests/p63/out/rv63p_final_compare.txt`](tests/p63/out/rv63p_final_compare.txt) (script `tests/p63/cmp_hl_final.py`; the raw run files are over 30 KB and not included): **plain: 0 of 183 boolean and string results differ; Rigify: 4 of 209 differ**, all wall-clock flags that depend on the speed of the machine (`pending_at_end` of the head and foot flick, `all_were_pending` and `pending_at_cancel` of the cancel-while-pending test: false in v6.2's run, true in this one). The two rigs ran at the same time, which slows each run. The review's own comparison (delivered code, leaves that are stable across repeat runs of both versions): 0 differ (plain 1161 leaves, Rigify 1213; `review/reg/logs/hl_stable.txt`).
- **Old batteries (p61 and p62), review, re-run on the final patch** (`review/reg/logs/summary_fin.txt`; baseline = the v6.2 code through the same runner, because the v6.2 builder's logs predate the v6.2 review patch). **The old checks were not rewritten.**

  | | failed checks | of |
  |---|---|---|
  | v6.2 | 6 | 1057 |
  | v6.3 delivered | 20 | 1057 |
  | v6.3 final patch | **32** | 1057 |

  The 32: 14 are intended v6.3 changes (`p61_ca` "Ctrl on a dot starts a drag that poses": 11, v6.3 moves 0.0 mm on purpose; `p61_pie` "pie has the 7 entries": 3); 12 are the old End and P / O behaviour of the pie, changed by findings 20 and 21 (`p61_pie`: 6, "End contact here (Auto key OFF) ends the contact at this frame" and "after the end frame no contact entries"; `p62_pie`: 6, the old "turn Auto key on" text and "changed nothing"); 6 are stale checks that fail the same way on v6.2 (`p61_ed` "contact wins": 2; `p62_b` save-copy: 4). The new `item34/scripts/tp62/t3_pie34.py` passes 5 of 5 on both scenes; `t3b_state` 18 of 18 and `t3f_panel` 11 of 11. Traceback in any log: 0.
- **Variety rigs and scenes** (ARP, Mixamo, CloudRig, Rig Creator, quadruped, tube, wall, steps): all 8 start with 0 errors; joint drag 47 to 49 mm of 50, skin drag hit, pie pin set and cleared; holds 0.004 to 0.113 mm; the wall shows 57 mm at frame 8, as in v6.2. Contact labels move by one frame as End now says.
- **Round trip** (`rt62.py`, 20 runs): repeat 0.0 mm, keyed control 0.0 (2e-9), jump after a key 0.0 except 0.001 mm once.
- **Launcher.** All 8 `-DryRun` runs print the command, write nothing and leave the console environment unchanged (`review/reg/logs/launcher_dryrun_fin.txt`). `-Graceful` turns the solver switch on (both variables are needed); it also enables any other `PUPPET_*` tuning variable already in the caller's environment for that child. The launch JSON labels still say "(v6.2)" (left as written: `launch_user.py` also builds the names of its status files from the label).
- **Performance.** Drag step, pull battery, v6.2 and the patch at the same time on the same load: 13.48 s against 13.47 s (plain), 16.22 s against 16.24 s (Rigify); solver time for identical iteration counts +0.1 %. A quiet serial timing of held frames was not done.
- **Pre-existing, not changed (finding 41):** arm pulled past its limit with the feet pinned, the head jumps 69 to 117 mm per 10 mm step (plain), 110 mm (Rigify, elbow forward); Rigify chest pulled sideways or back with feet pinned, foot pin slip 3.4 to 5.4 mm.
- **The builder's** own regression statement (deterministic battery bit-identical; `tests_headless.py` equal in booleans and strings except wall-clock entries; p61 and p62 "not re-run") is superseded by the lines above.

### 3.8 Not tested, and what to watch in a hands-on

Not tested: a real window (event timing, real undo, the pie's look and size, the feel of the fade, HiDPI, drawing of the drag line); camera shift or roll in perspective; the Rigify contact flow through the pie; **the quiet serial held-frame timing**; the battery with the graceful-limits setting on.

To watch (builder): Ctrl-drag on a dot and on the skin from the top and bottom views; the dead zone near the joint; Alt on a bone pointing at you; hinge joints that cannot take the full turn; the pie with the new boxes (size, length of the greyed reasons); the hover fade and the colours (the purple and blue pair at small dot sizes on a dark theme; the orange pin against Blender's selection orange); thigh pulls with `-Graceful` to see the experiment.
