# 🔎 Second check: the Armature Asset tool in Edit Mode (#7405)

## 1. ✅ Verdict
**Ready for hands-on with the second check patch. Without it: ready with warnings.** The design holds: one tool, one way in and out, the first drag after a second or third drop moves a handle, a single click never switches asset, and one Ctrl+Z takes a Build back without a crash. As delivered, a drawing fault shows in the first minute: after the first name is drawn, the "soft" capsules turn solid white and the strip solid black, over the model and the arm just dropped. A second fault can leave the armature's bones hidden for good after a workspace change or a view split. Both are patched. One point of the acceptance test is still open: quitting, or opening another file, can lose waiting assets without a question.

## 2. 📊 Holds
"Live" is a real window with simulated mouse and keys.

| Claim | Theirs | Here, as delivered | Here, patched |
|---|---|---|---|
| Live, 3D body | 26 / 26, both backends | 26 / 26, both | 26 / 26, both |
| Live, flat character | 18 / 18, both | 18 / 18, both | 18 / 18, both |
| Live, hand-made armature, re-adjust, guided steps, files | 25 / 25, both | 25 / 25, both | 25 / 25, both |
| Header pixels (scale 1.0 OpenGL, 1.25 Vulkan) | unchanged with the add-on off; one button in Armature Edit Mode | 14 / 14 on each | not needed, script not patched |
| Headless data path | 34 / 34 | 34 / 34 | 34 / 34 |
| Older add-on against this one | 21 rigs, 1068 matrices, 0 differ | 0 differ, largest difference 0 | 0 differ, largest difference 0 |
| Plain Blender opens the rigs | 21 files, 0.00000 mm | 21 files, 0.0 mm | not repeated: same matrices |
| Older rigs adjust | 2 / 2 | not run | 2 / 2 |
| Start lines | - | 11 / 11 self-checks end by themselves, no error in the logs | - |

Things the findings list as not checked, now checked (19 / 19 on both backends):
- Shift moves at 0.1 of the mouse. Ctrl snaps right to vertex, edge, edge middle, face, face middle, volume, grid and increment.
- The move gizmo's X and Z arrows move on their own axis only. G then X works. Esc and right click cancel a drag.
- Two clicks 0.50 s apart do not switch asset; 0.15 s apart they do (system time 0.35 s).
- Move Selected takes the right handle when two overlap.

Also holds:
- Undo and redo pressed fast do not crash. An unrelated object edited before is unchanged. The two whole-file steps take 0.004 s in a small scene and 0.015 to 0.017 s with 4 million vertices.
- Multi-object Edit Mode stays after Build and after Ctrl+Z.
- Mirror is exact (0.0) on a body at the origin, off it, rotated 40 degrees and scaled 2.5.
- Changing mode or tool keeps waiting work.
- No Traceback in any live log, except for the video scene capture as delivered (defect 7).

## 3. ✏️ Changes: claims to correct
1. *"It turns more see-through over handles"* and *"Bones to be are soft capsules ... All other bones stay visible, dimmed"*: **not true as delivered.** Drawing text leaves blending off, so everything drawn after the first name is solid. The strip hid the arm and its capsules, and capsules hid the dimmed bones. See `screens/01_before_legs.png` and `screens/01_after_legs.png`. True with the patch.
2. *"What is not built yet waits and comes back with the tool"*: true for a tool or mode change. **Not** for quitting or opening another file: after a save and one drop the file still counts as unchanged, so nothing asks.
3. *"One Ctrl+Z takes the Build back"*: true, but the next Ctrl+Z visibly does nothing (bones 46, 45, 2, 2, 1 over four presses; the first takes back a later edit).
4. *"Remove takes both"*: the limbs go, but a `DEF-hold` bone, its vertex group, the armature modifier, the parenting and three empty collections stay.
5. *Two arms can still be named `.L` and `.L.001`* "away from the world's middle": the cause is a mesh away from **its own** origin (4 of 4 wrong). Moving the object alone is fine. Patched: 8 of 8 right.
6. The add-on's `README.md` still describes the removed adjust mode, its button, build on release and the mode pie.

