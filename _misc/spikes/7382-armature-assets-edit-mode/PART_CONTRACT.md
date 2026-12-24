# The part contract (#7324), version 1

A rig part has two layers.

- **The contract** is what the drop, the guesses and the adjust handles need to know about a part. It is plain data, the same for every builder, and it is the only thing those three read.
- **The builder** turns the placed joints into bones. There are three kinds. `armature` copies the part's own armature and refits it to the joints (this round). `recipe` evaluates the JSON recipes of the shipped Arm, Leg and Spine (kept working). `graph` is a node graph: only a hook, nothing is built from it.

The contract is ours and does not depend on the builder. The three shipped parts are written in it too (their `builder.kind` is `recipe`); a test compares what the contract gives the finder with the constants the finder had before, and they are equal.

## 1. Where it lives

One JSON string in the custom property `bfa_rigging_part` of the **part object** (an armature object, marked as an asset), and the integer `bfa_rigging_part_version` (now `1`). Both names are private to the kit (prefix `bfa_rigging_`); the public `bfa_rig_*` names are used only where the rig description of #7179 already defines them (the tags on a built rig). A reader that finds a newer version than it knows refuses the part with a plain sentence. A part asset of the earlier rounds (`bfa_part_*` properties) is read through a converter and keeps working.

A rig that was built from a part also carries the contract it was built from: custom property `bfa_rigging_contract` on the part's bone collection, next to `bfa_rigging_fit` (the stored frames, section 5), `bfa_rigging_namemap` (the part's bone names to the names in this rig), `bfa_rigging_builder`, and the data Adjust Part already used (`bfa_rigging_anchors`, `_recipe`, `_bones`, `_suffix`, `_variant`).

## 2. Fields

```
{
 "version": 1,
 "id":    "hand_arm",            slug of the name: the variant id the drop uses
 "name":  "Hand arm",            the asset name (the object's name)
 "label": "Hand arm",            what the part is called in a rig: the part collection "Hand arm.L"
 "kind":  "arm|leg|spine|tail|chain|other",
 "description": "",              asset description (free text)
 "tile":  "hand_arm.png",        the tile picture (also the asset's preview)
 "default": "hand_arm",          the variant a drop starts with
 "plug":  {"joint": "shoulder", "accepts": ["limb_root"]},
 "sides": {"mode": "LR|C", "author": "L|R|C", "mirror": true},
 "builder": {"kind": "armature|recipe|graph", "payload": {...}},
 "variants": [ {
     "id": "hand_arm", "label": "Hand arm",
     "joints":  [ {"id": "shoulder", "label": "Shoulder", "bone": "DEF-upper.L", "end": "head"}, ... ],
     "sockets": [ {"id": "digit_l", "bone": "DEF-hand.L", "end": "tail", "joint": "hand_tip",
                   "kind": "digit_root", "side": "L", "dir": [1,0,0], "own": false} ],
     "finder":  { "use": "limb|trunk|chain|none", "length": 0.64, "radius_min_rel": 0.0,
                  "radius_max_rel": 0.17, "jump": 1.8, ... , "proportions": [0, .27, ...] },
     "points":  [],               (recipe parts only: landmarks that are sockets of a trunk, sock_*)
     "rest":    [[x,y,z], ...],   (armature parts, written by Mark as Part: the joints at rest in the armature's own space: the part's own shape)
     "hint":    [x,y,z]           (armature parts: the direction a straight rest chain bends to; null when there is none)
 } ]
}
```

`rest` and `hint` (added in the fix round, version still 1: a reader that does not know them ignores them) are what the drop's default shape and the adjust mode's bend arrow use. A part made before the fix round has none; its default shape then falls back to the finder's proportions and it has no bend arrow. `guess` (top level, optional) is the kind the first guess took the part for; the header says "Guess: chain" while the part still has it.

**Joints** are named, in chain order. The first is the root. A joint is bound to the head or the tail of one bone of the part's armature (`bone`, `end`); the label is what the artist sees on the handle. Joint ids must not start with `sock_` (the adjust mode keeps those names for sockets). A part needs at least three joints so the drop can place it (root, bend, tip). Not every bone end has to be a joint: the Rigify leg has four joints and 48 bones.

**Plug.** `joint` is the root of the part, where it attaches to the rest of the rig; `accepts` lists the socket kinds it plugs into (`limb_root`, `leg_root`, `head_root`, `digit_root`, `tail_root`, `other`). A spine plugs into nothing (`accepts` empty): it is the root of a character. Every other kind needs a plug.

