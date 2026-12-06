# Add-ons for weights, retargeting and paths: what we tried and what we take (#7180)

Reviewed findings, 6 December 2026. `FIRST_REPORT.md` is the first pass; the review reran its key
measurements with its own probes and overturned several conclusions. Where the two disagree, this
file is right.

## Outcome

| Area | Outcome | Why |
|---|---|---|
| Weights | Build our own | Native automatic weights fail in a way we can fix in C++. No free tool is worth integrating. |
| Retargeting | Build our own, on the rig description (#7167, #7171) | The best free tool refuses rigs it has no fixed map for, which is the problem the rig description solves. |
| Path editing | Build our own, native, on the kept-alive evaluation of #7176 | The best free tool disturbs the session and draws false paths on driven bones. |

We integrate none of the tools and approach none of the authors. This follows the project rule to
keep outside dependencies small. The tools serve as references for behaviour and method.

## How it was tested

- Bforartists 5.4.0 Alpha development build and the Blender daily `fbe82a461016`, both without a
  window, with private user folders.
- Only free downloads. Paid tools were not obtained.
- Every licence was read in the package source, not on the store page.
- Every result file was reopened with the add-on absent, and the result compared number by number.
- Timings were taken while other builds ran and vary 2 to 6 times. Read them as rough orders.

Test characters: a Rigify human generated in the script (706 bones), Body Mechanics "Jack"
(346 bones, CC0), a Mixamo character (Ch29) with the Mixamo walk clip, and the mesh2motion
mannequin with its walk and run clips (CC0).

## 1. Weights

### What was tried

| Method | Licence | Tried |
|---|---|---|
| Native automatic weights (bone heat) | part of Blender | yes |
| Native envelope weights | part of Blender | yes |
| Surface Heat Diffuse Skinning | MIT in `LICENSE`; file headers say "All rights reserved" | solver built and run |
| SkinKit | paid (19 USD), page says GPL | no |

No automatic weights extension exists on extensions.blender.org (1,731 entries searched).

### What we found

**Native automatic weights fail completely on the stock Mixamo character.** Parent > With Automatic
Weights weights 0 of 18,705 vertices and shows only a warning. The Blender daily does the same.

The cause is found. It depends on the character's size, not on the import:

- Bone heat solves all bones as one system, and the first bone that fails ends the loop
  (`meshlaplacian.cc`, the `break` after the failed solve). So one bad piece zeroes the whole mesh.
- 740 very small triangles (eyelashes, eyes, inner mouth) fall under a fixed area tolerance and
  contribute nothing.
- Six small shells (eyeballs, a mouth piece, a piece at the side of the head) see no bone, because
  the head skin blocks the line to their nearest bone.

| Change | Result |
|---|---|
| Whole character 10 or 100 times larger | works, 17,617 of 18,705 vertices weighted |
| Whole character 10 times smaller | still fails |
| Delete the six shells that see no bone | works |
| Delete only the 82-vertex shell | works |
| Keep only the largest shell | works |
| Apply transforms, dissolve degenerate faces | still fails |

**Quality, on the one reference that is not itself a bone heat result** (Mixamo's own weights, the
character scaled 10 times so native runs). Pose error is mean / 95th percentile in % of height.

| Method | Unweighted | Dominant bone differs | Pose error |
|---|---|---|---|
| Native bone heat | 5.8 % | 30.9 % | 0.66 / 8.4 |
| Native, then fill from the nearest weighted vertex | 0 % | 26.4 % | 0.14 / 0.70 |
| Surface heat diffuse | 0 % | 9.4 % | 0.06 / 0.37 |

On the mannequin and on Jack, native matches the stored weights within 2 %. Those stored weights
look like bone heat results, so that comparison proves nothing.

### What we take

Build in C++, in this order:

1. Bring mesh and bones to a unit size before the solve.
2. Solve each connected shell on its own, so one bad shell cannot zero the mesh.
3. Fill vertices that got no heat from the nearest weighted surface.
4. As a second method, a surface or voxel diffusion, written from the published idea. The MIT code
   could be taken with credit, but its headers contradict its licence file, so the method is the
   safer thing to take.

Steps 1 to 3 are also worth offering to Blender, since the failure is theirs too.

## 2. Retargeting

### What was tried

| Tool | Licence in source | Size | Tried |
|---|---|---|---|
| Bulletproof Retarget 1.3.5 | GPL-3.0-or-later in the manifest only; no licence file | 6,300 lines, one author, five weeks old | yes |
| Retarget 6.0.1 | GPL-3.0-or-later, manifest and `LICENSE` | 42,000 lines | yes |
| BoneCraft retargeter (#7088) | GPL v2 `LICENSE` | 1,500 lines of an 83,500-line package | yes |
| RetargetKit | paid (9.99 USD), page says GPL | | no |

### What we found

Mixamo walk onto the Rigify human, measured on limb directions, palm and foot direction, and hand
position in arm lengths:

| Tool | Limb directions | Palm / foot direction | Hand off, % of arm | Feet slide, % of leg per frame (source 0.41) |
|---|---|---|---|---|
| Bulletproof | 0.0° | 2.1° / 3.4° | 1.0 | 0.43 |
| Retarget, default | arms 28° to 35° off | palm 32° | 59 | similar to source |
| Retarget, "tuned" | upper arms 83° off | feet 148° off | | |
| BoneCraft | 4 of 52 bones mapped | | | |

- **Bulletproof** gives the best result with no setup. It writes plain keys on FK, IK and tweak
  controls. It also flips the rig's four IK/FK switches to FK without keying them, so the rig is
  left in another state than before. It refuses Jack ("lacks spine_fk"): it works from fixed maps
  of known rigs.
- **Retarget** accepts more rigs but needs tuning for a usable result, writes five times the keys,
  keys 61 internal bones on Rigify, and copies 19 preset files into the user folder each time it is
  enabled. Its feet on Jack do not slide; the first report's figure came from a unit mistake (Jack
  is 19.4 m tall in file units).
- **BoneCraft's retargeter** maps only BoneCraft's own rig.
- **All results** are plain keyframes. With the add-on absent every deform bone matched over 6,720
  samples, in Blender and in Bforartists.

### What we take

Build retargeting on the rig description, so that any described rig is a valid source or target.
The behaviour to copy from Bulletproof:

- match world directions and twist on the FK controls,
- switch the limbs to FK, but say so and restore or key the switch,
- solve the spine in stages per frame, then run a check pass.

The preset bone lists in Retarget are useful as data for the rig description guesser.

## 3. Path editing

### What was tried

| Tool | Licence in source | Size | Tried |
|---|---|---|---|
| Editable Motion Paths 2.0.8 | GPL-3.0-or-later in the manifest; no licence file in the package, no file headers | 34,700 lines, one author, six weeks old | scripting API only |
| Ghost Tool, reduced (#7087) | GPL v2 `LICENSE` | 22,500 lines | API only |
| AnimEasy's Editable Motion Paths | not stated, paid | | no |

Drawing, picking, dragging and the sculpt brushes of both tools need a window and were not run.

### What we found

**Editable Motion Paths**

- Moving a key through its API lands exactly (under 0.001 mm) on free controls: FK controls, IK
  targets, a bone under a rotating parent, a Child Of bone.
- On bones that something else drives, the edit misses and the tool draws a false path until its
  next rebake:

| Bone | Result of a requested move |
|---|---|
| Rigify deform and mechanism bones | the bone does not move |
| Bones that own an IK constraint | 153 to 211 mm off |
| Bone with Limit Location | 121 to 264 mm off |
| Bone with Copy Location on one axis | 200 mm off |

- It evaluates other frames in a hidden scene. The playhead stays, an unkeyed pose survives and
  nothing is left in the file. But each bake disturbs the session, as #7176 found for this method:
  frame change handlers fire, update handlers fire about once per baked frame, and the user's own
  scene rebuilds its relations afterwards (14 to 55 ms). Every edit causes one more rebake.
- Meshes are never in its bake scene. On heavy characters its bake costs the same order of time as
  the native Calculate Paths.

**Ghost Tool:** its reshape solve reaches 0 to 6 % of a requested move in locked mode and misses by
24 to 37 % in smooth mode.

### What we take

Build native paths on the private evaluation that #7176 keeps alive. Ideas to take from Editable
Motion Paths, written anew:

- the model: world position = the bone's parent space at that frame, times its own channels,
- bake the frames near the current one first,
- after an edit, rebake only the frames that edit changed,
- a tooltip that says why a path is locked,
- its scripting API as the shape of the operator set.

One rule it lacks: before a path can be edited, check that the bone's own channels drive its
result. If a constraint or IK decides the position, the path is shown but locked, with the reason.

## Found on the way

- **FBX import changes the scene frame rate** to the file's rate every time, with no option
  (`import_fbx.py`). glTF import leaves the rate but places keys by the current rate, so the same
  clip is 39 frames at 24 fps and 49 at 30. A clip importer for #7173 must handle both.
- **Rigify fails when enabled from a script with `default_set=False`.** Blender does the same; it
  is a scripting detail and users cannot reach it.
- **Some older rig files did not open in the development build.** That turned out to be a real bug
  in Bforartists, #7251.

## Not tried

- SkinKit, RetargetKit and AnimEasy: paid. SkinKit is the one worth a paid day, for its rules
  (clothes follow the body, chains, rigid small parts).
- Everything interactive in the path tools.
- The C++ changes to bone heat: the fix is only simulated, by scaling the character and deleting
  shells.
- Characters with stylised proportions, and retargeting with root motion options.
- Timings on an idle machine.

## Checks for a person at a window, ten minutes each

1. Import the Mixamo character, Parent > With Automatic Weights. Is the warning visible? Scale 10
   times, apply, repeat, and look at the eyes, lashes and the piece at the side of the head.
2. Play a Bulletproof result on the Rigify human. Switch the rig to IK: do the keyed IK controls
   match the FK pose?
3. In Editable Motion Paths, drag the path of an IK hand control. Then drag a bone held by Limit
   Location and watch the key snap back.
4. Run Editable Motion Paths on a heavy file with another add-on that uses handlers, and watch for
   lag.

## Files

- `FIRST_REPORT.md`, `scripts/`, `results/`: first pass. Large per-frame result files are left out.
- `review/`: the review's probes and results; `review/paths/` for path editing.
- No add-on code is included. The scripts expect the add-ons in a private extensions folder and the
  test characters in a local library.
