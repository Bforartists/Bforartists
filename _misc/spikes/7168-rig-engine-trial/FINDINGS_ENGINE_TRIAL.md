# Rig engine trial: findings (tracker task #7168, feeds #7167)

Status: research round finished. Every engine had a reviewer, but not every figure was re-run. Figures that rest on the tester alone are marked "tester" where used: Rig Creator's depth, sizes, configurations, the "12 of 21 controls" count and its licence lines; the plain-Blender checks of Rigify and Auto-Rig Pro; CloudRig's as-built depsgraph steps. Timings are in section 3a.
Every number here is the reviewer's number where a reviewer re-ran the test. Where the tester's claim was withdrawn or changed, it is listed in section 13 and not used elsewhere.
Where each figure comes from: `SOURCES.md` in the same folder.
Build used for all runs: Bforartists 5.3.0 (Blender 5.4.0 Alpha core), background mode, scripts in files not auto-run. The harness runs were single-threaded; the own recipe's behaviour tests and the review probes set no thread count (the timing pass in section 3a ran single-threaded). Plain Blender: a 5.4.0 Alpha daily build.

## 1. Terms

- **Hop.** One link in a chain of dependencies that a rig builder adds. A constraint, an IK chain or a driver that makes one bone follow another bone is one hop. A parent link is free (0 hops). Bones inside an IK chain depend on the IK target and the pole. A driver that only reads a custom property is one hop to a leaf (the chain ends there). The count for a deform bone is the longest such chain behind it. The goal in #7168 is at most 4. Tables give max (median) and how many deform bones are over 4.
- **Hops with B-Bone handles counted.** Bendy-bone handle links are not hops in the rule above, but they are a real serial dependency. Where this matters it is shown as "+handles".
- **Depsgraph serial steps.** Blender's own dependency graph, read from the file. The longest run of constraint, IK-solver and driver operations that must finish one after another before a deform bone is done. It is always at least as large as the hop count, because it also counts constraint stacks on bones reached through a parent.
- **Deform bone.** A bone that moves the mesh (it has vertex groups on the mesh).
- **Control bone.** A bone the animator moves.
- **Mechanism bone.** A helper bone that neither deforms nor is moved by hand (IK helpers, roll pivots, parent-switch helpers, stretch helpers).
- **Metarig.** The simple source armature Rigify and CloudRig read to generate a rig. Auto-Rig Pro's counterpart is its **reference bones**, which stay inside the rig; the Rig Creator template refits to `base_*` fitting bones. The own recipe is built from **landmarks**: joint positions (here those of the Rigify rig of the same subject).
- **Switch.** A custom property that selects IK or FK, or a parent. "Keyed" means it has keys in the action; "only set" means it has a value and no key.
- **Action slot.** The part of an action that a given object reads its keys from (Blender 4.4 and later).
- **Rebuild.** Running the generator again after the source changed (a bone moved or lengthened, renamed, added), on a rig that already holds animation. "Rebuild keeps animation" means: the same keys still drive the same controls, switch states are kept, the pose after the rebuild equals the pose before it, and the animation is still in the file after save and reload.
- **Wrapper.** Our own code that runs around the engine's own rebuild button. It records what must survive, lets the button run, then puts it back.
- **Snap.** Copying the pose of one mode onto the controls of the other (IK to FK, FK to IK) so that switching the mode does not make the limb jump.
- **The four options of #7168, in the issue's own words:**
  1. "Our own light part recipes, kept as plain data."
  2. "Rigify."
  3. "CloudRig."
  4. "Our placement and handling on top of an existing engine, with our own recipes only where the light rig rule needs them."
- **The light rig rule of #7168:** "mostly bones and constraints, few or no drivers, no more than four levels of dependency deep, and no script in the file." Also asked: "does the result work with no script in the file, and does Rebuild keep animation."

## 2. Short answer

