# Changes against the first record

Each entry: what changed in `CHARACTERS.md` / `characters.json`, and where in the review it comes from. "Correction N" is the review's numbered list of exact corrections; "Finding N" is its numbered finding.

## The review's 14 exact corrections

1. Summary, Rig Creator rest offsets: "disagreements" replaced by "agree once drivers are evaluated from the stored values (1.251 to 6.772 mm, notes 1.251 to 6.707 mm); without the add-on at most 0.20 mm". `characters.json`: `disagreements` emptied, `rest_offsets_notes_vs_measured` rows now carry the by-hand value and `agrees: true`. (Correction 1, Finding 1.)
2. Summary and 2.1: rule skips bones without a parent or custom shape; Rig Creator LEG Pair IK foot target moves the leg 191 mm; 7 of its 11 controls have no custom shape. Added to 2.1 with the three other moving controls. (Correction 2, Findings 5.)
3. Summary and 2.1: cause sentence for the rest offsets replaced by the bendy-bone handle explanation, with the two worked cases and the other 7 files. (Correction 3, Finding 2.)
4. Summary and section 3: values the drivers read are stored on the rig object; 21 of 250 drivers write to missing targets; IK hand and foot move nothing without the add-on; CloudRig head metarig adds 30 invalid drivers per file. Table in section 3 keeps the rig-only count and a line gives the all-data-block count. (Correction 4, Findings 1, 3.)
5. Section 1.7: the 7 Rig Creator rows moved from "real disagreements" to "agree when drivers are evaluated"; column "drivers evaluated by hand" added; the sentence about the add-on not being allowed deleted. (Correction 5.)
6. Section 2.1 cause paragraph: Rig Creator `ik_arm_L.003` text replaced; "not rig failures" removed for Rig Creator. (Correction 6.)
7. Section 2.1: "saved pose is not identity in 11 files" replaced by "10 files, 1 or 2 bones each (Auto-Rig Pro 5, Rig Creator 5, `ik_tongue.004`); clearing them changes no offset". (Correction 7, Review verdict 5.)
8. Section 3, Rig Creator custom properties: "armature data" replaced by "rig object, raw ID properties, readable without the add-on". (Correction 8.)
9. Section 4: "to the last bit I print (0.0 mm)" replaced by "bit-identical"; the list of installed builds, the development build path and its branch name removed; only the two builds used are named. (Correction 9.)
10. Section 5.1: "Blender repository" replaced by "Bforartists repository"; "vertex positions of all 22 Studio objects equal the published CC0 assets (0.0 mm)" added, "positions not compared" dropped. (Correction 10.)
11. Section 5.2 Auto-Rig Pro: "which folder ... cannot be told" replaced by the geometry result; unused `cs_*` counts given (86 to 120 per file, 772 in BIPED Heavy, 665 unmatched) and a recount rule stated (131 to 154 meshes per file, 799 in BIPED Heavy); manifest quote now includes "Royalty Free" and "CC0". The "40 to 718" figure in 1.7 replaced. (Correction 11.)
12. Section 5.2 Rig Creator: manifest called largely template text. Section 5.3: copied shapes are empties with built-in display types, no mesh data. (Correction 12.)
13. Subset (section 6): both Rig Creator biped files removed; 3.65 MB corrected to 11 files (biped rig files alone 2.48 MB). Auto-Rig Pro as an optional 3 files, 1.60 MB. `characters.json`: `subset_suggested` kept as `subset_suggested_first_pass_superseded`; `subset_core` and `subset_arp_optional` added. (Correction 13, Finding 7.)
14. Open items: "re-measure with the add-on registered (not checked)" replaced by "confirm with the add-on registered (hand evaluation reproduces the notes)". (Correction 14.)

## Other changes from the review's findings

- Summary and 2.1: every file has a control that moves the mesh more than 1 mm (79 of 79). (Finding 5.)
- Section 2.1: the rest-position claim now reads "within 0.0647 mm for every compared file"; the sentence "I did not find the exact constraint or driver" removed. (Findings 2, 8.)
- Section 3: all-data-block driver totals added (14,632; 14,572 on rigs; 1,870 invalid). Drivers in material node trees listed as not covered. (Finding 3.)
- Section 4: review rerun added (7 files, 118 arrays, poses P1 to P3, positive controls, limit for the Rig Creator file). (Finding 4.)
- Section 5.4: per-engine table (could / cannot) and the licence line numbers added. CloudRig provenance (same 2,037 F-curves) and Rig Creator provenance added. (Finding 6.)
- Section 6: "still missing for done" made a list of five items; "heavy biped" interpretation flagged for confirmation; note that `RIG_NOTES.txt` cannot ship as is (a personal name and a production remark in its second line; the line itself is not quoted). (Findings 7, 8.)
- New section 7 "How it was checked" with the list of overturned statements; section 8 "Not checked" merges both lists and drops what the review checked (Studio mesh positions, sizes, inventory, driver counts, provenance, licence quotes). (Review "Not checked", Finding 8.)
- `characters.json`: new keys `review`, `licences_per_engine`, `subset_core`, `subset_arp_optional`, `rigcreator_notes_text`, `cloudrig_head_invalid_drivers_note`; LEG Pair sanity entry carries a `review` block; `apps` lists both builds and file versions.

## Style and privacy changes (Finding 8)

- Removed local drive and user-folder paths (files are named by file name only), the work-folder line, the unzip-folder mention, the build branch name and the development build path, the list of installed Blender builds, asset author names, "the maintainer's machine", and the sentence about how the work was commissioned. The section "Files" now lists only the three deliverables.
- Terms are explained on first use (summary terms line); section order is the requested one.
- The section 2 and section 3 per-file tables, the section 1 inventory tables, the custom-property lists and the Blender comparison table are carried over unchanged from the first record, except that the two CloudRig head rows in the section 3 table show "30 (+30 on metarig)" invalid drivers.

## Not changed because the review did not touch it

First-pass figures not rerun by the review are carried as they were and listed in section 8: the pose-rule counts (55 of 79, 23 of 24), the hand and foot cross-engine figures, the custom-property name lists, the Rigify text-block sizes, the 94 Rig Creator empties and the name search for cube, sphere and machine.
