/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup editors
 *
 * BFA - paint layers (research prototype): public interface of image_bfa_layers.cc.
 *
 * A layered "flat" Image keeps its stack in the ID property group `bfa_paint` (FORMAT.md next to
 * `_misc/spikes/paint-01-image-layers/`), each layer being another Image. No DNA changes. This
 * header is included by the draw engine, the image paint code, undo code and image save/pack code
 * and by the Python API glue (rna_image_api.cc); the implementation (reader, CPU flatten, out of
 * date rule) is in `editors/space_image/image_bfa_layers.cc`, the layer operators are in
 * `image_bfa_layer_ops.cc`.
 * Pixel convention: float premultiplied, byte straight.
 */

#pragma once

#include <cmath> /* BFA - layer_shear_negligible */
#include <memory>
#include <string>
#include <vector>

#include "BLI_rect.hh"
#include "BLI_vector.hh"

namespace blender {

struct IDProperty;
struct Image;
struct Main;
struct ReportList;
struct ScrArea;
struct SpaceImage;
struct UndoStep;
struct UndoType;
struct bContext;
struct wmGizmoGroup;
struct wmOperator;
struct wmOperatorType;
namespace ui {
struct Layout;
}

/** Drag data of the layer tree (drag type #WM_DRAG_BFA_IMAGE_LAYER): \a index is the entry in the
 * stack of \a image. Lives here, not in WM_types.hh, to keep that upstream hunk to the enum value.
 */
struct wmDragBfaImageLayer {
  Image *image;
  int index;
};

namespace ed::image_layers {

/** One layer of a stack as stored in the group `bfa_paint` (FORMAT.md). */
struct Layer {
  /** May be null (layer image deleted): the slot stays in the stack but is skipped. */
  Image *image = nullptr;
  /** Display name (the key `name`). The datablock name of the layer image is `.<flat>.<name>` at
   * creation and never changes afterwards. */
  std::string name = "Layer";
  bool visible = true;
  bool locked = false;
  bool reference = false;
  float opacity = 1.0f;
  int blend = 0; /* IMB_BlendMode */
  /* Optional transform keys (FORMAT.md v1.1), used by the GPU drawing AND the CPU flatten, which
   * place a layer the same way: lower left corner on the flat's origin, offset in flat pixels,
   * scale and rotation about the layer centre, rotation in radians (counter-clockwise, y up). */
  float offset_x = 0.0f;
  float offset_y = 0.0f;
  float scale = 1.0f;
  /** Y scale (key `scale_y`, optional, absent = #scale). Scale is in the layer's own axes. */
  float scale_y = 1.0f;
  float rotation = 0.0f;
  /** BFA - paint layers (round 14): RUNTIME ONLY, never stored (see #layer_runtime_shear_set). The linear part of the
   * placement is M = R(rotation) * H(shear) * S(scale, scale_y) with H = [[1, shear], [0, 1]]: the layer is scaled, then
   * sheared along its own X axis (x += shear * y, pivot = the layer centre), then rotated. A Global scale of a rotated layer
   * needs it (a rectangle becomes a parallelogram); it exists between the start and the end of that transform, the end bakes
   * it into the pixels. 0 for every layer read outside such a transform. */
  float shear = 0.0f;
  /** Optional key `depth` (FORMAT.md), 0 = automatic. Stored for clients that place layers in
   * space (the Python add-on); no native code reads it. */
  float depth = 0.0f;
  /* Layer groups (FORMAT.md v1.3). A group entry has no image (null ID pointer, so an older
   * reader sees an empty slot and skips it) and is stored AFTER its children, bottom first like
   * everything else. #level is the nesting depth (0 = top level): the children of a group are the
   * entries just before it that have a level above the group's. */
  bool is_group = false;
  int level = 0;
  /** Group only: shown open in the layer tree (a display state, it never changes the picture). */
  bool expanded = true;
  /** BFA - paint layers (round 9): selected in the layer list (key `selected`, absent = false). The active layer counts as
   * selected whatever this says. A display state: not in the signature, no undo step of its own. */
  bool selected = false;
  /** Keys of the layer group this code does not know. Copies, written back by #stack_write so a
   * rewrite never drops data of a newer or foreign writer. */
  std::vector<std::shared_ptr<IDProperty>> extra;
  /** The IDProperty group `L%03d` this entry was read from, null for an entry made since. Not
   * owned. #stack_write reuses that very group (updates it in place) so that `BfaPaintLayer`
   * references held by Python or the UI keep pointing at their layer through every rewrite.
   * Copying an entry to make a NEW layer (duplicate) must null it, a group is reused only once. */
  IDProperty *src = nullptr;

