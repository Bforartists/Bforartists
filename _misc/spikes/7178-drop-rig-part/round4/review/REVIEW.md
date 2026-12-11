# Review: #7178 round 4, the rigging kit (`bfa_rigging`) after the first working hands-on

Build: Bforartists 5.3.0 (Blender 5.4.0 Alpha core); plain Blender 5.4.0 Alpha daily for the re-open check. Live tests: 20 real test windows, one at a time, each its own process started with `--factory-startup --enable-event-simulate -p 60 60 1300 800`, settings written once in the background first (as the hands-on launcher does), private settings and temp folders inside `review/`, a timer step machine that quits the window, a watchdog on that one process. 16 windows on OpenGL, 4 on Vulkan, plus 7 launcher self-checks (6 on OpenGL, 1 on Vulkan). Mouse and keys were simulated (`window.event_simulate`). Everything without a mouse ran headless (`-b -Y --factory-startup`, GPU never initialised). The scripts were written for this review (`scripts/`, `work/tests/r_*.py`, `work/tests/rv_boot.py`); from the builder's `tests/live_lib.py` only the event, framing and screenshot helpers were reused. The add-on was run from a copy in `work/` (round 3's from `work/baseline_v3/`), the review patch from `code_patched/`. Every number below comes from a file in `results/`, `work/results/live/`, `logs/` or `work/logs/`; every screenshot named was looked at.

Paths in this file are relative to the review folder.

## 1. Verdict

**Not ready as a whole. Points 1 to 4 are ready with warnings once the review patch is in; point 5 is not ready.**

What works, live on both backends:

- The dense sculpt no longer lags. The first hover freezes the window once for about 0.22 s, with "measuring" on screen. After that the redraw gaps stay under 50 ms along and across the arm, and the release builds in 0.34 s.
- The booleaned arm is found from 12 of 12 seeds. Its bones sit sensibly: elbow at the elbow bend, wrist at the wrist.
- The target logic follows the cursor in every case tried.
- A second arm goes into the same rig.
- The Spine is found from 27 of 27 aims on all four bodies.

Two defects stop the hands-on in its first minutes:

1. **TRY_ME step 3 fails as launched.** The `sculpt` launcher selects the 3k arm, and a selected mesh is the only target. So the 198k arm answers "target: selected meshes only" and nothing lights up. Patched: the launcher now selects nothing.
2. **Posing a built character tears the mesh, and the A-posed female's legs are built in the wrong place.**
   - Posing tears the mesh at the feet, the head and (heavy and light biped) the fingertips, on every body.
   - On the A-posed female, both legs are built down the gap between the legs: knee, shin, foot and toe of the left and the right leg sit on the body's midline. This happened in both the builder's own N7 file and the review's run.

The builder's pose probes count "near vertices follow, far vertices stay" and cannot see either defect.

The review patch fixes four small defects: the launcher selection, a white highlight drawn where a mesh stood before it was moved, a doubled status-bar phrase, and the panel's socket list.

Per hands-on point (the five acceptance criteria):

| point | verdict | evidence |
|---|---|---|
| 1. 198k sculpt no longer lags | **holds** (as launched: blocked by the selection filter, patched) | first hover: one 218 to 219 ms search, longest redraw gap 234 / 244 ms (OpenGL / Vulkan), "measuring" drawn in 1 frame and left on screen during that gap; 82 moves along: gaps at most 34 / 33 ms, searches at most 0.9 / 0.7 ms; 63 moves across: gaps at most 49 / 48 ms; release to rig 0.339 / 0.337 s (`work/results/live/rsculpt_*.json`) |
| 2. booleaned arm found and built sensibly | **holds** | 12 of 12 seeds headless (`results/sculpt_grid.json`), built live; front and side: shoulder at the top cut, elbow at the bend, wrist at the wrist, hand bone into the fingers (`work/screens/rsculpt_vulkan_07_3k_built_front.png`, `08_3k_built_side.png`) |
| 3. target clarity | **holds after the patch**; before it, a stale white highlight after a mesh is moved | 0 redraws with the wrong mesh in fast jumps; front mesh of two overlapping wins; hidden mesh never a target. Before the patch the highlight stayed where a moved mesh had stood (`work/screens/rtarget_opengl_03_overlap_front_B.png`, `rtarget_vulkan_03_...`) |
| 4. second arm on the same rig | **holds**, with a design gap | same armature, both sides, a third part; with no spine the arm hangs from the root bone 1.64 m away at the feet; parts dropped before the spine stay on the root (turning the chest moves the hands 0.0 mm) |
| 5. Spine, Arm, Leg; pose | **does not hold** | light and heavy legs fine, male knee 111 to 120 mm too low, female legs on the midline; posing tears at feet and head on all four bodies (section 4) |

