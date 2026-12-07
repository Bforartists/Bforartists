# REVIEW: rain (CloudRig heavy biped), check of the tester's RIG_REPORT.md

All rerun by me: `review\run1|run2|run_dbg` (frozen), `cap` (all 3 posing stages, derive's code and seed), `exp` (check
variants), `micro`, `state`, `variant` (one reviewer variant), `skel` (my skeletons), `scripts`. Rig switches (IK/FK, stretch)
were set in memory only; the rig file was never saved.

## 1. Reproduction: HOLDS
- Frozen derive run 3 times (2 plain, 1 `--debug`): `skeleton.json` and `skeleton.txt` byte-identical to each other and to the
  tester's. Check twice: `check.json` identical to the tester's except the `seconds` field. Score identical (61/178/47/14/131/11,
  59/355 = 16.6 %, recall 77.0 %). Deterministic.
- Cost (rough, shared machine): derive 2:23-2:26 wall (3 in parallel), 246 evals; check 12 s, 52 evals. Restore error 0.0.

## 2. Truth table: PARTLY fair
- Blind: plausible. sha256 `0d4fa36a…592529d` matches. `truth.json` written 15:11:07, derive outputs 15:13:18 after a 126 s run,
  so derive started about 5 s after the truth was saved. Tight, but in the right order.
- Fair mostly (face into head, jaw with lower lip/teeth/tongue, two bendy halves = one segment, COR bones ride, hair/scarf ignored).
- Disagreement 1, metacarpals: `DEF-Index1/Middle1/Ring1/Pinky1` start inside the palm (head 2 cm into the hand, tail at the
  knuckle), are parented to the hidden `CARP-*` palm controls and stretch to the knuckle. They are palm bones. The dev truth of
  Jack put palm bones on the hand. I made them ride on the hand; fingers are 3 phalanx joints from the knuckle; Thumb1 (CMC) stays.
- Disagreement 2: the note says zero-weight bones are listed nowhere, but 27 are listed (face crease bones, `DEF-COR-Thumb_2`,
  `EyeDot.L`). Removed; this only changes the bone denominator.
- Reviewer truth: `review\truth_reviewer.json` (53 joints, 328 bones).

| truth | truth joints | derived | matched | missing | extra | wrong parent | bones right | recall |
|---|---|---|---|---|---|---|---|---|
| tester (frozen derive) | 61 | 178 | 47 | 14 | 131 | 11 | 59/355 = 16.6 % | 77.0 % |
| reviewer (frozen derive) | 53 | 178 | 39 | 14 | 139 | 7 | 51/328 = 15.5 % | 73.6 % |

- Bias: the tester's truth flattered matched joints and recall (+8 metacarpal matches) but inflated wrong parents by 4
  (under mine, ring/pinky on the hand is accepted because their real parent is missing). Net: slightly worse, same conclusion.
- Scorer artifact the tester named (truth "head" matched to `MSTR-Head_Upper`, `DEF-Head` extra): confirmed, one joint.

## 3. The tester's explanations
- Finger tips dropped by the lone-chain rule (Index3+4 = 0.112 % < 0.15 %, Thumb3 0.074 %): VERIFIED (code + debug masses).
- Ring3/Pinky3 hanging on the palm, cause "unknown": NOW VERIFIED, and the tester's order of cause is reversed. The rig parents
  `FK-Ring2` to `FK-Ring1`, not to `DEF-Ring2` (same for Pinky). For Index/Middle the FK chain passes through the DEF bones.
  The finger controls are in the hidden collection "Fingers", so the visible stage never moves a finger (no evidence). In the
  free/all stages `DEF-Ring2` (unconstrained) is rotated by itself, and then Ring3's head leaves Ring2's tail: residual 1.19 % /
  0.89 % h (free/all stage) against 0.000 % for Index3 in Index2. Micro test: rotating only `DEF-Ring2.L` opens a 1.06 % h gap
  at the Ring3 head, rotating `FK-Ring1/2` opens 0.00 %. Pivot test fails, so the rig parent chain (which skips the DEF bone)
  puts Ring3 on the hand, which leaves Ring2 a lone leaf, which the lone-tip rule then drops.
  The tester's "2.5 % residual" is the fallback evidence printed for the hand, not the Ring2 test.
- Hand under `IK-Arm_Stretch`, "why it wins is a guess": NOW VERIFIED. Both `IK-Arm_Stretch` (residual 0.000 %) and
  `DEF-Forearm2` (0.0005 %, a twist rider of Forearm1) pass the 0.2 % pivot test. Their tails lie exactly on the wrist. The parent
  key sorts by distance first: 2.41025e-7 vs 2.41149e-7 world units. A 0.1 nanometre difference in rest positions picks the
  mechanism bone. The stretch bone is not removed as zero-weight, because the weighted hand hangs below it.
  In FK mode (derive rerun with `ik_arm_*` = 0, in memory) the stretch bone stops passing and the hand goes under the forearm.
  But then the clavicle hangs under COR bones and the upperarm under Spine3: 13 wrong parents.
  The derived arm depends on the IK/FK switch state of the file.
