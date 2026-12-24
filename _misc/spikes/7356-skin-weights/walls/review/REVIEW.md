# Review of the walls for Volume Weights (#7356, step 4)

> An independent review of the step's first delivery. File and folder names below are those of the research workspace: result files, most pictures and superseded copies are not included ([folder guide](../../README.md)).

**Verdict: only for separate skins, with limits.** Where two skins touch without crossing, the surface wall finds the gap reliably, also when the character is turned or the cubes shift. That part of the "stop" question is answered with yes, keep it. It is **not** a general answer to "parts that touch": as soon as the skins cross by about 0.2 mm on an adult body the wall is gone, and thick clothes and thin folded parts get worse than without walls. By the bench's own rule the whole method is still not better than today's.

## 🎨 For artists

- 🦵 **Legs pressed together: the walls are worth more than the record says.** Without walls the other leg takes 6 to 8 % in 8 of 11 grid positions and turns. With walls 0 % in all 11. The bench only ever saw one of the lucky positions.
- ✋ **Closed hand:** neighbour finger 0.9 to 1.2 % in all 11 positions, today 1.24 %, without walls 1.8 to 2.6 %.
- 💪 **Arm pressed on the body fails visibly.** Lift the arm and the hip is pulled out in spikes. Today's weights leave it alone. The skins cross there by a millimetre or two, as they do on many real characters.
- 👕 **A jacket with thickness can break.** If it touches the skin only at the shoulder, its lower sleeve does not follow the forearm at all (0 %, today 84 to 100 %).
- 🦶 **Toes:** with one toe bone for all toes, the big toe gets cut off from that bone and bends less.
- 🪡 **No new tears at groin, buttocks or between fingers** were found in the stretched edge lists of the bodies. The "more stretched edges" come mostly from one character.

## 📐 Design rules: respected

| Place | What it measures | Judgement |
|---|---|---|
| `vh_walls.crossings`, `surface_cuts` | crossings of straight grid lines with the skin, and a winding count | allowed |
| `vh_walls.isolate`, `apply_cuts` | sets links to 0 | allowed |
| `vh_spheres.radii`, `owners` | straight line to the nearest skin, straight line to a bone | allowed |
| `vh_spheres.skeleton_hops` | steps from bone to bone in the skeleton, not through cubes | allowed, off by default |
| `Cubes.heated` (unchanged) | yes/no connectivity | allowed |

Heat balance only, no distances through the volume. Numpy only in the imports.

## 🔎 Findings, most serious first

**1. The wall ends where skins cross by 0.04 of a cube.** Two tubes, 6 cubes across, 5 grid positions and 2 turns, delivered code:

| Overlap in cubes | 0 | 0.03 | 0.045 | 0.1 | 0.2 | 0.5 |
|---|---|---|---|---|---|---|
| Worst leak % | 0 | 0.4 | 7.7 | 7.9 | 10.5 | 12.5 |
| Positions over 1 % | 0/7 | 0/7 | 4/7 | 4/7 | 7/7 | 7/7 |

- On an adult body a cube is 5 to 5.6 mm, so the limit is about 0.2 mm. That is the size of ordinary modelling error.
- The record left open whether the surfaces of the pressed arm cross. **They do:** 56 crossing pairs of arm and torso faces, 18 of arm and leg. The body points led by the arm lie 0.6 and 1.7 mm inside it.
- Below the armpit the torso gets 2.6 % arm weight (today 0.17 %), and four points are led by the arm (today none). Over 11 positions the arm share of the whole torso stays 3.7 to 4.1 %, so this failure is stable, not bad luck.

**2. Clothes with thickness lose their bone.** A sleeve with an inner and an outer side around a two bone arm, overlapping the skin only at its upper end. Weight of the forearm bone on the lower sleeve:

| Gap in cubes | today | core | core + walls | skin below |
|---|---|---|---|---|
| 0.3 | 1.00 | 0.67 | **0.00** | 1.00 |
| 0.6 | not run | 0.92 | **0.00** | 1.00 |
| 1.0 | 0.93 | 0.00 | 0.00 | 1.00 |
| 2.0 | 0.84 | 0.00 | 0.00 | 1.00 |

The core has the fault from a gap of one cube on. Walls extend it to every gap. A sleeve free all round is fine, because it falls back to the nearest cube. No bench case has such a garment: all its clothes are single sheets. The record's "clothes on the skin still move with the skin" holds only for those.

