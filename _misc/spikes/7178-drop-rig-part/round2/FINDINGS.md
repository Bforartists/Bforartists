# #7178 round 2: drag a rig part to a glowing target, build it on release

Build: Bforartists 5.3.0 (Blender 5.4.0 Alpha core). Everything below was run headless (`-b -Y --factory-startup`, private settings and temp folders). No window was opened, no drawing code was executed, the GPU was never initialised. All numbers come from `results/` and `logs/`, made by `run_all.sh` (a few minutes; 21 s of it is the 198k-vertex bind). After an independent review the code was patched and everything was re-run on the final code (section 3.12); the numbers below are from that final run.
**Not seen live:** the shelf drag, the preview drawing, OpenGL and Vulkan. See "Not checked" at the end.

## 1. Overview

Round 1 placed three marker empties from a fixed T-pose template. Round 2 replaces the template by a limb finder (`tube.py`): from one cursor ray it finds the limb under the cursor as a centre line with radii, decides which end is the root, and plans the joints. A builder (`build_part.py`, the #7179 builder turned into a function) then builds the part there and then, either into the armature that owns the socket under the cursor or into a new armature, and binds the mesh. The drop module (`bfa_rig_drop.py`) pre-draws the result on every mouse move (data only, drawn by a handler), cycles the variants on the wheel, flips the root on F, and builds on release; nothing is left in the scene except the rig.
Headline numbers against round 1:
- With the cursor on the arm of a T-posed biped the planned joints are 2 to 49 mm from the reference joints in front, back and low-front views (shoulder 13 to 29 mm); round 1's template markers were 5.6 to 13.6 mm median in the same views, so the finder matches the template without needing it. Top and 3/4 views are weaker at the shoulder (49 to 123 mm).
- With the cursor on the arm of an A-posed body the finder beats round 1 in numbers but is not usable yet: the elbow is 15 to 220 mm off in the builder's runs, and in the review's frontal views (front, back, high, low) the elbow median is 110, 128, 181, 197 mm on the female body and 143, 16, 148, 111 mm on the male body, about half an upper arm (the female upper arm is 216 mm). Round 1, aimed at the shoulder pixel: 219 to 287 mm. With the cursor on the shoulder pixel of an A-posed body the finder mostly picks the torso or a leg instead of the arm (elbow 242 to 490 mm) and is no better than round 1.
- The review found that 569 of 1,616 found drops on the female body and 200 of 1,541 on the male body are on the wrong limb or have the shoulder more than 15 cm off, while the preview shows green. A real build on the female body (front, cursor on the upper arm) puts the deform heads 70 / 108 / 21 mm off, and the IK then bends sideways (backward share of the elbow's motion 0.06 to 0.44 female, -0.02 to 0.83 male, against 0.98 to 1.00 on T-posed bodies).
- A search costs about 1,200 to 3,800 ray casts: 5 to 17 ms median on the bipeds (91 ms worst in the builder's runs; the review measured 953 of 12,960 searches over 20 ms, heavy biped worst 154 ms, 95th percentile 76 ms), against round 1's 0.07 ms. A build at a socket takes 13 to 54 ms; the automatic-weights bind of the 198k arm takes 20.9 s.
- The view along the arm still fails, as in round 1.

**Independent review (section 3.12).** A separate review re-measured the build with its own camera, 12 views, 5 aims, both arms and four bodies (3,240 searches per body), and ran the release path headless. Verdict: ready for the hands-on on the torso stand and the sculpted arms with its patch; "not yet" on A-posed bodies. Patched and applied here: (1) a mesh that an armature already deforms shows doubtful when no socket is hot, and the release refuses (no double bind); (2) "Remove Last Built Part" gives the mesh its old parent back; (3) a build that raises cleans up fully; (4) chains with no bend space their elbows evenly. Applied on top: a drop on a bare body now binds only the region around the part (vertices farther than 1.5 radii stay unweighted and still: moving the IK hand 20 cm moves 0 of 489 far vertices on the light biped and 0 of 7,105 on the female body, against up to 718 and 1,459 mm before); the artist's mode is restored (Pose Mode stays Pose Mode); Remove Last is disabled after an undo; F ignores key repeats; a new armature gets `bfa_rig_body`; the one undo step is now checked headless. What remains: A-pose junctions and the shoulder estimate, the sideways IK bend on A-posed bodies, the view along the arm, the heavy biped from 30 degrees above (a 1.38 m hand-to-pelvis tube shown green), and the search cost.

## 2. For the artist

- 🧲 **Dragging.** You drag the part from the shelf over the viewport. Every socket of a matching kind on any rig in the scene shows as a blue ring; the one the drop will use (within 5 cm of the cursor ray) turns bright with a double ring. Over a bare mesh the limb under the cursor lights up: rings along its length at the measured radius, a thin centre line, the root end marked yellow (circle and cross), joint dots, and a ghost of the bones that will be built (a line joint to joint along the limb with a small diamond). The highlight follows the mouse. If nothing limb-like is found the marks turn orange and the status bar says why (too thick, along the limb, no mesh); a release then builds nothing.
- 🔄 **Wheel and F.** The wheel cycles the variants: arm (two-bone IK), chain with two elbows, chain with three elbows; the ghost changes with it. F flips which end is the root. The sidebar tab Rig shows the same choice and a limb radius limit (default 12 cm; the sculpted arm needs 20 cm).
- 🏗️ **Release.** The part is built in one go: bones through the centres of the tube, parented into the socket's armature (or a new armature at the mesh's frame), mesh bound, rig description written. The #7179 operators (snap, switch IK/FK) work on the built arm. Esc, right button, or a release outside the viewport builds nothing.
- 🌱 **Next part.** A built part declares its own sockets: the arm has a wrist socket (`digit_root`). The shelf part also plugs into it (a chain on a wrist), so you can drop a second part on the first.
- 🧹 **Clean scene.** The part asset's armature is never linked into the scene. In the tests the only new object is the new rig (or none, when the part joins an existing armature).
- ⚠️ **Rough.**
  - The aim matters. On the arm of a T-posed body it works; on an A-posed body the elbow lands about half an upper arm off in frontal views, the preview shows green even when the limb is wrong, and the IK bends sideways. Aimed at the shoulder pixel of an A-posed body (chest behind the arm) it often grabs the torso or a leg. Do not use A-posed bodies for the hands-on yet.
  - A view along the arm fails. A lowered arm (45 to 60 degrees) puts the shoulder 116 to 175 mm off in frontal views, and an elbow bent 90 degrees along the view puts the elbow 155 mm off.
  - A heavy biped seen from 30 degrees above can show a 1.38 m tube from the hand to the pelvis in green.
  - A drop on a bare body binds only the region around the part; the rest of the body stays unweighted and still. A drop without a socket on a mesh that is already bound is refused (drop on a socket).
  - Automatic weights on 198k vertices block the interface for 21 s on release.
  - There is no hand or digit part yet, only the wrist socket.
  - Ctrl+Z removes a built part in one step (checked headless on the build operator). "Remove Last Built Part" restores the weights it blended in and the mesh's old parent, and is disabled after an undo.

## 3. Technical

### 3.1 The limb finder (`code/tube.py`)

All ray casts go to one mesh object through `Scene.ray_cast`; surfaces of other objects are passed through; every cast is counted.
- **Seed:** round 1's `thickness_centre` (body rule unchanged): centre `c0` and thickness `t0` of the first chord on the cursor ray. A seed with a radius above the limb radius limit (12 cm) is "too thick": no tube.
- **Axis:** in the plane perpendicular to the view ray, directions every 10 degrees, both senses. A run steps from `c0` by max(0.25 x radius, 4 mm) and takes a view-parallel chord at each step while the thickness stays within 0.3 to 2.5 x `t0` and does not jump by more than 1.6 x between steps. The direction with the longest two-sided run wins, refined by 5 and 2.5 degrees. A limb that points towards or away from the viewer leaves the parallel ray of the previous step, so the chord is taken at the depth nearest to the previous centre (`Cast.chord_line`); without this the 3/4 views found no direction.
- **Medial line:** from the centre to both ends: chord midpoint along the view, then the midpoint of two side rays along (walking direction x view); the walking direction follows the last four centres. A walk stops at the tip (no chord, or thickness under 6 % of the running median) or at the body. "Body" is a thickness above 1.8 x the median of the last 12 steps, or above twice the radius limit, that stays thick for 15 cm of walking. A thick stretch shorter than that (a palm, a paw) is kept and the walk goes on; this was added because the first version took the palm for the body and put the root at the hand.
- **Root:** the end that opens into the body; if both or neither do, the thicker end. F flips it.
- **Joint at the root:** the walk stops inside the body, past the joint. The joint is put at the thickest point just before the final ramp (go back from the stop while the smoothed thickness falls, then take the largest value within 10 cm). Measured on the light biped (front, back, low front) this gives 13 to 17 mm at the shoulder; an earlier fixed-inset rule gave 78 mm, a rule on the global median 80 mm.
- **Other joints:** wrist at 0.721 of the line from the root joint to the fingertip (hand proportion 0.279, calibrated on the light biped's own tube, then tested on the other three bodies); elbows at the strongest bend above 15 degrees inside 0.3 to 0.8 of the root-wrist distance, else at 0.545 of it (the arm recipe's proportion); with N elbows: bends first, then evenly. The wrist is placed by proportion only; the "thickness grows again at the hand" rule from the task was not built.
- **Nothing found:** the preview says so; a release builds nothing. Reasons seen: no mesh, no back surface, too thick, no limb direction, tube shorter than 18 cm, longer than 1.4 m (a line that ran on into the body). When the cursor ray finds no limb, rays parallel to it on rings of 2, 4 and 7 cm are tried (up to four candidate seeds; the tube nearest to the cursor ray wins); `snapped_cm` says how far. A variant that also looked around when the tube opened into no body or into two was tried and switched off (`WEAK_SNAP`): it helped one A-pose view, hurt several others and cost four times the time.
- **Sockets:** a socket is a point (bone head plus `bfa_rig_socket_offset`). When the cursor ray passes within 5 cm of one (and within the body's thickness on the ray, 10 cm slack, as in round 1) the root joint moves to the socket and the other joints are planned again on the shorter line (`with_root`).

### 3.2 T1: joint errors on the bipeds and the A-posed bodies (`results/t1_*.json`, `results/t1_summary.json`, `logs/summary.log`)

Setup: round 1's views plus a 60 degree view, each orthographic and perspective (5 m, 50 mm); per setting 10 jittered drops (random point on a 1 cm disc at the character, seed 7178) plus the exact aim, so each cell pools 20 jittered drops (ortho and perspective). Error = distance of the planned joint to the Rigify deform-bone head, in the mesh object's space. The rig copy and the mesh file hold identical vertices (0.0 mm difference) for the light biped and both A-posed bodies; for the heavy biped the identity was not re-checked in this round (its reference file holds no vertex list).
"Shoulder aim" = the pixel of the shoulder joint (round 1's aim). "Arm aim" = the pixel of the middle of the forearm, i.e. a cursor on the arm. Cells: median error in mm of shoulder / elbow / wrist over the drops that found a tube; in brackets the drops that found a tube out of 20.

**Shoulder aim**

| view | light biped | heavy biped | female A-pose | male A-pose |
|---|---|---|---|---|
| front | 13/16/21 (20) | 14/11/15 (20) | 451/242/446 (20) | 116/382/416 (20) |
| back | 17/7/5 (20) | 18/9/17 (20) | 455/241/442 (20) | 176/382/416 (19) |
| low front | 13/6/2 (20) | 16/13/12 (20) | 437/272/590 (20) | 94/490/784 (20) |
| top | 66/41/17 (20) | 64/73/82 (20) | 48/133/45 (13) | 45/129/282 (20) |
| 3/4 eye right | 109/179/273 (18) | 114/186/279 (20) | 277/249/545 (20) | 63/472/774 (20) |
| 3/4 eye left (arm side) | 123/232/19 (20) | 60/89/18 (20) | 284/240/510 (20) | 114/455/687 (9) |
| 60 deg, arm side | 31/15/11 (19) | 23/23/37 (17) | 136/278/535 (18) | 52/449/690 (6) |
| side, along the arm | 200/510/756 (16) | 408/527/719 (17) | 73/7/46 (12) | 170/480/749 (5) |

**Arm aim**

| view | light biped | heavy biped | female A-pose | male A-pose |
|---|---|---|---|---|
| front | 29/10/8 (20) | 48/32/11 (20) | 84/122/20 (20) | 140/84/52 (20) |
| back | 19/17/14 (20) | 50/27/10 (20) | 88/127/3 (20) | 128/16/65 (20) |
| low front | 27/19/10 (10) | 25/16/8 (10) | 250/220/92 (20) | 129/128/32 (20) |
| top | 77/51/28 (20) | 76/45/19 (20) | 46/131/40 (20) | 68/72/188 (20) |
| 3/4 eye right | 64/49/37 (20) | 50/40/31 (20) | 58/18/8 (20) | 80/34/13 (20) |
| 3/4 eye left (arm side) | 61/104/38 (20) | 43/33/32 (20) | 131/168/16 (19) | 134/199/91 (20) |
| 60 deg, arm side | 162/99/40 (20) | 145/95/32 (20) | 68/15/22 (20) | 113/73/53 (20) |
| side, along the arm | 310/524/737 (14) | 200/516/750 (16) | 72/61/44 (20) | 100/21/68 (20) |

Medial-line distance (centre line against the reference bone axis, mean over the tube, median over drops, mm; arm aim): light 2 to 15, heavy 5 to 16, female 6 to 24, male 8 to 19 (side view of the T-posed bodies about 300).

Reading it (measured first, then inferred):
- Measured, against round 1 (T-pose biped, shoulder pixel, template markers 5.6 to 13.6 mm median in front, back, low front): the finder gives 2 to 21 mm in the same views and bodies at the shoulder aim, so on a T-pose it matches the template without needing it. Top and 3/4 views are weaker at the shoulder than round 1's markers (64 to 66 mm top, 109 to 123 mm 3/4) because the root joint estimate is weaker there.
- Measured, A-posed bodies (round 1: elbow 219 to 287 mm, wrist 432 to 530 mm, shoulder pixel): with the cursor on the arm the female body's elbow medians are 15 to 220 mm and the male body's 16 to 199 mm; wrist 3 to 188 mm; the shoulder is 46 to 250 mm, the weak joint. This beats round 1 in numbers, but the review's frontal views (front, back, high, low) show the elbow about half an upper arm off: female 110, 128, 181, 197 mm (the female upper arm is 216 mm long), male 143, 16, 148, 111 mm. The review counted 569 of 1,616 found drops on the female body and 200 of 1,541 on the male body on the wrong limb or with the shoulder more than 15 cm off, with a green preview. The comparison with round 1 is fair in views (frontal against frontal) but not in aim: round 1 aimed at the shoulder pixel, and at that aim round 2 is no better, as the next sentence says. With the shoulder pixel as aim the A-posed numbers are as bad as round 1 or worse (elbow 242 to 490 mm), because the cursor sits on chest and the finder follows the torso or a leg. A tube found does not mean the right limb.
- Measured by the review, other limits: a T-posed arm bent 45 degrees forward or raised 60 degrees works (elbow 16 and 20 mm median; a bend found in 189 of 198 drops); an elbow bent 90 degrees along the view puts the elbow 155 mm off; an arm lowered 45 to 60 degrees puts the shoulder 116 to 175 mm off in frontal views (the same cause as on the A-posed bodies: the shoulder estimate fails when the arm hangs); on the female body's straight arm (real elbow angle 11 degrees) a bend above 15 degrees was reported in 178 of 209 drops and the elbow median is 119 mm.
- Measured by the review, heavy biped: from 30 degrees above the front the walk turns at the shoulder and runs down the torso; the result is a 1.38 m tube from the hand to the pelvis (just under the 1.4 m limit) shown green; the shoulder is more than 400 mm off in 96 of 118 found arm drops, medians 561 to 565 mm. From 20 degrees below the same happens at the shoulder pixel (33 of 54 drops, median 552 mm); with the cursor on the arm from below it is right (36 to 38 mm). My own low-front cell on the heavy biped (median 16 mm) hides a 563 mm worst case of the same kind.
- Measured: the view along the arm (side) is hard as in round 1 (shoulder 200 to 408 mm on both T-posed bodies at the shoulder aim, 310 and 200 mm at the arm aim; 14 to 17 of 20 drops get a tube, and it is the wrong one). The A-posed bodies' side view is easier because the arm hangs across the view.
- Measured: the root end is the shoulder end in every found drop of my T-posed runs in all views except the side view (review, cursor on the arm, side views excluded: light 1,555 of 1,558, heavy 1,474 of 1,480; the heavy biped's high view is the exception above). On the A-posed bodies at the shoulder aim it is wrong in most drops of the front, back and low-front views (counts in `t1_summary.json`: for example female front 1 of 20 right). For a floating limb (arm cut off at the shoulder) the thicker end was the root in 2,159 of 2,159 (light) and 2,160 of 2,160 (heavy) review drops.
- Measured by the review, side view with the cursor on the arm: 7 of 49 found drops on the right limb (light), 14 of 59 (heavy).
- Inferred: the shoulder error on T-posed bodies is nowhere near zero (13 to 17 mm best case); elbow and wrist depend on it and on the tube's tip (fingertips, calibrated hand proportion).

### 3.3 T1 on the sculpted arm meshes (no reference joints; `results/t1_sculpt.json`, `results/t1_sculpt_hi.json`)

Drops on the centroid of a slice along the long axis (t = 0.15, 0.3, 0.5), 8 views, orthographic and perspective, the other mesh hidden, limb radius limit 20 cm: 48 drops per mesh. "Inside" = ray parity in +X and -X, as in round 1.

| | 3k mesh (2,990 vertices) | 198k mesh (198,122 vertices) |
|---|---|---|
| tube found | 27 of 48 | 33 of 48 |
| centre-line points inside | 577 of 739 (78 %) | 716 of 716 |
| planned joints inside | 79 of 108 (73 %) | 132 of 132 |
| bend above 15 degrees found | 19 | 24 |
| root end "body" / "thicker end" | 5 / 22 | 18 / 15 |
| root clusters (15 cm), largest | 4 clusters, 9 of 27 | 4 clusters, 16 of 33 |
| search ms median / worst | 3.7 / 23.6 | 10.6 / 49.4 |
| searches over 20 ms | 6 of 48 | 12 of 48 |
| ray casts median | 808 | 1,515 |

The root end is not consistent across drops on either mesh; the review, with both meshes visible as in the launcher, found the root at the end with the larger cross-section in only 135 of 334 found drops on the 198k mesh and 108 of 233 on the 3k mesh (11 and 23 drops took the other mesh). The mesh has a large fist-like blob at one end and a thick arm (radius about 13 cm). No joint reference exists, so correctness of elbow and wrist on the sculpt is not checked. For comparison round 1 (random interior drops, template placed by bounding box): markers inside 74.6 % and 73.0 %; that is a different question (aim at the arm centre line here).

### 3.4 Search cost (`ms` and `casts` per `find_tube` call, seed included; one `Scene.ray_cast` costs 2 to 7 microseconds here)

| body | median ms | 95th percentile ms | worst ms | searches over 20 ms (of 320) | median casts |
|---|---|---|---|---|---|
| light biped | 6 to 7 | 27 to 42 | 52 | 28 | 1,700 to 2,000 |
| heavy biped | 11 to 17 | 60 to 67 | 91 | 57 | 2,400 to 3,800 |
| female A-pose | 6 to 7 | 18 to 36 | 44 | 19 | 1,400 to 1,500 |
| male A-pose | 5 to 7 | 6 to 34 | 37 | 34 | 1,200 to 1,400 |

(Ranges are the shoulder-aim and arm-aim runs; final run.) The sculpt rows are in 3.3. Round 1's placement took 0.07 ms (about 6 casts). In all, 138 of 1,280 headless searches on the four bodies were over 20 ms in my runs.
The review measured more: 953 of 12,960 searches on the four bodies over 20 ms; heavy biped 425 of 3,240 over 20 ms, 95th percentile 76 ms, worst 154 ms; and with both sculpt meshes visible, as in the launcher's sculpt window, 40-step mouse sweeps in 6 views x 2 modes gave 148 of 492 searches over 20 ms on the 198k mesh (95th percentile 41 ms, worst 62 ms) and 122 of 492 on the 3k mesh. The difference to my numbers is the drops: the review used 12 views, 5 aims, both arms and a Gaussian aim error (3,240 searches per body, including oblique and high views that walk much farther), my runs 8 views, 2 aims, one arm (320 per body); my sculpt runs hid the other mesh, the review's had both meshes visible, so every cast also passes the second mesh's surfaces. Both are valid; the review's is the closer to what the hands-on will do, so expect the throttle to be active often on the heavy biped and in the sculpt window. The module throttles to the newest mouse position when the last search took more than 20 ms (`SEARCH_BUDGET_MS`, timer every 30 ms); that logic was exercised only as code paths, not live. In the module, `make_state` takes 6.7 ms (tube) and 7.4 ms (socket) on the stand.

### 3.5 T2: build on release (`results/t2_*.json`, `logs/`)

| | at the socket (stand, arm) | chain2 / chain3 at the socket | sculpt 3k, new armature | sculpt 198k, new armature |
|---|---|---|---|---|
| tube found in | 7.5 ms, 1,985 casts | 8.0 / 7.7 ms | 4.9 ms, 1,001 casts | 45.2 ms, 1,279 casts |
| build time | 53.5 ms | 13.2 / 14.2 ms | 71.7 ms | 21.1 s (20.9 s is the bind) |
| joint error vs reference | shoulder 0.0, elbow 12.1, wrist 21.3 mm | not measured (no chain reference) | no reference | no reference |
| deform bone heads inside the mesh | 5 of 5 | 4 of 4 / 5 of 5 | 2 of 5 | 5 of 5 |
| centre-line points inside | n/a | n/a | 27 of 38 | 40 of 40 |
| description valid (controls, ids unique, no duplicates, deform refs resolve) | yes, 5 controls | yes, 4 / 5 controls | yes, 5 | yes, 5 |
| wrist socket `digit_root` | yes | yes (`hand.R`) | yes | yes |
| new objects | none (part joined the stand's armature) | none | the new rig only | the new rig only |
| part asset armature in the scene | no | no | no | no |
| #7179 snap FK to IK / snap IK to FK / switch to FK / back to IK (deform residual, mm) | 0.0006 / 0.054 / 0.0004 / 0.053 | not run | 0.002 / 0.010 / 0.001 / 0.011 | 0.0008 / 0.016 / 0.001 / 0.016 |
| operator rotation residual (poses in the elbow's hinge plane only) | 0.0 degrees | | 0.0 | 0.0 |
| weights | 114 of 666 vertices re-weighted (region mode), the rest unchanged | same | whole mesh (the part's region covers 77 % of it, mesh diagonal 2.10 m against 1.10 m of new bones); 772 of 2,990 vertices had no heat weight and got the nearest bone | whole mesh (region covers 63 %, 2.08 m against 1.09 m); 0 vertices without weight |

More about the socket build (`blend/torso_socket.blend`: the torso stand of round #7179 with spine and left arm kept and the description intact, the full light biped mesh bound to its deform bones by automatic weights, and a socket for the right arm on `spine_3`): cursor on the socket in a front orthographic view; the socket point is 0.0 mm from the reference shoulder (it is mirrored from the left arm's shoulder, so the shoulder error 0.0 is by construction; the elbow and wrist errors are the real test). Root bones are parented to `spine_3`; `ik_arm_pole.R` and `ik_hand.R` to `root`. Part collection `Arm.R` (kind `arm`), property `bfa_rig_plug` = `limb_root`. New bones' weights were computed on a temporary armature holding only those bones and blended in within 1.5 x the median tube radius; the old weights of those vertices were scaled by what the new bones took; removing the part restores them (max difference below 1e-4). The pole angle fitted to -90 degrees, rest error 0.003 mm. The sculpt 3k tube was 115 cm with a 37 degree bend taken as the elbow; the 198k tube 113 cm with a 20 degree bend.
The "rotation residual 0.0 degrees" holds only for poses in the elbow's hinge plane. With the FK forearm also turned 0.15 rad about its own axis, "Snap IK to FK" leaves 10.2 degrees on the deform bones (position still within 0.03 mm); the built part on the sculpt arms leaves 7.6 and 7.9 degrees; the stand's own left arm, built in round #7179 from the reference rig, leaves 10.05 degrees for the same pose. So it is an IK limit shared with the #7179 arm, not a defect of the part (`results/review_rerun/results/r3_socket_front_ortho_arm.json`, `r6_stand_left.json`, `r3_sculpt_*.json`).
A new armature (a drop on a bare body, not in this table) is bound by region: weights only for vertices within 1.5 x the median tube radius of the part's bones, the rest unweighted and still, unless the mesh is the limb (region covers 70 % of it or the mesh diagonal is under 2.8 x the length of the new bones), as in the sculpt columns. Measured on the review's release path (IK hand moved 20 cm; far vertices = those farther than 30 cm from the arm): light biped 111 of 666 vertices re-weighted, 0 of 489 far vertices move (before: all 489, up to 718 mm); female body 1,526 of 12,502 re-weighted, 0 of 7,105 far vertices move (before: up to 1,459 mm). A second arm dropped on the bare, already bound mesh is refused ("the mesh is already bound to ...: drop on a socket").
Files saved after the build (stand with arm, sculpt 3k) were re-opened in plain Blender (a newer-binary warning only) and in Bforartists with `-Y`: no error, 0 text blocks; the stand file shows parts `Spine`, `Arm.L`, `Arm.R`, 13 controls all with a known part, ids unique, 21 constraints and 9 drivers kept (`results/t2_reopen_*.json`). The 198k file was not saved and re-opened (size); the 3k file stands in for it.

### 3.6 T3: the module headless (`results/t3_module.json`, 40 of 40 checks pass)

The cases without a socket run on a bare copy of the body (the module refuses a mesh an armature already deforms). Checked, with stand-ins for events and a fake window: the asset (local object not linked to any scene or collection; file asset read without leaving an object or armature behind; the Custom route fails cleanly without a library); wheel up cycles arm, chain2, chain3, arm; wheel down goes back; F flips and flips back; preview data for a tube case (centre line, rings, root, tip, 4 joint dots, ghost bones, socket ring), the ghost has 3, 4 and 5 bones for the three variants; flip moves the root 0.60 m; a socket case (hot ring present, root on the socket, 0.0 m); a doubtful case (chest, limb radius limit 4 cm: "too thick for a limb (21 cm along the ray)", only seed marks and socket rings drawn); a ray that hits nothing; session cleanup (handler, cursor, timer, status text) after end twice, after finish (build), after cancel (release with no limb), after an exception in `modal`, and `cancel()` after `end`; build through the operator (13 bones, collection added); removal by "remove last built part" (bones, collection, groups and weights restored); a second part dropped on the first arm's wrist socket (parented to `DEF-hand.R`, new names, ids unique); scene objects unchanged; unregister leaves no handler. Added after the review: a drop without a socket on a bound mesh is doubtful and refused; a key repeat of F does nothing; chain2 on a straight arm spaces its three segments evenly (0.161, 0.162, 0.162 m in the review's re-run); a new armature carries `bfa_rig_body`; and the undo: `ed.undo_push`, the build through the operator (17 to 30 bones, 8 to 13 groups), then `ed.undo` with a window and screen override brings back 17 bones, 8 groups and the old collections, and "Remove Last Built Part" is disabled afterwards (the stored part is gone). Not seen: the modal operator pushing its step when it returns FINISHED (inferred).

### 3.7 T4: launcher

`launch_user_window.ps1 -Backend opengl|vulkan -Subject light|heavy|apose|sculpt [-WithRig] [-DryRun]`: parser errors 0; 10 dry runs print the right command lines (plus 2 with `-WithRig`); `-WithRig` with the sculpt is refused; file counts in the work folder are equal before and after the dry runs. `launch_user.py` parses; it was not executed (it reads the GPU backend name, which is not allowed headless).

### 3.8 What the description and the builder needed

- Builder changes against #7179 (marked `7178v2` in the code):
  - a function instead of a script; landmarks given by the caller (no source rig);
  - `@socket` parents go to the socket bone;
  - a unique suffix when a name exists (a second arm gives `.R.001`);
  - ids avoid ids already used in an existing armature;
  - the pole fit steps 4 degrees instead of 2 (fewer depsgraph updates);
  - bone collections are reused;
  - the part's own sockets and plug kind are written;
  - the mesh bind is by region (temporary armature, automatic weights for the new bones alone, blended in within 1.5 radii; old weights scaled down by what the new bones take; whole mesh only when the mesh is the limb) with a fallback for vertices bone heat leaves unweighted;
  - a new armature gets `bfa_rig_body` (the root bone);
  - (module) a mesh already bound is refused without a socket, a failed build cleans up fully, the old parent is restored by Remove Last, the artist's mode is restored, Remove Last is disabled after an undo;
  - the recipes travel with the part asset (`bfa_part_recipes`), so no file path is needed.
  The generic builder holds no limb names. New recipe data: `sockets_out` and `description.plug` in `arm.json`, and `chain2.json`, `chain3.json` (FK chains with the structure of the spine recipe; IK stays two-bone, decided).
- New description fields, all proposals: `bfa_rig_socket` (kind) and `bfa_rig_socket_offset` (float[3], in the bone's rest space) on a bone, `bfa_rig_socket_side` (`L`/`R`) on a bone, and `bfa_rig_plug` on the part collection (the socket kind or kinds it plugs into). The conflict from round 1 stands: the rig description note keeps sockets as private build data (`bfa_rigging_`); a drop from the shelf by any add-on needs them public.
- Torso stand: the left arm is kept; the socket is added for the right side only (`spine_3`, offset mirrored from the left arm's shoulder). The stand's mesh is the full light biped (the #7179 stand held only the torso and left arm), bound to the stand's deform bones with automatic weights, so the right arm region is weighted to the spine by heat until the arm is built.

### 3.9 Not checked

- Live: the shelf drag, the real start event, `context.asset` during a drag, the preview drawing (`POLYLINE_UNIFORM_COLOR`), the timer throttle with real mouse events, OpenGL and Vulkan, quad view, a second window, Essentials and online libraries; Windows only.
- Undo: the undo step is checked headless on the build operator (`ed.undo_push`, then `ed.undo` with a window and screen override; an earlier version of this record said it could not run headless, which was wrong). Not seen: the modal drop operator pushing its own step when it returns FINISHED; that is inferred from the exec path.
- The sculpt roots and the correctness of elbow and wrist on the sculpted arm (no reference); the heavy biped's vertex identity with its rig copy in my runs (the review found 0.0 mm on all four); plain Blender running the module (only built files were re-opened there); the heavy biped's clothes during a build; the Custom library route with a registered library; the crash with `Object.ray_cast` on a mesh with an armature modifier was not reproduced by the review.
- On a mesh over 60,000 vertices, "Remove Last Built Part" cannot restore the weights of a socket build (the snapshot is skipped).
- Not built: the wrist from "thickness grows again at the hand" (proportion only); a hand or digit part for the wrist socket; IK for the chains.

### 3.10 Failed or weak

- Shoulder-pixel aim on A-posed bodies (wrong limb); the view along the arm; top and 3/4 views at the shoulder pixel (49 to 123 mm shoulder, weaker than round 1's markers); the root end on both sculpt meshes (several clusters); the shoulder joint estimate is only 13 to 17 mm at best; automatic weights on 198k vertices take 21 s and block; a seed on a junction (chest, shoulder) may find a plausible but wrong limb.
- The IK bends sideways on A-posed bodies (review, IK hand moved toward the shoulder, backward share of the elbow's motion: 0.06 to 0.44 female, -0.02 to 0.83 male, 0.98 to 1.00 on the T-posed bipeds and 0.986 on the stand's reference-built left arm). The planned elbow lies 19 to 67 mm off the shoulder-wrist line at a false bend the finder picked, and the pole follows it. On a straight arm the pole direction comes from noise; it happened to be backward on every T-posed build. Not fixed (suggestion: below a real bend, take the direction from the character's facing).
- The heavy biped from 30 degrees above (a green 1.38 m hand-to-pelvis tube); not fixed (suggestion: a length limit relative to the part, shoulder-wrist proportion against the radius).
- Smaller, from the review: the finder holds the part spec in code (`SPECS`), so a new part (a leg, a wing) needs a code change to be found; a socket snap works only when a tube is found, so a socket on a rig with no limb mesh under it cannot be used; hidden rigs show socket rings; the chain parts use joint names `j1`..`jN` plus `wrist` under kind `chain`, which the vocabulary does not list; the `@socket` parent falls back to a bone named `root`.
- Pitfall found: `Object.ray_cast` on an evaluated mesh with an armature modifier crashed the program (access violation in the mesh wrapper); `Scene.ray_cast` with a skip of other objects is used instead.

### 3.12 Independent review and re-run on the final code (`results/review_rerun/`)

The review (its own camera, 12 views, 5 aims, both arms, a Gaussian aim error, four bodies; it found the six defects below) is in `review/` (not changed). Its checks r3 (release path), r6 (IK), r7 (module with a stand-in region) and r10 (late build error), plus its undo probe, were copied with the paths changed (`tests/review_copy/`, `tests/run_review_rerun.sh`) and run against the final code; results are in `results/review_rerun/results/`. Review "after" = the review's own numbers on its patched copy.

| Check | Review, after its patch | Re-run on the final code |
|---|---|---|
| Socket build, front view: deform heads vs reference (mm), vertices re-weighted | 0.0 / 12.1 / 21.3, 114 | 0.0 / 12.1 / 21.3, 114 |
| Socket build, 30 degrees turned perspective | 0.0 / 33.2 / 38.8 | 0.0 / 33.2 / 38.8 |
| Socket build, 30 degrees high | 0.0 / 3.5 / 4.4 | 0.0 / 3.5 / 4.4 |
| Release on the stand's forearm, away from the socket | doubtful, CANCELLED, nothing built | doubtful ("the mesh is already bound to Arm: drop on a socket"), no new object |
| Second arm on a bare, bound body | refused | refused; one rig, one Armature modifier, 0 vertices with weights from both rigs |
| Remove Last, mesh parented to an empty | parent back, follows 300 mm | parent back, follows 300.0 mm |
| Build error on a bare mesh / in the bind step on the stand | nothing left / nothing left, drivers 6 of 6 | nothing left (0 armatures) / 0 bones, 0 collections, 0 groups, drivers 6 of 6 |
| chain2 segments (m) | 0.161 / 0.162 / 0.162 | 0.161 / 0.162 / 0.162 (hand 0.166); chain3 0.120 / 0.121 / 0.121 / 0.121 |
| Drop in Pose Mode | (reported: ends in Object Mode) | Pose Mode before, Pose Mode after |
| Undo of the build (exec path): bones, groups, weights differing | 17 > 30 > 17, 8 > 13 > 8, 0 | 17 > 30 > 17, 8 > 13 > 8, 0 |
| #7179 operators on the built socket arm: snap FK to IK / snap IK to FK / switch to FK / back to IK (mm) | 0.0001 / 0.029 / 0.0005 / 0.028 | 0.0001 / 0.029 / 0.0005 / 0.028; rotation 0.017 / 10.2 / 0.022 / 0.027 degrees (10.2 with a forearm twist) |
| IK backward share, T-posed bipeds / stand's left arm | 0.98 to 0.997 / 0.986 | light 0.98 to 0.997, heavy 0.992 to 0.997 / 0.986 |
| IK backward share, female / male body | 0.06 to 0.44 / -0.02 to 0.83 | 0.055 to 0.441 / -0.021 to 0.826 |
| Module stand-in checks (r7: hot socket, shelf and sidebar release, throttle, wheel, F press and release, Esc, error in the build) | as section 2 of the review | the same results |
| Region-to-ray accuracy of `RegionView` (stand-in region offset 48/26 px) | 0.021 mm persp, 0.0 mm ortho | 0.021 mm persp, 0.0 mm ortho |
| Bare light biped, IK hand moved 20 cm: far vertices that move | not patched (489 of 489, up to 718 mm) | 0 of 489, max 0.0 mm |
| Bare female body: far vertices that move | not patched (7,105 of 7,105, up to 1,459 mm) | 0 of 7,105, max 0.0 mm; deform heads 70.0 / 108.4 / 20.5 mm (unchanged: the finder, not the bind) |
| Sculpt 198k through the review's release path | 19.8 s, 19.5 s bind | 21.3 s, whole-mesh bind |
| Sculpt 3k through the review's release path | whole mesh | region bind (1,915 of 2,990 vertices, 216 of them fixed by the nearest-bone rule), 128 ms; the mesh is 3.8 x the new bones' length, so it is not taken for a limb |

What did not reproduce or differs:
- Timing: the review measured 47.7 ms and 19.7 s for the socket build and the 198k bind; my final run gives 53.5 ms and 21.1 s (20.9 s bind). The values from an earlier run printed in an earlier version of this record (49 ms, 19.7 s, 7.6 ms) were not in the result files and are replaced by the file values: tube 7.5 ms, build 53.5 ms, 198k build 21.1 s with a 20.9 s bind.
- The 3k sculpt through the review's path is now bound by region, not whole, because its aim there lands on a shorter tube; the sculpt T2 in my own test (the longer tube) still binds the whole mesh. The size rule (2.8 x the new bones, or 70 % of the mesh in the region) is a heuristic; where it picks the region, vertices outside stay unweighted and still.
- Not re-run: the review's other scripts (r1 finder sweeps, r2 bent arms, r4 re-open, r5 headless launch, r8 sculpt sweeps, r9 launcher); their numbers are quoted above from the review itself.

The review's six defects: (1) a bare full body bound whole to the arm: fixed here by the region bind; (2) a drop without a socket on a bound mesh double-binds it: patched; (3) Remove Last loses the mesh's parent: patched; (4) a build that raises leaves a half-built rig: patched; (5) the IK bends sideways on A-posed bodies: not fixed; (6) a confident wrong tube on the heavy biped from above: not fixed.

### 3.11 Files (relative to the work folder)

- `code/tube.py`, `code/build_part.py`, `code/bfa_rig_drop.py`, `code/placement.py` (round 1 plus a cast counter), `code/bfa_rig_ops.py` (the #7179 operators, copied unchanged), `code/recipes/arm.json`, `chain2.json`, `chain3.json`, `spine.json`, `code/patches/`, `code/make_part_assets.py`, `code/make_torso_socket.py`, `code/launch_user.py`, `code/headless_views.py`, `code/view_extra.py`, `code/dump_refs.py`
- `review/` (the independent review: `REVIEW.md`, scripts, results, patches; read only), `results/review_rerun/` (the re-run of its checks r3, r6, r7, r10), `tests/review_copy/` and `tests/run_review_rerun.sh` (the copied scripts and their runner)
- `tests/t1_tube.py`, `tests/t1_sculpt.py`, `tests/t2_build.py`, `tests/t2b_reopen.py`, `tests/t3_module.py`, `tests/t4_launcher_dryrun.ps1`, `tests/run_t1.sh`, `tests/summarize.py`, `tests/tcommon.py`
- `assets/rig_parts.blend`, `assets/part_arm_preview.png`; `blend/torso_socket.blend`, `blend/ref_*.json` and the copied test meshes
- `results/t1_*.json`, `results/t1_summary.json`, `results/t1_sculpt*.json`, `results/t2_*.json`, `results/t3_module.json`, `results/t4_launcher_dryrun.json`; `logs/`
- `run_all.sh`, `run_bfa.sh`, `run_blender.sh`, `launch_user_window.ps1`, `NATIVE_NEEDS.md`, `TRY_ME.md`
