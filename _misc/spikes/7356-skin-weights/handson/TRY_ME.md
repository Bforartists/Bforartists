# Weights Test: ten minutes with the new skin weights (#7356)

## 🌍 In one paragraph

This puts the researched weighting methods in one sidebar tab, so you can press a button, bend a joint and judge with your own eyes. It is a test tool, not the feature. It never saves a file and uses its own settings folder, so your Bforartists stays as it is. **The new method ("Volume Weights") is a Python prototype: 40 to 160 seconds on a body, and the window stops answering while it works.** By our own measurements it is not yet better than today's automatic weights everywhere. We want to know where your eye disagrees.

## 🎨 For the artist

### Start

The test characters need the test rig files, which are not in the repository (see [the folder guide](../README.md)). Your own file works without them. In PowerShell, from this folder:

    $env:BFORARTISTS = "<path to bforartists.exe>"
    $env:SKIN_RIGS   = "<folder with the test rig files>"
    .\try.ps1                        (a light biped)
    .\try.ps1 -Case hand_closed      (another test character)
    .\try.ps1 -List                  (all of them)
    .\try.ps1 -File <your file>.blend (your own character)

The tab is **Weights Test** in the 3D View sidebar (N). Drag the sidebar wider if names are cut off. A test character starts with today's automatic weights. A console window opens beside Bforartists; errors show there.

### The five things we most want your eye on

**1. 🦵 Elbow and knee against today's (3 min).** Start the light biped. Leave the ticks on Today, Volume walls, Volume ring. Press **Compare Side by Side** (under a minute). Press **Elbow 90**, then **Knee 90**, orbit around (the bend goes forward, so look from the side). From left to right: yours as it is, then one copy per method, each with its name under it. Where is the fold better, where is it worse?

**2. ✊ Closed hand (2 min).** *Test Characters* (top of the Weigh panel), "Closed hand". Compare. Press **One Finger**. Do the neighbour fingers come along? (The "Volume ring" copy has no walls yet, so expect it to leak more than "Volume walls".)

**3. 👕 Clothes (2 min, slow).** "Dressed body". Choose method "Volume: Controls", press Weigh, pose **Crouch**. Then open the **Clothes** box, choose "Copy from skin below (for tight clothes)", Weigh again. Ctrl+Z goes back. Neither choice is good on a skirt (there is none in this character).

**4. 📍 A character away from the origin (1 min).** "Biped 100 m away from the origin". Choose "Today: Automatic", Weigh: it says every point got no weight. Now choose "Volume: Controls" or "Repaired, Centred" and Weigh. Also try "8 m away" and pose it. "Tiny biped (about 2 cm)" shows the same kind of failure for size: today's method weights nothing there, "Repaired Automatic" does.

**5. ⭕ Drag a ring (2 min).** Light biped or hand. Choose "Volume Weights (merged)" and Weigh. In **Joint Ring** press **Show Rings**. Go to Pose Mode, select the bone *below* the joint (for the elbow: the forearm), set Ring Scale to 2, press **Scale Selected Rings**, then **Re-solve**. Bend. Or drag it by hand: Edit Mode on the armature, click the joint ball, Armature menu > Transform > Scale Radius, then Re-solve.

### 🆕 The merged method: three lines in the list

Close any test window opened before this change and start again.

All three have walls and the artist's controls together, with the fault from the review fixed: a wide ring could switch the solver off without a word. If a solve fails now, a red **Error** box says so.

- **Volume Weights (merged)**: the joint ring *is* the bone's envelope radius, as decided so far. Drag a ball by hand or use **Scale Selected Rings**; a radius that is not the measured one counts, including radii your rig already carries.
- **Volume Weights (merged, rings measured)**: measures every ring on each run and **overwrites the bone radii**. It has no Joint Ring box and forgets rings stored by the entry below.
- **Volume Weights (merged, rings marked)**: a proposal, **not decided**. Only **Scale Selected Rings** counts; it is stored on the bone as `volume_ring`, a factor on the measured size (the box lists it). Radii you or a rig set are ignored; the balls only show the ring.

**What to compare: "merged" against "rings marked".** With **Scale Selected Rings** on a test character they should give the same weights; the difference is in how it feels:
1. Weigh, **Show Rings**, then in Edit Mode drag one joint ball (Armature menu > Transform > Scale Radius) and **Re-solve**. "merged" follows your hand. "rings marked" ignores it.
2. On your own rig with its own radii, weigh with each. "merged" treats those radii as rings you set; "rings marked" does not (it replaces them with the measured size on screen, as the rings are drawn there). Use a copy of your file, and start each try from a fresh copy: the first run changes the radii.