- **Depth.** No engine gets an IK limb down to 4 hops with its own options. Lightest IK leg by options: Rigify 8, CloudRig 5, Auto-Rig Pro 7. Lightest IK biped: Rigify 9 (only with Rigify's spine and neck replaced by plain FK chains; 12 with its own spine), CloudRig 8, Auto-Rig Pro 7. Auto-Rig Pro's lightest leg and biped were made with a session-only stand-in, because its Limb Options dialog fails on this build; as built it is also 7. Rigify reaches 4 or less only as an FK-only rig (leg 2, biped 4, no IK). The Mixamo add-on's control rig reaches 5 as built, and 3 only with three hand edits that every press of its buttons undoes. Rig Creator's generator chains are shallow (leg 3, dog 5) but are bare. Own recipe: 4 for the light leg and the light biped; 5 measured once a foot parent switch, tweaks, or a heavy body with fingers and switches are added; 5 to 6 estimated for a full production body.
- **Weight.** One leg: Rigify 49 bones, 50 constraints, 19 drivers; Auto-Rig Pro 85, 59, 53; CloudRig 53, 48, 53; own recipe 22, 15, 0. Light biped: Rigify 222 bones; Auto-Rig Pro 338; CloudRig 242; the Mixamo add-on's control rig 98; own recipe 74. The contents differ, so these counts are not like for like: Auto-Rig Pro's include its reference bones (leg 21 of 85, biped 65 of 338) and, on the leg, its toe chains; the Rigify and CloudRig legs carry stretch, tweak and parent-switch parts the own leg does not have; on the biped only Auto-Rig Pro has fingers (section 4).
- **Rebuild.** No engine's own button keeps animation in the full sense. Rigify's Generate and the Mixamo add-on's strip-and-press drop the action and reset the switches. CloudRig keeps only the active action, with switches keyed. Auto-Rig Pro's Match to Rig keeps animation because it only moves existing bones; its structural dialog fails on this build. Rig Creator's template keeps the action but can corrupt the rig depending on the frame it is pressed on (9.08 mm at frame 21, 0.006 mm at frame 1), and pressing its chain generator again adds a second set of controls (12 to 20 bones). Our own builder deletes every action.
- **Wrappers work.** A wrapper of ours around the engine's own button restored the animation exactly (0.0 to 0.012 mm) on Rigify, CloudRig, the Mixamo add-on's control rig and Rig Creator, and a 70-line in-place wrapper on the own recipe (IK frames 0.0 mm; the edited knee moves 42.5 mm and the FK frame 29 mm as the edit itself; renamed bones not tested). They share two needs: a way to tell which source bone is which after an edit (persistent bone IDs or a naming rule), and a saved record of what the generator wrote, so user edits can be told apart. For Rigify the rename mapping is a heuristic on Rigify's naming rule: two earlier versions failed silently (126.9 mm; 56.6 mm).
- **What no wrapper restores.** Weights after a proportion change (no engine re-skins), changes that rename or merge deform bones, changes that turn a control around, and a spine-count change.
- **Without the add-on.** Every rig except the Rig Creator template evaluates the same with the add-on off (0.0 mm, 0.0 deg). The Rig Creator template is 254.6 mm off in an IK pose, because its drivers read a property group the add-on registers. Snapping, panels and operators exist only with the add-on or the UI script in the file. Snapping can be written without add-on code (measured on two rigs).
- **Python-free drivers.** In all six entries no driver needs Python. Rigify, CloudRig, Auto-Rig Pro and the Mixamo add-on's rig all pass with scripts off. Many drivers in several engines only shape bendy bones or scale control shapes.
- **Silent failures exist in every engine.** Each has at least one case where the button reports success and the rig is wrong (section 8).
- **Own recipe.** Holds as a fair option 1 for one leg, one arm and a light biped. Its "better than Rigify at snapping" claim is withdrawn. Two new defects: no foot bank, and the forearm twist breaks when the wrist is bent. Production parts push it to 5 to 6 hops.
- **Licence.** All add-on code is GPL. Auto-Rig Pro and Rig Creator are sold; Auto-Rig Pro's limb-template file is marked "Royalty Free" and its files "cannot be freely redistributed and sold"; whether it may be bundled with Bforartists is a legal question these tests do not settle. Not legal advice.
- **Timing.** Armature alone, one thread: the time follows the number of bones, constraints and drivers, not the depth. Every light biped costs 0.2 to 1.5 ms, which is 0.5 to 3.7 percent of a frame at 24 fps. With bones and drivers held fixed, hops show no cost of their own. With several threads, plain constraint and driver depth of 4 to 16 levels costs next to nothing, and there is no knee at 4 levels. What costs is heavy work in series: IK limbs chained through their targets lose their parallel speed-up, about one IK solve per link (sections 3a and 3b).

## 3. Test set and method

**Files.** The same subjects, rigged by each engine, split into one small file per rig. This study used four subjects per engine where they exist: a single leg, the light biped, a realistic hand with an arm stub, and a quadruped dog.

| Entry | Files used | Note |
|---|---|---|
| Rigify 0.6.10 (bundled) | leg, light biped, hand, dog | |
| Auto-Rig Pro 3.72.37 (paid) | leg, light biped, hand, dog | reference bones stay inside the rig |
| CloudRig 2.2.34 | leg, light biped, hand, dog | |
| Rig Creator 1.5.3 (paid) | leg, hand, dog (generator chains); light biped (human template) | two different things, never added together |
| The Mixamo add-on's control rig 1.2.3 | light biped, heavy biped, a left leg cut from the light biped, and a single left leg built by the engine from a 6-bone skeleton | no leg, hand or dog file exists; humans only |
| Own recipe, version 2 | leg, arm, light biped built from the Rigify landmarks | extra parts built for cost experiments |

**What the harness measures** (version 2, one fixed script, no engine names in it):
- A. Size: bones, deform bones, bendy bones, constraints by type, drivers, custom properties, collections, widgets, text blocks.
- B. Depth: hops with parents free, deform bones over 4, Blender's depsgraph serial steps, evaluation-order length, cycles.
- D. One verdict per driver: works without scripts, needs Python, broken (unresolved input, invalid, driven property missing), no response, untestable.
- E. Pose survives save and reload. F. Same file in plain Blender.
- C. Cost (timing). Reported in section 3a, from a separate sequential timing pass. The own recipe's harness runs did not include it.

**What was added per engine, by hand:** content lists (what the rig contains), the lightest rig the engine's own options can make, the rebuild protocol through the engine's own button, add-on on against off, and a wrapper test.

**Same motion across engines.** Leg, IK mode: foot control up 0.15 m, pitch 25 deg, pole 0.1 m sideways, toe 30 deg. FK mode: thigh 30, shin 40, foot 20, toe 30 deg. Biped adds torso 0.05 m, chest 15, neck 20, head 20 deg. Each config was checked for controls without effect and locked channels (none in the final runs). The motion is the same for the legs, but not for all arms (section 14). #7168 asks for "the same arm" built each way; because the arm motions differ between engines, this summary uses the leg as the per-limb comparison.

**Rebuild protocol.** Key a pose with the switches keyed, and again with the switches only set. Press the engine's own rebuild operator (not an internal function). Record: same object, action still assigned, action users, switch values. Save a copy, reopen it, check the action is in the file. Re-assign if needed and compare deform bones at three frames. Repeat after lengthening one source bone by 10 percent, after renaming a source bone, and after adding a bone.

**Limits of the harness (what it does not show):**
- The hop count is a static count on a graph of bones. It does not see object-level drivers, shape-key drivers, or constraints on other objects.
- Timing depends on which controls are keyed. The corrected rows key every bone. (The check in section 3b found that every bone of an armature is re-evaluated when any bone changes, so what the keyed set changes is the number of animation curves.)
- Save-and-reload and plain-Blender checks compare a file with itself in the same Blender generation. They guard against gross loss and do not separate engines.
- A driver test changes one input at a time. A driver that needs two inputs, or whose input is written by an add-on callback, can read "no response" without being broken, or "responds" while its other variable resolves to nothing.
- Weights are automatic and not cleaned. Weight quality, viewport drawing cost and face rigs were not measured.
- "No text block in the file" is not "works without the add-on". The tests compare the same pose with the add-on registered and not.

## 3a. Timing

**What was timed.** The armature alone, one thread, in background mode (no drawing), after loading each file as it was saved (add-on off, except one Rig Creator row with its add-on on). Three numbers per row and per motion (IK and FK):

- **Frame step, every bone keyed:** one frame change during playback with every bone of the rig keyed (mechanism and reference bones included), so the whole rig re-evaluates on each frame.
- **Frame step, controls keyed (IK only):** the same with only the config's controls keyed. This is closer to real use. Every bone is still re-evaluated (section 3b); what gets smaller is the number of animation curves.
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

**What this says about the 4-hop rule.** In single-threaded evaluation the data show no cost of depth itself: the time is set by how many bones, constraints and drivers a rig has, and drivers explain the extra drag cost of deep rigs better than depth does. Lowering hops helped where it removed drivers and constraints (Mixamo, CloudRig), not by itself. The data cannot test the reason the rule was written: with one thread every operation runs one after another, so a long chain costs the same as the same operations side by side. With Blender's default thread count a long serial chain can limit how much of a rig runs in parallel, so depth may matter there; section 3b measures this on synthetic rigs. That chain also runs through parent links, which the hop count treats as free.

**Confidence.** The rows are 24, but about 13 independent files; the others are lightened or driver-variant copies of the same rig. The biped arm motions differ. The method sets three limits: one thread, the armature without its mesh, and every bone keyed for the main playback number. The absolute costs are small against a 24 fps frame for every light rig.

**Not measured:** real rigs on more than one thread (section 3b covers synthetic rigs), viewport drawing cost, meshes (these rows are the armature alone), Mixamo with corrected FK elbows, the own arm and the heavy bipeds, the other subjects (hand, dog).

## 3b. Depth and threads

**Question.** With the amount of work held fixed, does a long serial chain of dependencies cost more than the same
operations side by side? Measured at 1, 2, 4, 8 threads and the default.

**Setup.**
- Synthetic armatures built in memory. Armature only, background mode, Release build. CPU with 16 cores and no
  hyper-threading, so the default is 16 threads.
- Set A: N deform bones (N = 64 or 256), each with one Copy Transforms, arranged as k chains of N/k bones
  (k = 1, 2, 4 ... N). k = N: each bone copies its own control. k = 1: one chain of N. Always one root, N keyed
  controls and N deform bones, all parented to the root. Only the targets change.
- Set B: the same with drivers instead of constraints (Averaged Value, one variable, no Python). Each driver reads
  the previous bone's rotation, or its control.
- Set C: 8 three-bone IK limbs with poles. Independent: each IK target follows its own keyed bone. Serial: each
  target follows the tip of the previous limb, so the 8 solves must run one after the other.
- Two measures per evaluation: frame step (change frame, controls animated) and update (tag the whole rig, close to
  the cost while dragging). 300 evaluations per block, median of 5 blocks, 3 rounds per thread count, order rotated.
  Values are medians of the 3 rounds, in microseconds (us) per evaluation.
- Blender re-evaluates every bone of an armature when any bone changes. So every arrangement does the same work;
  only its order differs.

**Depth.** Extra time of the chained arrangement over the fully side-by-side one (depth 1), default threads.
Noise of a difference: about +-5 us at 64 bones, +-10 to 20 us at 256 bones.

| Set, measure | depth 1 (us) | depth 2 | 4 | 8 | 16 | one chain |
|---|---|---|---|---|---|---|
| 64 constraints, frame step | 167 | -1 | +2 | +7 | +12 | +60 (depth 64) |
| 256 constraints, frame step | 632 | +22 | +19 | +23 | +25 | +396 (depth 256) |
| 64 drivers, frame step | 169 | -3 | -3 | -1 | -3 | +90 |
| 256 drivers, frame step | 678 | +15 | -18 | -28 | -20 | +366 |
| 64 constraints, update | 276 | +3 | +6 | +9 | +15 | +68 |
| 256 constraints, update | 1086 | +30 | +26 | +44 | +30 | +453 |
| 64 drivers, update | 326 | 0 | -8 | -6 | -13 | +94 |
| 256 drivers, update | 1335 | +7 | -32 | -40 | -38 | +386 |

- One thread: depth costs nothing. Every arrangement is within -21 to +1 us of depth 1. One thread runs all
  operations one after another, so their order cannot matter.
- Several threads: the cost of depth is not spread evenly over levels. Most of it appears only when one or two chains
  hold all the work. The last step, from 2 chains to 1, carries 300 of 396 us, 337 of 366, 35 of 60 and 84 of 90
  (frame step).
- Averaged over the whole chain, one level costs 1.0 to 1.8 us (constraints) and 1.4 to 1.5 us (drivers) at the
  default. That average comes from the single-chain case. It does not apply to short chains.
- Up to 16 levels: drivers cost nothing measurable (-40 to +15 us). Constraints cost about 1 us per level (0.8 to 1.4) in
  the 64-bone rig, and a flat 20 to 45 us in the 256-bone rig that does not grow from 2 to 16 levels. That is 0 to
  7 % of the rig's time. At 2, 4 and 8 threads, chains of 2 to 32 drivers were often faster than no chain.
- No knee near 4 levels. The only knee is at the end, where one chain holds most of the work.
- Reasoning, not measured: with threads, the time is about the larger of the total work spread over the threads and
  the longest serial chain. A chain adds time only when it is longer than what the other threads can do meanwhile.

**IK limbs in series.** Frame step, us; the update gives the same within 2 us per link.

| Threads | independent | serial | difference | per link (/7) |
|---|---|---|---|---|
| 1 | 458 | 450 | -8 | -1 |
| 2 | 249 | 447 | +196 | +28 |
| 4 | 156 | 460 | +305 | +44 |
| 8 | 122 | 483 | +360 | +51 |
| default (16) | 128 | 547 | +419 | +60 |

- One IK solve costs about 56 us here. At the default, a serial link costs about one solve, because the next limb
  cannot start until the previous one is done. This is lost overlap, not a cost of the link itself. At one thread
  the serial version is not slower.
- Independent limbs run 3.6 times faster at the default than at one thread. Serial limbs at the default (547 us) are
  slower than at one thread (450 us).

**Threads.** Default (16 threads) against one thread:

| Arrangements | frame step | update |
|---|---|---|
| Copy Transforms, any depth, 129 or 513 bones | 1.34 to 2.22 x | 1.82 to 2.66 x |
| Drivers, all but the single chain | 0.99 to 1.11 x | 1.60 to 1.91 x |
| Independent IK limbs | 0.28 x | 0.40 x |
| Serial IK limbs | 1.22 x | 1.33 x |

- The default was the slowest of the five settings in 31 of 34 arrangements (frame step) and 33 of 34 (update).
  4 or 8 threads made drivers faster than one thread (0.73 to 0.84 x, frame step). Constraints gained nothing.
- What decides is the size of each operation, not the size of the rig. A Copy Transforms or a simple driver takes
  1 to 2 us, about the cost of handing a task to another thread. An IK solve takes about 56 us and splits well. The
  penalty was the same at 513 bones as at 129.
- One thread runs without the thread pool at all. Part of its lead is not paying for the pool.

**Limits.**
- Synthetic rigs, one machine (two 8-core dies), background mode without drawing.
- Evaluations ran back to back. In real playback the worker threads sleep between frames and must be woken. Reasoning
  says the thread overhead is then the same or larger. Not measured.
- Other programs were running on the machine. At 16 threads on 16 cores any other load delays a worker. This may
  raise the default-thread numbers more than the others. Rounds agreed within 1 to 3 %.
- Not measured on real rigs.

**What it means for a real light biped (reasoning, not measured).** A light biped has 100 to 200 bones, mostly light
constraints and drivers, and 2 to 4 IK limbs. Its light operations lose time with many threads. Its IK limbs gain if
they do not depend on each other. The net effect of the thread count is likely a few tenths of a millisecond either
way, under 1 % of a 24 fps frame (41.7 ms). Its longest chain (4 to 13 hops plus parent links) is a small share of
its work. By the curve above that depth costs 0 to about 15 us.

**What it means for "at most 4 hops".**
- The data give no speed reason for the limit. Going from 4 to 16 levels changed the time by about -6 to +10 us,
  under 0.05 % of a 24 fps frame, and by nothing at one thread. There is no knee at 4.
- What does cost is heavy work in series. Chaining IK limbs through their targets cost about one IK solve (60 us)
  per link at the default thread count. A better speed rule: keep IK and other solvers on independent paths, and do
  not make one IK target depend on another IK result unless the rig needs it. Count heavy operations on the longest
  path, not hops.
- A hop limit may still be wanted for other reasons, such as rigs that are easy to read, measure and fit controls to.
  Those reasons were not tested here.

## 4. Light biped table, six entries (reviewer-corrected, except the Rig Creator rows: tester's sizes and depth, not re-checked)

Hops are the harness rule (parents free). "Over 4" is deform bones over 4 hops. Depsgraph steps are Blender's serial constraint, IK and driver operations. For CloudRig the as-built figures (leg 18, biped 20) are the tester's; the reviewer re-ran the harness only on the lightest variants (leg 10, biped 12).

| Entry (file) | Bones | Deform | Constraints | Drivers | Hops max (median) | Over 4 | Depsgraph steps |
|---|---|---|---|---|---|---|---|
| Rigify (light biped) | 222 | 35 | 209 | 113 | 13 (12) | 25 of 35 | 30 |
| Auto-Rig Pro (light biped) | 338 | 72 | 256 | 194 | 7 (5) | 54 of 72 | 17 |
| CloudRig (light biped) | 242 | 29 | 208 | 264 | 10 (8) | 26 of 29 | 20 |
| Rig Creator (human template, with face and fingers; tester) | 962 | 188 | 848 | 250 | 12 (9) | 172 of 188 | 23 |
| Mixamo add-on's control rig (light biped) | 98 | 25 | 84 | 100 | 5 (3) | 6 of 25 | 13 |
| Own recipe v2 (light biped, zero-driver / slider) | 74 | 27 | 50 | 0 / 14 | 4 (3) | 0 | 8 |

What each contains, because the bodies are not equal:

| Entry | Contents |
|---|---|
| Rigify | spine, two arms, two legs with IK/FK, pole, stretch, foot roll, 5 tweak controls per limb, bendy segments (22 bendy), shoulders, pelvis, breasts. No face, no fingers |
| Auto-Rig Pro | adds fingers on both hands (40 control bones), 15 twist bones, 18 bendy, stretch, foot roll, toes, 65 reference bones kept inside the rig. No face, no tweak layer |
| CloudRig | spine, neck, head, shoulders, two arms and two legs each with FK, IK, pole, hinge, stretch and parent switch, foot roll, 16 twist-split deform bones, 37 hidden tweak controls. No fingers, no face, no tail |
| Rig Creator template | face (102 deform bones), fingers (38 deform), toes and heel roll, 78 twist deform bones, 139 bendy bones, IK/FK per limb, parent switches. 177 bones are `base_*` fitting bones with no constraint |
| Mixamo add-on's rig | one fixed human template: spine, neck, head, shoulders, arms, legs with foot roll, toes. IK/FK per limb. No face, fingers (light file), twist, bendy bones, stretch, tweaks, parent switches. The original skeleton stays as the deform layer |
| Own recipe | spine of 3 joints, neck, head, two legs, two arms, twist bones, IK/FK, pole, foot roll. No face, fingers, clavicles, pelvis, shoulder or breast bones, stretch, tweaks, parent switches, widgets in the light build |

Per-limb comparison, the single-leg file (this is the row for the engine question):

| Entry (leg) | Bones | Deform | Constraints | Drivers | Hops max (median) | Over 4 | Depsgraph steps |
|---|---|---|---|---|---|---|---|
| Rigify | 49 | 6 | 50 | 19 | 9 (9) | 6 of 6 | 20 |
| Auto-Rig Pro | 85 | 21 | 59 | 53 | 7 (6) | 19 of 21 | 17 |
| CloudRig | 53 | 6 | 48 | 53 | 7 (7) | 6 of 6 | 18 |
| Rig Creator generator chain (IK chain and toe FK only, no switch or foot roll; tester) | 12 | 4 | 6 | 0 | 3 (2) | 0 of 4 | 6 |
| Mixamo add-on's rig (cut leg) | 29 | 6 | 26 | 32 | 5 (4.5) | 3 of 6 | 13 |
| Mixamo add-on's rig (leg built by the engine) | 31 | 6 | 28 | 32 | 5 (4.5) | 3 of 6 | 13 |
| Own recipe v2 (zero / slider) | 22 | 6 | 15 | 0 / 4 | 4 (3) | 0 of 6 | 8 |

Other files: bones, constraints, drivers; hops max (median); deform bones over 4. Not like for like: Auto-Rig Pro's counts include reference bones, Rig Creator's are bare chains.

| Entry | Hand file | Dog file |
|---|---|---|
| Rigify | 101 bones, 76 constraints, 40 drivers; 7 (7); 15 of 21 | 283 bones, 263 constraints, 146 drivers; 14 (14); 35 of 46 |
| Auto-Rig Pro | 102 bones, 66 constraints, 43 drivers; 7 (5); 21 of 25 | 500 bones, 310 constraints, 271 drivers; 7 (2); 38 of 128 |
| CloudRig | 142 bones, 96 constraints, 159 drivers; 6 (6); 24 of 24 | 278 bones, 229 constraints, 300 drivers; 10 (8); 28 of 35 |
| Rig Creator chains (bare; tester) | 42 bones, 21 constraints, 0 drivers; 2 (2); 0 of 21 | 76 bones, 38 constraints, 0 drivers; 5 (3); 2 of 30 |
| Mixamo add-on's rig | none (no hand file exists for this engine) | none |

Mixamo add-on's rig, heavy biped (not a hand file): 168 bones, 114 constraints, 100 drivers; 5 (4); 6 of 65.

Reading the table:
- Hop counts are in the same range for Auto-Rig Pro (7), CloudRig (6 to 10) and Rigify (7 to 14). Mixamo's rig is the shallowest of the full rigs probably because it keeps a plain deform skeleton and each deform bone is one hop from the bone it copies (the 5 hops sit in the control chain behind that bone).
- Auto-Rig Pro's bone counts include its reference bones, which have no constraints and which nothing depends on: leg 21 of 85, hand 23 of 102, biped 65 of 338, dog 113 of 500. Its leg file also has toe chains, the hand and biped have fingers, and the dog has a face rig. Bone counts against Rigify and CloudRig are therefore not like for like.
- Rig Creator's chains are shallow because they are bare: no switch, no foot roll, no FK controls on the leg, no twist, no bendy bones.
- Auto-Rig Pro's dog median of 2 is low because 75 of its 128 deform bones sit at 0 to 2 hops (face, tail and spine bones), and 72 of the 128 carry no weight on the bound mesh.
- Drivers differ in purpose. Auto-Rig Pro: 30 of 53 on the leg only scale control shapes. Mixamo: 84 of 100 only scale control shapes. CloudRig: 35 of 53 on the leg (172 of 264 on the biped) only shape bendy segments. These drivers do not make a hop in the harness rule, but they are drivers in the file.

## 5. Lightest rig each engine can make by its own options

"By its own options" means metarig parameters, rig types and generator settings only, then the engine's own generate button. Hand edits to the result are listed apart.

| Entry | Lightest leg (bones / constraints / drivers / hops) | Lightest biped | What sets the floor |
|---|---|---|---|
| Rigify | 42 / 40 / 15 / 8 (limb segments 1, B-Bone segments 1, foot pivot Ankle; 4 deform bones instead of 6). From 49 / 50 / 19 / 9 | 176 / 154 / 66 / 9 (limbs as above, spine and neck as plain FK chains; 27 deform bones instead of 35, 14 of them still over 4). With Rigify's spine kept: 12. From 222 / 209 / 113 / 13 | Stages with no option: the base tweak stage (2 hops), the original-bone IK/FK blend (1), foot and pole parent switches (2), the foot-roll chain (2), IK stretch limit, pole on/off. The biped's extra hops come from the foot's parent switch listing the head bone among its parents |
| Rigify, FK only | 14 / 8 / 0 / 2 (`basic.copy_chain`) | 82 / 46 / 0 / 4 | No IK at all: no pole, roll, IK/FK, stretch, tweaks, parent switches |
| Auto-Rig Pro | 57 / 59 / 53 / 7 (toes off, 1 twist bone, secondary controllers none, soft IK off). From 85 / 59 / 53 / 7 | 210 / 208 / 184 / 7 (no fingers); 203 bones with spine count 1 | No option for the no-stretch twin chain, the foot-roll pivots, the IK/FK blend or the Child Of parent switch. Removing toes took away 28 bones, 0 constraints, 0 drivers. Limb Options, the dialog that sets these counts, fails on this build (section 8), so the lightest figures were made with a session-only stand-in |
| CloudRig | 35 / 30 / 16 / 5 (Stretch Segments 1, B-Bone density 0, parent switching off, FK hinge off, Foot Roll off). 31 / 27 / 13 / 5 with no IK pole. From 53 / 48 / 53 / 7 | 160 / 138 / 58 / 8 (adds spine "Cartoon" to "Simple"). 144 / 126 / 46 / 8 with no IK poles. From 242 / 208 / 264 / 10 | Parts every limb always builds: separate original, FK and IK layers joined by Copy Transforms, stretch controls between deform and original bones, the IK stretch limit with a driver, a counter-twist driver. On the biped, every layer between a limb and the torso is one hop. Side effect: with B-Bone density 0 the deform foot sits 3.8 to 3.9 deg off rest (mesh 4.7 mm at rest, leg and biped). Changing segments renames deform bones |
| Rig Creator | Chain generator: 12 / 6 / 0 / 3 as built. Its IK generator has a stretch toggle (default on) | Template: 962 / 848 / 250 / 12, a fixed product. No light-by-options run was made on the template | The deform bone copying its control, the IK helper chain (3 helper bones per limb), controls hung from the deform skeleton (the dog's 5 hops) |
| Mixamo add-on's rig | Engine-made single leg: 31 / 28 / 32 / 5. Legs-only (hips and two legs): 60 / 56 / 64 / 5 | 98 / 84 / 100 / 5 as built | The options only set the default switch value. A partial skeleton is the only option. By hand: replace the Child Of by a parent and remove the 84 shape drivers gives 4 hops (depsgraph 9); make the IK foot a child of the shin (rotation not inherited) gives 3. Leg then 31 / 25 / 5 / 3. Behaviour stayed within 0.004 mm after the first two edits and within 0.075 mm after the third (the rest gap between foot head and shin tail is 0.073 mm). Every press of Create or Reconnect puts the constraints back |
| Own recipe | 22 / 15 / 0 / 4 (4 drivers if a slider is wanted) | 74 / 50 / 0 / 4 (14 drivers with sliders) | One hop each: twist bone reads the next bone, IK/FK blend, IK solve, foot roll. A driver's property read counts one hop to a leaf that sits beside the path, never on it, so it adds nothing to the maximum (zero-driver and slider builds are both 4) |

## 6. Rebuild

### 6.1 What each engine's own button keeps and loses

| Entry | What "rebuild" is | Kept | Lost or changed |
|---|---|---|---|
| Rigify | Generate on the metarig (`pose.rigify_generate`). Clears the old rig's animation data, rebuilds bones, drivers and properties with the same names | Same rig object, bone names, bound meshes, weights, curve paths (they resolve again) | Action unassigned with 0 users, gone after save and reload (all four files). NLA tracks deleted (a fake user on the action keeps the action but not the assignment). Switches only set, not keyed, return to defaults: leg 35.4 mm / 8.9 deg, dog 29.8 mm / 16.6 deg (as saved). On the biped as saved the 70.0 mm / 20.0 deg is the reverted Euler modes (the same number appears with the switches keyed); the switch effect alone is 26.9 mm / 8.3 deg (tester, series after one press, not re-run by the reviewer). Hand edits are reverted (the Euler modes and the bendy setting come from the test setup scripts, not from Rigify): biped chest and head Euler modes (70.0 mm / 20.0 deg with Euler keys), dog `DEF-spine.003` 1 to 8 bendy segments (mesh 40.6 mm off), 15 hand finger controls (their mode reset is seen; that keys on them would go dead is inferred, not run). A renamed metarig bone renames 17 derived bones. Pressing the unwrapped button after the rename (tester's run, not re-run by the reviewer): 4 of 22 curves unresolved, vertex groups orphaned (73 entries on the leg), mesh up to 229.5 mm off. An added bone gets no vertex group |
| Auto-Rig Pro | Match to Rig (`arp.match_to_rig`) moves the existing generated bones onto the reference bones. It does not regenerate. The structural rebuild is the Limb Options dialog, then Match to Rig | Action assigned (1 user), curves resolve, switch values (keyed or set), rotation modes, weights, bone names, user bones and constraints, saved copy has the action. On the biped a left edit moved the right leg too (tester's run; an edit on a right-side reference bone was not tested) | Limb Options fails on this build with a `TypeError`, so spine, neck, finger and toe counts cannot be changed through the dialog by a user. A raised twist count on the reference bone was still read by Match to Rig and added two twist bones. Renamed control or deform bone: press stops with an error, rig unchanged. Renamed reference bone: that limb is skipped, result `FINISHED`, a 10 percent edit is ignored (0.0 mm moved). Deleted mechanism bone is not recreated. Reset by the press: B-Bone segments (4 to 1), IK stretch (0.37 to 0.993), control-shape scale (2 to 1). The dog's first press moves 10 unweighted lip bones up to 27 mm / 120 deg |
| CloudRig | Generate on the metarig (`pose.cloudrig_generate`). Builds a new armature object and removes the old one | Active action and its slot (also a second slot), object name, collections, parent, transform, mesh modifier and parent (remapped), bone-parented children, object custom properties. In the saved copy the action is present. Switches keyed: 0.0 mm | Switches only set return to defaults: IK pose 28.7 mm / 3.5 deg (biped 50.1 mm / 35.0 deg); an FK pose goes back to IK: 841 mm (biped 801 mm). NLA is not carried: pose 203 mm off (biped 250 mm), actions gone from the saved file. User constraints, drivers, properties, rotation modes, B-Bone edits: 106 mm off (biped 100 mm). Renamed metarig bone: 365 mm with FK keys (3 curves unresolved), weights lost on renamed deform bones (mesh 180 to 534 mm), a child parented to a renamed bone jumps 418 to 784 mm. Option changes: Stretch Segments 2 to 1 renames deform bones (73 vertices unweighted, 210 mm); Foot Roll off turns the toe control by 177 deg, every curve still resolves, toe tip 85 mm off |
| Rig Creator | Template: Reset Armature (`rgc.rstarmature`), refits to the `base_*` bones. Chains: no regenerate; the generator's Run only adds | Template: action, 80 of 80 curves, switch values unchanged. Chains after hand cleanup: exact | Template: pressed on a posed frame it bakes the pose into 206 of 207 Stretch To rest lengths. Rig ends 9.08 mm off its own rest (frame 21), 5.7 mm (frame 11), 0.006 mm (frame 1). Chains: pressing the generator again adds a second set of controls (12 to 20 bones), the old curves still resolve and the pose is 203.0 mm / 30.0 deg off, no warning |
| Mixamo add-on's rig | None. Create Control Rig is not available on a finished rig (poll false). No remove operator. Zero Out clears animation data and deletes all 100 drivers. Reconnect Rig runs but is pose-sensitive | Weights, names, object. Reconnect keeps the action | After stripping by script and pressing Create Control Rig: action unassigned, 0 users, gone after save; switches back to IK; rotation modes reset. Re-assigned with the switches only set: 829 mm / 92 deg. Reconnect pressed on a posed frame moves the IK limbs 29.8 mm at frame 11 and 59.7 mm at frame 21 (it recomputes pole angles and Child Of inverses from the pose, and adds 6 widget objects per press) |
| Own recipe | The builder makes a new armature and file from landmarks | Nothing: it deletes every action | Rebuilt file has 0 actions |

### 6.2 What a wrapper of ours restored, and what it could not

| Entry | Wrapper | Restored | Could not restore |
|---|---|---|---|
| Rigify | About 400 lines around the unchanged Generate button | All three cases (unchanged, renamed, added bone) on four files: action assigned, every curve resolves, deform bones and mesh 0.000 to 0.001 mm / 0.000 deg, also after save and reload. Also switches only set, NLA, user drivers and constraints, rotation modes, the dog's bendy fix. A renamed metarig bone: 0 orphaned groups, 0 unresolved curves | Proportion change: keys stay, the pose changes with the skeleton and weights are not refitted (deform 3.6 to 51.5 mm, mesh up to 25.0 mm). The added deform bone has no vertex group. Renames depend on guessing Rigify's derived names: two earlier versions failed silently (126.9 mm; 56.6 mm), the final one passed 9 of 9 rename runs (5 different renames on the four files). Not tested: edits inside Rigify's own constraints, rest-pose edits of generated bones, multi-slot actions, interface undo |
| Auto-Rig Pro | Rename back, press, rename again; merge vertex groups; write back flags | Renamed control or deform bone: 0.0 mm, all 13 curves resolve. Removed fingers and toes: merging the removed bones' vertex groups into the nearest surviving deform ancestor takes the mesh from 84 to 0.005 mm (pinky) and 104 to 0.001 mm (toes). Deform flag written back | Spine count change (3 to 4): remapping curves gives 49 mm, worse than 17 mm unmapped; needs retargeting. Added deform bones have no weights. A renamed reference bone must be caught before the press. Restoring B-Bone, IK stretch and shape-scale settings: the loss is measured, the restore was not tested |
| CloudRig | About 330 lines around the unchanged operator | Unkeyed switches, NLA, user constraints, drivers and properties, rotation modes, B-Bone edits and a renamed metarig bone: 0.0 mm / 0.0 deg on leg and biped, actions kept in the saved file | Option changes that rename or merge deform bones (needs weights merged or recomputed). Option changes that turn a control around (keys would need converting). Proportion change (needs re-binding) |
| Rig Creator | Template: remove the action, set the stored pose, press, put the action back. Chains: delete non-deform bones and deform constraints, regenerate | Template: 0.0 mm at all three frames, rest fidelity 0.445 mm (the file's own value). Chains: unchanged 0.0; renamed thigh mapped by the naming rule (`cont_ik_<first bone>`) 21 of 21 curves, 0.0; added bone 0.0 | Weights are never remade (24.9 mm after a 10 percent edit). Multi-chain linking (`_attach`) not tested. Template rebuild after a renamed or added `base_*` bone not tested |
| Mixamo add-on's rig | Nine steps: capture action, slot, properties, rotation modes; strip engine bones, constraints, drivers, widgets; edit; rename source bones back to Mixamo names; press the real Create Control Rig; rename again; re-assign action; restore switches; restore rotation modes | Same proportions: 0.008 mm (keyed) and 0.0002 mm (set) after save and reload. Thigh +10 percent: outside the leg 0.012 mm, the leg moves 42.5 mm as the edit. Renamed source bone: 0.008 / 0.0002 mm. Added bones: 0.004 mm. Weights unchanged. Re-assigning the action alone leaves 194 mm if the switches were keyed and 829 mm / 92 deg if they were only set (194 mm remains until the rotation modes are restored) | Edits by the user to engine constraints, control shapes, bone colours (not tested). The mesh does not follow a proportion change. Hand edits that lower the hop count must be re-applied after every press. A fresh press makes 31 widget objects where the split file holds 23 (reason not examined; each Reconnect adds 6) |
| Own recipe | About 70 lines, in place: swap the armature data, replace constraints, keep property values | Action still assigned, 25 of 25 curves, slider value (keyed and only set). With drivers re-created: IK frames 0.0 mm; knee 42.5 mm is the edit itself; FK frame foot 29 mm (FK rotations kept on a longer thigh, expected) | Replacing constraints deletes the drivers on them (4 of 4); a wrapper must re-create them or the FK frame is 318 mm off. Renamed bones not tested. Weights: kept old or rebound (loses hand painting); quality not measured |

### 6.3 What the wrappers have in common

- **Persistent bone IDs.** Rigify's and CloudRig's wrappers give each source (metarig) bone a stable ID, stored as a custom property on the bone. A renamed source bone is found by ID. Rigify's wrapper then renames the derived bones before the press with Blender's own rename, which carries F-curve paths, drivers, vertex groups and child parents with it. CloudRig's wrapper restores after the press: it renames F-curve paths, F-curve groups, vertex groups and child parents through a name map built from the renamed metarig bones (matched by name stem). The Mixamo, Auto-Rig Pro and Rig Creator wrappers did the same job with a rename-back-and-forth or a naming rule instead of IDs.
- **A saved manifest.** The wrapper stores what the generator wrote on the last generation (Rigify: a JSON string in the rig, 38 to 226 kB; CloudRig: a manifest of generated parts). On the next press it can tell a user's change from the engine's own output, and put back only the user's. It must exist from the first generation: without it Rigify's wrapper falls back to a two-way rule and undoes a metarig parameter change; CloudRig's user edits cannot be told apart.
- **The same restore list.** Action and slot, NLA tracks, switch values, rotation modes, B-Bone and IK-stretch settings, user constraints and drivers, custom properties, bone-parented children, vertex group names.
- **The same limit.** No wrapper refits weights. A moved joint keeps the old weights and the mesh bends around the old shape.

## 7. Add-on off, plain Blender, Python-free drivers, snapping, parent switching

### 7.1 Add-on off and plain Blender

| Entry | Same pose, add-on registered vs not | Plain Blender | Exists only with the add-on or the UI script |
|---|---|---|---|
| Rigify | 0.0 mm / 0.0 deg, all four files, both variants (reviewer re-ran; mesh 0.0 is the tester's) | 0.0 (tester only; the reviewer did not repeat the plain-Blender check) | Metarig parameters and the Generate button (add-on). In the file's `_ui.py` text block: Snap Bones, Apply Snap to Keyframes, Snap IK to FK with bake, Toggle Pole, Switch Parent keep transform, panels for properties, bake and layers. The text block registers only when Python auto-run is allowed. The switch properties stay editable in the Bone tab |
| Auto-Rig Pro | 0.0 (leg, biped, dog; IK and FK; 7 frames) | 0.0 (tester's run; the reviewer did not rerun plain Blender) | 145 operators (Match to Rig, bind, IK/FK snap and bake, pole snap, parent switcher `childof_switcher`, pickers, reset pose), the panels, 195 registered properties, 1 frame-change handler. Switches and drivers stay in the file and work |
| CloudRig | 0.0 (leg, biped; IK and FK) | 0.0, all four files | Generate, the property group on the object, panels. The file's own `cloudrig.py` text block (14 operators: Snap and Bake, Switch Parents and Preserve Transforms, IK/FK snap and bake, Keyframe CloudRig Settings; 2 panels) runs only when Python is allowed, and imports only Blender's own modules. The switches are plain custom properties on a hidden `Properties` bone |
| Rig Creator, chains | 0.0 mm (leg, hand, dog; rest, IK, FK) | 0.0 | Only the generators and panels. No drivers, no properties in the file |
| Rig Creator, human template | Rest 0.44 mm / 1.84 deg. IK pose **254.6 mm / 81.8 deg**, 173 of 188 deform bones. FK pose: limbs, hands, feet 0.0; 115 bones differ (114 face bones and one spine bone), up to 72.9 mm / 81.8 deg | 0.0 (this is add-on off against itself) | All switches. All 250 drivers read a property group the add-on registers; without it none resolves. With it 229 work and 21 are stale leftovers (driven constraint missing in both states). Without the add-on 12 of 21 controls in the IK pose move nothing, with no warning (tester's count, not recounted by the reviewer). The file opens in its stored constraint state (FK, pole off, stretch off), which differs from the state the add-on shows |
| Mixamo add-on's rig | 0.0 over rest, IK, FK, mixed, switch at 0.5, keyed IK-to-FK action; also in Pose Mode playback | 0.0 | The auto-snap on the IK/FK slider (without it flipping IK to FK on a posed rig pops the limbs 197.13 mm; with it 0.0038 mm), 12 snap and bake pose operators, the panel, Create/Reconnect/Zero Out/Apply Animation |
| Own recipe | No add-on is involved. Save and reload and plain Blender were not run on the version 2 files (the first version gave 0.0) | not run | Nothing in the file (no text, no add-on; the switch is a bone custom property or four constraint influences). The IK/FK snap, the keep-transform parent switch and the in-place rebuild exist only as test code (about 40, 15 and 70 lines) |

### 7.2 Python-free drivers

| Entry | Drivers | Verdict |
|---|---|---|
| Rigify | 19 / 113 / 40 / 146 | All work without scripts (leg, biped, hand, dog). No driver needs Python (3 / 49 / 10 / 53 are scripted-type with simple expressions). A metarig "finalize script" text block is run with `exec()` after each generation, independent of the auto-run setting (read in the add-on, not run) |
| Auto-Rig Pro | 53 / 194 / 43 / 271 | All plain arithmetic, none need Python. A few cannot be perturbed by the harness (pole angle, jaw), but Blender evaluates them. The dog's 20 "no response" leg drivers have expression `0` through a 0-to-1 / 1-to-0 curve, so the output is a constant 1.0 by the add-on's own design: dead weight, not faults. The harness lists 21 "no response" drivers on the dog; the 21st (the jaw retract scale) is not explained (section 14) |
| CloudRig | 53 / 264 / 159 / 300 | 0 need Python. The harness shows 2 families as "no response" (a counter-twist driver reading a bone that constraints overwrite, and a Limit Distance driver reading a read-only length). Both respond when checked by hand on all four files. The generator warns that "the rig's drivers require Python". That is false for these rigs |
| Rig Creator | chains 0; template 250 | Template: all simple expressions, 0 Python, but all 250 read a registered add-on property group and fail to resolve without it. With the add-on 229 respond and 21 are stale (their driven constraint does not exist, also in the add-on's own asset); the 21 are harmless, each has a working twin or is covered by Copy Transforms drivers |
| Mixamo add-on's rig | 32 (leg) / 100 / 100 | All simple, work with scripts off. 84 of 100 only scale control shapes |
| Own recipe | 0, or 4 per leg / 14 per biped with sliders | All simple, one variable, work with scripts off |

### 7.3 IK/FK snapping without add-on code

- **Mixamo review, generic method.** Copy the visual pose onto the other chain's controls, using only the rig's constraints and one rest offset per control, then flip the switch. IK to FK 0.0038 mm; FK to IK 0.057 mm (the add-on's handler: 0.062 mm), with the elbows bent the natural way. On the biped FK config as keyed (elbows bent backwards) the add-on's snap leaves 81.5 mm / 20.4 deg and the generic method reaches 0.057 mm only with the arms rolled 180 deg. Needs: the switch bone, the deform chain, the end bone, the pole read from the IK constraint.
- **Own recipe.** An operator of about 40 lines reads only data from the recipe: pairs (control, result bone) for IK to FK; for FK to IK (control, source, via) triples, a zero list and a pole entry (control, hip, knee, ankle). IK to FK 0.02 mm (tester; reviewer's re-run on the leg 0.038 mm), FK to IK 0.05 mm (leg; reviewer 0.051 mm), 0.012 mm (arm, tester). It fails (122 mm) when the IK control has an active parent switch, because it sets the control's matrix without its constraint. Reading the constraint's effect from the evaluated bone, the method that removes the parent-switch jump (0.0005 mm), should fix this and needs no extra data; it was not run inside the snap operator. Its pole rule is code for a two-bone limb with a pole and it assumes no stretch.
- **Stretch breaks exactness.** Rigify's IK constraint has stretch on (per-bone stretch 0.1). The legacy solver then shrinks the segments to 0.977 (leg; 0.980 on the arm) even when the target is in reach, and the same generic copy leaves 27.2 mm (leg) and 14.9 mm (arm). With the constraint's stretch off: 0.051 mm and 0.011 mm. The own rig with stretch on shows the same 27.2 mm. The own tester measured a shrink of 3.7 percent (scale 0.963 at the foot-up pose) for any non-zero stretch value; the reviewer did not re-measure it. The reviewer's figures after the FK-to-IK copy are 0.977 (leg) and 0.980 (arm), a 2.0 to 2.3 percent shrink.
- **Engines' own snappers.** Rigify's live in the UI script (not run). CloudRig's live in `cloudrig.py` (not run; the arm "IK mismatched with FK" warnings trace to the test file's hand-roll fix, so arm snapping may be inexact, not measured). Auto-Rig Pro's and Rig Creator's operators were not verified (Rig Creator's `LEGS_IKAFK_L` returned FINISHED and changed nothing in background mode). Mixamo's auto-snap handler was measured.

### 7.4 Parent switching

- **How each engine does it.** Rigify: Armature constraint weights driven by an integer property. CloudRig: Armature constraint weights from properties (`1-abs(parent-n)` style). Auto-Rig Pro: Child Of constraints plus `pole_parent` and `head_free`. Rig Creator: Armature weights from enum and int properties (the file stores int and enum pairs out of step; the drivers read the int). Mixamo: none (foot and pole are Child Of to one parent). Own: Armature constraint with a body control as second parent, one property, 2 drivers.
- **Keep-transform.** A switch without a fix makes the control jump (own leg: 122.5 mm; 231.5 mm / 33.5 deg with the body turned 30 deg). Setting the control's matrix after the switch does not work when the constraint is applied on top. Reading the evaluated bone and solving for the channel (`basis = A^-1 M_wanted`, `A = M_final M_basis^-1`) gives 0.0005 mm. It needs only "property X switches bone Y". It works for any stack that multiplies from the left (Armature, Child Of, plain parents), not for IK. Half weights with a turned target leave about 1 deg, because a blend of two matrices is not a rotation. About 15 lines.
- **Cost in hops.** A foot parent switch takes the own leg from 4 to 5 hops. A hand switch aimed at a control keeps the biped at 4; aimed at the deforming `spine_3` it puts 38 of 59 deform bones over 4 (30 finger bones, 4 arm twist bones, and the 4 leg twist bones that were already at 5 through the foot switch); all are at 5.

## 8. Silent failures found, per engine

"Silent" means the button reports success or shows no message, and the rig or the animation is wrong afterwards.

**Rigify**
- Generate unassigns the action and deletes NLA tracks without a message; the action is dropped at the next save.
- Switch settings that were not keyed return to defaults.
- Hand edits to the generated rig are reverted (rotation modes, bendy segments); keys on `rotation_euler` then resolve but drive nothing (70.0 mm / 20.0 deg).
- A renamed metarig bone renames 17 derived bones; vertex groups stay on the mesh with no bone.
- An added deform bone has no vertex group, so it moves nothing.
- Weights are not refitted after a bone-length change.
- A wrapper's rename map failed silently twice before the final version.

**Auto-Rig Pro**
- Match to Rig with a renamed reference bone skips that limb and returns `FINISHED` (a 10 percent edit moves 0.0 mm).
- A removed finger or toe leaves its mesh behind (84 mm, 104 mm). Only reachable with the session-only stand-in; as shipped the dialog stops with an error.
- Changing the spine count changes the motion (65 mm on one bone; only with the stand-in).
- B-Bone segments, IK stretch and control-shape scale are reset by every press.
- The dog's first press on the file as saved moves 10 unweighted lip bones up to 27 mm / 120 deg.
- Read in the add-on, not run: the button unlinks the action when the armature object is scaled and its action has object-scale keys.
- Loud failures: Limb Options and (inferred) Smart markers raise a `TypeError` on this build; a renamed control or a deleted mechanism bone stops the press with a Python error.

**CloudRig**
- NLA animation is lost and the strips' actions are gone from the saved file.
- An FK pose with the switch only set goes back to IK (leg 841 mm, biped 801 mm).
- User edits on the generated rig are lost.
- A renamed metarig bone: unresolved curves, unweighted deform bones, a bone-parented child jumps.
- Foot Roll off turns the toe control by 177 deg and every curve still resolves.
- Stretch Segments 2 to 1 renames deform bones and leaves 73 vertices unweighted.
- The generator's warning that drivers need Python is false for these rigs. The leg file has a parent-switch slot that points to a bone that does not exist.

**Rig Creator**
- Running the chain generator again adds a second set of controls (12 to 20 bones) and the old keys stop driving (203.0 mm / 30.0 deg), with no warning.
- The template without the add-on has 12 of 21 IK controls that move nothing (tester's count, not recounted), and opens in a different state (254.6 mm).
- Reset Armature bakes the current pose into the Stretch To rest lengths, so the result depends on the frame (9.08 mm at frame 21).
- The template carries 21 stale drivers (harmless leftovers, each with a working twin or covered by Copy Transforms drivers; 41 to 69 on the other human templates in the add-on's own asset), int and enum switch pairs stored out of step, and side names swapped on the thumb stretch.

**Mixamo add-on's rig**
- Without toe bones in the skeleton the add-on builds no leg controls at all and reports success.
- A renamed source bone makes it skip that limb (74 of 98 bones, 56 constraints, 68 drivers) and report `FINISHED`.
- Zero Out deletes all 100 drivers and freezes the IK/FK blend at its last value.
- Reconnect Rig on a posed frame changes the IK limbs (29.8 mm, 59.7 mm) and adds 6 widget objects per press.
- The IK/FK handler reacts to any switch change it sees in Pose Mode; once, in an early probe, a script change followed by entering Pose Mode and a Reconnect moved the pose 829 mm (not isolated; whether it is the same effect as the 829 mm of the strip-and-press test in section 6.1 was not examined).

**Own recipe**
- The builder deletes every action in the file.
- Replacing constraints in place deletes the drivers on them.
- The builder's mesh copy keeps the source's weight layer: a vertex group added later starts with 38 vertices already weighted (up to 0.915). The Armature modifier ignores the stale entries.
- Part order matters (a socket naming a later part's bone fails with a key error).
- The hop budget breaks without a message: one choice of switch target raised the deform bones over 4 hops from 4 to 38 of 59 (all at 5).
- The snap operator is wrong by 122 mm when the IK control has a parent switch.

## 9. Licence and shipping per engine

From the licence texts in each add-on, as quoted in the reports. **Not legal advice.**

| Entry | What the add-on's own texts say | Free or sold | Shipping a rig made by it in a user's file |
|---|---|---|---|
| Rigify | SPDX line `GPL-2.0-or-later` in `__init__.py`, version 0.6.10. Bundled with the build | Free, bundled | Evaluates exactly without the add-on (0.0 mm). The file keeps the `_ui.py` text block (about 69 to 93 kB on the leg, biped and dog files; 7.6 kB on the hand file) with snapping and panels, which only runs when auto-run is allowed |
| Auto-Rig Pro | Root `LICENSE.txt`: source under GPL version 3; assets (icons, preset `.blend` files) "Royalty Free" and CC0; a rig generated by the end user is "the sole property of the end-user". `src/LICENSE.txt`, the `__init__.py` header, the remap presets and the manifest say GPL 2 or later. The armature presets (human, dog, horse, bird, free) are CC0. `limb_presets/modules.blend`, which Add Limb appends from, the Smart facial setup presets and the icons: "Royalty Free", files "cannot be freely redistributed and sold" | Sold. Purchase terms are not in the folder (not checked) | Yes, no script, no text block, 0.0 mm without the add-on. The file is heavy (leg 85 bones, 53 drivers) and has the add-on's reference bones in it. The limb-template file (`limb_presets/modules.blend`) is marked "Royalty Free" and "cannot be freely redistributed and sold"; the reports do not settle whether Bforartists may bundle it (legal reading needed) |
| CloudRig | `blender_manifest.toml` `SPDX:GPL-3.0-or-later`, `LICENSE` is the GPL v3 text; 106 of 111 Python files carry `GPL-3.0-or-later` (1 file GPL-2.0-or-later, 4 without a header). Widget and metarig `.blend` files have no separate licence file. Copyright 2019 to 2026 Demeter Dzadik and Blender Studio, as declared in the manifest (some files carry their own "Blender Studio Tools Authors" lines) | Free. Installed as an extension; not bundled with this build | Evaluates identically without the add-on. Without allowing the file's `cloudrig.py` (GPL-3.0-or-later header) there is no panel or snapping. A shipped asset can drop that text block. The Bforartists checkout carries two texts: `release/license/license.md`, inherited from Blender, says Blender "itself is released under GNU-GPL 3.0 or later", while Bforartists' own `COPYING` names the GNU GPL without a version and points to `doc/license/GPL-license.txt`, which is the version 2 text. CloudRig code is GPL-3.0-or-later, so a Bforartists build that contains it must be distributed under GPL version 3 or later (a reading, not legal advice); the reports read the Blender text as saying this is already the case. Copyright notices must be kept |
| Rig Creator | `__init__.py` carries a GPL header (version 3 or later). The manifest says `SPDX:GPL-2.0-or-later`. The template armature ships as a `.blend` asset inside the add-on; its licence is not stated in the files looked at | Sold. Sale terms not read | Chains: yes, no loss. Template: opens; without the add-on every switch reads nothing and the file stays in its stored FK, pole-off, stretch-off state. In the FK pose limbs, hands and feet match (0.0) but 115 deform bones, mostly face, differ by up to 72.9 mm. With the add-on the follow switches work. The licence and sale statements in this row are the tester's and were not re-checked by the reviewer |
| Mixamo add-on's rig | Manifest `SPDX:GPL-3.0-or-later`, copyright "2024 Adobe, Tyler Walker" and "2021 Adobe". Only `__init__.py` has a header, which says GPL version 2 or later. No licence file. `lib/cs.blend` (the widget shapes) has no licence statement. The README says it is based on Adobe's "mixamo-in-blender" add-on. "Mixamo" is an Adobe service name; the `mixamorig:` bone names are a naming convention | An extension; no price stated in the reports | Evaluates and plays without the add-on (0.0 mm). Without it: no auto-snap, no snap and bake buttons, no panel, no rebuild |
| Own recipe | Our own code and data | Ours | No script, no text block, no add-on needed |

Taking GPL-2.0-or-later and GPL-3.0-or-later code into a GPL project is allowed with the copyright lines kept (readings in the reports, not legal advice). For Auto-Rig Pro the texts differ (root file GPL 3; other files and the manifest GPL 2 or later), most `src/*.py` files carry no header, and the review says a legal reading is still needed. Auto-Rig Pro's royalty-free assets and Rig Creator's template are a separate question that the code licence does not settle.

## 10. The own recipe

**How it works.** A part is a JSON file (leg, arm, spine, neck and head). One builder of about 400 lines turns recipe and landmarks into an armature and binds the source mesh. It has almost no limb-specific code: a derived hinge axis (world X if a recipe gives none) and a numeric pole-angle search.

**What holds (reviewer-confirmed).**
- Size and hops: leg 22 bones, 15 constraints, 0 drivers (4 with a slider), 4 hops. Biped 74 bones, 50 constraints, 0 drivers (14 with sliders), 4 hops, 0 deform bones over 4. Depsgraph steps 8. The slider adds no hop.
- Behaviour: knee and elbow stay on the pole plane (0.0 mm) in 15 animator poses on both sides. FK keys do not move the IK pose (0.0 mm, all 14 FK controls). Toes stay on the floor in a forward roll. No pole flip over 1666 to 1668 reachable foot targets per leg and 466 hand targets per arm (Rigify: also none, so this test does not separate them).
- A new part costs a data file, not a builder change, for every part tried: a 4-joint tail, a digitigrade leg (17 bones, 2 hops), clavicles, spine controls, 30 finger bones with curl controls, foot bank pivots, hand and foot parent switches.
- Parent switching and keep-transform work with a small operator (section 7.4).

**Defects and withdrawn claims.**
- **Withdrawn:** "better than Rigify at IK/FK snapping". The difference is Rigify's IK stretch (section 7.3). The own rig is exact only because it has no working stretch.
- **Withdrawn:** "bendy segments save one hop". With handle links counted the bendy leg is 5, and 6 with a parent switch. Blender's depsgraph says 8 steps with or without bendy segments, 10 with the parent switch.
- **Right-arm rows tested nothing.** The right hand stopped 109 to 168 mm short of the target, so the arm was straight. Mirrored poses (15 poses, both sides) restore the claim: 0.0 mm.
- **New defect: no foot bank.** Turning the IK foot about its long axis puts one edge through the floor: 15.7 to 16.1 mm at 30 deg, 36.7 to 37.2 mm at 80 deg (Rigify: 0.0). A data patch fixes it: 2 bones and 2 constraints per foot, 0 hops.
- **New defect: forearm twist breaks when the wrist is bent.** Turning the IK hand about the forearm, the own twist runs backwards between 90 and 105 deg, jumps 26 deg at 120 and flips at 165. Rigify turns evenly. The cause is a Copy Rotation on an Euler Y angle; a swing-twist safe recipe would add one constraint per twist bone (hop effect not checked).
- Other findings: a heel roll of -80 deg crushes the foot mesh (shortest edge 3.5 percent of rest, Rigify 21 percent). Hip and shoulder areas lose more volume (deep crouch -8.8 against -4.8 percent; leg lifted -6.9 against -1.1 percent), probably because the own rig has no pelvis or shoulder bones (the largest differences sit there; the volume loss was not split by region). The foot-roll behaviour differs from Rigify past 60 deg (the own rig pivots on the toe tip; neither sinks).

**Hop budget once production parts are added** (reviewer's hop code; hops max (median), deform bones over 4):

| Rig | Bones / deform | Constraints | Drivers | Hops | Over 4 |
|---|---|---|---|---|---|
| Leg, zero / slider | 22 / 6 | 15 | 0 / 4 | 4 (3) | 0 |
| Leg + foot parent switch | 23 / 6 | 16 | 6 | 5 (4) | 2 |
| Leg, bendy segments | 20 / 4 | 13 | 4 | 3 (3); with handles 5 | 0 |
| Leg, bendy + parent switch | 21 / 4 | 14 | 6 | 4 (4); with handles 6 | 0 |
| Leg + knee and ankle tweaks | 24 / 6 | 19 | 4 | 5 (3.5) | 1 |
| Biped + clavicles + hand parent switch | 76 / 29 | 52 | 18 | 4 (3) | 0 |
| Biped + 4-joint tail | 78 / 31 | 50 | 14 | 4 (3) | 0 |
| Heavy body: spine controls, clavicles, 30 finger bones, no switches | 109 / 59 | 52 | 14 | 4 (2) | 0 |
| ... + foot bank, foot switch, hand switch (to the chest control) | 113 / 59 | 60 | 22 | 5 (3) | 4 |
| ... + finger curl controls | 123 / 59 | 90 | 22 | 5 (4); depsgraph 12 | 4 |
| ... hand switch to the deforming `spine_3` instead | 123 / 59 | 90 | 22 | 5 (5) | 38 |
| Rigify human with fingers (comparison: the heavy biped file, not one of the four Rigify files above; has palms, pelvis, breasts, tweaks, stretch and parent switches) | 410 / 73 | 357 | 193 | 17 (13) | 63 |

Estimate, not built: a realistic production biped without a face is about 150 to 165 bones, 125 to 150 constraints, 35 to 45 drivers, and 5 to 6 hops unless a feature is given up (no foot parent switch, no tweaks, or bendy segments with handles not counted).

**Code needed besides recipes** (measured or read):
- Builder fixes: clear the mesh weight layer after the copy (one line); resolve sockets after all parts exist; drivers on any path (hiding the inactive chain needs this); per-bone rotation modes (every pose bone is XYZ now); a mirroring rule (both sides use the same recipe with world-fixed axes); widgets and collection rules.
- Operators that are code: IK/FK snap (about 40 lines, plus the measured-matrix fix); keep-transform parent switch (about 15 lines); in-place rebuild (about 70 lines, must re-create drivers, rename mapping not built).
- A design-rule check in the builder (hop count, switch targets on controls), because the budget breaks silently.
- A weight policy for rebuild.

## 11. Cost under each of the four options of #7168

Evidence only. "Own" means work we would do ourselves. Numbers are from sections 4 to 10.

| Item | Option 1: own light part recipes as plain data | Option 2: Rigify | Option 3: CloudRig | Option 4: own placement and handling on an existing engine, own recipes only where the light rig rule needs them |
|---|---|---|---|---|
| Hops, limit 4 | Light leg 4, light biped 4, none over 4. Production human with fingers and switches 5 (4 deform bones over 4); 5 to 6 is the estimate for a full body. A switch aimed at a deforming bone can raise the deform bones over 4 from 4 to 38 of 59 (all at 5) | As built leg 9, biped 13, dog 14. Lightest by options leg 8, biped 9 (spine and neck as plain FK chains; 12 with Rigify's spine). FK only: leg 2, biped 4 | As built leg 7, biped 10. Lightest by options leg 5, biped 8 | Floor stays that of the engine: Rigify 8 / 9, CloudRig 5 / 8, Auto-Rig Pro 7 / 7 (lightest made with a session-only stand-in; as built also 7), Mixamo's rig 5 (3 with three hand edits re-applied after every press), Rig Creator chains 3 / 5 (bare). Lower only by replacing parts with own recipes, or by a fork of the engine |
| Size, one leg | 22 bones, 15 constraints, 0 drivers | 49 / 50 / 19 (lightest 42 / 40 / 15) | 53 / 48 / 53 (lightest 35 / 30 / 16) | Engine's size unless parts are replaced: Auto-Rig Pro 85 / 59 / 53 (lightest 57 / 59 / 53), Mixamo 31 / 28 / 32 |
| Size, light biped | 74 bones, 50 constraints, 0 drivers | 222 / 209 / 113 (lightest 176 / 154 / 66) | 242 / 208 / 264 (lightest 160 / 138 / 58) | Auto-Rig Pro 338 / 256 / 194; Mixamo 98 / 84 / 100; Rig Creator template 962 / 848 / 250 |
| Drivers without Python | Yes (0 to 14, all simple) | Yes, all 19 / 113 / 40 / 146 | Yes, 0 need Python | Yes for all engines; Rig Creator's template reads an add-on property group |
| Rebuild keeps animation (engine alone) | No: the builder deletes every action | No: Generate unassigns the action, deletes NLA, resets unkeyed switches | Only the active action with every switch keyed; NLA, unkeyed switches, user edits, renames lost | Auto-Rig Pro yes for moving bones, its structural dialog fails; Rig Creator template yes but frame-dependent, chains no; Mixamo no |
| Rebuild with our wrapper | About 70 lines in place; drivers must be re-created; renames not tested; weight policy open | About 400 lines; exact on the three cases; rename map is a heuristic on Rigify's naming rule (two earlier versions failed silently) | About 330 lines; exact on leg and biped; option changes that rename or turn controls not covered | Measured on Rigify, CloudRig, Mixamo (9 steps), Rig Creator, Auto-Rig Pro (rename-back, merge groups) |
| Weights after a proportion or structure change | Ours | Ours (Rigify never touches weights) | Ours; option changes rename deform bones | Ours in every engine tested |
| What we own beyond the engine | Everything: builder, fitting, description, snap operator, switch operator, rebuild, design-rule check, widgets, mirroring | Fitting the metarig to the mesh, the rig description, rebuild wrapper, snapping without the UI script, weight refit. Depth cannot be owned without a fork of Rigify's limb rig | Fitting the metarig, the description, native snapping and parent switching (CloudRig's are Python operators), wrapper. Depth cannot be owned without changing CloudRig's component code, which makes it a fork (the whole add-on is about 50,000 lines of GPL-3 Python) | Fitting, description, snapping, parent switching, wrapper, and a post-process or recipes to reach 4 hops that is re-applied after each press (Auto-Rig Pro, Mixamo) |
| User dependency | None | None to evaluate; the UI script in the file needs auto-run for snapping | None to evaluate; the user installs an extension to regenerate | Auto-Rig Pro and Rig Creator are paid; Auto-Rig Pro's limb-template file is marked as not freely redistributable (whether bundling is allowed is not settled); Mixamo's rig is one fixed human template (no quadruped, wing, tail or hand) |
| Licence | Ours | GPL-2.0-or-later, bundled | GPL-3.0-or-later; a build containing it must ship under GPL version 3 or later (section 9) | Per engine, section 9 |
| Not yet shown | Tweaks, length-keeping stretch, hiding the inactive chain, face, weight quality, rebuild after a rename | Rigify's paw and tail at lightest settings; behaviour quality of the lightest variants | The 14 other files; snapping accuracy; a metarig roll fix for the 3.9 deg foot offset | Auto-Rig Pro snapping and Smart placement; Rig Creator template with renamed `base_*` bones |

Option 4 by engine:

| Engine under option 4 | What the engine gives | What stays ours |
|---|---|---|
| Rigify | Whole limb, spine, finger, paw and tail generators, tweaks, stretch, widgets, UI script | Fitting, description, wrapper, snapping, weights; depth 8 / 9 at best |
| CloudRig | Generator with about 27 component modules, action-keeping regenerate (active action only) | Fitting, description, snapping, parent switching, wrapper; option changes that rename or merge deform bones lose weights (Stretch Segments 2 to 1: 73 vertices unweighted); depth 5 / 8 at best |
| Auto-Rig Pro | Rebuild that keeps animation for moved bones, human, dog, horse, bird presets | Landmark fitting of reference bones; a post-process to strip the stretch twin, foot roll and display drivers, re-applied after every press; stand-ins or patches for release 3.72.37, whose Limb Options dialog breaks on this build; paid dependency |
| Rig Creator | Chains: a thin layer (controls, Copy Transforms, IK). Template: a large product | Chains: wrapper, switches, roll, snapping. Template: pose-safe Reset wrapper, a stand-in property group or a hard add-on dependence, the 21 stale drivers (harmless leftovers), 12 hops (tester) |
| Mixamo add-on's rig | One operator that adds a control layer to an existing plain skeleton; skeleton, names and weights untouched | Fitting with rolls and the IK rest bend, a strip operator, the 9-step wrapper, hop-reducing edits re-applied after every press, snapping, parent switching (none exists), guards against silent partial builds; fixed Mixamo bone names |

## 12. What the rig description (#7167) must be able to say

Each item is derived from a finding. This section is evidence for the decision, not a design.

1. **Identity of source bones that survives renames.** Finding: a renamed source bone breaks curves, vertex groups or the build in Rigify (4 of 22 curves, 229.5 mm), CloudRig (365 mm, 418 to 784 mm child jump), Auto-Rig Pro (limb silently skipped), Mixamo's rig (limb silently skipped), Rig Creator chains (14 of 21 curves unresolved). Wrappers that held a stable ID per source bone, or a naming rule, restored every case to 0.0 mm. The description must carry an ID per bone that does not change with the name.
2. **Switch states, and where each switch property lives.** Finding: switches only set and not keyed reset to defaults on Rigify (35.4 mm), CloudRig (841 mm in FK), Mixamo's rig (829 mm, after stripping by script and pressing Create Control Rig, action re-assigned). The Rig Creator template stores them in an add-on property group, so, by the tester's count, 12 of 21 controls do nothing without the add-on; the pose then differs by up to 254.6 mm. Rig Creator's review: switches as ID custom properties (`["ik_fk"]`) on the object or a bone evaluate in any copy of Blender. The description must say, per switch: the owner (bone or object), the property path, the kind (ID custom property or registered group), the default, what each value means, which constraints or drivers it controls, and whether it is keyed.
3. **IK stretch state.** Finding: Rigify's IK has stretch on, the segments shrink to 0.977 when the target is in reach, and a generic snap is off by 27.2 mm; with stretch off 0.051 mm. Any non-zero stretch shrinks the segments (2.0 to 2.3 percent after the FK-to-IK copy; 3.7 percent at the foot-up pose, own tester only). The description must say whether stretch is on, which bones carry the stretch setting, and the expected segment scale at rest.
4. **Both routes of a limb.** Finding: each engine builds IK and FK as two routes to the deform bones (Copy Transforms or Copy Rotation constraints, one per mode, in Mixamo's and the own recipe, the original-bone blend in Rigify and CloudRig, a constant IK influence with FK on top in Auto-Rig Pro). Snapping needs: the pairs (control, result bone) for each mode, the IK end control, the target the control stays rigid to (the "via" bone), the pole, the zero list (roll controls). The description must list both routes per limb and which control moves which part in FK and in IK.
5. **Rest offsets.** Finding: the generic snap works with one rest offset per control (`M_control = M_source R_via^-1 R_control`, 0.0038 to 0.057 mm). The description must hold the rest matrix or the offset of each control relative to the bone it drives.
6. **What a rebuild must restore.** Finding: the buttons lose or change the action and slot, NLA tracks, unkeyed switch values, rotation modes, B-Bone and IK-stretch settings, control-shape scale, user constraints, drivers and custom properties, bone-parented children, vertex group names, and hand edits. Reset Armature in Rig Creator depends on the frame it is pressed on, so a rebuild must run at the stored pose. A generator must also restore drivers it deletes (own recipe: 4 of 4). The description must name what is generated (so a rebuild can tell it from the user's own edits) and keep a record of the last generation, from the first generation on.
7. **Weights and parts.** Finding: no engine refits weights; removed parts leave mesh behind (84 and 104 mm) until the groups are merged into the nearest surviving deform ancestor (0.005 and 0.001 mm); added deform bones have no vertex group. The description must say which deform bone belongs to which part and which vertex group, so groups can be merged or created. The "which mesh area belongs to which part" question in #7167 and the highlight-by-weight note both touch this.
8. **Parent switching.** Finding: keep-transform needs only "property X switches bone Y" (0.0005 mm). The switch targets matter for depth: a target on the deforming spine bone put 38 of 59 deform bones over 4 hops (4 before). The description must hold the property-to-bone link and the parent options, and mark which bones are controls and which are deform.
9. **Rotation modes and locks.** Finding: a press resets controls from Euler to quaternion in Rigify (keys then drive nothing; measured on the biped, where the Euler modes come from the test setup script), and the own builder sets XYZ everywhere. The description must record the rotation mode of each control.
10. **Mirrored parts.** Finding: Auto-Rig Pro builds the right side from the left (on the biped a left edit moved the right leg; tester's run); the own builder has no mirroring rule and the bank patch uses the same axis on both feet (its direction per side was reasoned, not measured). The description must say which parts mirror and which side is the source.
11. **A "supported rig" check.** Finding: "no text block in the file" is not a test of self-containment. The Rig Creator template has no text block, yet without the add-on all 250 drivers fail to resolve and the IK pose is 254.6 mm off; rewriting the driver paths breaks the rig for a user who has the add-on (865 mm in the FK pose). The description must let a check tell, with no add-ons and scripts off, whether every driver variable resolves through data Blender defines (built-in properties, or ID custom properties written as `["name"]`), and name the add-on property group when one does not. The Rig Creator review also proposes a five-step check; that is a design proposal and stays in the review.
12. **Version and baseline.** Finding: the wrapper needs the record of the first generation; without it Rigify's wrapper undoes a metarig parameter change, and CloudRig user edits cannot be told apart. The description needs a version number from the start, and the rebuild needs to know what an older version recorded.
13. **Design rules the budget depends on.** Finding: the hop budget breaks silently with one choice of switch target. The description should be checkable for hops, by marking controls, deform bones and mechanism bones.

## 13. What the reviews overturned

| Entry | Tester's claim (not used in this document) | What the reviewer found |
|---|---|---|
| Harness | Every rig is at most 2 levels deep ("levels" view) | The view deleted parent edges. With parents free: Rigify leg 9, biped 13; own leg 3, arm 2 (first version of the recipe). Blender's depsgraph agrees in direction |
| Harness | The own leg's IK costs more than the Rigify leg; the Rigify biped costs about as much as a 200-bone chain | Depends on which controls are keyed. With every bone keyed, own leg (first version) 0.207 ms vs Rigify 0.264 ms; the biped is 3.3 times the 200-bone chain. Timings are not repeated here |
| Harness | The first own leg was a fair option 1 | Knee left the pole plane by 105 to 161 mm with the foot turned, toes sank 23.5 to 50.8 mm in roll, FK keys leaked into IK. Version 2 fixes these |
| Rigify | Hops 1 to 3 (tweak stage) can be dropped, 3 saved | Rigify's own `segments` = 1 saves 1; the other 2 stay inside Rigify. A recipe of ours without tweaks saves all 3 |
| Rigify | The biped adds 4 hops because the leg's parent is the torso | They come from the foot's parent-switch constraint, which lists the head bone among its parents |
| Rigify | Rebuild fix needs the user to re-assign and restore by hand; whether options remove stages not tested | A wrapper of about 400 lines keeps animation on three cases. Options get the leg to 8 and the biped to 9 hops (FK-only: 2 and 4) |
| Rigify | Prepress series: biped and dog rebuild errors 0.0 | Pressing once first hides the reverted hand edits. As saved: biped 70.0 mm, dog mesh 40.6 mm. The hand's 15 finger controls are also reset (the tester listed the biped only) |
| Auto-Rig Pro | Rebuild keeps animation: yes (Match to Rig regenerates the rig) | Match to Rig only moves existing bones, so it never touches animation. The structural rebuild (Limb Options) fails on this build with a `TypeError`. Renamed reference bones are skipped silently. It resets B-Bone segments, IK stretch and shape scale |
| Auto-Rig Pro | The mesh is not refitted (up to 39 mm) | A test artefact: the test moved the bones and not the mesh. At rest the mesh does not move; with mesh and bones scaled together the kept weights follow (0.004 mm in FK; 15.5 mm in IK, which is 10 percent of the keyed 0.15 m offset) |
| Auto-Rig Pro | Dog IK/FK blend "FK mixed over a fixed IK", cause of the `0` expression not found | A constant 1.0 by the add-on's design (two-key driver curve); dead weight, not a fault |
| Auto-Rig Pro | Dog "face about 220 bones" | 72 of its 128 deform bones carry no weight; mostly decoration on this mesh |
| Auto-Rig Pro | Headless stand-ins needed for the button | Not needed for Match to Rig; needed for Limb Options and (per setup notes) append and bind. The dog file is not in the state Match to Rig produces: the first press moves lip bones |
| CloudRig | Rebuild keeps animation: yes | Only for the active action, with every switch keyed, and no renamed or re-oriented control or deform bone. NLA lost, unkeyed switches reset (IK pose 28.7 mm leg, 50.1 mm biped; FK pose 841 mm leg, 801 mm biped; the tester's 22 to 51 mm is an IK-pose range), user edits lost, renames break keys and weights |
| CloudRig | The lightest rig would be about 3 hops | Through CloudRig's own options: leg 5, biped 8 |
| CloudRig | The small pole effect is caused by "Flatten IK Chain"; display bone offset unexplained | The Rigify rig of the same subject has the same rest bend (knee 5.5, elbow 6.3 deg), so the almost straight landmarks are the cause. The display bones are only control-shape transforms (0.16 to 1.6 mm), no effect on deformation |
| CloudRig | Torso moves "up" 0.05 m; configs match Rigify's | `TORSO-Spine` local Z is world forward: the torso moves forward. The IK hand move is mostly down; the arm pole move mostly up |
| CloudRig | 15 generator warnings (not read) | One real defect in the leg file (a parent-switch slot to a missing bone); the arm "IK mismatched with FK" traces to the test file's hand-roll fix; the "drivers require Python" warning is false here |
| Rig Creator | Dead drivers and a hard wall: the template cannot be kept alive without the add-on; follow switches do not work even with the add-on | Softened. The 21 dead drivers are a defect of the add-on's own template asset, harmless leftovers. Parent switching works with the add-on (each dead hand and foot driver has a working twin; moving a follow switch moves the hand or foot 100.0 mm). The switch properties live in an add-on property group. A stand-in group matches the real add-on in 18 of 19 poses at 0.0 mm. The add-on's "repair" is a migration, not a repair |
| Rig Creator | Template rebuild shifts 9.1 mm on the first press | Depends on the frame: 9.08 mm at frame 21, 5.7 mm at 11, 0.006 mm at frame 1 (Stretch To rest lengths measured in the current pose) |
| Rig Creator | The chain leg's toe is 72 mm under the floor at 25 deg pitch | The test motion, not a fault: a rigid turn gives -71.8 mm. The leg lacks a foot roll |
| Rig Creator | IK stretch is fixed on the chain leg | It is a generator option (default on) with no switch for the animator |
| Own recipe | Better than Rigify at IK/FK snapping | Withdrawn. The cause is Rigify's IK stretch; the own rig with stretch on shows the same 27.2 mm |
| Own recipe | Bendy segments save one hop | A counting artefact. With handle links counted the leg is 5 (6 with a parent switch) |
| Own recipe | Right-arm rows pass | They tested nothing: the hand stopped 109 to 168 mm short and the arm was straight. Mirrored poses pass |
| Own recipe | Generic snap operator is data only | It is data plus two-bone-limb code, and fails (122 mm) with a parent switch on the IK control |
| Own recipe | (not found by the tester) | Two defects: no foot bank (15.7 to 37.2 mm through the floor); the forearm twist breaks when the wrist is bent. Also stale weights in the builder's mesh copy |
| Mixamo add-on's rig | 5 to 4 hops is free (Child Of to a parent link) | Also needs the 84 shape drivers removed. Alone it leaves 5, because a shape driver becomes hop 5 |
| Mixamo add-on's rig | It cannot build legs-only or single-leg rigs | It can: a six-bone skeleton gives a 31-bone leg |
| Mixamo add-on's rig | Snapping needs add-on code | A generic method with no add-on code gives the same result (0.0038 mm IK to FK, 0.057 mm FK to IK) |
| Mixamo add-on's rig | The 81 mm / 20 deg FK-to-IK error comes from the add-on's animation route | It comes from the biped FK config: both elbows bent backwards by 18.7 deg. With natural elbows the add-on's own snap reaches 0.062 mm |
| Mixamo add-on's rig | The missing piece for rebuild | A nine-step wrapper works. Re-assigning the action alone is not enough (194 mm keyed, 829 mm only set); switch values and rotation modes must be restored too |
| Mixamo add-on's rig | Leg pole is Child Of the master; Reconnect moves 21 and 43 mm; headers are GPL | The leg pole is Child Of the foot control and the arm pole Child Of the hips; Reconnect moves 29.8 and 59.7 mm with another action; only `__init__.py` has a header (GPL-2.0-or-later, the manifest says GPL-3.0-or-later) |

## 14. Not checked

- Timing of real rigs with more than one thread (section 3b used synthetic rigs), with meshes and with drawing, and rebuild times (section 3a lists what was timed). The rough operator times in the reports were taken on a busy machine and are left out.
- Viewport drawing cost (custom shapes, visible bones, overlays). Background mode has no viewport.
- Weight quality and mesh shape in large poses, in every engine.
- Face rigs.
- Other subjects: only the files named in section 3 ran; 14 more exist for each of Rigify, Auto-Rig Pro, CloudRig and Rig Creator, and 4 more human bodies for the Mixamo add-on's rig.
- Rigify's snap operators and panels (they need the UI script running); CloudRig's, Auto-Rig Pro's and Rig Creator's snap operators. Rig Creator's `LEGS_IKAFK_L` returned FINISHED and changed nothing in background mode; whether it works from the interface is not known.
- Rigify's paw and tail rigs at their lightest settings; behaviour quality of the lightest variants beyond "the IK foot still moves the foot 150 mm".
- Auto-Rig Pro: editing a `.r` reference bone; rebuild after changing a preset or limb count other than via the patched dialog; Smart auto-placement; the separate Rig Tools add-on; the purchase terms; restoring B-Bone, IK-stretch and shape-scale settings by a wrapper; the cause of sub-0.1 mm differences after a press.
- CloudRig: whether a metarig roll fix removes the 3.9 deg foot offset of the no-bendy variants; a wrapper converting keys after a control turns; edits in Edit Mode on the generated rig. CloudRig is not bundled with this build (not found in the checkout).
- Rig Creator: depth, sizes, configs and licence texts were not re-checked by the reviewer; a stand-in and the real add-on registered together; the add-on's update callbacks in the interface; template rebuild with a renamed or added base bone; the other six human bodies.
- Mixamo add-on's rig: the snap and bake operators; Apply Animation with a real animation file; the wrapper on the heavy biped; user edits to engine constraints or control shapes through the wrapper; why the split file holds 23 widget objects and a fresh press 31; the 829 mm pose move seen once in an early probe (after a Reconnect) when switch values were changed by script before entering Pose Mode.
- Own recipe: harness sections E and F on the version 2 files; weight quality; rebuild after a renamed bone; quadruped, wing, hand, foot and head subjects; bank direction per side; splitting the volume loss by region.
- Interface undo of a wrapped press, in every engine. Multi-slot actions except CloudRig.
- Rigify: a dry-run rename map (the final map is unproven beyond 5 renames); the pole moves of the biped and dog configs in isolation; the plain-Blender check was not repeated by the reviewer.
- Motion parity: the CloudRig configs copy Rigify's channel choices; Auto-Rig Pro's and Mixamo's key other axes for the arms (Auto-Rig Pro moves the IK hand inward and down and turns it about world Y; Mixamo bends FK elbows backwards in the biped config and moves IK hands up and in). The legs match across engines, the arms do not, so biped timing rows compare different arm poses.
- Left open by the reviews: the 21st "no response" driver on the Auto-Rig Pro dog (the jaw retract scale driver; the reviewer explains only the 20 constant drivers). The wording of how a custom-property read counts in the hop rule differs slightly between reports ("one hop to a leaf" in some, "0 hops" in others); the maximum hop numbers agree either way.

## 15. Credits

Taken from the add-ons' own texts, as quoted in the reports. Authors for Rigify, Auto-Rig Pro and Rig Creator were read from the add-ons' own `__init__.py` and `blender_manifest.toml` (headers and manifests only).

- **Rigify.** Add-on bundled with Blender and with this build, version 0.6.10. Licence line in `__init__.py`: `GPL-2.0-or-later`. Copyright 2010-2023 Blender Foundation (SPDX line in `__init__.py`); `bl_info` author "Blender Foundation"; original authors named in the same file: Nathan Vegdahl, Lucio Rossi, Ivan Cappiello, Alexander Gavrilov.
- **CloudRig.** Copyright 2019 to 2026 Demeter Dzadik and Blender Studio (from the `copyright` field of `blender_manifest.toml`; the `LICENSE` file is the plain GPL v3 text with no copyright line). Licence GPL-3.0-or-later.
- **Auto-Rig Pro 3.72.37.** A sold add-on. By Artell (`bl_info` author and manifest maintainer). Copyright 2016-2024 Lucas Veber (`copyright` field of `blender_manifest.toml`). Manifest licence list: `SPDX:GPL-2.0-or-later`, "Royalty Free", "CC0".
- **Rig Creator 1.5.3.** A sold add-on. By Edward Ureña (`bl_info` author and manifest maintainer). No copyright line in the files read: the manifest's `copyright` field is the commented-out template, and the `__init__.py` GPL header (version 3 or later) names no holder. Manifest licence `SPDX:GPL-2.0-or-later`.
- **The Mixamo add-on ("Mixamo Rig" 1.2.3).** Manifest copyright "2024 Adobe, Tyler Walker" and "2021 Adobe". Its README says it is based on Adobe's "mixamo-in-blender" add-on. "Mixamo" is an Adobe service name.
- **Own recipe.** Ours.
