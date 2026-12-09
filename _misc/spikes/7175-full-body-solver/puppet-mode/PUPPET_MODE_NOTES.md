# Puppet mode: direction and what two existing tools teach us

7 December 2026. Part of the full body solver spike (#7175), following the rig measuring
experiment (#7171).

This is a design note from the ideas stage. It rests on reading source code and on an inventory of
test rigs. No solver test was run for it. Each source study was checked by a second reader against
the source, and this note follows the checked version.

## The direction

The measuring experiment showed that "one control per joint" does not describe real rigs. The
proposal that came out of it:

- **Puppet mode solves on a plain skeleton of the character's main joints,** not on the rig's
  controls. Controls and constraints are out of the loop while posing.
- **The user sees only the character and the pins.** They grab the surface and pull. Controls and
  shapes are hidden, with an optional highlight of the bone being moved. Controls come back on
  leaving the mode.
- **After each pull the control rig is fitted to the solved pose and keyed** with ordinary keys.

The idea of posing the whole body at once by dragging the surface goes back to trueSpace. Blaze
AutoPose and Animatica Marionette are current add-ons that work this way, and both are
inspirations for this work.

## The worry: poses that snap and feet that slide

Our own experience with trueSpace and FreeIK is that a pose could look right and then snap
somewhere else, most often on keying, and that a pinned foot could slide between keys. A tool that
does this feels useless however pleasant the posing is, so it is the first thing to design
against.

### What FreeIK shows (source reading of the public demo, version 1.1.7)

- **The solver keeps running after the drag:** on frame change, on scene updates and at render.
- **Keying triggers a different solve.** While dragging, the pinned bones and the selected bones
  are held. The solve that fires after a key holds only the pinned bones and uses a different
  hierarchy and damping, so the bone just placed is free to move.
- **Edits that add no key trigger it too:** hiding, muting or locking a curve, expanding a channel
  group, changes in the NLA.
- **The pose is not fully in the keys.** Bones linked to a "frame parent" (62 in the sample file)
  take their rotation from properties the tool never keys, so it comes from the last edit or
  rebuild, not from the frame.
- **A pin is an on/off flag** with no stored position. A pinned foot keeps its own keyed values,
  so it holds only where those keys agree and glides where they differ.
- **A file likely does not play correctly without the tool.** The visible pose goes through Limit
  constraints driven by tool properties that are never keyed. "Clear Links" with "Adapt animation"
  bakes the animation and removes them; Bake alone does not.

The demo states no licence. Nothing was copied from it.

### Rules that follow

1. **Solve only while dragging.** Nothing re-solves on keying, frame change or curve edits.
2. **The whole pose lives in ordinary keys.** No un-keyed side properties, no constraints fed by
   the tool, nothing needed at playback. The file plays the same in Blender.
3. **A pin that must hold over time stores a real target that is itself keyed.**

## What Blaze AutoPose shows (source reading of the GPL code, version 2.1.0)

Blaze AutoPose is a commercial add-on by Blaze. Its Python and C++ source are GPL-3.0-or-later.
Its trained model is under a separate licence. Only the GPL source, the licence files and the
public documentation were read. The add-on was not
run and the model was not opened, and it must not be used to produce reference poses, timings or
comparisons for our own solver.

What it does:

- **It solves on its own fixed skeleton of 23 human joints** and transfers the result onto the
  rig's FK controls. This is the split proposed above, used in a shipping product.
- **A trained network proposes the pose, and a Newton solver in C++ enforces the hard
  constraints.** The network is required: there is no posing path without it.
- **Write-back (copying the solved pose onto the rig's controls) is generic.** A hidden helper armature drives the FK controls through temporary
  constraints, the real rig is evaluated, and the resulting control values are keyed. The
  constraints are removed at the end and before saving.
- **Rig support is mostly data:** presets that list five FK chains by bone name, or a mapping by
  hand, plus a T-pose step. Three rig generators also get their own code for the IK and FK switch.
- **It measures a rig by test-turning each control by 0.05 rad** about two axes and recording how
  the others respond. Our measuring experiment (#7171) uses the same kind of test and the same
  step.
- **Surface picking maps mesh to joints by test turns** on a private copy, with vertex groups as
  the fallback.
- **Feet are held between keys with ordinary keys.** This is the option "Plant Feet Between
  Keys", off by default. An offline pass solves each in-between frame on a copy of the rig, fits
  the curve handles and adds extra keys where the fit misses. A foot that moves less than 2 cm
  between two keys (at human size, scaled by leg length) counts as planted. Nothing runs at
  playback.

Where it stops:

- Humanoid characters only, FK controls only, no fingers or face. Pins exist only on the 23 joints.
- Only the dragged handle, frozen joints, planted soles and the floor are hard. Other placed
  handles can give way.
- No balance, centre of mass, self collision or scene collision is visible in the GPL source. The
  trained model may still shape poses that way; this was not examined. The floor is a plane,
  checked at the soles and at joint centres.
- Planting keeps the values of the user's keys but rewrites their handles and interpolation.
- After Finish the rig stays on FK. Clean Up gives the rig's settings back.

## What Animatica Marionette shows (public pages only)

Marionette is a commercial add-on for Blender and Maya by Animatica. Only its product page, its
getting started page, its pricing and its licence pages were read. The add-on was not bought or
run, and its detailed documentation pages were not read. It uses a pose model that runs locally,
under its own licence.

As its pages describe it:

- **The part under the mouse lights up,** and a drag poses the body.
- **Everything is in the viewport:** a floating bar and a small picker of handles, no sidebar tab.
- **The feet start pinned.** A dragged foot lifts and stays pinned where it is let go.
- **The whole body moves from a ring on the ground,** and the pins go along.
- **Poses land as ordinary keys.** It adds no bones or constraints.
- **Hands have preset shapes,** such as fist, grip and point.
- **"Lock in Place" holds a part over a stretch of frames.**
- **"Motion Check" flags sliding feet and popping joints.**

It names Rigify, Auto-Rig Pro, CloudRig, Mixamo and VRoid rigs and "most other control rigs". It
poses FK controls and leaves IK targets and poles alone. Faces are not supported, and it states
that it has no physics simulation. Animals and creatures are not mentioned.

Four ideas to adopt, none of which need a trained model:

1. **Feet pinned by default,** so the first drag already behaves.
2. **A hold over a frame range as one simple control.** This is the keyed pin from the rules above.
3. **A check that finds sliding feet and popping joints,** so the user can see the tool checking
   its own work.
4. **A ground ring for moving the whole body,** with the pins following.

## What we take from Blaze AutoPose

| Idea | Take it? | Why |
|---|---|---|
| Solve on a separate skeleton, write plain keys | Yes | Matches the three rules above |
| Measure the rig by test turns | Yes | Already our method |
| Map mesh to joints by test turns | Yes | Works without vertex groups |
| Hold feet with fitted plain keys | Yes, as the fallback | Works on any rig, but a foot can slide again when its curves are edited by hand |
| Fixed human skeleton | No | Our tool has to pose a spider, a snail and a robot arm |
| Presets per rig generator | No | The tool must work on any rig |
| A trained model as the base | No | See below |
| FK controls only | No | A foot that should stay planted belongs on an IK control |

**Algorithmic first.** The solver, joint limits, stiffness, balance over the feet, ground and
collision can all be solver constraints. They work on any body and behave predictably. Balance and
collision as real constraints would go beyond what the AutoPose solver does, as far as its source
shows.

**A learned "natural pose" layer stays possible later, for bipeds.** The solver should take a
preferred pose as input. Today that is the current pose and stiffness; later a model trained by us
on openly licensed motion data could supply it. It would be optional.

**Rigs built in Bforartists get the guarantee.** Their puppet skeleton is known, each part can
carry its exact write-back, and each main joint can carry a hidden target bone that is switched on
and keyed when the user pins that joint. That gives holds on any joint with no extra keys. Other
rigs get support based on what measuring them shows, and the highlight should show before the drag
what can be posed and what can also be held.

## The first unknown: the puppet skeleton

A new library of test rigs was inventoried (55 files, 51 of them distinct; all load). On generated
and hand-built rigs alike, the deform bones do not form a skeleton by their parenting:

| Rig | Deform bones | Separate roots | Deform bones with a non-deform parent |
|---|---|---|---|
| Sprite (CloudRig) | 194 | 189 | 194 |
| Body Mechanics (Rigify) | 71 | 9 | 27 |
| sky (hand built) | 52 | 10 | 21 |

Only metarigs and glTF imports are a single tree, and the deform flag is not reliable on every
rig either. So the puppet skeleton has to be derived: from rest positions, from the rig's own
control hierarchy, or from measuring which bones follow which. Blaze avoids the question with its
fixed human skeleton. We cannot.

## Tests that would settle it

1. **Skeleton derivation:** a clean main-joint skeleton from each test rig, with no preset and no
   mapping by hand.
2. **Fit shift:** how far the rig ends up from the solved pose once its controls are fitted, at
   the moment the mouse is released. The pass mark is no visible shift.
3. **Round trip:** key, leave the frame, come back, compare. This should be zero.
4. **Hold:** two keys with a pinned foot, largest drift in between. Of the library's clips only
   Sprite's walk is well suited: the body travels, a foot is on the ground on every frame and
   fewer than half the frames are keyed. One of its runs is a weaker second.

Proposed rigs: two heavy bipeds, two light bipeds, a bird, a spider, a small robot, two
four-legged animals imported as plain bone chains with no controls, a snail and a ball with legs, plus a fresh Rigify human and a
fresh Auto-Rig Pro rig.

## Not checked

- Nothing here was measured on a solver. The numbers in this note are counts from files and
  constants read from source.
- Blaze AutoPose and FreeIK were read, not run. Marionette is known from its public pages only.
  What the three look like in use is not covered.
- What the Blaze model contributes beyond proposing a pose is unknown and was deliberately not
  examined.
- Whether openly licensed motion data is enough to train a pose model was not looked into.

## Credits

- Blaze AutoPose by Blaze: the inspiration for the target. https://superhivemarket.com/products/blaze-autopose
- Animatica Marionette by Animatica: inspiration for the user experience. https://animatica.ai/marionette
- FreeIK (public demo, version 1.1.7): read to understand why poses slip.
- trueSpace: the original idea of full body posing by dragging the surface.
- Sprite, Rain and the creature rigs: Blender Studio, CC-BY 4.0. sky: Blender Studio (Animation
  Fundamentals), CC-BY-SA 4.0. Body Mechanics rigs: CC0.
