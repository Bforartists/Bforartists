# Independent review of puppet kit v5.2 (against v5.1)

Everything here was run headless (`bforartists.exe -b --factory-startup -t 1`, a fresh user-resources and temp folder per run, deleted after it) on copies of the two test rigs in `review\rigs\` (same files as the v5.1 review). Own harness `review\scripts\rv52r.py`, runner `review\scripts\rr.sh`. Every number is measured on the evaluated rig (`joint_world()` after the call) **after every call a window would make**: `step()` per mouse event, and for v5.2 `settle()` from a simulated 30 ms timer (mouse events 16.7 ms apart; a tick that falls while `pending` calls `settle()`; pauses in the hand path give the timer room). v5.1 gets `step()` per event and nothing during pauses. Timing numbers are from runs with no other process of mine (`out\solo\`); pose numbers agree between the solo and the loaded runs (`out\tasks2\`). Units mm / deg / ms. "Pop" = the builder's rule: a non-dragged joint moves more than max(5 x mouse step, 3 mm) on a mouse step up to 50 mm, or a joint turns more than 4 deg on a step up to 10 mm (for a v5.2 timer frame the dragged joint's own move stands in for the mouse step). "In reach" = the dragged joint is within 10 mm of the mouse in that frame; "lagging" = v5.2 has not yet solved the newest mouse point.

## 1. Verdict

**Rigify: v5.2.** On 16 realistic posing tasks it pops less (127 vs 150 pops, 18 vs 29 pops over 30 mm), the head-down, chest and mid-drag-pin tasks end in better poses, and no single call takes longer than 59 ms (v5.1: 154 ms). Its faults are inherited or out of reach (the straight Rigify knee, the route-dependent head-top pose far out of reach).

**Plain biped: a mix, not a clean upgrade.** The new solver itself is better: run exactly, through `move()`, it pops less than v5.1 (in-reach pops over 10 mm: 68 to 29; finding 3). What the window shows through the budgeted `step()` is more mixed. v5.2 wins 7 of 16 tasks (arm overhead, hand forward with head pinned, step and shift weight, crouch, neck-locked hips, chest, and the carry case), v5.1 wins 4 (hand placed around a pinned elbow, head looks down, pins switched mid-drag, knee lift), 5 are even. It removes v5.1's hangs (worst call 330 ms to 36 ms) and most large in-reach pops (pops above 10 mm in reach 68 to 41). But it adds one new fault an animator will feel at once: **the anytime `step()` can stall**. The shown pose stops following the mouse for up to 1.4 s and falls up to 250 mm behind, then catches up in a few big steps (pinned-elbow hand placement, head drag with hips pinned; finding 1).

**Keep from v5.2:** the one-problem continuation (fewer and smaller pops), no rebase on toggles, the anytime `step()`/`settle()`/`release()` API (once the stall is fixed), carrying head and arms in the chest's frame, the rescue, and the `unfollowed` report.
**Fix before a hands-on try:** the stall (finding 1); rotation pins switched mid-drag snap to the press orientation (finding 2, a 6-line patch makes it 0.3 mm); the window must call `step()` + timer `settle()`, not today's `move_world()` + `write_step()` (finding 3).
**Tune:** the trunk taking part in drags that should be local, i.e. hand around a pinned elbow and knee drags (findings 4 and 5).

**Good enough for a hands-on try?** Yes on Rigify now. On the plain biped, yes once the stall is fixed or at least limited (the review patch `code_advance` shortens it from 1.4 s to 0.9 s and the lag from 252 to 111 mm; that is not enough on its own), and with the faults below stated plainly.

**What the animator notices first:** on the plain biped, placing a hand with the elbow pinned or pulling the head down with the hips pinned: the body stops following, then catches up in jumps (finding 1). On both rigs, the arm that lifts with a tilted chest (finding 7; I think that is the right default). Then the Rigify knee that will not bend (old, unchanged).

## 2. Scorecard (16 tasks x 2 mouse routes each, both rigs)

Task scripts: `rv52r.py tasks`; hand-like paths (`hand_events`): min-jerk motion at 8 to 15 mm per event at peak, 1 to 2 mm wobble plus tremor, an overshoot of 5 to 12 % that is corrected after a 120 ms pause, a 60 to 150 mm jump in 35 % (route A) or 50 % (route B) of the drags, 300 ms hold before release. Route B bends the path sideways by 15 to 30 % of its length. Pins are placed between drags, and in T13 mid-drag. Full tables: `out\solo\summary.txt` (solo), `out\tasks2\summary.txt` (loaded, also the review patch `pinlimb`), per-frame arrays `raw_*.npz`, pop statistics `scripts\popstats.py`.

Columns per version (v5.1 / v5.2): pops (of them in reach), worst pop mm, miss at release mm (worst drag), free parts moved mm, route A vs B release pose mm, worst call ms. Values are from the solo runs.

| task | plain v5.1 / v5.2 | plain: prefer | Rigify v5.1 / v5.2 | Rigify: prefer |
|---|---|---|---|---|
| T01 hips pinned: arm overhead, forward, down | pops 7 (7) / 2 (2), worst 50 / 17, miss 2.5 / 1.0, worst call 34 / 30 | **v5.2**: fewer, smaller pops | pops 14 / 3 (all out of reach: the overhead target is past Rigify's reach), worst call 36 / 28 | **v5.2** |
| T02 hips + head pinned: hand forward, back arches | 24 (23) / 13 (11), worst 95 / 54 mm (36 deg), call 192 / 32 | **v5.2**: both pop, v5.2 half as much | 14 (8) / 12 (4), worst 93 / 33 | **v5.2** |
| T03 hands + feet pinned: shift hips | 3 (2) / 6 (5), worst 16 / 36, call 104 / 35, route 8.2 / 0.4 | even: v5.1 pops less, v5.2 no hang and the same pose by any route | 4 / 4, pin slip 22 / 21 mm on both | even |
| T04 ball of foot pinned: lift hips | 0 / 1, target out of reach on both (miss 93) | even | 0 / 1 | even |
| T05 step forward, then shift weight | 1 / 1, worst 60 / 16, miss 1.2 / 4.1 | **v5.2** (slightly: 4 mm short) | 1 / 0, worst 44 / 0 | **v5.2** |
| T06 feet pinned: reach across to the other knee | 6 (6) / 9 (5), worst 51 / 38, miss 3.3 / 8.9 | even: v5.2 crouches with bent knees (looks better), v5.1 places the hand 5 mm closer | 24 (24) / 10 (10), worst 113 / 49, miss 3.2 / 9.9 | **v5.2** |
| T07 crouch, then hand to the floor | 6 / 4, worst 57 / 74, miss 3.3 / 9.5, call 330 / 34 | **v5.2** (no 330 ms hang) | 15 / 13; both stand on stilts (Rigify knee), miss 96 / 170 | even (both bad) |
| T08 shoulder pinned: sweep the arm | 5 / 4, worst 20 / 27 | even | 1 / 1 | even |
| T09 elbow pinned: place the hand | 40 (40) / 81 (64), worst 60 / 40; v5.2 stalls 1.4 s and lags 252 mm; chest 0 / 47 mm, head 0 / 96 mm | **v5.1** | 44 / 34; targets out of Rigify's reach on both (miss 252 / 256) | even |
| T10 neck locked: sweep the hips | 0 / 0, call p95 133 / 24 | **v5.2** (no hangs) | 2 / 2 | even |
| T11 feet pinned: chest back, side, forward | 8 / 1, call 279 / 29 | **v5.2** | 1 / 1, route A vs B 87 / 0.3 | **v5.2** |
| T12 feet + hips pinned: head looks down | 13 (13) / 54 (14 + 40 lagging); v5.2 stalls 1.2 s and lags 117 mm | **v5.1** | 7 / 6, worst 72 / 25, miss 90 / 27 | **v5.2** |
| T13 pins switched mid-drag | 4 / 13, worst 22 / 62 | **v5.1** | 1 / 14 (12 lagging, all under 15 mm); v5.2 ends upright, v5.1 hunched | **v5.2** (slightly) |
| T14 knee up, then foot onto a step | 0 / 4, miss 1.3 / 9.7, hips 130 / 185 mm, body leans back more | **v5.1** | 14 / 6, worst 31 / 77, miss 2.3 / 9.9 | even |
| T15 feet pinned: place the elbow | 1 / 1, worst 20 / 37, miss 2.6 / 4.7 | even | 2 / 1, worst 55 / 70 | even |
| T16 left hand pinned: hips sideways | 0 / 1; free arm level in the room with an S-shaped neck (v5.1) / arm 529 mm up, rigid with the chest (v5.2) | **v5.2** (a matter of taste, see finding 7) | 6 / 19 (mostly lagging, under 5 mm) | **v5.2** (same) |
| **all 16 tasks** | pops 118 / 195; in reach 116 / 118; over 10 mm in reach 68 / 41; over 30 mm 14 / 23 (7 in reach + 15 lagging + 1); worst call 330 / 36 ms (plus up to 91 ms with a timer settle in the same event) | v5.2: 7, v5.1: 4, even: 5 | pops 150 / 127; in reach 91 / 56; over 30 mm 29 / 18; worst call 154 / 59 ms | v5.2: 9, v5.1: 0, even: 7 |

End poses side by side (route A): `pictures\rv52_tasks_plain_a/b/c.png`, `pictures\rv52_tasks_rigify_a/b/c.png`, 12 tasks per rig. What I see:
- **Looks better in v5.2:** plain T06, a real crouch with bent knees (v5.1 folds at the waist on straight legs); Rigify T12, the head goes down with the upper back rounding (v5.1 stops 90 mm short with only the neck bent); Rigify T13, the hand reaches out from an upright body (v5.1 is hunched).
- **Looks worse in v5.2:** plain T14 knee lift, the whole body leans back further; plain T09, the chest leans back and the head moves about 100 mm while only the hand was placed.
- **Wrong on both:** Rigify T07 crouch, stilt legs that never bend (the inherited knee fault); Rigify T09, a hand that cannot reach its targets.
- **The carry case (T16):** v5.2 shows the free arm raised about 45 deg, v5.1 shows an S-bend in the neck.

No twisted forearms and no sideways knees at this resolution. The "plank lean" from the ankles is gone in these tasks, because the feet are pinned in most of them.

## 3. Findings, most severe first

### F1. The anytime `step()` stalls: the pose stops following the mouse for up to 1.4 s, then catches up in jumps (new in v5.2, must fix)

Script: `rv52r.py tasks` (solo, `out\solo\raw_plain_v52_all.npz`), trace `scripts\x_stall.py` (`logs\stall_p.log`), chart `pictures\rv52_stall_lag.png`.

**Numbers (solo, no other process running):**
- Plain, 82 drags: in 17 of them the shown pose stays more than 200 ms behind the newest mouse point; in 4, more than 500 ms.
  - T09 (hand placed around a pinned elbow, feet pinned): 1.45 s, with the hand up to 252 mm from the mouse.
  - T12 (head top down, feet and hips pinned): 1.2 s and 117 mm.
  - While it lasts, every call uses its full 25 to 30 ms budget, the dragged joint moves 0.0 to 0.3 mm per call and the rest of the body creeps 3 to 5 mm per call. Then the pose catches up in 30 to 90 mm steps; these count as 31 "lagging" pops over 10 mm.
  - In the loaded run one such drag was still 65 mm behind at mouse-up, so `release()` jumped 65 mm (`out\tasks2`, T12 route B).
- Rigify: 11 stretches over 200 ms, none over 500 ms (mostly T07, which is out of reach).
- v5.1 never lags; instead it hangs: single calls of 150 to 330 ms.

**Claim:** contradicts "worst `step()` 33 / 53 ms" as a description of what the user sees. Each call is short, but the pose does not arrive.

**Cause (traced):**
- `puppet.py:1359` (`if ok: prev = nxt`): a sub-step on the way that the deadline cuts is re-solved from scratch on the next call. It never counts as passed, and `CUM_ITERS` only applies at the goal.
- In the regime where the limb alone almost reaches (s0 of 0.8 to 1.2 tolerances, trunk share a = 0.05 to 0.15), the trunk problem F has a very high stiffness, about m0/a. It needs 12 to 16 Levenberg-Marquardt iterations per sub-step. The trace shows per call `its [[15, 1]]` or `[[2, 14]]` with `complete False`, while `goal_dist` grows from 3 to 281 mm.
- Why s0 sits there: in T09 the pinned elbow is stretched 0.4 to 0.6 mm by the hand (`x_dbg.py`, `DBGS4`).

**Proving patch (partial):** `review\code_advance\` (one line, `if ok or not at_goal: prev = nxt`, marked `REVIEW PATCH`).
- Worst stall 1.45 s to 0.93 s, worst lag 252 to 111 mm.
- Lagging pops 75 to 15, but in-reach pops 118 to 142.
- Not a full fix. A real fix has to make the low-a trunk problem cheap or well conditioned (for example warm-start F from X0 plus the previous F, cap X0's iterations, or give the trunk a floor stiffness that does not scale with 1/a). It must be judged in a window.

**Also:**
- `pending` is True after nearly every `step()`: step solves loosely and leaves the tight solve to `settle()`. So the timer runs `settle()` (median 30 ms plain, 50 ms Rigify) on every tick while the mouse moves.
- CPU per mouse event, including the timer settles: plain median 6.6 to 13.8 ms, p95 22 to 55 ms; Rigify median 14 to 19 ms, p95 36 to 68 ms.
- 22 to 25 % of events need more than 33 ms (v5.1: 3 to 7 %). So expect a lower but steady frame rate in place of v5.1's rare long hangs.

### F2. Rotation pins switched on mid-drag snap to the press orientation: 31 mm in reach, 179 mm out of reach (new in v5.2, must fix, cheap)

Script: `rv52r.py toggles` (5 kinds x 6 joints, toggled with the mouse still, `out\w2\r_*_tog.json`).

**Numbers:**
- PIN rot switched on mid-drag moves the non-dragged joints in the toggle frame by up to:
  - Plain: 31.1 mm / 11 deg in reach (right clavicle), 12.7 mm (Spine1); out of reach 178.6 mm / 49.5 deg (clavicle), 65 mm (Spine1), 48 mm (left forearm), 32 mm (hips).
  - Rigify: 32.7 / 15.5 mm in reach, 147 / 85 / 50 mm out of reach.
- PIN both on the hips: plain 15.6 mm (the builder's toggles used only `loc`).
- All other kinds (PIN loc, LOCK stop, LOCK rot, `lock_joint`) stay at 0.0 to 1.4 mm plain and 0.3 to 1.1 mm Rigify, except the Rigify hips `loc` pin (below). v5.1: 1.9 to 2.7 mm in reach and 3 to 34 mm out of reach for every kind, since every toggle rebased.

**Cause:** `solver\solve_puppet.py:352` holds a `pin_rot` joint at `ref.W[j]`, the press orientation. In v5.1 `_rebase` made the reference the current pose; v5.2 no longer rebases, and `set_pin` captures only the position (`P0`), not the orientation.

**Proving patch:** `review\code_rotpin\`: `set_pin` also stores `W0`, `_rebuild` passes `pin_rot_w`, and the solver uses it (`puppet.py` 4 lines, `solve_puppet.py` 3 lines, marked `REVIEW PATCH`). Result:
- PIN rot jumps: 178.6 to 0.3 mm (plain) and 147 to 0.7 mm (Rigify).
- Plain hips `both` pin: 15.6 to 0.0 mm.

**The builder's 18.5 mm (Rigify hips pin):** reproduced, 18.9 mm in one frame, mostly `shin_R` (the legs swing). With the mouse still and nothing pinned it is 8.2 mm (`uarm_R`). It occurs only with `kind=loc`; with `both` it is 0.5 mm (0.2 mm with the patch), and on plain `loc` gives 0.0 mm. Cause not found. The builder's explanation (the hip's own spring leaves the equilibrium) fits a loc pin that leaves the pelvis free to turn. Pinning the hips as `both` by default would hide it.

**Mouse back to the press point after a toggle:** v5.2 brings the body back as far as the new pin or lock allows: 2 mm (rot pins) to 81 mm (a loc pin on the clavicle) in reach. v5.1 does not: 127 mm plain and 68 mm Rigify for every kind, because the bent pose became the rest. Confirmed as claimed.

### F3. The window as it is today calls the unbudgeted path (must change in the window)

`code\drag_op.py:113-116` calls `move_world()` + `write_step()`. In v5.2 that path does every sub-step and the tight solve with no time limit.

**Measured:** same 16 tasks, solo (`out\solomove\`):

| | plain: median / p95 / p99 / worst ms, calls over 100 ms | Rigify: same |
|---|---|---|
| v5.1 `step()` | 6.6 / 22 / 71 / 330, 45 of 6659 | 13.9 / 36 / 57 / 154, 4 of 6899 |
| v5.2 `move_world()` + `write_step()` (drag_op today) | 21.2 / 108 / 172 / 348, **379 of 6658** | 20.4 / 73 / 103 / 167, 81 of 6907 |
| v5.2 `step()` | 9.0 / 30 / 32 / 91, 0 | 12.8 / 27 / 41 / 59, 0 |

So with today's `drag_op.py`, v5.2 is 3 to 5 times slower per move than v5.1 and stutters on 6 % of plain moves.

Without switching `drag_op.py` to `step()` plus a 30 ms timer calling `settle()`, the window gets neither the budget nor the time fix. The builder says so in section 7 of the report; it is easy to miss.

**The exact path is also the cleanest one.** Through `move()`, v5.2's in-reach pops over 10 mm fall from 68 (v5.1) to 29 on plain, and over 30 mm from 14 to 5, with no lag. So the new solver itself is a clear improvement on both rigs. The plain-biped regressions in the scorecard come from the budget layer (F1).

### F4. Placing a hand around a pinned elbow moves the chest and head (plain); the attach spring is not the cause (tune)

Script: `rv52r.py limbmid` (`out\w2\r_*_lm.json`, also run with `PUPPET_ATT_W=0` and `PUPPET_M_LO=3,300,3000,3000`), task T09, trace `x_dbg.py dbg_s4`.

**Numbers:**
- Elbow drags themselves (feet pinned) are not worse.
  - v5.2 free parts: 1 / 6 / 17 / 28 / 30 mm for elbow up 50, forward 80, up 150, forward 150 + up 100, down 200 + in 100.
  - v5.1: 0 / 0 / 18 / 28 / 39 mm, with 3 pops up to 35 mm on the last.
  - v5.2 places the elbow more exactly (0.1 to 0.9 vs 0.3 to 2.5 mm) and turns the clavicle less, but moves the hips 1 to 12 mm where v5.1 moved 0.
  - Elbow placement does not feel mushy in these numbers.
- The builder's "elbow drags move free parts 37 to 72 mm" are the S4 lines, where the elbow is **pinned** and the **hand** is placed around it. Same in my T09: v5.1 moves nothing else (0 mm); v5.2 moves the chest 42 to 47 mm and the head 70 to 96 mm.
- With the attach spring off (`att_w=0`) the numbers are unchanged (free parts 1.3 to 34 mm), so the "weak spring on the shoulder" is not responsible.

**Cause (partly found):**
- The limb-only solution X0 already counts 0.7 to 1.1 tolerances of shortfall (from the stretched elbow pin), so the trunk gets a share of 0.03 to 0.15, and all three trunk groups get it at once (spine and hips included).
- A patch that keeps pins on the dragged limb out of s0 (`review\code_pinlimb\`) did **not** remove it: T09 free parts are still 96 mm. With the elbow pinned and the hand raised, X0's own shortfall reaches 5.9 tolerances.
- The new swivel term (`swivel_w`, on ball-joint limbs whose end is pinned or dragged) is the next suspect. Not tested.

### F5. Knee drags: the knee stops 4 to 13 mm short and the upper body sways 90 to 140 mm (plain, confirmed and larger than reported)

Script: `rv52r.py limbmid`, task T14, `out\worst` (the builder's `feel` cases).

**Numbers:**
- Knee up 80 + forward 80, up 150 + forward 150, forward 250, up 300 + forward 200, with the other foot pinned:
  - Miss: v5.2 13.4 / 10.7 / 4.4 / 9.7 mm, v5.1 1.0 / 1.2 / 0.8 / 1.3 mm.
  - Hips move 118 / 146 / 71 / 185 mm (v5.1 42 / 78 / 84 / 130).
  - Chest moves 89 / 111 / 62 / 142 mm (v5.1 27 / 31 / 34 / 45).
- In the pictures (T14) the body leans back further.
- On erratic paths: plain 7 pops, worst 45 mm with the knee 23 mm short; Rigify 12 pops, worst 84 mm.

**Cause:** a knee is at a fixed distance from the hip, so the limb alone never reaches (s0 of 3 to 52 tolerances, a = 1). With a = 1 the trunk has the finite stiffness `m_lo` = (3, 30, 300) plus the root weight mu x 300. The hips, which actually carry the knee, are the stiffest, so the spine bends instead and the knee stays short. A stiffer setting (`M_LO=3,300,3000,3000`) makes the miss 47 to 50 mm. Untuned; an option is to let the hip group and the root be the soft ones when a leg joint is dragged.

### F6. Remaining pops and route dependence: two of the builder's "far out of reach" worst cases happen in reach

Scripts: the builder's `rv51.py feel` and `cross` re-run through my runner (`out\worst\`), my tasks (`scripts\popstats.py`).

| builder's case | reproduced (v5.2) | where | likely in real use |
|---|---|---|---|
| plain hand, 4 pins, 163 mm / 79 deg | 162.6 mm / 79.4 deg (forearm swings, hand turns), erratic path move 183 | **in reach**: hand 1.9 mm from the mouse before, 0.8 mm after, trunk share 0.045. Contradicts "far out of reach" | yes: a hand worked near the edge of its reach with the hips, feet and other hand pinned |
| Rigify hips, left hand pinned, 342 mm | 342 mm / 31 deg | out of reach: 244 mm short | rare: needs the hips pulled 250 mm past what the pinned arm allows |
| Rigify head top, hips pinned, route dependence about 300 mm | revisit 312 mm (v5.1: 306) | out of reach: up to 175 mm short | occasional: a strong forward lean with the hips pinned |
| knee drags 45 to 84 mm | plain 45 mm (knee 23 mm short), Rigify 84 mm (18 mm short) | the knee is always short (F5) | yes: every knee drag |
| plain forward-and-up reach crossing at 2.5 / 6 mm steps, 73 to 88 mm | 73 / 85 to 88 mm, turn 16 to 20 deg; at 0.5 mm steps 21 mm (v5.1: 64 mm) | **in reach** (hand within 1.05 mm) | yes: crossing the straight-arm limit at normal mouse speed |

Over the 16 tasks (solo):
- Plain: v5.1 116 pops in reach, 2 out. v5.2 118 in reach, 2 out, 75 lagging (F1).
- Rigify: v5.1 91 in reach, 59 out. v5.2 56 in reach, 35 out, 36 lagging.

So on the plain biped v5.2 does not reduce the in-reach pop count in real use; it makes them smaller (over 10 mm: 68 to 41). On Rigify it reduces both.

Revisits and routes in the tasks (release pose of route A vs route B):
- Plain: 0.0 to 5.7 mm in v5.2 (v5.1 up to 8.2 mm) except T13 (92 / 95 mm on both, a pin placed at a route-dependent moment, as designed).
- Rigify: 0.0 to 66 mm except T07 (188 mm) and T12 (257 mm): out-of-reach head and crouch targets, as v5.1 (168 / 92 mm).

### F7. Carry with rotation: v5.2's rigid carry is what Blender users expect; the half-metre arm is a consequence, not a bug

Script: `rv52r.py carry3` with v5.1, v5.2 and the review patch `review\code_carrymix\` (environment `REVIEW_ARM_ROT=0`: the shoulder rides with the chest, the arm keeps its direction in the room). Picture: `pictures\rv52_carry_three_ways.png`. Results: `out\carry\`.

Hips 300 mm sideways with the left hand pinned:

| | chest tilt | free right arm vs chest | head vs chest | right hand height |
|---|---|---|---|---|
| plain v5.1 | 45 deg | 35 deg | 69 deg (S-shaped neck) | -1 mm |
| plain v5.2 | 57 deg | 0 deg | 0 deg | +529 mm |
| plain patch | 58 deg | 43 deg | 0 deg | +106 mm |
| Rigify v5.1 | 48 deg | 46 deg | 60 deg | +76 mm |
| Rigify v5.2 | 47 deg | 0 deg | 0 deg | +559 mm |
| Rigify patch | 47 deg | 36 deg | 0 deg | +204 mm |

**What an animator would expect:** v5.1's neck is clearly wrong. Between v5.2 and the patch:
- v5.2 does what FK does when you rotate a parent in Blender: the posed arm keeps its gesture relative to the body. A T-pose arm therefore points up when the chest tilts 57 deg.
- The patch looks more "relaxed" but throws away the pose the animator gave the arm.

I would keep v5.2 as the default and offer "free arms keep their direction" as an option.

**Carry against pins** (hips 300 mm right with the right hand, on the carried side, pinned): slip 0.02 mm (plain) and 0.27 mm (Rigify). But on Rigify v5.2 the chest now tilts 19 deg (v5.1: 0), so the free left hand drops 245 mm.

**Chest dragged with nothing pinned:**
- Hips follow 134 mm (v5.2) vs 63 mm (v5.1) on plain, 192 vs 198 mm on Rigify.
- The feet leave the floor by 20 to 30 mm on both versions (the whole body floats when nothing is pinned).

### F8. Anytime step and settle: correct apart from F1

Script: `rv52r.py settle` (`out\w2\r_*_set.json`), loaded run.

- **One jump of 150 to 600 mm, then the timer.**
  - The dragged joint approaches the mouse monotonically: no frame increases its distance by more than 0.5 mm.
  - Pops while settling: 0 or 1 per case, at most 3 mm in reach; 16.8 mm (plain) and 9.1 mm (Rigify) far out of reach.
  - First call 15 to 34 ms (plain), 36 to 54 ms (Rigify).
- **Settled vs released, and vs 40 small moves.**
  - The settled pose equals the released pose: 0.000 mm plain, at most 0.19 mm Rigify.
  - The settled pose vs 40 small moves to the same point: in reach 0.01 to 0.11 mm (plain) and 0.02 to 0.08 mm (Rigify).
  - Out of reach: plain 10.4 mm (hand, 600 mm far), 13.0 mm (chest with feet pinned, 20 mm short) and 1.8 mm (head); Rigify 6.9 / 1.5 / 0.2 mm. So the builder's "up to 23 mm, far out of reach" also holds in kind, but **in reach it is 0.1 mm**.
- **Target changed in the middle of settling** (300 mm, then 200 mm sideways):
  - The jump at the new target is the dragged joint's own move (ratio 0.94 to 1.15), with no extra pop.
  - Final pose vs a direct drag: plain 0.01 to 0.19 mm; Rigify 4.6 mm (hand) and 25.6 mm (hips, out of reach; v5.1 26.9 mm).
- **300-move erratic path with 3 % jumps of 60 to 150 mm.**
  - Lag median equals v5.1's (1.0 / 1.1 mm hand, 3 mm hips); no build-up (p95 of the last 100 moves ≈ the first 100).
  - Worst lag 75 to 114 mm right after a jump. v5.1 shows no lag but its worst single call was 96 to 528 ms on the same paths.
- **Do no harm through `step()`** (`rv52r.py harm52`):
  - Touch writes nothing: 0.000 mm during and after, 0 keys, 5 cases per rig.
  - Cancel while `pending`: 0.000 mm.
  - Keyed frames 1 / 11 / 21 / 31 untouched (0.000 mm), also when released while pending.
  - **Repeat is no longer exact:** the same hand path with a jump, three times, differs by up to 0.18 mm (plain) and 0.12 mm (Rigify). v5.1: 0.000. The budget cuts depend on wall-clock time; harmless at this size.

### F9. Small: reaching to a target near the arm's length needs no overshoot

Script: `rv52r.py overshoot` (hips pinned, fresh drag to a target at 95 / 100 / 105 / 115 % of the shoulder-to-hand length, mouse overshoot 0 to 240 mm). The mouse needs **no** overshoot in either version:
- v5.2 puts the hand 0.1 to 0.9 mm from the target with the mouse on the target.
- v5.1: 0.1 to 2.1 mm (worst exactly at 100 %).
- The "1 to 3 % short of far targets" only applies far beyond what the pinned body can reach; an animator will not notice it.

### F10. Bookkeeping: the 6 "nondeterministic" old-solver lines are a comparison bug; the true regression count is 47, not 52

**Old solver unchanged, confirmed exactly:**
- The 6 differing lines per rig come from `scripts\cmp_s2.py:15`, which keys the E lines by (label, kind, solver). E4 and E4b share labels and kinds, so E4's lines were compared with E4b's.
- Matched by case as well (`review\scripts\cmp_s2_fixed.py`, output `out\cmp_s2_fixed_v52i.txt`), all 372 old-solver lines are identical to 0.0000 mm (miss, free parts, pins).
- My own four runs of the old-solver E suite (two default, two with single-thread BLAS; `out\nd\`) are identical in all 140 lines.
- There is no nondeterminism in the old solver path.

**The same bug inflated the regression list:** with correct matching, 47 of 372 puppet lines are worse than v5.1 (not 52). The builder's largest one, "Rigify E hips down 150 PIN_both 2.9 to 26.5 mm", was E4 compared with E4b and is not a regression.

**FREEZE and marks:**
- `code\FREEZE.txt`: all 25 hashes check (`sha256sum -c`).
- Every changed code line vs `v5_1\code` carries `V52` (0 unmarked code lines; 30 docstring or comment continuation lines and 18 blank lines unmarked, as in v5.1).

### F11. Not new, both versions: Rigify pin capture after some drags

Rigify T06, second drag (left hand to the knee, feet pinned): the pinned foot sits a constant 15 mm (v5.1) or 49 mm (v5.2) from where the solver holds its pin, from the first frame to the release. The foot does not move on screen, so the solver is solving against a foot that is not where the rig shows it. Probably the clamped `read_pose()` at press disagrees with the rig after a straight-knee drag. Not investigated.

## 4. Confirmed

- One-problem continuation: no blend jumps. The reach-limit crossing at 0.5 mm per move dropped from 64 to 21 mm (plain). Rigify pops fell on every class.
- Fewer and smaller pops on erratic paths and in real tasks:
  - Rigify: 150 to 127 pops, over 30 mm 29 to 18.
  - Plain: over 10 mm in reach 68 to 41.
  - The builder's 195 to 71 / 150 to 57 on his erratic paths is not contradicted; my tasks show a smaller gain on plain, because of F1 and F4.
- No hangs on single calls: worst `step()` 36 ms (plain) and 59 ms (Rigify) solo, vs 330 / 154 ms.
- Toggles: on and off returns, and no rebase (body back as far as the pin allows). True for PIN loc, LOCK stop, LOCK rot and `lock_joint` (0.0 to 1.4 mm jump at the switch). Not for PIN rot or both (F2).
- Still mouse: 0.00 mm per call on plain.
- `settle()` ends at the `release()` pose (0.000 / ≤ 0.19 mm). Settled vs 40 small moves: 0.1 mm in reach.
- Carry: the head and free arms ride on the chest (0.0 deg against the chest); no slip at pins on the carried side.
- Do no harm through `step()`: touch, cancel and keyed frames are exact. Repeat is within 0.18 mm, not exact.
- Old solver unchanged (0.0000 mm, 372 lines); FREEZE and V52 marks fine.

## 5. Not tested

- A real window, a real mouse, viewport drawing time, undo, the modal operator, and how Blender coalesces mouse events while a call runs.
- IK mode; object scales other than 1; rigs other than these two bipeds.
- The swivel term as the remaining cause in F4.
- A full fix for F1 (only the one-line partial patch).
- The cause of the Rigify hips `loc` pin jump (F2) and of the Rigify pin capture offset (F11).
- `PUPPET_GUARD=1`; mesh self-intersection.
- Whether the plain T14 lean-back is the knee fault alone.
- Spring values other than 1.

## 6. Pictures (`review\pictures\`, drawn from the evaluated rig mesh, all under 400 KB)

- `rv52_tasks_plain_a.png`, `_b.png`, `_c.png` and `rv52_tasks_rigify_a.png`, `_b.png`, `_c.png`: end poses of 12 tasks per rig, v5.1 left and v5.2 right in each pair. Red = more than 30 mm from the other version's pose.
- `rv52_carry_three_ways.png`: F7, the three ways to carry the free arm (v5.1, v5.2, review patch), both rigs.
- `rv52_stall_lag.png`: F1, the distance from the dragged joint to the mouse over time for T12 and T09 (plain, solo), with the stretches where v5.2 is still on its way.

## 7. Review patches (copies of `v5_2\code`, every changed line marked `REVIEW PATCH`)

- `review\code_rotpin\`: rotation pins captured where they are switched on (F2). **Recommended as is.**
- `review\code_advance\`: a cut sub-step on the way counts as passed (F1). Partial.
- `review\code_bundle\`: the two above together. Solo: plain stall 1.45 to 0.93 s, lagging pops 75 to 15; Rigify unchanged.
- `review\code_pinlimb\`: pins on the dragged limb left out of s0 (F4). Did not help.
- `review\code_carrymix\`: free arm hangs from the carried shoulder (F7, for comparison only).