**3. A part without its own bone is cut off from the bone that moves it.** This is the cause of the weaker toes. On the realistic body one toe bone serves five toes. The slits between the toes are real, so the wall is correct as geometry and wrong for the rig: weakest joint 0.75 to 0.54 (today 0.73), and 266 to 272 points per leg change by more than 0.1.

**4. Thin parts.**
- Tubes under about 1.5 cubes across still leak: at 1 cube up to 16 %, at 0.7 cube up to 50 %. "2.5 across was enough" is true; 1.5 was the lowest that held.
- A bent plate thinner than a cube (an ear, a pleat) is torn by walls: points of one ring differ by 1.0 where the core alone gives 0.24 to 0.47. From 1.2 cubes on there is no harm. A real ear was not tested.

**5. Bug, fixed: healthy cubes under the skin are taken for air.** The 0.02 cube margin also moved the skin itself, so a cube whose centre lies just under the skin could count as air and lose all links. Realistic body: 403 of 1,762 "air" cubes were solid body. Hand: 198 of 199. This also explains why a larger margin looked harmful. In the patch the margin only decides the order of two skins. Effect on the bench is small, as expected at 0.02.

**6. Open and unclean meshes.**

| Second tube, gap 0.3 cube | core, worst % | walls, worst % |
|---|---|---|
| Both ends open, small hole at the contact | 9.5 | 0.6 or less |
| Skin doubled | 9.5 | 0 |
| Cross faces inside | 9.5 | 0.7 |
| A row of faces missing along the tube | 9.4 | **6.6** |
| One face strip along the inside | 12.9 | **12.9** |
| Fully inside out | 10.2 | 7.3, **patched 0** |
| Every other face flipped | 10.5 | 10.5 |

One extra or missing face spoils every line through it. The walls there vanish without a warning; the reply only counts lines not trusted.

## 🧵 Where the damage comes from
- **The rise of the worst stretched edge from 2.09 to 2.70 is a counting effect.** The 52 cases are 9 characters. The realistic male body stands in the list many times and moves the median alone. One value per character: 2.03 without walls, 2.03 with walls, 1.45 today.
- **Where it is real:** the armpit of the male body (2.09 to 3.16; one 5 mm edge), the stylized head (2.04 to 2.67), the toes (finding 3). In the posed picture the armpit looks the same with and without walls.
- "16.7 times" on the male body in all poses is an edge 0.1 mm long on the head. It means nothing.
- **Most of the loss against today comes from the core, not from the walls.** Walls against core alone keep the rule in 47 of 52 cases. The 5 others are three with a shell or a face rig, the cut neck, and the turned hand.

### Tried: a wall that heals (patched copy, option `gate=1`)
A wall is kept only when the nearest bones on both sides differ, asked at three depths.

| | walls | healed walls |
|---|---|---|
| Realistic body, weakest joint | 0.54 | **0.76** |
| Same, worst stretched edge | 3.15 | 2.61 |
| Same, points to repaint % | 4.48 | 5.55 (today 3.39) |
| Shirt shell: borders %, stretched edge | 1.63, 5.9 | 0.95, 4.2 |
| Thick sleeve, gap 0.6 | 0.00 | 0.92 |
| Bent thin plate | 1.0 | as core |
| Arm on body: arm weight on torso % | **4.0** | 5.2 |
| Closed hand, 11 positions | 0.9 to 1.2 | 0.9 to 1.2, once 1.5 |

It repairs findings 2 (small gaps only), 3 and 4 and loses part of the arm, because there the arm bone is the nearest bone on both sides. Together with overlap walls the arm stayed at 4.4 to 5.2 % over 10 positions. **Not ready.** Knowing whose side a skin belongs to needs more than the nearest bone.

### Tried: walls through shallow overlaps (`overlap=1.5`)
On tubes overlapping 0.1 to 0.2 cube it brings the mean leak from 3 to 7 % down to about 0.5 %, with one bad position of 7. On the pressed arm hardly anything: 4.0 to 3.6 %. A margin of 0.25 with the bug fixed does the same with no new rule: tubes 0 % at gaps 0.1 and 0.5, 0.2 % at contact, 0.6 % mean at 0.2 overlap, pressed arm 3.1 %. The arm was run in one position only.

## 🎯 Reliability: 11 positions each (5 grid positions, turns of 7, 15, 30 and 45 degrees)

