# What a script cannot do well for the Armature Asset tool (numbering continues from the previous round, entry 38)

Entries 1 to 38 of the earlier rounds still apply.

## 39. One undo step for a tool that changes bones and object data from Edit Mode

- Artist sees: Build, then one Ctrl+Z.
- What the prototype does: leaves Edit Mode, takes a whole-file undo step, comes back, builds, takes another; after undo or redo a timer enters Edit Mode again.
- What it costs: mode switches around every Build and Remove; without them Edit Mode's undo left bone collections and weights behind and the program crashed.
- Why native: Edit Mode's undo step holds the edit bones only, and an operator cannot say that its step must hold the whole file.
- Size (estimate): small to medium.

## 40. A hint and button strip in the viewport

- Artist sees: the step, what a click and a drag do, and Build / Cancel, at the top of the view.
- What the prototype does: draws boxes, text and buttons itself, wraps them itself, and tests clicks against its own rectangles; it guesses where the navigation gizmo and headers are.
- Why native: there is no widget region a tool can put at the top of the viewport, and no query for the free area there.
- Size (estimate): medium.

## 41. Dimming one armature's bones while a tool is active

- Artist sees: all bones, faint, under the handles.
- What the prototype does: switches the bone overlay off in every 3D View, draws the bones itself, and puts the switch back (also around file saves).
- Why native: no per-armature or per-tool opacity of bones.
- Size (estimate): small.

## 42. Double click in a tool's gesture

- Artist sees: single click works on the active asset, double click switches.
- What the prototype does: a double-click key entry, plus its own comparison of click times, because simulated or consumed events do not always arrive as double clicks and events carry no time.
- Why native: a modal gesture cannot ask an event for its time or its click count.
- Size (estimate): small.

# What a script cannot do well for the Armature Asset tool (numbering continues from the tool round, entry 42)

Entries 1 to 42 of the earlier rounds still apply. Entry 41 (dimming bones) changed: the bone overlay switch is no longer touched, the tool lays a light veil over the bones it draws on.

## 43. Work a tool has not applied yet is not part of the file

- Artist sees: assets waiting for Build, with dragged handles. Quitting asks to save; saving and opening keeps them; Ctrl+Z of a Build brings them back.
- What the prototype does: writes the waiting state as tagged text on the armature object, pushes an undo step so the file is marked changed, and rebuilds the session after load, undo and redo.
- What it costs: a second copy of the state to keep in step, and timers that notice the changes.
- Why native: tool state has no data of its own that takes part in save, undo and the "file changed" mark.
- Size (estimate): medium.

## 44. A tool cannot replace a stock tool-header control
*Later in this round the tool dropped its own toggle and uses the stock button, so this entry no longer blocks the tool; it stays as a note for other tools.*


- Artist sees: one X-Axis Mirror button while the tool is on.
- What the prototype does: a marked hook in the interface script; tools listed there are not given the stock armature mirror button.
- Why native: an add-on can add to the tool header, but not take a stock button away.
- Size (estimate): small.

## 45. A picture of the view including an add-on's own drawing

- Artist sees: the asset picture framed on the asset, with its capsules.
- What the prototype does: renders the view off screen and paints the capsules and joints into the pixels itself.
- Why native: the off-screen view draw does not run the add-on's draw callbacks.
- Size (estimate): small.

## 46. Tool keys in the status bar

- Artist sees: the tool's own gestures at the bottom of the window.
- What the prototype does: replaces the whole status bar text while the tool is on.
- Why native: a tool cannot add rows for a gesture that is not a key map entry, or change them with what is under the cursor.
- Size (estimate): small.