Per subject of TRY_ME:

| subject | verdict |
|---|---|
| `stand` | passes: round 3's acceptance, 13 of 13 checks, both backends |
| `light` | passes: second arm attaches; posing tears a little (6 to 20 edges) |
| `apose` | fails: legs on the midline, mesh tears when a foot moves (496 edges) |
| `sculpt` | fails as launched; passes with the patched launcher |
| `two` | passes; the stale highlight only after moving a mesh (patched) |
| `flow` | builds five parts on the light biped; posing tears at feet, head and hand tips |

## 2. Holds (builder's number, then the review's)

| Claim | Builder | Review (file) |
|---|---|---|
| Proxy of the 198k mesh, whole cache | proxy 124 ms, cache 190 to 195 ms | live: proxy 119 / 120 ms, cache 178.5 / 179.2 ms; headless 128 ms / 201 ms (`work/results/live/rsculpt_*.json`, `results/sculpt_grid.json`) |
| Cold search on the 198k proxy | 27.6 ms median, 35.2 max | 28.7 ms median, 69.3 max, 12 seeds (`results/sculpt_grid.json`) |
| 198k found from seeds | 12 of 12 | 12 of 12 (front and side, 6 places along the arm) |
| Booleaned 3k arm | 12 of 12, 22.9 / 26.3 ms | 12 of 12, 23.6 / 27.3 ms |
| "measuring" shown at the first hover | seen live | 1 frame drawn with "measuring", then the 218 ms build; the text stays on screen during it, both backends |
| Moving along the arm costs little | 0.3 to 0.4 ms | searches at most 0.9 ms (OpenGL), 0.7 ms (Vulkan); the patch is reused |
| Release on the 198k mesh | 0.36 s | 0.339 / 0.337 s; patched copy 0.353 s |
| Round 3's stale highlight was a blocked window, not a wrong target | round 3: 4 of 4 moves right | round 3's add-on on the dense mesh next to the 3k arm: 0 redraws showed the other mesh, but every search on the 198k froze the window 515 to 1,963 ms (`work/results/live/rstale_base_opengl.json`); round 4: one 221 ms freeze, then searches of 0.5 to 0.6 ms, 0 wrong redraws (`rstale_v4_opengl.json`). Simulated moves wait for a freeze, so the real-hand case (cursor moves on, frame frozen) can only be inferred; the claim is consistent with the measurement |
| Target at every move; selection filter | N1, N2 pass | 8 fast jumps (one move each, 40 ms apart): 0 stale redraws; overlap: front mesh wins; hidden mesh: never a target; both selected: both are targets; both backends (`work/results/live/rtarget_*.json`) |
| Second arm into the same armature | N5 | Arm.L, then Arm.R: one rig, attached to the root bone (`rorders_arms_opengl.json`) |
| Spine socket errors | hips 36 to 57, neck 17 to 35, shoulders 2 to 35 mm | hips 35.3 to 52.2, neck 17.2 to 35.2, shoulders 2.1 to 35.2 mm; found 27 of 27 aims on each body (male included) (`results/grid_*.json`) |
| Arm numbers unchanged from round 3 | light 52.2 / 35.0 / 23.2 mm | light 52.2 / 35.0 / 23.2; heavy 41.3 / 36.4 / 29.2; female 10.7 / 10.6 / 12.5; male 24.8 / 32.9 / 35.7 (own grid, 12 of 12 each) |
| Leg without spine, heavy biped | 40 of 40, knee 10 mm | 18 of 18, knee 9.2 mm |
| Description valid; file reopens in plain Blender `-Y` | 0 errors, 0 text blocks | own check, written from the note's rules: 0 errors on heavy, male, female and light five-part rigs; plain Blender: 0 text blocks, 14 drivers, 0 invalid (`logs/reopen_*.txt`) |
| Undo of each part | one step per part | Ctrl+Z twice: 57 → 36 → 23 bones; Ctrl+Shift+Z twice: 36 → 57; vertex groups 20 → 14 → 9 → 14 → 20 (`rorders_undo_opengl.json`) |
| First drag of a fresh window needs no click | 1 wiggle | the drag started on the first small move in 16 of 16 drag windows |
| Round 3's acceptance | L1 to L7 pass | own run: shelf switch both ways, socket drop, wrist socket (roots on DEF-hand.R), Ctrl+Z / Ctrl+Shift+Z, wheel, F, Esc, release over the shelf, click then click: 13 of 13, both backends (`rregress_*.json`) |
| Nothing temporary left | stated | after two builds on the sculpts: no `bfa_proxy_tmp` or `tmp_*` objects, 0 orphan meshes, 0 orphan armatures |
| Launcher starts every subject | 3 self-checks | 6 of 6 subjects `KIT READY ... shelf=VIEW3D_AST_bfa_rig_parts` (OpenGL; the review copy adds `--enable-event-simulate`) |
| A drop in Pose Mode | stays in Pose Mode | Leg.R dropped in Pose Mode on a four-part rig: built, mode after: POSE |
| A spine dropped twice | refused | "this rig already has a spine", nothing built |

