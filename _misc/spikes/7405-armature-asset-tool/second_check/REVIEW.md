# 🔎 Second check: the Armature Asset tool joined with the 3D drop fixes (#7405)

"Measured" means run for this second check. "Live" is a real window with simulated mouse and keys. "Delivered" is the add-on as first round, "patched" is `code_patched/`.

## 1. ✅ Verdict
**Ready for hands-on with the second check patch. Without it: not ready.** The join itself is sound: no fix was lost, all delivered tests repeat, and quitting, opening and closing ask before waiting work is lost. As delivered, four things go wrong in ordinary use:
1. Build, Ctrl+Z, Ctrl+Z: the second press removes **every** waiting asset.
2. A right arm or leg is often called Arm.L or Leg.L.
3. Remove undoes work the artist did after the Build.
4. A character of 2 to 4 meshes that already follows another armature is bound a second time.

The Remove part of the patch is not small (about 170 lines in `restore.py`) and deserves a reading of its own.

## 2. 📊 Holds
| Claim | Report | Here, delivered | Here, patched |
|---|---|---|---|
| Live: 3D body / flat / hand-made / this round | 26, 18, 25, 19, both backends | same, both | same, both |
| Live: second check's sets, OpenGL | 11, 19, 8, 1, 7 | same (3 error texts in the first, see defect 8) | same, no error text |
| Header pixels, scale 1.0 | 14 / 14 | 14 / 14, both | script not changed |
| Headless: data path, saved and undone, side names, scale, older rigs | 34, 26, 13, 12, 2 | same | same |
| Earlier results: 41 files 3D, 5 flat | 0 differ | 0 differ | 0 differ |
| Plain program opens the built rigs | 21 files, 0.0 mm | 21 files, 0.0 mm | not repeated: the 21 rigs are identical |
| Drop sweep | 6774 rows, 0 errors | 48 characters, both halves, 2003 rows: 2003 identical, 0 errors | joints and judgement identical in all rows; weights differ in 11, see section 6 |

- **Sweep shares** on those 48 characters, tune / hold: wrist 50 / 57 % (9 % and 12 %), 35 / 45 % (strict 5 %); hand tip 45 / 45 % and 15 / 21 %; wrong limb 12 / 8 %. The report's own table was worked out again from its result file and is right.
- **The join**, compared three ways: every line the drop round added is present or replaced by its equivalent. One undo and restore mechanism, not two.
- **Never lost** (live, both backends, on the patched copy; the patch does not touch this part): new file, open another file, quit and the window's own close button all ask, and after Esc everything is still there. Esc in a drag puts the handle back. An unrelated object moved before stays where it was through undo and redo.
- **Without the add-on**, in this program and in the plain one: a file with waiting assets opens clean. What is stored is one text property of about 10 kB on the armature. Nothing extra is visible but the starter bone.
- **Heavy scene** (patched, 4.5 million vertices): Build 0.14 s, undo 0.01 s, memory between 2.7 and 3.0 GB before, after and after undo.
- **Sidebar:** closed by the artist it stays closed; it does not take the tab a second time.
- **Handle under the strip:** can be dragged (one case, scale 1.0, header at the bottom; in the other wide cases the strip moved away by itself). A single click never switches, a double click does (wide view, scale 1.0 and 1.25). In the narrow view the test's handles lay under the sidebar, so dragging and double click there are not proven.
- **Binding is safe** on one mesh with same-named groups, shape keys, Multires or an own armature. A shared mesh is not bound; a Mirror modifier is refused with a sentence.

### 🔗 Binding by default, the number that was missing
One drop per fresh armature on all 159 characters, 535 arm and leg drops, 0 errors. Of 275 right drops (9 % / 12 %):

| After Build | Drops |
|---|---|
| Bones only | **7** (the earlier figure was 65 of 140) |
| At least 80 % of the limb follows | 237 |
| 30 to 80 % follows | 16 |
| Less than 30 % follows | 15 |

12 of them take more than 10 % of another limb, none take the head. Of all 519 built drops, right or wrong, 89 take another limb and 55 the head: a wrong joint now also binds wrongly.

**Loose pieces** on right drops: 2813 went to the limb they belong to, 211 to another limb, 0 to the head, 2299 lie in no clear region. Most wrong ones are on c118 (107), c109 and c103.

