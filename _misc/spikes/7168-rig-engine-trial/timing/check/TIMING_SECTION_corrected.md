## Timing

**What was timed.** The armature alone, one thread, in background mode (no drawing), after loading each file as it was saved (add-on off, except one Rig Creator row with its add-on on). Three numbers per row and per motion (IK and FK):

- **Frame step, every bone keyed:** one frame change during playback with every bone of the rig keyed (mechanism and reference bones included), so the whole rig re-evaluates on each frame.
- **Frame step, controls keyed (IK only):** the same with only the config's controls keyed. This is closer to real use: Blender then re-evaluates only what depends on the keyed controls.
- **Whole-rig update, posed:** one full re-evaluation with the control amounts applied and no animation. This is the cost while dragging a control.

Each number is the mean of a block of 1000 frame steps (500 updates), median of 5 blocks, with the first block dropped. The whole pass was repeated in 5 rounds. Rows were interleaved, and the row order rotated by 6 positions per round. Three runs were repeated once because a 200-bone reference timed before and after the row drifted by more than 10 percent; the repeat was kept. Each round also timed plain chains of 12 to 962 bones (one parented chain, no constraints, no drivers, every bone keyed) with the same code. "x plain" is the rig time divided by the time of a plain chain of the same bone count in the same round (median over rounds). Rows give the median over the 5 rounds, with min and max in brackets. Times are milliseconds per step.

**What "x plain" is.** A plain chain costs the same per bone at every size (2.47 microseconds per bone for the frame step, 1.18 for the update). So "x plain" is the time per bone divided by the cost of one plain bone. Two things pull it down without making a rig cheaper: bones that nothing depends on (they cost about one plain bone each; Auto-Rig Pro keeps its reference bones, so its lightest rigs show a higher "x plain" than the as-built ones while costing less), and, on the frame step, the per-bone cost of the keys, which is the same in rig and chain and pulls every frame-step ratio towards 1. Read "x plain" on the update; on the frame step it is compressed.

**Same motion?** Legs: yes (foot up 0.15 m, pitch 25, pole 0.1 m sideways, toe 30; FK thigh 30, shin 40, foot 20, toe 30). Bipeds: the arm motions are not the same across engines and were left as configured. Rigify and CloudRig use the same arm motion. Auto-Rig Pro, Rig Creator, the Mixamo control rig and the own recipe key other axes or amounts. In the Mixamo biped the FK elbows bend backwards. No corrected Mixamo config was timed. Compare legs across engines. Compare bipeds only as "arm motions differ".

**Notes on the rows.**
- Lightest rigs were regenerated with the same options the reviewers used. Auto-Rig Pro (57 and 210 bones) and CloudRig (35 and 160) match the review counts exactly; the Rigify lightest rigs (42 and 176) were not recounted, but their controls move the same number of deform bones as the reviewed ones (4 and 27). Their motion configs lost controls that no longer exist: the Rigify lightest leg and biped have no foot spin control. In the Rigify lightest biped the torso, hips, chest, neck and head motions were moved to the plain FK spine bones. The CloudRig lightest biped has no spine IK switch. The Auto-Rig Pro lightest rigs were made with a session-only stand-in for its Limb Options dialog.
- The Mixamo "3 hand edits" rows are the control rig with the parent-switch constraints turned into parent links, the shape drivers removed (27 on the leg, 84 on the biped) and the IK foot parented to the shin. The leg is the one built by the engine.
- The own production-like biped has 123 bones with fingers, curl controls, parent switches and a foot bank. Its two driven spine bones got their motion on the torso and chest controls.
- The Rig Creator generator leg is a bare IK chain with toe FK. It has no switch and no foot roll.
- Rig Creator human template: with the add-on off, 12 of its 21 IK controls move no deform bone, because its drivers read a property the add-on registers. The add-on-off row therefore times a broken IK rig. The add-on-on row is the one to use; both rows are noisy (spread up to 45 percent).

