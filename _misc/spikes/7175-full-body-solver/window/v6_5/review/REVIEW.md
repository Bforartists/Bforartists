# Review of window v6.5: gizmo and overlay consistency pass

The review was done headless only (`bforartists.exe -b --factory-startup -t 1`), on copies of every rig and scene. No window was opened. v6.5 answers the animator's notes 1-4 and 6-9: one size for dot and square, two colour families, theme colours for hover and drag, smooth edges, a calmer hover fade, and the display settings in Overlays > Puppet. **Verdict: good direction, but do not try it in a window without the review patch.** The new edge shader writes its colours into the 3D view's sRGB overlay buffer without converting them, so in a real viewport every dot, ring and square would show much lighter than designed: the orange pin turns yellow (`#ffc400`), the blue lock turns sky blue (`#6fa6f9`). The offscreen pictures could not show this, because they render into a plain 8-bit buffer. I proved it by rendering into the same buffer type the viewport uses. The patch fixes that and nine smaller things: the marks were twice too large on HiDPI screens, Blender's own Overlays switch did not hide them, a fade could stall on a slow viewport or die after File > Revert, the panel showed for any armature, and a filled orange hover dot could be read as a pin. Solver, pins and contacts are untouched; all regressions equal v6.4.

## 🎬 For the animator

**What changed in v6.5 (with the patch)**
- **One size.** The pin dot and the lock square are the same size: 10 px at UI scale 1, 16 px at 1.5, 22 px at 2. The rotation ring and the lock outline are 14-17 % smaller than in v6.4. Ring and outline share one line weight.
- **Two colour families.** Pins are orange, locks are blue. Recorded (keyed) marks are darker: pins go ochre red, locks go a darker, purpler blue. The shape tells location from rotation.
- **Hover and drag use your theme.** Hover = the theme's *Object Selected* colour, drag = *Active Object*. They show as a **soft glow** around the joint. The joint dot itself stays white, so **a filled orange dot always means a pin**.
- **Smooth edges** on every dot, ring and square, at any size.
- **A calmer hover.** It fades in (150 ms) and out (220 ms), joint and skin together. Its peak contrast is about a third lower than in v6.4.
- **Overlays > Puppet.** Pose Mode, the pose icon next to Overlays, section *Puppet*.

**Colours (sRGB values, what the viewport shows with the patch)**

| mark | live | recorded |
|---|---|---|
| pin location (dot) and pin rotation (ring) | orange `#ff8c00` (1.00, 0.55, 0.00) | ochre red `#c23b1a` (0.76, 0.23, 0.10) |
| lock stop (square) and lock rotation (outline) | blue `#2961f2` (0.16, 0.38, 0.95) | darker purpler blue `#542bb3` (0.33, 0.17, 0.70), was `#6133cc` |
| hover glow | theme *Object Selected*, default `#f15800` | |
| drag glow, drag line and cross | theme *Active Object*, default `#ffaa40` | |
| what v6.5 without the patch would show in a viewport | pin `#ffc400`, lock `#6fa6f9` | pin `#e28459`, lock `#a67ce7` |

**Where each setting went**

| setting | where |
|---|---|
| Show gizmos (master; the rest folds away under a ▸ triangle when off), Gizmo opacity, Show puppet skeleton, Highlight sections, Tint strength (greys when Highlight sections is off), Fade in, Fade out, Show contact labels | Overlays popover, pose icon, section *Puppet* |
| Drag by surface, Rotate section, Vertex budget, Right-click, Solver, Hold settings, Hide rig bones, bake buttons | sidebar > Puppet, as before, plus one line "Display settings: Overlays > Puppet" |

- The section only shows on the puppet's armature, in Pose Mode, with the Puppet Pose tool.
- Blender's main **Overlays** switch now hides the puppet gizmos too, like the rig bones.
- **Show gizmos off** (or opacity 0): nothing is drawn, but the tool still drags and pins. The status bar says "(puppet gizmos hidden: Overlays > Puppet)". The sidebar's Joint line keeps following the mouse.
- The settings last for the session, shared by all 3D views. They reset at the next start and are not saved in the file.

