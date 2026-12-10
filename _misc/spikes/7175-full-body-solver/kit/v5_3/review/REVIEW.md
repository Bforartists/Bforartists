# Independent review of puppet kit v5.3 and its window edition (against v5.2 and v5.1)

## How this was measured

Everything ran headless (`bforartists.exe -b --factory-startup -t 1`), on a copy of the rig, with a fresh user-resources and temp folder per run, deleted after it. The rigs are identical (md5) to those the launchers use. No window was opened, and no other Bforartists process was touched. Units are mm, deg and ms.

**New harness: `scripts\rvw.py`.** The tasks and hand-like mouse paths are copied unchanged from the v5.2 review (`rv52r.py`). What is new is the window simulation:

- **Real clock.** Mouse events arrive every 16.7 ms whether or not the solver is busy. Every call advances the clock by its measured duration.
- **The modal handler of `puppet_window.py` is copied** (`modal`, `_process`, `_settle`, `_polish`):
  - A mouse move is solved at once only if more than 4 ms have passed since the last call ended. Otherwise it waits for the 8 ms timer, and only the newest point is solved.
  - The timer calls `settle()` while `pending`. In v5.3 it calls `polish()` when the mouse has been still for 30 ms and the pose is not tight.
  - At mouse-up: a step if needed, then `release(max_ms=250)`.
  - v5.1 and v5.2 run with their own windows' versions of the same loop.
- **Every shown frame (every call) is measured on the evaluated rig:** pin slip, joint-limit violation of the solver pose, segment stretch, per-frame jumps, and the distance to the live mouse.
- **Exact replay.** The same sequence of `step()` targets is replayed through `move()` (no budget, tight) in a second session that writes nothing. Each shown frame is then compared with the exactly solved pose for the point it shows.

**Two numbers that are new:**

- **Twitch:** how far `polish()` moves the body after the mouse stops.
- **Shown vs exact.**

My lag numbers leave out viewport drawing and Blender's own event cost, so a real window can only be slower.

Runs:

| folder | contents |
|---|---|
| `out\tasks` | 16 tasks + T17 × 2 routes, v5.1 / v5.2 / v5.3, both rigs (versions one after another, the two rigs in parallel) |
| `out\w2` | revisit, release-while-moving, reach crossing, do-no-harm (v5.2 and v5.3) |
| `out\fade` | pin switched off mid-drag (`fade2` = full run) |
| `out\carry` | 5 trunk drags × 3 modes × 2 rigs |
| `out\cause` | tuning runs that isolate the twitch |
| `out\elbow` | elbow-pop mitigations |
| `out\xmem`, `out\xmem_fix` | window remembered-pose bug, before and after the patch |
| `out\window_headless` | the window's own `tests_headless.py` run by me |
| `out\old` | old solver v5.2 vs v5.3 |
| `out\cmp_s2_*` | scenario comparison |

