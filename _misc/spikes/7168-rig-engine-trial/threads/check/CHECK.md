# Independent check of the depth and threads experiment

Analysis only. Nothing was re-timed and no extra run was made. All numbers were recomputed from the 15 raw result files
(3 rounds x 5 thread settings, 34 arrangements each) with `recompute.py` and `extra.py` in this folder. Their output is in
`recompute_out.txt` and `extra_out.txt`. Source facts were read in the Bforartists checkout (branch merge-week49, the
build's own hash).

## Verdict

- The numbers are right. All 340 cells of the main tables, all 10 deepest/shallowest ratio rows, all 34 default/one-thread
  rows and all 8 per-level lines reproduce exactly. Each raw row's median, minimum and maximum match its 5 blocks.
- The rigs do what is claimed. Same bones, same constraints or drivers, same keyed controls, same parent depth in every
  arrangement. The chains are real chains in the dependency graph, and every bone is re-evaluated in every arrangement.
- `-t 0` is 16 threads on this machine (16 cores, no hyper-threading). `-t` does govern the dependency graph's threads.
  `-t 1` is a special case: it runs without the thread pool at all.
- Two claims say more than the data:
  1. "One extra level costs 1.2 to 1.8 us (constraints), 1.5 us (drivers)." The average is set almost entirely by the
     single-chain arrangement. For depths up to 16, drivers cost nothing measurable, and constraints cost about 1 us per
     level (64 bones) or a flat 20 to 45 us that does not grow with depth (256 bones).
  2. "For small rigs the default thread count is slower than one thread even when shallow." True for Copy Transforms in
     both measures and for drivers on the update. Not true for drivers on the frame step (0.99 to 1.11 x) and the
     opposite for independent IK limbs (2.5 to 3.6 x faster). It held at 513 bones too, so it is about light operations,
     not small rigs.
- The experiment's own section text was not found in any saved file (tables.md, logs, results). The claims were checked
  as given with the task. A corrected section is at the end.

## 1. Mismatches

| Claim | Data | Fix |
|---|---|---|
| Constraints 1.2 to 1.8 us per level at default | update 1.17 / 1.78; frame step 0.95 / 1.55 | "1.0 to 1.8", and say it is an average over 64 or 256 levels dominated by the single chain |
| Drivers 1.5 us per level | 1.42 to 1.51 (both measures) | fine as an average, same caveat |
| IK serial link about 60 us | 59.9 (frame), 60.6 (update) at default; 28, 44, 51 at 2, 4, 8 threads; -1 at one thread | say it is the default-thread value and that it is lost overlap of one IK solve (about 56 us) |
| One thread: no cost | -21 to +1 us over all depths (-3 to +1 %) | fine; deeper was slightly cheaper if anything |
| Small rigs slower at default even when shallow | constraints 1.34 to 2.66 x; drivers update 1.60 to 1.91 x; drivers frame step 0.99 to 1.11 x; independent IK 0.28 / 0.40 x | qualify by operation type; drop "small" |
| No knee near 4 levels | supported | add that the curve is not linear: the cost sits in the last doubling |
| Default = 16 threads (assumed) | confirmed by code and CPU (16 cores, 16 logical) | state as fact |

## 2. Do the rigs do what is claimed?

From the builder code and the stored checks:

- Set A and B: 1 root + N controls + N deform bones, all parented to the root (parent depth 1 everywhere). All N
  controls keyed in every arrangement, used or not. Constraint or driver count N in every arrangement.
- k = N: chain length 1, so bone d_i copies control c_i. Every bone still has its Copy Transforms (or driver). Stored
  check: the last bone of chain 0 has the world matrix of c0 (difference 0.0) in every arrangement.
- Copy Transforms on a bone of the same armature waits for the target's final bone operation (BONE_DONE), unless both
  share an IK root (none here). So k = 1 is a true chain of N. Two real operations per level sit on it (constraint
  stack, bone done).
- Set B drivers: type Averaged Value, one Single Property variable, no expression, so no Python. The variable reads
  `pose.bones["X"].rotation_euler[0]`. The dependency graph maps that read to the source bone's local-transform node,
  and the driver's write to the driven bone's local-transform node. So the chain is driver, bone local, driver, bone
  local... One real operation (the driver) per level; the bone-local node is a no-op. Drivers on different bones get no
  extra driver-to-driver links (those exist only for drivers writing the same array). Stored check: the last driven
  value equals the control (0.49999994 against 0.5) right after a jump from frame 11 to 21, so the order is correct.
- Set C: 49 bones, 8 IK (chain 3, pole) + 8 Copy Location in both versions; all poles and source bones keyed in both.
  Serial: limb i's target copies the tail of limb i-1. The target waits for that bone's BONE_DONE, which waits for the
  previous IK solver. A true chain of 8 solves. Stored check: target of limb 1 equals the tail of limb 0 exactly.
- Hidden shared dependency in the independent version: none that serialises. Each limb has its own IK root, so each has
  its own solver node. The shared root bone is not part of any IK chain, so no "IK Chain Overlap" link is made. The one
  shared IK init node runs once before all solvers in both versions. The speed-up 458 -> 249 -> 156 -> 122 us at
  1, 2, 4, 8 threads confirms the solves run side by side.
- Not perfectly equal: the IK targets are out of reach in both versions (3.5 to 3.8 units from the limb root, chain
  length 3.0), but at different distances, so solver iterations may differ. At one thread the two cost the same within
  2 % (serial 8 us cheaper). Negligible.

## 3. Does the loop measure evaluation?

Yes, in every arrangement.

- Frame step: the time source tags the animation, which tags each keyed control's bone. Blender's flush rule: when any
  bone component is tagged, the pose's entry node is also queued, and that node links to every bone's local node. So
  every bone of the armature is re-evaluated on every frame, whatever depends on what. Shallow arrangements cannot skip
  work. Unused controls in k = 1 are evaluated too.
- Update: `update_tag()` with no argument tags every component of the object except animation, including the
  copy-on-evaluation of the object. Every bone and every driver re-runs; the object is also re-copied each time
  (a per-bone cost that does not depend on depth).
- Side note for the earlier timing check: within one armature, keying only the controls does not reduce the set of bones
  evaluated. It reduces the F-curves evaluated. Drivers that read custom properties are a separate case.

## 4. What `-t` does

Read in the source (creator, blenlib, depsgraph):

- `-t N` is parsed in the environment pass, before the task scheduler starts. It sets a global override.
- At start-up, if the override is above 0, TBB's `global_control` limits parallelism to N (main thread included). If it
  is 0, no limit is set and TBB uses all hardware threads; Blender's own count is the Windows processor count.
- This CPU: AMD Ryzen 9 7950X, 16 cores, 16 logical processors (SMT off). Results files record 16. So default = 16.
  The TBB pool size itself was not printed at run time.
- The dependency graph pushes each non-empty operation as its own task into a TBB task pool; children are pushed when
  their inputs are done. No-op nodes are skipped inline.
- With `-t 1` the task pool sets `use_threads = false`: no TBB group, every task runs inline on the main thread. So one
  thread is a different code path, not "TBB with one worker". Part of the one-thread advantage is not paying for the pool.

## 5. "More threads make small rigs slower"

Default (16) against one thread:

| Arrangements | frame step | update |
|---|---|---|
| A, Copy Transforms, any depth, 129 or 513 bones | 1.34 to 2.22 x | 1.82 to 2.66 x |
| B, drivers, all but one chain | 0.99 to 1.11 x | 1.60 to 1.91 x |
| B, drivers, one chain | 1.61 to 1.63 x | 2.15 to 2.34 x |
| C, independent IK | 0.28 x | 0.40 x |
| C, serial IK | 1.22 x | 1.33 x |

- Default slower than one thread in 93 of 102 round pairs (frame step) and 99 of 102 (update). Default was the slowest of
  the five settings in 31 of 34 arrangements (frame step) and 33 of 34 (update).
- 4 or 8 threads beat one thread for drivers on the frame step (0.73 to 0.84 x). Constraints gain nothing (0.93 to 1.0 x
  at best).
- Block size: not a bias between thread counts; every count uses the same loop. Reasoning: back-to-back evaluations keep
  the worker threads awake; real playback has pauses and the workers must be woken, so the real overhead is likely the
  same or larger. Not measured.
- Background mode: the depsgraph threading code has no background-only branch (read in the source). Drawing is absent.
  Not measured with a window.
- Machine load: 5 other Blender/Bforartists processes, 2.5 to 9.6 % CPU before each run. With 16 threads on 16 cores,
  any other load delays a worker; this may hurt the default more than 2 to 8 threads. Not separable here. Rounds agreed
  within 1 to 3 % at the default.
- Reasoning: the 7950X has two 8-core dies; at 16 threads hand-offs cross dies. That may explain why 16 is worse than 8.
  One machine only.
- Real light biped (reasoning, not measured): it mixes light operations (lose with threads) and 2 to 4 IK limbs (gain
  if independent). Net likely within a few tenths of a millisecond of one thread, under 1 % of a 24 fps frame.

## 6. Cost against depth

Extra time over depth 1 (k = N), same thread count. Median of 3 per-round paired differences, us. Noise of a
difference: about +-5 us (64 bones), +-10 to 20 us (256 bones). Percent of the depth-1 time in brackets.

Default threads, frame step:

| Set | depth 1 | 2 | 4 | 8 | 16 | half (2 chains) | one chain |
|---|---|---|---|---|---|---|---|
| A, 64 constraints | 167 | -1 | +2 | +7 (4 %) | +12 (7 %) | +25 | +60 (36 %) |
| A, 256 constraints | 632 | +22 | +19 | +23 | +25 (4 %) | +96 | +396 (63 %) |
| B, 64 drivers | 169 | -3 | -3 | -1 | -3 | +6 | +90 (53 %) |
| B, 256 drivers | 678 | +15 | -18 | -28 | -20 | +29 | +366 (54 %) |

Default threads, update:

| Set | depth 1 | 2 | 4 | 8 | 16 | half | one chain |
|---|---|---|---|---|---|---|---|
| A, 64 | 276 | +3 | +6 | +9 | +15 (6 %) | +26 | +68 (25 %) |
| A, 256 | 1086 | +30 | +26 | +44 | +30 (3 %) | +137 | +453 (42 %) |
| B, 64 | 326 | -0 | -8 | -6 | -13 | +12 | +94 (29 %) |
| B, 256 | 1335 | +7 | -32 | -40 | -38 | +36 | +386 (29 %) |

One thread: every depth within -21 to +1 us of depth 1 in both measures.
2, 4, 8 threads, depth 2 to 16: constraints -18 to +49 us; drivers -60 to +12 us (chains of 2 to 32 were often faster
than fully side by side).

- The curve is not linear in depth. Most of the cost sits in the last doubling (two chains to one): 300 of 396 us,
  337 of 366, 35 of 60, 84 of 90 (frame step). Shallow depth matters less than the average suggests, not more.
- Dividing by N - 1 is not a fair cost per level for 4 to 13 levels. Measured for depth up to 16: drivers about 0;
  constraints about 1 us per level, 0.8 to 1.4 (64 bones) or a step of 20 to 45 us at depth 2 that stays flat to 16
  (256 bones).
- From 4 to 16 levels: about -6 to +10 us across the sets and measures.

## 7. Wording

- Section text not found in saved files; the claims as given with the task were checked (table in section 1).
- Claims more than the data: the per-level averages read as a constant cost per level; "small rigs"; the IK link value
  without its thread count. Missing: one-thread runs bypass the pool; the machine was shared; one CPU type.

=====BEGIN THREADS SECTION=====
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
=====END THREADS SECTION=====
