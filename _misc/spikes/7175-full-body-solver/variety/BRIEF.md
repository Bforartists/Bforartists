# Rig variety round: common test instructions for every tester and reviewer

## What this is
"Puppet Pose" is a research prototype (Python inside Bforartists, a Blender fork; `bpy` API): a full-body IK pose tool. The animator drags a joint, the body follows like a puppet; pins hold other parts in the world, locks keep joints rigid. An in-memory "puppet" skeleton is solved, a JSON **map** says which rig controls receive the result, the result is written to the rig. So far it is proven on two characters only: a plain biped (no control rig, automatic map) and the Rigify light biped. This round asks: **how does it behave on other kinds of rig, and what does the tool need to know about a rig to work on it?**

The animator's own description of the goal: "full body IK and autoposing, with the ability to add some extra hands to help pose the doll." A good default out of the box on whatever the artist built, then power to adjust.

## Read first
- Kit under test (frozen, do not modify): `<work>/kit/v5_3\code\` (`puppet.py`, `solver\solve_puppet.py`, `MAP_GUIDE.md` is in `v5_3\` or `v5_2\`/`v5_1\`; `check_map.py`, `inspect_rig.py`, `map_fix.py`, `rigtools.py`, `rig_tests.py`).
- `<work>/kit/v5_3\FIX_REPORT_V5_3.md` (overview + animator section) and `v5_3\review\REVIEW.md` (verdict, findings list): what works and what is known to be rough on the two bipeds.
- How the window really calls the kit (copy this call pattern in your harness): `<work>/kit/v5_3\review\scripts\rvw.py` (mouse events every 16.7 ms, `step()` per coalesced event, `settle()` while pending, `polish()` when the mouse rests, `release(250)`; every shown frame measured on the evaluated rig). Reuse it; do not invent a new measuring method.
- How the plain biped gets its automatic map: `<work>/window/v5_3\code\plain5.py` and `<work>/plain-chains/scripts\plain.py` (`auto_map()`, `PlainRig`).
- For the four third-party biped engines: the earlier per-engine work with the old solver, `<work>/kit/v4_1_engines\<mixamo|arp|cloudrig|rigcreator>\` (`ENGINE_PUPPET_V4_1.md`, `maps\`, `review\REVIEW.md`). Start from the best existing map.
- Test rig files (read-only originals; always work on a copy in your own folder): `<rigs>\<engine>__<character>.blend` and `<work>/plain-chains/blends\`.

## Rules (strict, no exceptions)
- **Headless only**: `bforartists.exe -b --factory-startup` with a fresh own `BLENDER_USER_RESOURCES` folder per run inside your folder (see the `run*.sh` scripts in `v5_3\scripts`). Exe: `<bforartists>\bin\bforartists.exe`. **Never open a window.** Never use `--enable-autoexec`.
- **Never kill, signal or touch any bforartists.exe / blender.exe process you did not start yourself.** The maintainer has their own windows open, and other tests are running in parallel.
- **Never install, enable, import or run third-party add-ons** (Auto-Rig Pro, CloudRig, Rig Creator, Mixamo add-on...). Those rigs are tested only as already-generated rigs in the test files, with scripts disabled. Bundled Rigify rigs likewise as already-generated files.
- Use only the test files named here. No other rig files are opened.
- No network. No git. Nothing is published.
- Write only inside your own folder `<work>/variety\<your subject>\` (testers) or its `review\` sub-folder (reviewers). Do not modify the kit, older folders, or other subjects' folders. If the kit must change for your rig to work, make a patched copy in your folder (`code_patch\`), mark each changed line `VAR`, and report the change and why: that is a finding, not a failure.
- If a temp or settings folder cannot be deleted, leave it.
- Other jobs share the machine: timing numbers must come from runs where nothing else of yours is running, and you should say that other jobs may have been running.

## What every tester delivers (in `variety\<subject>\`)
1. `rig\` : working copy of the test file(s), prepared so the tool can start on them (FK mode where the rig has an IK/FK switch; say what you changed in the file).
2. `maps\<name>.json` : the map(s). Say how much was automatic and how much you wrote by hand, in minutes of work and in number of lines, and which facts you had to find out by inspecting the rig (which bone is the hips control, IK/FK switch property, which controls a constraint overrides, rotation modes, limits, bend axes, which chains are limbs, what is trunk and in which order it should join, stiffness, mass). **This list of "facts the tool had to be told" is the most important output of the round.**
3. `check` result of the kit's map checker in every switch state.
4. Headless measurements through the real rig write-back with the `puppet` preset, window call pattern, on **at least eight posing tasks that suit this character** (you design them; each a sequence of 2-5 drags with pins placed between and one mid-drag pin; hand-like mouse paths as in `rvw.py`). Per task: pops (count, worst mm/deg, in reach vs out of reach), pin slip, target miss at release, how far the untouched body moved, lag behind the mouse (ms and mm), rig-versus-solver gap and write rounds per move, step time median / 95th / worst, same-mouse-point revisit error, and anything `unfollowed`. Also the do-no-harm set: a press without movement writes nothing; cancel is exact; the same drag repeated gives the same pose; keyed frames are untouched (key a short animation first); toggling pins/locks with the mouse still moves nothing.
5. Carry modes `rigid` / `hang` / `room` on one trunk drag where they differ, if they apply.
6. Pictures in `pictures\` drawn from the evaluated rig mesh in the style of `v5_3\review\pictures` (reuse `v5_3\review\scripts\drawr.py`), each under 400 KB: at least six end poses (ghost = start, solid = end, pins marked), and one sheet of whatever went wrong. Look at every picture yourself  and say what looks right and what looks wrong (twisted limbs, sideways knees, stretched or folded mesh, legs like stilts).
7. `launch.json` : `{ "blend": "<prepared working copy>", "map": "<map json>", "armature": "<object name>", "notes": "<what the animator should try first and what to avoid>" }` so a window can be opened on it later by someone else.
8. `REPORT.md` in three levels: one overview paragraph; then an artist-level section (what it feels like to pose this character: what works, what is odd, per task, naming the pictures; use a few emoji as markers: ✅ works, ⚠️ rough, ❌ broken, ❓ untested); then technical details (map, facts the tool had to be told, numbers per task with result file names, kit changes if any). End with "what got worse than on the two bipeds", "what the rig description must carry for this kind of rig", and "not tested".

## Honesty rules
- Measure during the drag (every shown frame), not only at release.
- Say "not tested" rather than guessing. Do not relax a test to pass it. When something does not work, give the number, the cause if you found it (file:line), and what you tried.
- Closing note of each tester: verdict in one paragraph (is this character ready for an animator's hands-on try: yes / yes with warnings / no, and why), the table of tasks with the key numbers, the facts-the-tool-had-to-be-told list, kit changes, what you did not test, and the paths of `launch.json`, the report and the three best pictures. Plain language.