| Case | Leak without walls % | Leak with walls % | Points changed over 0.1 between positions % |
|---|---|---|---|
| Legs pressed, other leg | 0 in 3, 6.4 to 7.8 in 8 | **0 in 11** | core 1.2 to 9.4, walls 1.8 to 3.1 |
| Closed hand, neighbour finger | 1.8 to 2.6 | 0.9 to 1.2 | core 3.6 to 5.8, walls 2.3 to 4.3 |
| Dressed heavy body, neighbour finger | not run | 0.22 to 0.43 (today 0.89) | 1.2 to 5.0 |
| Arm on body, torso takes arm (bug fixed) | 5.8 in one position | **3.7 to 4.1, fails in 11** | 1.4 to 10.3 |

- **Cube size, closed hand** (half to 1.15 times): leak 0.6 to 1.1 %, but 3 to 13 % of the points change. The leak is stable, the joints are not.
- **Margin, repeated with the core:** closed hand 1.04 to 1.06 % from 0 to 0.25; tubes 0 % at gaps from 0.1. The record's "0.25 up to 3.7 %" does not hold with the core.
- "Walls add a little grid dependence" is wrong where parts touch: there they remove most of it.

## 📊 Bench
- **Reproduced:** 16 cases with the recommended setting gave exactly the stored weights, entry by entry.
- **Decision rule** (no loss on a trusted measure, on points to repaint or on borders; small tolerances of my own):

| | passes against today | against the repaired method with centre |
|---|---|---|
| core | 14 of 48 | 18 of 52 |
| core + walls | 16 of 48 | 20 of 52 |
| patched variants, sample | not counted | 5 of 16, the same for all three |

- It fails on the realistic body and the hand (repaint and borders), on the heavy body (other leg 0.42 against 0.30 %), partly on the stylized female body (repaint, by 0.1 to 0.3) and on the moved copies of the head. Those borders are there without walls too. It passes on the dog, foot, bird and most of the light body.
- "Neighbour finger better in 32, worse in 0" is right, but the core alone already wins 29. The 32 cases are 5 characters.

## 🔵 Spheres stay off: well founded
The record says the harm was measured before the thick bone core. Stored results with the core exist, and I ran three more. Hops 2, walls against walls plus skeleton: borders on the male body 1.3 to 11.9 %, wing 0 to 2 dead joints, light body with arm on torso 99.9th percentile stretch 1.6 to 68, pressed arm 4.0 to 6.2 %. The harm is the same with the core.

## ✅ Recommendation
1. **Keep surface walls on**, with the bug fix and with loose inside out pieces turned first: `solid_rule="centre"`, `core=0.5`, `tie=100`, `surface_walls=True`, `skeleton_walls=False`, `orient=True`.
2. `wall_eps=0.02` until the full bench has run with **0.25**, which now looks better.
3. Leave `gate` and `overlap` off. They are experiments.
4. **Give thick clothes the copy from the body by default** when a loose piece has no bone inside. The heat method cannot serve them, with or without walls.
5. **Say it to the artist:** report crossing parts and untrusted lines instead of failing silently.
6. The drawn cut is needed for more than fused skin: also for every contact where the skins cross.
7. Add to the bench: a thick jacket, legs pressed at a shifted grid position, a hand or arm pushed 1 to 5 mm into the body.

**For the decision step:** the walls are no reason to stop. The reasons to hesitate are the joints and borders of the core, and contacts that cross.

## 📝 What the record gets wrong
- **Overstates:** "touching parts with their own skin can be kept apart reliably" (only without crossing; its own arm case fails); "exact touching still counts" (true up to 0.04 cube); clothes; "no dead or torn joint" (a comb where every finger has its own bones cannot show finding 3); the hand and leg gains credited to walls where the core did most of it.
- **Understates:** the value for pressed legs; the case against spheres; that the damage sits on one or two characters.
- **Fair:** the numbers, the known defects, the statement that the bench rule is not met.

## 🚫 Not checked
- The full 52 cases with the patch (16 were run). The margin of 0.25 on bodies other than the pressed arm.
- Real thick clothes, real ears, a character modelled with strongly bent elbows or knees, faces with lips and eyelids.
- Cube size steps on bodies, only on the hand. The dressed body without walls at other positions.
- Turning inside out pieces: a separate inner lining that faces inwards on purpose would be turned wrongly.
- Pictures are numpy drawings of five poses. No real window, no viewport render, no plain Blender.

## 📁 Files
`patched/` (method; changed: `vh_walls.py`, `volume_heat.py`), `patch.diff`, `tests/`, `out/` (raw output, pictures), `bench/` (copy of the bench with the sample results), `run.sh`. Run: `VH=orig|patched run.sh <script> [arguments]`, for example `adv.py overlap garment toes channel holes`, `reliab.py hand_closed core,surf grid`.
