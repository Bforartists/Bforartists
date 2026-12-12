# Puppet Pose window edition v6.5 ("gizmo consistency pass") with a priority solver experiment for limits that give way gradually, and the independent review of both (tracker task #7175)

Research prototype in Python, not a Bforartists feature. This folder is the eleventh step of the window tool record in [`../README.md`](../README.md). It runs on solver kit v6.1 ([`../../kit/v6_1/`](../../kit/v6_1/FIX_REPORT_V6_1.md)) and follows window v6.4 ([`../v6_4/`](../v6_4/README.md), merged with [#7286](https://github.com/Bforartists/Bforartists/pull/7286)) and, before it, window v6.3 ([`../v6_3/`](../v6_3/README.md)). The code file of this folder is the complete v6.5 window file, which contains the v6.4 changes, so the folder runs on its own. The builder's fix report is [`FIX_REPORT_V6_5W.md`](FIX_REPORT_V6_5W.md) (with a marked note on top); the independent review is [`review/REVIEW.md`](review/REVIEW.md); the text for a hands-on try is [`TRY_ME.md`](TRY_ME.md). The second part of this folder, the priority solver experiment, has its own entry point: [`priority_limits/README.md`](priority_limits/README.md).

**Index files.** `../README.md` and `../../PUPPET_ROUNDS.md` are **not** changed here (this folder was prepared while window v6.4, which edits them, was still open): the row for v6.5 in both, the "versions 5 to 6.5" wording and the hands-on lines follow in a later round. This README is the entry point until then.

Three levels: [1. Overview](#1-overview), [2. For artists](#2-for-artists), [3. Technical details](#3-technical-details).

**State.** Part B (priority solver experiment) was tried by hand in a real window on 2026-12-11, in a copy of the v6.5 window files, written up in [`priority_limits/README.md`](priority_limits/README.md). Part A (window v6.5, the look): **its marks and the Overlays > Puppet section were on screen during that hands-on, but no feedback on the look was given or recorded; there is no verdict on the look yet.** Everything else was measured headless (Bforartists 5.3.0 (Blender 5.4.0 Alpha core), background mode, copies of the scenes and rigs). The pictures in this folder are real GPU renders made offscreen by the window's own drawing code, in a buffer of the same format as the 3D view's overlay buffer (`review/pictures/`); that is not a window.

## 1. Overview

**What and why.** The animator looked at the marks of window v6.3 and gave notes on the look: the pin dot and the lock square should be the same size, pins should share one colour pair and locks another, the edges should be smoother, the hover and drag colours should come from the Blender theme, the joint hover should fade calmly, and the display settings should leave the sidebar for the Armature Overlays popover, with a slider that makes all gizmos more or less transparent. Window v6.5 does exactly that and nothing else: it is drawing and settings only, the solver, the pins and the contacts are untouched.

- **One size, two colour families.** Dot and square are the same size; the ring and the lock outline are 14 to 17 % smaller and have one line weight. Pins are orange (`#ff8c00`), locks are blue (`#2961f2`); a mark that is recorded (keyed) is darker: pins `#c23b1a`, locks `#542bb3`. The shape tells location from rotation.
- **Theme colours.** The hover glow takes the theme's *Object Selected* colour, the drag line, cross and glow take *Active Object*.
- **Smooth edges** on every dot, ring and square, by a small signed-distance shader (1 px soft edge), with the old drawing as a fallback.
- **A calmer hover** that fades in (150 ms) and out (220 ms) for the joint and the skin tint together.
- **Overlays > Puppet.** Pose Mode, the pose icon next to Overlays, section *Puppet*: Show gizmos (master), Gizmo opacity, Show puppet skeleton, Highlight sections, Tint strength, Fade in, Fade out, Show contact labels.

**The review's main finding.** The new smooth-edge shader wrote its colours straight into the 3D view's overlay buffer, which is an sRGB buffer, without converting them. In a real viewport every dot, ring and square would have come out much lighter than designed: the orange pin yellow (`#ffc400`), the blue lock sky blue (`#6fa6f9`). The builder's offscreen renders could not show it, because they were drawn into a plain 8-bit buffer. The review proved it by rendering into the same buffer type as the viewport and fixed it (the shader converts, as Blender's own shaders do). The review also fixed nine smaller things (see 2 and 3.3): marks twice too large on HiDPI screens, Blender's own Overlays switch not hiding the gizmos, a fade that stalled on a slow viewport or died after File > Open or Revert, the panel showing for any armature, a filled orange hover dot that could be read as a pin, a recorded lock too close to the live lock for deuteranopia, the missing feedback with Show gizmos off, and a shader that was not released. The code in this folder is the patched state. The review's verdict: good direction, **not to be tried in a window without its patch**; with the patch it is ready for a try.

**Regression.** The final `tests_headless.py` run after the patch against the final run of v6.4 (`tests/out/rv65p_final_*` against `rv64p_final_*`): **plain 0 of 183 boolean and string results differ, Rigify 1 of 209**, and that one is a wall-clock "pending" flag (`foot_R flick/pending_at_end`). The round trip puppet to normal to puppet is 0.0 mm after the menu entries.

**Part B in one paragraph.** Seven earlier weighted designs for limits that give way gradually failed in the window v6.3 review. The experiment in `priority_limits/` orders the body in levels (pins, the drag, "the body stays put" hop by hop from the pulled limb, posture) with a comfort zone before each limit and a cost on sliding the whole body. It is a switch (`-Priority` in the launcher), **off by default, an experiment, not a default**. With the switch unset the results are bit-identical to window v6.5. Hands-on in a real window found one open fault, a noticeable delay on Rigify, and an overall more stable feel. Read [`priority_limits/README.md`](priority_limits/README.md).

This is research only: a Python prototype and its record, nothing outside `_misc/spikes/7175-full-body-solver/` is touched.

## 2. For artists

### What changed against v6.4 (and v6.3)

1. **One size.** The pin dot and the lock square are the same size: 10 px at UI scale 1, 16 px at 1.5, 22 px at 2 (core without the dark casing). The rotation ring and the lock outline are 14 to 17 % smaller than in v6.4 and share one line weight.
2. **Two colour families.**

   | Mark | Live (session only) | Recorded (keyed) | Shape |
   |---|---|---|---|
   | Location pin | orange `#ff8c00` | ochre red `#c23b1a` | filled dot |
   | Rotation pin | same orange | same ochre red | ring |
   | Lock stop | blue `#2961f2` | darker, purpler blue `#542bb3` | filled square |
   | Lock rotation | same blue | same purpler blue | square outline |
   | Hover (joint, skin) | theme *Object Selected* (default `#f15800`), soft glow | | |
   | Drag (line, cross, joint glow) | theme *Active Object* (default `#ffaa40`) | | |

3. **Hover and drag show as a soft glow around the joint. The joint dot itself stays white**, so a filled orange dot always means a pin. (The builder filled the hovered core with the theme colour; the review found it only 8 CIEDE2000 steps from the orange pin and changed it.)
4. **Smooth edges** at any size.
5. **A calmer hover.** It fades in (150 ms) and out (220 ms), joint and skin together, and its peak contrast is about a third lower than in v6.4.
6. **Overlays > Puppet.** The display settings moved from the sidebar into the Armature Overlays popover of Pose Mode (pose icon next to Overlays), section *Puppet*: **Show gizmos** (master; the rest folds away under a triangle when off), **Gizmo opacity** (0 to 1; it multiplies the alpha of every mark, label, panel, tint and highlight; at 0 the gizmos count as hidden), Show puppet skeleton, Highlight sections, Tint strength, Fade in, Fade out, Show contact labels. The sidebar keeps Drag by surface, Rotate section, Vertex budget, Right-click, Hold tolerance, the bake buttons and Hide rig bones, and has a line "Display settings: Overlays > Puppet".
7. **Blender's main Overlays switch now hides the puppet gizmos too**, like the rig bones. With Show gizmos off (or opacity 0) nothing is drawn but the tool still drags and pins; the status bar says "(puppet gizmos hidden: Overlays > Puppet)".
8. The settings last for the session and are shared by all 3D views. They are not saved in the file.

![Marker sheet: every mark live and recorded, v6.4, v6.5 as delivered and patched](review/pictures/rv65_marker_sheet_v64_v65_patched_dark.png)

*Real GPU render in a buffer of the viewport's format (`review/scripts/g_sheet.py`).*

![Hover, before (v6.4, left) and after (patched v6.5, right)](review/pictures/rv65_BEFORE_left_AFTER_right_hover_dark.png)

![Drag, before (left) and after (right)](review/pictures/rv65_BEFORE_left_AFTER_right_drag_dark.png)

![4x crop of a hip joint with a pin, a ring and a lock, before (left) and after (right)](review/pictures/rv65_BEFORE_left_AFTER_right_zoom4_Hips.png)

### What the review found, in plain words

- **The colours would have been wrong in a window.** With the builder's shader the orange pin came out yellow and the blue lock sky blue. The review's patch converts the colours; in the window-faithful renders the live ring is `#ff8c00` again, the live lock `#2961f2`, the recorded pin `#c23b1a` and the recorded lock its design colour `#542bb3` (the sampled values are in 3.3).

  ![Finding 1: v6.4, v6.5 as delivered and patched (4x crop of a hip joint)](review/pictures/rv65_v64_v65_rv65_zoom4_Hips.png)

- **Marks were twice too large on HiDPI screens** (UI scale 2 with pixel size 2: 42 px instead of 22). Fixed.
- **Blender's Overlays switch did not hide the gizmos.** Fixed (89,883 touched pixels with Overlays off, 0 after).
- **A slow viewport stretched every fade** (a 120 ms frame time made the fade take 1.4 s). Fixed. After File > Open or Revert during a fade, no fade timer ever started again; fixed.
- **The panel showed for any armature and any tool.** Now only on the puppet's armature in Pose Mode with the Puppet Pose tool. The master checkbox has the Bforartists disclosure triangle.
- **The recorded lock was too close to the live lock for deuteranopia** (CIEDE2000 7.6): darker now (12.1).
- **Solver, pins and contacts are untouched.** Every regression equals v6.4.

### What is still open

- **No verdict on the look yet.** The marks were on screen during the part B hands-on, but nothing about them was recorded. Whether the colours on your screen and colour management read as designed, the layout of the Overlays popover, the real smoothness of the 150 / 220 ms fade, the section tint on the real mesh and the look of the darker panel backgrounds are open. If the pin looks yellow and the lock sky blue, the patch is not in.
- **The hover does not fade out when the mouse leaves the 3D view.** From a joint straight to the sidebar or the header (or a tool switch) the joint stays lit until the mouse comes back. The same in v6.4. A native version would clear it on region exit.
- **The recorded lock is a violet blue.** It keeps the builder's hue and only got darker. If it reads as purple, that is a finding.
- **The orange pin is close to the theme's orange.** CIEDE2000 8.1 against the Active Object orange (15.1 against Object Selected). The shape rule (filled orange is a pin, glow is hover or drag) is what separates them.
- **A joint with a rotation pin and a lock:** the bone tint is orange over blue and mixes to a salmon pink.
- **Not tested:** see [3.8](#38-not-tested).

## 3. Technical details

### 3.1 Files

| Path | Content |
|---|---|
| `README.md`, `EDITS.md`, `NOT_INCLUDED.md`, `KIT.md` | written for publication |
| `FIX_REPORT_V6_5W.md` | the builder's report, with a marked note on top |
| `TRY_ME.md` | text for a hands-on try, the review's patched text (`review/code_patch/TRY_ME.md.diff` shows the review's change) |
| `KIT_FILES.txt`, `launch_user_window.ps1`, `launch_test_window.ps1`, `run_*.sh` | kit file list, launchers (the native paths are required parameters, see `EDITS.md`), runners |
| `code/puppet_window.py`, `code/puppet_v57.py` | the two code files that changed in this version, patched state (builder hunks `V65 (note N)`, review hunks `RV65 (finding N)`); every other code file equals a published one (`KIT.md`) |
| `scenes/` | the two `launch_*.json` files (`tentacle_wall.py` equals a published file, see `KIT.md`) |
| `tests/p65/` | the builder's scripts (`t65.py` checks, `colour65.py`, `pics65.py`, `draw65.py`, `de2000.py` and others), and added when publishing `cmp_hl_final.py` with its output `out/rv65p_final_compare.txt` |
| `tests/out/` | `hl_compare65.txt` (the builder's comparison of the delivered code), `p65_colour`, `p65_t65`, `p65_ctx_steps` (small result files) |
| `review/REVIEW.md` | the independent review |
| `review/scripts/` | the review's probes: `g_main.py` (window-faithful renders and measurements), `g_probe.py` (colour space probe), `g_sheet.py`, `t_rv65.py` (theme pixel test), `f_fade.py` (fade with slow frames), `s_store.py` (settings), `colour_rv65.py`, `launcher_test.ps1`, `cmp_hl.py`, `cmp_sections.py`, runners |
| `review/code_patch/` | the patch as diffs (`puppet_window.py.diff`, `TRY_ME.md.diff`) |
| `review/out/` | `colour`, `f_*`, `g_*` (JSON of the render measurements), `fin_t65`, `fin_ctx_*`, `fin_panel`, `s1_*`, `s2_*`, `trv_*`, `probe_*`, `var_fin_*` (variety), `launcher_test.txt` |
| `review/logs/` | `batch2.txt`, `hl_batch1.txt`, `hl_alt.txt`, `hl_v64_alone.txt` (exit codes of the runs) |
| `review/pictures/` | five pictures (LFS) |
| `priority_limits/` | part B, see its README |

### 3.2 Sizes and colours (`puppet_window.py`: `MARK_BASE`, `marks()`, `_PIN_PAIR`, `_LOCK_PAIR`, `MARK_COLORS`, `theme_hover_drag`)

Measured pixels at UI scale 1 (`review/out/g_*/g_main.json`; "core / with casing"; line centre for rings):

| mark | v6.4 | v6.5, patched |
|---|---|---|
| dot | 10 / 12 | 10 / 14 |
| square | 14 / 16 | 10 / 14 (= dot) |
| ring, line centre / outer | 35 / 38 | 30 / 34 (-14 %) |
| outline, line centre / outer | 24 / 28 | 20 / 24 (-17 %) |

The marks are concentric. The outline's corners still touch the ring (as in v6.4). Units are `m = 1.35 x ui_scale`; the review removed a second multiplication by the pixel size, because `system.ui_scale` already contains the DPI and the pixel size (finding 3): at UI scale 2 / pixel size 2 the dot core was 20 (v6.4), 42 (v6.5 as delivered), 22 (patched).

CIEDE2000 (the review's own code, checked on the Sharma pairs; Machado 2009 matrices, severity 1):

| pair | normal | deuteranopia | protanopia | tritanopia |
|---|---|---|---|---|
| pin live / recorded | 27.9 | 21.4 | 27.6 | 20.0 |
| lock live / recorded, v6.5 as delivered | 15.0 | **7.6** | 11.4 | 17.3 |
| lock live / recorded, patched `(0.33, 0.17, 0.70)` | 17.8 | 12.1 | 16.1 | 20.9 |
| pin live / lock live | 60.7 | 72.6 | 64.8 | 60.6 |
| pin live / theme *Object Selected* (hover) | 15.1 | 8.7 | 13.7 | 10.7 |
| pin live / theme *Active Object* (drag) | **8.1** | **4.9** | 6.8 | 7.7 |

The theme pair is `object_selected` / `object_active` of the View 3D theme (`f15800` / `ffaa40`), read at every draw. A native version maps this to `TH_SELECT` / `TH_ACTIVE`. Pixel test (`review/scripts/t_rv65.py`, patched): with `object_selected` set to green the hover halo has 321 green pixels (0 with the default theme); with `object_active` set to green the drag shows 359 green pixels at the dragged joint and 211 at the cross.

### 3.3 The colour space finding and the other review findings (`review/REVIEW.md`)

- **Finding 1.** The 3D view's overlay texture is `SRGBA_8_8_8_8`; Python draw callbacks draw into it with sRGB writes enabled, and Blender's built-in shaders convert their sRGB colour first. The v6.5 shader wrote `u_color` unconverted, so the hardware encoded it a second time. The conversion function of the built-in shaders is not available to Python shaders in this build, so the patched shader declares the built-in push constant `srgbTarget` and converts itself. Probe (`review/scripts/g_probe.py`): on an RGBA8 target all three draws give 255,140,0; on an SRGB8_A8 target (the viewport) the built-in fill gives 255,140,0, the v6.5 shader **255,196,0**, the patched one 255,140,0. Window-faithful renders (`g_main.py`, composited in linear light) sample: v6.5 as delivered pin ring `#ffc400`, recorded pin `#e28459`, live lock `#6fa6f9`, recorded lock `#a67ce7`; patched `#ff8c00`, `#c23b1a`, `#2961f2`, `#542bb2` (the design value of the recorded lock, `(0.33, 0.17, 0.70)`, is `#542bb3`; its blue channel is 178.5 of 255, so the two hex values are two roundings of the same colour).
- **Finding 2.** The builder's diagnosis "blf leaves a premultiplied blend mode" was wrong: it leaves blend NONE, so every primitive after the first text overwrote instead of blending. The builder's fix (set the blend per draw) was right; comments fixed. Test: a frame drawn over an opaque background against the same frame drawn into a transparent buffer and composited match only if every primitive blends: v6.4 max level difference 102 on 61,615 pixels, patched 2 on 0.
- **Finding 3.** HiDPI, above.
- **Finding 4.** Colours and hover against pin, above.
- **Finding 5.** The hover fade. In v6.3 and v6.4 the joint fade asked for its redraws with `area.tag_redraw()` inside the draw handler, which Blender throws away (`ED_region_tag_redraw` ignores tags while the region is drawing); the builder moved the fade to a timer that runs only while something moves (`C.jfade`, `_fades_now`, `_fade_tick`). The review found the "gap over 0.1 s counts as no time" rule also ran during a fade: with frames slower than about 0.1 s the clock reset on every redraw (120 ms frames: 10 ticks and 1.4 s; patched 2 ticks and 0.3 s, `review/out/f_*/f_fade.json`). Hover peak contrast (window-faithful, mean |dL*|): v6.4 3.53, v6.5 2.35, patched 2.38 (`g_*/g_main.json`).
- **Finding 6.** Python draw callbacks run with the view's overlays flag; both handlers now return when `overlay.show_overlays` is off.
- **Finding 7.** `BLI_timer_on_file_load` drops non-persistent timers but the flag said a timer existed; the start functions now ask `bpy.app.timers.is_registered`.
- **Findings 8, 9, 10.** Panel poll and disclosure triangle; feedback with Show gizmos off (status suffix, sidebar redraw); shader and quad released in `unregister`. Draw cost of 61 marks and 30 joints: v6.4 3.27 to 3.32 ms per draw, v6.5 shader 1.28 to 1.33 ms, patched 1.24 to 1.26 ms, fallback drawing 3.18 to 3.46 ms.
- **Finding 11.** The settings live in `WindowManager.puppet_w5`: they survive File > Open in the same session, are not in the file, and a new process starts with the defaults (`review/out/s*_*/`). A native version would be RNA on `View3DOverlay`, drawn in `VIEW3D_PT_overlay_bones.draw`, with the colours from `TH_SELECT` / `TH_ACTIVE` and the shader as a GPU overlay shader.
- **Finding 12.** The stale hover (warning, not fixed).
- **Finding 13.** Regression, 3.6.
- **Finding 14.** Both v6.5 code files switched from LF (v6.4) to CRLF in the work folder; a plain diff shows every line, use `diff --strip-trailing-cr`. (The copies in this record have the line endings normalised by git.)

### 3.4 The patch

`review/code_patch/puppet_window.py.diff`: 15 hunks, each marked `RV65 (finding N)`; `puppet_v57.py` is unchanged by the review. The builder's hunks are marked `V65 (note N)` (73 lines in `puppet_window.py`, 5 in `puppet_v57.py`); the v6.4 markers (`V64`, `RV64`) are still in the file. There is no note 5.

### 3.5 Builder's numbers that the review changed

The builder's report (`FIX_REPORT_V6_5W.md`) gives the delivered code. After the patch the builder's own `tests/p65/t65.py` passes 48 of 53 (the review's count; the raw file `review/out/fin_t65/t65.json` lists the five that fail); the five that fail test the delivered design on purpose (the core is no longer theme coloured: 2 checks; the "drag line" check counted the core and never saw the line; the hover-gate check counts source text; the poll check's stand-in has no object). The review's `t_rv65.py` replaces the colour checks (3.2). The builder's "panels are darker" came from the alpha channel of its saved PNGs; in a viewport they look as in v6.4. The builder's `pictures/` folder (before and after at UI scale 1 and 1.5) is not published here; the review's pictures (`review/pictures/`) are composited RGB in the viewport's buffer format and replace them.

### 3.6 Regression

- **`tests_headless.py`, final run after the patch against the final run of v6.4** (`tests/p65/cmp_hl_final.py`, output `tests/p65/out/rv65p_final_compare.txt`; the two raw result files per rig are over 30 KB and are not in this folder): **plain 183 boolean and string leaves, 0 differ; Rigify 209, 1 differs** (`/10_detail/foot_R flick/pending_at_end` True to False). The leaf counting is the v6.3 method (bool or str). Counting `None` leaves too gives 186 and 210 with the same differences. That the one Rigify flag is wall-clock is the review's inference from four more Rigify runs of both codes alternating (the result files of those runs are not in this folder, `review/logs/hl_alt.txt` has their exit codes; `3b_cancel_while_pending` flags flip with the machine's load, also for the v6.4 code), not from a repeat of this exact pair. Numeric leaves (budget-bound solves) differ in every pair, between two runs of the same code too: 214 (plain) and 277 (Rigify) in this final pair, 303 to 333 in the review's runs (`review/scripts/cmp_hl.py`, recounted on the raw files when publishing).
- The builder's comparison of the delivered code (`tests/out/hl_compare65.txt`) lists 8 boolean/string/length differences on plain and 9 on Rigify, all pending flags or the length of the flick tick series. That file is the run before the patch; the final run above is the one that counts.
- **Round trip:** `10_worst_return_error_mm` plain 0.0067 mm, Rigify 0.2014 mm (both equal to v6.4), `8_worst_rig_moved_by_the_switch_itself_mm` 0.0; puppet to normal to puppet after the menu entries 0.0 mm.
- **Context menu battery** (v6.4's [`t_ctx.py`](../v6_4/tests/p64/t_ctx.py)): the raw logs of the final run (`review/out/fin_ctx_*/`) say 56 checks and 1 failed, check C1 (a v6.4 check that fails by design since v6.4's review) on both scenes, that is 55 of 56. **The review's text says "54 / 55"**; the raw result files are published.
- The v6.4 review's `t_rv64.py` (key map replay) gives 67 of 67 on both scenes (the review's statement; its output files are not in this folder).
- **Variety rigs and scenes** (ARP, Mixamo, CloudRig, Rig Creator, quadruped, tube, wall, steps): 0 errors in all 8 (`review/out/var_fin_*/res.json`, exit codes `review/logs/batch2.txt`); the review states every value is identical to the v6.4 review's final run (that comparison is not in this folder).
- The older p61 and p62 batteries were not re-run in this round.

### 3.7 Launcher

`launch_user_window.ps1` is the v6.4 launcher with a changed folder name in one comment. **The native paths are required parameters here:** `-NativeDir`, `-NativeShim` and `-NativeBoot` have no local defaults and a line throws when one is empty with `-Native 1|shadow`, as in v6.4's published launcher ([`../v6_4/launch_user_window.ps1`](../v6_4/launch_user_window.ps1)) and the native step 1 launcher. `-Native 0` (the default) is unaffected. (`TRY_ME.md`, the review's text, still says these three have defaults; in this copy they must be given.) The launcher finds Bforartists through `BFORARTISTS` (or `PUPPET_BFA_EXE`, the full path of the executable) and the rig files through `PUPPET_WORK` (plain biped) and `PUPPET_RIGS` (Rigify); when one is not set it stops with "Bforartists not found: \bin\bforartists.exe" or "rig file not found: ...", before anything is written. A dry run of a copy of the published launcher with a stand-in executable, done when publishing, printed the command for `-Rig plain`, `-Rig rigify` and `-Launch` (native line `0`), stopped with "-Native 1|shadow needs -NativeDir, -NativeShim and -NativeBoot (...)" for `-Native 1` or `shadow` without all three paths, and wrote nothing. The review's `launcher_test.ps1` ran 12 dry runs (`-Native 0/1/shadow` times plain, Rigify, steps and wall): the command is printed, nothing is written (file count 111 before and after), the caller's environment is identical, the native boot script comes first only for 1 and shadow, and the `-Native 0` command equals v6.4's. That test ran with the local defaults of the three native parameters (`review/out/launcher_test.txt` as it was, paths replaced); the published launcher was parse-checked, not started.

### 3.8 Not tested

- **The look in a real window:** the marks were on screen during the part B hands-on, but no feedback on them was given or recorded. Open: the colours on a real monitor and with its colour management (the review used the viewport's buffer format and its merge formula, not the OCIO view transform); the Overlays popover layout, triangle and greying; the real smoothness of the fade; the status bar suffix; the section tint on the real mesh (it is drawn in POST_VIEW and was not rendered).
- macOS Retina or a real Windows 200 % screen (pixel size 2 was simulated through the preferences the draw reads); linear against sRGB blending of the smooth edge on other GPUs.
- Undo while a fade runs; the stale-hover fix (a proposal only).
- The C++ solver (`-Native 1`) in a window; no draw code touches it.

## Part B: priority solver experiment

See [`priority_limits/README.md`](priority_limits/README.md) for what it is, the score table against the old behaviour, the cost, the hands-on of 2026-12-11 and what still looks wrong. Part A and part B share no code: part B replaces two solver files (`priority_limits/code/solver/`) in a copy of this window and is switched on in the launcher with `-Priority`.
