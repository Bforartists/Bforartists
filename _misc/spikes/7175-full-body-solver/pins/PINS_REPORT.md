# Pins and locks anywhere on the body: a research test on the plain biped

8 December 2026. Spike record. Everything below was measured in this run. Subject: the plain biped "A" of the plain-chain test (25 bones, no constraints, 666-vertex mesh). Kit: the frozen puppet kit v4.1 (checked with `sha256sum -c FREEZE.txt`, every line OK before and after). Headless only, no window. The Rigify light biped was **not run** (time); see "Not tested".

## 1. Overview (one paragraph)

The kit can pin any joint of the puppet skeleton (hips, chest, head, shoulder, elbow, wrist, ankle; several at once) and holds a pin to 0.0 to 1.3 mm while dragging. With the kit's own defaults the un-pinned rest of the body trails a lot: with the hips pinned a 300 mm up-and-forward hand pull moves the head 224 mm and the chest 112 mm, and with only a shoulder pair pinned a hand sweep swings the head up to 238 mm and the feet up to 136 mm. The per-joint "stiffness" numbers of the map do nothing at all in the kit's default solver form, because that form never reads them; switched on, they work only at values 100 to 10000 times larger than the Rigify map uses, and they buy less trailing by making the hand miss (miss 1.5 mm becomes 70 to 110 mm in the hips-pinned case). A different kind of setting, a soft position spring per joint that grows from the hand towards the centre (a small change in a copy of the solver), kept the same case to 21 mm miss with 27 mm head movement, and gave "only that arm moves" in the shoulder sweep (head 13 mm, miss 1.7 mm). A LOCK ("the solve does not reach past this point in the tree") is not in the kit; I added it to a solver copy. Two readings were tested. In most drags the lock changed nothing, because a part with no pin and no drag on it is already carried rigidly by the kit; locks differ from pins where the solver would otherwise bend the locked part (dragging the head top: head turns 36 deg without lock, 0 with the world reading, 0 local turn with the local reading) and where the lock cuts off the body side (lock at the shoulder: body moves 0 mm; pin at the shoulder: head moves 324 mm). Of the six kinds, PIN location, PIN rotation and PIN location+rotation are three different behaviours. LOCK rotation in the world reading is the same behaviour as PIN rotation (0.06 mm apart, so the two names collapse). The other three locks equalled "nothing" in all three V scenarios (0.00 mm). A pin can sit mid-bone only through a helper joint; that works (pin held to 0.014 mm) but needs the helper bone. Undo by restoring stored channel values was exact on all 532 drags (0.0 mm). A real Ctrl+Z was not tested.

## 2. Artist level: what you would see

Pictures: `pictures\sheets\SHEET_<scenario>.png` (overview, variants side by side, 1600 px wide, 62 to 143 KB each) and `pictures\detail\<scenario>_<variant>.png` (every target, front and side). In every picture: pale ghost = before, solid = after, green dot = where the drag started, orange star = target, black x = where the dragged point really ended, red circle = PIN, blue square = LOCK, thick blue bones = the part a lock holds. On the V sheets a legend shows: dot = location, ring = rotation, ring with dot = both, round = PIN (world space), square = LOCK (hierarchy).

Variants of stiffness used on S1 to S8 (details in 3.2): **D** kit default, **Bs / B / Bh** centre-out rotation stiffness soft / medium / hard (hips and spine stiffest, then shoulders, neck and thighs, then elbows, knees and head, then wrists and ankles), **X** soft position springs in a solver copy.

Short verdicts: "matches" means it looks like the Expected line you gave.

### S1 Pin hips, pull the right hand (SHEET_S1.png)
Two pulls: T1 = up 300 and forward 300 mm; T2 = outward 212, up 212, forward 300 mm. The hand is already at full reach in the T-pose, so both pulls ask for more than the arm can do and the spine has to give.
- D: the hips stay (0 mm). The hand reaches T1 (1.5 mm). But the head swings 224 mm (332 on T2), twice as far as the chest (112), and the left hand moves 143. Does not match: the head trails far more than "a little". The spine goes to its limit.
- Bs / B / Bh: the head trails less (73 / 31 / 3 mm on T1) but the hand stops short by 70 / 83 / 110 mm. Does not match: the body is held and the hand is not.
- X: hand miss 21 mm on T1, head 27 mm, chest 82, left hand 82 (it rides with the chest). Matches: arm and shoulder go, the chest follows, head and left arm trail a little. T2 misses 136 mm in X and 139 in D (out of reach with the hips pinned).

### S2 Pin hips and head (SHEET_S2.png)
Same pulls. In all variants the head stays (0 to 3 mm), hips 0 to 3 mm. The chest gives 37 mm (D) and the hand falls short: 68 mm on T1, 237 on T2 in D. It matches for the body (head holds, chest gives) but the "back arches" is small (chest 37 mm at most), and the reach is lost. Stiffer variants only add to the miss (87 to 276 mm). X equals D.

