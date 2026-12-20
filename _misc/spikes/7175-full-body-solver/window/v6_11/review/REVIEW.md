# Puppet Pose v6.11: independent review (read only)

Scope: `v6_11_window/code` compared with `v6_11_base/code` (merged slices A, B, C, M). Line numbers point at the merged copy. Another builder was still editing `face_grab.py`, `face_bridge.py`, `look.py`, `c_panels.py` and `puppet_window.py` (P1 to P8). Those numbers can drift, so every finding also names the function. A copy of those five files as I read them is in `v6_11_review/snapshot/`. Static checks: every touched file parses, and pyflakes finds no undefined names.

## Findings, worst first

### Blockers

**B1. Ctrl+wheel cannot leave Full Body (the user's report): exact cause**
- Where: `face_grab.py` `set_level` → `sync_body` (merged ~561), `face_bridge.py` `first()` Full Body branch (76-87), `face_grab.py` `gate` (~681) and `step_level` (~556).
- How you get in: on the face, Ctrl+wheel steps the level up to the last candidate, `BODY`, which is share 1.0. `set_level` writes `facegrab_level = 100`, and `sync_body` turns the global `facegrab_body` on. In v6.10 the top step was only "body at this point". Now it is a sticky mode.
- Why you can't get out: while `facegrab_body` is on, `first()` empties `S["cands"]` (line 77) and returns `PASS_THROUGH` for every event except MOUSEMOVE (line 87). So the Ctrl+wheel event never reaches gate line 681 or the wheel code in `modal`. It goes to Blender, and the view pans or zooms. Even if it got through, `step_level` does nothing when `n == 0` (`if n:`), and the gate's wheel rule also needs `S["cands"]`.
- State of the fix in progress (P1): `leave_full_body`, plus a Ctrl+wheel branch at the top of the Full Body block. The order is right: body off → `hover` rebuilds the candidates → `set_level(share(n-2))`. Three things are left:
  - PAGE_DOWN and HOME still pass through in Full Body, so there is still no keyboard way out.
  - Ctrl+wheel up over plain body skin (no candidates) now turns Full Body on without any notice.
  - `body_update` → `set_level(None)` writes level 50 % and then `leave_full_body` overwrites it. It works, but two level changes and redraws happen per notch.
- Fix: handle PAGE_DOWN and HOME inside the Full Body branch the same way as the wheel. Show a short HUD message when the wheel turns Full Body on.

### Should fix

**S1. An exception in the face modal leaves a zombie tool**
- Where: `face_grab.py` `FACEGRAB_OT_run.modal` has no try/except. The new code adds many paths into it: `c_input.Stroke.step/end`, `reset_bbone_at`, `orphans` → `look.hand_weights` / `group_weight`, `bend_look`, `leave_full_body`.
- What goes wrong: any error raised there ends the operator. `finish()` never runs, so:
  - `S["running"]` stays True, and both draw handlers stay installed. The last highlight, the badge and the HUD stay frozen on screen.
  - `draw_header` and the shelf panel keep drawing the face buttons.
  - The Reset, Auto and Level controls then raise `ReferenceError` on the dead `S["ops"]`.
  - During a stroke, `S["smooth"]` stays set for good.
- Fix: wrap the body of `modal` in try/except. On error: cancel any `dr` or stroke (restore its snapshot), `finish()`, log, and return `{'CANCELLED'}`. Also check that `S["ops"]` is alive in `draw_header`, the shelf poll and the operators.

**S2. The "Mixamo fix" mutes constraints on any automap rig, never restores them, and saves them muted**
- Where: `v611a_plain.py:12-22`, called from `window_setup.py:56`.
- What it mutes: every COPY_* / TRACK / STRETCH_TO / ARMATURE / CHILD_OF constraint on a deform bone that targets the same armature. It ignores influence and the subtarget. On ordinary game rigs that includes:
  - twist bones that copy part of the hand rotation (influence 0.5), which then give candy-wrapper wrists,
  - prop or weapon bones with Child Of, which stop following the hand,
  - Armature-constraint multi-parents.
- What the user loses: on a Mixamo control rig, the existing animation on the `Ctrl_*` bones stops driving the mesh. The Ctrl bones still show but are disconnected.
- Feedback and persistence: the user only gets a console print. The mute happens before the "Puppet ready" undo push, so undo cannot bring it back. Nothing restores it on tool exit, and a save writes it into the file.
- IK is excluded correctly. The `kind == "plain"` branch (`window_setup.py:46-49`) skips both the mute and `hinge_plain_fingers`, so the two launch paths behave differently.
- Fix:
  - Mute only the control-rig pattern: COPY_TRANSFORMS at influence ≥ 0.999 whose subtarget is a non-deform bone.
  - Store what was muted in an ID property and restore it when the tool is left.
  - Say it on screen once.

**S3. The Elastic default changes the hands-on tested solver, and pins stop being exact**
- Where: `v611a_props.py:29-34`, `solve_puppet.py:1160`, `puppet_window.py` `soft_limit_apply` (546).
- What changed by default: `puppet_elastic` defaults to 0.4, so at register `ELASTIC[0] = 0.4` and the soft-limit strength becomes 0.6 × the slider. Before, the limb-only solve X (trunk frozen) ran whenever the limb could reach (a0 ≤ 0.003). Now every unpinned limb drag runs the finite-stiffness problem F. There the trunk is free, and pins on other limbs (feet) are only penalty terms. Pins were exact by construction only because the trunk was frozen. That is gone on every drag, not only past reach.
- There is no division by zero or negative weight at 0 or 1: `comp()` stays between `m_lo` and `m_hi`, and x × (1 − e) stays in [0, 1].
- Fix: default Elastic 0 (v6.10 behaviour) until the user has tried it, or measure the pin drift at 0.4 on the three rigs with the strict 1.0 mm rule.

**S4. Elastic hides the soft-limit slider and the in-drag wheel**
- Where: `soft_limit_apply` (`puppet_window.py:546`), the status line `soft_limit_text(Pw.soft_limits)` and the in-drag wheel (~949).
- What goes wrong: the solver gets slider × (1 − elastic), but the status line and the sidebar show the raw slider. At Elastic 1 the strength is always 0, so the V66 in-drag wheel does nothing, and the priority solve never runs. That is the "felt stuck" problem again.
- Fix: show the effective value, or keep the two controls independent.

**S5. The three elastic values disagree after start and after a file reload**
- Defaults: `facegrab_elastic` 0.5, `puppet_body_elastic` 0.35, `puppet_elastic` 0.4.
- At start, `_one_elastic` syncs them once. After File > Open or Revert, the WindowManager props go back to their own defaults, but `solve_puppet.ELASTIC[0]` and the `PUPPET_SOFT_LIMITS` environment variable keep the old values. The fingers then use 0.5, the body 0.35 (or the stale global), and the slider shows 0.4.
- Fix: give all three the same default, and re-apply them from a `load_post` handler. Better: make the two inner values plain derived reads of `puppet_elastic`, not stored properties.

**S6. The palm direction relies on world axes and on the character standing at x = 0**
- Where: `v611a_hands.py:22-23` (`_palm_normal`) and `75-76` (`hinge_plain_fingers`).
- How it decides: a flat hand means palm down (`n[2] < 0`), and a hanging hand means the palm faces −sign(hand x).
- Where it fails:
  - A character that is not at x = 0. The automap notes Mixamo at x = 4.5 m. Both hands then share one sign, so one hand's curl comes out inverted. Its fingers then bend backwards up to 1.9 rad and resist curling.
  - A rotated object (character facing +X): `n[0] ≈ 0`, so the sign is a coin flip.
  - Palms-forward (anatomical) or palms-up rest poses.
- A rig without `f_pinky.01` (four-finger cartoon hands) raises KeyError. That falls back silently to the symmetric −1.9..1.9 range, which is the fold-back that M7 fixed.
- `m_test` 1b checks the bend direction with the same `_palm_normal`, so it cannot catch any of this.
- Fix: use the map frame (`R.lat`, `R.up`) and the skeleton midline `x0`, and fall back to ring or index when the pinky is missing. Check the result against the mesh: the palm-side skin normals should point along +palm.

**S7. The Rigify finger hinge axis comes from the bone roll**
- Where: `v611a_hands.py:30-34`.
- What goes wrong: `axis = ORG-<finger> local X` only works if the metarig rolls are curl-aligned. Recalculated or custom rolls are common, and then the finger swings sideways. The sign test then reads `d ≈ 0` and picks a random sign. The q < 0.15 fallback only covers bones 2 and 3, not bone 1.
- Thumbs: `thumb.01` becomes a one-sided hinge whose sign comes from a weak palm projection. That can block opposition completely.
- Fix:
  - Use the geometric axis that `hinge_plain_fingers` already uses (chain × palm). If you keep bone X, use it only when |X · (chain × palm)| > 0.7.
  - Make `thumb.01` a ball joint with box limits.

**S8. In Puppet mode the palm and finger-master controls can no longer be grabbed**
- Where: `face_grab.py:220-221` → `v611a_hands.finger_to_solver`.
- What goes wrong: the filter is the regex `(thumb|index|middle|ring|pinky|finger|palm)`. It drops every matching face-grab candidate, but the solver only writes the per-segment controls in `map["_finger_controls"]`. With `puppet_hands = PUPPET` (the default), Rigify's `palm.L/R` and any finger master or tweak control are now reachable by nothing.
- The single Elastic slider's finger half (`facegrab_elastic`, used by `hand_bend.finger_drag`) also does nothing in the default mode, because finger skin no longer reaches the face grab.
- Fix: filter only the names in `_finger_controls`.

**S9. Mirror reflects in the rest frame, not in the character's current frame**
- Where: `v611a_mirror.py:48-49, 65`.
- What goes wrong: `M = I − 2·lat·latᵀ` uses `R.lat` from the rest map. With the hips turned 90° in the pose, raising the left hand forward drives the right hand backward. On automap rigs the frame is hard-coded (`forward = [0, -1, 0]`, `automap.py:276`), so a rotated object has the wrong lateral axis to begin with.
- The partner gets a full-strength location pin. On an asymmetric pose the mirrored target can be unreachable. The partner limb then fights, A1 sees "unfollowed", and the solver is rebuilt at the next press.
- Fix: build the plane from the current root (or chest) orientation at press (`pose.W[root] @ lat`), and give the partner pin a softer weight.

**S10. Smooth relaxes the parents of pinned joints, then moves the pins**
- Where: `c_input.py:103-107, 131`.
- What goes wrong: a pinned joint is skipped, but its parents are not. Smoothing the hips or spine moves a pinned foot or hand. `end()` then calls `core.recapture_pins()`, which re-plants each pin where the joint ended. The pinned foot slides without notice, against the file's own "Pins stay pins" invariant.
- Locks (`stop`, `lrot`) are ignored. The face branch ignores pins on finger joints: in CONTROLS mode it relaxes finger controls whose fingertip is pinned.
- Fix: skip every joint on the path from the root to a pinned joint, and joints with a lock. Better: after each smooth step, run one solve with the pins as targets.

**S11. Per-move cost of the Smooth brush**
- Where: `c_input.py:112-127`.
- What each mouse move costs:
  - a Python loop over every FK joint and every bendy bone (two matrix products each; about 150 entries on Rigify),
  - `view_layer.update()` and a full `world.read()` of the evaluated mesh,
  - `pick_vertex`, a scene ray cast against freshly deformed meshes,
  - `op.hover`, which does a second `pick_vertex` plus `set_choice` and rebuilds the highlight batch over all vertices.
- On the realistic bodies this is likely tens of milliseconds per move, so the brush lags.
- Fix: coalesce moves to the 8 ms timer (as the body drag does), pass `v` into the hover instead of ray-casting twice, and cache bone segments per stroke when no relaxation happened.

**S12. First-hover stalls in Bend mode and Full Body**
- Where: `look.py:284-301` (`group_weight`).
- What goes wrong: on a cache miss it runs a Python loop over every vertex and every group. A miss happens:
  - for each new bendy bone hovered (`bend_look`, a separate key per bone),
  - for both hand patches in `orphans` (after every stale reset that empties `S["orph"]`, the hands come from the cache, but the face part `sc.W[~fin].max(axis=0)` is recomputed).
- On a 50k-vertex body that is a visible hitch per new bone, which hurts "fast and fun".
- Fix: build all group weights of each mesh in one pass at the scan (a sparse vertex × group table), then index into it.

**S13. The tool writes into the user's file and preferences, and restores nothing**
- Where: `look.py:117` (`icon_texture`) and `face_bridge.py:11`.
- The icons: `icon_texture` loads six PNGs with `use_fake_user = True` and absolute paths into the prototype folder. A save stores them in the `.blend`, so they show as missing images on another machine. They are created inside a draw callback (an ID added during drawing). `draw_icon` ignores its `alpha`.
- The face bridge (base code, but in the brief's scope):
  - `scene.render.use_simplify = True` with subdivision 0 is saved with the scene. `use_simplify` also enables render-time simplify.
  - `preferences.system.use_gpu_subdivision = False` is a global preference that auto-save keeps for every session.
- Fix:
  - Build the textures from `imbuf`/pixels and remove the image right away (or never give it a fake user).
  - Save the scene and preference values and restore them when the tool is left, and on `save_pre`.

**S14. Leaf bones without dominant weights can fold away real bones**
- Where: `automap.py:157-166`.
- What goes wrong: "owns no vertex" means no weight ≥ 0.5. On smoothly skinned meshes, a real fingertip or jaw bone often has only shared weights below 0.5. The loop repeats, so a whole low-poly finger (Index3 → Index2 → Index1) can fold into the hand, and that finger can no longer be posed.
- If a segment has several dead leaves, `dead_tip` keeps whichever came last, so the tip joint sits at an arbitrary child's tail.
- Fix: count a bone as alive when it has the largest weight on any vertex (argmax), not weight ≥ 0.5. Never fold a bone with real length whose parent then becomes a dead end. Pick the dead child along the chain direction.

**S15. Full Body: the hand patch now reaches into the forearm**
- Where: `face_bridge.py:42` and `81`.
- What goes wrong: B3 made the hand orphan a smooth weight that includes any vertex with a hand or finger group weight above 0, and `who` uses `m[v] > 0.0`. Forearm skin near the wrist with a 0.02 hand weight now belongs to `hand_L`. In Full Body, a press there grabs the hand (`pick` falls back to the orphan joint) instead of the forearm section.
- Fix: draw with the smooth weight, but decide who owns the point with a threshold (≥ 0.5, or the argmax bone).

**S16. A Smooth stroke can get stuck on**
- Where: `c_input.py:152`.
- What goes wrong: MIDDLEMOUSE and the wheel pass through during a stroke, so the user can orbit mid-stroke. If the left button is released while the view-rotate modal owns the events, the stroke never sees the release. It then keeps smoothing on every move with no button held, until the next click.
- Fix: on each MOUSEMOVE, check that the left button is still down (stop the stroke when `event.value` / `event.is_repeat` show it up, or when a timer sees the button up). Or swallow MIDDLEMOUSE during a stroke.

### Nice to have

**N1. Overlay extras draw in every 3D view and every quad**
- Where: `face_grab.py` `draw2d` and `look.draw_extras` / `draw_badge`.
- The badge, the brush ring and the hover or drag glyph draw in all of them. `corner()` mixes the tool area's regions with the drawing region, and the mouse coordinates come from the tool's region. Fix: `if bpy.context.area != self.area: return` for the extras (keep the level gizmo if C5 wants it everywhere).

**N2. Alpha above 1 at Opacity above 1**
- `u_gain` is not clamped: SKIN_ALPHA × 1.7 × opacity (max 2) on the sub-highlight, and `min(1, a0·strength) × opacity` on the sections (`puppet_v57.py:497`). Alpha above 1 with ALPHA blending gives dark or odd colours. Fix: clamp `a` in `_WF`.

**N3. Reset and Smooth gaps**
- Where: `c_input.reset_all` and `relax_pb`.
- Rotation modes:
  - AXIS_ANGLE bones are never reset or smoothed, and `offset()` (used by the tests) reads `rotation_euler` for them, so the tests can't see it.
  - A quaternion stored as (−1, 0, 0, 0) never converges, because slerp takes the short way to −identity.
- Reset also:
  - zeroes the root or translate control's location, so in a shot the character jumps to the armature origin,
  - with Auto key on, keys every changed bone, mechanism bones included,
  - bypasses `V60.after_action`, so the contacts at that frame are not rebuilt.
- `_keyed` keys `rotation_euler` for AXIS_ANGLE bones.

**N4. The header wrap hides Pose X-Mirror and is never undone**
- Where: `c_panels.wrap_mode_settings`.
- While the tool is active, the wrap also hides Blender's Pose X-Mirror toggle. If it was on, it stays on and cannot be seen. Nothing ever calls `unwrap_mode_settings`. Prototype-acceptable.

**N5. Bendy Backspace only straightens the curves**
- `reset_bbone_at` clears curve in and out x/z only. Roll, ease and scale stay. The message "straight again" overstates it.

**N6. `partner()` cache key**
- The cache is keyed by joint count only (`v611a_mirror.py:29`). A rebuilt map with the same count but other names keeps stale partners.

### Test honesty

- **Checks that cannot fail:**
  - `look_test.py:78`: the glyph-per-mode check is `chk(..., True)`, so it passes even when no drag started.
  - `m_test.py:59`: M15 shelf is `chk(..., True)`.
  - `marry_test.py:459`: "crisp style drawn" checks that the style is in its own enum.
- **Checks that read source text instead of behaviour:**
  - `m_test.py:33` (M13 greps the file for a string).
  - `m_test.py:70` (M18 uses `inspect.getsource`).
- **Checks that confirm themselves:**
  - `m_test.py:84-93` (1b) derives the expected bend direction from the implementation's own `_palm_normal`.
  - `m_test` check 2 only proves that the solver keeps the limits it was given.
  - The mirror check `v611a_test.py:168-170` uses the same `R.lat` the code uses.
  - None of these can catch S6, S7 or S9.
- **The Full Body checks miss the broken path:** `m_test.py:61-64` sets the properties from the script. No check sends Ctrl+wheel or PAGE_DOWN while Full Body is on, which is exactly B1.
- **Workarounds:**
  - `look_test.py:45-47` switches to CONTROLS so the finger highlight test passes. The default mode's finger look is untested.
  - `v611a_test.py:174-184` unmutes and re-mutes the product's own muted constraint to fake a failure.
- **Wider tolerance:** "pins hold" with Elastic is checked at < 1.5 mm (`v611a_test.py:158`), where the other pin checks use < 1.0 mm. That is exactly where S3 shows up.
- **Weak or dead:**
  - `c_input_test.py:202`: the Fine check passes when the full drag moved nothing.
  - `v611a_test.py:154`: `hips = mm(J(hips) - J(hips))` is always 0.
  - `v611a_test.py:114` passes trivially on every non-Mixamo rig.

## Checked and sound

- **Mirror pin bookkeeping:** the pin goes through `pin_list` (no P0, so the press pose), and `W5Session._rebuild` overwrites it from `w5_pos`, which `mirror_move` updates. A later `_rebuild` (a pin toggle mid-drag) keeps the moving target. `mirror_post` only filters `part_pins`, which are empty in the window. Esc restores the partner, because `R.snapshot(self.controls)` covers every planned control.
- **Elastic arithmetic:** no division by zero or negative weights at 0 or 1. `limb_pinned` still keeps the old rule.
- **`sync_body` / `body_update` / `level_update` re-entrancy:** the `_SYNC` guard prevents loops. The header slider below 100 releases Full Body correctly.
- **Finger controls owned by both the face grab and the solver (CONTROLS mode):** a stale `core.mem` is caught by `get_pose`'s `state_key` compare, and pins by `check_pins("press")`.
- **Hinge sign maths:** ω × r with the solver's `Q·exp(rv)·Qᵀ` rest frame matches the [−HYPER, CURL] ranges. The direction is right whenever the palm normal is right.
- **A1 resync:** it only fires above `UNFOLLOW_MM`. It rebuilds the solver and resets `carry_mode`. Nothing else on the solver is lost: nothing else is set on solver instances in the window.
- **Smooth:** one undo step, and Esc or right-click restores the saved snapshots and the bbone curves exactly. Backspace on a straight bendy bone falls through to the joint reset as described.
- **Header Reset:** one undo push; `core.mem` is cleared and the pins re-planted.
- **`c_panels`:** draws the slice A props only when they exist (`_has`). The face bridge starts only after `fg.register` has run.
- **Automap `chain_of`:** the change skips folded leaves correctly. The `.tip` joint follows the folded child's tail.
- **Static:** every file parses, and pyflakes finds no undefined names (only unused locals: `look.py:223, 239`, `face_bridge.py:36, 45`).

## Could not judge without running it

- Real per-move timings of the Smooth brush, `bend_look` and `orphans` on body_male_real (S11, S12 are estimates).
- That a Python exception in `modal` cancels the operator with the draw handlers left behind (Blender behaviour as I know it; confirm with a forced raise).
- Whether a non-rotation surface drag (`plan kind = child`) hands `Drag.move` a target relative to `jd`. If it targets the touched skin point instead, the mirror partner jumps by the mirrored offset on the first move.
- How `solve_priority.level_solve` behaves with a0 forced ≥ Elastic (it was written for a0 coming from the shortfall), and whether the K1 gate now opens on ordinary in-reach drags.
- Whether Rigify finger FK controls carry rotation locks that a geometric hinge axis would fight (matters for the S7 fix).
- Whether undo past the creation of the fake-user icon images, or a file load, invalidates the cached `GPUTexture` (I expect the reference keeps it alive).
- Whether the WindowManager `facegrab_*` / `puppet_*` values survive a file load in this build (S5 assumes they reset).
