# Motion View v4: independent review

Everything below was run headless (`-b --factory-startup`, OpenGL; the depth proof also on Vulkan) or read in the application's source. Nothing was opened in a window. The code under review was not changed. Patches are in `review/code_patch/`, every hunk marked `# REVIEW6:`.

## Verdict

**Not ready as built. Ready for the hands-on with the patch set.**

## Findings, most severe first

1. **MUST, patched: stale onion skins after a key is written** (Auto Key at release, a key edited in the Graph Editor).
   - The update only reports the Action, and the new "moved" rule returns false for keyed channels.
   - Walk scene, Frames mode: stale skins shown for 0.15 s, 11 cm off. v3.1 hid them.
   - After: only the frames between the changed key's neighbours wait for the scan. All other skins stay. A key selection causes no blink. The add-on's own path drags refresh the baseline at gesture end.
2. **MUST, patched: one stale update when a dependency moves** (an unkeyed IK target, a parent empty, a constraint target).
   - The first update showed skins 2–3 cm off, because a dependency's signature was only stored inside the check itself. The builder's test seeded it by hand.
   - After: dependencies are seeded when targets change and on frame change. This also removes a blink on a bone click after a frame change.
3. **MUST, patched: two full edit ghosts during a sweep.**
   - With the 0.04 s rest time, the old ghost was still in its leave grace when the new one appeared. Both were at full strength for about 0.16 s at every step.
   - After: one full ghost at every sweep speed tested (5, 20 and 60 dots per second).
4. **MUST, patched: the previous ghost was held forever.**
   - A frame that never fills showed the old frame for good, and the old frame came back the next time the same path was hovered.
   - After: the hold lasts at most 0.5 s and is dropped when the mouse leaves.
5. **MUST, patched: Spin Trails cost.**
   - The focus frame was part of the path signature, so with Fade or Around Edit every frame change rebuilt every path. The marks were recomputed at every redraw.

   | Rigify, all 222 bones selected | Before | After |
   |---|---|---|
   | Frame change + redraw | 164 ms (Axes), 184 ms (Box) | 22–25 ms |
   | Steady redraw | 29 ms | 11–13 ms |
   | Trail memory | 1.7 MB, 4.5 MB | 0.18 MB, 0.48 MB |

   - After: a separate spin signature, trails frozen during playback, marks cached, and a cap of 24 paths with trails.
6. **MUST, patched: the depth clear.**
   - Clearing the whole depth buffer to put the edit ghost on top also removed depth for everything drawn later in that redraw: depth-tested gizmos, other add-ons' view drawing, and the gizmo hit test and orbit code that read the last frame's depth.
   - After: a first pass writes far depth only under the ghost's own silhouette, then the pre-pass and colour pass run.
   - Proof: colour identical (0 pixels differ) on OpenGL and Vulkan; depth outside the ghost kept at 99.98 % (before: 0 %).
7. **Nice, patched.**
   - Around Edit used the first selected key; now the most recently selected one.
   - The spin step skipped a section's end key; the last frame is now kept.
   - "Pin This Frame" for onion skins was only in the popover; Pin and Clear Onion Skin Pins are now in the tool shelf and menus.
   - Lower-case operator labels and "Blender" wording in the experimental tools; now Title Case and "Legacy".
8. **Nice, not patched.**
   - Insert Key with the playhead on a key only reports "Cannot insert a key here".
   - Hidden property names are not Title Case.
   - The popover has 34 rows with every group open and 14 with the groups closed. Suggestion: drop the hint row and keep the groups closed by default.
   - The motion path itself stays stale for about 0.15 s after a key edit (also in v3.1).

## The six feedback points

| # | Point | Status |
|---|---|---|
| 1 | One shared layout | Met. Popover and sidebar sequences identical in 576 branches; Properties equal; no duplicates |
| 2 | No operators in Properties except Bake | Met |
| 3 | One Display group, no repeats | Met. One drop-down per row; collapse rule holds |
| 4 | Legacy Motion Paths sub-panel | Met after the patch |
| 5 | Ghost on top, faster hover | Met after the patch |
| 6 | Spin Trails | Met after the patch. Positions within 3e-7 m of direct evaluation |

## Legacy re-parenting

- Register, unregister, register twice, a half-failed re-parent, the forced fall-back, File > New and Load Factory Settings all restore every class attribute exactly. Quitting with the add-on on prints no error.
- A grandchild panel is drawn: the panel drawing code recurses without a depth limit.
- No crash path was found in the panel register and unregister code.
- Two non-restores were found and patched:
  - A sub-panel that another add-on attached to the existing motion path panels became an orphan top-level panel. Children are now re-linked. No bundled script has such a child.
  - After Reload Scripts, unregister re-registered the stale class over the reloaded one. A guard prevents it.
- One residual, cosmetic and for the session only: after the add-on is switched off mid-session, Properties editors opened afterwards list the existing panel near the bottom until restart.
- Re-parenting stays the default. The fall-back gives two panels both titled "Motion Paths", which is worse.

## Results

- Builder suite on the original copy: 1551 checks, 0 failed.
- Builder suite on the patched copy: 1551 checks, 6 failed. All six are tests written against the replaced implementation (a count of "Clear Pins" entries, the order of hold calls, a switch for the removed full depth clear). The behaviour they check is still met. The tests were updated afterwards; see `tests/out/SUMMARY.txt`.
- Reviewer probes, bad rows before → after: dependency and key cases 4 → 0 of 15; sweep 4 → 0 on each scene; spin section and rules 1 → 0 each; legacy panels 1 → 0.
- Code comparison with v3.1 (comments stripped): every behavioural change is explained by the six points.

## Notes for a native version

- The edit ghost should be its own overlay pass with its own depth. Measure gizmo hit testing over the ghost first.
- Key edits need invalidation of the exact span at the moment of the edit. Measure the cost during Graph Editor drags.
- Spin Trails need a cap or a level of detail. Measure frame-change cost with every bone selected.
- Natively the legacy sub-panel is one parent id on the existing panels.
- Dependency signatures should come from the dependency graph's relations, not from polling.

## Not tested

- Anything in a real window: gizmo highlight, the look at UI scale 2, the tool shelf column modes, panel positions in a real Properties editor.
- Undo of a move through the real undo system.
- A prop parented to a moved bone (the probe was inconclusive).
- The fade alpha of Spin Trails, and trails with Overlays or Gizmos off.

## Files

- Scripts: `review/scripts/`. Raw output: `review/out/`.
- Patch: `review/code_patch/motion_view_review6.diff`.