- Thigh2/Shin2 not merged, guess "swing over 3.4°": PARTLY WRONG. Thigh1-Thigh2 swing is 0.00° in every stage. Two bodies that
  only twist about a shared axis are mutually pivoted, so Thigh1 is skipped in the strict pass and `DEF-COR-Shin_Top`
  (0.039 %) becomes Thigh2's parent. Thigh2 also carries 3.66 % of the surface, above the 3 % twist limit. Shin2: the guess
  holds (swing 8.7° in the all-bones stage). "COR bones have no parent in the rig": only `COR-Shin_Top` is parentless.
- Jaw swallowed as a helper of `DEF-Head`: VERIFIED. The jaw's pivot is not fixed in `DEF-Head` (1.7-1.9 % h): DEF-Head is a
  stretch-to/damped-track bone, not the skull. Lower-face group without measured parent, attached to the Neck: VERIFIED
  (Tongue1 residual 1.3 % in jaw, 2.5-3.0 % in head).
- Face split into about 100 joints: VERIFIED (DEF-Head subtree 104 joints). New finding on the cause: face-grid neighbours share
  endpoints, so each face bone's pivot passes in its neighbour's frame AND in the skull's frame (residual 0.000 % for both). The
  "nearest passing body" key then always picks a tiny neighbour. The result is chains, not a fan: the fan rule cannot fire.
- "Left and right differ in the jaw group" (method failure): WRONG cause. In the rig, `DEF-Teeth_Bot_1.R/2.R` carry zero weight,
  while the .L ones carry 4.3 % and 4.7 % of the surface. The asymmetry is in the weights.
- "160 of 178 joints not rigid": WRONG, 135 of 178.
- Region errors (trunk 0.41, legs 2.4/3.3, head 4.9, jaw 2.95, arms 10.3/12.9 %), hand rotation 134°: VERIFIED.
  "Ignored bones stray 32 %": these are `IK-Leg_Stretch.L/R` (zero weight), then `CTR-COR-Thumb_2` and Properties bones.
  None carries a vertex, so the number says nothing about the mesh.

## 4. Usability and correction count: PARTLY
- Count holds in size: 131 extra + 14 missing + 11 re-parents = 156 single edits (tester 158); about 50-60 without face, hair
  and scarf (tester 50).
- What a user notices first, and the tester did not say:
  1. Turning the head leaves the mouth behind. The jaw group (11 joints) carries 9.4 % of the whole surface and hangs on the Neck.
  2. The skull (`DEF-Head_Top`, 7.6 % of the surface, the largest head body) hangs 11 joints deep under a chain
     Forehead > Brow crease > Eyelid > NoseBridge > `MSTR-Head_Upper`. The right eye and right ear hang under a hair strand.
     A solver that can bend those face joints would bend the brow to turn the head.
  3. Bending the elbow does not move the hand. The hand is driven by a straight shoulder-to-wrist bone; the forearm is a leaf.