## 3. ✏️ Changes: claims to correct
1. *"1080 matrices, 4 differ"*: it is **4 of 21 rigs**, with 177 matrices. Three legs were dropped with the pointer on an arm: before they stood upright in the middle of the body, now they lie along that arm. Better, but still not a leg. The fourth has the same joints and is now bound.
2. *"Ctrl+Z of a Build brings them back"*: true for the first press only (defect 1).
3. *"Removing assets takes their bones ... with them"* and `README.md` *"puts meshes, parents ... back"*: it also took the artist's later work (defect 3).
4. *"`intree/space_view3d.diff` has one more marked hunk set"*: true, but it is made for the main branch. On the research branch **2 of 5 hunks fail**, because an earlier set of hooks is already there. It needs a merge by hand.
5. `TRY_ME.md`, c127 *"legs land a little off"*: by mouse the left leg is within 4 % of the height. Three assets by mouse took 5.0 s to build as delivered and 6.0 to 6.4 s with the patch, not about 3 s.
6. `TRY_ME.md`, c116 *"the message says to turn the view"*: the view is the front already, so the sentence misleads. The other start-line texts fit what was seen.

## 4. 🐞 Defects
| # | What the artist sees | First minute? | State |
|---|---|---|---|
| 1 | Build, Ctrl+Z, Ctrl+Z: all waiting assets gone at once (redo brings them back) | **Yes** | Patched: one press, one step |
| 2 | A right limb is named left when the model lies away from its own origin: **58 of 275** right drops, 38 of 101 characters | **Yes** | Patched: 5 of 275, one of them new (c067) |
| 3 | Remove takes back weights painted after the Build (0 of 226 kept), lets go of a prop hung on a bone, and swaps a replaced mesh back | No, but work is lost silently | Patched: 226 of 226, prop and mesh kept |
| 4 | Remove of one asset while others stay leaves vertices with no weight: 79 of 666, and in 20 of 20 random orders | Possible | Patched: 0 in 20 of 20, end state as before in 20 of 20 |
| 5 | 2 to 4 meshes that follow another armature get a second Armature modifier (c079, c093, c139); loose pieces too (c100, c103, c118) | No | Patched: none |
| 6 | Several meshes on the artist's own armature: weights of the whole mesh made anew (16609 vertices on c079) | No | Patched: only around the new bones (3090) |
| 7 | Character under an Empty: after Remove its parent is lost (9 to 15 objects) | No | Patched |
| 8 | A mesh deleted while its asset waits: error texts on every save or Build | No | Patched |
| 9 | The strip stands over the statistics after the first Build (`screens/01`) | **Yes** | Patched (`screens/02`); on a model that fills the view it then lies on the chest |
| 10 | Status bar shows handle keys during the guided steps | Yes, there | Patched |
| 11 | "Side: L.001" in the sidebar | No | Patched |
| 12 | Narrow view with the sidebar open: the strip is cut in half by it. Pointing at it opens it in **every** 3D View (`screens/04`) | When the view is split | **Open** |
| 13 | Dressed characters: only the body is bound; on c063 1 of 6 objects, on c100 8 of 15 follow | **Yes**, on such models | **Open** |
| 14 | After removing an asset built by the older add-on, empty collections and 4 properties stay; with others left, two empty collections stay | No | **Open** |

### 📋 The two earlier reviews, item by item
**Tool round, defects.** 1 to 3 and 5 to 9: fixed, their tests pass. 4 (quit loses work): fixed. 10 (hold bone left): fixed. 11 (small bodies): fixed.

**Tool round, clunky.** 1 Esc, 2 quitting, 5 guided steps' look, 7 sidebar tab, 9 Bones switch, 10 Go to, 11 Move Selected, 12 names and picture: fixed. 3 (Ctrl+Z): half fixed, whole with the patch. 6 (mirror marks): one in the bar. 8 (status bar): whole with the patch. 4 (strip): better in a wide view, **open** in a narrow one. The unused `OFFER` and the two missing licence lines are **open**.

