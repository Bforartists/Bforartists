# Independent check of the timing pass (rig engine trial, #7168)

Analysis only. Nothing was re-timed. All numbers below were recomputed from `raw/r<k>__<row>.json` (5 rounds, 25 rows,
plus the plain chains) with the scripts in this folder: `recompute.py` (table, correlations, stress tests, pairs,
linear model), `pairs_fit.py` (unit costs from the pairs, per-bone ranking), `cluster_boot.py` (bootstrap over engines).
Their printed output is in `recompute_out.txt`, `pairs_fit_out.txt`, `cluster_boot_out.txt`.

## Verdict

- The numbers are right. Every cell of the results table (25 rows, medians, min-max, ratios) matches the raw files.
  Every correlation and partial correlation in the text reproduces to two decimals. The bootstrap intervals agree
  within about 0.05 (different random draws).
- The method has three biases that the text does not state: every bone is keyed (inflates playback cost of rigs with
  many inert bones and compresses the frame-step ratios), "x plain" is just time per bone rescaled and is pulled down
  by bones nothing depends on, and one thread cannot show a cost of depth by construction.
- The Rig Creator add-on-off row times a broken IK rig (12 of its 21 IK controls move no deform bone). It is used as
  the Rig Creator point in the correlations. Swapping in the add-on-on row changes no correlation by more than 0.03.
- The conclusion "hops are a moderate to weak signal" is too generous. Hops track the drag cost per bone only as far
  as deep rigs also carry more drivers. With bone count and driver count both held fixed, hops add nothing
  (rank partial 0.03; over engines -0.67 to 0.42). The within-rig pairs show no positive cost per hop.
- The text never relates the times to a frame budget. A light biped costs 0.5 to 3.7 percent of a 24 fps frame
  (41.7 ms) in this setting.

## 1. Table recomputed

0 mismatches in the table (all 25 rows, all 12 numeric columns, ratios as median over rounds of the same-round chain).
Ratio of medians instead of median of ratios moves some ratios by up to 0.14 (Rig Creator FK frame 3.59 against 3.73);
the method stated in the text (median of per-round ratios) is the one used.

Mismatches in the prose:

| Claim in the text | Data | Fix |
|---|---|---|
| Leg cost 0.04 to 0.31 ms | 0.037 to 0.377 ms (Auto-Rig Pro leg frame step 0.377) | 0.04 to 0.38 ms |
| "The own recipe is the cheapest per bone" | True for the drag (update) cost and for the leg frame step. On the biped frame step the CloudRig lightest biped (4.51 us per bone) and the Auto-Rig Pro biped (4.55) are below the own biped (4.73) | qualify |
| "It is also the only entry without drivers" | The Rig Creator generator leg has 0 drivers too | correct |
| "The correlation of hops with time per bone was 0.33 to 0.38 in each single round" | True for the frame step. For the update it is 0.70 to 0.73 | say which |
| Plain chain 0.104 ms (49 bones) | 0.1035 | fine (rounding) |

All other prose numbers check: ratio ranges (2.0 to 2.8, 3.0 to 3.7, 2.5 to 6.9, CloudRig 5.5 to 6.9, Auto-Rig Pro 4.1 to 5.5,
Rigify 3.6 to 5.7), the pair figures (Mixamo 4.9 to 3.4, Rigify 5.65 to 5.25, CloudRig 6.9 to 6.2), round spreads
(2 to 12 percent, CloudRig leg update 18, Rig Creator 9 to 45), partials (0.21, 0.42, 0.71), 13-file values (0.71, 0.84).

Runs repeated once because the 200-bone reference drifted over 10 percent: round 1 Mixamo 3-edit leg (10.9), round 4
CloudRig lightest biped (11.8), round 5 Rig Creator add-on on (15.0). The repeat was kept. The text does not say so.
Round 1 was split over two runner starts (one config fix). All return codes 0, all runs single-threaded (recorded).

## 2. Size and depth figures

