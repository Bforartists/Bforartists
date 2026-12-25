# 🖐️ Try the Armature Asset tool (joined round)

Each line opens **one** Bforartists window on a copy of the file. Start them one at a time and close the window yourself. The first window of a backend takes longer (shaders).

## ⭐ The things that changed, in one pass (subject `body`)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject body
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject body
```

1. Add > Armature > Armature Assets. Drag the arm onto an arm, then the leg onto a leg. **Expect:** two waiting assets with handles; the sidebar (tab Rig) opens once, asset list first.
2. Press Enter. **Expect:** the body follows the bones (bound by default), also if you moved handles first.
3. Ctrl+Z. **Expect:** both assets wait again, with the handles where you left them.
4. Press Esc. **Expect:** nothing is lost. Cancel All is a button; with two waiting it asks first.
5. Close the window with assets waiting. **Expect:** it asks to save. Save, open again, pick the tool: they are still there.
6. Build, then X on each asset. **Expect:** no leftover bones, vertex groups, modifiers, parents or empty collections.
7. Drop an asset in empty space beside the body. **Expect:** "No limb found here: place the joints. Build makes bones only" and a Bind box.
8. Split the 3D View to half width. **Expect:** Move Selected is still in the tool settings popover.

## 🧍 The other hand-made subjects

### `flat`: a flat character

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject flat
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject flat
```

Drop spine, arm, leg. Drag a handle of the third drop at once. Single click on another piece: nothing. Double-click: it switches. Enter, one Ctrl+Z.

### `skinned`: the body already skinned to a one-bone armature

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject skinned
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject skinned
```

Drop an arm. It lands on the skinned body and hangs from `root`.

### `rig`: adjust a built rig again

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject rig
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject rig
```

Drag a knee. Capsules follow. Pick another tool and come back: the change waits. Enter applies. X removes the active asset.

### `own`: make an asset of your own (guided steps)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject own
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject own
```

Select the three bones, Make Asset in the strip, pick Arm, Next to the end, Capture Picture, Save Asset. **Expect:** the same capsules and handles as everywhere else, and a picture framed on the asset.

### `real`: a painted cutout character

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject real
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject real
```

Add > Armature > Armature Assets, then as in `flat`. Painted characters had no live tests in this round.

## 🧪 Twelve test characters

They open with the tool active and the shelf showing. The expectations below are from the joined code's test run without a window (drops from the front). Every drop now waits for Enter, so a wrong joint can be dragged first.

### ✅ Should work

**c078**: adult, realistic: arms, legs and spine land right

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject c078
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject c078
```

**c098**: child-sized: arms, legs and spine land right

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject c098
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject c098
```

**c127**: Multires body: arms and spine right; legs land a little off, drag them. Build binds it; no freeze (a drop takes about 2 to 3 s, Build about 3 s)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject c127
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject c127
```

**c038**: blocky, one mesh: right; check the legs before Enter

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject c038
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject c038
```

**c010**: blocky, one mesh: arms and legs right; spine refused

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject c010
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject c010
```

### 🟡 Partly

**c063**: dressed, 6 meshes: arms and spine right, legs need placing

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject c063
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject c063
```

**c079**: separate clothes: arms right, legs off, spine refused

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject c079
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject c079
```

**c100**: stylised, 15 pieces: arms right, legs wrong (one on another limb), spine refused. Loose pieces along a limb get weights on the nearest bone

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject c100
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject c100
```

**c139**: quadruped: front legs about right (drag the joints), hind legs off, spine refused

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject c139
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject c139
```

### ❌ Still fails

**c116**: 19 pieces: every asset is refused from the front; the message says to turn the view

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject c116
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject c116
```

**c057**: creature: arms off, legs land on the wrong limb, spine refused

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject c057
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject c057
```

**c142**: quadruped in 7 pieces: limbs land on the wrong leg, spine refused

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend opengl -Subject c142
powershell -NoProfile -ExecutionPolicy Bypass -File <work>\7405b_join\launch_user_window.ps1 -Backend vulkan -Subject c142
```

Any other character: put `c001` to `c159` after `-Subject`. Quadrupeds face the camera: also try them from the side (numpad 3), which was not tested.