  bool has_transform() const
  {
    return offset_x != 0.0f || offset_y != 0.0f || scale != 1.0f || scale_y != 1.0f || rotation != 0.0f ||
           shear != 0.0f;
  }
};

/** What a layer is drawn with once the groups above it are taken into account. */
struct EffectiveParams {
  float opacity = 1.0f;
  bool visible = true;
  bool reference = false;
  bool locked = false;
};

struct Stack {
  Vector<Layer> layers; /* Bottom first, groups included (see Layer::is_group). */
  int active = 0;
  /** Value of the key `version` as read. #stack_write sets it itself: 2 when the stack has groups
   * (an older reader without group support then refuses the image instead of damaging the
   * nesting), else 1. Readable: 1 and 2. */
  int version = 1;
  /** Value of the key `signature` as read, empty when absent. #stack_write does NOT write it back:
   * any stack change makes it wrong. Only #pack_stack stores a new one (it hashes the layer names,
   * the parameters and the packed bytes, see image_bfa_layers.cc). */
  std::string signature;
  /** Keys of the group `bfa_paint` this code does not know (see #Layer::extra). */
  std::vector<std::shared_ptr<IDProperty>> extra;

  /** Per entry (same indices as #layers): own values combined with every group above it. A group
   * passes its opacity down (multiplied into its children), its visibility, reference and lock
   * state are inherited. Groups do not blend isolated in this prototype. */
  Vector<EffectiveParams> effective_params() const;
  /** The leaf layers only (groups dropped), each with its #effective_params applied. This is what
   * the flatten and the GPU drawing blend. */
  Vector<Layer> effective_layers() const;
  /** First storage index of the node at \a index: the index itself for a layer, the first child
   * (or the group itself when empty) for a group. */
  int node_begin(int index) const;
  /** Storage index of the group that contains the entry at \a index, -1 at the top level. */
  int parent_of(int index) const;
};

/**
 * The reader of the group `bfa_paint` used by all native code (operators, CPU flatten, draw
 * engine, paint tools). Python reads it too and writes it in two places: the Layers add-on writes
 * opacity / depth while a slider is dragged, and its OpenRaster import writes a whole new group
 * (ops.py, stack.py). Returns false when the image is not layered: no group, `version` is not 1,
 * `count` outside 1..512, or the `layers` group / one `L%03d` group / its `image` pointer is
 * missing or ill-typed. A null image pointer stays as an empty slot. An ill-typed value of an
 * optional or scalar key (visible, opacity, blend, offsets, name ...) reads as its default.
 */
bool stack_read(const Image *flat, Stack &r_stack);

/**
 * The native writer: updates the group `bfa_paint` of \a flat to \a stack IN PLACE. The
 * `bfa_paint` and `layers` groups stay. Every entry that still has its source group (#Layer::src)
 * keeps that group, moved to its new position and key (`L%03d`); only the groups of removed
 * entries are freed, so `BfaPaintLayer` references to surviving layers stay valid and follow their
 * layer through reorders. Keys the code does not know are preserved. The stored `signature` is
 * dropped (the stored picture is out of date after any write).
 */
void stack_write(Image *flat, const Stack &stack);

/** Where a dragged node goes relative to a target node (display order: top of the list = top of
 * the stack, so "above" is the later storage position). */
enum class NodeDrop { Above, Below, Into };

/**
 * Move the node at \a from (a layer, or a group with its children) next to / into the node at
 * \a target. Pure stack edit: levels follow, the active index follows the active node. False
 * (stack unchanged) when the move is not allowed: onto itself, into itself or one of its children,
 * into a layer (only groups take children).
 */
bool node_move(Stack &st, int from, int target, NodeDrop where);

/**
 * #node_move as a user action: edits the stack of \a flat, marks it out of date, notifies, and
 * pushes one undo step. Used by the layer tree drop and the move operator. Reports and returns
 * false when refused.
 */
bool move_node_action(
    bContext *C, Image *flat, int from, int target, NodeDrop where, ReportList *reports);

/** BFA - paint layers (round 10): the eye (\a lock false) or the lock (true) of the entry \a index was just changed by its
 * button: when that entry is selected, copy its new state to every other selected entry (the layer tree calls this from
 * the button, so the click stays one undo step). Does nothing for an entry that is not selected. */
void selection_share_toggle(bContext *C, Image *flat, int index, bool lock);

/** BFA - paint layers (fix round 9 item 10): the Reference button of the entry \a index was just clicked. It acts on THAT layer only (no
 * other selected layer follows, unlike eye and lock): when its Reference is now OFF it is unlocked too (a pulled layer is a locked
 * reference layer; off must leave a paintable layer), turning Reference ON leaves the lock alone. Runs in the undo step of the click. */
void selection_share_reference(bContext *C, Image *flat, int index);

/** Update callback of every RNA property of the layers (rna_image_bfa_layers.cc): the stack
 * parameters changed, so the stored picture is out of date. Marks it, tags the image and requests
 * the lazy refresh. The undo step is the normal property undo of the UI button. */
void layers_property_changed(bContext *C, Image *flat);

/** BFA - paint layers (round 12): the colour settings of the painting, applied to the flat AND every layer image together
 * (the Image's own block is greyed out for a layered image, whose flat is always dirty). Only the interpretation of the
 * pixels changes, never their values, and the buffers are not freed. */
enum class ColorSetting { ColorSpace, AlphaMode, ViewAsRender };
/** Read the value of the flat: the colour space name in \a r_colorspace, the alpha mode (IMA_ALPHA_*) or View as Render (0 / 1)
 * in \a r_value. False when \a flat is not layered. */
bool color_settings_get(Image *flat, ColorSetting which, char r_colorspace[64], int &r_value);
/** Set one of them on the flat and every layer image at once (RNA setter). The change is recorded in a pending layer
 * step; #color_settings_commit pushes it (RNA update callback). False when it cannot be done now. */
bool color_settings_set(Image *flat, ColorSetting which, const char *colorspace, int value);
void color_settings_commit(bContext *C, Image *flat);

/** Index of the entry whose layer group \a group is (the IDProperty `L%03d` of \a flat), -1 if
 * none. */
int layer_index_of_group(const Image *flat, const IDProperty *group);
/** The IDProperty group of entry \a index of the stack of \a flat, null when not layered or out of
 * range. */
IDProperty *layer_group_at(const Image *flat, int index);
/** The `bfa_paint` root group of \a flat, null when it has none. */
IDProperty *stack_root(const Image *flat);

/** Set the stack `version` from what the stack contains (3 non-uniform scale, 2 groups, else 1). Call after
 * writing `scale_y` or removing it outside #stack_write (RNA setter, transform write). */
void sync_stack_version(Image *flat);

/** The "Auto Apply" option of the layer transform tools, stored per image as the key `auto_apply` of the
 * `bfa_paint` group (unknown keys survive the native writer; absent = off). */
/** Orientation of the layer transform tools: false = Local (the layer's own axes, default), true = Global (canvas axes). */
bool orientation_global_get(const Image *flat);
void orientation_global_set(Image *flat, bool global);

bool auto_apply_get(const Image *flat);
void auto_apply_set(Image *flat, bool value);

/** The three pieces of the "Layered" checkbox of Image > New (IMAGE_OT_new): define the property,
 * draw it in the dialog, and after the image was created make it layered when it is set. They keep
 * the hunks in image_ops.cc to one call each. */
void new_image_define_layered(wmOperatorType *ot);
void new_image_draw_layered(ui::Layout &layout, wmOperator *op);
void new_image_apply_layered(Main *bmain, wmOperator *op, Image *ima);

/** After Image > New with "Layered": give the new generated image a background layer generated
 * like it and an empty layer above. No undo step of its own (the New Image step covers it). */
bool make_new_image_layered(Main *bmain, Image *flat);

/** True when layer image has the same size and byte/float type as the flat image. */
bool layer_compatible(Image *flat, Image *layer);

/** True when both images hold the same kind of buffer (byte or float), whatever their size: the
 * condition under which #resample_layer_to_canvas can make a layer paintable. */
bool layer_same_type(Image *flat, Image *layer);

/**
 * Resample \a layer (its image placed by its offset, scale and rotation, exactly like the flatten
 * and the GPU drawing place it) into the pixels of \a target, which must have the size and the
 * byte/float type of \a flat. A pixel the layer does not cover becomes transparent, content
 * outside the canvas is cropped. Opacity, blend mode and visibility of \a layer are not applied.
 * \a target may be the image of \a layer. Returns false with \a r_error and leaves \a target
 * untouched when it cannot be done. BFA - paint layers (fix round 9 item 5): with \a origin (the canvas pixel that is the
 * lower left corner of \a target) \a target may have ANY size (the rectangle origin .. origin + size of the canvas plane is
 * resampled); null = the canvas, the size must match as before.
 */
bool resample_layer_to_canvas(Image *flat,
                              const Layer &layer,
                              Image *target,
                              const char **r_error,
                              const int origin[2] = nullptr);

/** BFA - paint layers (fix round 9 items 4 + 5): the largest displacement, in pixels, that the runtime shear of a layer may cause
 * at any corner of the layer and still count as "no shear". One constant for the transform tool (Global scale of the Scale
 * tool, transform_convert_bfa_image_layer.cc) and the cage (image_bfa_layer_gizmo.cc), so both decide alike whether a layer
 * is baked. The shear H = [[1, shear], [0, 1]] moves a corner at height +-sy * h / 2 by shear * sy * h / 2, which is what
 * #layer_shear_negligible tests. 0.05 px is far below what the eye (or a 1.0 zoom of the editor) can show, and an order of
 * magnitude above float noise of a decomposition (about 1e-3 px for 4k layers, measured); the old 2e-3 px baked layers for
 * the rounding of a nearly square result (a rotation of 1.7e-5 rad scaled by 2 along the canvas X). */
constexpr float LAYER_SKEW_TOLERANCE_PX = 0.05f;
inline bool layer_shear_negligible(const float shear, const float scale_y, const float layer_h)
{
  return std::abs(shear) * scale_y * layer_h * 0.5f < LAYER_SKEW_TOLERANCE_PX;
}

/** True when \a image carries a readable layer stack: `bfa_paint` with a known `version`, a
 * `count` in range and the `layers` group holding the first and the last entry. No allocation,
 * cheap enough for draw code (icons, Outliner). A stack with damaged entries can still fail
 * #stack_read. */
bool is_layered(const Image *image);

/** Per layer reads straight from the layer's own IDProperty group (no stack read, no allocation),
 * for the RNA properties. The values are the stored ones, a malformed nesting is not repaired
 * here. */
int layer_level_of_group(const IDProperty *group);
bool layer_is_group(const IDProperty *group);

/** Blend modes this code does not implement composite as Mix, see image_bfa_layers.cc. */
bool composites_as_mix(int blend_mode);

/**
 * Image strokes and fills go to. \a flat itself when it is not layered, the active layer image
 * when it is layered and the layer can be painted. Returns null and sets \a r_error (a static
 * message) when the image is layered but the active layer cannot be painted (locked, hidden,
 * reference, missing, incompatible): the flat image of a layered image is never painted.
 */
Image *paint_target(Image *flat, const char **r_error);

/**
 * Re-blend the stack into the flat ImBuf. \a rect is in pixels, null = whole image.
 * Leaves the flat untouched and returns false (with \a r_error) when it is not layered or a
 * visible, non-reference layer cannot be read. Does not tag the depsgraph (callers do, once).
 * A whole image flatten also records the runtime signature (not the stored one, see #pack_stack).
 */
bool flatten(Image *flat, const rcti *rect, const char **r_error = nullptr);

/**
 * Merge \a top into \a low (the layer below it): writes the blend of the two, with each layer's
 * opacity and blend mode, into the pixels of low's image. Uses the same blend code as #flatten,
 * so the result is what the flat picture showed for these two layers. Both layers must be
 * compatible with \a flat and have no transform. The caller sets low's opacity/blend to Mix and
 * removes \a top. Returns false with \a r_error when a buffer cannot be read.
 */
bool merge_layers(Image *flat, const Layer &low, const Layer &top, const char **r_error);

/** Flatten every layered image (other than \a exclude) that uses \a layer as a layer. */
void flatten_users(Main *bmain, Image *layer, Image *exclude, const rcti *rect);

/**
 * Refresh (whole image) every layered image that is out of date, see #is_out_of_date. Returns the
 * number of images re-blended. A flat that cannot be flattened stays out of date and is reported
 * once per stack state (to \a reports when given, else to stderr).
 */
int reflatten_all(Main *bmain, ReportList *reports = nullptr);

/**
 * Before a file is written: refresh the flats, then memory-pack the flat and every layer image
 * that has no file of its own (generated) or that is packed but changed, so the file keeps the
 * pixels. Without the add-on this is the only thing that makes a saved file complete.
 */
void prepare_for_save(Main *bmain);

/**
 * #prepare_for_save for one layered image: refresh the flat, pack it and its layer images as
 * above, then store the signature that tells a later load that the packed flat belongs to this
 * stack and to these very packed bytes. This is the only place that writes the signature;
 * #IMAGE_OT_pack and Image.pack() pack the flat without it (such a file is re-blended on load).
 */
void pack_stack(Image *flat);

/**
 * "Out of date" rule for the stored (flat) picture: a change to the stack parameters (opacity,
 * visibility, blend, order, layer images, transforms), a change of a layer's pixels outside a
 * stroke of the editor (a Python pixel write leaves the layer's buffer dirty and replaces its full
 * update id, see PixelToken in image_bfa_layers.cc; undo, reload; 3D painting on the layer image
 * is reported by #layer_image_edited), a write into the flat's own buffer, or a memfile undo only
 * marks the flat as out of date. The editor keeps drawing the stack on the GPU. The flat is
 * refreshed (a) before the file is saved or autosaved, (b) before a render starts and before the
 * image is packed or saved as an image file, (c) lazily, a short time after the last change,
 * requested by the layer operators, the paint tools, undo and #refresh_if_stale (immediately in
 * background mode, where no timer runs).
 */

/** True when \a flat is layered and its pixels no longer match its stack (parameters or buffer).
 */
bool is_out_of_date(Image *flat);
/** Mark \a flat as out of date (forget the stack signature of its last flatten). */
void mark_out_of_date(Image *flat);
/** A layer image was painted outside the redirect of a stack (opened on its own, 3D, a tool that
 * does not know stacks): the stacks that use it become out of date and a lazy refresh is
 * requested. */
void layer_image_edited(bContext *C, Image *layer);
/** Ask for a lazy refresh (a modal operator with a timer) a short time after the last request.
 * Without a window (background mode) the refresh happens at once. Does nothing when the file has
 * no layered image. */
void request_lazy_refresh(bContext *C);
/** True when the last refresh of \a flat failed for its current stack state (reported once):
 * asking again would fail again. */
bool refresh_failed(Image *flat);
/** When any layered image is out of date, ask for a lazy refresh. Called when the Image Editor is
 * told that an image changed (a Python pixel write into a layer, a layer image deleted in the
 * Outliner): nothing else schedules the refresh for changes made outside the layer operators. */
void refresh_if_stale(bContext *C);
/**
 * After loading a file: a stored flat is trusted only when its stored signature matches the stack
 * and the packed bytes of the flat and its layers, and its pixels were saved (packed). Every other
 * flat is re-blended at once.
 */
void adopt_loaded_flats(Main *bmain);
/** Forget all session state (signatures, undo notes, queued pixels): called before a file loads.
 */
void forget_session_state();
/** Register the callbacks that refresh before saving the file, before a background render starts
 * and around file loading. */
void register_refresh_callbacks();
/** After memfile undo/redo: only mark what changed, the refresh is lazy. */
void after_memfile_undo(bContext *C, Main *bmain);

/**
 * The one call of the memfile undo decode (memfile_undo.cc): first applies the layer pixels queued
 * by the layer operation step this memfile step belongs to (the memfile read re-creates image
 * datablocks with blank buffers), then marks the layered flats that are out of date, see
 * #after_memfile_undo.
 */
void after_memfile_decode(bContext *C, Main *bmain, const UndoStep *memfile_step);

/** True while the cage gizmo of the Transform Layer tool is being dragged (image_bfa_layer_gizmo.cc):
 * the layer operators refuse then. */
bool layer_gizmo_tweaking();

/** A gizmo tweak ended (wm_gizmo_group.cc, for every gizmo group): when it was the layer cage, pushes the drag's ONE
 * undo step (confirmed and the values changed), see #layer_gizmo_complete. */
void layer_gizmo_tweak_finished(bContext *C, wmGizmoGroup *gzgroup, bool cancel);

/**
 * The active layer of the Image Editor seen by the real transform system (Move / Rotate / Scale,
 * `transform.translate / rotate / resize`) and by the 2D gizmo groups. Placement values are what
 * the RNA properties of #BfaPaintLayer read (offset in canvas pixels, scale X / Y, rotation in
 * radians), \a idp the layer's own IDProperty group (its identity, see #layer_index_of_group).
 */
/** Opaque: the stack description kept by the Edit Mode undo (image_bfa_layer_ops.cc). */
struct LayerDesc;

struct TransformTarget {
  Image *flat = nullptr;
  int index = -1;
  IDProperty *idp = nullptr;
  float layer_size[2] = {1.0f, 1.0f};
  float canvas_size[2] = {1.0f, 1.0f};
  float offset[2] = {0.0f, 0.0f};
  float scale[2] = {1.0f, 1.0f};
  float rotation = 0.0f;
  /** BFA - paint layers (round 14): the runtime shear of the layer (see #Layer::shear), 0 when the target is read. */
  float shear = 0.0f;
  /** The stack description (`bfa_paint` group) of the flat when the target was read: the "before" of the
   * layer undo step (see #layer_transform_complete). */
  std::shared_ptr<LayerDesc> desc_before;
};

/** Is the Image Editor of \a C in View or Paint mode with a layered image: the transform system
 * then works on the layer, never on UVs. False in UV and Mask mode and for plain images. */
bool layer_transform_context(const bContext *C);

/** View or Paint mode of a layered image: the 2D cursor may be placed (Alt+RMB, `image.bfa_cursor_set`) to be the
 * pivot and the target of the snap operators. In Paint mode the Image Paint keymap comes first, so a stencil brush
 * keeps its Alt+RMB and the cursor is then placed through the 2D Cursor panel or the Layer menu. */
bool layer_cursor_context(const bContext *C);

/** The 2D gizmo groups (transform_gizmo_2d.cc) for the active layer: poll (also obeys the header's gizmo
 * toggle), pivot and bounds in UV units (fractions of the canvas). */
bool layer_gizmo2d_poll(const bContext *C);
bool layer_gizmo2d_pivot(const bContext *C, float r_pivot[2]);
bool layer_gizmo2d_bounds(const bContext *C, float r_min[2], float r_max[2]);
/** True when the layer tools use the layer's own axes (the image's orientation is Local) in the Image Editor of \a C. */
bool layer_orientation_local(const bContext *C);
/** Rotation of the active layer in radians when the orientation is Local (the 2D gizmos follow it), else 0. */
float layer_gizmo2d_rotation(const bContext *C);
/** BFA - paint layers (round 8): the rotation of the target layer whatever the orientation setting says. Scaling always
 * acts along the layer's own axes, so the scale handles and the X / Y scale constraints use this. */
float layer_own_rotation(const bContext *C);

/** The layer a transform would move. False (with \a r_reason) when it must not be transformed:
 * a group, a locked or hidden layer (also through its groups), no image. \a with_desc also reads the stack description
 * (#TransformTarget::desc_before), needed only when a transform or a cage drag starts. */
bool layer_transform_target(const bContext *C,
                            TransformTarget &r_target,
                            const char **r_reason,
                            bool with_desc = false);

/** BFA - paint layers (round 11, step 3b): the layers a transform moves together. With one entry in the selected set (the active
 * layer alone, not a group) this is #layer_transform_target, bit for bit. With several: every visible, unlocked layer of the
 * selected set (a selected group gives its layers), all sharing one stack description for the undo step. False (with
 * \a r_reason) when there is none. */
bool layer_transform_targets(const bContext *C,
                             Vector<TransformTarget> &r_targets,
                             const char **r_reason,
                             bool with_desc = false);

/** The several-layer form of #layer_transform_complete: ONE step for all \a targets (Auto Apply applies every one of them
 * that has a transform, in the same step). */
void layer_transform_complete_multi(bContext *C, const char *name, const Vector<TransformTarget> &targets);

/** The cage drag of several layers ended (confirm): the same one step as #layer_gizmo_complete, for all \a targets. */
void layer_gizmo_complete_multi(bContext *C, const char *name, const Vector<TransformTarget> &targets);

/** Centre of the bounding box of the placed layers and the box itself (canvas pixels), for the gizmos. */
bool layer_targets_bounds(const Vector<TransformTarget> &targets, float r_min[2], float r_max[2]);

/** Corners of the placed layer in canvas pixels (lower left first, counter clockwise). */
void layer_transform_corners(const TransformTarget &target, float r_corners[4][2]);

/** Write placement values to the target layer (RNA, found again by identity) and tag the stored
 * picture out of date. Does nothing when the layer is gone. No undo step. */
void layer_transform_write(bContext *C,
                           const TransformTarget &target,
                           const float offset[2],
                           const float scale[2],
                           float rotation,
                           float shear);

/** BFA - paint layers (round 14): the RUNTIME shear table. Only a Global scale in progress puts a value here (keyed by the
 * layer's IDProperty group); #stack_read copies it into #Layer::shear; nothing writes it into the file; the end of the
 * transform bakes it (#layer_transform_complete) and clears the table, a cancel clears it too. 0 removes the entry. */
void layer_runtime_shear_set(const IDProperty *group, float shear);
float layer_runtime_shear_get(const IDProperty *group);
bool layer_runtime_shear_any();
void layer_runtime_shear_clear();

/** A Global scale that fits no stored placement is running: the transform header says it will be applied to the pixels. */
inline bool layer_transform_skew_active()
{
  return layer_runtime_shear_any();
}

/** BFA - paint layers (round 14): the linear part of a placement, M = R(rotation) * H(shear) * S(scale) as a 2x2 matrix in
 * column major order `m[col][row]`, and its exact decomposition back (QR: rotation from the first column, then shear and
 * the Y scale from the second). \a prev_rotation picks the 2 pi multiple closest to the old value so a value never jumps.
 * #placement_decompose returns false for a mirroring (det <= 0) or a degenerate matrix: the callers keep the old state. */
void placement_matrix(float rotation, float shear, const float scale[2], float r_m[2][2]);
bool placement_decompose(const float m[2][2], float prev_rotation, float &r_rotation, float &r_shear, float r_scale[2]);

/** While true the layer operators refuse ("Finish the transform first"): set by the transform
 * conversion for the whole length of a Move / Rotate / Scale. */
void layer_transform_running_set(bool running);

/** Image Editor refresh: a layer tool stays active after the editor switched to a plain image: back to the default tool. */
void tool_fallback_if_not_layered(const bContext *C, ScrArea *area);

/** Called when a transform operator starts (transform_ops.cc): remembers whether this operator will make a generic undo
 * push when it ends (it has OPTYPE_UNDO and is no part of a macro), see #layer_transform_complete. */
void layer_transform_operator_note(const wmOperator *op);

/** A transform of the active layer is confirmed: pushes ONE complete layer step (description before / after, pixels
 * when Auto Apply resampled). When the finishing operator will make its own generic undo push (top level, has undo,
 * no macro: `wm->op_undo_depth <= 1`) the layer step is marked `skip` and has no follower, that push, named like the
 * operator, is the visible step. Otherwise (`undo=False`, nested, macro) the layer step gets its own visible follower
 * ("Move Layer"): a skipped step at the top of the stack is invalid in the main loop. Never on cancel. */
void layer_transform_complete(bContext *C, const char *name, const TransformTarget &target);

/** The "Auto Apply" option for the image shown in the Image Editor of \a C (see #auto_apply_get). */
bool layer_auto_apply_enabled(const bContext *C);

/** End of a cage drag (no operator): the same complete step as #layer_transform_complete, nothing generic follows. */
void layer_gizmo_complete(bContext *C, const char *name, const TransformTarget &target);

/** Hooks of the undo system (ed_undo.cc): #undo_begin at the start of every undo / redo, #undo_end at its end. See
 * the design in image_bfa_layer_ops.cc. */
void undo_begin();
void undo_end(bContext *C);

/** Remember that a tree row was just activated by a click or a press (see #move_node_action). */
void note_row_activation();

/** Undo type of the layer operation steps (pixel snapshots), registered in #ED_undosys_type_init.
 */
void layer_ops_undosys_type(UndoType *ut);

/**
 * True (poll message set) when a layer operation or a pixel changing image operator must not run
 * now: an undo step is being built (a brush stroke or other modal tool is running), starting a
 * second one would replace it.
 */
bool undo_step_busy(bContext *C);

/**
 * Poll helper of the Image menu operators that change pixels (Invert, Flip, Rotate, Resize,
 * Reload): false with a poll message when \a image is layered, their result would be erased by the
 * next refresh of the flat picture.
 */
bool poll_not_layered(bContext *C, const Image *image);

/** Image undo: remember that \a image had \a rect restored; flushed by #flush_restored. */
void note_restored(Image *image, const rcti &rect);
/** Image undo: flatten the users of every image noted since the last flush (only that rect). */
void flush_restored(Main *bmain);

/**
 * One call for the 2D paint tools (stroke start, bucket fill, gradient): the image the tool paints
 * into.
 * \a r_flat receives the image shown in \a sima (what #ED_space_image returns); the result is that
 * image itself unless it is layered, then the active layer image. Null (with a warning in \a
 * reports when the cause is a layer that cannot be painted) when there is nothing to paint on.
 */
Image *paint_target_for_editor(SpaceImage *sima, ReportList *reports, Image **r_flat);

/**
 * Called by the 2D paint tools after they painted \a rect (pixels of \a layer): re-blend the
 * rectangle into \a flat, tag it, update other stacks using \a layer, and schedule the lazy
 * refresh.
 */
void layer_region_painted(bContext *C, Image *flat, Image *layer, const rcti &rect);

}  // namespace ed::image_layers
}  // namespace blender