| Row | Figure used | Source | Timed file is the described file? |
|---|---|---|---|
| As-built Rigify, Auto-Rig Pro, CloudRig, Mixamo, own | findings section 4 | findings | yes (split files, own blends) |
| CloudRig as-built dep steps 18 / 20 | tester's | findings section 4 note | yes, but tester only |
| Rig Creator template, generator leg | tester's | findings section 4 | yes, not re-checked |
| Rigify lightest leg / biped 42/40/15/8, 176/154/66/9; dep steps 17 / 17 | findings section 5; dep steps from the Rigify review table (D1 max), not in the findings | regenerated for timing with the reviewer's settings. Not recounted. Consistent: the controls move 4 and 27 deform bones, as the reviewer's 4 and 27 |
| Auto-Rig Pro lightest 57/59/53/7, 210/208/184/7 | findings section 5 | regenerated; the generation log records exactly these counts |
| CloudRig lightest 35/30/16/5, 160/138/58/8; dep steps 10 / 12 | findings sections 4 and 5 | byte-identical to the reviewer's step files (foot roll off; single-axis joint off). Yes |
| Mixamo 3 hand edits, leg 31/25/5/3, biped 98/74/16/3, dep steps 9 | Mixamo review section 3 table (leg dep steps 9 and biped 3-edit figures are there, not in findings section 5, which gives dep steps 9 only for the 2-edit 4-hop state) | edit log records 31/25/5 and 98/74/16. Yes |
| Own production-like biped 123/90/22/5, dep steps 12 | findings section 10 | yes |
| Rig Creator template, add-on off | as above | same file, but evaluated without the add-on its IK is broken: 12 of 21 IK controls move nothing |

Action: the findings document should carry the dep steps of the Rigify lightest rigs (17 / 17) and of the Mixamo
3-edit rigs (9) if the timing section says "copied from the sections above".

## 3. Is "x plain" a fair normaliser?

What the code does:
- Plain chain: n bones in one parented, connected chain, no constraints, no drivers. Every bone keyed (location,
  rotation, scale) on frames 1 and 21, each bone turned 8 deg at 21. Frame step cycles frames 1 to 20.
- Rig row: also every bone keyed, mechanism, reference and deform bones included, the config motion on top.
  So both sides pay the same per-bone F-curve cost.
- The plain chain is linear in n: 2.47 us per bone (frame step) and 1.18 us per bone (update), intercept near zero.
  "x plain" is therefore time per bone divided by a constant. It adds nothing that time per bone does not.

Biases:
- **Compression of the frame step.** About 1.3 us per bone of the chain's 2.47 is animation and frame change, the
  same in numerator and denominator. That pulls every frame-step ratio towards 1. A rig with update ratio 6.9
  (CloudRig) shows 2.5 on the frame step. "Frame step about twice a plain chain in nearly every row, whatever the
  hops" is partly this artefact.
- **Inert bones dilute.** A bone nothing depends on costs about one plain bone, so it lowers time per bone and the
  ratio. Auto-Rig Pro keeps reference bones: removing toes or fingers (fewer inert bones) raised the update ratio
  from 4.08 to 5.14 (leg) and 4.14 to 5.29 (biped) while the absolute cost fell 14 and 24 percent.
- **Keying every bone is not real use.** Animators key controls. Blender then re-evaluates only what depends on the
  keyed channels. The raw files hold that number too (config keyed): light bipeds 0.17 to 0.65 ms against 0.35 to 1.54
  with every bone keyed. Keying every bone inflates the playback cost of rigs with many inert bones (Auto-Rig Pro
  reference bones, Rig Creator base bones) and makes drivers that read only an unkeyed property look cheap on the
  frame step (they are not re-run). On the controls-keyed frame step nothing predicts the cost per bone: hops 0.19,
  drivers 0.20, constraints 0.05 (24 rows); with bones fixed hops 0.17, drivers 0.20.
- The whole-rig update tags the whole rig, with no animation. That is close to the real drag (the harness's own
  drag step is within 0 to 20 percent of it) and is the fairer of the two measures.

## 4. Correlations and stress tests

Recomputed: all published values reproduce. Added: partials with two controls, and a bootstrap over engines.

IK motion, whole-rig update unless marked. tpb = time per bone. "| b" = bone count held fixed (rank partial).
"| b,d" = bones and drivers held fixed. Brackets: 95 percent bootstrap over rows.