| Row | Bones / cns / drv | Hops | Dep steps | IK frame ms | x plain | IK whole-rig update ms | x plain | FK frame ms | x plain | FK update ms | x plain | IK frame, controls keyed ms | Arms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Rigify leg | 49 / 50 / 19 | 9 | 20 | 0.242 [0.240-0.251] | 2.36 | 0.174 [0.170-0.181] | 4.02 | 0.232 | 2.29 | 0.166 | 3.80 | 0.108 | - |
| Rigify lightest IK leg | 42 / 40 / 15 | 8 | 17 | 0.196 [0.194-0.199] | 2.20 | 0.134 [0.134-0.141] | 3.60 | 0.192 | 2.16 | 0.134 | 3.55 | 0.080 | - |
| Auto-Rig Pro leg | 85 / 59 / 53 | 7 | 17 | 0.377 [0.370-0.386] | 2.12 | 0.307 [0.299-0.316] | 4.08 | 0.376 | 2.11 | 0.303 | 3.99 | 0.142 | - |
| Auto-Rig Pro lightest leg | 57 / 59 / 53 | 7 | n/a | 0.290 [0.285-0.306] | 2.35 | 0.265 [0.256-0.287] | 5.14 | 0.283 | 2.33 | 0.252 | 4.89 | 0.132 | - |
| CloudRig leg | 53 / 48 / 53 | 7 | 18 | 0.269 [0.267-0.296] | 2.39 | 0.312 [0.308-0.365] | 6.60 | 0.263 | 2.32 | 0.303 | 6.42 | 0.136 | - |
| CloudRig lightest leg | 35 / 30 / 16 | 5 | 10 | 0.154 [0.151-0.156] | 2.08 | 0.189 [0.185-0.192] | 5.74 | 0.150 | 2.01 | 0.184 | 5.51 | 0.065 | - |
| Rig Creator generator leg | 12 / 6 / 0 | 3 | 6 | 0.068 [0.068-0.069] | 2.38 | 0.038 [0.037-0.038] | 2.53 | 0.061 | 2.12 | 0.037 | 2.48 | 0.039 | - |
| Mixamo control rig, leg cut from biped | 29 / 26 / 32 | 5 | 13 | 0.160 [0.156-0.164] | 2.53 | 0.125 [0.122-0.127] | 4.51 | 0.151 | 2.38 | 0.115 | 4.12 | 0.078 | - |
| Mixamo control rig, leg built by the engine | 31 / 28 / 32 | 5 | 13 | 0.164 [0.161-0.166] | 2.43 | 0.125 [0.124-0.126] | 4.26 | 0.160 | 2.38 | 0.115 | 3.94 | 0.079 | - |
| Mixamo leg, 3 hand edits | 31 / 25 / 5 | 3 | 9 | 0.140 [0.139-0.142] | 2.08 | 0.088 [0.087-0.090] | 3.00 | 0.135 | 2.00 | 0.078 | 2.67 | 0.057 | - |
| Own recipe v2 leg (zero drivers) | 22 / 15 / 0 | 4 | 8 | 0.094 [0.094-0.098] | 1.98 | 0.059 [0.058-0.059] | 2.54 | 0.098 | 2.03 | 0.058 | 2.53 | 0.045 | - |
| Own recipe v2 leg (slider drivers) | 22 / 15 / 4 | 4 | 8 | 0.102 [0.100-0.103] | 2.10 | 0.068 [0.067-0.068] | 2.91 | 0.105 | 2.15 | 0.067 | 2.91 | 0.051 | - |
| Rigify light biped | 222 / 209 / 113 | 13 | 30 | 1.331 [1.326-1.373] | 2.80 | 1.105 [1.096-1.147] | 5.65 | 1.297 | 2.73 | 1.121 | 5.69 | 0.652 | same as Rigify |
| Rigify lightest IK biped | 176 / 154 / 66 | 9 | 17 | 0.978 [0.970-1.023] | 2.65 | 0.808 [0.791-0.852] | 5.25 | 0.946 | 2.55 | 0.757 | 4.90 | 0.457 | same as Rigify |
| Auto-Rig Pro light biped | 338 / 256 / 194 | 7 | 17 | 1.536 [1.512-1.562] | 2.07 | 1.319 [1.300-1.356] | 4.14 | 1.537 | 2.07 | 1.320 | 4.15 | 0.555 | differ |
| Auto-Rig Pro lightest biped (no fingers) | 210 / 208 / 184 | 7 | n/a | 1.069 [1.047-1.086] | 2.33 | 0.997 [0.994-1.039] | 5.29 | 1.077 | 2.36 | 1.020 | 5.47 | 0.463 | differ |
| CloudRig light biped | 242 / 208 / 264 | 10 | 20 | 1.300 [1.287-1.327] | 2.50 | 1.502 [1.471-1.544] | 6.91 | 1.299 | 2.48 | 1.512 | 6.91 | 0.626 | same as Rigify |
| CloudRig lightest biped | 160 / 138 / 58 | 8 | 12 | 0.722 [0.708-0.740] | 2.15 | 0.874 [0.846-0.902] | 6.20 | 0.719 | 2.15 | 0.866 | 6.12 | 0.302 | same as Rigify |
| Rig Creator human template, add-on on | 962 / 848 / 250 | 12 | 23 | 7.273 [6.600-7.746] | 3.03 | 4.680 [4.431-6.523] | 4.06 | 7.276 | 2.99 | 4.701 | 4.07 | 3.180 | differ |
| Rig Creator human template, add-on off (IK broken) | 962 / 848 / 250 | 12 | 23 | 7.350 [7.010-8.534] | 3.10 | 5.577 [5.477-6.787] | 4.92 | 8.628 | 3.73 | 7.667 | 6.59 | 3.812 | differ |
| Mixamo control rig biped | 98 / 84 / 100 | 5 | 13 | 0.534 [0.526-0.555] | 2.60 | 0.424 [0.415-0.427] | 4.88 | 0.548 | 2.68 | 0.418 | 4.87 | 0.262 | differ (FK elbows backwards) |
| Mixamo biped, 3 hand edits | 98 / 74 / 16 | 3 | 9 | 0.461 [0.459-0.472] | 2.26 | 0.290 [0.289-0.299] | 3.40 | 0.469 | 2.30 | 0.288 | 3.34 | 0.189 | differ (FK elbows backwards) |
| Own recipe v2 biped (zero drivers) | 74 / 50 / 0 | 4 | 8 | 0.350 [0.345-0.352] | 2.25 | 0.213 [0.210-0.217] | 3.26 | 0.331 | 2.13 | 0.188 | 2.88 | 0.172 | differ |
| Own recipe v2 biped (slider drivers) | 74 / 50 / 14 | 4 | 8 | 0.370 [0.363-0.372] | 2.38 | 0.238 [0.237-0.244] | 3.65 | 0.353 | 2.24 | 0.212 | 3.25 | 0.188 | differ |
| Own recipe production-like biped | 123 / 90 / 22 | 5 | 12 | 0.570 [0.561-0.595] | 2.20 | 0.350 [0.339-0.373] | 3.24 | 0.550 | 2.10 | 0.319 | 2.99 | 0.250 | differ |

