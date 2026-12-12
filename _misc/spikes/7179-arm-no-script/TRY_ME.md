# Try the arm rig with no script in the file (#7179)

In the published copy the local folders are placeholders: `<work>` is the folder this record was copied back to. The scripts read the environment variables `RIG_WORK` (that folder), `RIG_TESTFILES` (the split test files), `BFORARTISTS` and `BLENDER` (the two executables); see `README.md`.

## Start it

Open PowerShell in `<work>\7179_arm_noscript\` and run one of these. Each starts ONE window, copies the file to `session\`, uses its own settings folder, has script auto-run switched off, and never touches another Bforartists or Blender window.

```powershell
.\launch_user_window.ps1               # Bforartists with the arm rig and the generic buttons (sidebar, tab "Rig")
.\launch_user_window.ps1 -Plain        # plain Blender 5.4 daily, same file, NO buttons module
.\launch_user_window.ps1 -File zero    # variant without drivers and without the parent switch
.\launch_user_window.ps1 -DryRun       # prints what would start, starts nothing
```

The window opens in Pose Mode with the hand control active. Wait for the line `RIG READY` in `logs\user_*.out.txt` if you want to be sure the setup ran. If the sidebar is not open press N; if the tab "Rig" is not shown, click it.

## What to try (about 10 minutes)

1. In the Bforartists window open the sidebar tab **Rig**. You should see the IK/FK slider, "Snap FK to IK", "Snap IK to FK", two "Switch ... (keep pose)" buttons and a "Parent: World" menu. Every button has an icon.
2. Grab the hand control (`ik_hand.L`, the big bone at the wrist) and move it. The arm follows, the elbow aims at the pole bone (`ik_arm_pole.L`).
3. Press "Switch to FK (keep pose)". The slider goes to 0 and the arm does not move. Rotate the three `fk_*` bones: the arm follows them.
4. Press "Switch to IK (keep pose)". The arm does not move; the hand control now sits where the FK hand is.
5. Pose the spine (rotate `spine_3` and `spine_1`). Open the "Parent: World" menu and pick Chest. The hand stays in place in the world. Pick Hips. Then move the spine again and see the hand follow the chosen bone.
6. Undo with Ctrl+Z after step 5 and instead change the dropdown by hand: select `ik_hand.L`, Bone tab, Custom Properties, property `parent`. The hand jumps. That is the raw switch, the button is the fix.
7. Turn on auto-key (the record button in the timeline) and repeat step 3 or 5. Keys appear on the moved controls and on `ik` / `parent`. Check in the Dope Sheet that they sit on the armature object.
8. Close the window. Start `.\launch_user_window.ps1 -Plain`. The same file opens in plain Blender. The tab "Rig" is not there. In the Bone tab, Custom Properties of `ik_hand.L`, the slider `ik` and the dropdown `parent` still work and the arm moves the same way. There should be no error in the Info editor or the console.
9. In the plain window, check Edit > Preferences > Save & Load: "Auto Run Python Scripts" is off. Look in the Text Editor: the file has no text block.
10. In the plain window, look at the dropdown `parent`: it should show World / Chest / Hips as a dropdown, not a number. This is the one thing the tests could not look at.

## Advice from the independent review

- Click the hand control (`ik_hand.L`) before you use the Rig panel. The panel now also works with another arm bone or a spine bone active (patched), but the habit keeps you safe.
- Switch buttons are for the pure states. From a half blend (`ik` 0.5) they still jump (44.9 mm to FK, 243.5 mm to IK). Put the slider to 0 or 1 first.
- With auto-key on inside an animation, only the current frame gets keys: the frames before it drift (92.5 mm for IK/FK, 320.3 mm for the parent switch in the test). Try it once in an animation and look.
- Do not edit the `bfa_rig_*` fields in Bone > Custom Properties: an edited id breaks the snap without a message. Do not Symmetrize or Duplicate the arm bones: the ids get copied and the panel says "Bones share description ids (copied bones?)".

## What to look at

- Does the hand stay in place when you pick a parent from the menu (step 5)? Numbers from the tests: 0.001 mm.
- Does the snap look natural in FK to IK with twist? Known limit: if you turn the FK upper arm or forearm about its own axis, the IK pose cannot copy that twist (22 degrees on one bone in the tests).
- Put the FK arm really straight (all three FK bones at 0 rotation is the bent rest pose; straighten the elbow a few degrees) and press Snap IK to FK: the IK elbow cannot straighten past 6.3 degrees, so the IK pose is about 14 mm off. Known recipe limit.
- Turn the IK hand about the forearm axis with the wrist bent sideways by a lot. The forearm may flip. Known defect; a one-setting fix is in `blend\f5\twist_XZY.blend` (open it directly in Bforartists to compare).

## Known to be rough

- The sidebar panel and the launcher were never run in a window by the builder, only headless checks and `-DryRun`. If the Rig tab is not selected automatically, click it. If the view is not framed, press Home.
- The elbow aim (`ik_arm_pole.L`) does not follow the chest.
- The parent dropdown is a whole number: there is no blend between two spaces.
- A custom property changed from a script needs an update tag; the buttons do that for you, the properties panel does it by itself.
- Only the left arm and three spine bones exist.

Logs of the window: `logs\user_*.out.txt` and `.err.txt`. Working copies: `session\`. Settings: `userres_user` and `userres_user_plain`.