## 4. 🐞 Defects
| # | Defect | First minute? | State |
|---|---|---|---|
| 1 | Capsules and strip solid after the first name is drawn | **Yes**, at the first drop | Patched |
| 2 | Strip about 93 px high lies over dropped arms in the default front view | **Yes** | Patched: one row, about 32 px, when handles would be under it |
| 3 | Bones stay hidden after a view split, or after going to another workspace and back | No, but no hint how to get them back | Patched |
| 4 | Quitting or opening a file loses waiting assets without a question | No | **Open** |
| 5 | Armature renamed while assets wait: told to wait for Build on the old name, no buttons | No | Patched |
| 6 | Armature deleted while assets wait: the tool is stuck | No | Patched, with a message |
| 7 | Capture Picture fails in a scene that renders video | No | Patched |
| 8 | Two left limbs on a mesh away from its own origin | Possible on imported models | Patched |
| 9 | With two armatures in Edit Mode only one shows bones | No | Patched |
| 10 | Remove leaves the hold bone and what belongs to it | No | **Open** |
| 11 | On a body scaled 0.1 Mirror to Other Side refuses: "Arm.L is on the middle: nothing to mirror" | Only on tiny models | **Open**, size limits of the existing reading |

Defect 4 matters most of the open ones, because the acceptance test says never to lose work silently. A drop or handle edit has to mark the file as changed, for example through an undo step.

## 5. 📖 Code reading
- Interface script: three marked hunks, safe when the add-on is off or its hook raises. Nothing of the removed mode is left there.
- LF endings, no absolute paths, reasons in the comments. The licence line is missing only in `tests/make_icon.py` and `tests/t_undo.py`.
- `OFFER` in `adjust.py` is not used any more.
- Text drawing leaves blending off. Any drawing after a text call must switch it on again; worth a line in the native notes.

## 6. 🩹 Patch
`code_patch/7405_review.diff`: 15 hunks in 6 files, each change marked `BFA #7405 (second check)`. It applies cleanly to the delivered add-on and gives exactly `code_patched/bfa_rigging`. The interface script is copied unchanged.

| Check | Before | After |
|---|---|---|
| Bones, workspaces, rename, delete (live, both backends) | 6 of 11 | 11 of 11 |
| Side names of arms dropped one by one | 4 of 8 | 8 of 8 |
| Capture in a video scene | fails | works |
| Undo and Remove stress (both backends) | 7 of 8 | 7 of 8 (defect 10) |
| Modes, files, register twice | 4 of 5 (defect 4); 2 mode-change checks had a wrong key in the test and do not count | 6 of 7 (defect 4), with that test corrected |

The strip is also a little darker (0.86, and 0.70 over handles), because the statistics text showed through once blending worked. One message now reads "1 asset waits for Build on X: edit that armature to go on".

Method note: during the patched Vulkan runs two test windows were open together for some minutes and shared log files. The six runs concerned were repeated one at a time under new names. The Vulkan numbers above for those runs are the repeats; they came out the same.

## 7. ❓ Not checked
- A real mouse or tablet, and a true system double click (two timed presses were simulated).
- The tool shelf at medium and wide width: the simulated drag did not change its width.
- The tooltip of the joined button, Load Image, F, and Backspace in the guided steps.
- Painted characters beyond the start line opening. No asset was dropped on one.
- Several windows, auto-save and crash recovery while bones are hidden, memory used by the undo steps.
- The six humanoid characters and the redraw times were not measured again.


## 🪨 What still feels clunky
Most annoying first.
1. Esc drops all waiting assets with one key. Ctrl+Z brings them back, but only the status bar says so.
2. Quitting loses waiting assets without a question.
3. After Ctrl+Z of a Build the dragged handles are gone, and the next Ctrl+Z seems to do nothing.
4. The strip sits below the navigation buttons, over a model framed high. In a narrow view it is still a tall block over the statistics and the navigation gizmo.
5. The guided steps look like another tool: thin lines, loose labels that overlap ("Elbow", "Wrist", "Hand tip"), one cut off under the sidebar. The name field is only in the bar and sidebar.
6. Four mirror marks in one bar: the Mirror operator, X Mirror, and the two stock ones.
7. The list of assets is in the sidebar tab Rig, which does not open by itself. In that tab about eleven operator buttons come before the properties.
8. The status bar still shows the stock hints ("Extrude to Cursor") while the tool is on.
9. In Overlays, Bones shows as off, and switches back when an artist turns it on. Other armatures' bones vanish while the tool is on.
10. With waiting assets on another armature, the strip has no button to go there or to cancel.
11. Tweak and Move Selected are in the bar only when the view is about 1100 px wide or more.
12. Asset names can lie under another asset's handle. A captured picture shows the whole body small, without the bones.