**Drop round, defects.** 1 crash after a failed Build, 5 jumping character, 6 bones only, 8 and 9 half-changed scene, 10 Mirror sentence, 11 scale of -1 (111 of 111 vertices follow): fixed. 2 upside-down leg: not seen on any of the twelve characters. 4 freeze: gone, about 5 s per drop on c127 including the slow test gesture (3.4 s of it on every model). 3 drag path: the fix is in the code, not tested again by mouse. 7 character comes apart: **open**. The misleading "turn the view" sentence: **open**.

## 5. 📖 Code reading
- **Mirror button:** hiding the stock one is safe. The tool's toggle is the same setting, the list is empty without the add-on, and the entry goes when the add-on is switched off. It is still a hook in the interface script for one duplicate icon. **Cleaner:** drop the tool's own X Mirror toggle and let the stock button show; two hunks and an entry in `NATIVE_NEEDS.md` go away. Not patched, because it moves a control hands-on testing has just decided on.
- **Interface script:** five hunks, each marked with a reason; a failing hook does not break the header. Line endings are LF, as stored in the repository.
- **Dead code:** `OFFER` and a second `flat_anchors` in `adjust.py`. The opening text of `attach.py` still says binding is opt-in.
- `keep.py` says "never silent" when an asset cannot be stored, but only prints to the console.
- **Conventions:** licence lines in the whole add-on; missing in 9 files of `tests/` and 2 of `sweeptests/`. LF endings, no absolute paths, every operator button has an icon, no icons on labels.
- **Records:** no private model names found in any record or result file.

## 6. 🩹 Patch
`code_patch/7405b_review.diff`: 29 hunks in 9 files, marked `BFA #7405 (second check)`. Applied to the delivered add-on it gives exactly `code_patched/bfa_rigging`. The interface script is an unchanged copy.

| Check | Before | After |
|---|---|---|
| Ctrl+Z after Build, waiting assets after presses 1 to 4 (expected 2, 2, 1, 0) | 2, 0, 0, 0 | 2, 2, 1, 0 |
| Side names wrong | 58 of 275 | 5 of 275 |
| Random orders of Remove, ends short of weight on the way | 20 of 20 | 0 of 20 |
| Painted weights kept | 0 of 226 | 226 of 226 |
| Default binding table | as above | identical |
| Time on c127, headless: Build / Remove of two | 2.41 / 1.59 s | 2.70 / 1.48 s |
| Time on c127, live: Build of three | 5.0 s | 6.0 to 6.4 s |

**One side effect.** With right limbs named right, the existing rule that keeps left and right weights apart now runs on them. On 16 characters with a hand-made leg already there, the new limb's own share rose from 0.935 to 0.957 and what it takes from other limbs from 0.039 to 0.057. The worst case is c073, 0.1 % to 21 %.

## 7. ❓ Not checked
- A real mouse, tablet or double click. The tool shelf at medium and wide width.
- The start lines themselves: the twelve characters were opened by a test with the same steps, not by the launcher. `skinned`, `own` and `real` were not started from it either.
- Spines by mouse on the twelve characters: only read from the sweep results.
- A leg asset saved by the artist and dropped on a person.
- Quadrupeds from the side, painted characters live, several windows, auto-save and crash recovery.
- Header pixels at scale 1.25. Saving with waiting assets was live on both backends; opening another file only by its question.
- The research-branch merge of the interface script was tried, not made.

**A slip:** one compare run left a cache file outside the second check folder, `sweeptests/__pycache__/rejudge.cpython-311.pyc`. It is harmless and was left there, because that folder is read-only for a second check.


## 🪨 What still feels clunky
Most annoying first.
1. Legs often need placing, and clothes and separate pieces stay behind when the limb is posed.
2. The strip has no quiet place: it jumps between many spots and still ends on the model when the model fills the view.
3. Narrow view: strip, statistics, navigation gizmo, tool shelf and sidebar lie over each other.
4. After Build, long dashed lines run to a root bone that stands beside the character, under the first hand dropped.
5. The guided steps show the same buttons three times: bar, sidebar and strip.
6. "Turn the view to the front" when it is the front.
7. Cut-off labels in the sidebar: "Varia...", "Asse...", "None yet: drag one from the...".
8. The status bar says "Build / Apply" and "Flip root end" even when nothing waits.