Also compare either with **Today** (the one to beat). Look at closed hands and toes, where it should be cleaner than today, and at bent elbows, knees and hips, where our numbers say it stretches worse. Expect about 5 s on the light biped, 20 to 70 s on a detailed body, about 2 minutes on a head with face bones.

**Elbow example** (light biped, ring 2x, 20 points change, at most 0.15): a change that is modest on this coarse mesh.

### Also there
- **Differences from Today**: after Compare. Grey same, yellow some, red half or more of the weight sits on other bones, pink no weight.
- **Points to Repaint**: after Compare. Red is what our test bench would call wrong. A rough guide, not a judgement.
- **Cut and Protect**: select in Edit Mode, press the button, Weigh again. A cut must be a single line of edges or whole faces. A painted band cuts nothing (you get a warning).
- **Weight Paint** works as always, on your mesh and on the copies.
- **Remove Copies** takes everything Compare made away again.

### Your own character
- Select the mesh (or meshes), check the Armature field, pick a method, press **Weigh**. It replaces the bone weights. **Ctrl+Z** brings the old ones back.
- Work on a copy of your file. The tool never saves, but you can.
- On a control rig, pose it with your own controls; the pose buttons only work on the test skeletons' bone names.

### What is slow

| What | Time |
|---|---|
| Today and Repaired | about 1 s |
| Volume Weights on a hand | a few seconds |
| Volume Weights on the light biped | 10 to 30 s |
| Volume Weights on a detailed body | 40 to 160 s |
| Re-solve after dragging a ring at an elbow, knee or finger | 0.02 to 2.5 s |
| Re-solve at a shoulder, hip or chest, detailed body | 4 to 28 s |
| Compare | the sum of the ticked methods |

Weigh **cannot be cancelled** once started. In Compare, **Esc** stops between two methods and removes the copies. Memory can reach 1.7 GB on a detailed body and 3.8 GB on a head with face bones.

### What is known to be wrong
- ⭕ The ring works at an elbow, knee or finger. Where three or more bones meet (hip, palm, shoulder) it does little or runs the wrong way. This is a known open design point.
- ✋ "Volume ring" has no walls yet: touching fingers, legs and arms bleed more than in "Volume walls", and more than today. The three "Volume Weights" entries have both.
- ⭕ In **Show Rings** on the test characters, many of the large balls are **not** rings: they are bone tips left at the default size, and they can hide the smaller ring inside. Select the bone and use **Scale Selected Rings** instead of reading sizes by eye.
- 📍 Today's method gives wrong weights away from the world origin: a head from about half a metre, a hand from about 4 m, a body from about 10 m.
- 🕸️ Fused or webbed parts need a cut.
- 👗 Loose clothes, skirts above all, are not solved by either clothes choice.
- 🦶 Toes and some joints can be weaker than today's.

### Compare weighs at the origin
Each copy is weighed at the world origin and then moved beside you, so that today's method gets a fair chance. Switch **Weigh Copies at the Origin** off to see what really happens where your character stands.

## 🔧 Technical details

- Methods are listed in `methods.json`, one line each: `name`, `path`, and optionally `short`, `options`, `controls` (`ring`, `cut`, `protect`, `clothes`), `times`, `note`. A new method is one new line.
- Envelope radius rule ("Volume: Controls" and "Volume Weights (merged)"): a radius equal to a Blender default is measured; within 1 % of a fresh measurement it counts as measured; anything else counts as dragged, is kept, and the count is reported. **Measure Rings Again** replaces all of them.
- In Envelope display the solid balls are the rings (radius). A pale outer shell, if your rig shows one, is the envelope distance: not the ring.
- A bone's ring is its head radius; a connected parent's tail radius is the same ring.
- Cut is the vertex group `weights_cut`, protect is `weights_protect`.
- Compare copies share your armature and are moved aside by a Displace modifier after the Armature modifier.
- Weigh removes the deform bones' vertex groups first (not when Protect applies) and puts them back if the method fails. Other vertex groups, parenting and pose stay.
- Settings and temporary files live in the folder `SKIN_WORK`, or in the system's temporary folder; never beside the code.
