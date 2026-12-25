/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * Puppet pose tool (BFA), part "Feedback" (#7368): the "Building Puppet" panel and the Level
 * pop-up, both drawn on top of the 3D views. See `puppet_hud.cc` for the design and invariants.
 */

#pragma once

namespace blender {

struct ARegion;
struct bContext;
struct wmWindowManager;

/* -------------------------------------------------------------------- */
/** \name "Building Puppet" panel (called by the scan job in `puppet_scan.cc`)
 * \{ */

/** A scan job was started. */
void puppet_hud_scan_started();
/**
 * Called on every tick of the scan job (main thread). Asks the 3D views that show the Puppet tool
 * to redraw when the whole percentage changed, at most 5 times a second (the panel is drawn by
 * their own draw callback, so it needs no active region).
 */
void puppet_hud_scan_tick(wmWindowManager *wm, float progress);
/** The scan job ended (finished, stopped, failed or killed): the panel goes away at once. */
void puppet_hud_scan_ended();

/**
 * Register the build panel's draw callback on the 3D view's main region type, once, at startup
 * (from `ED_gizmotypes_puppet_preselect_3d`, after the space types exist).
 */
void puppet_hud_register();

/** \} */

/* -------------------------------------------------------------------- */
/** \name Level pop-up
 * \{ */

/**
 * Ctrl + wheel: show the pop-up near the pointer in the region of the operator.
 * `count` is the number of candidate stops under the pointer (drawn as ticks), 0 for none.
 */
void puppet_hud_level_show_at_pointer(const bContext *C, int count);
/**
 * Level, Auto or Full Body changed in a panel (header slider, popover, right-click panel, keymap
 * edit): show the pop-up at the last hover position of the view the pointer was last in, or at
 * the centre of the first 3D view. Needs no context, it runs from RNA update callbacks.
 */
void puppet_hud_level_show_from_panel();

/** Remember where the pointer is over a 3D view (the anchor of a pop-up from a panel). */
void puppet_hud_note_hover(const ARegion *region, const int mval[2]);

/** The tool went away or a file is loaded: hide the pop-up and the panel at once. */
void puppet_hud_popup_end();

/** \} */

/** File load and exit: drop the state, the cursor overlay and the pop-up timer. */
void puppet_hud_free_all();

}  // namespace blender
