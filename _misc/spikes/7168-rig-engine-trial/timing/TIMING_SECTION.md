## Timing

**What was timed.** The armature alone, one thread, in background mode, after loading each file as it was saved (add-on off, except one extra Rig Creator row with its add-on on). Every bone of the rig is keyed, so a frame change re-evaluates the whole rig. Two numbers per row and per motion (IK and FK):

- **Frame step:** the cost of one frame change during playback.
- **Whole-rig update, posed:** the cost of one full re-evaluation with the control amounts applied. This is the cost while dragging a control.

Each number is the mean of a block of 1000 frame steps (500 updates), median of 5 blocks, with the first block dropped. The whole pass was repeated in 5 rounds. Rows were interleaved, and the row order rotated by 6 positions per round. Each round also timed plain chains of 12 to 962 bones (no constraints, no drivers, every bone keyed) with the same code, so each rig has a plain chain of its own bone count as reference. "x plain" is the rig time divided by the time of that chain in the same round (median over rounds). Rows give the median over the 5 rounds with min and max in brackets. Times are milliseconds per step.

**Same motion?** Legs: yes (foot up 0.15 m, pitch 25, pole 0.1 m sideways, toe 30; FK thigh 30, shin 40, foot 20, toe 30). Bipeds: the arm motions are not the same across engines and were left as configured. Rigify and CloudRig use the same arm motion. Auto-Rig Pro, Rig Creator, the Mixamo control rig and the own recipe key other axes or amounts. In the Mixamo biped the FK elbows bend backwards. No corrected Mixamo config was timed. Compare legs across engines. Compare bipeds only as "arm motions differ".

**Notes on the rows.**
- Lightest rigs were regenerated with the same options the reviewers used and sized against the findings (Rigify 42 and 176 bones, CloudRig 35 and 160, Auto-Rig Pro 57 and 210). Their motion configs lost controls that no longer exist: Rigify lightest leg and biped have no foot spin control. In the Rigify lightest biped the torso, hips, chest, neck and head motions were moved to the plain FK spine bones. The CloudRig lightest biped has no spine IK switch. The Auto-Rig Pro lightest rigs were made with a session-only stand-in for its Limb Options dialog.
- The Mixamo "3 hand edits" rows are the control rig with the parent-switch constraints turned into parent links, the 84 shape drivers removed and the IK foot parented to the shin.
- The own production-like biped has 123 bones with fingers, curl controls, parent switches and a foot bank. Its two driven spine bones got their motion on the torso and chest controls.
- The Rig Creator generator leg is a bare IK chain with toe FK. It has no switch and no foot roll.