**Sockets** (what other parts plug into). A socket sits on a bone end (`bone`, `end`; `joint` names the joint there when there is one), has a `kind` (same list), a `side` (`L`, `R`, `C` or empty) and a direction `dir` (where a part dropped on it with no mesh under it points). When the socket's bone is short (under 10 % of the part's length) and it is a head, the bone is a socket bone made for it (`own: true`): the builder tags that bone. Otherwise the builder adds a small bone `SOCK-<id>` at the bone end, parented to the bone, in the hidden collection `Sockets`. Either way the bone carries `bfa_rig_socket`, `bfa_rig_socket_side`, `bfa_rig_socket_dir` of #7179, so the drop's socket search finds it.

**Sides.** `mode: LR` builds on the side it is dropped on; `author` is the side the part was made on. Bone names flip with the side: a token `.L`, `_R`, `-l`, `.R` at the end of a name or before `.001` follows the side; `C` removes the tokens; a name without a token gets `.L` / `.R`. A part of mode `C` keeps every name (a torso has bones of its own that end in `.L` and `.R`). When the dropped side differs from `author` and `mirror` is on, the refit is mirrored (section 5). A second part on the same side, or a name that is taken, makes the whole part carry the same suffix `.001`, `.002`.

**Finder hints** say which search the drop uses and how far to trust it.
- `use: limb` finds a limb on a mesh by thickness; `trunk` finds a trunk; `chain` places the joints along any chain at the proportions the part was made with (`proportions`: the cumulative length at each joint, 0 to 1); `none` means no search (sockets and the default shape only; the drop code for it is not in this round).
- Radii are written relative to the part's length: `radius_min_rel`, `radius_max_rel`, times `length` give the metres the finder wants (the arm: 0.12 m at 0.70 m; the same part made twice as big accepts a twice as thick limb).
- The other keys are the finder's own: `jump`, `jump_down`, `step_limit`, `min_frac`, `short_frac`, `max_frac`, `hand_frac`, `elbow_frac`, `bend_hint`, `side`, `max_patch_fraction`. Part Edit makes the defaults of the kind and then sets `length`, `proportions`, and for a four-joint limb `elbow_frac` and `hand_frac` from the joints as they were placed.
- The kind decides the finder's special cases (the leg's knee and trunk rules, the spine's weights): `kind: leg` gives the leg rules to a part whatever it is called.

