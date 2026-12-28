# 🎨 Icons for the two rigging tools (#7405)

## 📄 In one paragraph

For **Build Rig from Assets** and **Make Armature Asset**: **11 own interface icons** (SVG), **2 tool shelf icons**, and **4 places that use a stock icon** instead of a new one. The style is Bforartists: colour, dark outlines, some form. Bone and pencil are the stock shapes. Orange marks what is acted on or comes out, a white arrow marks movement. Nothing is wired into the program yet.

## 🖌️ For artists

Contact sheets (new next to the first pass, dark and light, zoomed 8×): `preview/sheet_16px_x8.png`, `preview/sheet_20px_x8.png`, `preview/sheet_32px_x8.png`, and all sizes without zoom in `preview/true_size.png`. Tool shelf: `tool_icons/preview_tools_32px.png`, `tool_icons/preview_tools_64px.png`. Flip Root and Mirror also show their second pass as a third picture. Earlier rounds: `pass1/`, `pass2/`. Unused variants of the last round: `alternatives/`.

### Own icons

| Icon | Meaning | Idea behind the picture |
|---|---|---|
| `rig_build_from_assets` | The build tool | A character with one leg in orange: that limb is the asset, exactly mirroring the other leg |
| `rig_make_asset` | The make tool | The whole bone, the red and white asset mark in the free corner |
| `rig_asset_build` | Build the waiting assets | The finished orange character with a green check |
| `rig_asset_remove` | Remove one asset | One orange bone and the bin |
| `rig_asset_flip_root` | Swap the root end | One bone, an orange ball at its root, a curved arrow to the other end |
| `rig_asset_flip_bend` | Bend the other way | A bent limb, its joint pushed to the other side |
| `rig_asset_mirror_other_side` | Copy to the other side | An arm bent at the elbow in white, a blue mirror line, its copy in orange |
| `rig_handle_move_selected` | Move selected handles | Two handles and one arrow |
| `rig_asset_start` | Start a new asset | Bone with a green play triangle |
| `rig_asset_edit` | Edit an asset | Bone with the stock pencil |
| `rig_asset_save` | Save the asset | Floppy disk with an orange bone |
| `ops.armature.rig_build_from_assets` | Tool shelf: build | Same picture as the interface icon |
| `ops.armature.rig_make_asset` | Tool shelf: make | Same picture as the interface icon |

### Stock icons used instead

| Place | Stock icon | File | Identifier |
|---|---|---|---|
| Tweak (drag one handle) | The Tweak tool's icon | `release/datafiles/icons/ops.generic.select.dat` (tool geometry icon, there is no SVG) | `ops.generic.select` |
| Cancel | The white X | `icons_svg/x.svg` | `X` |
| Capture Picture | The asset preview screenshot capture | `icons_svg/make_screenshot.svg` | `MAKE_SCREENSHOT` |
| Load Picture | The File › Open icon | `icons_svg/file_folder.svg` | `FILE_FOLDER` |

On an ordinary button the Tweak icon cannot be named with `icon=`: it has to be passed as `icon_value` from the tool system's icon loader (not tried). If only a named icon will do, the plain pointer `RESTRICT_SELECT_OFF` (`restrict_select_off.svg`) is the closest.

### Verdict on the redrawn icons at 16 px

- **Build from assets**: good. Reads as the armature figure with one leg being placed.
- **Make asset**: good. Bone and mark are both whole.
- **Flip Root**: good. Bone, orange root and arrow each read.
- **Mirror to Other Side**: fair. White, blue line, orange copy and the right angle at the elbow read at once; as an arm it is a simple sign (ball hand on two straight bones), not a picture of an arm. A version with a muscle turned into two blobs at 16 px.

## ⚙️ Technical

### How tool shelf icons are built

- Not SVG: flat coloured triangles in a `.dat` file (header `VCO`, then byte coordinates, then one RGBA per corner).
- Source: `release/datafiles/icons_blend/toolbar.blend`. Each icon is a root mesh named like the icon, in the `Export` collection, with child meshes as parts. Faces are stacked in Z, which gives the drawing order.
- Colour: one material per colour, read from its **RGB node**, multiplied with a face corner colour attribute (white in the icons looked at).
- Outlines and form are **geometry**: a larger dark shape behind, and darker pieces on top for the shaded side.
- Looked at: `ops.armature.extrude_move`, `extrude_cursor`, `bone.roll`, `ops.generic.select`, `select_box`, `ops.transform.translate`. The armature ones are the flat upstream style; select and move carry the Bforartists look (near black outline, white or pale cyan fill, grey underside).
- Exporter: `release/datafiles/blender_icons_geom.py`. **No change to it or to the file format is needed.**

### How these were made

- Interface icons: `local/make_svg.py` writes `svg/` and `alternatives/`. 1600 canvas, ink at least 50 units inside, thick strokes and filled paths, no metadata, text, filters or bitmaps. Most straight edges are on the 100 unit grid; scaled stock bones, pencil, circles and diagonals are not.
- Rendering: `local/render.py` with Inkscape at 16, 20 and 32 px on `#3d3d3d` and `#b3b3b3`; `local/margins.py` checks the margins.
- Tool icons: `tool_icons/make_tool_icons.py` (headless) builds the meshes, saves `tool_icons/tool_icons.blend` and runs the stock exporter on it. `tool_icons/preview_dat.py` draws the previews in software.

### Wiring them in-tree

**Interface icons**

1. Copy the SVGs to `release/datafiles/icons_svg/`.
2. Add each name to the SVG list in `source/blender/editors/datafiles/CMakeLists.txt`.
3. Add `DEF_ICON_COLOR(RIG_...)` lines to `source/blender/editors/include/UI_icons.hh`.
4. Build, then use `icon='RIG_ASSET_BUILD'` and so on.

**Tool icons**

1. Append the two root objects with their parts from `tool_icons.blend` into `toolbar.blend`, linked to `Export` (the blend is in Git LFS).
2. Run `make icons_geom` (`.\make.bat icons_geom`), or copy the two `.dat` files into `release/datafiles/icons/`.
3. Check that both names are in the geometry icon list of the same `CMakeLists.txt`.
4. Set `icon="ops.armature.rig_build_from_assets"` and `"ops.armature.rig_make_asset"` on the tools.

As long as this stays an add-on, the tool icons can be used by giving the path of the `.dat` file (without extension) as the tool icon. Interface icons would have to be loaded as images through a preview collection (PNG renders); that was not tried.

## ⚠️ Other weak spots

- **Edit** and **Remove**: the bone gets small next to the pencil or bin.
- **Build** and the **build tool** show the character in slightly different stances.
- **Tool icons** are a little larger in their frame than the stock ones, and much heavier than the thin stock armature icons beside them.
- The floppy, check and arrows are redrawn in stock colours, not copied path for path.

## ❔ Not checked

- The icons inside the running program, a real light theme, interface scales other than the rendered sizes.
- The new icons against each other in the actual header and guide layout.