| Row | Bones / cns / drv | Hops | Dep steps | IK frame ms | x plain | IK whole-rig update ms | x plain | FK frame ms | x plain | FK update ms | x plain | Arms |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Rigify leg | 49 / 50 / 19 | 9 | 20 | 0.242 [0.240-0.251] | 2.36 | 0.174 [0.170-0.181] | 4.02 | 0.232 | 2.29 | 0.166 | 3.80 | - |
| Rigify lightest IK leg | 42 / 40 / 15 | 8 | 17 | 0.196 [0.194-0.199] | 2.20 | 0.134 [0.134-0.141] | 3.60 | 0.192 | 2.16 | 0.134 | 3.55 | - |
| Auto-Rig Pro leg | 85 / 59 / 53 | 7 | 17 | 0.377 [0.370-0.386] | 2.12 | 0.307 [0.299-0.316] | 4.08 | 0.376 | 2.11 | 0.303 | 3.99 | - |
| Auto-Rig Pro lightest leg | 57 / 59 / 53 | 7 | n/a | 0.290 [0.285-0.306] | 2.35 | 0.265 [0.256-0.287] | 5.14 | 0.283 | 2.33 | 0.252 | 4.89 | - |
| CloudRig leg | 53 / 48 / 53 | 7 | 18 | 0.269 [0.267-0.296] | 2.39 | 0.312 [0.308-0.365] | 6.60 | 0.263 | 2.32 | 0.303 | 6.42 | - |
| CloudRig lightest leg | 35 / 30 / 16 | 5 | 10 | 0.154 [0.151-0.156] | 2.08 | 0.189 [0.185-0.192] | 5.74 | 0.150 | 2.01 | 0.184 | 5.51 | - |
| Rig Creator generator leg | 12 / 6 / 0 | 3 | 6 | 0.068 [0.068-0.069] | 2.38 | 0.038 [0.037-0.038] | 2.53 | 0.061 | 2.12 | 0.037 | 2.48 | - |
| Mixamo control rig, leg cut from biped | 29 / 26 / 32 | 5 | 13 | 0.160 [0.156-0.164] | 2.53 | 0.125 [0.122-0.127] | 4.51 | 0.151 | 2.38 | 0.115 | 4.12 | - |
| Mixamo control rig, leg built by the engine | 31 / 28 / 32 | 5 | 13 | 0.164 [0.161-0.166] | 2.43 | 0.125 [0.124-0.126] | 4.26 | 0.160 | 2.38 | 0.115 | 3.94 | - |
| Mixamo leg, 3 hand edits | 31 / 25 / 5 | 3 | 9 | 0.140 [0.139-0.142] | 2.08 | 0.088 [0.087-0.090] | 3.00 | 0.135 | 2.00 | 0.078 | 2.67 | - |
| Own recipe v2 leg (zero drivers) | 22 / 15 / 0 | 4 | 8 | 0.094 [0.094-0.098] | 1.98 | 0.059 [0.058-0.059] | 2.54 | 0.098 | 2.03 | 0.058 | 2.53 | - |
| Own recipe v2 leg (slider drivers) | 22 / 15 / 4 | 4 | 8 | 0.102 [0.100-0.103] | 2.10 | 0.068 [0.067-0.068] | 2.91 | 0.105 | 2.15 | 0.067 | 2.91 | - |
| Rigify light biped | 222 / 209 / 113 | 13 | 30 | 1.331 [1.326-1.373] | 2.80 | 1.105 [1.096-1.147] | 5.65 | 1.297 | 2.73 | 1.121 | 5.69 | same as Rigify |
| Rigify lightest IK biped | 176 / 154 / 66 | 9 | 17 | 0.978 [0.970-1.023] | 2.65 | 0.808 [0.791-0.852] | 5.25 | 0.946 | 2.55 | 0.757 | 4.90 | same as Rigify |
| Auto-Rig Pro light biped | 338 / 256 / 194 | 7 | 17 | 1.536 [1.512-1.562] | 2.07 | 1.319 [1.300-1.356] | 4.14 | 1.537 | 2.07 | 1.320 | 4.15 | differ |
| Auto-Rig Pro lightest biped (no fingers) | 210 / 208 / 184 | 7 | n/a | 1.069 [1.047-1.086] | 2.33 | 0.997 [0.994-1.039] | 5.29 | 1.077 | 2.36 | 1.020 | 5.47 | differ |
| CloudRig light biped | 242 / 208 / 264 | 10 | 20 | 1.300 [1.287-1.327] | 2.50 | 1.502 [1.471-1.544] | 6.91 | 1.299 | 2.48 | 1.512 | 6.91 | same as Rigify |
| CloudRig lightest biped | 160 / 138 / 58 | 8 | 12 | 0.722 [0.708-0.740] | 2.15 | 0.874 [0.846-0.902] | 6.20 | 0.719 | 2.15 | 0.866 | 6.12 | same as Rigify |
| Rig Creator human template, add-on off | 962 / 848 / 250 | 12 | 23 | 7.350 [7.010-8.534] | 3.10 | 5.577 [5.477-6.787] | 4.92 | 8.628 | 3.73 | 7.667 | 6.59 | differ |
| Rig Creator human template, add-on on | 962 / 848 / 250 | 12 | 23 | 7.273 [6.600-7.746] | 3.03 | 4.680 [4.431-6.523] | 4.06 | 7.276 | 2.99 | 4.701 | 4.07 | differ |
| Mixamo control rig biped | 98 / 84 / 100 | 5 | 13 | 0.534 [0.526-0.555] | 2.60 | 0.424 [0.415-0.427] | 4.88 | 0.548 | 2.68 | 0.418 | 4.87 | differ (FK elbows backwards) |
| Mixamo biped, 3 hand edits | 98 / 74 / 16 | 3 | 9 | 0.461 [0.459-0.472] | 2.26 | 0.290 [0.289-0.299] | 3.40 | 0.469 | 2.30 | 0.288 | 3.34 | differ (FK elbows backwards) |
| Own recipe v2 biped (zero drivers) | 74 / 50 / 0 | 4 | 8 | 0.350 [0.345-0.352] | 2.25 | 0.213 [0.210-0.217] | 3.26 | 0.331 | 2.13 | 0.188 | 2.88 | differ |
| Own recipe v2 biped (slider drivers) | 74 / 50 / 14 | 4 | 8 | 0.370 [0.363-0.372] | 2.38 | 0.238 [0.237-0.244] | 3.65 | 0.353 | 2.24 | 0.212 | 3.25 | differ |
| Own recipe production-like biped | 123 / 90 / 22 | 5 | 12 | 0.570 [0.561-0.595] | 2.20 | 0.350 [0.339-0.373] | 3.24 | 0.550 | 2.10 | 0.319 | 2.99 | differ |

