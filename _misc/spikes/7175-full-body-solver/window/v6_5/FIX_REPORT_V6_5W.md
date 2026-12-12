# FIX_REPORT_V6_5W: gizmo and overlay consistency pass (window v6.5)

> **Note added when publishing.** The text below is the builder's report, written before the independent review ([`review/REVIEW.md`](review/REVIEW.md)). What the review changed or corrected: (1) the smooth-edge shader wrote its colours unconverted into the 3D view's sRGB overlay buffer, so in a viewport the marks would have been much lighter than the table below says (finding 1; fixed, the colours in the table are the intended ones); (2) the builder's cause "after `blf` text Blender leaves a premultiplied blend mode" is wrong, the blend mode is NONE (finding 2; the fix stays); (3) marks were twice too large on HiDPI screens (finding 3, the pixel table below is for pixel size 1); (4) the hovered or dragged joint core is not filled with the theme colour any more, the theme colour is in the soft halo and the core stays white (finding 4; the "Hover" and "Drag" rows describe the halo and line); (5) the recorded lock is darker, `(0.33, 0.17, 0.70)` instead of `(0.38, 0.20, 0.80)`; (6) the "gap over 0.1 s counts as no time" rule no longer applies during a fade, Blender's Overlays switch hides the gizmos, the fade timer restarts after File > Open, the panel shows only for the puppet's armature with the Puppet Pose tool, Show gizmos off gives a status suffix, and the shader is released in `unregister` (findings 5 to 10). After the patch the builder's `t65.py` passes 48 of 53, the five that fail test the delivered design on purpose. The final `tests_headless.py` run after the patch is compared with v6.4's in `tests/p65/out/rv65p_final_compare.txt` (plain 0 of 183, Rigify 1 of 209; the builder's comparison below is the run on the delivered code). The code in `code/` is the patched state. The builder's `pictures\` folder is not published (the review's pictures are in `review/pictures/`). The native launcher parameters are required here (`EDITS.md`). Window v6.4 is published in `../v6_4/`. The v6.5 marks and the Overlays > Puppet section were on screen during the hands-on of the priority experiment on 2026-12-11 (`priority_limits/README.md` 2.2), but no feedback on the look was given or recorded.

**Overview.** v6.5 answers the animator's notes 1-4 and 6-9 on the v6.3/v6.4 look. It is drawing and settings only: the solver, the pins and the contacts are untouched (headless regression equals v6.4, round trip 0.0 mm). The marks now have one base size; pins share one colour pair (orange, ochre red when recorded) and locks another (blue, purpler blue when recorded); hover and drag take the user's theme "selected" and "active" colours; discs, rings and squares are drawn by a signed-distance shader with a 1 px soft edge; the joint hover fades with the same pair of settings as the skin tint, driven by a timer that runs only while something moves; and the display settings moved from the sidebar into Overlays > Puppet, with a master checkbox and a Gizmo opacity slider. Every changed hunk in `code\puppet_window.py` (and two in `code\puppet_v57.py`) carries a `V65 (note N)` comment. There is no note 5.

## For the animator

| Mark | Live (session only) | Recorded (keyed) | Shape |
|---|---|---|---|
| Location pin | orange (1.00, 0.55, 0.00) | ochre red (0.76, 0.23, 0.10) | filled dot |
| Rotation pin | same orange | same ochre red | ring |
| Lock stop | blue (0.16, 0.38, 0.95) | purpler blue (0.38, 0.20, 0.80) | filled square |
| Lock rotation | same blue | same purpler blue | square outline |
| Hover (joint, skin) | theme "selected" (default orange f15800), soft | | |
| Drag (line, joint, section) | theme "active" (default orange ffaa40) | | |

- **Sizes.** The dot and the square are the same size; the ring and the outline are about 16 % smaller, same line weight.
- **Hover.** The joint highlight and the skin tint fade in (150 ms) and out (220 ms) together and are fainter at their peak.
- **Where the settings went.** Pose Mode > the *Armature Overlays* popover (pose icon next to Overlays) > section **Puppet**: Show gizmos (master, the rest folds away when off), Gizmo opacity, Show puppet skeleton, Highlight sections, Tint strength, Fade in, Fade out, Show contact labels. The sidebar keeps Drag by surface, Rotate section, Vertex budget, Right-click, Hold tolerance, bake buttons, Hide rig bones, and says "Display settings: Overlays > Puppet".
- **Gizmo opacity** multiplies the alpha of every mark, label, panel, tint and highlight. At 0 the gizmos count as hidden.
- **Look at:** the orange hover (theme "selected") is close to the orange pin (see the table below).

