# Motion View prototype: try it

Ghosts (onion skin) and live, editable motion paths for the 3D View. A research prototype: it may be rough. It never touches your original files.

## Start (PowerShell, in this folder)

```
$env:BFORARTISTS = "<bforartists>"                           # the Bforartists build folder (or pass -Bforartists <folder> to each call)
.\launch_motion_view.ps1 -Scene walk       # biped: walk cycle, bouncing ball, moving camera (48 frames)
.\launch_motion_view.ps1 -Scene tentacle   # 12 connected bones
.\launch_motion_view.ps1 -Scene rigify     # Rigify biped, arms and feet swing
.\launch_motion_view.ps1 -Blend <path to your file>.blend    # your own file (a copy is opened)
```
A separate Bforartists window opens with its own settings. Close it yourself when done. The sidebar tab is **Motion**; the **Motion Path** tool is in the toolbar (Pose Mode). Pins and ghosts are set up for you: ghosts on keys, paths on both hands' tips and the hips, coloured by speed.

## Ghosts in 5 lines
1. Blue = before the current frame, orange = after. They fade with distance in time.
2. Scrub or play: they follow. Play pauses the background work; it catches up when you stop.
3. Ghosts panel: **On keys only** / **Every N frames** / **Selected frames** (press *Pin this frame*), how many before and after, Solid / Wire / Bone lines (cheapest).
4. **Selected part only**: only the mesh weighted to the selected bones (try the arm).
5. Switch Motion View off (top button): nothing runs and nothing is drawn.

## Paths in 5 lines
1. Dots = frames, big squares = keys, white = now. Little ticks across the path: their spacing is your timing.
2. Colour by **Speed** (slow blue, fast red) or **Evenness** (smooth green, pops red).
3. A bone shows its **head**, its **tip** (so a pure rotation shows too) or both. Select bones in Pose Mode or *Pin selected bones*.
4. Objects you select and the scene camera get paths too. Range and step come from Blender's own Motion Paths settings (untick *Use Blender's range* for our own).
5. There is no *Update Paths* button: edit a key anywhere and the path follows by itself.

## Drag a path point (the idea we test)
Pick the **Motion Path** tool, then:
- **Drag a key square**: the pose at that key follows the mouse (on the plane facing you). A free bone (root, IK control, object) moves; a bone tip is aimed by rotating the bone; tick *2-bone aim* (or hold Alt) to move the two bones above a hand or foot.
- **Drag a plain frame dot**: inserts a breakdown key there.
- **Shift-drag a key**: slides the key in time along the path.
- **Esc** cancels exactly. One Ctrl+Z undoes a whole drag.
- Keys are written **even when Auto Key is off**, because you are editing a key on purpose.
- The head of a connected bone cannot move by itself (it follows its parent): drag its tip, or its parent's.

## Blender's own motion paths
- **Take over**: while Motion View is on, Blender's own drawing of motion paths is hidden and ours is shown. Nothing is deleted; it comes back when you switch off or save.
- **Bake to Blender motion paths**: writes what you see into Blender's own motion paths (same range, heads or tails). Then the file shows normal motion paths in plain Blender without this add-on.
- Switching the add-on off leaves nothing of ours in the file (only the baked paths, if you baked).

## Known rough edges
- Never run in a window by its builder: the modal drag, the sidebar look, the tool icon and *Take over* are untested on screen. If something is off, say what you saw.
- Paths of a pendulum swing out and back over themselves; clicking picks the point closest in time to the playhead.
- Changes the add-on cannot see (drivers, modifier settings, custom properties): press *Refresh now*.
- A hidden scene named `_MV_hidden` may show for a moment in the scene list while the cache fills.
- Changing only the interpolation type of a key is not noticed until a refresh.
- Object paths with a parent use the parent's pose at the playhead when dragged (approximation).
- Meshes with CPU subdivision show the subdivided shape (heavier); with GPU subdivision the ghost shows the base mesh.
- Dragging a bone that has no keys creates hold keys on the channels it needs.

## Tell us after trying
1. Do ghosts on keys help you judge poses? How many before/after do you want? Is solid, wire or bone-lines right?
2. Is the speed colour useful, or do you read timing from the dot spacing alone? Evenness: does it find your pops?
3. Is dragging a key square what you expected? Aim vs 2-bone aim: which would you want as the default?
4. Is a breakdown by dragging a plain dot useful, or do you do it by accident? Is Shift-drag retime discoverable?
5. Did anything flicker, lag, or change your pose without you asking? Did paths ever look stale?
6. Take over / Bake: is it clear what happens to Blender's own paths?
7. What is missing before you would use it on a real shot (proportional drag, shape/timing lock, more bones at once)?