## 3. Changes (claims that do not hold, or are overstated)

1. TRY_ME step 3: "Drag the Arm over the 198k-vertex arm: the first time the status bar says 'measuring ...'". As launched, the launcher selects the 3k arm, so the status bar reads "target: selected meshes only (the mesh under the cursor is not selected) (target: selected meshes only)". Nothing is highlighted, and a release builds nothing. Seen on OpenGL and Vulkan (`work/screens/rsculpt_opengl_02_over_198k_launcher_selection.png`). The launcher also frames only the 3k arm, so the 198k arm is half off screen (`00_launcher_view.png`). Patched.
2. FINDINGS overview: "On the light biped and the A-posed female the full flow works live ... every control deforms the mesh and far vertices stay still". On the female, both legs are built on the body's midline.
   - DEF-shin, DEF-foot and DEF-toe of the left AND the right leg sit at x = the body's centre. Only the thighs start at the hip sockets.
   - Source: the builder's own saved N7 file and the review's live run (`logs/bones_builder_flow_female.txt`, `logs/bones_r_flow_female.txt`).
   - Screenshots: one bone chain runs between the legs (`work/screens/rflow_female_opengl_03_built_front.png`), and the posed right leg tears from the hip down (`07_posed_hips_knees_closeup.png`).
   - The builder's N7 picture (`../screens/n7_opengl_07_posed.png`) shows the same.
