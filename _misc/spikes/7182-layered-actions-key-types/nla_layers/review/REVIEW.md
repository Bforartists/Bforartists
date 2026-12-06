# Review of the NLA layers spike (#7182)

Build: Bforartists 5.4.0 alpha, eee8ff2b189a (2026-12-04), background only.
All 11 spike scripts were rerun (`rerun/*.out.txt`). Output is identical to the originals apart from timings.
New probes are `p1` to `p8` in this folder, each with an `.out.txt`. Source was read in `C:\3D_Stuff\Bforartists_sync\source\blender\`.

## Per claim

1. **Mode math: confirmed.** The formulas match `nla_blend_value` / `nla_combine_value` / `nla_combine_quaternion`, and 70/70 cases pass again. Two details were missing:
   - In Combine, scale treats a base of 0 as 1.
   - Axis-angle uses B = 0 (`anim_sys.cc:1187`) and adds the axis vectors component by component. That is not a rotation composition, so axis-angle bones should be refused or warned about.
2. **Plain influence is ignored: confirmed** (`anim_sys.cc:753`).
   - Correction to the spike's comment: the original value is not overwritten. Python reads back 0.25 while evaluation uses 1.0 (p7), so the value you read is misleading.
   - UI: the Influence slider in the NLA sidebar is disabled (`layout.enabled_set`, `nla_buttons.cc:587`), not just greyed out, until Animated Influence is on.
   - Turning Animated Influence on creates an F-curve with one key at the strip start holding the current value (`nla.cc:1847`). From then on influence behaves like any animated property: changing it needs a key.
3. **Pass-through and held Combine: confirmed.** Default `action_blend_type = COMBINE` is a **BFA-only change** (`anim_data.cc:126`, `# BFA - Change default to combine`). Upstream Blender defaults to Replace.
4. **Slots: confirmed.** A two-slot action whose slot names don't match the object gets slot None and evaluates nothing, with no warning (p7).
5. **Keying into a layer: confirmed, but the coverage was overstated.**
   - The spike only tested Replace and Subtract on location (Subtract only at 1.0).
   - p1 extends this to a 4-bone parent chain with mixed Euler and quaternion bones, an animated base, two Combine layers (the lower at influence 0.7) and a frame between keys. Local channels and armature-space matrices match the wanted pose (matrix error 0.00000) for:
     - the full pose;
     - `keyframe_insert("rotation_quaternion")` alone;
     - `keyframe_insert("location", index=2)`;
     - a single quaternion component (all 4 get keyed; the remap forces all components, `anim_sys.cc:3613`).
   - **Correction:** "no RNA equivalent" holds, but `ADT_NLA_EVAL_UPPER_TRACKS` is a persistent AnimData flag. After the operator has been run once with `use_upper_stack_evaluation=True`, the RNA setter also evaluates the upper stack, and keying is exact (p1 A2).
   - In BFA the Tab key and the header Tweak button already use the full stack (`Bforartists.py:4903`, `space_nla.py:69`).
   - The refusals and the silent Multiply-over-zero value reproduce.
6. **Active action as the top layer: confirmed and stronger than claimed.**
   - The I-key operator (`anim.keyframe_insert`) and autokey through `transform.rotate` are both exact (p1 D).
   - Keying outside the scene range works, because there are no strip bounds.
   - Save and reload give an identical pose.
   - It also works and survives reload on a **library override** (p5c).
   - The data is the ordinary "active action above the NLA" state the UI produces (orange action line; blend and influence in the NLA sidebar).
   - Limit: there is only one such action per object, so lower layers still need tweak mode or a reorder. Reordering changes the result for quaternion Combine (non-commutative), and for Replace/Add mixes.
7. **Setter/flag inconsistency: confirmed, and it is harmful.**
   - Upstream knows about it (note at `rna_animation.cc:242`).
   - After an RNA enter the flag is False, so NLA operators that are normally blocked in tweak mode still run. `nla.tracks_delete` on the tweaked track followed by leaving tweak mode **crashes** (`BKE_nla_tweakmode_exit` → `slot_for_handle`, p3 `rna_op_tracks_delete`).
   - After an operator enter plus RNA exit the flag stays True and is **saved in the file**. `tracks_add`, `channels_move` and `tweakmode_enter` stop working until `nla.tweakmode_exit` is run (p2).
   - A clean Python way exists, but it needs an NLA area: use the operators through `temp_override`. Alternatively, an RNA enter followed by `nla.tweakmode_enter` syncs the flag; it is a no-op for data that is already tweaking.
   - The operator enters tweak mode on **every** visible AnimData with an active strip, not just the target object.