Bones, constraints, drivers, hops and dependency steps are copied from the sections above, not recounted. A plain chain costs 0.049 ms (22 bones), 0.104 ms (49), 0.204 ms (98), 0.476 ms (222), 0.741 ms (338) and 2.40 ms (962) per frame step. An empty scene costs 0.0035 ms.

**Reading the table.**
- Absolute cost is small for a leg (0.04 to 0.31 ms) and for a light biped (0.2 to 1.5 ms). Only the Rig Creator template is large (4 to 9 ms, 962 bones). The own recipe is the cheapest per bone. It is also the only entry without drivers.
- The frame step is about twice a plain chain of the same bone count in nearly every row (2.0 to 2.8). Hops range from 3 to 13 across those rows. Only the Rig Creator template is higher (3.0 to 3.7).
- The whole-rig update shows more spread (2.5 to 6.9 times a plain chain). CloudRig is the highest (5.5 to 6.9) with 5 to 10 hops. Auto-Rig Pro with 7 hops sits at 4.1 to 5.5. Rigify with 8 to 13 hops sits at 3.6 to 5.7.
- Removing drivers and hops by hand lowered the Mixamo whole-rig update from 4.9 to 3.4 times a plain chain on the biped. Dropping Rigify's hops from 13 to 9 and drivers from 113 to 66 lowered it from 5.65 to 5.25. CloudRig's lightest biped (8 hops, 58 drivers) is 6.2 against 6.9 as built (10 hops, 264 drivers).

**Does the hop count predict the time?** Spearman rank correlation over the rows (IK motion; 24 rows, 12 legs and 12 bipeds; the Rig Creator add-on-on row is left out as a copy of the add-off row). The brackets are 95 percent bootstrap intervals over rows.

| Predictor | Frame step, time | Frame step, time per bone | Whole-rig update, time | Whole-rig update, time per bone |
|---|---|---|---|---|
| Worst hops | 0.64 [0.28, 0.86] | 0.34 [-0.12, 0.69] | 0.69 [0.34, 0.87] | 0.72 [0.42, 0.85] |
| Dependency steps (22 rows) | 0.63 [0.26, 0.88] | 0.39 [-0.09, 0.76] | 0.66 [0.30, 0.88] | 0.68 [0.37, 0.82] |
| Bones | 0.99 [0.96, 1.00] | n/a | 0.97 [0.89, 0.99] | n/a |
| Constraints | 0.99 [0.95, 1.00] | 0.29 [-0.22, 0.69] | 0.97 [0.88, 0.99] | 0.53 [0.14, 0.79] |
| Drivers | 0.83 [0.59, 0.95] | 0.42 [-0.05, 0.75] | 0.89 [0.69, 0.97] | 0.78 [0.51, 0.92] |
| Constraints plus drivers | 0.95 [0.84, 0.99] | 0.37 [-0.13, 0.75] | 0.96 [0.86, 0.99] | 0.66 [0.32, 0.87] |

- **Total time:** the bone count (and the constraint count, which follows it) predicts it almost perfectly. Hops and dependency steps add little: with the bone count held fixed, the rank correlation of hops with time is 0.21 (frame step) and 0.42 (update).
- **Time per bone, frame step:** nothing predicts it well. Hops reach 0.34 and the interval includes zero. Drivers reach 0.42 and the interval includes zero.
- **Time per bone, whole-rig update (the drag cost):** hops (0.72) and dependency steps (0.68) do carry information. Drivers do better (0.78), and with the bone count held fixed drivers keep 0.71 against 0.42 for hops. Rigs with many hops also have many drivers, so these two cannot be separated well with these rows.
- **Confidence.** The best statement the data allow is that hops predict the drag cost per bone moderately and the playback cost per bone weakly, and that drivers are at least as good a predictor as hops. The limits are the sample and the mix, not the noise. There are 24 rows but about 13 independent files, the others are lightened or driver-variant copies of the same rig. Within a row the 5 rounds mostly agree to 2 to 12 percent (spread from min to max over median; CloudRig leg update 18 percent), and the Rig Creator template shows 9 to 45 percent. The rank order of rows closer than about 10 percent in time can swap between rounds. The correlation of hops with time per bone was 0.33 to 0.38 in each single round, so round noise does not change the picture. Within the 13 independent files the results are the same (hops with update time per bone 0.71, drivers 0.84). The arm motions of the bipeds differ, so the biped rows carry a motion difference as well.
- **Not measured:** viewport drawing cost, meshes (these rows are the armature alone), Mixamo with corrected FK elbows, the own arm and the heavy bipeds, the other subjects (hand, dog).
