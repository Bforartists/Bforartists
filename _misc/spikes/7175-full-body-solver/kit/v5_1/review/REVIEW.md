# Independent review of puppet kit v5.1

Reviewer's own harness (`review\scripts\rv51.py`, 13 tests), plus the v5 reviewer's `scripts\rvp.py` unchanged for `harm` and `keyed`. Everything ran headless (`bforartists.exe -b --factory-startup -t 1`, a fresh user-resources and temp folder per run under `review\tmp\<run>` (deleted after the runs), no window, no add-ons) on copies of the two test files in `review\rigs\`. Measured on the evaluated rig after each move's `move()` + `write_step()` (what a window would draw), unless it says "solver". Units: mm on rig joints or on the deformed mesh, degrees. "Pop" = a non-dragged joint moves more than 5x the mouse step and more than 2 mm in one move (mouse step up to 50 mm), or a joint turns more than 4 deg on a mouse step of 10 mm or less. "Old" = preset `press_e+`. Waves ran up to 20 processes at once on 16 cores, so their step times are inflated; the step times quoted in F4 come from a run with no other process of mine (`out\solo`).

## 1. Verdict

**Plain biped: closer, but not yet for an animator's window. Rigify: no.** v5.1 fixes what the v5 review measured on the paths it measured: slow lines, circles and out-and-back return within 0.3 mm, the Rigify rig is within 0.30 mm of the solver after every move (was 153 mm), keys are bracketed per channel, touch/cancel/repeat are exact, and the old solver is untouched. Against v5 the improvement is large, and on erratic mouse paths `puppet` now pops half as often as the old solver (198 vs 406 pops plain, 191 vs 340 Rigify, over 72 runs each). But a real hand on a real mouse does not move in straight lines, and on such paths:

- **(1) it still pops** in plain in-reach drags: an elbow dragged with the feet pinned throws the shoulder 113 mm (29 deg) on a 5.7 mm mouse step; crossing the arm's reach limit at 0.5 mm per move jumps the shoulder 32 mm / 12.8 deg (plain) and the forearm 28 mm / 11 deg (Rigify) in one move (the builder's F3: "at most 2.4x and 2.0 deg"). On Rigify the free arms flip between two solutions: 381 mm / 150 deg in one move (head top dragged, hips pinned), 341 mm on a 0.4 mm mouse step (hips dragged, left hand pinned).
- **(2) the same mouse position does not always give the same pose**: 34 of 180 revisits (plain) and 21 of 180 (Rigify) are more than 2 mm off, worst 47 mm (plain, head drag) and 306 mm (Rigify, head top); a foot target in reach reached via a detour out of reach ends 492 mm different (another leg solution); a Rigify chest drag that went out of reach comes back 123 mm different and then misses its target by 39 mm instead of 3.6 mm. Release does not repair any of it.
- **(3) switching a pin or lock mid-drag moves the body when the target is out of reach**: Rigify, feet pinned, mouse still, single toggles flip the body 300 to 390 mm (650 to 674 mm drift over 10 toggles); plain 45 to 66 mm on the first toggle. In reach it is acceptable (1.4 to 3.4 mm on the first toggle, 4 to 6 mm in total, settling). After any toggle the bent pose is the new rest: the body no longer straightens when the mouse comes back (196 to 257 mm).
- **(4) a fast flick freezes the window**: one 600 mm mouse jump costs 0.17 to 0.58 s, a 1.2 m flick 0.41 / 0.58 s, a 100 to 400 mm jump 0.1 to 1.2 s (sub-stepping; measured with nothing else running), against 10 to 46 ms for the old solver.

**What an animator would notice first:** on Rigify, the arms swinging round when the head or chest is pulled hard, and the leg that kicks out straight when the knee is pulled (both solvers, not new); on the plain biped, the shoulder jump at the edge of the arm's reach and the half-second hang on a quick flick. The trade-off item ("stays up to ~5 mm short") is true and harmless by itself (3.2 / 2.8 mm on a fresh drag, 4.3 / 6.1 mm worst in a slow sweep, the hand follows the mouse almost monotonically, backward steps at most 0.8 / 3.9 mm); the pop at the same place is the problem.

## 2. Findings, most severe first

Scripts: `review\scripts\rv51.py` (`run.sh <tag> <plain|rigify> rv51.py <out> <test> [opts]`), results `review\out\<wave>\rv51_<rig>_<tag>.json`, logs `review\logs\`. Summaries: `scripts\sumfeel.py`, `scripts\cmpfeel.py` (puppet / old / patch side by side). Proof patch: `review\code_noloose\` (copy of `code\`, one line marked `REVIEW PATCH`, `solver\solve_puppet.py:660`).

### F1. Pops remain during ordinary drags, and the reach-limit crossing pops — contradicts F3 ("plain at most 2.4x and 2.0 deg") — must fix

`feel` = 18 drag cases (hand, elbow, foot, knee, hips, chest, head, head top, shoulder, clavicle; 0, 1, 2 and 4 pins) x 4 paths (erratic: random walk 2 to 40 mm steps with 8 % sudden reversals and 3 % jumps of 100 to 400 mm, 355 moves; flick: 400 mm out and back in 4+4 moves; jumps: 24 jumps of 100 to 400 mm; slow: 0.2 mm steps out 50 mm, hold 30, back). Per run: largest non-dragged joint move / mouse step, largest joint turn, pops.

| | plain v5.1 | plain old | Rigify v5.1 | Rigify old |
|---|---|---|---|---|
| pops in 72 runs | 198 | 406 | 191 | 340 |
| runs with a pop (of 72) | 21 | 24 | 21 | 21 |
| erratic runs with a pop (of 18) / pops | 18 / 195 | 17 / 392 | 15 / 150 | 16 / 333 |
| flick runs / pops | 3 / 3 | 6 / 13 | 4 / 10 | 5 / 7 |
| jumps runs / pops | 0 / 0 | 1 / 1 | 1 / 1 | 0 / 0 |
| slow (0.2 mm) runs / pops | 0 / 0 | 0 / 0 | 1 / 30 (knee: toe swings 2.3 mm per 0.2 mm) | 0 / 0 |

Worst pops of `puppet` (all in reach unless said):

| case (path) | mouse step | non-dragged joint | turn | stage / participation |
|---|---|---|---|---|
| plain, elbow, feet pinned (erratic) | 5.7 mm | shoulder 113 mm | 29 deg | stage 1 after stages 2..4 the move before |
| plain, hips, feet pinned (erratic) | 7.0 mm | knee 114 mm | 16 deg | stage 4 at 0.04 |
| plain, head top, hips pinned (erratic) | 5 to 8 mm | 55 pops, neck 14 mm | 34 deg | |
| plain, hand straight out through the reach limit, 0.5 mm per move (`reach`, any pins) | 0.5 mm | shoulder 32 mm | 12.8 deg | c4 0.09 -> 0.72 in one move |
| Rigify, same reach crossing | 0.5 mm | forearm 28 to 43 mm | 11 deg | c4 0 -> 0.52 |
| Rigify, head top, hips pinned (erratic) | 3.3 mm | left forearm 381 mm | 150 deg | out of reach (83 mm), arms flip |
| Rigify, hips, left hand pinned (erratic) | 0.43 mm | head top 341 mm | 43 deg | out of reach (239 mm) |
| Rigify, knee, other foot pinned (erratic) | | shin 72x the mouse | 35 deg | |

The reach-limit pop is the one every animator will meet: pull a hand slowly outward and at the point where the arm straightens the shoulder and chest jump by 30 to 40 mm in one frame (picture `rv51_5`, right half; chart `rv51_2`). The slow line of the builder's table (2.5 mm steps, direction fwd 0.9 / up 0.3) happens to pass with 7 to 10 mm; my direction (fwd + 0.3 up + 0.4 out) does not.

Cause: `code\solver\solve_puppet.py:667-677`. The stages are blended as rotation vectors, `F = (1 - c) F + c X`, and `c` is a smoothstep of the shortfall of the blend before. A blend of two different solutions (the limb alone vs the limb with clavicle) misses more than either of them, so the shortfall of the blend jumps, the next stage's participation jumps (0.09 -> 0.72 for stage 4 in one 0.5 mm move) and the trunk arrives all at once. The polish step (`:678-684`) only runs when there are pins. The patch of F2 does not change it (31.7 mm / 12.8 deg plain, 28 mm / 11 deg Rigify with `code_noloose`). The flips on Rigify are the free arms' world springs having two minima when the chest turns far (elbow swivel 74 to 125 deg apart at the same mouse point, F2), which the solver picks by warm start (`:667`, `:671`). The old solver pops more often, so this is not a regression against the old solver, but it contradicts F3 as claimed.

### F2. Same mouse position, different pose, on any path that is not a simple line — contradicts F1 ("0.00-0.29 mm") outside the tested paths — must fix

(a) Revisits during one drag (`feel`, each erratic path comes back to the point of move 20 three times; jumps path to its first point 4 times; `long`, 2000 moves, 5 revisits):

| | revisits > 2 mm | worst | worst case |
|---|---|---|---|
| plain v5.1 | 34 of 180 | 47.5 mm | head dragged, feet pinned (erratic) |
| plain old | 53 of 180 | 391 mm | |
| plain v5.1 + review patch | 22 of 180 | 47.6 mm | |
| Rigify v5.1 | 21 of 180 | 306 mm | head top, hips pinned (erratic), arms swivelled 74 to 125 deg |
| Rigify old | 55 of 180 | 1644 mm | |
| Rigify v5.1 + review patch | 14 of 180 | 306 mm | (one case worse: hand, 4 pins 5.7 -> 253 mm) |

Long sessions (2000 moves, revisits every 400): no accumulating drift for hand, hips, foot drags (0.07 to 1.1 mm at every revisit, both rigs; plain foot 3.6 mm once); plain chest drag, nothing pinned: 6, 94, 17, 5, 17 mm at the five revisits (not growing, but 94 mm once).

(b) Same end target by different routes (`path`, before release; after release the same within 1 mm):

| case | worst route | plain | Rigify |
|---|---|---|---|
| foot, other foot pinned, target in reach | via out of reach | **492 mm** (other leg solution) | 0.1 |
| chest, feet pinned, in reach | via out of reach / random walk | 0.07 / 3.9 | **123 mm**, and it now misses by 39 mm instead of 3.6 |
| hand, feet pinned, in reach | via out of reach | 0.25 | 30 mm |
| hand, hips pinned, in reach | via the other side of the body | 0.28 | 14 mm |
| hand, hips pinned, edge of reach | via the other side | 0.16 | 50 mm |
| hips, feet pinned, in reach | via the other side | 4.3 | 0.9 |
| hand, hips pinned, far out of reach | via out of reach | 31 | 87 |
| hips, feet pinned, far | via out of reach | 0.02 | 133 |
| every case | straight 40 moves vs 400 moves vs one jump | 0.0 to 7 | 0.2 to 19 |

Cause 1, proven: `solve_puppet.py:660` `loose = stage < 4 and r_old.get(stage, 0.0) > 1.5 * self.ramp[1]` gives a stage only 2 iterations when that stage missed by more than 6 tolerances on the previous move. Coming back into reach, stage 1 is still "loose", cannot converge in 2 iterations, misses, and the trunk is pulled in although the arm alone reaches: plain hand, feet pinned, revisit 20 vs 199: stage 1 vs stage 4, miss 0.37 vs 2.72 mm, forearm 25 mm apart. `review\code_noloose` (`loose = False`) brings that revisit to 1.2 mm, the foot detour from 492 to 3.7 mm, Rigify hand/feet detour from 30 to 0.4 mm, jumps-path revisits from 7 to 11 mm to 0.3 to 0.4 mm (`out\w2\rv51_*_feel_nl_*.json`, `out\w3\rv51_*_path_nl.json`); it costs 15 to 90 % more time on big jumps and leaves cause 2. Cause 2: two minima (free arms on Rigify, the chest on Rigify, the elbow swivel), chosen by the warm start (`:667`, `:671`), the reference-pose design cannot remove that by itself. The builder's own split test (1..200 moves, "16.6 mm one case") already showed the tip of this.

### F3. Switching a pin or lock mid-drag: the toggle moves the body out of reach, and the bent pose becomes the rest — partly contradicts F4 — must fix before pins are switchable in the window

`rebase` (hand dragged 0.35 fwd + 0.35 up, toggle at the far point, mouse back to 1 mm from the press point):

| event at the far point | body back at the press point (plain / Rigify) |
|---|---|
| none | 1.0 / 0.9 mm (the 1 mm offset) |
| hips pin on | 257 / 196 mm |
| left hand pin on (a joint far from the action) | 257 / 196 mm |
| hips pin on and off again (same pins as at press) | 257 / 196 mm |
| neck lock on and off again | 257 / 196 mm |

So any toggle, even one that ends with the same pins, makes the bent pose the new rest: when the mouse comes back the arm folds but the spine stays bent and the head stays forward (picture `rv51_4`). This is consistent with "release and press again" (pin set mid-drag vs pin set before a new drag at the same pose: 0.0 to 2.7 mm plain, 0.1 to 0.5 mm Rigify), which is a defensible rule, but the animator should be told; a toggle that changes nothing should not rebase.

Ten toggles with the mouse still (`rebase` c):

| where the hand is | plain: first toggle / total after 10 | Rigify: per toggle / total |
|---|---|---|
| in reach | 1.4 / 3.7 mm (settles) | 2.1 / 6.2 mm (settles) |
| just beyond the limb reach | 2.8 / 3.8 mm | 3.4 / 4.7 mm |
| far out of reach, feet pinned | **45 to 66 mm** / 46 to 68 mm | **0.1, 354, 0.2, 309 ... / 650 to 674 mm** (the body flips every other toggle) |
| far out of reach, nothing pinned | 17 to 23 mm / same | 42 to 46 mm / same |
| far out of reach, hips pinned | 14 to 16 mm, then up to 1.7 mm per toggle, back and forth | 0.5 / 0.8 to 1.3 mm |

Cause: `code\puppet.py:1182-1186` (`_rebase`): the reference becomes the current pose and the warm starts are dropped (`self._warm = {}`); out of reach the equilibrium depends on the reference (springs pull to it), so a new reference is a new equilibrium, and on Rigify the cold start lands in the other arm/trunk solution. The pin itself holds (F4's 514 mm -> mouse step is confirmed for the pinned joint); the rest of the body is what moves.

### F4. Step time: a quick flick hangs the window for 0.1 to 1.2 s — contradicts F8 as a description of "the step time" — must fix

Solo run (`out\solo`, no other process of mine running), per mouse move (solve + converged write):

| case (feet pinned) | path | plain median / p95 / worst | Rigify median / p95 / worst |
|---|---|---|---|
| hand | slow 0.2 mm | 3.3 / 3.9 / 5.7 ms | 5.6 / 6.3 / 8.0 ms |
| hand | erratic | 6.2 / 21 / 317 ms | 10.6 / 29 / 216 ms |
| hand | flick (100 mm moves) | 3.6 / 37 / 63 ms | 8.0 / 72 / 110 ms |
| hand | jumps 100 to 400 mm | 111 / 223 / 231 ms | 102 / 230 / 264 ms |
| elbow | erratic / jumps | 10 / 59 / 228 ms; 116 / 170 / 272 ms | 23 / 85 / 372 ms; 147 / 284 / 293 ms |
| hips | slow 0.2 mm | 5.0 / 12.6 / 21 ms | 9.4 / 14.6 / 22 ms |
| hips | erratic (walk steps alone up to 171 ms) | 16 / 168 / **1361 ms** | 20 / 41 / 503 ms |
| hips | jumps | 169 / 1054 / 1197 ms | 148 / 437 / 513 ms |
| one 600 mm move: hand / hand, hips pinned / hips down | | 174 / 278 / 361 ms | 306 / 584 / 364 ms |
| one 1200 mm flick, hand | | 414 ms | 576 ms |
| the same 600 mm as 40 moves, per move | | 9 to 16 median, p95 20 to 32 ms | 19 to 29 median, p95 36 to 67 ms |

Feel runs under load, for the shape of the distribution: slow paths median 7 / 12 ms (plain / Rigify), erratic 12 / 25 ms median with p95 15 to 185 / 21 to 93 ms, flicks (100 mm moves) p95 up to 112 / 156 ms, jump paths median 134 / 159 ms, worst single move 1.2 s (plain, hips with feet pinned). The old solver takes 10 to 46 ms (p95, under the same load) for the same jumps. The builder's 7-10 / 13-22 ms are true for slow paths only.

Cause: `code\puppet.py:1300-1303`: a mouse jump longer than `SUB_STEP` (0.02 x height, 35 mm) is split into n sub-moves and each is a full staged solve (up to 4 stages x 40 iterations); a 600 mm jump is 18 solves. Suggest a time budget per mouse event (solve what fits in ~20 ms, continue on the next event or timer), or fewer, coarser sub-steps.

### F5. The "flat valley" is not confined to hips pinned + far out of reach — extends the builder's caveat

`valley` (approach an out-of-reach target, hold the mouse still 40 moves, creep sideways 0.2 mm x 100, hold 20):

| case | mouse still: largest change per move / drift over the hold | creep 0.2 mm: largest joint step (ratio) |
|---|---|---|
| plain, hips pinned, hand far | 0.0 / 0.0 | 1.2 mm (6x) |
| plain, feet pinned, hand overhead far | 0.0 / 0.0 | 3.2 mm (16x), the free other hand |
| plain, feet pinned, head far fwd | 0.0 / 0.0 | 3.3 mm (16x), the free hand |
| plain, feet pinned, hips 600 down | 1.2 / **4.3 mm** | 2.4 mm (12x), knees |
| Rigify, hips pinned, hand far | 1.5 / **11.6 mm** | 2.2 mm (12x) |
| Rigify, other foot pinned, foot far | **6.0** / 4.0 mm | |
| Rigify, feet pinned, hand overhead far | 0.5 / 1.2 mm | 4.6 mm (23x), free hand |
| Rigify, feet pinned, head far | 0.5 / 0.0 | 4.1 mm (13x) |
| chest, shoulders, hips+head, feet+hand pinned (both) | 0.0 to 1.3 / 0.0 to 0.4 mm | 0.04 to 1.2 mm |

Shake of 1 to 5 mm on a free hand while the mouse creeps is visible on a close-up but small; the Rigify 11.6 mm wander with a still mouse is visible. Bigger: out of reach, one jump vs 40 moves to the same target differ 37 to 39 mm on Rigify (`stress`), and the routes of F2 (b) differ 63 to 133 mm. Cause: `solve_puppet.py:546` stops a stage when a step "buys less than `DCOST_TOL + 1e-5 x cost`"; out of reach the cost is large, so the relative term stops early in a flat valley and the result depends on the start. Not patched (not tested).

### F6. The price: just beyond limb reach the hand stays short — confirmed, smooth enough; N6 plain is a real (designed) regression

`reach` (hand target along fwd + 0.3 up + 0.4 out from the shoulder, -60 to +100 mm around straight-arm reach; fresh 30-move drags, and one 0.5 mm-per-move sweep; chart `rv51_2_reach_price.png`):

| | plain | Rigify |
|---|---|---|
| fresh drag, worst miss | 3.2 mm at +5 mm | 2.8 mm at +5 mm (and 2.0 at +65 mm) |
| fresh drag, miss from +10 mm on | 0.1 to 0.5 mm | 0.05 to 0.6 mm |
| slow sweep, worst miss | 4.3 mm | 6.1 mm |
| slow sweep: hand moving backward while the mouse moves forward | 3 moves, 0.75 mm at most | 4 moves, 3.2 to 3.9 mm |
| same with hips, feet or hips+head pinned | identical (the clavicle closes the gap) | identical |

The hand follows the mouse almost monotonically, so an animator who wants a contact at the edge of reach overshoots the mouse by 5 to 10 mm and gets it; the miss alone would not stop them. The pop at the same spot (F1) will. N6 (feet pinned, chest back 120 down 80, plain): chest 5.4 mm short after release (v5: 1.8, old: 2.3), stage 4 (hips) participates only 0.05; across 72 to 288 mm targets 1.1 to 5.4 mm. Rigify N6: 2.3 to 3.3 mm (better than v5's 2.6 to 5.0 and the old solver's 7 to 27 mm). Cause: the ramp `ramp=(1, 4)` (`solve_puppet.py:606`, `:631`): a group joins only in proportion to the shortfall, so the last 1 to 3 tolerances are left.

### F7. Carry: correct for translations, but a free arm keeps its world orientation when the chest tilts, and the neck bends far — looks wrong

`carry` and picture `rv51_3_carry.png`:

| drag (60 moves) | result |
|---|---|
| hips 300 sideways, feet pinned | trunk, arms and head translate rigidly (0.0 deg tilt), legs slant; pins 0.13 / 0.28 mm |
| hips 300 sideways, left hand pinned | chest tilts 45 / 48 deg, head 69 / 60 deg against the chest (an S-bend through the neck), the free right arm stays level in the room (35 / 46 deg against the chest) |
| hips 300 sideways, feet + left hand pinned | same picture, chest 43 / 45 deg |
| hips 250 down, left hand pinned | right hand rides down 248 / 243 mm, as intended |
| chest 200 fwd or sideways, nothing pinned | everything above the chest translates 199 mm rigidly, hips follow 63 mm, feet lift 13 to 49 mm (plain) |
| head 200 fwd, nothing pinned | spine bends 26 / 28 deg, both feet lift 39 mm |

Nothing carried passed through a pin (slip at most 0.97 mm). Changing the dragged joint between drags (10 drags in a row, each pressed on the last release): first moves 0 to 4.6x the mouse step (4.6x = hips with feet pinned, the knees' leverage), no pops, release jumps under 0.03 mm. Rotation is not carried: with the feet pinned the arms do stay level (the trunk does not tilt, so it looks like a rigid slide, plausible as a weight shift); when a hand pin makes the chest tilt, the free arm stays horizontal in the room while the shoulder line tilts 45 deg, and the head counter-bends 60 to 69 deg on the neck. Cause: carry is a translation of the springs (`solve_puppet.py:441`, `:496-498`); the head and free arm have no rotation carry.

### F8. Rigify: dragging the knee swings a straight leg (both solvers, not new)

`knee`: knee up 300 fwd 200, other foot pinned: plain knee bends 69 deg and the foot hangs below it; Rigify knee stays at its rest 5.5 deg in all three cases, the foot ends 390 mm in front of the knee (a kick), with `puppet`, `puppet` without carry and the old solver alike (picture `rv51_5`). Not caused by v5.1; probably the Rigify knee hinge prior/limit in the map (`maps\rigify__biped_light.json`, `shin_L` hinge `bend_deg [0, 150]`) vs the plain ball knee. Not investigated further.

### F9. Write-back that cannot converge: stops cleanly, but silently

`stress` (noconv): a constraint added to a written control (Limit Rotation on the forearm / spine control, Copy Rotation on the upper arm, Limit Location on the torso, Damped Track on the shin). `write_step` stops after 2 rounds (plain) / 2 to 5 rounds (Rigify) because the rig stops moving, never reaches the cap of 6, does not oscillate (gaps per round e.g. 3.03, 3.36, 2.88, 2.88 mm; 274.1, 274.1), costs 5 to 27 ms median per move. But the rig then sits up to 274 mm from the solver's pose for the whole drag, and `release()` reports `overridden = []` in every case: nothing tells the UI that the rig did not follow. Suggest flagging a move whose last gap stays above, say, 5 mm.

### F10. Scenario regressions (S8 Rigify, N6 plain)

Recomputed from `results\s2_before_*` vs `s2_final_*` (the builder's own `scripts\cmp_s2.py before final md`): it flags 27 lines, not the 3 listed under `out\s2_table_final.md`. Besides S1 Rigify (+3.2 mm), S8 Rigify (121 -> 385 mm) and N6 plain (1.8 -> 5.4 mm), the lock cases on the plain biped: E2 chest back 100 down 60, every kind, miss 1.2 -> 4.6 mm (the price, as N6); E2 hips fwd 150 down 60, every kind, free parts 160 -> 192 mm (the arms now ride with the hips, intended by N10); E1 elbow down 200 in 100, free parts 0 -> 38.5 mm (not investigated). The old-solver columns differ by at most 0.27 mm. Rerun with matched start poses (`s8n6`, each S8 step started from a saved pose basis): from v5's start poses v5.1 misses 3b by 125.4 mm (v5: 121.5); from v5.1's own start poses v5 misses by 372 mm (v5.1: 385). So S8 is not a regression: the target of 3b depends on where 3a left the elbow. It does show a `puppet` failure on Rigify in both versions: with the elbow pinned, a target 263 mm away is missed by 385 mm (the hand ends farther away than it started; old solver 164 mm); and 2b (shoulders pinned, target in limb reach) misses by 66 mm on Rigify in both versions (old 2 mm). N6 plain is real, see F6.

### F11. Bookkeeping

- `code\FREEZE.txt` was not regenerated: its hashes are v5's, and exactly the three changed files (`drag_op.py`, `puppet.py`, `solver\solve_puppet.py`) fail `sha256sum -c`. The results under `out\final` were produced by the current files (their `puppet_sha` d74950351149b2bd matches).
- Every changed line carries `V51` except continuation lines of docstrings. Docstrings cite `FIX_REPORT_V5_1.md`, which does not exist.
- `PuppetStaged.__init__` reads `PUPPET_RAMP`, `PUPPET_SOLVE_TOL`, `PUPPET_POLISH_W` from the environment at import (default arguments), so a window session's behaviour depends on environment variables.

## 3. Confirmed

- Rig vs solver on Rigify (F2): at most 0.30 mm on every move of every run (72 feel runs, valley, path, long), 1 to 4 rounds per move; the old solver also gets it (per-move differences to v5 up to 256 mm are this fix; release identical within 0.003 mm).
- Old solver: with `PUPPET_V51=0`, `press_e+` through v5.1 gives exactly v5's joints after every move and at release, and the same mesh (0.0000 mm; 5 drags x 2 rigs, `oldeq`); with defaults on, release within 0.003 mm.
- Do no harm (`rvp.py harm`, `rv51.py touch`): touch writes nothing (0.000 mm during and after, 10 + 5 cases per rig, also through `step()` with scene positions); cancel 0.000 mm; the same drag repeated 0.000 mm (also a 120-move erratic drag x3); out-and-back to 20 mm from the start vs the direct 20 mm drag 0.01 to 0.16 mm.
- Keys (`rvp.py keyed`): keyed frames 0.000 mm for `all`, `noarm` and `rotonly` (v5's 108 / 42 mm rotation-only case fixed), frames after the last key 0.000; in-between frames change as Bezier handles do (v5 F6, unchanged).
- Slow drags: 0.2 mm creeping out 50 mm and back: no pop on plain, return 0.0 to 0.5 mm, hold still 0.0 to 0.04 mm; 2000-move sessions do not drift (0.07 to 1.1 mm, plain foot 3.6 mm once; the plain chest drag is F2).
- Mid-drag pin holds where the joint is (no 514 mm yank): at the switch the largest joint move is 1.8 to 2.7 mm on a 0.9 mm mouse step (in reach; out of reach see F3).
- Pins during erratic drags: slip at most 2.4 mm plain / 1.95 mm Rigify (the builder's "0.47 mm" holds for the slow paths).
- Unit API: `step()` with world positions, picks via `to_world` used by `touch`; not re-tested at other scales (the builder's `units` result was not rerun).
- Builder's pictures `v51_1..4`: consistent with my numbers (`v51_2` shows 7 / 10 mm at the reach limit for its direction; mine shows 32 / 28 mm for another).

## 4. Not tested

A real window, real mouse, undo; the modal operator itself (`drag_op.py` only read); IK mode; object scales 0.01 / 100 (F11/F13 claims not re-run); rigs other than the plain and Rigify light bipeds; spring values other than 1; the F5 cause (`DCOST_TOL` relative term) was not patched; the Rigify straight-knee cause; whether a time-budgeted solve would keep F2's gains; mesh self-intersection.

## 5. Pictures (`review\pictures\`, drawn from the evaluated rig mesh)

- `rv51_1_same_mouse_point.png` - F2: same mouse point in one drag, different pose (plain 25 mm, fixed by the review patch; Rigify head top 348 mm, not fixed).
- `rv51_2_reach_price.png` - F6/F1: miss vs distance beyond reach, slow sweep, both rigs.
- `rv51_3_carry.png`, `rv51_3b_carry_chest_head.png` - F7.
- `rv51_4_rebase.png` - F3: toggled pin, body does not come back.
- `rv51_5_knee_and_reach_pop.png` - F8 knee, F1 one-move pop at the reach limit.
- `rv51_poses_plain_a/b.png`, `rv51_poses_rigify_a/b.png` - 12 poses per rig. Beyond F7/F8, nothing looks broken (no twisted forearm, no sideways knee); the plain "elbow up" pose shrugs the shoulder up to the ear, "head forward" and "hand overhead" lean the whole body from the ankles like a plank.

## 6. Must fix before an animator's window

1. Pops at stage blends, especially at the reach limit (F1): blend in a space where the blend of two poses that reach also reaches (e.g. blend targets/participation inside one solve, or polish the blend without pins too), and keep `c` continuous across moves.
2. Same mouse position, same pose (F2): drop or guard the 2-iteration `loose` stages (`solve_puppet.py:660`); choose between two minima by the reference, not by the warm start.
3. Pin/lock toggles (F3): a toggle that leaves the pin set unchanged must not rebase; out of reach, a toggle must not move unpinned joints (keep warm starts across `_rebase`, or rebase only the springs of the toggled joint).
4. Step time on fast mouse moves (F4): a time budget per event instead of up to 18 full solves.
5. Rigify: the free arms flipping when the chest turns far (F1/F2, 150 deg in one move).

Nice to fix: free arm/head rotation carry when the chest tilts (F7); report non-converging write-back (F9); Rigify knee (F8); the flat-valley stop rule (F5); regenerate `FREEZE.txt` and write the missing fix report (F11); a note in the UI that the hand stops 3 to 6 mm short just past the straight arm (F6).