### S3 Pin both shoulders, sweep the right hand through 8 targets (SHEET_S3.png, detail S3_*.png)
- D: every target reached (worst 0.7 mm), shoulders held (0.02 mm). Does not match "only that arm moves": the head moves up to 238 mm (median 62), the feet up to 136 mm. A pin on the shoulder points holds those points only; the whole body turns around them.
- Bs: miss up to 9.6 mm, the body now slides as one piece (hips 51 mm). B: 7 of 8 targets miss by more than 10 mm (worst 29.5). Bh: all 8 miss, worst 286 mm. None matches.
- X: worst miss 1.7 mm, head 13, chest 4, hips 1, feet 1, left hand 3. Matches: only the arm moves.

### S4 Pin the right elbow, place the hand around it (SHEET_S4.png)
- D: hand within 14.4 mm (median 5.5), pin held to 0.28 mm, but the whole body flails: head up to 1148 mm, left hand up to 1175 mm, feet about 600 mm. Does not match "only forearm and hand move".
- Bs / B / Bh: misses 28 / 44 / 199 mm worst; the body slides rigidly (feet 173 / 238 / 209 mm).
- X: 5 of 6 targets within 4.1 mm with head 14 mm or less; the "back" target misses 32 mm and moves the head 107 mm. Matches for 5 of 6.

### S5 Pin both hands and both feet, drag hips or chest to 8 targets (SHEET_S5.png)
All variants keep all four anchors (hands 1 mm, feet 0 mm; pins moved 1.0 to 1.3 mm at most). D: 5 of 8 targets within 10 mm; the three misses are "chest forward 120" (47 mm), "twist" (70 mm) and "chest side 100" (96 mm); the legs and arms bend. This matches the Expected line, partly (3 targets cannot be made with the anchors fixed). The stiff variants and X hold the anchors too but refuse to go down: 8 of 8 targets over 10 mm for Bs, B, Bh and X. Here the kit default is the best.

### S6 Nothing pinned, pull the hand (SHEET_S6.png)
D: the hips stay (2 to 37 mm) and the body pivots around them: head 191 (482 on T2), chest 114, left hand 110, the **feet swing 222 mm (709 on T2)**. A large sweeping move: yes, matches, but it is a doll hanging on its hips, not a weight shift. Bs / B / Bh: the body slides as one piece instead (feet 100 to 280 mm, same as the hips), hand misses 10 to 28 mm. X: the body barely moves (head 14, feet 17), the hand misses 18 mm (59 on T2): it does not give a large full-body move.

### S7 Pin one foot, pull the other foot up and forward (SHEET_S7.png)
D: pinned foot 0 mm, stepping foot reaches 0.6 mm, but the head swings 314 to 392 mm because the hips do not move (6 mm): the torso folds forward. Does not match a natural step. X: head 3 mm, hips 4 to 5 mm, step foot within 3.4 mm: matches (a leg lift with the body still). Bs misses 12 mm and moves the head 38 mm (acceptable); B misses 51 mm and Bh 150 mm.

### S8 Sequence: big move, pin shoulders and sweep, pin elbow and place (SHEET_S8.png)
Per step (worst miss / worst head move / worst foot move, mm), D: step 1 0 / 191 / 222, step 2 1 / 122 / 87, step 3 10 / 706 / 253. In step 3 (only the elbow pinned) the left hand moves 1270 mm and the head 706 mm: the body spins. Does not match. X: step 1 18 / 14 / 17, step 2 2 / 6 / 1, step 3 83 / 102 / 105: steps 1 and 2 match; in step 3 one of the two targets ("elbow forward") misses by 83 mm and moves the body 100 mm. B: 10 / 26 / 33 miss, head 103 / 30 / 142. Bh fails steps 2 and 3 (miss 127 mm).

### S9 Pin a point in the middle of a bone (SHEET_S9.png)
With a helper joint at 50 % of the right forearm (see 3.6): with the joint limits ON the target is missed by 80 to 95 mm because the elbow hinge cannot turn far enough; with the limits OFF the pin holds to 0.014 mm and the hand reaches within 1.0 mm. The pin works; the limits stop the move.

