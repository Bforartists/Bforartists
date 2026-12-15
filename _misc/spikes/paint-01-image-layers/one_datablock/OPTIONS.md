# One datablock or many? Options for paint layers in the Image Editor

10 December 2026. Research only, no source edited. Scripts and pictures are in this folder
(`one_datablock\`, `one_datablock\pictures\`). Bforartists 5.4 alpha build `daac4b00d94` and vanilla Blender 5.2.3.

## In plain words (for the artist)

Today a layered painting is one "main" picture plus one separate picture per layer, so the file's image
list grows by one entry per layer. That is why it did not feel like a Krita document. There are three
honest ways to make it feel like one thing. (1) Hide the layer pictures: give them names that start with
a dot. Blender already hides those from the image drop-downs, and we tested that: the drop-down then lists
only the main picture, saving, packing, appending and linking keep working, and plain Blender behaves
identically. They still show in the Outliner "Blender File" view and in Python, and the layers do not
become one picture, only invisible ones. (2) Put all layers inside one real image. Blender can already
hold several pictures in one image (a "multilayer" EXR), and the Blender developer Brecht Van Lommel has
a prototype branch (`texture-stack`, not merged) where an image can have layers and passes, can be
painted on, saved and packed, with a list in the Image panel. That is the real answer to "one image", but
it is not in Blender yet, and today's multilayer images cannot be painted safely (saving a painted one
destroys the other layers, see below). (3) Add our own new storage to the file format. That would be
dropped by plain Blender on its first save, so we advise against it. Recommendation: do the dot-hide now,
with a small Bforartists filter later if wanted, build the stack so that layers are looked up by name through one small
"layer store" interface, and move to upstream's multi-layer image when it ships in a Blender release.

## Recommendation (short)

1. Now: keep separate layer images, name them with a leading dot (`.Matte_01.Trees`) and add a
   Bforartists check in the two C++ places that build image pickers (see 1.2). Artists see one image in
   every picker. Size S.
2. Put every access to "the layers of this image" behind one module (Python now, C++ later), so that the
   storage can change. The data (order, opacity, blend, visibility, lock, reference, transform) stays in
   custom properties keyed by layer name, which is also what we would keep on top of upstream's
   ImageLayers.
3. When upstream's `ImageLayer`/`ImagePass` image reaches a Blender release (not on `blender/main` today,
   see 2.4), write a converter and make each paint layer one ImageLayer with a Combined pass. Do not build on the
   unmerged branch now. Do not add Bforartists-only DNA.
   Do not use multilayer EXR as storage today (2.1), and UDIM tiles are a hack (3).

## Table

Rows are the options asked for plus the upstream branch. "Paintable today" means with unmodified
current code, tested where stated.

| Option | Artist sees in Bforartists | Sees in vanilla | Survives a vanilla save | 8-bit | Paintable with today's code | Undo | Merge burden | Work |
|---|---|---|---|---|---|---|---|---|
| A. Separate datablocks (now) | Main image plus N layer images in every picker and the Outliner | Same | Yes (tested earlier, and 1.1 below: save, reload, append, link keep all) | Yes | Yes, each layer is an ordinary image | Image undo per image, stroke undo works in prototype | none | done |
| B. Separate, dot-hidden | One image in all pickers (drop-downs, node image slot); layer images only in Outliner Blender File and Python | Same (identical code, same screenshots) | Yes, nothing changes (1.1) | Yes | Yes | same as A | none (naming only) | S |
| C. Separate + Bforartists UI folding | Hidden also in the Outliner and anywhere else we choose | Fully visible | Yes | Yes | Yes | same as A | small: 2 to 4 marked hunks in `interface_template_id.cc`, `interface_utils.cc`, outliner filter | S to M |
| D. Multilayer EXR in one Image | One image, header has a layer dropdown (picture `bfa_multilayer_view.png`) | One image, same layer dropdown, still loads | Yes, if packed (loads in vanilla 5.2.3 as multilayer, tested) | No, float only | Only unpacked; packed is refused (warning "Packed MultiLayer files cannot be painted", tested). Saving a painted one overwrites the file with ONLY the shown layer (tested, 12 channels became 4) | Stroke undo works (dirty buffer) but no layer ops | none, but needs new code for save/pack/edit | XL (and blocked by upstream rewrite, 2.2) |
| E. UDIM tile = layer | One image, tiles side by side in the editor, tile list instead of layer list | One image with tiles | Yes (5 packed tile files, tested) | Yes per tile | Tiles paintable in C++ (`paint_image_2d.cc` loops `image->tiles`); not from Python | per tile exists | none | L, and a hack (3) |
| F. New Bforartists DNA | One image, true layer list | A plain image: layers lost on first vanilla save | No | yes | needs new code | new | large: every upstream Image change | XL |
| G. Wait for upstream ImageLayer | Same as now until it lands | Same as now | n/a | n/a | n/a | n/a | none | 0 now |
| H. Upstream multi-layer Image, when it lands | One image with a layer list (Image panel) and our own composite | A multi-layer image: layers visible as layers/passes, our stack data kept as custom properties but not interpreted | Yes by design: authored catalog is packed as multi-part EXR and DNA `layers` is simply ignored by older readers (code, not run) | Not for generated multi-layer (float only, 2.4); one-file-per-pass could carry 8-bit files | Yes per pass on the branch (needs the dirty-pass UI) | Yes, undo keyed by layer and pass on the branch | medium: our code sits on top, not inside | M to L after release; XL if built on the branch now |

## 1. Looks like one image while layers stay separate

### 1.1 Dot prefix: source and experiments

Where Blender hides IDs whose name starts with ".":

- ID dropdown search (`template_ID`): `source/blender/editors/interface/templates/interface_template_id.cc:122-124`
  (`U.flag & USER_HIDE_DOT_DATABLOCK`, `id->name[2] == '.'`, skipped unless the search text starts with ".").
- Property search menus over ID collections (`prop_search`, e.g. camera background `image` fields that use it):
  `source/blender/editors/interface/interface_utils.cc:489-491`, same rule.
- The preference is `Preferences.show_hidden_ids` (inverted flag, `rna_userdef.cc:8454`, default hidden,
  `DNA_userdef_types.h:1005`). In my runs the default was False in both builds: hidden.
- File > Append / Link browser and Asset Browser: dot names get `FILE_ATTR_HIDDEN`
  (`filelist_readjob_common.cc:417`) and are filtered by "Hide Dot Files"
  (`filelist_filter.cc:47`, `FILE_HIDE_DOT`, default on from `USER_HIDE_DOT`). Read in source only, I did
  not screenshot the file browser.
- NOT hidden: Outliner (no dot test anywhere in `space_outliner`, confirmed by picture), Orphan Data,
  `bpy.data.images`, the Image Editor's own sidebar, Blender File view.
- Same code in vanilla 5.2.3: the screenshots are indistinguishable in this respect.

Experiments (`demo_build.py`, `shot_setup.py`, `dot_behavior.py`, `dot_append.py`; plain bpy following
FORMAT.md, 5 layers of 512x288 float, packed):

| Check | Result (identical in Bforartists and vanilla 5.2.3) |
|---|---|
| Image Editor drop-down, dot names | lists only `Matte_01`, `Render Result`, `Viewer Node` |
| Image Editor drop-down, plain names | lists `Matte_01` plus the five layers |
| Outliner, Blender File, Images | all five `.Matte_01.*` listed, dot or not |
| Save, reload | all layers still packed, pointers intact |
| Append only `Matte_01` into an empty file | the five dot layers come along (custom-property ID pointers are followed) |
| Link only `Matte_01` | the five layers come along as linked, `is_missing` False |
| Orphan purge, flat has fake user | nothing deleted. With flat unused and no fake user: all 6 deleted. The dot gives no protection or extra risk |
| Name collision | a new `.Matte_01.Sky` becomes `.Matte_01.Sky.001`. Appending the flat into a file that already has one gives `Matte_01.001` and `.Matte_01.Sky.001` ... and the new flat points at the new copies |
| `Image.copy()` of the flat | the copy still points at the same layer images (as FORMAT.md already says: `duplicate_flat` must clone) |

Pictures (all 1920x1009 windows):
- `pictures\vanilla_dot_dropdown.png`, `pictures\vanilla_plain_dropdown.png`, `pictures\vanilla_dot_layout.png`, `pictures\vanilla_plain_layout.png`
- `pictures\bfa_dot_dropdown.png`, `pictures\bfa_plain_dropdown.png`, `pictures\bfa_dot_layout.png`, `pictures\bfa_plain_layout.png`
  (`*_layout` shows the Outliner in Blender File mode with Images expanded; `*_dropdown` is the open Image Editor picker, opened by simulated events with `--enable-event-simulate`.)

Caveat: a user who types "." in the search box, or turns `show_hidden_ids` on, sees them. The Outliner
always shows them, so an artist who looks there still sees N+1 images.

### 1.2 What Bforartists-side folding needs (C, code reading, not built)

Image pickers all funnel through the two places above, so "hide layer images of a stack" is one predicate
(image is referenced by some `bfa_paint` group) tested in the same two functions, with the same
"unless the query starts with '.'" escape. Places that draw image pickers: `space_image.py` (header
`template_ID`), the Image Texture node (`uiTemplateID`), texture paint slot/canvas image, camera
background images (`prop_search`/`template_ID`), brush clone image. A dot prefix already gets all of
these without code; a predicate would also work for non-dot names but needs a cheap "is layer" flag
(a runtime lookup by name table, or a flag set by the stack). The Outliner needs its own filter
(Blender File view builds from `outliner_tree.cc`). In vanilla everything stays visible, so folding is
a Bforartists-only comfort and the dot prefix is the part that also works in vanilla.

### 1.3 Embedded / "owned" IDs

- Real embedded IDs (node tree of a material or world, scene master collection, `ID_FLAG_EMBEDDED_DATA`,
  `DNA_ID.h:796`): the owner struct carries a DNA pointer (`material->nodetree`, `material.cc:94`), the
  type implements `owner_pointer_get` (`BKE_idtype.hh:298`, `lib_id.cc:1051,1792,2843`) and
  `foreach_id` walks it (`BKE_library_foreach_ID_embedded`, `material.cc:198`). There is no embedded Image type, and
  an owner needs a DNA field. So embedded layer images need new DNA (option F).
- PR 167202 (`blender/pr-167202`) does not use embedded IDs for the render result. It creates the Image with
  `BKE_libblock_alloc_in_lib(... LIB_ID_CREATE_NO_MAIN)` (`image.cc:2945-2952`), stores the pointer in
  `scene->runtime->render_image` / `viewer_image` (`scene.cc:145-149`, swapped on undo at `1706-1713`),
  and `Image::runtime->owner_scene` (`BKE_image.hh:79`, `BKE_image_owner_scene`, `image.cc:3013`) points back.
  It is not in Main and not written to the file at all (a runtime object, rebuilt on render), which is
  also why `bpy.data.images["Render Result"]` becomes a compatibility lookup by name.
- Applied to layers: a runtime, unsaved owner relationship cannot persist pixels. Persisting needs either
  new DNA (F), or packing the pixels into the flat's own packed file (that is exactly what multilayer EXR /
  upstream ImageLayer is, 2). Python custom properties can only point at IDs in Main, so there is no
  "owned but not in Main" trick without C++ and DNA.
  What vanilla would do with embedded layers: ignore the unknown struct member on load and drop it on save.

## 2. A real single datablock: several buffers in one Image

### 2.1 Multilayer images today (current Bforartists, same as vanilla 5.2.3)

Code: `Image.rr` (RenderResult), type `IMA_TYPE_MULTILAYER`; layer and pass chosen by
`ImageUser.layer/pass`, mapped to a buffer by `BKE_image_multilayer_index` (`image.cc:3877`), cached under
`multi_index` (`image.cc:4603-4650`, `image_get_ibuf_multilayer`). Load: `image.cc:4405-4425`.
Paint check: `paint_image_2d.cc:1681`:
`if (BKE_image_has_packedfile(s->image) && s->image->rr != nullptr) -> "Packed MultiLayer files cannot be painted"`.
Save: `image_save.cc:380-390` uses the render result; no layer-preserving path for a painted
multilayer image (below).

Experiments (`exr_make.py`, `exr_probe0.py`, `exr_pack.py`, `exr_paint_try.py`, `exr_diff.py`; OpenImageIO
3.1 is importable in the bundled Python of both builds):

| Test | Result |
|---|---|
| Build multilayer EXR with named layers (`Layer00.Combined.R` ...) | works with `OpenImageIO` |
| `images.load`, then `.size`, `.pixels` | type becomes MULTILAYER, but `size` is (0,0) and `pixels` empty: Python acquires the buffer without an ImageUser, so no layer is selected. Pixels of multilayer images are NOT reachable from Python at all, `pixels.foreach_set` cannot work (same in vanilla) |
| Image Editor | header shows a layer dropdown ("Layer00"); `ImageUser.multilayer_layer` is read-only in Python |
| `Image.pack()` | works, packs the original file bytes (1.8 MB in, 1.8 MB packed). Reload from blend: still MULTILAYER, packed, in both builds |
| Paint, unpacked file, Paint mode, simulated stroke | works: image becomes dirty (`* Image`), the stroke shows on the displayed layer (I did not check pixel values of the other layers in memory) (`pictures\bfa_multilayer_painted.png`, `pictures\vanilla_multilayer_painted.png`) |
| Paint, packed | refused with the warning above (tested) |
| Image > Save after the stroke | overwrote the file with ONE flat RGBA part: 12 channels (3 layers) became 4 (R,G,B,A), file 1.8 MB to 0.5 MB. The other layers are destroyed. Same in vanilla 5.2.3 |
| Save reload keeps edits | only for the one layer that was written (see previous row) |

So today a multilayer EXR can be displayed and brushed on, but not saved or packed as a layered file after
editing. (Not tested: re-pack of an edited multilayer through `BKE_image_memorypack`, which looks up the
cache with no `multi_index` at `image.cc:1546-1549` and probably finds nothing.)

Size and speed, 3840x2160, 10 RGBA layers (`exr4k_sizes.txt`, `pack_bench.py`). Caveat: my test layers are
mostly empty (alpha covers about one seventh), so compression is flattering.

| Storage | Size | Time |
|---|---|---|
| EXR uncompressed, half / float | 664 MB / 1327 MB | write 0.3 / 0.4 s |
| ZIP half / float | 41 MB / 151 MB | 0.6 / 1.9 s |
| PIZ half / float | 52 MB / 186 MB | 1.2 / 4.5 s |
| DWAA / DWAB (lossy) half | 14.5 / 14.4 MB | 1.7 / 2.4 s |
| `Image.pack()` of the EXR (reads the file) | 14 to 151 MB | 0.00 to 0.04 s |
| Blend with that packed EXR (save / open) | 14 to 150 MB | 0.0 to 0.1 s / 0.0 to 0.1 s |
| Ten float 4K images packed (as the prototype) | 1327 MB in memory (about 133 MB each, an uncompressed EXR) | pack 0.5 to 0.6 s total |
| Blend with those ten (save / open) | 83 MB | 0.1 to 0.3 s / 0.3 to 0.5 s |

The earlier "about 31 MB per layer" was PNG-sized layers of busier content; the real lesson here is that
packing ten generated float images keeps 1.3 GB in RAM as packed bytes. A packed multilayer EXR is a
fraction of that, but today it is read-only for painting.

Costs of this route: float only (8-bit work becomes 4x memory), no per-buffer GPU texture today, painting
needs the save/pack path rewritten per pass, undo per pass is new code, and upstream is rewriting exactly
this area (2.2 to 2.4).

### 2.2 What upstream has on `blender/main` (checked 10 Dec 2026, ref `57298eb2ef1`)

- No `ImageLayer` / `ImagePass` DNA structs (grep over `source/blender/makesdna`: none; the only
  "ImageLayer" hit is the unrelated compositor `NodeImageLayer`). `Image.rr` still exists in DNA.
- Landed: "Refactor: Images: Make a ImageCacheKey a struct instead of packed index" (Brecht Van Lommel,
  2026-11-17, `7639424a41f`, same title as the branch's `a603550f7fd`). `exrhandle` code is still there
  (38 grep hits for `exrhandle/ExrHandle/IMB_exr_open_multilayer`).
- Other main commits since 2026-08 in `image.cc`: multilayer EXR fixes (garbage collection, EEVEE
  missing layers, re-attempted loads), colour space interop, camera background refresh. Nothing user-visible
  for layers.
- Only one of the 37 commits of `brecht/texture-stack` has a same-titled twin on main (the cache-key
  struct). Task list 159191 therefore stands at: first step done, DNA, loader, tokens, save and
  operators exist only on the branch.

### 2.3 `brecht/texture-stack` (37 commits ahead of main, last 2026-10-31; read from the refs, not built)

Related branches fetched: `brecht/img-undo-changeset`, `img-refactor-gpu` (June), `img-refactor-partial-update`
(July), `tex-paint-perf`; they are separate image-system refactors that the branch assumes will land.

(a) Data structures (`DNA_image_types.h` diff):
- `ImagePass { name, chan_id (e.g. "RGBA", "XYZ", "X"), channels_num, gen_color[4], token }`
  and `ImageLayer { name, token, ListBase passes }`, in `Image.layers`. `Image.rr` is removed from DNA.
  There is no flag for byte vs float in a pass and no order, opacity, blend mode, visibility or transform.
- `ImageUser` is reorganised: `layer_name` and `pass_name` (names win) plus the old `layer`, `pass`
  indices "for backwards compatibility in blend files", `view`, `tile`; runtime fields split out.
- Saved in the blend (`image_blend_write`, `image.cc:506-575`): only when the catalog is "authored"
  (`image_has_authored_catalog`: a generated multi-layer image, or one-file-per-pass with `<LAYER>`/`<PASS>`
  tokens). For a loaded multilayer EXR the catalog is rebuilt from the file and not written.
- Generated multi-layer images: `BKE_image_add_generated_multilayer`, tiles `gen_flag |= IMA_GEN_FLOAT`
  (`image.cc` around 1700-1740): **generated passes are float only**; each pass buffer is generated on first
  acquire, filled with `gen_color`. One-file-per-pass images load ordinary files per pass (could be 8-bit PNG
  files; I did not verify that byte buffers are kept).
- Packing: generated multi-layer images pack as ONE multi-part EXR per UDIM tile
  (`image_memorypack_multilayer`, `image.cc:1907-1945`; source flips GENERATED to FILE and the catalog is
  rebuilt from the packed EXR). One-file-per-pass images pack one packed file per layer/pass/tile/view
  (`image_memorypack_multifile`). Loaded multi-part EXR passes load on demand (`85aa89ad0a8`).
- Cache: key is a struct with layer/pass/view/tile/frame (the `ImageCacheKey` refactor).

(b) Painting: the Image panel's Layers/Passes list selection IS the ImageUser layer and pass
(`4f0fbf4fdf4`): "picking a row also chooses what the image editor displays and what a paint layer paints
on". 2D paint copies `sima->iuser` per tile (`paint_image_2d.cc:1676-1680`) so it writes to the selected
pass. The branch only changes the packed check to `type == IMA_TYPE_MULTILAYER` (a packed multi-layer image
is still refused). 3D texture paint writes to the image the active node refers to and the Image Texture
node's active pass. Image undo records handles keyed by tile plus layer and pass name
(`image_undo.cc`: `uhandle_matches_iuser`), new `ED_image_undo_push_begin_with_image_users` takes a list of
users for multi-pass operations. Not run, since there is no build of the branch.

(c) Layering inside the Image: none. No order, opacity, blend, visibility or composite in `Image`.
All layering is in the shader node tree, in the experimental "Texture Layers" option
(`UserDef experimental use_texture_layers`, issue 155954): a `ShaderNodeTextureLayerStack` node (items
with mute, opacity, mask input), `Mask Stack` node, closure zones for adjustment layers; interpreted by
`NOD_texture_stack.hh`, tree view and operators in `material_texture_layers*.cc`, inlined into the shader
(`shader_nodes_inline.cc`). Lives in the material's node tree. A "Paint layer" (`MATERIAL_OT_texture_layer_add_paint`,
`material_texture_layers.cc:718`) creates one generated multi-layer image whose passes are the BSDF channels
(Base Color, Roughness, ...) plus an Image Texture node feeding the stack through its "Passes" bundle
output. So a Paint layer is a PBR channel set painted in 3D or the Image Editor. The stack produces a
shading result only, not a flattened image. It cannot be shown or painted in the Image Editor as a 2D
composite without us doing the compositing; and blend modes exist only for shading channels
(`afc3289bc36`).

(d) Old vanilla reading such a file: DNA readers skip struct members they do not know, so `Image.layers`
and the `ImageLayer`/`ImagePass` blocks are ignored. A packed generated multi-layer image is a normal packed
multi-layer EXR, which 5.2.3 loads as type MULTILAYER with the layer dropdown (tested above with an EXR
made by OIIO), but pixels of a never-packed generated image do not survive (as for any generated image).
New `ImageUser` name fields are dropped, the old `layer`/`pass` indices stay. Material trees with Texture
Layer Stack nodes would show as unknown nodes. Not tested with the real branch.

(e) Status: only the cache-key refactor is on main. No commit message names a target release. Messages
call the feature experimental ("the new experimental ones") and the DNA commit says "currently runtime
only ... planned" (later superseded by authored catalog writing). Commits are 2026-05 to 2026-10.
`brecht/texture-stack` was last touched 31 Oct 2026; I cannot say if or when it will merge.

### 2.4 Could our paint layers later BE upstream's ImageLayers?

Yes in structure, with a small cost. One document = one Image of type MULTILAYER with
`layers = [ImageLayer("Trees") -> passes [Combined RGBA], ...]`; the flat is either one more ImageLayer
named for example `Flat` (marked in our metadata as derived, not a source layer), or stays a separate normal
Image. Our order, opacity, blend, visibility, lock, reference flag and transform live in a custom-property
group on the Image keyed by layer name:
`image["bfa_paint"]["layers"]["Trees"] = {...}`; order is a name list. Upstream layer order is catalog
order, which we could reuse, with our list as authority.

Gain: one datablock; per-pass paint, undo (keyed by layer name), pack as one multi-part EXR; the Image
panel's Layers list; save with `<LAYER>` token files; no pointer lists in custom properties; no append of
five extra IDs.
Missing for us: any compositing or display of the stack in the Image Editor (we draw it on the GPU, as
planned), blend modes for 8-bit/colour work, offsets and per-layer size (a pass buffer is the image size),
8-bit passes (generated are float), reference layers, and the UI for opacity/blend (their list has none).
Also their packed-is-not-paintable check, and word clash "layer" (already noted in FINDINGS.md).
Names must be unique and stable because `ImageUser` resolves by name.
Vanilla of that future version keeps pixels and layer names, and keeps our custom properties (custom
properties of an ID always survive); it would show layers but not our order/opacity/blend, and the flat
layer would look like an ordinary layer. Vanilla of today's versions would load the packed EXR as a
multilayer image and keep the properties but cannot paint or save it layered.

Cost of building on the unmerged branch now: we would have to merge a 21 000 line branch (178 files, DNA
and image-system rewrite, touching `Image`, `ImageUser`, node system, shader inline, EEVEE and Cycles), carry
it through every weekly merge, and live with changes the author may still make (the image refactor
branches `img-*` are also separate and unmerged). Hiding separate datablocks now is S and loses nothing:
the converter below is small.

Converter between today's format and upstream's (sketch):
- Today to upstream: for each `bfa_paint.layers.Lnnn`, add an `ImageLayer` named by `name` with a Combined
  pass (RGBA, float), copy the pixel buffer (`foreach_get`) into that pass, store the settings under the
  layer name in the Image's custom properties, mark the flat as a derived layer, delete the old layer images,
  rename the flat to the document. Needs an RNA/C++ entry for "set pass pixels" since multilayer pixels are
  not reachable from Python today.
- Upstream to today: iterate layers, make one Image per layer from the pass pixels, write the group.
  The same two functions give ORA export/import a second path (already exists).
- Both are pure functions over the layer store interface in the recommendation.

## 3. UDIM tiles or sequences as layers

Experiments (`udim_probe.py`, `udim_files.py`, `van_udim.py`):

| Test | Result |
|---|---|
| `images.new(tiled=True)` plus `tiles.new(1002..1005, label)` | five tiles, labels usable ("Layer 1" ...). Tile size is (0,0) until loaded |
| `Image.pixels` | reaches tile 1001 only; the other four tiles are not reachable from Python at all, and there is no `ImageTile.pixels` |
| Generated tiles, pack, save, reload | only one packed file written and the tile-1001 pixels read back 0.0 (lost). Generated tiles do not persist |
| Five EXR tile files on disk, load as `<UDIM>` TILED image, pack | 5 packed files, one per tile (3 to 4 KB each); after save and reload: 5 tiles, 5 packed files, tile 1001 pixels correct |
| Same blend in vanilla 5.2.3 | loads: source TILED, tiles 1001..1005, 5 packed files |

Reachability in C++: `BKE_image_acquire_ibuf(image, &iuser, ...)` with `iuser.tile = n` returns that tile's
buffer (cache key includes `tile_number`, `image.cc:4925-4955` region of `image_acquire_ibuf`), and the 2D
paint code already loops all tiles (`paint_image_2d.cc` around 1685-1720, `num_tiles`), so tile painting is
a supported feature. A frame sequence is the same idea (`IMA_SRC_SEQUENCE`), not tested.

Side effects, honestly: the editor shows tiles as a UDIM grid by position (tile 1001 at 0..1, 1002 at 1..2),
not as a stack, so it needs the same custom drawing we plan anyway; tile numbers are the only identity and
cap at 10 columns per row of the grid; tile size must be equal (or not, UDIM tiles can differ but the grid
assumes UV space); any material that uses the image reads it as a UDIM texture, so the flat cannot be a
tile unless we keep it elsewhere; a layered UDIM texture needs tiles of tiles; Python cannot read or write
non-first tiles; generated tiles do not persist unless packed from files, so layers would need to be round
tripped through disk. It works for storage in one datablock that vanilla keeps, but it is a hack with
strange side effects: it is a real option only as a stopgap. I recommend against it.

## 4. Recommendation, staged

Do B now (S): dot prefix, plus optional C predicate in the two C++ pickers, and a layer-store module so the
storage can change. Do not build on `brecht/texture-stack` and do not add DNA. Track the branch and the
159191 task list; when ImageLayer DNA and generated multi-layer painting land on `blender/main` (or the
branch is promoted), write the converter and make layers real ImageLayers (H). Multilayer EXR (D) is not a
usable storage today (save destroys layers, packed cannot be painted, no Python pixels), and UDIM (E) is a
last resort.

## What I could not verify

- The file browser (Append/Link) hiding of dot names, only read in source. Asset Browser not tested.
- That `show_hidden_ids` in vanilla 5.2.3 is the same default in a user's own preferences (factory only).
- Predicate-based folding (C) and any numbers for it: design from code reading only.
- Anything on `brecht/texture-stack` behaves as described: no build of it exists, everything about it,
  including 8-bit support for file-per-pass images, paint into packed multilayer images, vanilla
  behaviour with its files, comes from reading code and commit messages.
- Packing after editing an existing multilayer EXR (`BKE_image_memorypack`), UDIM tile painting by event
  simulation, frame sequences as layers, how the editor draws five tiles, 4K load time (only pack/save/open
  were timed; a first draw needs a window), real-world compression (test layers are mostly empty).
- That upstream ships any of this in a release, and when.
