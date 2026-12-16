# Test characters (#7173)

Five characters that every animation and rigging prototype can be tested on, so results can be compared. Each comes twice: rigged with Rigify, and unrigged.

![The five characters](characters.png)

| Character | Files in [`files/`](files/) | Meshes | Faces | Bones / deform bones | MB rigged / unrigged | Mesh licence |
|---|---|---:|---:|---:|---:|---|
| Light biped | `biped_light__rigify.blend`, `biped_light__unrigged.blend` | 1 | 664 | 222 / 35 | 0.19 / 0.05 | our own, CC0 |
| Heavy biped, with clothes and fingers | `biped_heavy__rigify.blend`, `biped_heavy__unrigged.blend` | 5 | 6,288 | 410 / 73 | 0.53 / 0.21 | our own, CC0 |
| Dog | `quad_dog__rigify.blend`, `quad_dog__unrigged.blend` | 1 | 588 | 283 / 46 | 0.21 / 0.04 | our own, CC0 |
| Realistic head bust, with face controls | `head_animation_realistic__rigify.blend`, `head_animation_realistic__unrigged.blend` | 5 | 5,122 | 314 / 91 | 1.09 / 0.91 | Blender Studio human base meshes, CC0 |
| Stylised head bust, with face controls | `head_stylized__rigify.blend`, `head_stylized__unrigged.blend` | 3 | 5,798 | 314 / 91 | 0.58 / 0.39 | Blender Studio human base meshes, CC0 |

Still to come, modelled and rigged by the maintainer: a cube, a sphere and a machine with hinges and a piston.

## Licences

- **Meshes: CC0.** The bipeds and the dog were modelled for this purpose and released as CC0 by their maker. The two heads come from the Blender Studio human base meshes, which are CC0.
- **Rigs:** generated with Rigify. Each rigged file holds the script Rigify writes for its rig panel, which falls under the GPL like Rigify itself.

## Good to know

- The files live in the research folder and not in `assets_bfa`, because everything in `assets_bfa` is installed for every user.
- Opening a rigged file asks whether its script may run. It holds the Rigify panel and its snap and bake buttons; the controls move the character without it.
- Blender may say the file was written by a newer version. That is expected.
- The bipeds have no face. Use the head busts for face work.

## What was cleaned and checked

Taken from the larger local test file described in [`CHARACTERS.md`](CHARACTERS.md), then:

- Removed: control shapes of other rigs, shapes and stored settings of other add-ons, old copies of the Rigify script, and the window layout with its folder paths.
- Each character was moved to the middle of the scene.
- Checked with `tools/utils/bforartists_vanilla_render_check.py`: all 10 files give the same meshes and the same picture in Bforartists 5.3.0 and in a plain Blender 5.4.0 Alpha. Before the move to the middle they also matched the originals; the move shifts every point equally (within 0.01 mm).