### K scenarios: PIN and LOCK are different things (sheets SHEET_K1a ... SHEET_K7.png, each with pin-only, LOCK world reading, LOCK local reading)
What you would see:
- **K1a, K1b, K1c (lock neck, pull hips / chest; nothing pinned, feet pinned, feet pinned):** in all three columns the head rides rigidly with the body. Head turn 0.0 deg in the pin-only column already. The lock changes nothing (columns differ by 0.0 to 0.4 mm). With nothing pinned the whole body slides as one piece (head, hips, feet all move the full pull). So "lock the neck, pull the hips" gives the doll-on-a-sweep with the head keeping its orientation, but the pin-only solve already does that.
- **K2 (lock neck, pull the hand, nothing pinned):** pin-only and local reading are identical (0.0 mm): head tilts 19.6 deg with the chest. World reading: the head keeps its world orientation (0 deg) and the neck counter-turns 16.7 deg; the head travels 360 mm instead of 482 mm.
- **K7 (lock neck, feet pinned, pull the top of the head):** here the lock matters. Pin-only: the head turns 36.5 deg in the room and 28.6 deg against the chest (the neck bends). World reading: the head keeps pointing the same way (0 deg), the neck bends 34 deg to allow it. Local reading: the neck does not bend (0.0 deg), the head is carried tilted 25 deg with the chest. Target miss 10.0 / 14.4 / 10.3 mm.
- **K3 (lock chest, pull the hand):** local reading: the body does not move (0 mm); reachable targets within 0.5 mm, the out-of-reach one misses 92 mm. World reading: the body keeps its orientation but slides 84 mm to make the out-of-reach target (miss 8 mm). Pin at the chest: the body is held, miss 91 mm, pin slips 0.9 mm.
- **K4 (lock at the shoulder against pin at the shoulder, pull the hand):** the clearest case. Pin at the shoulder: the shoulder point holds (0.01 mm) but the whole body swings around it: head 324 mm, left hand 422 mm, head turns 37 deg. Lock at the shoulder, local reading: body 0 mm, only the arm turns. World reading: body keeps its orientation, slides only if the target is out of reach (123 mm on the out-of-reach target).
- **K5 (lock at the hips against pin at the hips, pull the hand):** the same behaviour (0.1 mm apart). Nothing drives the legs, so they stay in both.
- **K6 (feet pinned, neck locked, hips down and sideways):** same as pin-only (0.0 mm).

### V scenarios: six kinds on one joint (sheets SHEET_V1, SHEET_V1b, SHEET_V2, SHEET_V3; 8 columns: no pin or lock, 3 pins, 4 locks)
- **V1 wrist, the arm dragged by the elbow (swung 40 deg about the wrist):** no pin: the wrist travels 241 mm, the hand tilts 23 deg with the arm. PIN location: the wrist stays, the forearm folds back (elbow joint turns 53 deg), the hand turns 85 to 113 deg, the head also moves up to 702 mm. PIN rotation: the hand keeps pointing the same way (0 deg), the wrist travels. PIN location + rotation: wrist and direction held; the elbow target is missed by up to 107 mm. LOCK location, LOCK rotation (local), LOCK location + rotation: look exactly like "no pin" (0.00 mm apart). LOCK rotation (world): looks exactly like PIN rotation (0.00 mm apart).
- **V1b the fingertip dragged (wrist under each kind):** no pin: the hand tilts 8 deg. PIN location: the fingertip is dragged with the wrist stuck, the hand turns 54 deg, miss up to 46 mm. PIN rotation / LOCK rotation (world): the hand keeps pointing the same way, the wrist moves 100 mm. PIN location + rotation: the tip cannot move (miss 99 mm). LOCK rotation (local): the hand is rigid with the forearm; differs from "no pin" by 0.5 mm. LOCK location and location + rotation differ by 2.0 and 2.2 mm.
- **V2 head, pull the hips with both feet pinned (hips 60 mm in 4 directions):** no pin: the head rides with the hips. PIN rotation = no pin (0.01 mm). PIN location and location + rotation: the head is held, the hips cannot go all the way (miss up to 31 mm); with rotation held the head does not tilt (0 deg against 7.9 deg for location only). All locks equal no pin.
- **V3 foot, pull the hips (right foot pinned fully; hips 100 to 150 mm):** no pin: the left leg is carried as a rigid piece, the left foot goes down with the hips (149 mm at "down 150"). PIN location: the foot stays and **rolls 26 to 33 deg** (onto its toe). PIN location + rotation: foot stays and stays flat (0 deg world); the shin turns 51 to 64 deg. PIN rotation: foot keeps its direction but travels with the hips (looks like no pin). All locks look like no pin.

### Pin against lock: what you would see, in one paragraph
A pin is something the world holds: the pinned point stays in the room, and the body turns around it (S3, K4 pin column: the shoulder stays, head 324 mm and the other hand 422 mm swing). A lock is something the tree holds: the solve does not use the locked part, so the part stays rigid and the rest of the work is done by what is left (K4 lock column: the body does not move at all, only the arm). With no other pin, a locked body can still slide as a whole in the world reading. A lock on a part that nothing pushes (neck, wrist, foot in V2 and V3) shows no difference from not locking it.

### Which of the six kinds are different behaviours (measured)
| Kind | Different? | What it does (V1 / V2 / V3) |
|---|---|---|
| PIN location | yes | point stays, part rolls (wrist 85 to 113 deg, head 7.9 deg, foot 26 to 33 deg) |
| PIN rotation | yes (but see lock rot world) | part keeps pointing, travels with the body |
| PIN location + rotation | yes | point and direction held; costs reach (miss 107 mm in V1, 31 mm in V2) |
| LOCK rotation, world reading | **duplicate of PIN rotation** | 0.00 mm (V1), 0.01 mm (V2), 0.06 mm (V3) apart |
| LOCK rotation, local reading | duplicate of "nothing" in V1, V2, V3; real in K7 and K4 | in V1b 0.5 mm from nothing; in K7 neck turn 28.6 deg becomes 0.0 |
| LOCK location | duplicate of "nothing" in V1, V2, V3 (0.00 mm) and V1b (2.0 mm); real as "cut the body side" in K3, K4 | |
| LOCK location + rotation | same as LOCK location | |
So the six names give three behaviours in the V tests (PIN loc, PIN rot or LOCK rot world, PIN both), plus "carry rigidly" which is what the kit does anyway, plus the body-cut lock of K3 and K4. Cases where the local and location locks do something need a task on the locked part or a task that cuts the body side.

