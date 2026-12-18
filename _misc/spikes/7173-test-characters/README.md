# Test characters (#7173)

Eighteen characters and body parts that every animation and rigging prototype can be tested on, so results can be compared. Each comes rigged with Rigify, and all but the two realistic bodies also unrigged.

![The eighteen characters and body parts, not to one scale](characters.png)

| Character | Files in [`files/`](files/) | Meshes | Faces | Bones / deform bones | MB rigged / unrigged | Mesh licence |
|---|---|---:|---:|---:|---:|---|
| Light biped | `biped_light__rigify.blend`, `biped_light__unrigged.blend` | 1 | 664 | 222 / 35 | 0.19 / 0.05 | our own, CC0 |
| Heavy biped, with clothes and fingers | `biped_heavy__rigify.blend`, `biped_heavy__unrigged.blend` | 5 | 6,288 | 410 / 73 | 0.53 / 0.21 | our own, CC0 |
| Biped with a tail | `biped_tail__rigify.blend`, `biped_tail__unrigged.blend` | 1 | 760 | 245 / 40 | 0.20 / 0.05 | our own, CC0 |
| Dog | `quad_dog__rigify.blend`, `quad_dog__unrigged.blend` | 1 | 588 | 283 / 46 | 0.21 / 0.04 | our own, CC0 |
| Horse | `quad_horse__rigify.blend`, `quad_horse__unrigged.blend` | 1 | 688 | 283 / 46 | 0.21 / 0.05 | our own, CC0 |
| Dragon, four legs and two wings | `wing_dragon__rigify.blend`, `wing_dragon__unrigged.blend` | 1 | 1,616 | 377 / 68 | 0.29 / 0.07 | our own, CC0 |
| Bird | `wing_bird__rigify.blend`, `wing_bird__unrigged.blend` | 1 | 730 | 203 / 36 | 0.18 / 0.05 | our own, CC0 |
| Single leg | `leg_single__rigify.blend`, `leg_single__unrigged.blend` | 1 | 136 | 49 / 6 | 0.10 / 0.03 | our own, CC0 |
| Pair of legs with hips | `leg_pair__rigify.blend`, `leg_pair__unrigged.blend` | 1 | 288 | 100 / 13 | 0.12 / 0.04 | our own, CC0 |
| Animal leg (digitigrade) | `leg_digitigrade__rigify.blend`, `leg_digitigrade__unrigged.blend` | 1 | 144 | 52 / 7 | 0.10 / 0.03 | our own, CC0 |
| Stylised female body, with face, fingers and toes | `body_female_stylized__rigify.blend`, `body_female_stylized__unrigged.blend` | 3 | 14,164 | 706 / 160 | 1.20 / 0.65 | Blender Studio human base meshes, CC0 |
| Stylised male body, with face, fingers and toes | `body_male_stylized__rigify.blend`, `body_male_stylized__unrigged.blend` | 3 | 14,164 | 706 / 160 | 1.21 / 0.67 | Blender Studio human base meshes, CC0 |
| Realistic female body, production weight | `body_female_realistic__rigify.blend` | 3 | 11,678, about 680,000 with its sculpt detail | 706 / 160 | 13.10 / not included | Blender Studio human base meshes, CC0 |
| Realistic male body, production weight | `body_male_realistic__rigify.blend` | 3 | 11,678, about 680,000 with its sculpt detail | 706 / 160 | 13.09 / not included | Blender Studio human base meshes, CC0 |
| Realistic head bust, with face controls | `head_animation_realistic__rigify.blend`, `head_animation_realistic__unrigged.blend` | 5 | 5,122 | 314 / 91 | 1.09 / 0.91 | Blender Studio human base meshes, CC0 |
| Stylised head bust, with face controls | `head_stylized__rigify.blend`, `head_stylized__unrigged.blend` | 3 | 5,798 | 314 / 91 | 0.58 / 0.39 | Blender Studio human base meshes, CC0 |
| Realistic hand | `hand_realistic__rigify.blend`, `hand_realistic__unrigged.blend` | 1 | 820 | 101 / 21 | 0.33 / 0.26 | Blender Studio human base meshes, CC0 |
| Realistic foot | `foot_realistic__rigify.blend`, `foot_realistic__unrigged.blend` | 1 | 1,481 | 52 / 12 | 0.49 / 0.43 | Blender Studio human base meshes, CC0 |

Still to come, modelled and rigged by the maintainer: a cube, a sphere and a machine with hinges and a piston.

## Licences

- **Meshes: CC0.** The bipeds, the dog, the horse, the dragon, the bird and the three legs were modelled for this purpose and released as CC0 by their maker. The four bodies, the two heads, the hand and the foot come from the Blender Studio human base meshes, which are CC0.
- **Rigs:** generated with Rigify. Each rigged file holds the script Rigify writes for its rig panel, which falls under the GPL like Rigify itself.

## Good to know

- The files live in the research folder and not in `assets_bfa`, because everything in `assets_bfa` is installed for every user.
- Opening a rigged file asks whether its script may run. It holds the Rigify panel and its snap and bake buttons; the controls move the character without it.
- Blender may say the file was written by a newer version. That is expected.
- **Start small.** The single leg and the pair of legs are the quickest files to try a solver or a rig part on.
- The three bipeds have no face. Use the head busts for face work, and the bodies for a face on a full character.
- **The realistic bodies are the stress test.** Their Multires modifier has 3 levels, all on; lower its viewport level for a lighter character. They are large files (13 MB each), so the unrigged copies are left out: the rigged files hold the same mesh.

## What was cleaned and checked

Taken from the larger local test file described in [`CHARACTERS.md`](CHARACTERS.md), then:

- Removed: control shapes of other rigs, shapes and stored settings of other add-ons, old copies of the Rigify script, and the window layout with its folder paths.
- Each character was moved to the middle of the scene.
- Checked with `tools/utils/bforartists_vanilla_render_check.py`: all 34 files give the same meshes and the same picture in Bforartists 5.3.0 and in a plain Blender 5.4.0 Alpha. The cleanup changed no mesh, at rest or with the controls moved; the move to the middle shifts every point equally (within 0.02 mm).
