# Weights Test: a hands-on package for the new skin weights (#7356)

> Not independently reviewed. No person's hands-on notes are in yet: see [the go/stop record](../RESULT.md). File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../README.md)).

## 🌍 What and why
The research on smarter automatic weights so far is numbers and pictures. This package puts the methods in one sidebar tab of Bforartists 5.3.0 (Blender 5.4.0 Alpha core), so an animator can weigh a character, bend it and compare by eye. It is a test tool, not the feature: it saves nothing, installs nothing and uses a private settings folder. It works headless and was driven in a real window by script. **No person has used it with mouse and keyboard yet.**

## 🎨 For the artist
**Why.** To judge bent joints, closed hands, clothes and the drag of a joint ring.

**What.** One tab, *Weights Test*, in Object, Pose, Weight Paint and Edit Mode:
- **Weigh** with a chosen method. Ctrl+Z brings the old weights back.
- **Compare**: one copy per ticked method side by side, all following your armature.
- **Test poses** on the test skeletons.
- **See the weights**: differences from today's method, or points to repaint.
- **Joint ring, cut, protect, clothes** for the method that has them.
- **Twelve test characters**, or your own file.

**How.** See `TRY_ME.md`.

### ✅ What works
| | Headless | Window |
|---|---|---|
| Weigh with all six methods | biped and hand | Today and Volume: Controls |
| Undo of Weigh | every method: groups, modifiers, radii as before | real Ctrl+Z and redo key |
| Compare and Remove Copies | four characters, no data left behind | yes, with undo and redo of the removal |
| Test poses | match the bench's own maths | Elbow 90 |
| Differences, points to repaint | yes | yes |
| Ring scale and re-solve | yes | yes |
| Cut and protect marks | yes | not pressed |
| Clothes copy | yes | not pressed |
| Warning before a long run | not applicable | seen, closed with Esc |
| Busy text in the status bar | not applicable | seen |
| Opening your own file | not applicable | opens, tab chosen, armature and mesh found, file unchanged |

### ⚠ What is rough
- A long run freezes the window. It cannot be cancelled. In Compare, Esc only stops between two methods (**Esc was not tried during a Compare**).
- The sidebar at its default width wraps text into many lines and the tab is long: scrolling is needed. The Weigh, Compare, Test Poses and Joint Ring boxes start open.
- Joint ring display: the balls cover much of the mesh. Use Show Rings to switch back.
- A full weigh takes longer than the recorded time may suggest, or much shorter: the time shown is from another character of a similar kind until you have run yours once.
- The method list's "Volume: Controls" has no walls. The merged candidate is in the list as three more entries, running the code with the review fixes (see below).
- Show Rings on the test skeletons: bone tips keep the default radius and draw as large balls that are not rings and can hide them.
- Compare labels are viewport names: they disappear with overlays off.

### 🚫 What was not seen
- Nobody clicked the panel buttons with a mouse: the window test called the operators from a script. Only Ctrl+Z, redo, Esc and the scroll wheel were simulated input.
- Show Rings by hand: dragging a joint ball with Scale Radius was not tried.
- Cut and protect from a real Edit Mode selection, the clothes box, Weight Paint strokes.
- Other UI scales, other window sizes, a maximised window.
- Memory on large characters. A control rig in the window. A character with several meshes of your own.

## 🔁 Update: the reviewed merged method, and a second ring rule

**What and why.** The merged entries now run the reviewed code, which fixes a silent fault. A third entry lets the maintainer feel a proposed ring rule. That rule is **not decided**.

**For the artist.**

| Entry | What counts as a ring |
|---|---|
| Volume Weights (merged) | the bone envelope radius (`radii` = auto), the standing decision |
| ... rings measured | nothing: measured again on every run |
| ... rings marked | only a ring set with Scale Selected Rings, stored as `volume_ring` |

A failed or unsolved run now shows a red Error box instead of looking like success.

**Technical.** In the marked entry: Scale Selected Rings multiplies `volume_ring` (a factor back at 1 removes it) and redraws the radii with the method's own code; Show Rings writes measured size times factor to the radii, as a weigh does, for display only; Measure Rings Again removes the property; Re-solve reads the property. A ball scaled by hand is ignored. Connected siblings with unequal sizes draw one shared ball size.

| Headless part | Result |
|---|---|
| marked, errors, finding1, finding1_marked | pass |
| clothes_marked, compare_marked | pass |
| register, controls_merged, controls_hand_merged, clothes_merged, clothes_merged_measured, merged_measured, compare_merged | pass |
| weigh_biped, controls, compare_biped | pass |
| finding1_delivered (old code, female body, neck and shoulder ring 2x) | fault reproduced: 0 points moved, reported as done. Fixed code: 21 and 95 points |

One scripted window run: light biped, elbow ring 2x, 20 points changed (largest 0.15). The bend spreads over the neighbouring edge loop and the outer elbow corner moves; the change is modest on this coarse mesh. The Error box was seen in a window with a faked solver failure.

**Not checked:** no mouse clicks by a person, no hand drag of a ball in a window, the other headless parts, a ring on a head with face bones, rigs with their own radii in this package.

## 🔧 Technical details
| Part | What it does |
|---|---|
| `weights_test/` | the package: register and unregister tested twice |
| `methods.json` | one method per line: name, path, options, controls, times |
| `test_cases.json` | the test characters |
| `launch.py`, `try.ps1` | start a window with private settings |
| `tests/` | headless tests (`run.sh`), window driver, own-file test |

Choices worth knowing:
- Research method folders hold helper modules with the same names. Each method gets its own set, swapped in only while it runs.
- Weigh unparents the meshes for the run (the method contract wants that), uses rest position, and puts parent, pose position, selection and mode back. It keeps one Armature modifier per mesh.
- Compare weighs each copy at the origin with a throwaway armature, so the artist's bone radii are not written. Copies are moved aside by a Displace modifier.
- Test characters are appended from the rig files and built by the bench's case code. The rig files are not opened and their scripts do not run. Bone radii start at 0.1, envelope distance 0.
- Test characters start with today's weights, so posing works at once. Today's method weights nothing on the 2 cm biped and on the biped 100 m away.
- Re-solve keeps the solver of the last run and solves only changed joints. Any change of mesh, bones, marks or settings gives a full solve.
- Rings use the reviewed rule: Blender default radii are measured, set radii are kept and counted.
- The bundled asset library add-on would copy about 540 MB into a fresh settings folder. The launcher cancels that copy.

### Tests
The last full run stopped at a time limit inside the controls part, with no failure up to there (309 checks). The three parts after that point (controls, controls on the hand, clothes) were run again on the same code: 64 checks, no failure.

### Faults found and fixed during the window runs
Method names cut off; asset copy filling the disk; a time from one character quoted for another with the same mesh name, which hid the long-run warning; a test character with no weights, so posing did nothing; unreadable compare labels; a pale envelope shell hiding the rings.