- The whole face/skull subtree root and BOTH clavicles get their parent from the weakest fallback ("attached to nearest joint,
  no measured parent"; 12 joints in total). The clavicles end up right, but not by measurement.

## 5. Check numbers: PARTLY (the poses are not realistic for this rig's arms)
- The file has `ik_arm` = 1 and `ik_stretch_arms` = 1. The check rotates chest and clavicle while the IK hands stay in root space,
  so the arms stretch. Micro test: chest 0.35 rad about z gives shoulder-wrist length ×1.16.
- Same check, four skeletons, three rig states (worst joint position error, % of height):

| skeleton | stretch on (file) arm / fingers | stretch off arm / fingers | FK arms arm / fingers | FK: vertex p99 / max |
|---|---|---|---|---|
| frozen derived (178 j) | 12.5 / 12.9 | 8.1 / 10.3 | 29.7 / 29.9 | 28.8 / 30.5 |
| derived, hand re-hung on forearm | 12.4 / 12.9 | 3.1 / 1.6 | 3.3 / 1.6 | 6.4 / 8.9 |
| reviewer truth as rigid tree (53 j) | 12.8 / 13.0 | 2.5 / 0.4 | 0.6 / 0.4 | 6.0 / 11.9 |
| reviewer variant mass-first + fold (83 j) | 12.4 / 12.9 | - | 3.3 / 0.5 | 2.7 / 6.4 |

- Reading: the 12.9 % worst error is the rig's IK stretch under this protocol; even the hand-made tree shows it. The wrong tree
  shows when the rig does not stretch (8-10 % against 0.4-3 %); with stretch on only in hand rotation (134° against 28°).
- Truth tree in FK: arms 0.6 %, fingers 0.4 %, vertex mean 0.38 %. Its worst joints are the shin (5.9 %; COR correctives ride on
  it but move) and the head (3.4 %; face expressions on a rigid head).
- In FK mode the frozen tree is worse (30 %): the hand rides on a stretch bone that now points at the unused IK hand.

## 6. Derive leaves the rig as it was: HOLDS
- In-process snapshot before/after frozen `derive()`: 10,026 keys identical, 0 differences. Keys: pose channels and rotation
  modes of all 2166 bones, pose-bone custom properties, constraint mute/influence, driver mute/expression/validity, bone hide and
  select, bone collection visibility, object hide/select/matrix, mode, active object, frame, action/NLA.
  Evaluated pose matrices and evaluated vertices of 41,363 visible bound vertices: max difference 0.0.

## 7. Missed by the tester (not covered above)
- The derived arm tree depends on the IK/FK switch at derive time (see 3). Not reported.
- All finger evidence comes from the free/all stages, which pose DEF bones directly. The visible stage moves no finger.
- Fold rule (asked in the task), tested as a post-process on skeleton.json, no names: fold joints with area share < 0.1 % that
  are flagged not rigid (bendy/stretchy).
  - On the frozen tree: 178 → 83 joints, extra 131 → 36. Eyes, ears, skull, hair and the Thumb1 base survive.
  - But children are re-hung on the nearest kept joint: the right eye and ear stay on the hair strand, and the hand goes to the
    clavicle. Unsafe on this tree.
  - The jaw is not touched: it is a parent/helper problem, not a size problem.
  - Margin: face bones fold up to 0.089 % area, while the bendy thumb base has 0.125 %. A 1.4× gap, so the rule is fragile.
- Reviewer variant `review\variant\derive_massfirst.py` (ONE line: among bodies passing the strict pivot test, take the
  heaviest, then the nearest). One run, not a frozen result.
  - Hand under Forearm1, stretch bone ignored, skull directly under the head, eyes and ears on the skull.
  - 153 joints, wrong parents 10: 8 ring/pinky (unchanged cause), 2 head-matching artifacts of the scorer.
  - With the fold on top: 83 joints, bones right 35.5 % (tester truth) / 36.0 % (reviewer), FK check max 3.3 %, vertex p99 2.7 %.
  - Jaw group still on the neck; finger tips still missing.
  - Risk not tested: a heavy far body that passes by chance (IK hands stay fixed in root-space frames) could win elsewhere.

## Final lists
Safe to rely on:
- The frozen numbers (exactly reproduced, deterministic) and the restore (rig untouched).
- Finger-tip loss by the lone-chain rule.
- Hand under the IK stretch bone, now with a verified cause (distance tie).
- Face split into about 100 joints; jaw swallowed as helper; lower-face group on the neck.
- Region error numbers; correction count of roughly 156 / about 50-60 body.

Do not rely on:
- "160 not rigid" (135).
- "Ring/pinky cause unknown" (rig parenting plus direct DEF posing).
- "Thigh2 not twist because of swing" (mutual pivot + mass).
- Jaw L/R asymmetry as a method failure (rig weights).
- The arm error as a tree error. With stretch on it is the rig's stretch: the truth tree shows the same 12.8 %.
- The 32 % ignored-bone stray (zero-weight bones).
- The 61-joint truth as neutral (metacarpals counted as finger joints).

## 8. What this rig teaches
- On a production rig, the rigid-pivot test is too permissive, not too strict. Many bodies pass for the same child at once:
  - a stretch-to mechanism bone ends exactly at the wrist;
  - face-grid bones share endpoints with neighbours and with the skull;
  - twist halves are mutually pivoted.
- The frozen rule "nearest passing body" then decides by geometry noise (0.1 nm for the hand) or by grid adjacency (the face).
  That builds 11-deep face chains with the skull at the bottom, and the fan rule cannot fire on a chain.
- Choosing among passing bodies by weight (one-line reviewer variant) repairs the hand, skull, eyes and ears. It turns the face
  into a fan that a size-and-bendiness fold can remove (178 → 83 joints).
- The rigid skeleton itself is not the limit for this body: the hand-made 53-joint tree carries arms to 0.6 % and fingers to 0.4 % when the rig does not stretch;
  - what no rigid tree can carry is the rig's own IK stretch, the moving correctives and the face expressions.
- The derived tree also depends on rig switch state (IK/FK) at derive time, which no dev rig showed.