Bones, constraints, drivers, hops and dependency steps are copied from the sections above and from the engine reviews (dependency steps of the Rigify lightest rigs and of the Mixamo 3-edit rigs), not recounted. A plain chain costs 0.049 ms (22 bones), 0.104 ms (49), 0.204 ms (98), 0.476 ms (222), 0.741 ms (338) and 2.40 ms (962) per frame step. An empty scene costs 0.0035 ms.

**How large is this?** One frame at 24 fps lasts 41.7 ms. In this setting (armature only, one thread, no drawing) a leg costs at most 0.38 ms (under 1 percent of a frame). A light biped costs 0.19 to 1.54 ms (0.5 to 3.7 percent); with only the controls keyed it plays back at 0.17 to 0.65 ms (0.4 to 1.6 percent). The gap between the cheapest and the dearest light biped is about 1.2 to 1.3 ms (3 percent of a frame) on the update and on the frame step with every bone keyed, and 0.5 ms with only the controls keyed. Only the Rig Creator template is large: 4.7 to 8.6 ms (11 to 21 percent), with face and fingers in 962 bones. Meshes, drawing and other characters come on top and were not part of these rows.

**Reading the table.**
- Absolute cost follows size. The own recipe leg (zero drivers) is the cheapest per bone on the update and on the frame step with every bone keyed. The own biped is the cheapest biped per bone on the update (2.9 microseconds per bone); on the frame step with every bone keyed, the CloudRig lightest biped and the Auto-Rig Pro biped are slightly lower per bone (4.5 against 4.7). The own recipe and the Rig Creator generator leg are the only entries without drivers.
- The frame step with every bone keyed is 2.0 to 2.8 times a plain chain in every row but the Rig Creator template (3.0 to 3.7). This narrow band comes partly from the method: the keys cost the same per bone in rig and chain and compress the ratio.
- The whole-rig update spreads more (2.5 to 6.9 times a plain chain). CloudRig is the highest (5.5 to 6.9), then Rigify (3.6 to 5.7) and Auto-Rig Pro (4.1 to 5.5). The own recipe, the Rig Creator generator leg and the Mixamo 3-edit rigs sit at 2.5 to 3.7.