**What to try first**
1. Start a scene and look at a pin and a lock: the dot must be clearly **orange** and the square clearly **blue**. If they look yellow and sky blue, the patch is not in.
2. Hover a joint, then a joint that has a pin. The glow should read as "under the mouse", never as "pinned".
3. Key a lock with Auto key on and compare it with a live lock. Is the recorded one still blue enough for you?
4. Overlays > Puppet: drag Gizmo opacity, switch Show gizmos off and drag a joint, switch the main Overlays off.
5. Set Fade in / Fade out to 0 and to 400 and hover across the arm.

**Warnings**
- **Nobody has seen v6.5 in a window.** The colour fix is proven on the same buffer format as the viewport, but not on your screen.
- **The hover does not fade out when the mouse leaves the 3D view.** Go from a joint straight to the sidebar or the header, or switch tool, and that joint stays lit until you come back. This was the same in v6.4.
- **The recorded lock is a violet-blue.** It keeps the builder's hue and only got darker. If it reads as purple, tell us.
- **Joint with a rotation pin and a lock.** The bone tint is orange over blue and mixes to a salmon pink.

## 🔧 Technical findings

Line numbers: `code\puppet_window.py` as delivered (v6.5) unless marked "patched" (`review\code_patch\puppet_window.py`). Every patch hunk carries `RV65 (finding N)`.

### Finding 1: the edge shader showed the wrong colours in a real viewport (fixed) 🎨

- The 3D view's overlay texture is `SRGBA_8_8_8_8` (`gpu_viewport.cc:148-149`). Python POST_PIXEL and POST_VIEW callbacks draw into it (`draw_context.cc:1646`, `area.cc:567-571`).
- With an sRGB attachment Blender enables sRGB writes. Built-in shaders convert their sRGB colour to linear first (`srgbTarget`, `gpu_shader_python_colorspace_lib.glsl:35-53`). The v6.5 SDF shader (`:1333-1334`) wrote `u_color` as is, so the hardware encoded it a second time.
- `blender_srgb_to_framebuffer_space` is **not** available to Python shaders in this build: `GPU_shader_create_from_info_python` includes only the base and typedef libraries (`gpu_shader.cc:268-271`). The first patch attempt failed to compile and fell back to the fans (which also proved the fallback works).
- **Patch** (patched `:1342-1344`, `:1354`): the shader declares the built-in push constant `srgbTarget` (Blender fills it at bind, `gpu_shader.cc:779-786`) and converts in the shader.

