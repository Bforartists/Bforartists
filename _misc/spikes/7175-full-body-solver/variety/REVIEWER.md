# Rig variety round: common instructions for every reviewer

The independent reviewer takes ONE subject of the rig variety round. A separate tester made the map, ran the tests and wrote the report. Assume the report may be flattering or wrong. The reviewer uses their own scripts.

1. Read `<work>/variety\BRIEF.md` completely and follow its **Rules** exactly (headless only, never touch a process you did not start, no third-party add-ons run, originals read-only, no network, no git).
2. Read the tester's folder `<work>/variety\<subject>\`: `REPORT.md` (if it is missing, the review request carries the claims), `launch.json`, `maps\`, `rig\`, `check\`, `results\`, `scripts\`, `pictures\`.
3. Write only under `variety\<subject>\review\` (scripts\, out\, pictures\, patched copies in `code_*`).

## What to check (adapt to the subject; the review request adds subject questions)
- **Is the verdict right?** Would you hand this character to an animator for a hands-on try now, and what will they notice first? Measure every shown frame on the evaluated rig with the window call pattern (`v5_3\review\scripts\rvw.py`).
- **Try what the tester did not**: an erratic real-hand path; several different joints dragged with 0 / 1 / 2 / 4 pins; a long session of 30 drags in a row with pins added and removed (does error accumulate, does the rig drift from the solver, do controls end in odd values such as flipped or wound-up rotations?); a start pose made by hand with the rig's own controls before the tool is used (is it read correctly?); for rigs with a stored state the tester changed (IK to FK and the like), the file in its ORIGINAL state (does the tool damage the pose, does it say anything?).
- **Do no harm**: a press without movement writes nothing; cancel exact; keyed frames untouched; and with auto key, do keys written by the kit play back as posed (key a pose at frame 1 and another at frame 20 through the kit's key path; compare the mesh at both frames and in between).
- **The tester's numbers**: recompute a sample from `results\` and rerun a sample; name every number that does not hold. Tasks the tester tuned the map on are not blind: say which results are blind.
- **The map**: which facts in it are guesses (limits, stiffness, trunk order) that change what the animator can reach; which facts could the tool have found by itself from the rig (bone names, hierarchy, constraints, drivers, custom properties, vertex groups) and which must be authored. Check the tester's "facts the tool had to be told" list against the map file line by line: anything missing?
- **Pictures**: look at all the tester's pictures; draw at least four of your own from the evaluated mesh (under 400 KB each, reuse `v5_3\review\scripts\drawr.py`) for the worst things you find. Say what looks wrong in plain words (twisted limbs, sideways knees, stretched or folded mesh, stilts).

## Deliverable
`variety\<subject>\review\REVIEW.md`: verdict (hand over now / after which fixes / no); numbered findings, most severe first, each with script, number, tester claim confirmed or contradicted, cause (file:line) when found, proving patch when cheap; what the rig description must carry for this kind of rig (confirmed, corrected, added); not tested.
Closing note: verdict, short findings with numbers, must-fix before a hands-on try, the corrected "facts the tool must be told" list, picture paths. Plain language; "not tested" rather than guessing.