Pictures (real offscreen GPU renders, before left, after right) are in `pictures\`: `p65_BEFORE_left_AFTER_right_ui1_0_*` and `ui1_5_*` for `marks`, `hover`, `drag`, the `zoom4_*` crops (4x, nearest neighbour: Hips has pin, ring and lock together; LeftHand live ring; RightArm recorded lock; hover; drag), `marker_sheet` (live and recorded of the four marks), and `p65_AFTER_opacity_100_50_20.png`.

## Technical details

**Sizes** (`puppet_window.py` `MARK_BASE` etc., line 1386; `marks()` 1389). Units are `m = 1.35 x ui_scale x pixel_size`. Pixels at ui scale 1.0 / 1.5:

| mark | before v6.4 | after v6.5 |
|---|---|---|
| pin dot, colour (diameter) | 9.7 / 14.6 | 10.8 / 16.2 |
| pin dot with casing | 12.4 / 18.6 | 13.5 / 20.3 |
| lock square, colour (side) | 13.5 / 20.3 | 10.8 / 16.2 (== dot) |
| lock square with casing | 16.2 / 24.3 | 13.5 / 20.3 |
| lock outline, line centre (side) | 24.3 / 36.5 | 20.3 / 30.4 (-16.7 %) |
| rotation ring, line centre (diameter) | 35.1 / 52.6 | 29.4 / 44.2 (-16.2 %) |
| lines (casing / colour) | ring 3.0/2.0, outline 3.4/2.2 | 3.0/2.0 both |

**Anti-aliasing** (`_sdf_draw` 1339): one GPUShaderCreateInfo shader, a static quad per mark, fragment shader distance to the edge, `smoothstep` over 1 px; falls back to the old fan/strip drawing if the shader cannot be built. Two real bugs found by rendering: after `blf` text Blender leaves a premultiplied blend mode, so the transparent quad corners added white squares (fixed: alpha blend set per draw, restored after), and panels drawn after a text at reduced alpha came out light (fixed: `_alpha_blend()` in `_fill` / `_lines`; side effect: panels behind texts are slightly darker than in v6.4 at opacity 1).

**Colours** (`_PIN_PAIR`, `_LOCK_PAIR`, `MARK_COLORS`, line 78; ONE table). CIEDE2000 (code checked on Sharma pairs, `tests\p65\colour65.py`, `out\p65_colour\colour65.json`):

| pair | v6.4 | v6.5 |
|---|---|---|
| pin live vs recorded | 29.2 | 27.9 |
| lock live vs recorded | 26.8 | 15.0 (hue 223 -> 258 deg; a try at 267 read as purple) |
| pin vs lock, live / recorded | | 60.7 / 45.0 |
| vs theme object_selected (f15800): pin live / rec / lock live / rec | | 15.1 / 14.3 / 53.0 / 54.1 |
| vs theme object_active (ffaa40): pin live / rec / lock live / rec | | **8.0** / 33.9 / 63.0 / 69.0 |
| vs bone_pose (50c8ff): lock live / rec | | 32.7 / 47.9 |

The live orange pin and the theme "active" orange are only 8.0 apart: the drag line is a line and the dragged dot has a black casing, but this is the weakest spot. Rotation and location share the colours (test: `rotation_equals_location_colours`).

**Theme** (`theme_hover_drag` 91): `preferences.themes[0].view_3d` `object_selected` / `object_active`, read at every draw in both handlers. Chosen over `bone_pose` / `bone_pose_active` (light blue, cyan) because the animator named the object-selection "active" colour, and those cyans sit on the lock blue (33 / 50). A thin dark ring around the hover halo and the black casing of the drag line stay for contrast. A native version maps the function to `TH_SELECT` / `TH_ACTIVE` (`UI_GetThemeColor3fv`).

**Hover fade, finding.** In v6.3/6.4 the joint fade asked for its redraws with `area.tag_redraw()` **inside the draw handler**. `wm_draw.cc:1127` sets `region.runtime->do_draw = 0` right after the region draw, so that request is thrown away. The joint fade moved only while the separate section-fade timer happened to run (not at all with Highlight sections off or a heavy mesh) or while the mouse moved; its 135 ms against the timer's 120 ms could also stop it near the end and finish with a jump. Together with a peak alpha of 0.22 plus a dot growing from 3.4 to 4.5 and 1/8 quantised section steps, that is the "flashy" feel. This is from reading the C code; a real window cannot be run here. Fix: `C.jfade` (same `TintFade`, same `_ease`, same Fade in / out) advanced by `_fades_now` (1584) from both draw handlers and from `_fade_tick` (1594), which now serves both and stops when settled or when gizmos are hidden; the draw requests no redraw. Section steps 1/16, hover tint peak 0.75 -> 0.55, halo 0.22 -> 0.16, ring 0.45 -> 0.30, dot growth 1.2 -> 0.7. A gap over 0.1 s counts as no time (no jump after idle). Unregister clears both fades and the timer.

**Overlay panel** (`VIEW3D_PT_puppet_overlay` 1173): sub-panel with `bl_parent_id = "VIEW3D_PT_overlay_bones"`, title "Puppet", no icon, poll Pose Mode and tool ready; `space_view3d.py` is not edited. Rows: one `separator()` indent as in "Show Bone X-Ray". `show_overlay` (renamed "Show gizmos", same property so values keep), new `gizmo_opacity` (0-1) and `show_contact_labels`. Fade defaults now 150 / 220 ms. `SectionDraw` (v57) drops colour arrays not used in the current draw (the opacity slider would otherwise grow the cache).

**Tests** (`tests\p65`, run with `run_p65.sh`; `t65.py`: 53 checks, all pass):
- Opacity: 0.5 and 0.2 vs 1.0 over 71 734 touched pixels: 97.3 % / 98.4 % within 14 levels of the linear prediction (translucent overlaps are not linear), no pixel outside the opacity-1 marks beyond 4 levels, opacity 0 equals the background exactly.
- Master off: image equals background, 0 `tag_redraw`, tick returns None, no timer; the hover operator gates both its timer and its redraw.
- Theme: changing `object_selected` changes the hover dot pixels; changing `object_active` changes the drag line (47 pixels in the new colour).
- Redraw counts (simulated clock, 16 ms ticks): fade in 11 ticks (150 ms), fade out 14 (220 ms), same pair with 450 ms gives 30; idle: tick returns None on the first call, 50 idle draws give 0 redraw requests and 0 timers.
- Settings: moved properties keep their values; the panel draws the 8 rows with master on and only the master with it off; the sidebar no longer draws the 8 moved properties, still draws the behaviour ones, and has the pointer line.
- Unregister: no panel, timers, draw handles, handlers or WM property.
- `tests_headless.py` plain and Rigify vs `tests\out\rv64p_final_*` (`out\hl_compare65.txt`): all numeric differences outside the wall-clock sections (flick, tick-by-tick, cancel-while-pending) are zero; boolean/string/length differences are only `pending_at_end` / `all_were_pending` / `pending_at_cancel` flags and the length of the flick tick series (plain 8, Rigify 9; wall-clock noise). The baseline JSONs had `v6_4_window` replaced by `v6_5_window` in path strings. Round trip: `10_worst_return_error_mm` plain 0.0067, Rigify 0.2014 (equal to v6.4), `8_worst_rig_moved_by_the_switch_itself_mm` 0.0; puppet -> normal -> puppet after menu entries 0.0 mm (`p64\t_ctx.py`, the one known failure is the v6.4 title-label check, by design).

**Native version.** RNA properties on `View3DOverlay` (puppet show, opacity, highlight, tint, fade in/out, contact labels, skeleton), drawn in `VIEW3D_PT_overlay_bones.draw` under "Armature Overlays"; colours from `TH_SELECT` / `TH_ACTIVE`; the SDF shader as a GPU overlay shader; fades through the region redraw timer.

## Cannot be judged without a window
- The Overlays popover itself (layout, spacing, sub-panel header, greying with Overlays off); only a recording-layout stand-in of the draw calls was tested.
- Whether the timer redraws really give a smooth 150 / 220 ms fade on the user's machine; the cause analysis is from the C source.
- How the SDF edge looks on the user's monitor and DPI (pixel_size is read but only tested at 1.0), and the real look of the section tint (POST_VIEW, not rendered in the pictures).
- Whether the theme orange hover and drag read clearly against the orange pin on the user's own theme.
- The darker panel backgrounds in the real viewport.
