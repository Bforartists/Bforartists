# Review of round v6.6 (merged kit: window builder + soft-limits solver builder)

## 1. Overview

**Ready for hands-on once the patch in `review\code_patch\` is applied. The merged kit as delivered is not ready.** Two problems in the merged kit would have shown up within minutes of a hands-on. First, turning the soft-limits wheel while holding the mouse still changed nothing on screen; the new value only took effect once the mouse moved again (live window: 0.001 mm). Second, ending a contact on the dog made the off frame jump by about 206 mm. The cause is old: the off key stored the held pose for the limb's chain only. v6.6 made that frame visible by freeing it. The rest holds up when measured independently. At constant strength the merge is bit-identical to the old priority solver at 1.0 and to the old solver when off or at 0 (24 pulls and 84 task drags per rig). The fast solve gives the same poses to within 0.0001 mm and takes about 60 % of the time. Contacts behave on the tentacle, both bipeds and the dog. Pin slip is unchanged everywhere. The test window passed 15/15 checks on Rigify and 23/23 on the octopus with the real setter. Still open: sweeping the dial is not smooth on long thigh-skin pulls (single steps up to about 110 mm in the 0.9-1.0 band on the free thigh-skin pull), the bake differs from Live by about 1 mm on bipeds, and Ctrl/Alt drags and the dog's hind legs ignore the dial.

## 2. Artist level

**What works**
* Pressing off on a frame frees that frame. I checked this on the plain biped, Rigify, the dog and the tentacle. The labels read 10-13 for an off on 14, and on/off/on sequences, one-frame contacts, open contacts that hold to the scene end, Remove, Esc, Ctrl+Z, and save and reload all behave. Reposing on the off frame moves only what you drag, and the frame before stays planted (within 0.006 mm).
* Contact keys are grey Hold keys and stay Hold through bake, erase, save and reload.
* The octopus scene holds its contacts to 0.24 mm in Live and in the bake. On that scene the whole pose differs between Live and bake by at most 0.08 mm on any frame.
* Rigify: grabbing the thigh on the skin and pulling it past its limit now moves the hips and spine. Before the merge it stopped dead, up to 500 mm short.
* The fast solve looks identical to the exact one and is about 40 % faster per solve. It is now the default; `-ExactSolve` turns it off.

**What I fixed**
* **The wheel with a still mouse.** Turning the wheel now changes the pose at once and eases over a few frames: 14 mm in the live Rigify test, where the merged kit moved 0.001 mm.
* **The wheel's bottom step.** During a drag the wheel now stops at 0.05. 0 is "off" (the old solver from the next drag on), so it now lives only on the slider and the status bar says so.
* **`-NoSoftLimits`.** The slider used to look live but did nothing; it now says "off: started with -NoSoftLimits". A stale `PUPPET_SOFT_LIMITS` in the console could also switch the soft-limits solve back on in a `-NoSoftLimits` window; the launcher now removes it.
* **The tooltip.** It said "0 = hard stops, 1 = fully soft", which is wrong. It now describes what the dial actually does.
* **Ending a contact.** The whole pose you see is keyed on the off frame now, not only the limb's chain. On the dog this removes a 206 mm jump into the off frame; on the bipeds it removes a 25-40 mm toe flip.
* **TRY_ME.** Rewritten for the merged kit: every command and switch, a plain explanation of the dial, speed numbers, and a list of things to test.

**What is still wrong (not fixed, listed for the hands-on)**
* Sweeping the dial while pulling a free thigh by the skin can flip the spine about 110 mm in one step near 0.9-1.0 (plain and Rigify). With the other foot pinned, my cap removed it on plain (42 → 5 mm) and it stayed at 19 mm on Rigify.
* With the mouse still, a wheel step can move the head up to 60 mm in one frame on a pinned thigh-skin pull on the plain biped (43 mm on Rigify). It answers the wheel, but it is visible as a hop.
* The bake differs from Live by up to about 1.1 mm (whole body) on the bipeds, and by up to 3.8 mm on the tentacle on frames no contact holds. On those frames Live is exactly your keys and the bake is the one that drifts. This was the same in v6.5.
* Ctrl/Alt skin drags and the dog's hind legs ignore the dial. Elbow-pinned hand placement (T09) shows a few more small pops at 0.5 than with the dial off, and in one Rigify drag the pin slips 0.81 mm against 0.70 mm off.
* Speed: on Rigify a drag step in the window costs about 45 ms (p95 about 60) with soft limits, against about 33 ms off. The fast solve does not shorten the window step, because each step is capped by the step budget; it gets more solving done within the same time.

## 3. Technical

### Findings

| # | Sev | Where | Evidence (measured) | Fix |
|---|---|---|---|---|
| A1 | low | `puppet_window.soft_limit_function` | After the start, `sys.modules` holds `solver.solve_priority` (a second copy, created by the fallback import) and later the solver's own `solve_priority`. The setter hit the copy until the solver's first limb drag; only the environment variable bridged the gap. Live window: both modules present (`out\a\merged_*`, `live\merged_rigify`). Functionally it worked, but by luck. | Fixed: only `import solve_priority` (the solver's module). Test: setter `__globals__` is `sys.modules['solve_priority'].__dict__` (headless and in the window). |
| A2 | med | `-NoSoftLimits` | Slider live, "Soft limits 0.50 (wheel)", 0 level calls (`out\a\merged_off`). A console `PUPPET_SOFT_LIMITS=0.9` turned PRIORITY on in a `-NoSoftLimits` window (`out\a\merged_off_stale`: soft_limits_on true), because of solve_puppet.py:81 plus the launcher only removing it on the normal path. | Fixed: `soft_limits_on()` gate, slider text and wheel say off; launcher removes `PUPPET_SOFT_LIMITS` for `-NoSoftLimits` and no longer keeps the console value on normal starts. |
| A3 | low | property tooltip | "0 = hard stops, 1 = fully soft": wrong for the merged solver | Fixed text |
| A4 | low | `tests\p66\m7.py` | 2 checks assume no setter: fail with the merged solver (expected, stale test) | Not patched (note) |
| B1 | - | `PUPPET_L1_FAST` | Verified, see B | Default ON in launcher, `-ExactSolve` switch |
| C1 | **high** | wheel mid-drag | The kit's "same target" shortcut skipped the re-solve, and the level solve's iteration budget is zero for zero mouse travel: wheel with still mouse moved 0.001 mm (live, merged). The step from 0.95 to 1.0 was the only strength change without hand-over caps (`s_ < 1.0` gate). | Fixed: window marks the session dirty; solver gives one 10 mm share of iterations when the strength changed, and caps every change (also to 1.0). Live: 13.9 mm response. Constant strength is still bit-identical (rv_s1 vs new_s1, rv_s05 vs new_s05: 24/24 pulls, 84/84 drags). |
| C2 | low | wheel to 0 | 0 = old solver for the next drag but the "loosest level solve" inside the current drag | Fixed: wheel floor 0.05 during a drag; 0 only on the slider, status text explains |
| C3 | med | dial smoothness | See C table; free thigh-skin spine flip about 110 mm still there | Not fixed (solver redesign territory) |
| D1 | **high** | `puppet_v60._key_seen_pose` (OFF press) | The keyed pose = raw body + held chain. Dog: pose on f after the press vs shown before it 207.7 mm, step into the off frame 206 mm (raw 18 mm); plain toes 25-40 mm. The seen solve (`B.solve_at`) equals the live pose to 0.0 mm. Pre-existing, but v6.6 made f free, so it is now shown. | Fixed: OFF keys the whole held solve. After: held vs keyed 0.0 mm on all four rigs, dog step into off frame 15.8 mm, no spikes; m5 30/30, m6 10/10 still pass |
| D2 | low | bake vs Live | Free frames: Live = raw 0.0 mm, bake 0.5-3.8 mm off; held frames 0.3-1.1 mm (v6.5 the same: plain 1.42) | Not fixed (bake writer) |
| D3 | info | sidebar after End + repose (live octopus) | t07 shows "PIN location" and `[PIN loc]` on the now-free frame 20 (screenshot `live\rv_octopus\screens\v66_05_after_end_and_repose.png`); headless the pin list is cleared at End | Not investigated |
| E1 | info | `run_hl.sh` | Runs without PUPPET_PRIORITY: it tests the OFF solver, not the user's start | Ran it myself with the launcher's environment (E) |
| F1 | med | `code\win_test_v66.py` | Replaced `solve_priority.set_soft_limit_strength` by a stand-in lambda: it would hide the real setter in the merged kit | Patched: counts calls of the real setter, checks the module identity and the value in the solver module |

### B. Speed (wall clock, 16-thread machine, my runs only; level call = one soft-limits solve; min of 3 interleaved reps per call)

| rig | s | level call exact mean/p95 | fast mean/p95 | fast/exact | staged call exact → fast (mean/p95) | max pose diff |
|---|---|---|---|---|---|---|
| plain | 0.25 | 18.9/51.9 | 10.8/29.7 | 0.57 | 11.4/51.2 → 8.3/29.9 | < 1e-4 mm |
| plain | 0.5 | 30.9/48.9 | 17.3/28.6 | 0.56 | 14.6/51.4 → 10.0/31.8 | ≤ 1e-4 mm |
| plain | 0.75 | 31.9/52.3 | 18.1/32.3 | 0.57 | 14.8/52.0 → 10.2/32.4 | ≤ 1e-4 mm |
| plain | 1.0 | 34.4/54.4 | 20.3/34.7 | 0.59 | 15.7/56.3 → 10.9/37.0 | < 1e-4 mm |
| Rigify | 0.25 | 25.3/82.9 | 16.1/51.0 | 0.64 | 17.5/71.9 → 12.5/47.4 | < 1e-4 mm |
| Rigify | 0.5 | 53.0/94.8 | 32.7/60.6 | 0.62 | 29.2/93.8 → 19.4/61.3 | < 1e-4 mm |
| Rigify | 0.75 | 66.4/110.8 | 40.8/66.6 | 0.61 | 33.4/106.5 → 21.9/66.8 | < 1e-4 mm |
| Rigify | 1.0 | 77.8/121.0 | 46.6/76.0 | 0.60 | 38.7/120.9 → 24.7/77.8 | < 1e-4 mm |

8 pulls (thigh_out_free, thigh_out, thighskin_out, thighskin_fwd, elbow_fwd, uarm_up, uarmskin_up, shin_fwd). Sim-clock pull/battery: fast vs exact at 0.5: plain 22/24 pulls bit-identical, 2 differ by 0.0001 mm; Rigify 24/24; tasks 84/84 identical.

A drag step (`Drag.move`, the window's call per mouse move; mean/p95 ms, 150 steps):

| | plain knee | plain hand | Rigify knee | Rigify hand |
|---|---|---|---|---|
| off (s=0) | 8.3/9.7 | 7.9/9.4 | 17.0/21.4 | 16.5/19.7 |
| 0.5 exact | 14.4/30.8 | 7.9/9.5 | 21.5/29.1 | 16.9/20.4 |
| 0.5 fast | 12.1/26.6 | 8.0/9.9 | 20.2/27.0 | 16.6/20.4 |
| 1.0 exact | 14.0/31.4 | 7.9/9.5 | 23.8/44.5 | 16.4/20.2 |
| 1.0 fast | 11.9/25.1 | 8.1/10.1 | 21.6/36.1 | 16.3/20.0 |

The hand pull is an over-reach, not a limit, so the gate keeps the old solver and the cost is the same at every strength. Real window, Rigify knee drag of 30 steps (mean/p95 ms): patched fast 0.5 46/60, 1.0 45/64, off 33/41; merged exact 0.5 47/56, 1.0 38/55, off 23/25 (another run of the patched window: 37/55, 34/55, 23/28). The window step is bounded by the step budget (35 ms) plus write rounds, so the fast solve shows up as more progress per step rather than a shorter step. These are measured on a shared machine; I did not reproduce the animator's 80 ms.

### C. Strength sweep 0→1→0 (0.05 every 2 events, pull lengthened to 900 mm): largest single step (mm) after the sweep starts, overall / in the band s ≥ 0.9; merged → patched

| rig, pull, mode | head | hand | hips | chest (Spine2) |
|---|---|---|---|---|
| plain thigh_out_free move | 18.9/16.6 → 32.9/32.9 | 19.2/16.6 → 35.3/35.3 | 18.5/6.5 → 18.5/3.7 | 19.2/5.2 → 18.8/10.3 |
| plain thighskin_out_free move | 124.8/124.8 → same | 123.3 → same | 39.8 → same | 112.0 → 110.4 |
| plain thighskin_out (foot pinned) move | 232/85.7 → 203/17.5 | 195/55.1 → 195/38.1 | 45.7/16.4 → 46.7/6.6 | 120/41.9 → 92.5/5.1 |
| Rigify thigh_out_free move | 58.2 → 57.6 | 43.4 → 51.6 | 53.3 → 50.4 | 47.7 → 43.6 |
| Rigify thighskin_out_free move | 121.5 → 117.1 | 220.5 → 210.8 | 88.7 → 86.3 | 89.9 → 66.7 |
| Rigify thighskin_out move | 244/78.5 → 244/14.7 | 229/64.4 → 229/34.7 | 41.5/13.7 → 41.5/13.9 | 130/19.1 → 130/19.2 |
| Rigify uarmskin_up move | 90.1/90.1 → 60.7/46.2 | 191.6 → 201.6 | 23.3/22.4 → 37.5/37.5 | 26.4/24.7 → 50.3/50.3 |
| plain thighskin_out still (wheel only) | 1.2 (nothing moves) → 60.4/29.6 | 1.1 → 67.4/35.0 | 1.3 → 9.5 | 1.1 → 12.7 |
| Rigify thigh_out_free still | 0.3 → 12.9/7.7 | 0.6 → 9.4 | 0 → 11.1 | 0 → 11.5 |
| Rigify thighskin_out still | 2.0 → 43.1/22.7 | 2.6 → 45.9 | 2.9 → 15.5 | 2.7 → 28.0 |

Pin slip is unchanged in every sweep (0.00-0.59 mm, merged = patched). The patch is not better everywhere: plain thigh_out_free head/hand in the band got worse (17 → 33 mm), and Rigify uarmskin_up hips/chest got worse (23-26 → 38-50 mm). Overall the patch gives a mixed but clearly better result on the pinned thigh-skin cases; in "still" mode it makes the wheel work at all. Still not met: smoothness on the free thigh-skin sweep (spine about 110 mm on plain), and the 120-244 mm steps of the long skin pulls, which happen outside the band and at constant strength too (pops of the pull itself). Not re-checked by me: s→0+ continuity (handled by the wheel floor), the 0.25 read-back excess, Ctrl/Alt (old solver), dog hind legs.

### D. Contacts (headless, real operators, Auto key on; joint: plain LeftFoot, Rigify foot_L, dog fpaw_L, tentacle t09; frames 1-40)

Merged kit: 24/28 (plain, dog, tube) and 26/28 (Rigify). The failures were the off key and the save/reload check of my own first script version. Patched: **27/28 on every rig**; the one left is live vs bake (D2).

| check | plain | Rigify | dog | tube |
|---|---|---|---|---|
| labels for 10/14, End, 10/10, 10/14/14, 10/11, 10/14/16/18, open 25-, Remove | all as expected | same | same | same |
| held frames on plant (max mm) | 0.06 | 0.06 | 0.00 | 0.09 |
| open contact holds to scene end (40) | 0.005 | 0.006 | 0.006 | 0.207 |
| repose on the off frame: error vs free-frame drag (mm) / f-1 moved | 0.225 vs 0.082 / 0.006 | 0.225 vs 0.081 / 0.006 | 0.50 vs 0.11 / 0.000 | 1.55 vs 1.50 / 0.005 |
| Esc inside a contact: keys changed | 0 | 0 | 0 | 0 |
| Ctrl+Z after End | `10-` back | same | same | same |
| off key on 14 / 28: held vs keyed, merged → patched (mm) | 24.7 / 39.5 → 0 / 0 | 0.3 / 0.8 → 0 / 0 | 14.7 / **207.7** → 0 / 0 | 4.6 / 14.6 → 0 / 0 |
| step into the off frame 28 (patched; raw step about 15-50) | 15.7 | 13.4 | 15.8 (merged 206.1) | 50.6 |
| jump scan, spikes | none | none | merged: 206.7 at 28 → none | none |
| live vs bake, held frames / free frames (mm) | 1.14 / 1.24 | 1.03 / 0.86 | 0.56 / 0.90 | 0.34 / 3.76 |
| Live vs raw keys on free frames | 0.0 | 0.0 | 0.0 | 0.0 |
| MOVING_HOLD after bake / erase / reload | 4 / 2 / 2 | same | same | same |

Octopus scene, builder's m1/m3/m5/m6 on both kits: contact slip Live/bake 0.237/0.237 (base), 0.235/0.234 (wall). Live vs bake whole pose max 0.082 mm, per frame 0.00-0.08. Order independence 0.0 mm, stale 0.0 mm, keys changed by scrub/Esc/undo/erase 0. m5 30/30 and m6 10/10 on merged and patched. m2 s2.2 (P at 65 inside an open contact = End) shows a 235 mm mid-joint step at 66 on both kits: that is the animator's own key at 66, announced by the status note, not a bug. Live window (octopus, patched): 23/23, playback slip 0.235 mm, playback = scrub 0.0 mm.

### E. Regression
* Sim-clock harness (copy of the solver builder's `rp_l.py`, my own runs), 24 pulls + 84 task drags per rig:
  * merged OFF = old OFF: bit-identical.
  * merged s=1 with `L1_ROOT=0` = old priority solver (`code_pre_merge66`): bit-identical.
  * merged s=0 = OFF: bit-identical.
  * merged s=1 against old priority: 17/24 pulls identical; the 7 that differ are the thigh/upper-arm skin grabs (intended, L1 item 1). Tasks 84/84 identical.
  * Patched solver against merged at constant 1.0 and 0.5: bit-identical.
* Default change (old OFF → merged 0.5), expected differences: Rigify pull misses at the end drop (thigh_out 650 → 0 mm, thighskin_out 500 → 0). Pin slip in pulls is mostly lower (Rigify thigh_out 0.62 → 0.08). Tasks: 79/84 (plain) and 67/84 (Rigify) drags identical.
* Real regressions at 0.5, all in T09 (elbow pinned, place the hand):
  * plain: pops 0 → 5 and 7 → 16 in two drags.
  * Rigify: pops 5 → 10 in one drag, and pin slip 0.70 → 0.81 mm in one drag (other T09 drags improved: 0.89 → 0.29, 0.94 → 0.27).
  * The battery-wide maximum pin slip (2.63 plain / 3.07 Rigify, pre-existing) is unchanged.
* `tests_headless.py` (wall-clock battery) with the window's real environment at 0.5, at 1.0, old priority, patched+fast, v6.5p code and the baselines: the pin metrics are identical in all variants. Worst pin over three drags: 1.27 plain / 0.94 Rigify. Pin placed after a drag: ≤ 0.06 mm. Pin across undo: 0.008-0.010. Toggles move 0.0. Every other difference is of the wall-clock kinds also seen baseline-vs-baseline (flick tick series, release `stopped_early`, polish counts, fade call counts).

### F. Live window (self-quitting, `--factory-startup --enable-event-simulate`, own `BLENDER_USER_RESOURCES`, minimised, stopped only by itself)
* Rigify, merged kit: 14/15 pass; the wheel with a still mouse moved the pose 0.001 mm (C1).
* Rigify, patched kit: 15/15 pass:
  * At the start the level solve is on, slider 0.5, solver module 0.5, the setter is the solver's module, fast solve on.
  * The wheel outside a drag zooms; P over the right foot pins it.
  * During a knee drag the level solve runs (115 calls). Three wheel steps up give 0.65 and two Ctrl+wheel steps down give 0.63, in the solver module too. The still-mouse wheel moves the pose 13.9 mm. The view does not zoom; the drag stays alive; the floor is 0.05; Esc ends the drag; the pinned foot moves 0.0 mm.
  * The wheel after the drags zooms again.
  * The first attempt failed because the Rigify file's "auto-run disabled" popup swallowed the events. The test now dismisses it; real users will see that popup too.
* Octopus, patched kit, builder's test with the real setter: 23/23.
* Screenshots I looked at:
  * `live\rv_rigify\screens\rv66_B1_drag_wheel_up_rigify.png`: status bar "Soft limits 0.65 (wheel)", the hips tilt and the right foot pin holds.
  * `rv66_B2_drag_wheel_floor_rigify.png`: "Soft limits 0.05 (wheel)".
  * `rv66_S_sidebar_slider_rigify.png`: Sidebar > Puppet > Solver > "Soft limits 0.50" under Puppet/Old. The slider is in the sidebar's Solver section, not in Overlays > Puppet (it is behaviour, not display, so the sidebar is right).
  * `live\rv_octopus\screens\v66_05_after_end_and_repose.png`: see D3.

### Files in `review\code_patch\` (root = `code\` of the kit, except the launcher and TRY_ME, which go in the kit root)

| file | what changes | reason |
|---|---|---|
| `puppet_window.py` | `soft_limits_on()`, `soft_limit_function` (only the top-level `solve_priority`), `WHEEL_SOFT_MIN`, `soft_limit_why_off`, `soft_limit_text`; wheel block (off case, floor, `d.sess._complete/_tight = False`); slider reason; tooltip | RV66 A1, A2, A3, C1, C2 |
| `puppet_v60.py` | `_key_seen_pose`: an OFF press keys the whole held pose | RV66 D1 |
| `solver\solve_priority.py` | `s_changed_`, `hand_` caps every change, budget share on change | RV66 C1 |
| `launch_user_window.ps1` | `-ExactSolve`, `PUPPET_L1_FAST=1` by default, `PUPPET_SOFT_LIMITS` never handed over, dry-run line | RV66 A2, B1 |
| `win_test_v66.py` | real setter counted (no stand-in), module identity, value in the solver module | RV66 F1 |
| `TRY_ME.md` | new start section, switches, v6.6 items 1-6, things to test (older sections kept) | RV66 G1 |

Every hunk carries an RV66 why-comment.

### Commands run (all under `review\`, my own processes only)
* `scripts\hl.sh <code> plain|rigify <tag>`: default env (m_def_*); `scripts\e_hl.sh`: tests_headless at 0.5 / 1.0 / old priority / patched fast / v6.5p code.
* `scripts\rl.sh` + copy of `rp_l.py`: `scripts\e_ident.sh` (8 labels: old_off, new_off, old_pri, new_s1r0, new_s1, new_s05, new_s0, new_s05f), `scripts\b_perf.sh` (t_perf exact vs fast, 4 strengths), `scripts\c_sweep.sh`, plus rv_s1 / rv_s05. Compared with `scripts\e_cmp.py` and `scripts\sweep_an2.py`.
* `scripts\bl.sh` runs of `a_seams.py` (7 configurations), `b_step.py`, `d_contacts.py` (4 rigs × merged / patched / v6.5 code), `d_offkey_dbg.py`, `d_pinstate.py`, and the builder's `tests\p66\m1-m3, m5-m7` on both kits.
* `scripts\dryruns.ps1` (19 cases × original and patched launcher, a stale `PUPPET_SOFT_LIMITS=0.9` in the console): every case prints the expected line; `-Native 1` and `-Graceful` are refused with the reason. Output: `out\dryruns.txt`.
* `scripts\run_live_rv66.ps1` with `scripts\win_test_rv66.py` (Rigify, merged and patched) and `code_patch\win_test_v66.py` (octopus, patched).

### Not tested / inferred
* Not run: a real `launch_user_window.ps1` start (only dry runs plus the live windows started by my own runner with the same environment); `-Native shadow` / `-Native 1`; CloudRig, ARP, Rig Creator, Mixamo, the tube variety rig (dry run only); Rigify quadruped; a trackpad / free-spinning wheel; Mac/Linux; the feel of anything.
* `-NoSoftLimits` in a real window: the headless check only (slider text, no level calls, stale env).
* The D3 sidebar pin display was not investigated.
* Inferred, not measured: that the 206 mm dog jump would show in normal use. It needs a contact whose hold moves the body, which is common on four legs.
* Timings come from a shared machine with other Bforartists windows open. The live window step times vary between runs by about 10 ms.
* The solver builder's `REPORT.md` is not part of this record; the solver changes are in `code/solver/` and in the diffs under `review/code_patch/`.