8. **Wrong.** Tracks can be reordered: `anim.channels_move(direction=UP/DOWN/TOP/BOTTOM)` in an NLA area moves the selected NLA tracks (`anim_channels_edit.cc:1519`, `rearrange_nla_tracks`). It keeps the strip data, including the animated influence F-curve, and is liboverride-aware: linked tracks stay at the bottom.
   - Push down also works from Python: `nla.action_pushdown(track_index=<index of the action-line channel>)` (index 1 for one object), or `action.push_down()` in a Dope Sheet area with `space.mode='ACTION'` (p2, p7).
   - The spike's call failed only because `track_index=-1` needs an active AnimData channel.
9. **Partly confirmed.**
   - Exact at the baked frames: yes.
   - The 0-user layer actions really are gone after save and reload (p4).
   - Missing from the claim:
     - The bake forces `action_blend_type = 'REPLACE'`.
     - It writes every loc/rot/scale channel of every bone (38 F-curves for 4 bones), keyed or not.
     - It **drops non-transform channels**: a layer keying a constraint influence was wrong on 32 of 40 frames after the merge.
   - Key timing: `frames=` accepts any iterable, so you can bake only the union of keyed frames. The error between keys is then 4.4° with Linear and 1.8° after switching to auto-clamped Bezier. Keeping the timing is possible; keeping the curves exact is not.
10. **Confirmed** (rerun identical). No offset converter exists in the source or in `bl_operators`.
11. **Confirmed within noise.** Rerun: base only 1.36 ms; 1 / 3 / 6 layers 1.65 / 2.17 / 2.98 ms, i.e. 0.27 to 0.42 ms per layer. Background mode, no drawing.
12. **Partly wrong evidence.**
    - `Quaternion((1,0,0), 6.0)` wraps the angle (w = +0.99), so the spike's "6 rad, w negative" case was really a positive-w key.
    - The real negative-w case (1b) does hold: a key stored as −q blends along the long arc (2.64 rad instead of 0.5 at influence 0.5), because `pow_qt_fl_normalized` does no sign canonicalisation.
    - The rotation-mode mismatch claim is confirmed.
    - Deleting is "allowed", but deleting the **tweaked action crashes on the next evaluation** in both enter modes (`get_frame_range_of_slot`, p3). Removing the tweaked track through Python survived 3 of 3 runs (likely luck: use-after-free in `actstrip`).

## Not in the spike, found here

- **Library override + tweak mode + save:** a layer on an overridden linked rig works (tracks, tweak via operator and RNA, keying, reorder; p5).
  - Saving **while tweaking** and reopening comes back out of tweak mode with the layer action left as the active action in Replace mode. The pose is wrong (0.187 instead of 0.3, p5).
  - The override stores `animation_data.action` but not the tweak state.
  - A local rig restores fine (p6).
- **The spike's `new_layer` design:** the strip is fixed to the scene range with extrapolation Nothing. A key at frame 70 (scene ends at 50) returns True with no warning, and has no effect after leaving tweak mode (p8).

## Verdict

**Can "Add as Layer" ship today from a Python add-on on plain NLA data? Yes, for a first version**, if it:
- keeps the layer being edited as the active action (Combine) whenever possible. This needs no tweak flags, works with the I-key and autokey, and survives reload, overrides included;
- uses the NLA operators through `temp_override` (full stack) when a lower layer must be edited;
- reorders with `anim.channels_move` and pushes down with `nla.action_pushdown(track_index)` or plain data;
- exits tweak mode in a `save_pre` handler;
- never deletes an action while tweaking.

All data stays plain NLA tracks and strips with slotted actions, so files stay Blender-compatible and map onto upstream's future layered actions.

**Needs C++ in Bforartists (or upstream) to be solid:**
- The RNA tweak setter should sync `scene.is_nla_tweakmode`, and `use_upper_stack_evaluation` should be exposed in RNA.
- Crash fixes: freeing the tweaked action, and `tracks_delete` while the flag is out of sync.
- Overrides should persist the tweak state.
- Optional: quaternion sign canonicalisation in Combine. This changes evaluation versus Blender, so it is better done as a Python key cleanup on layer actions.

**What an animator would find wrong:**
- The layer's influence slider is dead until Animated Influence is on, and after that it needs keys.
- Add on quaternions breaks rotations, and Replace at partial influence is nlerp.
- Merge down bakes every channel on every frame, linear, drops constraint and other properties, and switches the blend to Replace.
- Keys can be silently lost outside a layer strip.
- Only one layer is "live" without tweak mode.
- A slot mismatch evaluates nothing, with no warning.

## Not verified

- UI behaviour in a real window (drawing, notifiers, undo of these flows).
- Autokey and I-key were tested only in the active-action setup, not in tweak mode (same remap function, `animrig/intern/keyframing.cc:806`).
- Whether the crashes and the override reload issue also happen in upstream Blender.
- Cost with drawing, and on production rigs with constraints and drivers.
- Undo across enter/exit tweak.