| Subset | n | bones vs time (frame / update) | hops vs tpb | drivers vs tpb | hops \| b | drivers \| b | hops \| b,d | drivers \| b,hops | hops vs tpb, frame | drivers vs tpb, frame |
|---|---|---|---|---|---|---|---|---|---|---|
| All rows | 24 | 0.99 / 0.97 | 0.72 [0.44, 0.86] | 0.78 [0.53, 0.92] | 0.42 | 0.71 | 0.03 | 0.64 | 0.34 | 0.42 |
| All, Rig Creator add-on on | 24 | 0.99 / 0.97 | 0.70 | 0.76 | 0.42 | 0.71 | 0.03 | 0.64 | 0.34 | 0.42 |
| 13 independent files | 13 | 0.99 / 0.97 | 0.71 [0.28, 0.85] | 0.84 [0.49, 0.97] | 0.39 | 0.70 | 0.03 | 0.63 | 0.33 | 0.35 |
| Legs only | 12 | 0.95 / 0.93 | 0.51 [-0.15, 0.81] | 0.81 [0.37, 0.98] | 0.10 | 0.52 | 0.13 | 0.52 | 0.04 | 0.23 |
| Bipeds only | 12 | 0.99 / 0.97 | 0.84 [0.51, 0.94] | 0.76 [0.27, 0.95] | 0.38 | 0.72 | 0.53 | 0.77 | 0.56 | 0.43 |
| Without the 962-bone template | 23 | 0.99 / 0.97 | 0.69 [0.40, 0.85] | 0.76 [0.46, 0.90] | 0.42 | 0.71 | 0.03 | 0.63 | 0.25 | 0.34 |
| Without driver variants and Rig Creator | 20 | 0.99 / 0.97 | 0.61 [0.19, 0.83] | 0.71 [0.32, 0.92] | 0.32 | 0.68 | 0.05 | 0.63 | 0.40 | 0.50 |
| Without Rigify | 20 | 0.99 / 0.96 | 0.81 [0.59, 0.92] | 0.77 [0.47, 0.92] | 0.74 | 0.79 | 0.31 | 0.49 | 0.18 | 0.32 |
| Without Auto-Rig Pro | 20 | 0.99 / 0.98 | 0.75 [0.50, 0.87] | 0.81 [0.57, 0.94] | 0.36 | 0.64 | -0.08 | 0.57 | 0.42 | 0.54 |
| Without CloudRig | 20 | 1.00 / 0.98 | 0.74 [0.47, 0.88] | 0.85 [0.64, 0.95] | 0.52 | 0.78 | 0.16 | 0.69 | 0.37 | 0.41 |
| Without Rig Creator | 22 | 0.99 / 0.97 | 0.67 [0.33, 0.85] | 0.75 [0.45, 0.91] | 0.41 | 0.71 | 0.03 | 0.64 | 0.39 | 0.49 |
| Without Mixamo | 19 | 1.00 / 0.97 | 0.67 [0.30, 0.85] | 0.77 [0.45, 0.93] | 0.25 | 0.72 | -0.32 | 0.74 | 0.43 | 0.39 |
| Without own recipe | 19 | 0.99 / 0.97 | 0.56 [0.10, 0.83] | 0.69 [0.26, 0.92] | 0.20 | 0.62 | 0.13 | 0.61 | 0.28 | 0.34 |
| All rows, bootstrap over engines | 24 | | [0.23, 0.88] | [0.46, 0.91] | [-0.26, 0.78] | [0.43, 0.87] | [-0.67, 0.42] | [0.41, 0.84] | | |

Hops and drivers correlate 0.64 to 0.89 across these subsets.

Does the conclusion survive?
- "Bone count predicts total time": yes, every cut (0.93 to 1.00).
- "Drivers predict the per-bone drag cost at least as well as hops": yes once bones are held fixed. Drivers 0.52 to
  0.79 against hops 0.10 to 0.74, drivers ahead in every cut. With the other one also fixed: drivers 0.49 to 0.77,
  hops -0.32 to 0.53. On the raw ranks hops are ahead in two cuts (bipeds only 0.84 against 0.76; without Rigify
  0.81 against 0.77).
- "Hops are a moderate to weak signal": only for the raw rank. On legs only the interval includes zero. With bones
  and drivers fixed, hops carry nothing in 11 of 13 cuts (-0.32 to 0.16); only bipeds only (0.53) and without Rigify
  (0.31) leave something, and over engines the interval is -0.67 to 0.42. The rows cannot fully separate hops from
  drivers; what they show is consistent with no own effect of hops.

