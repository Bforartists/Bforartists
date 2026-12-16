# Puppet Pose window edition v6.6 ("off frees the frame" and a Soft limits dial), and the independent review of it (tracker task #7175)

Research prototype in Python, not a Bforartists feature. This folder is the twelfth step of the window tool record in [`../README.md`](../README.md). It runs on solver kit v6.1 ([`../../kit/v6_1/`](../../kit/v6_1/FIX_REPORT_V6_1.md)) and follows window v6.5 ([`../v6_5/`](../v6_5/README.md)). The solver files in `code/solver/` are the v6.5 ones plus the soft-limits solve (marked `L1`, `RK1`, `V66`). A probe on faces and bendy bones was done in the same days with the same window; it is a separate record in [`../../face_bendy_probe/`](../../face_bendy_probe/README.md).

Three levels: [1. Overview](#1-overview), [2. For artists](#2-for-artists), [3. Technical details](#3-technical-details).

**State: tried by hand, accepted.** Tried by hand by the animator on 16 December 2026 on this version: a contact lets go on the frame it is turned off, an open contact holds to the end, a thigh or elbow past its limit gives way smoothly ("all good, I like"), dragging feels responsive. The wheel was too slow and stuck at 0.05; it now steps 0.1 (Ctrl 0.02) and reaches 0, checked in a self-quitting window (15 of 15). Not tried yet on a production character. What follows describes the state before that try. The window was driven by simulated mouse and key events (a real window, minimised, self-quitting) and measured headless (Bforartists 5.3.0 (Blender 5.4.0 Alpha core), background mode). Nobody has used v6.6 with a real mouse yet; feel, hop and look are not judged. The review calls it **ready for a hands-on once its patch is applied**, and the code in this folder is the patched state.

## 1. Overview

**What and why.** After a week of work with contacts (an "anchor" that keeps a joint in place over a frame range) two things were wrong: pressing *off* on a frame did not free that frame, so a pose made there was pulled back and showed one frame later ("it jumps"), and Live sometimes held a little less tightly than the bake ("slippy until baked"). v6.6 makes **off mean free on this frame**, closes the three causes of jumps and slip that the measurements found, gives the contact keys their own look in the Dope Sheet (they are Hold keys), and brings in the **Soft limits** dial: what the body does when you pull an arm or a leg past a joint limit. Before, the pulled limb stopped dead; on Rigify, with the other foot pinned, a pulled thigh stayed **500 mm behind the mouse, now 14 mm**. One strength from 0 to 1 (default 0.5) says how gradually the body gives way; the mouse wheel changes it during a drag.

**Where it stands.** Off-frees-frame, Hold keys and the dial work on the plain biped, Rigify, the dog, the tentacle and the octopus scene in the review's runs. The soft-limits solve takes about 60 % of the earlier time. Open: sweeping the dial while pulling can hop, a drag step in the window costs about 45 ms on Rigify, Ctrl and Alt drags and the dog's hind legs do not use soft limits.

**The review.** The merged kit as delivered was **not ready**: the wheel did nothing while the mouse was still (0.001 mm in a live window), and ending a contact on the dog made the off frame jump 206 mm. Both are patched; the patch is the code here (diffs in `review/code_patch/`).

**New finding of 16 December** (after the review): holds that are still live (not baked) were missing when the biped was rendered in the background; baked files matched plain Blender exactly. Reading of it (not tested further): a contact that only the live tool holds is not there for a background render, so bake before rendering.

## 2. For artists

**What off and on mean now** (frames along the top, held = `#`, free = `.`):

```
frame      10  11  12  13  14  15  16
on at 10    #   #   #   #   #   #   #      label 10-   (holds to the end of the animation)
off at 14   #   #   #   #   .   .   .      label 10-13 (frame 14 is the first free frame)
on 10, off 14, on again at 14
            #   #   #   #   #   #   #      two contacts, labels 10-13 and 14-
```

1. **Turning a contact off frees that same frame.** You can repose it and only what you drag moves; the frame before stays on the place. The pose you saw when you pressed is keyed there, so nothing jumps. The step from f-1 to f is a cut, like keys. If your next key is 1 to 3 frames later and more than 100 mm away, the status line says how far the joint will travel.
2. **An open contact (`12-`) holds to the end of the animation.** Before, it stopped at the last key and the frames after it snapped to the raw pose (160 to 235 mm).
3. **Contact keys are Hold keys** in the Dope Sheet: small grey keys with a hold bar. Your own pose keys stay large red. They stay Hold through bake, erase, save and load.
4. **Soft limits**, Sidebar > Puppet > Solver, 0 to 1, default 0.5. 1: the body gives way in order, the hips first, then spine, chest, head and arms last. 0: off, the old solver, the whole body follows at once. In between: a mix. **During a drag the mouse wheel changes it** (0.1 steps, Ctrl 0.02, down to 0; the status bar says so). The launcher starts with soft limits on; `-NoSoftLimits` is the old solver only.
5. **Slippy until baked** was not the order you look at frames, and not stale memory (the same pose, 0.0 mm, in every order we tried). The real causes: a contact on the root of a tentacle was not part of the tight solve (1.1 mm slip Live, 0.2 mm baked, now 0.24 mm both), and the open-contact stop above.

![The window on Rigify with the Soft limits dial at 0.5 in Sidebar > Puppet > Solver](review/pictures/rv66_soft_limits_dial_rigify_window.png)

*A real window on the Rigify biped (headless-driven). The dial is the row *Soft limits 0.50* under Solver.*

![Contact on/off keys as Hold keys in the Dope Sheet](review/pictures/v66_contact_hold_keys_dopesheet.png)

![Rigify, thigh pulled out past its limit, other foot pinned: moved body parts and miss of the held point per strength](review/pictures/l1_rigify_thigh_out_strength_0_to_1.png)

*Left panel (strength 0, the old solver): at the far end of this long pull the held point is 651 mm from the mouse. 0.5 (default): 0 mm; the hips and the spine give way.*

![Same pull on a free foot](review/pictures/l1_rigify_thigh_out_free_strength_0_to_1.png)

**Try it:** [`TRY_ME.md`](TRY_ME.md) has every launch line and switch. In short: start with `launch_user_window.ps1 -Rig rigify`, pin a foot (P), grab the other thigh on the skin and pull it out sideways; change the dial. Then `-Launch scenes\launch_tentacle_octopus.json` (Auto key on) for the contacts: P twice on a joint, End contact, repose the off frame.

**Known issues.** Sweeping the dial while pulling can hop (single steps up to about 110 mm in the 0.9 to 1.0 band on the free thigh-skin pull; with a still mouse a wheel step moves the head up to 60 mm on the plain biped, 43 mm on Rigify). A drag step costs about 45 ms in the window on Rigify (33 ms with soft limits off); the bake differs from Live by about 1 mm on bipeds. Ctrl and Alt drags and the dog's hind legs do not use soft limits. Not tried by hand.

## 3. Technical details

Everything below names the file it comes from. Fix report (builder): [`FIX_REPORT_V6_6W.md`](FIX_REPORT_V6_6W.md); review: [`review/REVIEW.md`](review/REVIEW.md).

**Causes found** (`FIX_REPORT_V6_6W.md`, table "Causes"): the End contact key was written on f+1, so f stayed held (`puppet_window.py`); an open contact got `e = max(a, last key)` (`puppet_v60.py:152`); the held-joint set of the tight solve excluded the root and the root "gave" at a miss over 1 mm (`puppet_v60_build.py:126-127, 145`). Checked and not the cause: evaluation order, solve cache, flip guard, warm start, hold tolerance.

**The soft-limits solve** (`code/solver/solve_priority.py`, `solve_puppet.py`, markers `L1`, `RK1`): one strength s in [0,1]; limits are one-sided springs on the coordinates that are over their limit, and the body is ordered in levels (pins, the drag, "the body stays put" hop by hop from the pulled limb, posture). s = 1 is the earlier priority solver, s = 0 the old solver (bit-identical in the review's 24 pulls and 84 task drags per rig). The fast solve gives the same poses to within 0.0001 mm in about 60 % of the time and is the default (`-ExactSolve` turns it off).

**What the review changed** (`review/REVIEW.md`, patch diffs in `review/code_patch/`): the wheel with a still mouse now eases in over a few frames (14 mm in the live Rigify test, 0.001 mm before); the wheel stopped at 0.05 during a drag (changed after the hands-on try: it reaches 0); `-NoSoftLimits` no longer shows a live slider, and a stale `PUPPET_SOFT_LIMITS` in the console is removed by the launcher; the tooltip no longer says "0 = hard stops"; ending a contact keys the whole visible pose on the off frame (removes a 206 mm jump on the dog and a 25 to 40 mm toe flip on the bipeds); `TRY_ME.md` rewritten.

**Measured** (headless, `tests/` and `review/out/`): contacts hold on the tentacle, both bipeds and the dog; pin slip unchanged everywhere; the octopus scene holds its contacts to 0.24 mm Live and baked, Live and bake differ by at most 0.08 mm there. Test window: 15 of 15 checks on Rigify and 23 of 23 on the octopus with the real setter (`tests/p66`, `code/win_test_v66.py`, `review/scripts/win_test_rv66.py`).

**Not tested:** a production character; other rig families beyond those named; the finding of 16 December is not in the review files (it came from a later check) and is stated here as reported.

**Folder.** `code/` holds only the files that differ from window v6.5 (`puppet_window.py`, `puppet_v60.py`, `puppet_v60_build.py`, `puppet_v61_live.py`, `win_test_v66.py`, `solver/solve_priority.py`, `solver/solve_puppet.py`); the rest of v6.5's code is unchanged. [`NOT_INCLUDED.md`](NOT_INCLUDED.md) lists what was left out, [`EDITS.md`](EDITS.md) what was changed in the copied files. Paths are placeholders as in earlier rounds (`<work>`, `<rigs>`; scripts read `PUPPET_WORK`, `PUPPET_RIGS`, `BFORARTISTS`). The launcher's native-solver parameters have no defaults and are required with `-Native 1|shadow`.
