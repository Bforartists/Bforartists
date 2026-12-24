# Plan, fixed before any result of this step was seen (#7356, hybrid filter)

## Method
Weights = the repaired surface weights ("repair + centre"), filtered by the volume solve.
The volume solve: the patched candidate, core path only (no rings, cut, protect or clothes copy),
crossing warning off, nothing written to the mesh. Its result is the cleaned weights (4 bones, 0.005).

Skeleton steps: between deform bones, the parent of a bone is its nearest deform ancestor.
Self 0, parent or child 1, siblings 2, not joined 999. No distance through cubes anywhere.

Dominant bone(s) of a point: the bone(s) with the largest volume weight (ties within 1e-6).

## Two variants, no third
- A `hybrid_filter` (primary): drop a repaired bone when it is 2 or more steps from every dominant bone.
- B `hybrid_lead`: the review's replayed form. Drop it only when it is 2 or more steps away AND the
  volume gives it no weight at all.

## Details, both variants
- A point where something was dropped is made to sum to 1. Other points stay exactly as repaired.
- Fallback to the unfiltered repaired weights, and counted: less than 5 % of the repaired weight
  would remain; or the volume gives the point no weight; (a point with no repaired weight stays).
- Steps threshold 2. No tuning after results.

## Gate (before the bench)
Shapes: the extra cases (thick sleeve, crossing tubes 1/2/5 mm, pressed legs with shifted grid and
turns) and the heavy biped with the arm on the torso. Methods: today, repair + centre, volume, A, B.
The old sleeve shape has only two bones, so no bone can ever be 2 steps away: it cannot fail.
One shape is therefore added now, before any run: the same sleeve on a three bone chain
(chest, upper arm, forearm), joined to the skin at the chest end; and as control joined on the
upper arm.
Gate fails for a variant if on any sleeve shape its forearm weight on the lower sleeve (worst run)
is below 50 % while today has about 85 % there (75 % or more).
If it fails: stop, record, report. The bench is not run for a failed variant.

## Bench (only after a passed gate)
All 52 cases, decision rule literally against today and against repair + centre: a case keeps the
rule when the method is worse on none of: points without weight, dead joints, unrelated weight,
neighbour finger or toe, other leg, points to repaint, all or nothing borders (steps as in sanity.py).
The wing's repaint number is not valid and is left out.

## Stability
Light biped, male body, hand; 4 grid shifts and 3 turns; share of points that differ by more than
0.1 from the unshifted, unturned run of the same method, beside repair + centre alone.

Turns used for the stability step (fixed before its first run): 7 degrees about the vertical, 30 degrees
about the vertical, 30 degrees about a tilted axis. Shifts: (.25 .25 .25), (.5 .5 .5), (0 .5 0), (0 .25 .5).