| test `scripts\g_probe.py` | built-in fill | SDF square v6.5 | SDF square patched |
|---|---|---|---|
| RGBA8 target (the builder's renders) | 255,140,0 | 255,140,0 | 255,140,0 |
| SRGB8_A8 target (the viewport) | 255,140,0 | **255,196,0** | 255,140,0 |

Window-faithful renders (`scripts\g_main.py`: sRGB buffer, composited in linear light as `gpu_shader_display_transform_frag.glsl:183-194` does) sample: live ring `#ffc400` → `#ff8c00`, live lock `#6fa6f9` → `#2961f2`, recorded pin `#e28459` → `#c23b1a`, recorded lock `#a67ce7` → `#542bb2`. CIEDE2000 from the designed colour was 13-24 for every mark (`out\colour\colour_rv65.json`).

### Finding 2: the blend-mode diagnosis was wrong, the fix was right (comments fixed)

- `blf.draw` leaves blend **NONE** (`blf_font.cc:339-361`), not a premultiplied mode (probe: `ALPHA` before, `NONE` after).
- So in v6.4 every primitive after the first text **overwrote** instead of blending. In the viewport's premultiplied merge that adds the colour on top: the hover halo after a contact label became a bright wash.
- v6.5's `_alpha_blend()` in `_fill` / `_lines` and the blend set in `_sdf_draw` fix this.
- **Test:** the frame drawn over an opaque background vs drawn into a transparent buffer and composited. They match only if every primitive blends.

| code | marks frame: max level diff / pixels > 3 | hover frame |
|---|---|---|
| v6.4 | 102 / 61 615 | 102 / 62 991 |
| v6.5, patched | 2 / 0 | 2 / 0 |

- The builder's "panels are lighter / darker" came from the **alpha channel of the saved PNGs**. In a viewport the panels look as in v6.4 (0.05 vs 0.03 added on 60 % of the scene).
- The builder's v6.4 "before" pictures carry that alpha artefact. Mine (`review\pictures`) are composited RGB.
- (Drag frames differ in both versions, because the timing text changes between two renders.)

### Finding 3: marks twice too large on HiDPI screens (fixed)

`system.ui_scale` is `U.scale_factor` (`rna_userdef.cc:6540-6542`). It already contains the DPI and the pixel size (`wm_window.cc:764-775`; `pixelsize = dpi/64`, so 2 from scale 1.78). V65 multiplied by `pixel_size` again (`:1449`). Patched `:1459`.

| UI scale / pixel size | label height | dot (core) v6.4 | v6.5 | patched | dot / label v6.5 → patched |
|---|---|---|---|---|---|
| 1.0 / 1 | 9 | 10 | 10 | 10 | 1.11 → 1.11 |
| 1.5 / 1 | 15 | 14 | 16 | 16 | 1.07 → 1.07 |
| 2.0 / 2 | 19 | 20 | **42** | 22 | **2.21** → 1.16 |

Picture: `pictures\rv65_v65_rv65_zoom3_ui2_px2_Hips.png`.

### Finding 4: colours, hover vs pin, colour-blind check (fixed by shape, one colour adjusted)

**Sizes and family** (`out\g_rv65\g_main.json`, UI scale 1, measured pixels):

| mark | v6.4 | v6.5 / patched |
|---|---|---|
| dot core / with casing | 10 / 12 | 10 / 14 |
| square core / with casing | 14 / 16 | 10 / 14 (= dot) |
| ring line centre / outer | 35 / 38 | 30 / 34 (-14 %) |
| outline line centre / outer | 24 / 28 | 20 / 24 (-17 %) |

- All marks are concentric (same centre pixel).
- At 4x the edges are smooth with no dark or light fringe (`pictures\*zoom4*`), on dark, light and skin backgrounds.
- Small point, not changed: the outline's corners (7.5·√2 = 10.6 units) still touch the ring (10.9). This was the same in v6.4.

**CIEDE2000** (own code, Sharma pairs exact; Machado 2009 matrices, severity 1):

| pair | normal | deuteranopia | protanopia | tritanopia |
|---|---|---|---|---|
| pin live / recorded | 27.9 | 21.4 | 27.6 | 20.0 |
| lock live / recorded, v6.5 | 15.0 | **7.6** | 11.4 | 17.3 |
| lock live / recorded, patched (0.33, 0.17, 0.70) | 17.8 | 12.1 | 16.1 | 20.9 |
| pin live / lock live | 60.7 | 72.6 | 64.8 | 60.6 |
| pin live / theme selected (hover) | 15.1 | 8.7 | 13.7 | 10.7 |
| pin live / theme active (drag) | **8.1** | **4.9** | 6.8 | 7.7 |

- **Recorded lock.** 7.6 for deuteranopia (about 6 % of men) is too close for a 10 px mark. Patched `:78`: same hue (HSV 258°), darker, the same rule as the pins.
- **Hover and drag vs pin.** v6.5 filled the hovered or dragged joint's core with the theme colour (`:1481`). `#ffaa40` sits 8 from the pin's `#ff8c00` (4.9 for deutans), and both are small filled dots.
  - I did not override the theme. I changed the shape: the core stays white (as in v6.4), and the theme colour lives in the soft halo, raised from 0.16 to 0.28 so it reads as orange, not brown (patched `:87`, `:1492-1493`).
  - A coloured ring was tried and dropped: a ring is the rotation pin.
  - Rule: filled orange = pin location, orange ring = pin rotation, soft glow = hover or drag.
- **Theme pair.** `object_selected` / `object_active` are View 3D "Object Selected" `f15800` and "Active Object" `ffaa40` (`userdef_default_theme.c:412, 417`). This is what the animator named, so it is the right pair. One function (`theme_hover_drag`) is kept.
- **Theme pixel test** (`scripts\t_rv65.py`, patched; the builder's t65 counted the dot core):
  - halo with `object_selected` = green: 321 green px (0 with the default theme);
  - drag with `object_active` = green: 359 px at the dragged joint and 211 px at the cross.
  - The drag line was never drawn in the builder's harness (`target_draw` is only set by the modal). I set it by hand.

**Peak contrast of the hover** (window-faithful, 70×70 px window, mean / max |ΔL*|, 16 ms frames):

| code | peak mean | peak max | largest step per frame | frames to 90 % in / 10 % out |
|---|---|---|---|---|
| v6.4 (= v6.3) | 3.53 | 90.7 | 1.67 | 7 / 7 |
| v6.5 | 2.35 | 56.8 | 1.59 | 6 / 10 |
| patched | 2.38 | 80.5 | 1.59 | 6 / 9 |

The patched hover is about a third below v6.4 on average. Its maximum is the white core on the orange glow, which is still below v6.4's.

### Finding 5: a slow viewport stretched every fade to 10 redraws (fixed)

The "gap over 0.1 s = no time" rule (`:1590`) also applied while a fade was running. With redraws slower than about 0.1 s, the POST_VIEW pass reset the clock at every frame, so the fade moved only 16 ms per tick-and-redraw cycle. Patched `:1602`: the rule only applies to a settled fade (idle). Simulation (`scripts\f_fade.py`, tick, then a redraw of D s through both handlers):

| frame time D | v6.5 ticks / seconds of redraws | patched |
|---|---|---|
| 16-90 ms | 3-6 / 0.2-0.3 s | same |
| 120 ms | 10 / 1.4 s | 2 / 0.3 s |
| 200 ms | 10 / 2.2 s | 2 / 0.4 s |
| 500 ms | 10 / 5.2 s | 2 / 1.0 s |

The builder's cause analysis is right. `wm_draw.cc:1127` clears `do_draw` after the region draw. Even more directly, `ED_region_tag_redraw` ignores any tag while the region has `RGN_DRAWING` (`area.cc:527, 676`), so a `tag_redraw` inside a draw handler is always lost. Python timers run in the event loop (`wm_event_system.cc:597`), so the 16 ms timer redraws with a still mouse. The builder's t65 on the patch confirms:
- fade-in takes 11 ticks, fade-out 14;
- idle: the tick returns None at once, and 50 idle draws make 0 requests and start 0 timers.

### Finding 6: Blender's Overlays switch did not hide the gizmos (fixed)

Python draw callbacks run with `V3D_HIDE_OVERLAYS` (`draw_context.cc:1885` → `1665`; `area.cc:571`). Yet the Puppet section greys under that switch, as its neighbours do. Patched `:1460-1461` and `:1640-1641`: both handlers return when the view's `overlay.show_overlays` is off. Pixels with Overlays off: v6.5 89 883, patched 0.

### Finding 7: after File > Open / Revert during a fade, no fade timer ever again (fixed)

`BLI_timer_on_file_load` drops non-persistent timers (`BLI_timer.cc:135-146`, `wm_files.cc:672`), but `C.fade_timer` stayed True, and both start functions only looked at the flag.
- Delivered: after the load the timer is gone and the flag is True. Neither a hover change nor a draw starts a timer again, so fades froze for the session.
- Patched `:1624`, `:1629`: the start functions ask `bpy.app.timers.is_registered`. Test S2: both start again.

### Finding 8: Overlays > Puppet panel (fixed)

- **Parent.** `VIEW3D_PT_overlay_bones` is the pose popover (`space_view3d.py:1231`, `10635`). It is registered and has no icon.
- **Poll.** `CORE.ready and mode == 'POSE'` (`:1177`) also showed the section for another armature and with another tool. Patched `:1182-1184`; triangle `:1191`, greying `:1195`: only the puppet's armature with the Puppet Pose tool. Object Mode and Weight Paint stay hidden (`out\s1_rv65\s_store_1.json`).
- **Layout.** The master checkbox gets the Bforartists disclosure triangle (▾ on, ▸ off), as "Active Object" in the Gizmos popover (`space_view3d.py:9834-9843`). Tint strength greys while Highlight sections is off (house rule). The fades stay active, because they also drive the joint hover. Checkboxes come before their labels.
- **Sidebar.** The pointer line is present. None of the eight moved properties is still drawn there (builder's check, passes on the patch).

### Finding 9: Show gizmos off is not a trap any more (fixed)

- **Decision.** Hidden gizmos still drag and pin, like posing with Overlays off. Turning the tool into a dead zone would surprise more than help.
- **What was missing.** Feedback. With the master off there was no 3D redraw (fine), but also no sidebar redraw, so the Joint line froze. Nothing said why nothing shows.
- **Patch:**
  - `show_overlay` and `gizmo_opacity` get `update=_rmb_changed`, so the status hint is rewritten at the next move (patched `:1163-1164`);
  - the hover operator tags only the `UI` regions when hidden (patched `:781-783`);
  - the status line ends with "(puppet gizmos hidden: Overlays > Puppet)" (patched `:785`).
- **Test S4:** shown, 1 area redraw; hidden, 0 area redraws, 1 sidebar redraw, the suffix present and no timer.

### Finding 10: GPU resources and state (fixed / confirmed)

- **Shader lifetime.** The SDF shader and quad are built once and now released in `unregister` (patched `:2045`). t65's unregister in `-b` passes and does not crash.
- **GPU state after a draw** (set to MULTIPLY / GREATER / mask off / width 3 before): blend NONE, depth LESS_EQUAL, mask and width untouched. The end state is the same as v6.4. `_sdf_draw` restores the caller's blend.
- **Fallback forced** (`_sdf["ok"] = False`): the same sizes (dot 10/14, square 10/14, ring 30, outline 20 px) and no errors.
- **Draw cost**, 61 marks + 30 joints, 3 × 60 draws:

| code | ms per draw |
|---|---|
| v6.4 | 3.27-3.32 |
| v6.5 SDF | 1.28-1.33 |
| v6.5 fallback | 3.34-3.46 |
| patched SDF (with the sRGB conversion) | 1.24-1.26 |

The patched shader is 2.6x faster than v6.4, not slower.

### Finding 11: where the settings live (warning, no change)

`WindowManager.puppet_w5` (`out\s1_*`, `out\s2_*`):
- the values survive File > Open in the same session (the window manager is kept);
- they are not in the file (`wm.keys()` is empty after a reload);
- a new process starts with the defaults;
- they are one set for all 3D views.

Moving them from the sidebar kept every value: same property names. Blender overlays are per 3D view and saved. **Native proposal:** RNA on `View3DOverlay`, drawn in `VIEW3D_PT_overlay_bones.draw`.

### Finding 12: the hover never fades out when the mouse leaves the view (warning)

`PUPPET_OT_hover` is a tool keymap item on the WINDOW region. No event reaches it once the mouse is over the sidebar, the header or another editor. A tool or mode switch stops the draw. Either way, `C.hover` stays set and the joint stays lit (alpha 1, test S3) until the mouse returns. This was the same in v6.4.

**Proposal.** In a native version the gizmo map clears the highlight on region exit (`wm_gizmomap_highlight_set`). In the prototype, `_watch` (5 Hz) could at least clear `C.hover` when the tool is no longer active. A window-level pass-through modal would cover leaving the region, but it is too invasive for a review patch.

### Finding 13: no behaviour change (regression)

**`tests_headless.py`, patched vs `tests\out\rv64p_final_*`** (`scripts\cmp_hl.py`, `scripts\cmp_sections.py`):

| comparison | bool/str leaves | differ | which |
|---|---|---|---|
| plain baseline → patched A | 186 | 1 | `head flick/pending_at_end` |
| plain baseline → patched B | 186 | 0 | - |
| **plain A vs B (same code)** | 186 | 1 | `head flick/pending_at_end` |
| rigify baseline → patched A / B / C (alone) | 210 | 4 / 3 / 2 | `foot_R` / `head flick/pending_at_end`, `3b_cancel_while_pending` (2 flags) |
| **rigify A vs B (same code)** | 210 | 1 | `head flick/pending_at_end` |

- **Round trip** `10_worst_return_error_mm`: plain 0.0067, Rigify 0.2014 (both equal v6.4). `8_worst_rig_moved_by_the_switch_itself_mm` = 0.0.
- **Numeric leaves.** 270-330 differ in every pair, A vs B included, in the same sections (budget-bound solves). Their size is the same as between two runs of one code.
- **The `3b` flags.** "pending after 2 settle ticks" is a wall-clock budget question. It flips with the machine's load, for v6.4 code too (note at the end of this finding).

**Other checks**

| check | result |
|---|---|
| builder t65 on the patch | 48 / 53 pass. The 5 fails are by design: the core is no longer theme coloured (2 checks); the "drag line" check counted the core (it never saw the line); the hover-gate check counts source text; the poll check's stand-in has no object. My t_rv65 replaces the colour checks |
| builder t_ctx (context menu) on the patch, steps and tentacle | 54 / 55 each. C1 fails by design (RV64 finding 2), as in v6.4 |
| v6.4 review t_rv64 (keymap replay, menu, undo, unregister) | 67 / 67 on both scenes |
| animator keys | untouched in every t_ctx entry (`KEYCH []`) |
| 6 variety rigs + 2 scenes (`scripts\var_all.sh`) | 0 errors; every value (joint drag, skin drag, pin set/clear, live hold, bake hold, remove-bake rows) **identical** to the v6.4 review's final run |
| launcher (`scripts\launcher_test.ps1`, `out\launcher_test.txt`) | 12 dry runs `-Native 0/1/shadow` print the command, write 0 files, leave the caller's environment identical; native_boot comes first only for 1 / shadow; `-Native 0` command identical to v6.4 after normalising; real path of a copy with `whoami.exe` restores the environment |

**The `3b` flags are noise.** Four more Rigify runs alone, alternating codes (`out\v65d_rigify_alt*`, `out\v64_rigify_alt*`): **v6.4 code** gave `all_were_pending` True once (530.6 mm moved after 2 ticks) and False once (592.2 mm); delivered v6.5 gave True twice (426.1, 530.6 mm). The distance moved before cancel jumps between a few fixed levels (426 / 461 / 530 / 565 / 592 mm), which is how many sub-steps fit in the wall-clock budget. Every cancel still restores exactly (`joint_mm` 0.0 in all rows).

### Finding 14: code hygiene

- Every V65 hunk carries `V65 (note N)`. Every review hunk carries `RV65 (finding N)`: 15 hunks, 10 findings in code, no solver file touched. `puppet_v57.py` is unchanged by the review.
- **Line endings.** Both v6.5 files switched from LF (v6.4) to CRLF, so a plain diff shows every line. Use `diff --strip-trailing-cr`. The patched file keeps CRLF.
- **Section cache.** `SectionDraw` now drops colour arrays not used by the current draw (`puppet_v57.py:154-173`). Correct, but a fade rebuilds an array per 1/16 step. Fine at the default 60k vertex budget.

### Patch

- `code_patch\puppet_window.py` (full file) and `.diff`: 15 hunks.
- `code_patch\TRY_ME.md` and `.diff`: the colour check, the HiDPI sentence, the glow rule, the recorded lock, what Overlays, Show gizmos and the poll do now, session-only settings, and the stale hover as a known rough edge.
- Pictures in `pictures\`, all window-faithful (sRGB buffer, linear merge, opaque RGB):
  - `rv65_BEFORE_left_AFTER_right_*`: v6.4 left, patched right, for marks on dark, light and skin; hover; drag; 4x crops of Hips (pin + ring + lock), LeftHand, RightArm, RightFoot, hover and drag;
  - `rv65_v64_v65_rv65_*`: the three versions, showing finding 1;
  - `rv65_v65_rv65_zoom3_ui2_px2_Hips.png`: finding 3;
  - `rv65_marker_sheet_*`: every mark, live and recorded, at real size, 4x.

## 🧪 Not tested

- **Anything in a real window:**
  - the colours on the user's monitor and colour management (I used the viewport's buffer format and its merge formula, not its OCIO view transform);
  - the Overlays popover layout, the triangle and greying;
  - the real smoothness of the 150 / 220 ms fade;
  - the status bar suffix;
  - the section tint on the real mesh (POST_VIEW, not rendered).
- macOS Retina, or a real Windows 200 % screen (pixel size 2 was simulated through the preferences the draw reads).
- Linear vs sRGB blending of the AA edge on the user's GPU (the renders blend in linear, as the viewport does).
- Undo while a fade runs: Python timers are not touched by undo (`BLI_timer` only drops on file load), but this was not replayed.
- The stale-hover fix (finding 12 is a proposal only).
- The C++ solver (`-Native 1`) in a window. No draw code touches it; the launcher dry runs pass.