**Builder payload.**
- `armature`: `{"description": {...}}`, the rig description (#7179) the part's armature carries (collection kind, side, controls with their joint, deform bone, index, takes, mode, role, IK target; pin; switch) with bone names, or `null` when the armature carries no tags. Mark as Part reads it from the armature, so a part whose bones are tagged builds a rig the #7179 snap operators work on. The armature itself is the asset object; the builder opens it (a local object, or one loaded from the library file and removed again) and copies from it.
- `recipe`: `{"recipes": {variant id: recipe}}`, the JSON of rounds 2 to 4.
- `graph`: the hook. Validation says it builds nothing; the drop raises a plain sentence. The other builder (the Mantis audit) fills it. Its contract, written down here and checked by validation, is in section 6.
- `armature` and `recipe` take one more optional key: `outside` = `"warn"` (default) or `"remove"`: what the builder does with references that point outside the part (section 5, rule 7).

**Variants.** The three shipped parts have several (Arm: arm, chain with two elbows, chain with three); each has its own joints, sockets and finder. A part made in Part Edit has one.

## 3. Reading it

`contract.definition(obj)` is the dictionary the drop works with (kind, variants, default, plug string, finder data per variant, builder kind, the contract itself). `contract.activate` writes the finder data of every variant where `limb.py` and `tube.py` look for it (`limb.FINDERS[variant]`, `tube.SPECS[variant]`: landmarks in order and number of elbows) and registers the variant in the drop's variant list. `contract.label_of` names a part in the adjust mode. The drop, `guess.py`, `limb.py` and the adjust mode read nothing else of a part; what they still do by variant name (the shipped three) is a fallback for headless code that never loads a contract.

## 4. Validation (plain words, in Part Edit and when marking)

Errors stop Mark as Part and Test; warnings are shown and pass.

| Message | When |
|---|---|
| The part has no name. Give it one in the Part popover. | name empty |
| The part has no joints yet. Click the end of a bone to add one. | no joints |
| The part has N joints: it needs at least three (a root, a bend and a tip) so the drop can place it. | 1 or 2 joints |
| Two joints have the same name (...). Rename one. | duplicate ids |
| No plug: mark the joint where the part attaches to the rest of the rig (usually the first one). | not a spine, no plug |
| The plug joint 'x' is not one of the joints any more. Mark a plug again. | plug removed |
| The plug accepts no socket kind. Choose which sockets the part plugs into. | plug without `accepts` |
| The socket 'x' sits on a joint that was removed. ... | socket bound to a gone joint |
| Joint 'x' is bound to the bone 'y', which is not in the armature any more. / is not on a bone end. | joint without its bone |
| The armature has no bones. | empty armature |
| (warning) No bone deforms: the part builds, but it cannot skin a mesh by itself. | no deform bone |
| (warning) The graph builder is only a hook in this version. | builder `graph` |

## 5. Refit: the rule for builder `armature`

Written so the maintainer can judge it and a native version can copy it. Code: `refit.py`.

1. **Chain and bend plane.** The joints in order are a chain of segments. One bend plane per chain: the plane of the first three joints that turn by more than 1 degree (an arm: shoulder, elbow, wrist; a leg: hip, knee, ankle). It is the plane the IK pole and the #7179 operators already use for a limb. Normal N = cross(next segment, previous segment). **The part's own bend side wins over a small placed bend:** a placed bend that is smaller than 5 % of the chain's length (the middle joint's distance from the line between its neighbours) and points to the other side than the part's own is not trusted, and the part's own plane is carried over (a hind leg whose stifle bent forward by 110 mm, placed with the stifle 13.7 mm behind the hip to hock line, builds forward). A bigger placed bend, or a small one to the part's own side, is the placed plane. A chain with no bend uses a stored **hint**: the direction of the IK pole target from the chain axis when the part has a pole, else the roll axis of the bone at the root joint; for a placement that is straight too, the rest normal is carried over by the smallest rotation that takes the rest axis onto the placed axis. **Flip bend** (adjust header options, every chain part) turns the plane normal over: a half turn about the chain; the flag is kept on the part's bone collection (`bfa_rigging_flip`) and used by every rebuild.
2. **Frames.** Segment k has a frame: origin at its first joint, Y along the segment, X = N made square to Y, Z = X x Y. Z points to the side the chain bends to (toward the elbow, the knee). The adjust mode's pink arrow is the Z of the first segment's frame.
3. **Storing a point.** A bone head, a bone tail or a socket is stored as coordinates (a, b, c) in the frame of each segment, divided by that segment's length, with a weight per segment: 1 / (distance to the segment + 2 % of the chain length)^4, normalised, segments under 2 % dropped. A point near a joint belongs to both segments, so **a bone that spans two segments follows both** and nothing jumps while a handle is dragged. At the rest placement the frames are the same, so the part comes out exactly as it was made (0.00004 mm). **A bone that hangs off ONE segment follows that segment rigidly** (rotation, roll and offset scaled by the segment's length only): a bone that is not bound to a joint and whose head belongs to one segment by 55 % or more, unless its tail is near the chain and belongs to another segment (it spans); a bone far from the chain (head farther than 25 % of the chain from it) follows its nearest segment; a child of a bone that covers one segment, with its head on that segment, that does not start where its parent ends and end near the chain (that would be the chain going on), hangs off the parent's segment. Bones bound to a joint, bones that go on along the chain and IK poles blend. The roll of a bone belongs to the segment its MIDDLE lies in (a bone that starts at a joint does not blend its roll with the other segment's).
4. **Placing again.** The point is the weighted sum over its segments of origin + length x (a X + b Y + c Z) in the placed frames. A part made 0.64 m long and dropped on a 0.5 m arm shrinks by the same factor, shape unchanged. **The pole of an IK chain is placed from the chain's own segments only** (the segments its chain bones lie in, by the middle of each bone): a hand or foot segment that bends out of the limb's plane must not pull it off the plane (pole off the arm plane on A-posed bodies: 9.5 mm to 0.00003 mm).
5. **Roll.** The bone's Z axis is stored as a unit vector in the same frames (rotation only, no scale) and the roll is set so the bone's Z axis matches it again.
6. **Other side.** When `sides.author` differs from the side the part is dropped on, the coordinate across the plane (a) and the matching component of the roll vector are negated (a true mirror across the bend plane) and the names flip. Sockets with a side flip it; the socket direction's X is negated.
7. **What is copied unchanged:** constraints (all properties, targets mapped to the new rig and the new bone names), drivers (variables, targets, expressions, modifiers; paths renamed), custom properties with their limits and descriptions, bone collections (names, visibility), custom shapes (the same shape objects, one copy per name even after several library reads), colours, IK limits and stretch, bendy-bone settings, envelopes (scaled with the bone), `inherit_*` flags, and bones that hide or cannot be selected. **References that point outside the part** (a part cut from a rig) are resolved INSIDE the part only: a constraint target, pole target, Armature target or driver variable that names a bone the part does not have is never looked up in the target rig (a bone called `root` there is not picked up). With policy `warn` such a constraint is kept muted with an empty target, a pole target outside is cleared, an Armature constraint keeps only its inside targets (muted when none is left), a driver that reads outside is kept muted with an empty variable; with policy `remove` they are left out of the built rig. Mark as Part lists them in plain words and asks (Keep and warn / Remove them).
8. **What is rescaled:** distances in constraints (Stretch To `rest_length`, Limit Distance `distance`) by the change of the rest distance the constraint measures (owner head to its bone target), so the proportion the part was made with stays; custom shape scale (when it is not tied to the bone's size) by the length ratio of the SEGMENT the bone follows, not by the bone's own (distorted) length; envelope distance and radii by the bone's length. A driver that reads a bone's length is listed at Mark as Part: its value does not follow.
9. **Pole angles.** Every IK constraint with a pole target is fitted again: the chain's bones are the owner and its parents (chain count, at most four); the angle is the one at which the solved chain comes out where the bones were built, counting the tails and the bones' X axes (a straight chain's tails do not change with the angle); coarse scan 4 degrees, three finer passes; the rest error is reported in mm.
10. **Rebuilding in place** (Adjust Part, Adjust Rig): the stored frames are evaluated again for the new joint positions: same bones, names and ids; distances and pole angles follow. The result is the same as a fresh build at the new joints (0.0 mm).
11. **Realignment.** The refit moves each point by its own blend, which keeps points that lay on each other but not equal orientations between separate bones, nor aim lines. The relations that world-space and pose-space constraints rely on are read from the part's own armature at rest and restored after the refit, targets first: Copy Transforms (world or pose space) between bones with the same head and orientation (the owner lies on the target), Copy Rotation or Copy Transforms between bones with the same orientation (the owner takes the target's orientation), Damped Track, Stretch To and IK whose owner pointed at the target point (the owner is turned at it again). Local-space constraints need nothing. Cut Rigify leg placed on another leg: deform bones at rest 12.1 mm to 0.0003 mm; mirrored 0.0002 mm; after Adjust's rebuild 0.0006 mm.
12. **A target with a non-uniform scale is refused** ("the target has a non-uniform scale ... Apply the scale of the target first"): world-space constraints would stretch.

Limits: one plane per chain, so a tail that spirals is refitted as if it curved in one plane; the segments' own twist is not followed; a socket's direction is mirrored by its X component only; a part with joints that are not ordered along the bones behaves, but the first guess assumes a deform chain. Rigs whose constraints are local-space, or only between bones that lie on each other, survive a cut and a refit; rigs with world or pose-space rotation copies or aim constraints between separate bones survive it with the realignment above, and by less the more the shape changes.


## 6. The graph builder (a contract only: nothing is built in this version)

A node graph builds the bones (the Mantis bridge of the other audit takes a recipe-shaped dict and hooks `build.build_part`). Its contract, so the graph kind can be used as designed and not only by riding builder `recipe`. Every field is **optional and new: the contract version stays 1** (a reader that does not know them ignores them; a part without them is unchanged).

```
"builder": {"kind": "graph", "payload": {
    "node_tree":            "RigPart.Arm",         the name of the node tree that builds the part (a data-block of the part's file)
    "per_variant":          {"arm": {"node_tree": "RigPart.Arm", "inputs": {...}}, ...},   a payload for each variant (the bridge's graph is per recipe)
    "whole_armature_only":  true,                  the graph makes a whole new armature: the drop does not offer sockets or an existing rig as the place to build into
    "inputs":               {"armature_node": "...", "side_node": "..."}                    the names the graph reads the placed joints and the side by
}}
```

Rules:
- **The node tree travels with the asset.** The part's file holds the tree; Save to Library writes it next to the object and its shapes (dependencies of the part object), and a library read brings it along. Validation says the graph builder "names no node tree" when neither `node_tree` nor a per-variant one is given.
- **`whole_armature_only`**: validation warns that sockets and an existing rig are not offered; the drop must refuse a socket target with a plain sentence for such a part (the bridge today refuses by raising).
- **Two hooks** a graph builder implements (they are code, not contract fields): `drop.build_from_state`'s dispatch (builder kind `graph`: build from the placed joints, report like the other builders: bones, deform bones, part collection, sockets, armature) and `build.rebuild_part` (Adjust Part and Adjust Rig: rebuild in place from the stored anchors; same bone names and ids). Both are marked in the code; today the first raises "nothing to build: this part's builder is a node graph, which is only a hook in this version".
- The finder hints, joints, plug, sockets, sides, variants and tile of the contract are read exactly as for the other builders; only what turns joints into bones differs.