3. FINDINGS 3.6 / 3.8: "In the flow the leg is found from the hip ring on all four bodies". The leg is found, but the knee is 111 to 120 mm off on the male (own grid; the builder's own table says 115 mm). On the female, 10 of 16 found legs lie between the legs and 2 are on the wrong side (`results/grid_female.json`). The builder's table had 80 / 78 / 76 mm for the female's hip, knee and ankle. The female's hips are 69 mm from the midline, so those numbers are the midline too.
4. TRY_ME: "with the cursor on the thigh and no spine it fails on the A-posed female (4 of 40 drops)". The builder's own file (`../results/m1_leg_female_persp.json`) says found 4 of 40 and wrong 4 of 4, which means it fails in 40 of 40. Review grid: thigh 0 of 6, shin 0 of 6, foot 4 of 6, and those 4 are off by hip 252 mm and knee 316 mm.
5. FINDINGS: "the head has no part, so it moves a little with the spine". The head tears. With spine_1 turned 0.25 rad, the edges stretched over 2x were:

   | body | edges over 2x | max stretch |
   |---|---|---|
   | female | 202 | 51x |
   | male | 62 | 20x |
   | heavy | 50 | 18x |
   | light | 20 | 6x |

   The top of the skull has no weight and stays in place, while the vertices below it carry 0.06 to 0.28 of a spine weight and move fully (`logs/tears_*.txt`, `logs/tear_*.txt`). Screenshots: the male's cranium shears off at the hairline (`work/screens/rflow_male_vulkan_06_posed_shoulders_closeup.png`, `05_posed_side.png`). The eyes, hair and clothes are separate objects and stay behind.
6. FINDINGS 3.8: "vertices over 30 cm from the part's bones moved: 0 in all 16 probes". This holds, but it hides tears. Vertices that the bind left without any weight stay still next to vertices that move. Unweighted vertices after the full flow:
   - female: 2,295 of 12,502 (feet 656, legs 353, head 1,286)
   - male: 338
   - heavy: 336 (torso and arms 176: the hand tips)
   - light: 38

   Lifting a foot 25 cm stretches 496 edges over 2x on the female (max 41x), 31 on the male (41x), 20 on the heavy biped (26x) and 13 on the light biped (13x). Raising the heavy biped's hand: 24 edges, max 98x (fingertips left behind).
7. FINDINGS 3.10, NATIVE_NEEDS 6: "2.0 mm and 37.6 mm on the 12.5k body" (99th percentile and largest difference, proxy bind against automatic bind). Review, another pose: 2.6 mm and 66.6 mm (the `BIND` line in `work/logs/live_rbind_female_opengl.log`). On the 3k arm the builder did not judge which bind is better. Review:
   - Both binds leave the same 2 or 3 wrist vertices without weight, and those pull out as a spike when the hand moves.
   - The proxy bind has 17 edges over 2x, the automatic one 8.
   - The largest difference is 543 mm and the 99th percentile 22.5 mm, both at those wrist vertices.
   - Judged: comparable, both flawed at the same spot (`logs/tearb_r_bind_sculpt3k_opengl.txt`).
8. FINDINGS 3.13 lists "the proxy's invalidation after a pose change" as not exercised. Exercised headless (`logs/fingerprint.txt`):
   - reused when nothing changed (5.1 ms per drag)
   - rebuilt in about 200 ms after the object moved, after an edit of 2 mm on every 50th vertex, after the bind, and after a pose
   - the search found the arm each time.

   This holds. Side effect: the first drag after a build on the 198k mesh shows "measuring" again.
9. FINDINGS 3.11: "search 23 to 28 ms median cold on a proxy". This holds as a median, but the 198k proxy's slowest cold search was 69.3 ms (builder: 35.2).

## 4. Defects (most severe first; "first minute" = an artist following TRY_ME meets it in the first minute)

1. **Posing tears the mesh: feet, head, hand tips, the edge of each part's weights.** First minute, as soon as a built character is posed.
   - Cause 1: the bind gives weights only within 1.6 x a mask radius of each part's new bones. Vertices beyond that, with no other weight, stay still: soles and toe tips beyond the foot bones, hand tips on the bipeds, and the head, which no part owns.
   - Cause 2: the round 3 "falloff" (`bind_mesh`, `_mask`) does not fade the motion. The Armature modifier divides by the total weight, so a vertex with 0.04 of one bone moves fully with it. Measured on one arm on the female body:
     - vertices with DEF-upper_arm.L 0.04 to 0.18 moved 16 to 62 mm
     - their unweighted neighbours moved 0
     - this held with both binds (`logs/tearb_r_bind_female_opengl.txt`).
   - Numbers: Changes 5 and 6.
   - Fix (not small): give the remainder (1 - m) of every faded vertex to the bone the part hangs from (the socket bone or the spine bone), and, in a rig that has a spine, give every still-unweighted vertex of the character to its nearest deform bone (the head to the chest).
2. **A-posed female: both legs are built between the legs.** First minute (TRY_ME step 5). Both legs are found from the hip rings, but the leg patch grows across the touching inner thighs and knees into the other leg, so the centre line runs between them (Change 2). Suggested fix: once a spine exists, the trunk's midline x is known. A leg patch could refuse vertices on the other side of that midline.
3. **`sculpt` as launched: the 198k arm cannot be a target.** First minute (TRY_ME step 3). Patched (`tests/launch_user.py`): nothing is selected, and both arms are framed (view all would include the file's camera, 49 m away).
4. **Male (A-posed) knees 111 to 120 mm too low** (own grid; the builder's own table says 115 mm). Thigh 0.51 m against shin 0.22 m in the review's flow; the knee bends at mid-shin. Visible when the leg is posed (`work/screens/rflow_male_vulkan_05_posed_side.png`).
5. **Parts dropped before the Spine stay on the root bone.** Likely in the first minutes: TRY_ME step 4 builds two arms on `light`, and an artist will try a spine next. Arms first, then Spine: the arms' upper-arm bones keep `root` as parent, and turning the chest 0.4 rad moves the left hand 0.0 mm (27 vertices; `rorders_arms_opengl.json`). Leg first, then Spine: the left leg stays on root while the right leg (dropped later) hangs from the hip socket, so moving the hips moves one leg. The spine's shoulder sockets stay free beside the arms already built. Suggested fix: when a spine is built into a rig, re-parent the root-parented roots of earlier parts to the nearest spine socket of their side.
6. **White highlight drawn where a mesh used to stand.** Only after a mesh is moved between two drags. Both backends (`work/screens/rtarget_opengl_03_overlap_front_B.png`, `rtarget_vulkan_03_overlap_front_B.png`). Cause: the GPU batch is cached by `(id(cache), len(lines))`. A real-mesh cache is dropped at the end of a drag, so the next cache can get the same `id`, and the old batch is drawn. Patched.
7. **A scaled character is refused.** Not first minute on the test files. The light biped scaled 1.3: the spine is found (sockets within 0.1 to 1.9 mm of the unscaled result carried through the transform), but both arms answer "too long for this part (96 cm)". The limits are metres; only the hidden "Limb radius limit" setting scales them (`results/modrot_rot.json`).
8. **A character that does not face -Y in its own frame.** This is a stated assumption; the review confirms the effect. Mesh data turned 90 degrees: shoulder sockets inside the torso, both arms built as `Arm.R` and `Arm.R.001` (`results/modrot_datarot.json`).
9. **Mirror modifier.** Half a body with a Mirror modifier (as added, before the Subdivision): both arms are found and built. But the left IK hand moves 100 of 103 left-arm vertices AND 100 right-arm vertices, and the right IK hand moves none (`results/modrot_mirror.json`). The weights live on the base half only.
10. **Eyes, hair and clothes stay behind.** Separate objects parented to the body object are not bound and not parented to a bone. Clothes are stated in TRY_ME; eyes and hair are not. Seen on the male's eyes and the heavy biped's hair, shirt, trousers and shoes (`work/screens/rflow_heavy_opengl_04_posed_front.png`).
11. **Status bar repeats "target: selected meshes only".** First minute, together with defect 3. Patched.
12. **The Rig panel's "Sockets in the scene" list omits the spine's hip and neck sockets** (it asked only for limb_root and digit_root). Patched.
13. **Report lines.** A spine built into an existing rig reports "parented to bone root ... (nearest bone, 0 mm from the root)". A second arm with no spine hangs from the root bone at the feet, 1,641 mm away. This last one is stated in TRY_ME.
14. **Remove Last Built Part is one level deep.** After one removal the button is unavailable. After Ctrl+Z it still names the part that was undone. Whether its removal is one undo step was not settled: called from a script it was not one, and the button click was not tried.
15. **Code: `weights_before` is skipped above 60,000 vertices** (`drop.build_from_state`). Remove Last on a second part of the 198k mesh cannot give back the weights it scaled down.

## 5. Code reading

- **Proxy mechanism** (`proxy.build`):
  - The proxy is the evaluated mesh (`new_from_object`) on a temporary object linked to the scene's master collection, with a Remesh modifier (voxel), read back with `new_from_object` and removed in a `finally` block, followed by a view-layer update.
  - It never shows in the outliner: link and removal happen within one call, with no redraw between them.
  - It never shows in the undo history: it runs inside the modal operator.
  - Seen live: no temporary objects or orphan data after a session.
  - The snap of the proxy onto the real surface is a Python loop (38 to 47 ms on the 198k mesh). The bind's temporary objects (`tmp_proxy_mesh`, `tmp_part`) are cleaned the same way.
- **The 150 ms rule.** It holds: the 198k cache (about 180 to 200 ms) is built at the first hover with "measuring" drawn first. The 3k cache (56 ms) is built directly.
- **Target choice** (`pick_target`). It is made at every move from `scene.ray_cast`, so hidden meshes are never targets and unselectable ones are. With a selection, the hits are filtered first. When the selected mesh stands behind an unselected one, the one behind becomes the target and is highlighted while the cursor is over the front one (`work/screens/rtarget_opengl_06_A_selected_cursor_on_B_in_front.png`). This is consistent with the filter but not obvious to an artist.
- **Weights.** Section 4, defect 1. `region` (the finder's patch, full weight) is passed only for a new armature or the trunk (`build_from_state`, line 743). Parts on an existing rig rely on the distance mask alone, which is why soles and hand tips fall outside it.
- **Reads the rig description where it claims to.**
  - It does: sockets from bone properties, the part kinds from `bfa_rig_kind` on collections, the crotch from `bfa_rig_trunk_zc`.
  - It does not: `_nearest_bone` falls back to the bone NAME `root` and to the collection NAMES `FK`, `IK`, `Controls`.
- **Conventions.**
  - SPDX line in all 11 Python files.
  - Every operator button has an icon (Remove Last Built Part: TRASH; the shelf's context menu Place Part: BONE_DATA).
  - The panel title and the labels are plain text.
  - "Flip root end" is a plain checkbox, drawn before its label.
  - Register / unregister twice leaves nothing behind except the asset library entry, which is kept on purpose (stated).
  - Module-level caches survive unregister: proxies in `_caches`, `_highlights`, and GPU batches in `_hl_batches`. The patch clears `_hl_batches` at the end of each drag.
- **Records.**
  - `FINDINGS.md` was still a placeholder when this review began and was filled in during it. It is read here in its final form.
  - `TRY_ME.md` and `NATIVE_NEEDS.md` carry no tool words or names.
  - `TRY_ME.md` holds absolute paths, which is intended: they are ready-to-paste commands.
  - Live claims are backed by result files and screenshots.
  - The pose checks (N6, N7, `m4_flow`) count followers and still vertices; they do not look for tears. That is why points 2, 5 and 6 of section 3 passed.

## 6. Patch

`code_patch/review_round4.diff` (86 lines), applied to the copy in `code_patched/` (`bfa_rigging/` and `tests/launch_user.py`):

| # | change | before | after (patched copy) |
|---|---|---|---|
| P1 | `tests/launch_user.py`: `sculpt` selects nothing and frames both arms | 198k arm "target: selected meshes only", check FAIL on both backends (`rsculpt_opengl.json`, `rsculpt_vulkan.json`) | PASS: target the 198k arm, limb found, built in 0.353 s (`rsculpt_patched_opengl.json`); patched launcher self-check `KIT READY` on Vulkan, both arms framed, nothing selected (`work_patched/screens/launcher_sculpt_VULKAN.png`) |
| P2 | `drop.py`: highlight signature from a running number instead of `id(cache)`; `_hl_batches` cleared at the end of a drag | white highlight at the moved mesh's old place (`rtarget_opengl_03`, `rtarget_vulkan_03`) | highlight on the mesh where it stands; all 12 checks pass (`work/screens/rtarget_patched_opengl_03_overlap_front_B.png`, `rtarget_patched_opengl.json`) |
| P3 | `drop.py` `set_status`: no second "(target: selected meshes only)" when the reason already says it | `"... (the mesh under the cursor is not selected)  (target: selected meshes only)    Wheel ..."` | `"... (the mesh under the cursor is not selected)    Wheel ..."` (headless call of `set_status`, `logs/status_*.txt`) |
| P4 | `shelf.py`: the panel lists `leg_root` and `head_root` sockets too | 4 of the 7 sockets of a five-part rig listed | 7 of 7 (headless, `logs/status_*.txt`); the panel itself was not looked at in a window |

Defects 1, 2, 4 and 5 are not small and are not patched.

## 7. Not checked

- A drag by a real hand. In particular the stale-highlight case of round 3 with a cursor that keeps moving while the window is frozen: simulated moves wait for the freeze.
- Other machines, Mac, Linux, UI scales other than 1.
- Plain Blender in a window (only the headless re-open).
- Vulkan for:
  - the orders, undo and pose-mode tests
  - the bind comparison
  - the heavy and female flows
  - the launcher self-checks (on Vulkan only the patched `sculpt` ran).
- OpenGL for the male flow.
- The Remove Last Built Part button clicked in the panel (and whether that click is one undo step).
- The panel drawn with the patched socket list.
- Shelf tile names: the screenshots show pictures only; whether a name appears on hover was not checked.
- Round 3's T-pose shoulder error (41 to 52 mm). Re-measured as unchanged, not investigated.
- The builder's proxy-against-decimation table (`p_proxy_try`) and the "proxy on every mesh" numbers (`m1_*_always`) were not re-run.
- Whether the "Rig Kit Parts" library entry is saved into a real settings folder on exit.

## 8. Files

Written by the review (all inside `review/`):

- `REVIEW.md` (this file).
- `code_patch/review_round4.diff`; `code_patched/bfa_rigging/` (patched add-on), `code_patched/tests/launch_user.py`.
- `scripts/`:
  - runners: `hl.ps1` (headless), `live.ps1` (one live window, watchdog on its PID)
  - headless checks: `h_inspect.py`, `h_grid.py` (finder grid against the Rigify rigs), `h_sculpt_grid.py`, `h_modrot.py` (scaled, turned, mirrored, forced proxy bind), `h_fingerprint.py`, `h_pose_tears.py`, `h_stretch.py`, `h_tear_where.py`, `h_follow.py`, `h_bones.py`, `h_pose_check.py`, `h_reopen.py`, `h_reg.py`, `h_status.py`, `sum_live.py`.
- `work/tests/`:
  - `rv_boot.py`: start-up with a redraw recorder and a search timer
  - `r_sculpt.py`, `r_stale.py`, `r_target.py`, `r_orders.py`, `r_flow.py`, `r_bind.py`, `r_regress.py`
  - `m2_common_rv.py`: the review's description check
  - `live_lib.py` is the builder's helper, copied.
- `work/` also holds:
  - copies of the add-on (`bfa_rigging/`), round 3's add-on (`baseline_v3/`), the subject files (`blend/`), the launcher (`launch_user_window.ps1`, adds `--enable-event-simulate`)
  - `work_patched/`: the patched launcher's self-check.
- Results: `results/grid_{light,heavy,female,male}.json`, `results/sculpt_grid.json`, `results/modrot_{rot,datarot,mirror,proxybind}.json`; live results `work/results/live/*.json`.
- Screenshots: `work/screens/` (`rsculpt_*`, `rstale_*`, `rtarget_*`, `rorders_*`, `rflow_*`, `rbind_*`, `rregress_*`, `launcher_*`).
- Logs: `logs/` (headless) and `work/logs/` (live windows, launcher logs).
- Saved test files (for the headless checks): `tmp/r_*.blend` and `tmp/builder_*.blend`. The latter are copies of the builder's own saved flow and arm files, read only.