Logs are in `logs\`, summary tables in `out\tasks\tasks_table.md` (`scripts\sumw.py`), and pictures from `scripts\draw53r.py`.

## 1. Verdict

**Rigify light biped: hand it over now, after the one-line window fix (finding 2).**
- Clearly better than v5.2: the 1-6 s stall is gone.
- At least as good as v5.1 on every task. Preferred on 10 of 16, even on 6, and v5.1 is not preferred on any.
- Its late "settle twitch" stays under 17 mm, and a release while the mouse moves jumps at most 5 mm.
- What is left is inherited: the straight knee, out-of-reach route dependence, and the pin-capture offset from v5.2 review F11.

**Plain biped: hand it over for a hands-on try after the one-line window fix, with two rough edges written into TRY_ME (findings 1 and 3).**
- Better than v5.2 on 15 of 16 tasks (T02 even). No more stall or catch-up jumps: v5.2 still trailed 303 mm behind the mouse in T09 and jumped up to 223 mm at release.
- Against v5.1 it is a trade:
  - v5.3 is preferred on 7 tasks, v5.1 on 4 (shoulder-pinned sweep, head down with hips pinned, mid-drag pins, knee lift), even on 5.
  - v5.1's hangs of up to 521 ms are gone (v5.3 worst single call 46 ms).
- The price of the stall fix is new. In "flat" drags the shown body is not the solved body:
  - Head down with hips pinned: the head pivots about the dragged point. The body is up to 119 mm off the solved pose while the mouse moves.
  - After the mouse stops, `polish()` turns the head by 108 mm over 150 ms.
  - Releasing while still moving jumps 90 mm.

**Carry mode default: keep Rigid.**
- It is the FK behaviour Blender users expect, it has 0 pops and 0 mm return error, and it never fights a pin.
- Only one kind of drag makes the modes differ: hips pulled sideways with a hand pinned, which tilts the chest. In every other trunk drag I tried, the chest does not turn at all, so the three modes give identical poses (finding 6).
- Mention Hang in TRY_ME as the first alternative.

**What the animator notices first:**
- **Plain:**
  - Pull the head down with the hips pinned and stop: the head keeps nodding for about 0.15 s.
  - Place a hand around a pinned elbow: the wrist flips 30-45 mm in single frames.
  - In about one of four reaching drags: an elbow swing of 20-78 mm when the arm gets near straight.
- **Both rigs:**
  - Unpin something while pulling: the body keeps drifting for about 1.1-1.3 s after the mouse stops.
  - Let go during that drift: the rest lands at once, 8-74 mm in reach.
  - Rigify only: the knee will not bend.

**Must fix before the try:**
1. `puppet_window.py:158`: the remembered pose after a release (finding 2). Proven one-line patch.
2. TRY_ME corrections (finding 8).

**Nice to fix:**
1. The twitch and release jump in flat drags (finding 1).
2. The release-during-fade jump: finish the fade instead of dropping it (finding 3).
3. Sidebar overflow with 4 or more pins (finding 7).
4. The elbow swing near full extension (finding 4; needs a real preferred-bend term, the cheap switches do not work).

## 2. Scorecard (16 tasks × 2 routes, window simulation, both rigs)

Per version, v5.1 / v5.2 / v5.3:

- pops (in reach)
- worst in-reach pop, mm
- worst single call, ms
- other numbers where they decide

"Pop" uses the builder's rule. The mouse step is the target change since the last solved point, because coalesced events count as one step. Full columns are in `out\tasks\tasks_table.md`: slip, limit violation, miss, free motion, route A−B, lag, distance to the live mouse, shown vs exact, twitch, release jump, work per event.

How to read the two lag figures in the table:

- "**lag (first try)**" is the time from a mouse event until a call has worked on that point.
- v5.2's own "complete" lag (2-6 s) is not comparable: v5.2 stays `pending` until the tight settle.

### Plain

| task | numbers (v5.1 / v5.2 / v5.3) | prefer |
|---|---|---|
| T01 hips pinned: arm overhead, forward, down | pops 8 / 2 / 2, worst 49 / 17 / 17 | **v5.3** (= v5.2, no lag) |
| T02 hips + head pinned: hand forward | pops 9 / 11 / 14, worst 95 / 62 / 78 (7 elbow pops each), call 183 / 32 / 36, twitch 0 / 5 / 15 | even (v5.1 hangs, v5.3 pops a little more) |
| T03 hands + feet pinned: shift hips | pops 3 / 11 / 3, call 234 / 35 / 34, route A−B 50 / 0.7 / 0.6 | **v5.3** |
| T04 ball of foot pinned: lift hips | 0 / 1 / 0, all out of reach (miss 93) | even |
| T05 step forward, shift weight | pops 1 / 1 / 1, worst 60 / 51 / 50, miss 1.2 / 4.1 / 4.1 | **v5.3** (slightly) |
| T06 reach to the other knee | pops 3 / 8 / 4, worst 18 / 38 / 19, miss 3.3 / 8.9 / 8.9 | even |
| T07 crouch, hand to the floor | pops 4 / 8 / 4, worst 24 / 22 / **83**, call **521** / 33 / 38 | even (v5.1 freezes 0.5 s, v5.3 one 83 mm pop) |
| T08 shoulder pinned: sweep the arm | pops 1 / 4 / 4, worst 4 / 27 / 29 (elbow) | **v5.1** |
| T09 elbow pinned: place the hand | pops 35 / 68 / 30 (all wrist swings), worst 82 / 36 / 45, chest/head moved 0 / 72 / 1.3, behind the live mouse 159 / 303 / 138 | **v5.3** |
| T10 neck locked: sweep the hips | pops 0 / 1 / 1, call 404 / 31 / 31 | **v5.3** |
| T11 feet pinned: chest back/side/forward | pops 5 / 1 / 0, call 279 / 25 / 36 | **v5.3** |
| T12 feet + hips pinned: head down | pops 8 / 44 / 22, worst 25 / 25 / 40, **twitch 0 / 42 / 103**, call 252 / 31 / 45 | **v5.1** |
| T13 pins switched mid-drag | pops 2 / 12 / 8, worst 16 / 62 / 32 | **v5.1** |
| T14 knee up, foot onto a step | pops 0 / 4 / 3, miss 1.3 / 9.7 / 9.7, hips 130 / 185 / 185 | **v5.1** |
| T15 feet pinned: place the elbow | pops 0 / 2 / 0, miss 2.6 / 4.7 / 4.7 | even |
| T16 left hand pinned: hips sideways | pops 0 / 2 / 0; v5.1 S-shaped neck, v5.2/v5.3 free arm up 529 mm | **v5.3** (taste) |
| **all** | pops 88 / 184 / 98 (in reach 88 / 98 / 89, lagging 0 / 86 / 6); worst call 521 / 35 / 46 ms; lag (first try) max 899 / 86 / 95 ms | v5.3: 7, v5.1: 4, even: 5. v5.3 ≥ v5.2 on 15, T02 even |

### Rigify

| task | numbers (v5.1 / v5.2 / v5.3) | prefer |
|---|---|---|
| T01 | pops 6 / 3 / 3, all out of reach | **v5.3** |
| T02 | pops 11 / 8 / 9, worst in reach 90 / 33 / 31, call 144 / 51 / 52 | **v5.3** |
| T03 | pops 3 / 2 / 8, worst 31 / 28 / 31, call 179 / 54 / 45 | even |
| T04 | 0 / 0 / 0 | even |
| T05 | pops 1 / 0 / 0, worst 44 / 0 / 0 | **v5.3** |
| T06 | pops 10 / 7 / 6, worst 140 / 52 / 40 | **v5.3** |
| T07 | pops 12 / 4 / 7, worst in reach 107 / 0 / 8; all three stand on stilts | even (all bad) |
| T08 | 1 / 1 / 1 | even |
| T09 | pops 30 / 38 / 21, worst 90 / 62 / 47 (targets out of reach, miss 256) | **v5.3** |
| T10 | pops 2 / 2 / 0 | **v5.3** |
| T11 | pops 1 / 1 / 0, route A−B 87 / 0.3 / 0.3 | **v5.3** |
| T12 | pops 1 / 4 / 4, worst 99 / 31 / 31, route A−B 287 / 152 / 117 | **v5.3** |
| T13 | pops 3 / 5 / 7 (v5.3: 6 lagging, all ≤ 15 mm) | even |
| T14 | pops 9 / 7 / 6, worst in reach 59 / 75 / 8, miss 2.3 / 9.9 / 9.9 | even |
| T15 | pops 2 / 0 / 0, worst 55 / 0 / 0 | **v5.3** |
| T16 | pops 3 / 4 / 6, free arm up 76 / 559 / 559 | **v5.3** (taste) |
| **all** | pops 100 / 89 / 86 (in reach 63 / 42 / 45); worst call 179 / 57 / 69 ms; lag (first try) max 393 / 147 / 151 ms; events with more than 33 ms of work 9.9 / 6.0 / 4.0 % | v5.3: 10, even: 6, v5.1: 0 |

The v5.1 numbers are re-measured with the new window simulation, not copied. Coalescing and real time make v5.1's hangs show up as lag.

## 3. Findings, most severe first

### F1. The shown pose is a half-solved pose in "flat" drags. It slides 100-150 mm away from the solved pose, then `polish()` turns it back after the mouse stops (plain; new in v5.3; nice to fix, must be stated)

Scripts: `rvw.py tasks`, `revisit`, `relmove`; the tuning runs in `out\cause`. Pictures: `pictures\v53r_1_polish_twitch.png`, `v53r_2_shown_vs_exact.png`, `v53r_3_timeline_T12_plain.png`.

**Is the half-solved pose a plausible pose?** Yes, on every shown frame of every task, both rigs:
- Joint-limit violation: 0.000 deg.
- Segment stretch: at most 0.002 mm.
- Pin slip in reach: at most 2.6 mm (plain T02 head pin, same in v5.1). The Rigify offsets of 21-51 mm are constant from the first frame to release: this is v5.2 review F11, also in v5.1.

It is simply not the solution for that mouse point.

**Shown vs exactly solved, same mouse points (v5.3):**

| drag | worst gap | joint that differs | how long |
|---|---|---|---|
| plain T09 (hand around pinned elbow) | 148 mm | wrist; it swings around the pinned-elbow-to-hand-tip line | 6-14 frames (100-230 ms), around mouse jumps or fast stretches |
| plain T12 (head down, hips + feet pinned) | 119 mm | head; it pivots about the dragged top | as above |
| plain T02 | 67 mm | shoulder / elbow | as above |
| Rigify T12 (out of reach) | 211 mm | neck, head, both clavicles | as above |

- On all other tasks the p95 is under 20 mm.
- v5.2 showed the same kind of gap (up to 295 mm), but behind a stall.

**The late twitch: how much `polish()` moves the body once the mouse stops** (same mouse point, no input):

- **Plain T12:** 108 mm over 5 calls, 150 ms after the mouse stopped. The per-frame moves are 27 / 40 / 34 / 22 / 14 mm. The picture shows a head nod. Reproduced in an independent run (103 mm).
- **Other plain tasks:** T13 24 mm, T02 15 mm, all others ≤ 4 mm.
- **Rigify:** ≤ 17 mm (T17, during a pin fade), else ≤ 9 mm.
- **For comparison:** v5.2's settle moved up to 42 mm in T12, v5.1 0 mm.

**Same mouse point, same pose** (`revisit`: A to B, still 400 ms, detour, back to B, still 400 ms):

| | plain v5.3 | Rigify v5.3 |
|---|---|---|
| B on arrival (before polish), 1st vs 2nd visit | 0.004-17.4 mm (hand with 4 pins 17 mm; v5.2: 7.4) | ≤ 9.5 mm |
| B after polish | 0.004-0.84 mm | ≤ 0.56 mm |
| after release vs polished | 0.000 mm | 0.000 mm |

- Exception, plain head top with hips + feet pinned: the second visit is **121 mm** from the first, in reach (miss 2.3 mm). v5.2 gives 122 mm, so this is inherited path dependence, not caused by v5.3.

**Release while the mouse is still moving** (`relmove`, 10 drags × 2 speeds, no pause before mouse-up):
- Plain, 19 of 20 cases jump 0.0-4.4 mm.
- Plain head top with hips + feet pinned at 8 mm/event jumps **89.8 mm** at mouse-up. The shown pose there was 130 mm from the solved one; v5.2 jumped 27 mm in this case.
- Rigify: ≤ 5.4 mm.
- **Contradicts** the builder's "differs by up to 2.4 mm plain / 7 mm Rigify when released while moving". That number came from smooth paths that never leave the valley floor.

**Cause** (`out\cause`, plain T09 + T12, both routes). Both v5.3 changes are needed for the drift; removing either alone does not stop it:

| setting | shown vs exact max | twitch | lag (complete) max |
|---|---|---|---|
| v5.3 as shipped | 147 / 121 mm | 103 mm | 322 / 218 ms |
| no budget cuts (`PUPPET_BUDGET_MS=5000`), loose stop kept | 130 / 115 mm | 77 mm | 418 / 262 ms |
| budget kept, old tight stop (`PUPPET_STOP_REL=1e-5`) | 156 / 127 mm | 55 mm | 477 / 658 ms |
| no cuts **and** tight stop | 16 / 22 mm | 2 mm | 795 / 590 ms |

- The loose stop rule is `solve_puppet.py:56` (`STOP_REL` 1e-3).
- The kept cut iterate and "not pending once loosely solved" are `puppet.py:1423` and `puppet.py:1426` (`LOOSE_DONE`).
- In a drag where one joint's orientation is nearly free (head about the dragged head top, wrist about the elbow-to-tip line), any early stop leaves that joint wherever the iteration happened to be.
- The only setting without drift brings the long lag back. **No cheap fix found.**
- Possible directions, not tested:
  - A soft orientation hold on the free joint (head when the head top is dragged; hand when the elbow is pinned).
  - Ease `polish()` so it moves at most a few mm per frame.

### F2. Window: after a release that still had work to do, the remembered pose is stale: pins and the next drag use a pose up to 247 mm from the rig (both rigs; must fix, one line, proven)

Script: `scripts\x_mem.py` (drives the window's own `Core` / `Drag`); results in `out\xmem`, `out\xmem_fix`.

**Cause:** `puppet_window.py:156-158`.
- `Drag.finish()` calls `self.sess.release()`, which may still solve: pending after a flick, or not yet tight while the mouse moves.
- It then stores `core.mem = (self.pose.copy(), ...)`. But `self.pose` was set before the release.
- The rig's state key matches, so `get_pose()` trusts that stale pose for:
  - the next drag (`from_memory` True);
  - every pin placed before the next drag;
  - the pins of the dragged joint, which are captured "where it ended" from the same stale pose.

**Measured** (release right after a jump, or while moving):

| | remembered pose vs rig | pin placed on the just-dragged joint vs where it visibly is |
|---|---|---|
| plain | 1.5-247 mm | up to 247 mm |
| Rigify | 1.3-142 mm | up to 142 mm |
| v5.2 window (same code) | 284 mm plain / 249 mm Rigify | |

**Proving patch:** `review\code_window_mem\puppet_window.py`, one line after `release()`: `self.pose = self.sess.pose`, marked `REVIEW PATCH`.
- Remembered pose vs rig: 0.000-0.008 mm.
- Pin vs rig: 0.000-0.002 mm.
- All 10 cases, both rigs.

### F3. Pin switched off mid-drag: no jump at the switch, but the body creeps for 1.1-1.35 s after the mouse stops, and releasing during the creep lands the rest at once (new behaviour; nice to fix)

Script: `rvw.py fade`, run `out\fade\r_*_v53_fade2.json`. Cases: 5 pins × in reach / out of reach × 6 variants.

**Confirmed:**
- First frames after the switch: 0.1-0.7 mm in reach (v5.2: 7-73 mm in one frame).
- Esc mid-fade: exact, 0.000 mm.
- Pin switched back on during the fade: holds, ≤ 0.4 mm in reach.
- Another pin toggled during the fade: no effect on the fade.

**But:**

- **Creep after the mouse stops** (in reach): the body keeps moving for 1.07-1.19 s (plain) and 1.13-1.19 s (Rigify) after the switch, with `settling` shown.
  - In total 8-82 mm (left hand pin off, plain), 12-75 mm Rigify.
  - Per frame at most 7.8 mm.
  - Smooth, but the animator sees the figure drift on its own.
  - The fade is counted in solving calls, not time, so it is faster while the mouse moves (0.67-0.9 s) than while it is still (1.1-1.35 s).
- **Release during the fade** (100 ms in): `release()` drops the fading pin (`puppet.py:1468`), so the rest of the move happens at mouse-up.
  - In reach: 7.6-74 mm plain, 10.8-67 mm Rigify (hand pin).
  - Out of reach: 56-258 mm.
  - This is v5.2's jump, moved to the release.
  - Cheap direction, not tested: let `release()` continue the fade (or solve without the pin and blend), rather than cutting it.
- **Out of reach, single later frames:**
  - Mouse still: up to 45 mm (plain), 39 mm (Rigify).
  - Mouse moving: up to 70 mm (plain) and **344 mm on Rigify** (thigh, left-knee pin, mouse moving). **Contradicts** the builder's worst case of 224 mm.
  - How likely: it needs a pin switched off while the dragged hand strains 200-400 mm past its reach, and the mouse keeps moving.
  - In my realistic version (T17: hips pin let go while the hand reaches 250 mm past the arm): worst pop 7 mm plain, 22 mm Rigify. So it is rare in ordinary use.

### F4. Near-straight arm: the elbow swings in about one of four reaching drags; the existing tuning switches do not mitigate it (inherited; nice to fix)

Scripts: `rvw.py tasks` (pops whose joint is the forearm), `rvw.py cross`, `out\elbow`. Picture: `pictures\v53r_6_elbow_mitigation.png`.

**In the tasks (v5.3):**

| | elbow pops | drags | ≥ 20 mm in reach | worst | v5.1 / v5.2 |
|---|---|---|---|---|---|
| plain | 20 | 11 of about 46 hand drags | 7 | 78 mm | 21 / 20 pops |
| Rigify | 21 | 12 | 6 | 40 mm | 25 / 23 pops |

- On plain they occur in T02, T06, T07, T08 and T13.
- (In `tasks_table.md` the "elbow pops" column counts Rigify as 0: my name filter missed `farm_*`. The count here is the corrected one.)
- So yes, an animator sees it in ordinary reaching.

**Reach-crossing test** (hand pushed through full extension at 2.5 / 6 mm steps): elbow moves 46-63 mm per frame on plain and 31-46 mm on Rigify. Confirms the builder's 40-70 mm.

**Mitigations tried** through the kit's own switches (`PUPPET_TUNING=1`, plain, 6 hand tasks × 2 routes + crossing test):

| variant | tasks: elbow pops / all pops / worst pop | crossing worst | mean miss |
|---|---|---|---|
| base | 19 / 34 / 83 mm | 63 mm | 2.55 mm |
| `STRAIGHT_K` 10 | 25 / 104 / 311 mm | 40 mm | 2.65 mm |
| `STRAIGHT_K` 30 | 14 / 165 / 201 mm | 41 mm | 2.78 mm |
| `STRAIGHT_K` 100 | 7 / 175 / 237 mm | 64 mm | 2.79 mm |
| `SOFT_REACH` 0.02 | 16 / 27 / 79 mm | 63 mm | 2.55 mm |

- The stiffer-near-straight prior trades the elbow swing for 3-5 times more pops elsewhere.
- The soft reach limit does nothing here: its limit is never below the rest-pose reach (`solve_puppet.py:458`, `max(sr_L*(1-soft_reach), |ref end - ref root|)`), and the plain T-pose arm starts straight (0.9985).
- **No cheap, proven mitigation exists in the kit.** A "preferred slight bend" needs a new term (for example, a soft reach limit that ramps in from the rest pose). Not tried.

### F5. Lag: the stall is gone, confirmed. The plain head-down lag is real and acceptable for a try (claim confirmed in kind)

Script: `rvw.py tasks`. Picture: `pictures\v53r_3_timeline_T12_plain.png`.

- **First try at a new mouse point:** within 95 ms (plain) and 151 ms (Rigify) on every task, real clock, including coalescing.
- **Until a complete loose solve of the newest point:**
  - Plain: up to 327 ms (T03), 322 ms (T09), 218 ms (T12).
  - Rigify: up to 240 ms (T09, out of reach).
  - The builder's window "head down 177-234 ms" fits my 218 ms.
- **Single calls:** worst 46 ms plain, 69 ms Rigify (builder: 45.2 / 66.4, confirmed). v5.1: 521 / 179 ms.
- **Events with more than 33 ms of work:** 2.7 % plain, 4.0 % Rigify.
- **What the hand sees** in T12 after a 65 mm mouse jump:

  | version | head top back on the mouse | then |
  |---|---|---|
  | v5.3 | within about 130 ms | |
  | v5.1 | after a 250 ms freeze | |
  | v5.2 | never; it stays 45-63 mm behind | 45 mm jump at release |

- **Cause of the T12 lag:** after the jump, 3-4 calls run their full budget (31-33 ms) on the same valley floor (see F1); each is cut at the goal and continued.
- **Acceptable for a hands-on try:** a 65-150 mm one-event jump followed within about 0.2 s, with the head always on its way. The twitch afterwards (F1) is the more visible part.

### F6. Carry modes: they only matter when the chest tilts, and in practice that is "hips sideways with a hand pinned". Chest drags do not bend the chest (both rigs)

Script: `rvw.py carry`, 5 drags × 3 modes. Pictures: `pictures\v53r_4_carry_hips_sideways.png`, `v53r_5_carry_trunk_drags.png`.

**Hips 300 mm sideways, left hand pinned** (chest tilts 57 deg plain, 47 deg Rigify):

| | free right hand rises (rigid / hang / room) | slip | pops |
|---|---|---|---|
| plain | +529 / +106 / +27 mm | ≤ 0.22 mm | 0 |
| Rigify | +560 / +206 / +80 mm | ≤ 0.54 mm | 0 |

- **Confirmed.** Return to the press point in the same drag: 0.0 mm in all modes.
- Rigify Rigid: 3 small pops on the way back.

**Crouch, chest forward-down 250 mm, hips arc (rotate-like) with feet pinned, chest arc with hips + feet pinned:**
- Chest tilt 0.0-0.1 deg in every mode, so the three modes are identical.
- Dragging the chest forward-down moves the upper body as an upright block over bent knees. The spine does not bend forward.
- With the hips pinned, the Rigify chest barely follows a sideways arc: it stops 125 mm short (plain 14 mm).
- An animator pulling the chest forward will likely expect a bend at the waist.
- No mode fights pins (slip 0.01-0.96 mm), pops, or breaks the return to the press point.

**Recommendation:** keep Rigid as the default (FK-like, predictable). Put Hang first in TRY_ME as "if the arm flying up looks wrong".

### F7. Window screenshots (all 105 looked at; a helper did the full pass and I checked 6 myself)

Correct:
- Panel title "Puppet Pose" has no icon.
- All checkboxes are left of their labels.
- Rigid / Hang / Room is one row without icons, highlighted to match each file name, greyed while dragging.
- Markers are readable; no pin marker is off its joint.

Wrong or doubtful:
1. **Sidebar overflow** (`plain_s10_markers.png`, `rigify_s10_markers.png`; also s3, s5, s8, s9): with 4 or more pins the "Pins and locks" list pushes **Clear all** and **Reset pose to start** below the panel. With 7 pins they are not visible at all at 1400 × 850.
2. **Hint line touches the sidebar:** the bottom hint line ends exactly at the sidebar edge (about 952 px at 1400 px width) and is cut on a narrower view.
3. **Stale message line:** the green "cleared everything (1 joints)" shows in shots where nothing was cleared (s25, s7_Q). This is the 4 s message timer in a fast scripted test; harmless by hand.
4. **"Joint:" box:** during a drag it names the last hovered joint, not the dragged one.
5. **`launcher_rigify.png`:** the "automatic Python execution disabled" popup covers the view. TRY_ME tells the user to click Continue Safely, which is fine.
6. **Identical pairs:** the s20/s21 "jump" vs "no jump" pairs look identical (only the stats line differs), so they show nothing.
7. **Possibly stale capture:** s25 `release_stopped_early` shows the figure tipped 45 deg with a label under the header.

### F8. TRY_ME.md: mostly accurate, but it misses the new rough edges and has a stray line (must fix before the try)

- **Line 57 is a stray duplicate** of part of line 27.
- 57 lines: a bit over one page.
- **Claim:** "What you see at rest is what you get on release... letting go no longer shifts the pose." True only after the mouse has rested about 0.15 s. Released while moving, plain head-down jumps 90 mm (F1).
- **Missing from "Known to be rough":**
  - The head nod / body slide after the mouse stops (plain head drags with hips pinned, up to 108 mm).
  - The wrist flipping when placing a hand around a pinned elbow (30-45 mm frames). Its "Six things to try" item 3 sends the user straight there.
  - The 1.1-1.35 s drift after unpinning.
  - The release-during-fade jump (8-74 mm in reach).
  - The chest that will not bend when dragged.
  - The stale pin capture after a flick-release, until F2 is fixed.
- **Its out-of-reach fade numbers** ("50-80 mm per frame") are low for Rigify: 344 mm measured (F3).
- The rest of the list matches what I measured: head-down lag about 0.2 s, 100-170 ms for big jumps, elbow 40-70 mm, Rigify knee, plain knee 4-13 mm short, release jump after a flick.

**Launchers** (read, not run, because no window may be opened):
- `launch_user_window.ps1`:
  - Copies the rig to a new time-stamped file in `session\` every time, with its own settings folder (`userres_user_<rig>`, persistent per rig, never the user's) and `--factory-startup`.
  - No event simulation, no time limit, no watchdog.
  - Stops nothing. Only the opt-in `-SelfTestSeconds` flag stops exactly its own PID.
- `launch_test_window.ps1` (the builder's automated test) does use event simulation and a 570 s watchdog on its own PID. It is not for the animator and is labelled so.

### F9. Rigify pin offset, inherited (v5.2 review F11, also in v5.1)

Rigify T03 / T06 / T07 / T13: the solver holds a pinned foot or hand a constant 21 / 49-51 / 8-36 / 13 mm from where the rig shows it, from the first frame to the release. Unchanged from v5.2. Not investigated further.

## 4. Confirmed

- **Stall removed** (F5). Lag measured here with a real clock, so it is a little higher than the builder's.
- **No single call over 46 ms (plain) / 69 ms (Rigify).**
- **Rotation pin switched on mid-drag:** 0.115 / 0.122 mm (window headless test 18, run by me).
- **Pin switched off:** first frame ≤ 0.7 mm in reach (my fade test), 0.15 / 0.14 mm in window test 17.
- **Rigify hips location pin switched on mid-drag:** 0.62 mm on all joints (window test 8, mouse resting). The builder's 0.35 mm was not re-measured with his exact case.
- **Hand around a pinned elbow** (plain T09): chest 0.8 mm and head 1.3 mm in v5.3, vs 47 / 72 mm in v5.2 (claim confirmed). But the wrist now swings (F1), up to 45 mm per frame.
- **Old solver:**
  - Through `step()` it works in the window (headless test 13: OK, never pending).
  - It is identical to v5.2: 0.000000 mm on every move of 8 drags × 20 moves per rig (`out\old`).
  - It is identical on the 372 scenario lines, 0.0000 mm (`out\cmp_s2_v53_vs_v51.txt`).
- **Scenarios:** 0 lines worse than v5.2, 5 better; 42 worse and 8 better than v5.1. Same as the builder (`scripts\cmp_s2_fixed53.py`, `out\cmp_s2_v53_vs_v52.txt`).
- **`release(max_ms)`:** reports `stopped_early` (forced 1 ms cap: flag set, pose valid and improved). The default cap ran 8-110 ms in my tasks, never cut.
- **Do no harm through the window loop:**
  - Touch writes nothing (0.000 mm, 0 keys, 5 cases per rig, also with polish running).
  - Esc is exact while pending, mid-fade and during polish (12 cases per rig, 0.000 mm).
  - Keyed frames 1 / 11 / 21 / 31 untouched (0.000 mm), also when released pending or mid-fade.
  - Repeat of the same hand path: ≤ 0.20 mm plain, ≤ 0.24 mm Rigify.
- **The window's own headless suite** (`tests_headless.py`, both rigs, run by me): every check the builder reports reproduces. The differences are budget-timing numbers only, for example whether a 600 mm flick release hits the 250 ms cap.
- **Bookkeeping:**
  - `FREEZE.txt`: 25 of 25 hashes OK.
  - Only `puppet.py` and `solver/solve_puppet.py` changed against v5.2.
  - Every changed code line carries `V53` (`scripts\marks.py`: the 24 unmarked lines are docstring continuations and blank lines).
- **Carry modes** as claimed (F6). The window edition reproduces them through the sidebar property.

## 5. Not tested

- A real window: viewport drawing time, Blender's event coalescing, the real timer jitter, a real mouse. My simulation leaves out drawing, so real lag is somewhat higher. The launchers were read, not run.
- IK mode. Rigs other than these two. Object scales other than 1.
- A fix for F1. The two ideas (a soft orientation hold on the free joint; an eased polish) were not tried.
- A real preferred-bend term for F4. Only the kit's existing switches were tried.
- Letting `release()` finish a fade instead of dropping it (F3).
- The builder's exact Rigify hips-pin 0.35 mm case.
- The cause of the Rigify pin-capture offset (F9).
- Undo inside a real window. The headless undo tests 4 and 9 pass.
- Whether the sidebar overflow also happens at the launcher's 1500 × 900 window size (seen in the 1400 × 850 test shots).

## 6. Pictures (`review\pictures\`, all under 100 KB)

| picture | shows |
|---|---|
| `v53r_1_polish_twitch.png` | F1: the pose when the mouse stops (pale) vs after `polish()` (blue, red = moved > 20 mm). Plain T12 head nod 108 mm; T13 24 mm, T02 15 mm. |
| `v53r_2_shown_vs_exact.png` | F1: shown skeleton (blue) vs exactly solved (orange) for the same mouse point. Plain T09 wrist 148 mm, T12 head 119 mm, T02 shoulder 67 mm, Rigify T12 neck 211 mm. |
| `v53r_3_timeline_T12_plain.png` | F1 / F5: plain T12 over time, v5.1 / v5.2 / v5.3. Distance to the live mouse, body vs exact, largest frame move, polish calls. |
| `v53r_4_carry_hips_sideways.png` | F6: the three carry modes, both rigs, hips sideways with the left hand pinned. |
| `v53r_5_carry_trunk_drags.png` | F6: crouch, chest forward-down, hips arc, Rigify chest arc with hips pinned. The chest is moved, never turned. |
| `v53r_6_elbow_mitigation.png` | F4: elbow pops, crossing swing and miss for the tuning variants. |

## 7. Review code

**Scripts** (`review\scripts\`):

| script | what it does |
|---|---|
| `rvw.py` | harness: window simulation plus exact replay |
| `rr.sh` | runner: headless, fresh folders |
| `wave_tasks.sh`, `wave2.sh`, `wave3.sh` | the runs |
| `sumw.py` | scorecard tables |
| `draw53r.py` | pictures |
| `x_mem.py` | F2 test |
| `marks.py` | V53 marks check |
| `cmp_s2_fixed53.py` | scenario comparison |

**Patch:** `review\code_window_mem\` is a copy of `v5_3_window\code` with the one-line F2 fix, marked `REVIEW PATCH`. Recommended as is.