**Within one rig.** These pairs keep the body and change the rig, so they are the cleanest evidence. Change from the first rig to the second, IK motion, median of the per-round differences, microseconds.

| Pair | Bones | Constraints | Drivers | Hops | Update | Frame step |
|---|---|---|---|---|---|---|
| Rigify leg to lightest | -7 | -10 | -4 | -1 | -40 (-23 %) | -47 (-19 %) |
| Rigify biped to lightest (spine replaced) | -46 | -55 | -47 | -4 | -304 (-28 %) | -353 (-27 %) |
| Auto-Rig Pro leg to lightest (toes only) | -28 | 0 | 0 | 0 | -43 (-14 %) | -85 (-23 %) |
| Auto-Rig Pro biped to lightest (no fingers) | -128 | -48 | -10 | 0 | -317 (-24 %) | -468 (-30 %) |
| CloudRig leg to lightest | -18 | -18 | -37 | -2 | -126 (-40 %) | -116 (-43 %) |
| CloudRig biped to lightest | -82 | -70 | -206 | -2 | -628 (-42 %) | -582 (-45 %) |
| Mixamo leg to 3 hand edits | 0 | -3 | -27 | -2 | -37 (-29 %) | -24 (-15 %) |
| Mixamo biped to 3 hand edits | 0 | -10 | -84 | -2 | -126 (-30 %) | -68 (-13 %) |
| Own leg, zero to slider drivers | 0 | 0 | +4 | 0 | +9 (+16 %) | +6 (+7 %) |
| Own biped, zero to slider drivers | 0 | 0 | +14 | 0 | +27 (+13 %) | +20 (+6 %) |

- One driver adds about 2 microseconds to the update (own pairs: 2.3 and 1.9) and 1.5 to the frame step.
- One bone with nothing on it adds about 1.5 microseconds to the update (Auto-Rig Pro toes), close to a plain chain bone (1.2).
- No pair changes the hop count alone. The cleanest are the Mixamo pairs: same bones, 2 hops fewer. Their drops (37 and 126 microseconds) match what the removed drivers cost at 1.4 to 2.3 microseconds each. Nothing is left over for the hops. A fit over the ten pairs gives about 4 microseconds per constraint, 1.4 per driver, 0.9 per bone and no positive cost per hop (-7 plus or minus 4).

**Across rigs: does the hop count predict the time?** Spearman rank correlation over the rows (IK motion; 24 rows, 12 legs and 12 bipeds; the Rig Creator add-on-on row is left out as a second timing of the add-on-off file; using it instead changes no value by more than 0.03). Brackets are 95 percent bootstrap intervals over rows.

