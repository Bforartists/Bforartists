# Important Hotkeys: visual upgrade (#7344)

Proposal only. Nothing in `scripts/addons_core/important_hotkeys_BFA.py` is changed yet.
The pictures are mock-ups drawn by a throwaway script in a real 3D View; the keys in them are read
from the Bforartists keymap.

## Why

A user asked for an offset, because the list sits under the viewport text and the statistics.
Looking at the add-on showed more:

| Today | Effect |
|---|---|
| Fixed position (160 px from the left, 120 px from the top) | Collides with the viewport text, the statistics and a wide tool shelf. Ignores the interface scale. |
| Plain text, no background | Hard to read over a bright or busy scene. |
| Raw event names, every alternative key on one line | `Shift MIDDLEMOUSE | Shift TRACKPADPAN | MIDDLEMOUSE`, lines run across the view. |
| "Not Found" / "Not readable" lines | Seven dead lines today (Clear Seam, mesh extrude, five armature sketching lines), plus the transform tools. |
| Long hard-coded conditions per line | Break when Blender renames a setting (nine lines were dead until #7270). |
| Modal operator, state in the window manager | Redraws the view all the time, one view only, settings lost on restart. |
| Mode block placed with a magic factor (`8.2 * text size`) | Drifts when the first block changes. |

## Proposal

### 1. Card layout (default)

- Dark, slightly transparent card with rounded corners, colours from the theme.
- Section titles ("Navigation", then the current mode), one line per action.
- Keys as key caps, right aligned: `Ctrl` `MMB` instead of `Ctrl MIDDLEMOUSE`.
- One key per line: the first active entry of the keymap. Lines without a key are left out.

### 2. Position clear of the viewport text

- Default: right of the tool shelf (its real width), below the viewport text and statistics
  (their real height, only when they are on), below the header when region overlap is on.
- Setting **Corner**: Top Left, Top Right, Bottom Left, Bottom Right. The other corners keep clear
  of the sidebar, the navigation gizmo and the asset shelf the same way.
- Setting **Offset** X / Y on top of that, in interface-scaled pixels.
- Everything multiplies with the interface scale.

### 3. Strip layout (second option)

- One row along the bottom, above the asset shelf: key caps followed by the action.
- Shows as many entries as fit between tool shelf and sidebar, most important first.

### 4. Content

- One table per mode: `(label, keymap, operator, properties to match)`. Only the properties that
  tell two entries apart are matched, so a renamed side setting does not kill a line.
- The transform tools ("Not readable" today) are read from the tool system, or dropped.
- Dead entries (armature sketching) removed.

### 5. Where it is switched on

- An **Important Hotkeys** checkbox in the Overlays popover, with the layout, corner, offset,
  text size and colour collapsed under it. The sidebar panel goes away.
- A draw handler that is added and removed by the checkbox, no modal operator. It draws in every
  3D View and costs nothing when nothing changes.
- Settings stored in the add-on preferences, so they survive a restart.

## Open questions

- Card, strip, or both?
- Mouse pictures (the event icons Blender has) in place of `LMB` / `MMB` / `RMB` text caps?
  Possible, but needs the icon drawing from Python checked first.
- Keep the text colour setting, or follow the theme only?
- Translate the labels (they are English only today)?