## 5. Within-rig pairs

Change from the first to the second rig. Time change: median of the five per-round differences, IK motion, in
microseconds (us); percent of the first rig.

| Pair | bones | cns | drv | hops | dep steps | update us | frame step us | what else changed |
|---|---|---|---|---|---|---|---|---|
| Rigify leg to lightest | -7 | -10 | -4 | -1 | -3 | -40 (-23 %) | -47 (-19 %) | foot spin control gone |
| Rigify biped to lightest | -46 | -55 | -47 | -4 | -13 | -304 (-28 %) | -353 (-27 %) | spine replaced; spine motion moved to FK bones |
| Auto-Rig Pro leg to lightest | -28 | 0 | 0 | 0 | n/a | -43 (-14 %) | -85 (-23 %) | only toe bones (no constraints, no drivers) |
| Auto-Rig Pro biped to lightest | -128 | -48 | -10 | 0 | n/a | -317 (-24 %) | -468 (-30 %) | fingers gone |
| CloudRig leg to lightest | -18 | -18 | -37 | -2 | -8 | -126 (-40 %) | -116 (-43 %) | |
| CloudRig biped to lightest | -82 | -70 | -206 | -2 | -8 | -628 (-42 %) | -582 (-45 %) | no spine IK switch |
| Mixamo leg (engine-made) to 3 edits | 0 | -3 | -27 | -2 | -4 | -37 (-29 %) | -24 (-15 %) | |
| Mixamo biped to 3 edits | 0 | -10 | -84 | -2 | -4 | -126 (-30 %) | -68 (-13 %) | |
| Own leg, zero to slider drivers | 0 | 0 | +4 | 0 | 0 | +9 (+16 %) | +6 (+7 %) | |
| Own biped, zero to slider drivers | 0 | 0 | +14 | 0 | 0 | +27 (+13 %) | +20 (+6 %) | |
| Own biped (sliders) to production-like | +49 | +40 | +8 | +1 | +4 | +108 (+45 %) | +201 (+54 %) | fingers, switches, curl; motion moved |
| Rig Creator template, add-on off to on | 0 | 0 | 0 | 0 | 0 | -1112 [-2342, +946] | -585 [-1007, +351] | off = broken IK; noisy |

What the pairs alone say (IK, whole-rig update):
- One driver: 2.3 and 1.9 us (own pairs, nothing else changed). Frame step 1.5 us.
- One bone with nothing on it: 1.5 us (Auto-Rig Pro toes; frame step 3.0 us). A plain chain bone costs 1.18 us (2.47).
- One constraint: no clean pair. A least-squares fit over the 10 rig-changing pairs gives 4.0 +- 0.5 us per
  constraint, 1.36 +- 0.09 per driver, 0.9 +- 0.2 per bone, and **-7.2 +- 3.7 us per hop**. Without a hop term the
  fit is almost as good (residual 10.7 us against 8.3). 10 pairs, 4 unknowns, constraint types differ: rough.
- One hop: no pair changes hops alone. The cleanest are the Mixamo pairs (bones unchanged, 2 hops removed). Their
  drops (37 and 126 us) are what 27 and 84 drivers cost at 1.4 to 2.3 us each (38 to 62, 118 to 193 us). Nothing is
  left for the two hops or the removed constraints. The pairs show no positive cost of depth.

Linear model across rows (time against bones, constraints, drivers, hops): R squared 0.97 to 0.99, but the
coefficients are meaningless. Bones and constraints are almost the same variable (variance inflation 50 and 66).
The hop coefficient is -63 to +43 us depending on which engine is left out; leave-one-row-out -4 to +25 us; bootstrap
-23 to +38 us. Signs flip (constraints +2 to +19 us, bones -8 to +3 us). The 962-bone row sets most of the fit.
Only the driver coefficient without the template (1.8 +- 0.5 us) agrees with the pairs.
A per-bone model (us per bone against drivers per bone, constraints per bone, hops) leaves a small hop term:
0.19 +- 0.07 us per bone per hop (0.11 to 0.32 when one engine is left out; 0.02 +- 0.18 on legs only). This is a
cross-rig effect that the within-rig pairs do not show; it is most likely the engine style (deep rigs carry more
work per bone), not depth.

## 6. Could the method hide a depth effect?