| Predictor | Frame step, time | Frame step, time per bone | Whole-rig update, time | Whole-rig update, time per bone |
|---|---|---|---|---|
| Worst hops | 0.64 [0.28, 0.86] | 0.34 [-0.12, 0.69] | 0.69 [0.34, 0.87] | 0.72 [0.42, 0.85] |
| Dependency steps (22 rows) | 0.63 [0.26, 0.88] | 0.39 [-0.09, 0.76] | 0.66 [0.30, 0.88] | 0.68 [0.37, 0.82] |
| Bones | 0.99 [0.96, 1.00] | n/a | 0.97 [0.89, 0.99] | n/a |
| Constraints | 0.99 [0.95, 1.00] | 0.29 [-0.22, 0.69] | 0.97 [0.88, 0.99] | 0.53 [0.14, 0.79] |
| Drivers | 0.83 [0.59, 0.95] | 0.42 [-0.05, 0.75] | 0.89 [0.69, 0.97] | 0.78 [0.51, 0.92] |
| Constraints plus drivers | 0.95 [0.84, 0.99] | 0.37 [-0.13, 0.75] | 0.96 [0.86, 0.99] | 0.66 [0.32, 0.87] |

- **Total time:** the bone count (and the constraint count, which follows it) predicts it almost perfectly, in every subset tried (0.93 to 1.00).
- **Time per bone, playback:** nothing predicts it well. With every bone keyed, hops reach 0.34 and drivers 0.42, both intervals include zero. With only the controls keyed, hops reach 0.19 and drivers 0.20.
- **Time per bone, whole-rig update (the drag cost):** hops (0.72) and drivers (0.78) both rank with it, but hops and drivers rank with each other (0.77). With the bone count held fixed, drivers keep 0.71 and hops 0.42. With bones and drivers both held fixed, hops keep 0.03; with bones and hops held fixed, drivers keep 0.64. Hops therefore track the drag cost only as far as deep rigs also carry more drivers.
- **Stress tests.** The same picture holds with only the 13 independent files, without the 962-bone template, and with each engine left out in turn: drivers stay ahead of hops once the bone count is held fixed (0.52 to 0.79 against 0.10 to 0.74). On legs alone hops do not reach significance (0.51, interval -0.15 to 0.81). With bones and drivers held fixed, hops keep -0.32 to 0.16 in 11 of 13 subsets; only the bipeds alone (0.53) and the rows without Rigify (0.31) leave something. A bootstrap over engines instead of rows gives -0.67 to 0.42 for that value.
- **Noise.** Within a row the 5 rounds mostly agree to 2 to 12 percent (spread from min to max over median; CloudRig leg update 18 percent); the Rig Creator template shows 9 to 45 percent. Rows closer than about 10 percent can swap rank between rounds. The correlation of hops with time per bone was 0.33 to 0.38 (frame step) and 0.70 to 0.73 (update) in each single round, so round noise does not change the picture. A linear model of time on bones, constraints, drivers and hops fits well (R squared 0.97 to 0.99) but its coefficients flip sign when one engine is left out; with these rows it cannot price a hop.

**What this says about the 4-hop rule.** In single-threaded evaluation the data show no cost of depth itself: the time is set by how many bones, constraints and drivers a rig has, and drivers explain the extra drag cost of deep rigs better than depth does. Lowering hops helped where it removed drivers and constraints (Mixamo, CloudRig), not by itself. The data cannot test the reason the rule was written: with one thread every operation runs one after another, so a long chain costs the same as the same operations side by side. With Blender's default thread count a long serial chain can limit how much of a rig runs in parallel, so depth may matter there; this was not measured. That chain also runs through parent links, which the hop count treats as free.

**Confidence.** The rows are 24, but about 13 independent files; the others are lightened or driver-variant copies of the same rig. The biped arm motions differ. The method sets three limits: one thread, the armature without its mesh, and every bone keyed for the main playback number. The absolute costs are small against a 24 fps frame for every light rig.

**Not measured:** more than one thread, viewport drawing cost, meshes (these rows are the armature alone), Mixamo with corrected FK elbows, the own arm and the heavy bipeds, the other subjects (hand, dog).
