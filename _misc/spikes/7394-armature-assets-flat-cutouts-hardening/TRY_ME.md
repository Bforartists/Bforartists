# Try it: hardening after the first hands-on

Each line starts one Bforartists window of its own (private settings folder) on a working copy, with the add-on and the changed interface script loaded from this folder. Nothing is installed, and no other window is touched. Close the window yourself when you are done.

## Start lines (copy one, paste, press Enter)

Real cutout characters: a jointed puppet (`real1`), a flat robot with separate fingers (`real2`), a running stick figure in side view (`real3`), a cartoon man whose trousers hold both legs (`real4`).

```
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394b_flat_hardening\launch_user_window.ps1 -Backend opengl -Subject real1
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394b_flat_hardening\launch_user_window.ps1 -Backend vulkan -Subject real1
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394b_flat_hardening\launch_user_window.ps1 -Backend opengl -Subject real2
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394b_flat_hardening\launch_user_window.ps1 -Backend vulkan -Subject real2
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394b_flat_hardening\launch_user_window.ps1 -Backend opengl -Subject real3
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394b_flat_hardening\launch_user_window.ps1 -Backend vulkan -Subject real3
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394b_flat_hardening\launch_user_window.ps1 -Backend opengl -Subject real4
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394b_flat_hardening\launch_user_window.ps1 -Backend vulkan -Subject real4
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394b_flat_hardening\launch_user_window.ps1 -Backend opengl -Subject front
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394b_flat_hardening\launch_user_window.ps1 -Backend vulkan -Subject front
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394b_flat_hardening\launch_user_window.ps1 -Backend opengl -Subject quadruped
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394b_flat_hardening\launch_user_window.ps1 -Backend vulkan -Subject quadruped
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394b_flat_hardening\launch_user_window.ps1 -Backend opengl -Subject body3d
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7394b_flat_hardening\launch_user_window.ps1 -Backend vulkan -Subject body3d
```

The other earlier subjects (`mesh`, `clothes`, `side`, `onemesh`, `onepiece`, `picture`, `parents`, `wash`, `tilted`) work the same way.

In every window: press **Shift+A > Armature > Armature Assets**. The shelf with Arm, Leg and Spine appears.

## 1. Several drops, then one Build (`real1`)

1. Drag **Arm** onto a forearm and release. The adjust mode opens.
2. Without pressing Build, drag **Arm** onto the other arm, **Leg** onto each thigh, **Spine** onto the chest. Each drop adds a limb in its own colours.
3. **Click a handle or a piece** of another limb: it becomes the active one. It has large handles and a strong line, the others are faint (and still clickable). The tool settings bar names it, by the side of the character it is on.
4. Press **X**, or **Remove**, to take the active limb out. **Ctrl+Z** brings it back.
5. **Shift+click** a piece of another limb to move it to the active one.
6. Press **Build 5**. All limbs are built at once. One **Ctrl+Z** takes all of it back.

The **Spine** takes the separate hips piece now, on the hips bone.

On this puppet, look at the shoulder and hand handles of the arms: they are often a little off. Drag them before Build.

## 2. Fingers and joint blocks (`real2`)

Drop **Arm** on a forearm: the shoulder block, elbow block and separate fingers come along. The hand tip handle may sit on the thumb side.

## 3. A thin torso (`real3`)

Drop **Arm** on an upper arm: the torso is no longer taken into the arm, and the adjust mode asks where the hand starts (there is no hand piece). Click near the end of the forearm. The legs read cleanly. **Spine** on the torso also takes one upper arm: click it out.

A limb drawn as **one piece** now always asks for its elbow or knee (try `-Subject onepiece`): the handle stays where the add-on read it. Click where it bends.

## 4. The mode dropdown

In Armature Edit Mode there is a small button right of the mode dropdown. It enters Asset Edit Mode; while you are in it the button is lit and reads **Asset Edit**.

- Picking **Object Mode**, **Edit Mode** or **Pose Mode** in the dropdown (or the mode pie, or the keys **1**, **2**, **Shift+2**) leaves Asset Edit Mode and goes to that mode. Your draft is kept.
- Making another object active (click a character piece in the outliner) also leaves it, with one line in the status bar saying why.
- Tab in Bforartists shows and hides the overlays; it is not a mode key, so it stays as it is.

## 5. Hiding a control

Build an arm, go to Pose Mode, select the IK hand control, press **H**. It stays hidden while you move other things and switch IK. **Alt+H** brings it back.

## 6. Both legs in one piece (`real4`)

Drag **Leg** onto the trousers. The status bar says that both legs are one piece and what to do (cut them apart into two pieces). Nothing is built.

## 7. A head drawn apart (`quadruped`)

Before Shift+A, click the head and press **G** to move it away from the body. Then drop **Spine** on the body: the bar says a head is drawn apart. Click the head to add it.

Please say:
- Should Build stay one button for all limbs, or also allow building only the active one?
- Is it right that a bend drawn inside one piece is always asked, even when the guess looks good?
- A dropped limb cannot take a piece another limb holds (Shift+click moves it). Is that right?