Measured facts first:
- All runs single-threaded (`-t 1`, recorded in every raw file). Armature alone (meshes are timed but not reported).
  Every bone keyed for the frame step. Background mode, no drawing.

Reasoning, not measured:
- **One thread.** With one thread Blender's dependency graph runs every operation one after another. The time is the
  sum of the operations, whatever their order. A chain of 8 constraints costs the same as 8 constraints side by
  side. So this test cannot show a cost of depth itself; it can only show that deep rigs have more or heavier
  operations. That is what the correlations found.
- **Several threads (Blender's default).** The graph starts an operation as soon as its inputs are done, on any free
  thread. Wall time is then at least the larger of (total work / threads) and the longest serial chain (critical
  path). Independent limbs can run side by side; a deep chain cannot be spread. So depth can matter more with
  threads. Two limits to that: (a) armature operations take about 1 to 5 us, close to the cost of handing a task to
  another thread, so a light rig may gain little from threads at all; (b) the serial chain also runs through parent
  links (a child bone waits for its parent), which the hop rule counts as free. The quantity that would predict
  multi-threaded latency is the critical path of the graph with parents included, not hops.
- Rough size, if each serial step costs one task hand-off of 2 to 5 us: Rigify biped (30 dep steps) 60 to 150 us of
  unavoidable serial time, own biped (8) 16 to 40 us. Against 1.1 ms and 0.21 ms single-threaded. Plausible but
  unmeasured.
- **Several characters.** With many rigs in a scene, threads take whole rigs side by side and total work dominates.
  Depth matters most for one hero character while dragging.
- **Without mesh.** Mesh deformation waits for the whole pose and does not depend on depth. It adds a constant per
  character and dilutes rig differences. With threads it runs well in parallel over vertices, so the rig's serial
  part sits in front of it. Measured here (frame step, armature modifier only): 138 to 666 vertex meshes +0.01 to +0.09 ms (Rig Creator
  template +0.14 to +0.22 ms, inside its noise); 4466 vertices (own production-like biped) +0.20 ms.
- **Every bone keyed.** Forces every bone to re-evaluate on a frame change, which real use does not; see section 3.
- **Background mode.** No bone drawing, no overlays, no custom shapes. For rigs with hundreds of visible controls the
  drawing cost may be larger than the evaluation. Not measured.

## 7. Wording

- No local paths, no mention of how the work was produced. Pass.
- Claims more than the data: "hops predict the drag cost per bone moderately"; "Rigs with many hops also have many
  drivers, so these two cannot be separated well" (true, but with two controls the data point to drivers, not
  hops); "the limits are the sample and the mix, not the noise" (also the method: one thread).
- Absolute scale missing. Light biped 0.19 to 1.54 ms = 0.5 to 3.7 percent of a 24 fps frame (41.7 ms). Legs at
  most 0.38 ms (0.9 percent). Rig Creator template 4.7 to 8.6 ms (11 to 21 percent). With only controls keyed, light
  bipeds play back at 0.17 to 0.65 ms (0.4 to 1.6 percent).
- The Rig Creator add-on-off row should not be the headline Rig Creator row.

## Corrected timing section

See the final report of this check (between the BEGIN and END lines); it is also saved as `TIMING_SECTION_corrected.md`
in this folder.

## What a follow-up measurement needs

1. A depth sweep with everything else fixed: e.g. 64 bones each with one Copy Transforms, arranged as 1 chain of 64,
   2 of 32, 4 of 16, 8 of 8, 64 of 1; all parented to one root (same parent depth). Same constraint count and type,
   same drivers. Repeat with an IK limb and with driver-linked chains.
2. Thread counts 1, 2, 4 and the default, same file, same process order. A depth effect shows as a difference between
   arrangements that grows with threads.
3. Real rigs with hops raised or lowered by inserting or removing pass-through Copy Transforms bones while the
   constraint and driver counts are held by inert dummy constraints (own recipe 4 vs 6 vs 8 hops).
4. Controls-only keying for playback, whole-rig update for drag, and a realistic mesh (20k to 50k vertices, subdivision
   off) alongside the armature-only number; one hero character and a scene of several.
5. Optional: Blender's depsgraph timing debug output to read the critical path, and a short windowed playback test
   (frames per second with drawing) if a window is allowed.