### What the kit can express today
- PIN location: yes (a pinned part). PIN location + rotation: yes (pinned part plus the map's `pins.orient`). PIN rotation only: only as a soft hold (`solver.hold_orientation`, default weight 300; I used 3000 and `hold_when_dragged`); the kit's orientation pin needs a position pin on the same joint.
- LOCK rotation, world reading: same soft hold as PIN rotation.
- LOCK location, LOCK rotation (local), LOCK location + rotation: not in the kit. Closest in the kit: the stiffness table with a very large value (1e7) on the joints. This matched my exact freeze to 0.000 mm everywhere the lock does not include the body root, but it cannot freeze the root's translation: in K3, K4, K5 the "kit-only lock" let the body slide 84, 123 and 15 mm where the exact lock gave 0.
- What I added (in `code\solve_gen_x.py`, list in 3.7): a list of frozen joints, a flag that freezes the root's translation, and per-joint position springs.

### Permanent item on the rig or temporary hold? (observations from the tests only)
- Pins (location, rotation) held a world value taken at press: the pinned position and orientation of that moment. A permanent pin would have to store a world target of its own. Not tested over time.
- The soft rotation hold (PIN rotation, LOCK rotation world) also needs a stored world orientation.
- A lock in the local reading and a lock of the body side need only "this joint or this part is frozen" (a flag and which side), no target value.
- Locks changed nothing in K1a, K1b, K1c, K6, and in the local reading of K2 and K5 (the part was already rigid); they mattered in K3, K4, K7 and in K2 (world reading), where a part is dragged or a body side is cut off. From the data: a lock fits where a limb or body part is dragged often and the user wants it left alone; a pin fits where one point must stay put in the room for one pose.
- The mid-bone pin needed an extra point on the bone (a helper joint) to exist at all.

## 3. Details

### 3.1 How it was run
- `scripts\run.sh <tag> <script> -- <args>` runs `bforartists.exe -b --factory-startup -t 1 A.blend --python-exit-code 1` with `BLENDER_USER_RESOURCES` and `TEMP` inside this folder (fresh per tag), no autoexec, no window. Subject file read from the plain-chain folder (read only).
- `scripts\pinslib.py` (map from bones plus my joint limits, a PlainRig that writes the root bone once, the drag runner, the measurement, the undo check), `scen.py` (scenario table, variants, locks), `run_scen.py` (S1 to S7), `run_s8.py`, `run_s9.py`, `run_k.py` (K), `run_v.py` (V), `sweeps.py`, `sweeps2.py` (stiffness study), `summarize.py`, `draw.py` (pictures).
- Map: the plain-chain auto map (every bone a ball joint, tip at every leaf), plus **my** joint limits: spine joints 0.5/0.35/0.35 rad (x, y, z), neck 0.6/0.8/0.5, head 0.5/0.8/0.4, clavicles 0.4, shoulder 2.0, wrist 0.9/0.5/0.9, thigh 1.4/0.7/0.8, ankle 0.7/0.4/0.5, toe base 0.7/0.1/0.1; elbows and knees are hinges with bend 0 to 150 deg (`chain_normal` axis). The limit values are my guesses, not measured from anatomy. Map files: `results\maps\`.
- 532 drags in all. Each: start from the rest pose (S8 and K: from the pose the rig has after the last drag in the sequence), 40 mouse moves along a smooth path, release (write to the rig and fit), then measure on the rig (joint positions read from the bones, mesh from the evaluated depsgraph). Median solver time 5.8 ms per move (max 26.6 ms); every fit settled.
- Not a controlled comparison with the plain-chain review: that review's map had no joint limits. I did not run the limit-free map; D here shows head 224 to 332 mm with the hips pinned, in the same range as the review's 20 to 929 mm.
- Pictures are matplotlib drawings from the evaluated mesh and joint positions (front and side). I did not try a Workbench or EEVEE render, because the markers, labels and arrows are drawn directly from the numbers.

### 3.2 The stiffness variants, exact numbers, and how the solver uses them
Solver setting passed to the kit (`Rig.make_solver`): `preset="press_e"` (the kit default), plus for B variants `stiff=True` and `stiffness=<array>` (both are accepted by the constructor; no kit file was changed).
- In the solver the posture prior adds `mu * k_j` to the diagonal of the normal equations for every rotation column of joint j and pulls the rotation back toward its value at press (`solve_gen.py`, lines 447 and 112 to 114; cost `mu * k_j * |rotation change|^2`). mu = 0.003. The drag term has weight w_drag = 30 per m^2, pins 3000.
- Tier numbers (k = k0 times the tier factor; factors 1, 0.01, 0.003, 0.001; minimum 1):
  - tier 0: Hips, Spine, Spine1, Spine2 = k0
  - tier 1: Neck, both clavicles, both shoulders (arm joints), both thighs = 0.01 k0
  - tier 2: Head, both elbows, both knees = 0.003 k0
  - tier 3: wrists, ankles, toe bases, head top and toe ends = 0.001 k0
  - Bs k0 = 3000 (tiers 3000 / 30 / 9 / 3), B k0 = 10000 (10000 / 100 / 30 / 10), Bh k0 = 100000 (100000 / 1000 / 300 / 100).
- D: the table is not used (the preset has `stiff` False).
- X: position springs in my solver copy. For each joint with weight w_j (not pinned, not the dragged joint) a term `w_j * |P_j - P_j(press)|^2` is added. w_j = 3 times (1, 0.1, 0.03, 0.01) for tiers 0 to 3, so 3 / 0.3 / 0.09 / 0.03, against w_drag 30 and pin weight 3000.
- Honest note: I chose k0 and the factors after seeing the sweeps below (two sweeps, `results\sweep_stiffness.json`, `sweep_stiffness2.json`), not before. The tiers follow your order (centre stiffest). I tried four factor shapes in sweep 2; the numbers are in the file.

### 3.3 Which setting controls the trailing, and why the numbers had little effect
Case S1 target 1 (hips pinned, hand up 300 / forward 300): miss and movement in mm (`logs\sweeps.log`).
| setting | miss | head | chest | left hand |
|---|---|---|---|---|
| D kit default | 1.5 | 224 | 112 | 143 |
| table k=3000 centre-out, `stiff` off (as the kit runs it) | 1.5 | 224 | 112 | 143 |
| same, 300000, `stiff` off | 1.5 | 224 | 112 | 143 |
| flat table k=10, `stiff` on | 5.7 | 209 | 105 | 130 |
| flat k=100 | 27.3 | 169 | 75 | 115 |
| flat k=1000 | 92.5 | 81 | 25 | 128 |
| flat k=100000 | 384 | 16 | 4 | 23 |
| centre-out k0=30 | 11.0 | 223 | 96 | 161 |
| centre-out k0=300 | 40.7 | 156 | 55 | 127 |
| centre-out k0=3000 | 99 | 44 | 13 | 68 |
| mu x 100, `stiff` off | 27.3 | 169 | 75 | 115 |
| w_drag / 10 | 5.6 | 209 | 105 | 130 |
| root weight 300 | 1.5 | 224 | 112 | 143 |
| hold orientation of hips and spine, weight 3000 | 91 | 1 | 1 | 1 |
| spine share group, weight 3000 | 40 | 864 | 179 | 983 |
| press_eh (soft world pin on the other joints, weight 3) | 60 | 10 | 43 | 44 |
| position springs (copy), s=1 | 15 | 31 | 90 | 88 |
| position springs (copy), s=10 | 54 | 20 | 39 | 47 |
| position springs (copy), s=1000 | 258 | 0 | 0 | 1 |

Findings:
1. **The default solver form never reads the stiffness table.** `press_e` has `stiff=False`; the solver uses a vector of ones (`kvec = self.kcol if self.use_stiff else ones`, line 297). Setting the table to 3000 or 300000 with `stiff` off gives the same numbers as D to the last digit. The Rigify map's table (hips 20, spine 8, neck and clavicles 3) is therefore ignored by every run of the kit's default.
2. **When read, only the product mu * k matters** (mu x 100 and k = 100 give the same row: miss 27.3, head 169). The prior is in radians of joint rotation against a drag term in metres squared, so the table must be about 100 to 10000 to compete with w_drag = 30. The Rigify values (3 to 20) are 0.01 to 0.2 of the smallest value that did anything measurable (k=10: head 224 to 209).
3. **The price is reach.** Every step that holds the body more makes the hand miss more: S1 T1 miss 1.5 mm (D), 70 (Bs), 83 (B), 110 (Bh); S3 worst miss 0.7, 9.6, 29.5, 286 mm; S7 worst 0.6, 12, 51, 150 mm. Part of this is geometry: the T-pose arm is already at full reach, so T1 needs 72 mm from the body. But the rotation table pays for it badly: B gives 83 mm miss for 31 mm head movement; the position spring (s=3 in 3.2) gives 21 mm and 27 mm.
4. **A rotation prior cannot hold the root's position.** With nothing pinned (S6) the root translation is free, so a stiffer table makes the whole body slide rigidly after the hand (feet 100 to 280 mm) instead of staying. The position springs keep the body in place (feet 17 mm).
5. Other settings: root weight does nothing when the hips are pinned; hold-orientation on the spine freezes the trailing but also the arm (miss 91); the spine share group made it worse (head 864 mm); lowering w_drag by 10 trades a little trailing (224 to 209) for 5.6 mm miss.
6. What would have to change: (a) the default form must read the table, or the table must be given in position units; (b) the weight should be per joint in position space (a spring on the joint's place) and set relative to character size, which is what X does; (c) the root needs a position weight that is as strong as the springs; (d) the table needs a rule that the weight falls from the centre out (my tiers), since the same number on the arm and on the hips gives a body that cannot reach (flat table rows).

### 3.4 Result tables, worst of all targets (mm), from `results\summary.json`
Columns: miss max / median; pins moved max; head / chest / hips / left hand / feet L / feet R max movement; targets over 10 mm miss. Files: `results\<scenario>_<variant>.json` (numbers, every drag) and `results\npz\...` (positions and meshes for the pictures).
| Scenario, variant | miss max (med) | pins | head | chest | hips | hand L | feet | n>10 mm | matches intent |
|---|---|---|---|---|---|---|---|---|---|
| S1 D | 138.6 (70.1) | 1.32 | 332 | 135 | 1 | 304 | 1/1 | 1 of 2 | no (head 224 to 332) |
| S1 Bs | 210.7 | 1.32 | 154 | 41 | 1 | 166 | 1/1 | 2 | no (miss 70) |
| S1 B | 244.0 | 1.32 | 58 | 15 | 1 | 62 | 1/1 | 2 | no (miss 83) |
| S1 Bh | 275.1 | 1.32 | 5 | 2 | 1 | 5 | 1/1 | 2 | no (miss 110) |
| S1 X | 136.0 (78.4) | 1.10 | 109 | 134 | 1 | 160 | 1/1 | 2 | yes on T1 (miss 21, head 27), T2 out of reach |
| S2 D | 236.8 | 3.23 | 3 | 37 | 3 | 97 | 3/3 | 2 | yes (head holds, chest gives, hand 68 short on T1) |
| S2 Bs / B / Bh | 243.6 / 253.8 / 276.2 | 2.1 / 1.2 / 1.0 | 2 / 1 / 0 | 15 / 9 / 2 | | 53 / 33 / 4 | | 2 | yes for body, reach lost |
| S2 X | 237.2 | 3.11 | 3 | 36 | 3 | 29 | 3/3 | 2 | yes |
| S3 D | 0.7 (0.5) | 0.02 | 238 | 44 | 7 | 115 | 134/136 | 0 of 8 | no (head 238, feet 136) |
| S3 Bs | 9.6 | 0.40 | 58 | 51 | 51 | 168 | 50/50 | 0 | no (body slides 51) |
| S3 B | 29.5 (17.5) | 1.16 | 61 | 62 | 62 | 201 | 62/62 | 7 | no |
| S3 Bh | 285.7 (104.6) | 3.38 | 58 | 58 | 58 | 185 | 58/58 | 8 | no |
| S3 X | 1.7 (0.8) | 0.02 | 13 | 4 | 1 | 3 | 1/1 | 0 | yes |
| S4 D | 14.4 (5.5) | 0.28 | 1148 | 360 | 131 | 1175 | 611/634 | 1 of 6 | no (body flails) |
| S4 Bs / B / Bh | 28.2 / 43.9 / 199 | 0.43 / 0.62 / 1.45 | 259 / 270 / 209 | 219 / 255 / 208 | 200 / 248 / 209 | | 173 / 238 / 209 | 5 / 5 / 6 | no |
| S4 X | 31.7 (2.6) | 0.62 | 107 | 138 | 21 | 143 | 26/14 | 1 | yes on 5 of 6 |
| S5 D | 95.9 (7.1) | 1.04 | 123 | 118 | 118 | 1 | 0/0 | 3 of 8 | yes (anchors hold, 3 targets not possible) |
| S5 Bs / B / Bh / X | 96 / 97 / 119 / 96 | 1.05 / 1.23 / 1.30 / 1.06 | 100 / 70 / 54 / 87 | | | 1 | 0/0 | 8 / 8 / 8 / 8 | no (targets refused) |
| S6 D | 3.7 (1.9) | 0 | 482 | 319 | 37 | 346 | 709/705 | 0 | yes (large move, feet swing 709) |
| S6 Bs / B / Bh | 22 / 24 / 28 | 0 | 277 / 258 / 280 | 240 / 248 / 280 | 221 / 242 / 280 | | 195 / 234 / 279 | 1 / 2 / 2 | yes (body slides as one piece) |
| S6 X | 58.8 (38.3) | 0 | 123 | 196 | 53 | 217 | 76/42 | 2 | no (body hardly moves) |
| S7 D | 0.6 | 0 | 392 | 164 | 6 | 233 | 0/472 | 0 | no (torso folds, head 392) |
| S7 Bs / B / Bh | 12.4 / 50.9 / 150.3 | 0.06 / 0.24 / 0.66 | 38 / 143 / 17 | | 28 / 135 / 12 | | 0/468 | 2 / 2 / 2 | yes (Bs) / no / no |
| S7 X | 3.4 (2.7) | 0 | 3 | 3 | 5 | 2 | 0/469 | 0 | yes |
| S8 D | 10.1 (0.5) | 0.10 | 706 | 170 | 2 | 1270 | 222/253 | 1 of 6 | no (step 3 flails) |
| S8 X | 82.5 (5.7) | 1.35 | 102 | 96 | 88 | 80 | 105/74 | 2 | steps 1 and 2 yes, step 3 one target missed |
| S8 Bs / B / Bh | 22 / 32.7 / 127 | 0.63 / 1.44 / 3.60 | 167 / 142 / 200 | | | | 136 / 144 / 199 | 2 / 5 / 6 | no |

Joint limits: the largest amount any joint ended beyond a limit, over all 532 drags, was 0.000 deg (the solver clamps and the rig read-back matched). "At the limit" (98 % or more of a limit): in D the spine joints, right shoulder and right elbow in S1 and S4, wrist in S8 (full lists in `summary.json`, key `at_limit`). In D, S1 and S4 the trailing is partly capped by the spine limits.

### 3.5 Lock results (`results\K*.json`, `logs\k_*.log`, `summary.json` key K)
Lock reading names: Lw = world (the part beyond the lock keeps its world orientation: soft hold, weight 3000, joints of the locked part); Ll = local (my solver copy; the joints of the locked part cannot change; root translation too where the root is on the locked side); Lk = lock through the kit's stiffness table (1e7), kit code only.
Locked part: K1 to K2, K6, K7: Neck, Head, HeadTop_End. K3: all joints except the right clavicle and below (spine, legs, left arm, neck and head), root translation frozen in Ll. K4: all except the right arm joint and below. K5: all except the spine and above (hips, both legs).
| Scenario | variant | miss max | head turn world / local (deg) | frozen part turn world / local (deg) | head / hips / left hand / feet moved (mm) |
|---|---|---|---|---|---|
| K1a (8 targets) | pin / Lw / Ll / Lk | 0.0 | 0 / 0 | 0 / 0 | 200 / 200 / 200 / 200 (all four the same) |
| K1b | all four | 98.8 (target "up 100", legs straight) | 0 / 0 | 0 / 0 | 199 / 199 / 199 / 0 |
| K1c | all four | 15.1 | 0 / 0 | 0 / 0 | 146 / 108 / 146 / 0 |
| K2 | pin | 3.7 | 19.6 / 0.0 | 19.6 / 0.00 | 482 / 37 / 346 / 709 |
| K2 | Lw | 3.6 | 0.0 / 0.0 | 0.0 / 16.7 | 360 / 36 / 342 / 712 |
| K2 | Ll, Lk | 3.7 | 19.6 / 0.0 | 19.6 / 0.00 | 482 / 37 / 346 / 709 |
| K3 | pin | 91.5 | 0 / 0 | 0.2 / 0.11 | 1 / 0 / 1 / 2 |
| K3 | Lw, Lk | 8.4 | 0 / 0 | 0 / 0 | 84 / 84 / 84 / 84 |
| K3 | Ll | 92.4 | 0 / 0 | 0 / 0 | 0 / 0 / 0 / 0 |
| K4 | pin | 133.8 | 36.7 / 0 | 48.3 / 11.9 | 324 / 2 / 422 / 89 |
| K4 | Lw, Lk | 12.3 | 0 / 0 | 0 / 0 | 123 / 123 / 123 / 123 |
| K4 | Ll | 135.1 | 0 / 0 | 0 / 0 | 0 / 0 / 0 / 0 |
| K5 | pin, Ll | 1.9 | 51.5 / 0 | 0 / 0 | 584 / 0 / 671 / 0 |
| K5 | Lw, Lk | 0.5 | 51.2 / 0 | 0 / 0 | 585 / 5 / 673 / 5 |
| K6 | all four | 5.0 | 0 / 0 | 0 / 0 | 149 / 149 / 149 / 0 |
| K7 | pin | 10.0 | 36.5 / 28.6 | 37.1 / 28.65 | 149 / 15 / 192 / 0 |
| K7 | Lw | 14.4 | 0.0 / 0.0 | 0 / 34.3 | 147 / 42 / 253 / 0 |
| K7 | Ll, Lk | 10.3 | 25.3 / 0.0 | 25.3 / 0.00 | 149 / 24 / 173 / 0 |
- In the local reading the frozen joints changed by 0.00 deg in every drag (as required); in K3 to K5 with the pin only the clavicle and spine turned 0.11 to 11.9 deg.
- Joint position difference between Lk and Ll over all targets: 0.00 mm in K1b, K1c, K2, K6, K7; 84, 123, 15 mm in K3, K4, K5 (the root translation). Lw against Ll: 0.2 to 0.4 mm in K1b, K1c; 135 mm in K2; 84 to 123 mm in K3, K4; 164 mm in K7. Pin against Ll: 0.0 in K1b, K1c, K2, K6, 1.9 K3, 422 K4, 0.1 K5, 304 K7.
- Lock drags in which pin and lock gave the same result (within 2 mm): K1a, K1b, K1c, K2 (local), K5 (local), K6. Where they differed: K2 (world), K3, K4, K7, and K5 (world, 15 mm).
- Limits: in K7 with the world reading the neck (and Spine, Spine1, Spine2) reached 99.9 to 100 % of their limits on the two down targets, so the limits, not the solver weight, set how well the head could keep its direction; no joint went beyond a limit (0.00 deg).

### 3.6 Pins anywhere
- Which joints: any joint of the puppet map, root, tips and hinges included. Run here as a pin: hips (S1, S2, K5, V1), head (S2), chest = Spine2 (K3), clavicle side shoulder joints (S3, K4), elbow (S4, S9), wrist (V1), ankle with toes (S5, S7, V3), whole hands (S5). Knee: not run as a pin (same code path as every other joint).
- Several at once: yes, up to 4 parts (8 joints) in S5.
- Hold quality: pin movement 0.0 to 1.3 mm during the drag across all S, K scenarios; pins on the root and head drift 3.2 mm at most (S2 on unreachable targets).
- Position and orientation: the kit holds orientation only for a joint that is also pinned in position (`pins.orient`). The held orientation is the one at press.
- Mid-bone point: not in the kit. A pin is a task on a joint's position (`pins_at`, `DragSession.press`, the Jacobian rows are for joint points). Workaround that worked: in S9 a helper bone (not deforming) was created in memory at 50 % of the forearm (115 mm from the elbow joint) and listed in the map as a tip joint under the elbow joint; then it is an ordinary pin. With the limits off: pin held to 0.010 to 0.014 mm, hand within 0.7 to 1.0 mm, elbow moved 139 to 150 mm. With the limits on: the move stops short (miss 80 to 95 mm, elbow only 69 to 90 mm) because the elbow hinge cannot turn that far. Pin at the elbow joint for comparison: limits off 0.7 to 1.2 mm miss, limits on 1.1 to 1.2 mm on two targets and 121 mm on "back".
- Files: `results\S9_mid*.json`, `S9_elbow*.json`.

### 3.7 What I changed in the solver copy (`code\solve_gen_x.py`, diff in `results\solver_copy_changes.diff`)
The kit's `solver\solve_gen.py` was not touched. Changes (every one marked `PINS-COPY` in the copy):
1. Line 75, constructor: three new arguments `frozen_joints=()`, `frozen_root=False`, `pos_spring=None`.
2. Lines 116 to 118 (after `self.last_cost_terms = None`): store them.
3. Line 395, in `cost()`: add `sum(w_j * |P_j - P_j(press)|^2)` over the spring joints.
4. Lines 403 to 406 (after `held = ...`): build the spring joint list (weight above zero, not pinned, not the dragged joint) and its weights.
5. Lines 450 to 452 (inside the iteration, before `free = ...`): add the spring Jacobian rows and residuals to the least-squares system.
6. Lines 454 to 456 (after `free = np.ones(nd, bool)`): when `frozen_root` set the three root translation columns to not free; for every frozen joint set its rotation columns to not free.
Used through `pinslib.make_solver_x`, which copies the argument set of `Rig.make_solver`.

### 3.8 Undo
Before each drag I stored every pose bone's channel values (location, quaternion, Euler, scale; `Rig.snapshot`). After the drag, `Rig.restore` put them back and I read the joints and the mesh again. Over all 532 drags: joint difference 0.0 mm, mesh difference 0.0 mm, channel difference 0.0 (exact). Keys were not made, so the keys an undo step would remove are not covered. A real Ctrl+Z needs a window and was not tested.

### 3.9 What the kit cannot do (seen in this run)
- A lock of any kind except the soft world-orientation hold; a lock that freezes the root's translation.
- A pin on a point that is not a joint (needs a helper joint and a helper bone in the armature).
- A pin on orientation only, without position (only the soft hold).
- Per-joint stiffness in the default form; stiffness in position units.
- Any pin or lock beyond the end of a drag (pins are held while the drag runs; nothing here tests how a pin behaves over time).

### 3.10 Not tested
- The Rigify light biped (not run; time).
- Pins on a knee.
- A real Ctrl+Z; pins or locks stored on the rig; any pin or lock over animation time or keys.
- The limit-free map (not rerun; the plain-chain review's numbers were not reproduced).
- A hand sweep other than the 8 chosen targets; targets other than those listed; more than one drag at a time.
- Locks in the world reading for the body-cut cases (K3 to K5) were only tested with a soft hold of weight 3000; other weights not tried.
- Mesh collision (hand through body) and floor contact (V3 shows the unpinned left foot moving below its start; no floor was modelled).
- The k0 and spring values were set after the sweeps (3.2); they are a demonstration of range, not a tuned design.
- Which variants a user would prefer by eye: not asked.

### 3.11 Files
- `scripts\` : the scripts above; `scripts\run.sh`.
- `results\` : `<scenario>_<variant>.json` (S1 to S9, K1a to K7, V1, V1b, V2, V3), `npz\` (positions, meshes, faces), `sweep_stiffness.json`, `sweep_stiffness2.json`, `summary.json`, `picture_sizes.json`, `solver_copy_changes.diff`, `maps\`.
- `code\solve_gen_x.py` : the solver copy.
- `logs\` : one log per run (`sweeps.log`, `sweeps2.log`, `s1_4.log`, `s5_7.log`, `s8.log`, `s9.log`, `s9_nolim.log`, `k_all.log`, `k1c.log`, `k7.log`, `v.log` (V1 only valid), `v23.log` (V2, V3), `v1b.log`, `summary.txt`).
- `pictures\sheets\` : SHEET_S1 to S9 (S8, S9 special layouts), SHEET_K1a, K1b, K1c, K2 to K7, SHEET_V1, V1b, V2, V3. `pictures\detail\` : per scenario and variant, all targets.
- Leftover user-resource folders `userres_*` and `tmp\` (created by Bforartists) are inside this folder; I did not delete them.
