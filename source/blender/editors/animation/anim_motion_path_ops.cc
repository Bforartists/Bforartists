/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edanimation
 *
 * BFA - Motion View: the operators of path editing. BFA-only, see ED_anim_motion_path.hh.
 *
 * They are called by the keymap of the path gizmo (#path_keymap_ensure), so they only get events
 * while the mouse is on a path point (the double click that inserts a key is in the "3D View"
 * keymap, it also works between two points and passes on everywhere else), and they can be called
 * with explicit properties (Adjust Last Operation, scripts, tests). Only a running drag or box is
 * modal, as an operator that stays on stops autosave. The one exception is the smooth brush picked
 * from a menu or the Tool Shelf: it waits for strokes until the user ends it.
 *
 * Drags are told apart by their modifiers: none moves a key or a handle (or spaces frames on a
 * dot), Ctrl slips a key in time, Alt slides it between its neighbours, Shift is the smooth brush
 * wherever on a path it starts. Where Alt is navigation (the Industry Compatible keymap, or
 * Emulate 3 Button Mouse with Alt) Ctrl+Shift slides instead. A drag on the line between two
 * points acts on the nearer one.
 *
 * While a key point or handle is moved, the axis and plane keys of the Move tool lock the move, as
 * the user's "Transform Modal Map" has them (#lock_key_pressed): the plane is Alt+X/Y/Z in the
 * Bforartists keymap and Shift+X/Y/Z in the Blender one, and remapped keys work. The same key
 * again switches from global to local and then removes the lock. The precision key of that map
 * slows the move down while it is held. The drag reads the keys itself (like Esc), the transform
 * system is not involved. Local is the orientation of the bone or object at the frame of the
 * dragged point, as cached when the drag began: all dragged keys move by the same world vector.
 *
 * Threading: main thread only. Undo: one step for a finished edit, none for a cancelled one or a
 * click that changes nothing.
 */

#include <algorithm>
#include <cfloat>
#include <cmath>
#include <string>

#include <fmt/format.h>

#include "BLI_listbase.hh"
#include "BLI_listbase_iterator.hh"
#include "BLI_math_geom_c.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_vector.hh"
#include "BLI_rect.hh"

#include "DNA_action_types.h"
#include "DNA_curve_types.h"
#include "DNA_layer_types.h"
#include "DNA_object_types.h"
#include "DNA_scene_types.h"
#include "DNA_screen_types.h"
#include "DNA_userdef_types.h"
#include "DNA_view3d_types.h"
#include "DNA_windowmanager_types.h"
#include "DNA_workspace_types.h"

#include "BKE_action.hh"
#include "BKE_context.hh"
#include "BKE_global.hh"
#include "BKE_layer.hh"
#include "BKE_lib_id.hh"
#include "BKE_library.hh"
#include "BKE_main.hh"
#include "BKE_report.hh"
#include "BKE_wm_runtime.hh"
#include "BKE_workspace.hh"

#include "BLT_translation.hh"

#include "DEG_depsgraph.hh"

#include "RNA_access.hh"
#include "RNA_builder.hh"
#include "RNA_define.hh"

#include "WM_api.hh"
#include "WM_keymap.hh"
#include "WM_toolsystem.hh"
#include "WM_types.hh"

#include "ED_anim_motion_cache.hh"
#include "ED_armature.hh"
#include "ED_object.hh"
#include "ED_outliner.hh"
#include "ED_screen.hh"
#include "ED_select_utils.hh"
#include "ED_undo.hh"
#include "ED_view3d.hh"

#include "UI_resources.hh"

#include "GPU_immediate.hh"
#include "GPU_state.hh"

#include "wm_event_system.hh" /* #wmEventHandler_Op, see #autosave_if_due. */

#include "anim_motion_path_intern.hh"

namespace blender {
namespace ed::motion_view {

namespace {

/** The point a context menu was opened on: the menu entries have no mouse position of their own.
 */
KeyRef &menu_point()
{
  static KeyRef ref;
  return ref;
}

/** Whether that path was pinned when the menu opened, the menu offers Pin or Unpin by it. */
bool &menu_pinned()
{
  static bool pinned = false;
  return pinned;
}

void point_menu_open(bContext *C, const KeyRef &ref)
{
  menu_point() = ref;
  menu_pinned() = false;
  Main *bmain = CTX_data_main(C);
  const Object *ob = id_cast<Object *>(BKE_libblock_find_name(bmain, ID_OB, ref.object.c_str()));
  for (const Pin &pin : pins_resolved(*bmain, *CTX_data_scene(C))) {
    menu_pinned() |= pin.ob == ob && pin.bone == ref.bone;
  }
  WM_menu_name_call(C, "VIEW3D_MT_motion_path_point", wm::OpCallContext::InvokeRegionWin);
}

/**
 * The view of the context has to pass \a test. Without one (the Properties editor, an animation
 * editor) the 3D views of the window answer, one has to pass, or keys would change on paths that
 * can't be edited anywhere in sight. A window without any 3D view passes, the paths can be in
 * another window.
 */
static bool view_allows(const bContext *C, bool (*test)(const View3D &))
{
  if (const View3D *v3d = CTX_wm_view3d(C)) {
    return test(*v3d);
  }
  const bScreen *screen = CTX_wm_screen(C);
  if (!screen) {
    return true;
  }
  bool found = false;
  for (const ScrArea &area : screen->areabase) {
    if (area.spacetype == SPACE_VIEW3D) {
      if (test(*area.spacedata.first_as<View3D>())) {
        return true;
      }
      found = true;
    }
  }
  return !found;
}

bool path_poll(bContext *C)
{
  const Scene *scene = CTX_data_scene(C);
  if (!scene || !enabled_get(*scene)) {
    CTX_wm_operator_poll_msg_set(C, "Switch Motion View on first");
    return false;
  }
  /* Not in a view that hides Motion View, keys of paths nobody sees must not change. */
  if (!view_allows(C, view_shows_motion)) {
    CTX_wm_operator_poll_msg_set(C, "Show the overlays and motion paths of this view");
    return false;
  }
  if (!view_allows(C, view_edits_motion)) {
    CTX_wm_operator_poll_msg_set(C, "Show the gizmos of this view to edit motion paths");
    return false;
  }
  const Object *ob = CTX_data_active_object(C);
  if (ob && !ELEM(ob->mode, OB_MODE_OBJECT, OB_MODE_POSE)) {
    CTX_wm_operator_poll_msg_set(C, "Paths can be edited in Object Mode and Pose Mode");
    return false;
  }
  return true;
}

void ref_properties(wmOperatorType *ot)
{
  rna::StructBuilder srna = ot->srna;
  srna.add_string("object")
      .label("Object")
      .description("Object of the path")
      .maxlength(MAX_ID_NAME - 2)
      .skip_save();
  srna.add_string("bone")
      .label("Bone")
      .description("Bone of the path, if any")
      .maxlength(256)
      .skip_save();
  srna.add_int("frame")
      .label("Frame")
      .description("Frame of the path point")
      .range(INT_MIN, INT_MAX)
      .skip_save();
}

bool ref_get(wmOperator *op, KeyRef &r_ref)
{
  r_ref.object = RNA_string_get(op->ptr, "object");
  r_ref.bone = RNA_string_get(op->ptr, "bone");
  r_ref.frame = RNA_int_get(op->ptr, "frame");
  return !r_ref.object.empty();
}

void ref_set(wmOperator *op, const KeyRef &ref)
{
  RNA_string_set(op->ptr, "object", ref.object.c_str());
  RNA_string_set(op->ptr, "bone", ref.bone.c_str());
  RNA_int_set(op->ptr, "frame", ref.frame);
}

/** The path point at region position \a mval, else the path line under it. */
PickHit pick_at(bContext *C, const float2 &mval, KeyRef &r_ref)
{
  const std::shared_ptr<const Snapshot> snapshot = snapshot_get();
  ARegion *region = CTX_wm_region(C);
  if (!snapshot || !region) {
    return {};
  }
  const PickHit hit = pick_path_target(C, region, *snapshot, mval);
  if (pick_to_ref(*snapshot, hit, r_ref)) {
    /* A linked object can have the name of a local one, and references are names: without a match
     * there is no reference, or the keys of the wrong object would be edited. */
    const ID *ob = BKE_libblock_find_name(CTX_data_main(C), ID_OB, r_ref.object.c_str());
    if (!ob || ob->session_uid != snapshot->paths[hit.path]->object_uid) {
      r_ref.object.clear();
    }
  }
  return hit;
}

float2 event_mval(const wmEvent *event)
{
  return float2(float(event->mval[0]), float(event->mval[1]));
}

/* -------------------------------------------------------------------- */
/** \name Select
 * \{ */

wmOperatorStatus select_exec(bContext *C, wmOperator *op)
{
  KeyRef ref;
  if (!ref_get(op, ref)) {
    return OPERATOR_CANCELLED;
  }
  const bool menu = RNA_boolean_get(op->ptr, "menu");
  /* Opening the menu on a key that is selected keeps the selection, it acts on all of it. */
  const bool changed = select_column(C, ref, RNA_boolean_get(op->ptr, "toggle"), menu);
  if (menu) {
    point_menu_open(C, ref);
  }
  return changed ? OPERATOR_FINISHED : OPERATOR_CANCELLED;
}

bool select_tool_active(bContext *C)
{
  const bToolRef *tool = WM_toolsystem_ref_from_context(C);
  if (!tool) {
    return false;
  }
  const StringRef name = tool->idname;
  /* A click selects with the transform tools too. */
  return name.startswith("builtin.select") || name.startswith("builtin.scale") ||
         ELEM(name, "builtin.move", "builtin.rotate", "builtin.transform");
}

/**
 * Select what is behind a frame dot, as a click with a selection tool does, but keep the selection
 * when there is nothing: deselecting would take away the path under the mouse, and with it the
 * second click of a double click.
 */
wmOperatorStatus select_behind(bContext *C, const wmEvent *event)
{
  wmOperatorType *ot = WM_operatortype_find("VIEW3D_OT_select", true);
  if (!ot) {
    return OPERATOR_PASS_THROUGH;
  }
  PointerRNA props = WM_operator_properties_create_ptr(ot);
  RNA_boolean_set(&props, "deselect_all", false);
  const wmOperatorStatus status = WM_operator_name_call_ptr(
      C, ot, wm::OpCallContext::InvokeRegionWin, &props, event);
  WM_operator_properties_free(&props);
  /* A nested operator pushes no undo step, the caller has to do it for a changed selection. */
  return (status & OPERATOR_FINISHED) ? OPERATOR_FINISHED : OPERATOR_CANCELLED;
}

/**
 * Give a drag that began on a path point to the active tool when it starts on the press, like
 * Select Circle. While the pointer is on a point the gizmo keeps the press to itself, to tell a
 * click (Ctrl inserts a key on a frame dot) from a drag, so the tool never sees it. Tools that
 * start on the drag get it anyway. Returns pass-through when the tool has nothing on this press.
 */
wmOperatorStatus tool_press(bContext *C, const wmEvent *event)
{
  const bToolRef *tool = WM_toolsystem_ref_from_context(C);
  if (!tool || !tool->runtime || !tool->runtime->keymap[0]) {
    return OPERATOR_PASS_THROUGH;
  }
  wmKeyMap *keymap = WM_keymap_find_all(
      CTX_wm_manager(C), tool->runtime->keymap, SPACE_VIEW3D, RGN_TYPE_WINDOW);
  if (!keymap) {
    return OPERATOR_PASS_THROUGH;
  }
  /* A modifier item matches when it is any, or says what the event has. */
  auto matches = [&](const int item, const int flag) {
    return item == KM_ANY || (item != 0) == ((event->modifier & flag) != 0);
  };
  for (const wmKeyMapItem &kmi : keymap->items) {
    if ((kmi.flag & KMI_INACTIVE) || kmi.type != event->type || kmi.val != KM_PRESS ||
        kmi.keymodifier != 0 || !matches(kmi.shift, KM_SHIFT) || !matches(kmi.ctrl, KM_CTRL) ||
        !matches(kmi.alt, KM_ALT) || !matches(kmi.oskey, KM_OSKEY))
    {
      continue;
    }
    wmOperatorType *ot = WM_operatortype_find(kmi.idname, true);
    if (!ot || !WM_operator_poll_context(C, ot, wm::OpCallContext::InvokeRegionWin)) {
      continue;
    }
    /* The drag event carries where the press was, gestures start there. */
    const wmOperatorStatus status = WM_operator_name_call_ptr(
        C, ot, wm::OpCallContext::InvokeRegionWin, kmi.ptr, event);
    if (status & OPERATOR_PASS_THROUGH) {
      continue;
    }
    /* The tool runs on its own, the event is used up. */
    return OPERATOR_CANCELLED;
  }
  return OPERATOR_PASS_THROUGH;
}

wmOperatorStatus select_invoke(bContext *C, wmOperator *op, const wmEvent *event)
{
  if (!RNA_struct_property_is_set(op->ptr, "object")) {
    KeyRef ref;
    const PickHit hit = pick_at(C, event_mval(event), ref);
    if (hit.kind == PickKind::None) {
      return OPERATOR_PASS_THROUGH;
    }
    const bool menu = RNA_boolean_get(op->ptr, "menu");
    /* A frame dot and the line between points have nothing to select, they only react to a drag.
     * A plain click goes on to the normal selection, or objects and bones behind a path could not
     * be clicked: a path has a dot on every frame. Key points keep the click. */
    if ((hit.kind == PickKind::Dot || hit.on_line) && !menu) {
      if (!RNA_boolean_get(op->ptr, "toggle") && select_tool_active(C)) {
        return select_behind(C, event);
      }
      return OPERATOR_PASS_THROUGH;
    }
    ref_set(op, ref);
    if (hit.kind == PickKind::Dot) {
      point_menu_open(C, ref);
      return OPERATOR_CANCELLED;
    }
  }
  return select_exec(C, op);
}

wmOperatorStatus select_all_exec(bContext *C, wmOperator *op)
{
  return select_all_columns(C, RNA_enum_get(op->ptr, "action")) ? OPERATOR_FINISHED :
                                                                  OPERATOR_CANCELLED;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Box select
 * \{ */

wmOperatorStatus box_exec(bContext *C, wmOperator *op)
{
  const std::shared_ptr<const Snapshot> snapshot = snapshot_get();
  ARegion *region = CTX_wm_region(C);
  if (!snapshot || !region) {
    return OPERATOR_CANCELLED;
  }
  /* The gizmos or overlays can be switched off by a script while the box waits, after the poll:
   * the paths are read-only then (#view_edits_motion). */
  if (const View3D *v3d = CTX_wm_view3d(C); v3d && !view_edits_motion(*v3d)) {
    return OPERATOR_CANCELLED;
  }
  rcti rect;
  WM_operator_properties_border_to_rcti(op, &rect);
  Vector<KeyRef> refs;
  for (const int pi : snapshot->paths.index_range()) {
    const PathData &path = *snapshot->paths[pi];
    if (!path.editable) {
      continue;
    }
    for (const int i : path.positions.index_range()) {
      float screen[2];
      if (!(path.flags[i] & PATH_FRAME_KEY) ||
          ED_view3d_project_float_global(
              region, path.positions[i], screen, V3D_PROJ_TEST_CLIP_DEFAULT) != V3D_PROJ_RET_OK ||
          !BLI_rcti_isect_pt(&rect, int(screen[0]), int(screen[1])))
      {
        continue;
      }
      KeyRef ref;
      if (pick_to_ref(*snapshot, {PickKind::Key, pi, i}, ref)) {
        refs.append(ref);
      }
    }
  }
  return select_columns(C, refs, RNA_enum_get(op->ptr, "action")) ? OPERATOR_FINISHED :
                                                                    OPERATOR_CANCELLED;
}

wmOperatorStatus box_invoke(bContext *C, wmOperator *op, const wmEvent *event)
{
  /* The box gesture only works with its modal keymap. The window manager lists the operators of
   * that keymap itself, this one is added from here, at the first use: the keymap does not exist
   * yet when the operators and gizmo keymaps are registered. */
  if (!op->type->modalkeymap) {
    wmKeyConfig *keyconf = CTX_wm_manager(C)->runtime->defaultconf;
    if (wmKeyMap *modal = WM_modalkeymap_find(keyconf, "Gesture Box")) {
      WM_modalkeymap_assign(modal, op->type->idname);
    }
  }
  return WM_gesture_box_invoke(C, op, event);
}

wmOperatorStatus box_modal(bContext *C, wmOperator *op, const wmEvent *event)
{
  wmEvent mapped = *event;
  /* The gesture keymap knows Shift as "deselect" and starts no box with Ctrl. Here Shift adds and
   * Ctrl takes away, as in the edit modes. */
  if (event->type == LEFTMOUSE && event->val == KM_PRESS && (event->modifier & KM_CTRL)) {
    mapped.type = EVT_MODAL_MAP;
    mapped.val = GESTURE_MODAL_BEGIN;
  }
  if (mapped.type == EVT_MODAL_MAP &&
      ELEM(mapped.val, GESTURE_MODAL_SELECT, GESTURE_MODAL_DESELECT))
  {
    const int mode = (event->modifier & KM_CTRL)  ? SEL_OP_SUB :
                     (event->modifier & KM_SHIFT) ? SEL_OP_ADD :
                                                    SEL_OP_SET;
    RNA_enum_set(op->ptr, "action", mode);
    mapped.val = GESTURE_MODAL_SELECT;
  }
  return WM_gesture_box_modal(C, op, &mapped);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Edit drag
 * \{ */

struct Drag {
  EditSessionPtr session;
  KeyRef ref;
  float2 press = float2(0.0f);
  /** World position of the pressed point or handle. */
  float3 start = float3(0.0f);
  /** The button that ends the drag when it is released: the keymap can use another one. */
  int launch_event = LEFTMOUSE;
  /** Only compared: the lock is drawn in this view and in no other. */
  const ARegion *region = nullptr;
  /** Axis lock of a Move or Handle drag: -1 none, else 0, 1, 2 for X, Y, Z. */
  int lock_axis = -1;
  /** Locked to the plane without #lock_axis, not to the axis. */
  bool lock_plane = false;
  bool lock_local = false;
  /** False when the cache had no pose for the frame: "local" then is the global lock. */
  bool has_local = false;
  /** The precision key is held (#precision_key_event), and which key it was, to see its release. */
  bool precision = false;
  wmEventType precision_key = EVENT_NONE;
  /** The mouse as it came in, and as the move takes it: the same until precision slows it. */
  float2 mouse_raw = float2(0.0f);
  float2 mouse_slowed = float2(0.0f);
  /** Orientation of the bone or object at the frame of the point, unit columns (zero where scaled
   * to nothing: global then). */
  float3x3 local = float3x3::identity();
};

/** The orientation of the path point of \a path at \a frame: of the bone or object, from the pose
 * the cache holds. Nothing when it holds none. */
std::optional<float3x3> local_orientation(const PathData &path, const int frame)
{
  const motion_cache::Handle cache{path.subject_id};
  const motion_cache::PosePtr pose = motion_cache::frame_data(cache, frame).poses;
  if (!pose) {
    return std::nullopt;
  }
  float4x4 matrix = pose->object_to_world;
  if (!path.bone.empty()) {
    const Vector<std::string> names = motion_cache::bone_names(cache);
    const int bone = int(names.as_span().first_index_try(path.bone));
    if (bone < 0 || bone >= pose->pose_mats.size()) {
      return std::nullopt;
    }
    matrix = matrix * pose->pose_mats[bone];
  }
  float3x3 result;
  for (const int axis : IndexRange(3)) {
    result[axis] = math::normalize(float3(matrix[axis]));
  }
  return result;
}

/** Whether the lock of \a drag really is a local one: asked for, a pose was cached, and no axis it
 * uses is scaled to nothing. Else it is global, and the status bar says so. */
bool lock_is_local(const Drag &drag)
{
  if (drag.lock_axis < 0 || !drag.lock_local || !drag.has_local) {
    return false;
  }
  for (const int axis : IndexRange(3)) {
    if ((axis == drag.lock_axis) != drag.lock_plane &&
        math::length_squared(drag.local[axis]) < 0.5f)
    {
      return false;
    }
  }
  return true;
}

/** The three axes the lock of \a drag refers to, unit length. */
float3x3 lock_orientation(const Drag &drag)
{
  return lock_is_local(drag) ? drag.local : float3x3::identity();
}

/** An axis this close to the view direction gives no usable projection: the cosine of 5 degrees,
 * the limit of the Move tool. */
constexpr float LOCK_PARALLEL_COS = 0.9962f;
/** The ray through the mouse all but parallel to the axis: the limit of the Move tool too
 * (1 - cosine). In a perspective view rays off the middle reach it at other angles than the view
 * direction does. */
constexpr float LOCK_PARALLEL_RAY = 0.0002f;
/** A view ray this close to the locked plane meets it far away: the sine of 5 degrees. Move only
 * gives up when the ray is all but parallel (0.001) and near edge-on a few pixels then throw the
 * point many meters away, so we stop earlier: the movement stays beside the mouse, flattened onto
 * the plane. */
constexpr float LOCK_PARALLEL_SIN = 0.0872f;

/**
 * The movement \a delta of the point from its start (in the plane that faces the view, so it is
 * what the mouse did) held to the locked axis or plane, along the view ray through the mouse, with
 * the public line and plane math that the transform constraints use.
 */
float3 lock_apply(const RegionView3D &rv3d, const Drag &drag, const float3 &delta)
{
  if (drag.lock_axis < 0 || math::length_squared(delta) == 0.0f) {
    return delta;
  }
  /* From the eye through \a point, parallel to the view direction in an orthographic view. */
  const float3 view_z = math::normalize(float3(rv3d.viewinv[2]));
  auto view_ray = [&](const float3 &point) {
    return rv3d.is_persp ? math::normalize(point - float3(rv3d.viewinv[3])) : -view_z;
  };
  const float3x3 axes = lock_orientation(drag);
  if (drag.lock_plane) {
    const float3 target = drag.start + delta;
    const float3 ray = view_ray(target);
    const float3 normal = math::normalize(
        math::cross(axes[(drag.lock_axis + 1) % 3], axes[(drag.lock_axis + 2) % 3]));
    /* The plane seen edge-on: the ray would meet it far away, keep the movement in the plane. */
    float factor = 0.0f;
    if (std::abs(math::dot(ray, normal)) < LOCK_PARALLEL_SIN ||
        !isect_ray_plane_v3_factor(target, ray, drag.start, normal, &factor))
    {
      return delta - normal * math::dot(delta, normal);
    }
    return delta + ray * factor;
  }
  const float3 axis = axes[drag.lock_axis];
  /* Only the part of the movement along the axis as it is seen on screen counts, as in the Move
   * tool. In a perspective view the point of the axis nearest to the ray through the mouse itself
   * is somewhere else: beside the line it drifts away from the mouse, on a steep axis it can even
   * go the other way.
   *
   * \a across is the normal of the plane through the eye and the axis, \a on_screen the direction of
   * the axis as it looks in the view. Seen exactly end on there is none, that is handled below. */
  const float3 across = math::cross(view_ray(drag.start), axis);
  const float3 on_screen = math::normalize(math::cross(across, view_z));
  const float3 target = drag.start + (math::length_squared(on_screen) > 0.0f ?
                                          on_screen * math::dot(delta, on_screen) :
                                          delta);
  const float3 ray = view_ray(target);
  if (std::abs(math::dot(axis, view_z)) > LOCK_PARALLEL_COS ||
      1.0f - std::abs(math::dot(axis, ray)) < LOCK_PARALLEL_RAY)
  {
    /* Looking along the axis: the vertical movement of the mouse, squared, as the Move tool does.
     * Up moves away. */
    float factor = math::dot(math::normalize(float3(rv3d.viewinv[1])), delta) * 2.0f;
    factor *= std::abs(factor);
    return axis * -factor;
  }
  float along = 0.0f;
  if (!isect_ray_ray_v3(drag.start, axis, target, ray, &along, nullptr) || !std::isfinite(along)) {
    return float3(0.0f);
  }
  return axis * along;
}

const EnumPropertyItem edit_kind_items[] = {
    {int(EditKind::Move), "MOVE", 0, "Move", "Move the pose of the key"},
    {int(EditKind::Slip), "SLIP", 0, "Slip Time", "Move the key in time along the path"},
    {int(EditKind::Slide), "SLIDE", 0, "Slide", "Pose the key further along the path"},
    {int(EditKind::Handle), "HANDLE", 0, "Handle", "Move a tangent handle"},
    {int(EditKind::Spacing), "SPACING", 0, "Spacing", "Bunch or spread the frames"},
};

/** The 3D view the drag started in is still there: a script, a handler or another window can close
 * the area or show another editor in it while the button is held. */
bool drag_view_valid(const bContext *C)
{
  const ARegion *region = CTX_wm_region(C);
  return CTX_wm_view3d(C) && region && region->regiontype == RGN_TYPE_WINDOW && region->regiondata;
}

/** The guide frame nearest the mouse, on the polyline on screen. */
bool nearest_guide_frame(const ARegion *region,
                         const EditFeedback &feedback,
                         const float2 &mval,
                         const bool whole,
                         float &r_frame,
                         float &r_extent)
{
  Vector<std::pair<float2, float>> points;
  for (const int i : feedback.guide.index_range()) {
    float screen[2];
    if (ED_view3d_project_float_global(
            region, feedback.guide[i], screen, V3D_PROJ_TEST_CLIP_NEAR) == V3D_PROJ_RET_OK)
    {
      points.append(
          {float2(screen[0], screen[1]), feedback.frame_first + float(i) * feedback.frame_step});
    }
  }
  if (points.is_empty()) {
    return false;
  }
  float best = FLT_MAX;
  r_extent = 0.0f;
  for (const int i : points.index_range()) {
    r_extent = std::max(r_extent, math::distance(points[i].first, points.first().first));
    const float2 a = points[i].first;
    const float2 b = points[std::min(i + 1, int(points.size()) - 1)].first;
    const float2 segment = b - a;
    const float length_sq = math::dot(segment, segment);
    float u = length_sq > 0.0f ? std::clamp(math::dot(mval - a, segment) / length_sq, 0.0f, 1.0f) :
                                 0.0f;
    if (whole) {
      u = u < 0.5f ? 0.0f : 1.0f;
    }
    const float d = math::distance(a + segment * u, mval);
    if (d < best - 1e-4f) {
      best = d;
      const float next = points[std::min(i + 1, int(points.size()) - 1)].second;
      r_frame = points[i].second + u * (next - points[i].second);
    }
  }
  return true;
}

/** Where the move takes the mouse to be: each step of the real mouse counts in full, or by a tenth
 * while the precision key is held, as in the Move tool. Asking again for one position adds
 * nothing. */
float2 drag_mouse(Drag &drag, const float2 &mval)
{
  drag.mouse_slowed += (mval - drag.mouse_raw) * (drag.precision ? 0.1f : 1.0f);
  drag.mouse_raw = mval;
  return drag.mouse_slowed;
}

EditInput drag_input(bContext *C, Drag &drag, const wmEvent *event)
{
  const ARegion *region = CTX_wm_region(C);
  const View3D *v3d = CTX_wm_view3d(C);
  const float2 mval(float(event->xy[0] - region->winrct.xmin),
                    float(event->xy[1] - region->winrct.ymin));
  EditInput input;
  input.frame_at = float(drag.ref.frame);
  input.position = drag.start;
  const EditFeedback *feedback = edit_feedback_get();
  if (!feedback) {
    return input;
  }
  if (ELEM(feedback->kind, EditKind::Move, EditKind::Handle)) {
    /* The movement of the mouse in the plane that faces the view through the start point. */
    float from[3], to[3];
    ED_view3d_win_to_3d(v3d, region, drag.start, drag.press, from);
    ED_view3d_win_to_3d(v3d, region, drag.start, drag_mouse(drag, mval), to);
    const RegionView3D *rv3d = static_cast<const RegionView3D *>(region->regiondata);
    input.delta = lock_apply(*rv3d, drag, float3(to) - float3(from));
    input.position = drag.start + input.delta;
    return input;
  }
  float frame = float(drag.ref.frame), extent = 0.0f;
  const bool found = nearest_guide_frame(
      region, *feedback, mval, feedback->kind == EditKind::Slip, frame, extent);
  if (feedback->kind != EditKind::Slip) {
    input.frame_at = frame;
    return input;
  }
  const float per_frame = choice::SLIP_PIXELS_PER_FRAME * UI_SCALE_FAC;
  const int by_pixels = int(std::lround((mval.x - drag.press.x) / per_frame));
  const bool before = feedback->frame_prev < feedback->frame;
  const bool after = feedback->frame_next > feedback->frame;
  if (!found || extent < 4.0f * UI_SCALE_FAC) {
    /* A single key or a hold: there is no arc to follow. */
    input.frame_delta = by_pixels;
    return input;
  }
  input.frame_delta = int(std::lround(frame)) - feedback->frame;
  /* A first or last key has no arc on its free side. */
  if (input.frame_delta == 0 && ((!before && by_pixels < 0) || (!after && by_pixels > 0))) {
    input.frame_delta = by_pixels;
  }
  return input;
}

void drag_end(bContext *C, wmOperator *op)
{
  Drag *drag = static_cast<Drag *>(op->customdata);
  MEM_delete(drag);
  op->customdata = nullptr;
  edit_hold_clear();
  ED_workspace_status_text(C, nullptr);
  refresh_now(C);
  ED_region_tag_redraw(CTX_wm_region(C));
}

/** Axis locks are for moving a point in space, not for timing drags. */
bool drag_can_lock()
{
  const EditFeedback *feedback = edit_feedback_get();
  return feedback && ELEM(feedback->kind, EditKind::Move, EditKind::Handle);
}

/** Hand the lines of the lock to the gizmo. */
void lock_draw_update(Drag &drag)
{
  Vector<float3> directions;
  Vector<int> axes;
  if (drag.lock_axis >= 0) {
    const float3x3 orientation = lock_orientation(drag);
    for (const int axis : IndexRange(3)) {
      if ((axis == drag.lock_axis) != drag.lock_plane) {
        directions.append(orientation[axis]);
        axes.append(axis);
      }
    }
  }
  edit_lock_set(*drag.session, drag.region, drag.start, directions, axes);
}

/**
 * The keys of the Move tool, read from the user's "Transform Modal Map" so that the preset in use
 * (Alt or Shift for a plane) and remapped keys count. Only read, nothing of the transform system
 * or the keymap is changed, and its item values are looked up by their identifiers, so that
 * Blender may renumber them.
 *
 * For mergers: the map name and the identifiers ("AXIS_X" to "PLANE_Z", "PRECISION") are
 * Blender's (transform_modal_keymap() in transform.cc). When one of them is renamed, nothing
 * breaks loudly: the lock falls back to plain X, Y, Z with Shift or Alt for the planes, remapped
 * keys are ignored and the precision key does nothing. Rename it here as well then.
 */
const wmKeyMap *move_modal_map(const bContext *C)
{
  const wmWindowManager *wm = CTX_wm_manager(C);
  wmKeyConfig *defaults = wm->runtime->defaultconf;
  return defaults ? WM_keymap_active(wm, WM_modalkeymap_find(defaults, "Transform Modal Map")) :
                    nullptr;
}

/** The active items of \a map for the action \a identifier. */
Vector<const wmKeyMapItem *> move_key_items(const wmKeyMap *map, const char *identifier)
{
  Vector<const wmKeyMapItem *> result;
  int value = 0;
  if (map && map->modal_items &&
      RNA_enum_value_from_id(WM_modalkeymap_items(map), identifier, &value))
  {
    for (const wmKeyMapItem &item : map->items) {
      if (item.propvalue == value && !(item.flag & KMI_INACTIVE)) {
        result.append(&item);
      }
    }
  }
  return result;
}

struct LockAction {
  const char *identifier;
  int axis;
  bool plane;
};
constexpr LockAction LOCK_ACTIONS[6] = {{"AXIS_X", 0, false},
                                        {"AXIS_Y", 1, false},
                                        {"AXIS_Z", 2, false},
                                        {"PLANE_X", 0, true},
                                        {"PLANE_Y", 1, true},
                                        {"PLANE_Z", 2, true}};
constexpr wmEventType LOCK_FALLBACK_KEYS[3] = {EVT_XKEY, EVT_YKEY, EVT_ZKEY};

/** The axis or plane lock \a event asks for, null for any other event. An action the map has no
 * key for keeps X, Y or Z, with Shift or Alt for the plane. */
const LockAction *lock_key_pressed(const bContext *C, const wmEvent *event)
{
  /* A release too: the user's map can lock on release, #WM_event_match then looks at the value. */
  if (!ELEM(event->val, KM_PRESS, KM_RELEASE) || (event->flag & WM_EVENT_IS_REPEAT)) {
    return nullptr;
  }
  const wmKeyMap *map = move_modal_map(C);
  const LockAction *fallback = nullptr;
  for (const LockAction &action : LOCK_ACTIONS) {
    const Vector<const wmKeyMapItem *> items = move_key_items(map, action.identifier);
    for (const wmKeyMapItem *item : items) {
      if (WM_event_match(event, item)) {
        return &action;
      }
    }
    if (items.is_empty() && event->val == KM_PRESS &&
        event->type == LOCK_FALLBACK_KEYS[action.axis] &&
        !(event->modifier & (KM_CTRL | KM_OSKEY)) &&
        action.plane == ((event->modifier & (KM_SHIFT | KM_ALT)) != 0))
    {
      fallback = &action;
    }
  }
  return fallback;
}

/** True when \a event starts or ends precision: hold to move precisely, with the key of the Move
 * tool. Shift, Ctrl and Alt choose the kind of drag only at the press, so one pressed during a
 * move is free. */
bool precision_key_event(const bContext *C, const Drag &drag, const wmEvent *event)
{
  if (drag.precision) {
    return event->type == drag.precision_key && event->val == KM_RELEASE;
  }
  if (event->val != KM_PRESS) {
    return false;
  }
  for (const wmKeyMapItem *item : move_key_items(move_modal_map(C), "PRECISION")) {
    if (WM_event_match(event, item)) {
      return true;
    }
  }
  return false;
}

/** The keys that lock, as the status bar shows them. */
std::string lock_keys_text(const bContext *C)
{
  const wmKeyMap *map = move_modal_map(C);
  std::string names[6];
  for (const int i : IndexRange(6)) {
    const LockAction &action = LOCK_ACTIONS[i];
    const Vector<const wmKeyMapItem *> items = move_key_items(map, action.identifier);
    if (!items.is_empty()) {
      names[i] = WM_keymap_item_to_string(items.first(), true).value_or("");
    }
    else {
      names[i] = WM_key_event_string(LOCK_FALLBACK_KEYS[action.axis], true);
      if (action.plane) {
        names[i] = std::string(WM_key_event_string(EVT_LEFTSHIFTKEY, true)) + " " + names[i];
      }
    }
  }
  std::string text = fmt::format(
      fmt::runtime(IFACE_("{}, {}, {}: lock to an axis, {}, {}, {}: lock to a plane")),
      names[0],
      names[1],
      names[2],
      names[3],
      names[4],
      names[5]);
  const Vector<const wmKeyMapItem *> precision = move_key_items(map, "PRECISION");
  if (!precision.is_empty()) {
    text += fmt::format("  |  {}: {}",
                        WM_keymap_item_to_string(precision.first(), true).value_or(""),
                        IFACE_("Precision Mode"));
  }
  return text;
}

/** An axis or plane key: global, then local, then off, as in the Move tool. */
void lock_toggle(Drag &drag, const int axis, const bool plane)
{
  if (drag.lock_axis != axis || drag.lock_plane != plane) {
    drag.lock_axis = axis;
    drag.lock_plane = plane;
    drag.lock_local = false;
  }
  else if (!drag.lock_local) {
    drag.lock_local = true;
  }
  else {
    drag.lock_axis = -1;
    drag.lock_local = false;
  }
  lock_draw_update(drag);
}

/** The lock for the status bar, empty without one. */
std::string lock_status(const Drag &drag)
{
  if (drag.lock_axis < 0) {
    return "";
  }
  static const char *const axis_names[3] = {"X", "Y", "Z"};
  static const char *const plane_names[3] = {"YZ", "XZ", "XY"};
  const bool local = lock_is_local(drag);
  const char *format = drag.lock_plane ? (local ? IFACE_("Locked to the local {} plane") :
                                                  IFACE_("Locked to the global {} plane")) :
                                         (local ? IFACE_("Locked to the local {} axis") :
                                                  IFACE_("Locked to the global {} axis"));
  /* A bone that only rotates has its tip on a sphere: the lock steers where it aims, it can't
   * hold the tip on the axis. Don't call that locked. */
  if (edit_point_aims(*drag.session)) {
    format = drag.lock_plane ?
                 (local ? IFACE_("Aiming along the local {} plane, rotation can't stay on it") :
                          IFACE_("Aiming along the global {} plane, rotation can't stay on it")) :
                 (local ? IFACE_("Aiming along the local {} axis, rotation can't stay on it") :
                          IFACE_("Aiming along the global {} axis, rotation can't stay on it"));
  }
  return fmt::format(fmt::runtime(format),
                     drag.lock_plane ? plane_names[drag.lock_axis] : axis_names[drag.lock_axis]);
}

void drag_status(bContext *C, const Drag &drag)
{
  std::string text = edit_status(*drag.session);
  if (const std::string lock = lock_status(drag); !lock.empty()) {
    text += "  |  " + lock;
  }
  if (drag_can_lock()) {
    text += "  |  " + lock_keys_text(C);
  }
  text += fmt::format("  |  {}  |  {}",
                      IFACE_("Release to confirm, Esc or right mouse to cancel"),
                      IFACE_("Keys are written also with Auto Key off"));
  ED_workspace_status_text(C, text.c_str());
}

/**
 * No path edit while an animation plays: the gizmo only takes the press then, so that the active
 * tool does not move the object (#VIEW3D_GGT_motion_path_playback). True when refused, with the
 * reason in the report and in the view.
 */
bool refused_while_playing(bContext *C, wmOperator *op)
{
  if (!ED_screen_animation_playing(CTX_wm_manager(C))) {
    return false;
  }
  const char *reason = TIP_("Stop the playback to edit motion paths");
  BKE_report(op->reports, RPT_WARNING, reason);
  edit_refusal_note(C, reason);
  return true;
}

wmOperatorStatus edit_exec(bContext *C, wmOperator *op)
{
  KeyRef ref;
  if (!ref_get(op, ref)) {
    return OPERATOR_CANCELLED;
  }
  /* Which selected keys move along depends on the frames the paths show now. */
  refresh_now(C);
  std::string error;
  EditSessionPtr session = edit_begin(
      C, EditKind(RNA_enum_get(op->ptr, "kind")), ref, RNA_int_get(op->ptr, "side"), error);
  if (!session) {
    BKE_report(op->reports, RPT_ERROR, error.c_str());
    return OPERATOR_CANCELLED;
  }
  EditInput input;
  RNA_float_get_array(op->ptr, "delta", input.delta);
  RNA_float_get_array(op->ptr, "position", input.position);
  input.frame_delta = RNA_int_get(op->ptr, "frame_delta");
  input.frame_at = RNA_struct_property_is_set(op->ptr, "frame_at") ?
                       RNA_float_get(op->ptr, "frame_at") :
                       float(ref.frame);
  edit_update(C, *session, input);
  const bool changed = edit_finish(C, *session);
  refresh_now(C);
  return changed ? OPERATOR_FINISHED : OPERATOR_CANCELLED;
}

wmOperatorStatus edit_invoke(bContext *C, wmOperator *op, const wmEvent *event)
{
  if (RNA_struct_property_is_set(op->ptr, "object")) {
    return edit_exec(C, op);
  }
  ARegion *region = CTX_wm_region(C);
  const View3D *v3d = CTX_wm_view3d(C);
  if (!region || !v3d) {
    return OPERATOR_PASS_THROUGH;
  }
  /* The point under the press, a fast mouse is far from it when the drag is noticed. */
  float press[2];
  WM_event_drag_start_mval_fl(event, region, press);
  KeyRef ref;
  const PickHit hit = pick_at(C, float2(press), ref);
  if (hit.kind != PickKind::None && refused_while_playing(C, op)) {
    return OPERATOR_CANCELLED;
  }
  const bool shift = event->modifier & KM_SHIFT;
  const bool ctrl = event->modifier & KM_CTRL;
  /* Ctrl+Shift only slides where Alt can't arrive: the keymap says it uses Alt for navigation, or
   * the preference turns an Alt-drag into a middle mouse drag. */
  const bool emulate_alt = (U.flag & USER_TWOBUTTONMOUSE) &&
                           U.mouse_emulate_3_button_modifier == USER_EMU_MMB_MOD_ALT;
  const bool slide = (event->modifier & KM_ALT) ||
                     (ctrl && shift &&
                      (emulate_alt || RNA_boolean_get(op->ptr, "slide_ctrl_shift")));
  /* Shift alone is the smooth brush (#ANIM_OT_motion_path_smooth), never a drag of the point.
   * Its item comes first, so a Shift-drag arriving here was not for a path that can be edited. */
  if (shift && !ctrl && !slide) {
    return hit.kind == PickKind::None ? OPERATOR_PASS_THROUGH : tool_press(C, event);
  }
  EditKind kind;
  if (hit.kind == PickKind::Key && (slide || !(ctrl && shift))) {
    kind = slide ? EditKind::Slide : ctrl ? EditKind::Slip : EditKind::Move;
  }
  else if (hit.kind == PickKind::Handle) {
    kind = EditKind::Handle;
  }
  else if (hit.kind == PickKind::Dot && !shift && !ctrl && !slide) {
    kind = EditKind::Spacing;
  }
  else {
    /* Ctrl and Alt act on key points only: on a frame dot the drag is the tool's. */
    return hit.kind == PickKind::None ? OPERATOR_PASS_THROUGH : tool_press(C, event);
  }
  ref_set(op, ref);
  RNA_enum_set(op->ptr, "kind", int(kind));
  RNA_int_set(op->ptr, "side", hit.side);

  const std::shared_ptr<const Snapshot> snapshot = snapshot_get();
  const PathData &path = *snapshot->paths[hit.path];
  float3 start = path.positions[hit.point];
  if (kind == EditKind::Handle) {
    for (const PathHandle &handle : path.handles) {
      if (handle.frame == ref.frame) {
        start = handle.pos[hit.side];
      }
    }
  }

  std::string error;
  EditSessionPtr session = edit_begin(C, kind, ref, hit.side, error);
  if (!session) {
    /* The drag is swallowed: it was meant for the path. */
    BKE_report(op->reports, RPT_WARNING, error.c_str());
    /* A path that is locked as a whole says so on hover already. */
    if (path.editable) {
      edit_refusal_note(C, error);
    }
    return OPERATOR_CANCELLED;
  }
  Drag *drag = MEM_new<Drag>(__func__);
  drag->session = std::move(session);
  drag->ref = ref;
  drag->press = float2(press);
  drag->start = start;
  drag->launch_event = event->type;
  drag->region = region;
  const std::optional<float3x3> local = local_orientation(path, ref.frame);
  drag->has_local = local.has_value();
  drag->local = local.value_or(float3x3::identity());
  drag->mouse_raw = drag->mouse_slowed = float2(press);
  op->customdata = drag;
  edit_hold_set(ref, "");
  WM_event_add_modal_handler(C, op);
  drag_status(C, *drag);
  refresh_now(C);
  /* The mouse has moved by the drag threshold already. */
  const EditInput input = drag_input(C, *drag, event);
  edit_update(C, *drag->session, input);
  refresh_now(C);
  return OPERATOR_RUNNING_MODAL;
}

wmOperatorStatus edit_modal(bContext *C, wmOperator *op, const wmEvent *event)
{
  Drag &drag = *static_cast<Drag *>(op->customdata);
  if ((ELEM(event->type, EVT_ESCKEY, RIGHTMOUSE) && event->val == KM_PRESS) || !drag_view_valid(C))
  {
    edit_cancel(C, *drag.session);
    drag_end(C, op);
    return OPERATOR_CANCELLED;
  }
  if (event->type == drag.launch_event && event->val == KM_RELEASE) {
    /* Keep the values of the drag for Adjust Last Operation. */
    const EditInput input = drag_input(C, drag, event);
    edit_update(C, *drag.session, input);
    RNA_float_set_array(op->ptr, "delta", input.delta);
    RNA_float_set_array(op->ptr, "position", input.position);
    RNA_int_set(op->ptr, "frame_delta", input.frame_delta);
    RNA_float_set(op->ptr, "frame_at", input.frame_at);
    const bool changed = edit_finish(C, *drag.session);
    drag_end(C, op);
    return changed ? OPERATOR_FINISHED : OPERATOR_CANCELLED;
  }
  /* The keys of the Move tool, read like Esc. */
  const LockAction *lock = drag_can_lock() ? lock_key_pressed(C, event) : nullptr;
  const bool lock_key = lock != nullptr;
  if (lock_key) {
    lock_toggle(drag, lock->axis, lock->plane);
  }
  else if (drag_can_lock() && precision_key_event(C, drag, event)) {
    /* The mouse up to here still counts at the old speed. */
    drag_input(C, drag, event);
    drag.precision = !drag.precision;
    drag.precision_key = event->type;
  }
  if (event->type == MOUSEMOVE || lock_key) {
    const EditInput input = drag_input(C, drag, event);
    edit_update(C, *drag.session, input);
    const EditFeedback *feedback = edit_feedback_get();
    KeyRef held = drag.ref;
    std::string label;
    if (feedback && feedback->kind == EditKind::Slip) {
      held.frame = edit_frame(*drag.session);
      label = fmt::format(fmt::runtime(IFACE_("Frame {}")), held.frame);
    }
    edit_hold_set(held, label);
    drag_status(C, drag);
    refresh_now(C);
    ED_region_tag_redraw(CTX_wm_region(C));
    return OPERATOR_RUNNING_MODAL;
  }
  if (ISTIMER(event->type)) {
    return OPERATOR_PASS_THROUGH;
  }
  return OPERATOR_RUNNING_MODAL;
}

void edit_cancel_op(bContext *C, wmOperator *op)
{
  Drag &drag = *static_cast<Drag *>(op->customdata);
  edit_cancel(C, *drag.session);
  drag_end(C, op);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Smooth brush
 *
 * A modal brush as in Sculpt Mode: dabs along the way of the mouse, a circle at the cursor, the
 * wheel sets the radius. One stroke is one edit session, so one undo step.
 *
 * Started by a Shift-drag it is that one stroke, and Esc or the right mouse button put it back.
 * Started from a menu or the Tool Shelf (#Stroke::wait) it stays: every left drag in the view is a
 * stroke of its own with its own undo step, until Esc, the right mouse button or Enter.
 *
 * Invariant: between two strokes of the waiting brush there is no session, nothing of the data is
 * held, so undo and redo may run.
 * \{ */

struct Stroke {
  /** The stroke that runs, null while a waiting brush has none. */
  EditSessionPtr session;
  const ARegion *region = nullptr;
  wmCursorOverlay *cursor = nullptr;
  /** Mouse position of the last dab, in the region. */
  float2 dab = float2(0.0f);
  /** In pixels of the region. */
  float radius = 80.0f;
  float strength = 0.5f;
  int launch_event = LEFTMOUSE;
  /** Stays after a stroke for the next one. */
  bool wait = false;
  /** Only of a waiting brush: looks for an autosave that is due (#autosave_if_due). */
  wmTimer *autosave = nullptr;
  /** The workspace that shows the status text, only compared until it is known to exist. */
  WorkSpace *workspace = nullptr;
  /** The key nearest the brush: the onion skins follow it. */
  KeyRef held;
};

/** The brush circle. */
void brush_cursor_draw(bContext *C, const int2 &xy, const float2 & /*tilt*/, void *customdata)
{
  const Stroke &stroke = *static_cast<const Stroke *>(customdata);
  const View3D *v3d = CTX_wm_view3d(C);
  /* Overlays or gizmos switched off: the circle goes at once, the brush itself with its next
   * event (#view_edits_motion). */
  if (CTX_wm_region(C) != stroke.region || !v3d || !view_edits_motion(*v3d)) {
    return;
  }
  GPUVertFormat *format = immVertexFormat();
  const uint pos = GPU_vertformat_attr_add(format, "pos", gpu::VertAttrType::SFLOAT_32_32_32);
  const bool line_smooth = GPU_line_smooth_get();
  GPU_line_smooth(true);
  GPU_blend(GPU_BLEND_ALPHA);
  immBindBuiltinProgram(GPU_SHADER_3D_POLYLINE_UNIFORM_COLOR);
  float viewport[4];
  GPU_viewport_size_get_f(viewport);
  immUniform2fv("viewportSize", &viewport[2]);
  immUniform1f("lineWidth", line_scale());
  float color[4];
  ui::theme::get_color_4fv(TH_GIZMO_HI, color);
  color[3] = 0.9f;
  immUniformColor4fv(color);
  constexpr int SEGMENTS = 64;
  immBegin(GPU_PRIM_LINE_STRIP, SEGMENTS + 1);
  for (const int i : IndexRange(SEGMENTS + 1)) {
    const float angle = float(i) / float(SEGMENTS) * float(2.0 * M_PI);
    immVertex3f(pos,
                float(xy.x) + stroke.radius * std::cos(angle),
                float(xy.y) + stroke.radius * std::sin(angle),
                0.0f);
  }
  immEnd();
  immUnbindProgram();
  GPU_blend(GPU_BLEND_NONE);
  GPU_line_smooth(line_smooth);
}

/** Dabs at \a mval. */
void stroke_dab(bContext *C, Stroke &stroke, const float2 &mval)
{
  const ARegion *region = CTX_wm_region(C);
  stroke.dab = mval;
  smooth_dab(
      *stroke.session,
      stroke.strength,
      [&](const float3 &position) {
        float screen[2];
        if (ED_view3d_project_float_global(region, position, screen, V3D_PROJ_TEST_CLIP_DEFAULT) !=
            V3D_PROJ_RET_OK)
        {
          return 0.0f;
        }
        const float d = math::distance(float2(screen), mval) / stroke.radius;
        return d < 1.0f ? (1.0f - d * d) * (1.0f - d * d) : 0.0f;
      },
      stroke.held);
}

/** Write the dabs and show them. */
void stroke_apply(bContext *C, Stroke &stroke)
{
  smooth_apply(C, *stroke.session);
  if (!stroke.held.object.empty()) {
    edit_hold_set(stroke.held, "");
  }
  const std::string text = fmt::format("{}  |  {}  |  {}",
                                       edit_status(*stroke.session),
                                       IFACE_("Release to confirm, Esc or right mouse to cancel"),
                                       IFACE_("Keys are written also with Auto Key off"));
  ED_workspace_status_text(C, text.c_str());
  refresh_now(C);
  ED_region_tag_redraw(CTX_wm_region(C));
}

/** Dabs along the straight way to \a mval, a fast mouse leaves no gaps. */
void stroke_to(bContext *C, Stroke &stroke, const float2 &mval)
{
  const float spacing = std::max(1.0f, choice::SMOOTH_SPACING * stroke.radius);
  const float2 from = stroke.dab;
  const float length = math::distance(from, mval);
  const int steps = int(length / spacing);
  if (steps == 0) {
    return;
  }
  const float2 step = (mval - from) * (spacing / length);
  for (int i = 1; i <= steps; i++) {
    stroke_dab(C, stroke, from + step * float(i));
  }
  stroke_apply(C, stroke);
}

/** The status bar while a waiting brush has no stroke. */
void brush_status(bContext *C)
{
  const std::string text = fmt::format("{}  |  {}  |  {}",
                                       IFACE_("Drag to smooth the motion paths"),
                                       IFACE_("Mouse wheel: radius"),
                                       IFACE_("Esc, right mouse or Enter to finish"));
  ED_workspace_status_text(C, text.c_str());
}

/** One wheel notch: the radius changes by a tenth and stays in the setting, as brush sizes do. */
void brush_resize(bContext *C, Stroke &stroke, const bool larger)
{
  Scene *scene = CTX_data_scene(C);
  Settings settings;
  settings_read(*scene, settings);
  const float step = larger ? 1.1f : 1.0f / 1.1f;
  setting_store(*scene, "smooth_radius", std::round(settings.smooth_radius * step));
  settings_read(*scene, settings);
  stroke.radius = settings.smooth_radius * UI_SCALE_FAC;
  WM_event_add_notifier(C, NC_SCENE | NA_EDITED, scene);
  ED_region_tag_redraw(CTX_wm_region(C));
}

/**
 * The window manager's own rule, with the waiting brush as the one exception: true while any other
 * modal operator runs in any window (a pose slider, a gesture, a transform that does not set
 * `G.moving`), or a brush of another window is in the middle of a stroke. Such a state must not be
 * written to the autosave.
 */
bool other_modal_running(const wmWindowManager &wm)
{
  for (const wmWindow &win : wm.windows) {
    for (const wmEventHandler &handler_base : win.runtime->modalhandlers) {
      if (handler_base.type != WM_HANDLER_TYPE_OP) {
        continue;
      }
      const wmOperator *op = reinterpret_cast<const wmEventHandler_Op &>(handler_base).op;
      if (!op) {
        continue;
      }
      if (!STREQ(op->type->idname, "ANIM_OT_motion_path_smooth") || !op->customdata ||
          static_cast<const Stroke *>(op->customdata)->session)
      {
        return true;
      }
    }
  }
  return false;
}

/**
 * The window manager writes no autosave while a modal operator runs, it only tries again every 10
 * ms. A waiting brush can run for hours and holds nothing between its strokes (see the invariant
 * above), so it writes the autosave itself once the window manager is in that state. Not while
 * anything else is half done, see #other_modal_running.
 */
void autosave_if_due(bContext *C)
{
  wmWindowManager *wm = CTX_wm_manager(C);
  if (!wm->autosavetimer || wm->autosavetimer->time_step > 1.0 || G.moving ||
      other_modal_running(*wm))
  {
    return;
  }
  /* The conditions of the window manager's own autosave. */
  if (!wm->file_saved && (ED_undosys_autosave_compatible(wm->runtime->undo_stack) ||
                          (U.uiflag & USER_GLOBALUNDO) == 0))
  {
    WM_autosave_write(wm, CTX_data_main(C), CTX_wm_reports(C));
  }
  else {
    /* Nothing to write now: wait the full time again. */
    WM_file_autosave_init(wm);
  }
}

/** Begin a stroke at \a mval, false with a report when nothing can be brushed. */
bool stroke_begin(bContext *C, wmOperator *op, Stroke &stroke, const float2 &mval)
{
  if (refused_while_playing(C, op)) {
    return false;
  }
  if (!path_edit_available(C)) {
    /* Edit Paths can be switched off while the brush waits. */
    BKE_report(op->reports, RPT_WARNING, "No motion path to smooth, check Edit Paths");
    return false;
  }
  std::string error;
  /* The path under the press is brushed also when it is faint. */
  KeyRef start;
  pick_at(C, mval, start);
  stroke.session = smooth_begin(C, start, error);
  if (!stroke.session) {
    BKE_report(op->reports, RPT_WARNING, error.c_str());
    return false;
  }
  stroke.held = {};
  stroke_dab(C, stroke, mval);
  stroke_apply(C, stroke);
  return true;
}

/** Keep the stroke. Returns false when it changed nothing. */
bool stroke_finish(bContext *C, wmOperator *op, Stroke &stroke)
{
  const std::string reason = smooth_refusal(*stroke.session);
  const bool changed = edit_finish(C, *stroke.session);
  stroke.session.reset();
  edit_hold_clear();
  if (!reason.empty()) {
    BKE_report(op->reports, RPT_WARNING, reason.c_str());
  }
  return changed;
}

void stroke_end(bContext *C, wmOperator *op)
{
  Stroke *stroke = static_cast<Stroke *>(op->customdata);
  WM_cursor_overlay_end(stroke->cursor);
  if (stroke->autosave) {
    WM_event_timer_remove(CTX_wm_manager(C), CTX_wm_window(C), stroke->autosave);
  }
  /* A waiting brush also ends when its window shows another workspace: the text would stay in the
   * one it was started in. */
  if (stroke->workspace != CTX_wm_workspace(C) &&
      BLI_findindex(&CTX_data_main(C)->workspaces, stroke->workspace) != -1)
  {
    BKE_workspace_status_clear(stroke->workspace);
  }
  MEM_delete(stroke);
  op->customdata = nullptr;
  edit_hold_clear();
  ED_workspace_status_text(C, nullptr);
  refresh_now(C);
  if (CTX_wm_region(C)) {
    ED_region_tag_redraw(CTX_wm_region(C));
  }
}

wmOperatorStatus smooth_invoke(bContext *C, wmOperator *op, const wmEvent *event)
{
  ARegion *region = CTX_wm_region(C);
  const std::shared_ptr<const Snapshot> snapshot = snapshot_get();
  if (!region || region->regiontype != RGN_TYPE_WINDOW || !CTX_wm_view3d(C) || !snapshot) {
    return OPERATOR_PASS_THROUGH;
  }
  /* Only the keymap's Shift-drag brings a drag, everything else is a button or a search. */
  const bool wait = event->val != KM_PRESS_DRAG;
  float press[2] = {0.0f, 0.0f};
  if (wait) {
    if (WM_operator_find_modal_by_type(CTX_wm_window(C), op->type)) {
      /* The button clicked again: one brush is enough, a second one would draw a second circle and
       * need a second Esc. */
      return OPERATOR_CANCELLED;
    }
    if (!path_edit_available(C)) {
      BKE_report(op->reports, RPT_WARNING, "No motion path to smooth, check Edit Paths");
      return OPERATOR_CANCELLED;
    }
  }
  else {
    WM_event_drag_start_mval_fl(event, region, press);
    /* On or near a path that can be edited: anywhere else the drag belongs to the tool. */
    KeyRef ref;
    const PickHit hit = pick_at(C, float2(press), ref);
    if (hit.kind == PickKind::None || !snapshot->paths[hit.path]->editable) {
      return OPERATOR_PASS_THROUGH;
    }
  }
  Stroke *stroke = MEM_new<Stroke>(__func__);
  stroke->wait = wait;
  stroke->workspace = CTX_wm_workspace(C);
  stroke->region = region;
  stroke->radius = snapshot->settings.smooth_radius * UI_SCALE_FAC;
  stroke->strength = snapshot->settings.smooth_strength;
  stroke->launch_event = wait ? LEFTMOUSE : event->type;
  op->customdata = stroke;
  if (!wait && !stroke_begin(C, op, *stroke, float2(press))) {
    MEM_delete(stroke);
    op->customdata = nullptr;
    return OPERATOR_CANCELLED;
  }
  stroke->cursor = WM_cursor_overlay_activate(
      SPACE_VIEW3D, RGN_TYPE_WINDOW, nullptr, brush_cursor_draw, stroke);
  WM_event_add_modal_handler(C, op);
  if (wait) {
    stroke->autosave = WM_event_timer_add(CTX_wm_manager(C), CTX_wm_window(C), TIMER, 1.0);
    brush_status(C);
    ED_region_tag_redraw(region);
  }
  else {
    stroke_to(C, *stroke, event_mval(event));
  }
  return OPERATOR_RUNNING_MODAL;
}

void smooth_cancel(bContext *C, wmOperator *op)
{
  Stroke &stroke = *static_cast<Stroke *>(op->customdata);
  if (stroke.session) {
    edit_cancel(C, *stroke.session);
  }
  stroke_end(C, op);
}

wmOperatorStatus smooth_modal(bContext *C, wmOperator *op, const wmEvent *event)
{
  Stroke &stroke = *static_cast<Stroke *>(op->customdata);
  const Scene *scene = CTX_data_scene(C);
  const Object *ob = CTX_data_active_object(C);
  const std::shared_ptr<const Snapshot> snapshot = snapshot_get();
  if (!drag_view_valid(C) || CTX_wm_region(C) != stroke.region || !scene || !enabled_get(*scene) ||
      !view_edits_motion(*CTX_wm_view3d(C)) ||
      (ob && !ELEM(ob->mode, OB_MODE_OBJECT, OB_MODE_POSE)) ||
      /* Paths or their editing switched off under a waiting brush. */
      (!stroke.session && snapshot && !(snapshot->settings.paths && snapshot->settings.path_edit)))
  {
    smooth_cancel(C, op);
    return OPERATOR_CANCELLED;
  }
  if (ELEM(event->type, EVT_ESCKEY, RIGHTMOUSE) && event->val == KM_PRESS) {
    smooth_cancel(C, op);
    /* The strokes of a waiting brush have their own undo steps, nothing is left to push. */
    return OPERATOR_CANCELLED;
  }
  if (stroke.wait && ELEM(event->type, EVT_RETKEY, EVT_PADENTER) && event->val == KM_PRESS) {
    if (stroke.session && stroke_finish(C, op, stroke)) {
      ED_undo_push(C, op->type->name);
    }
    stroke_end(C, op);
    return OPERATOR_CANCELLED;
  }
  if (event->type == TIMER && stroke.autosave && event->customdata == stroke.autosave) {
    if (!stroke.session) {
      autosave_if_due(C);
    }
    return OPERATOR_RUNNING_MODAL;
  }
  const bool in_view = ED_area_find_region_xy_visual(CTX_wm_area(C), RGN_TYPE_ANY, event->xy) ==
                       stroke.region;
  /* The wheel sizes the brush and never reaches the view. Down is larger, as for the circle of
   * Circle Select and of proportional editing. While the brush waits the wheel still scrolls the
   * other regions and editors. */
  if (ELEM(event->type, WHEELUPMOUSE, WHEELDOWNMOUSE) && (stroke.session || in_view)) {
    brush_resize(C, stroke, event->type == WHEELDOWNMOUSE);
    return OPERATOR_RUNNING_MODAL;
  }
  const float2 mval(float(event->xy[0] - stroke.region->winrct.xmin),
                    float(event->xy[1] - stroke.region->winrct.ymin));
  if (!stroke.session) {
    /* Waiting: a press in the view starts a stroke, all else is for whoever wants it. */
    if (event->type == LEFTMOUSE && event->val == KM_PRESS && in_view) {
      refresh_now(C);
      stroke_begin(C, op, stroke, mval);
      return OPERATOR_RUNNING_MODAL;
    }
    return OPERATOR_PASS_THROUGH;
  }
  if (event->type == stroke.launch_event && event->val == KM_RELEASE) {
    stroke_to(C, stroke, mval);
    const bool changed = stroke_finish(C, op, stroke);
    if (!stroke.wait) {
      stroke_end(C, op);
      return changed ? OPERATOR_FINISHED : OPERATOR_CANCELLED;
    }
    if (changed) {
      ED_undo_push(C, op->type->name);
    }
    brush_status(C);
    refresh_now(C);
    ED_region_tag_redraw(CTX_wm_region(C));
    return OPERATOR_RUNNING_MODAL;
  }
  if (event->type == MOUSEMOVE) {
    stroke_to(C, stroke, mval);
    return OPERATOR_RUNNING_MODAL;
  }
  if (ISTIMER(event->type)) {
    return OPERATOR_PASS_THROUGH;
  }
  return OPERATOR_RUNNING_MODAL;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Keys
 * \{ */

/** A key at the current frame on every path that can be edited, for the menu and the Tool Shelf:
 * they have no point under the mouse. */
wmOperatorStatus insert_current_frame(bContext *C, wmOperator *op)
{
  const std::shared_ptr<const Snapshot> snapshot = snapshot_get();
  const Scene *scene = CTX_data_scene(C);
  if (!snapshot || !scene) {
    return OPERATOR_CANCELLED;
  }
  bool changed = false;
  for (const int pi : snapshot->paths.index_range()) {
    const PathData &path = *snapshot->paths[pi];
    const int i = scene->r.cfra - path.frame_start;
    KeyRef ref;
    /* A frame that has a key keeps it as it is. */
    if (!path.editable || i < 0 || i >= path.positions.size() ||
        (path.flags[i] & PATH_FRAME_KEY) || !pick_to_ref(*snapshot, {PickKind::Dot, pi, i}, ref))
    {
      continue;
    }
    changed |= insert_key_column(C, ref, op->reports);
  }
  return changed ? OPERATOR_FINISHED : OPERATOR_CANCELLED;
}

wmOperatorStatus insert_exec(bContext *C, wmOperator *op)
{
  if (RNA_boolean_get(op->ptr, "current_frame")) {
    const wmOperatorStatus status = insert_current_frame(C, op);
    refresh_now(C);
    return status;
  }
  KeyRef ref;
  if (!ref_get(op, ref)) {
    ref = menu_point();
    if (ref.object.empty()) {
      BKE_report(op->reports, RPT_ERROR, "Click a path point first");
      return OPERATOR_CANCELLED;
    }
    ref_set(op, ref);
  }
  return insert_key_column(C, ref, op->reports) ? OPERATOR_FINISHED : OPERATOR_CANCELLED;
}

/** The frame dot of \a snapshot at \a mval, also between two points of a path. */
bool dot_at(bContext *C, const Snapshot &snapshot, const float2 &mval, KeyRef &r_ref)
{
  ARegion *region = CTX_wm_region(C);
  PickHit hit = pick_path_point(C, region, snapshot, mval);
  if (hit.kind == PickKind::None) {
    hit = pick_path_segment(C, region, snapshot, mval);
  }
  if (hit.kind != PickKind::Dot || !pick_to_ref(snapshot, hit, r_ref)) {
    return false;
  }
  /* See #pick_at about names. */
  const ID *ob = BKE_libblock_find_name(CTX_data_main(C), ID_OB, r_ref.object.c_str());
  return ob && ob->session_uid == snapshot.paths[hit.path]->object_uid;
}

/** Select and activate the object or bone of the path when it is not selected (any more): the
 * first click of a double click selects what is behind the path, or nothing. */
void select_owner(bContext *C, const KeyRef &ref)
{
  Main *bmain = CTX_data_main(C);
  Object *ob = id_cast<Object *>(BKE_libblock_find_name(bmain, ID_OB, ref.object.c_str()));
  if (!ob) {
    return;
  }
  if (!ref.bone.empty()) {
    bPoseChannel *pchan = BKE_pose_channel_find_name(ob->pose, ref.bone.c_str());
    if ((ob->mode & OB_MODE_POSE) && pchan && !(pchan->flag & POSE_SELECTED)) {
      ED_pose_deselect_all_multi(C, SEL_DESELECT, false);
      ED_pose_bone_select(ob, pchan, true, true);
      ED_outliner_select_sync_from_pose_bone_tag(C);
    }
    return;
  }
  Scene *scene = CTX_data_scene(C);
  ViewLayer *view_layer = CTX_data_view_layer(C);
  BKE_view_layer_synced_ensure(*bmain, scene, view_layer);
  Base *base = BKE_view_layer_base_find(view_layer, ob);
  if (!base || (base->flag & BASE_SELECTED) || ob->mode != OB_MODE_OBJECT) {
    return;
  }
  object::base_deselect_all(*bmain, scene, view_layer, CTX_wm_view3d(C), SEL_DESELECT);
  object::base_select(base, object::BA_SELECT);
  if (BKE_view_layer_active_base_get(view_layer) != base) {
    object::base_activate(C, base);
  }
  DEG_id_tag_update(&scene->id, ID_RECALC_SELECT);
  WM_event_add_notifier(C, NC_SCENE | ND_OB_SELECT, scene);
  ED_outliner_select_sync_from_object_tag(C);
}

/**
 * The frame dot under a double click, also between two points of a path. Every other double click
 * goes on: away from the paths, on a key point or a handle (they do what a click does), and while
 * the paths can't be clicked.
 */
bool double_click_point(bContext *C, const wmEvent *event, KeyRef &r_ref)
{
  const View3D *v3d = CTX_wm_view3d(C);
  ARegion *region = CTX_wm_region(C);
  if (!v3d || !region || region->regiontype != RGN_TYPE_WINDOW || !view_edits_motion(*v3d)) {
    return false;
  }
  const float2 mval = event_mval(event);
  /* The first click may have changed the selection, and with it the paths: what counts is the path
   * that was there when the user aimed. */
  if (const std::shared_ptr<const Snapshot> before = snapshot_before_click()) {
    const Scene *scene = CTX_data_scene(C);
    if (scene && scene->id.session_uid == before->scene_uid && before->settings.paths &&
        before->settings.path_edit)
    {
      return dot_at(C, *before, mval, r_ref);
    }
  }
  const std::shared_ptr<const Snapshot> snapshot = snapshot_get();
  return snapshot && path_edit_available(C) && dot_at(C, *snapshot, mval, r_ref);
}

wmOperatorStatus insert_invoke(bContext *C, wmOperator *op, const wmEvent *event)
{
  if (!RNA_struct_property_is_set(op->ptr, "object") && event->type == LEFTMOUSE &&
      event->val == KM_DBL_CLICK)
  {
    KeyRef ref;
    if (!double_click_point(C, event, ref)) {
      return OPERATOR_PASS_THROUGH;
    }
    if (refused_while_playing(C, op)) {
      return OPERATOR_CANCELLED;
    }
    ref_set(op, ref);
    const wmOperatorStatus status = insert_exec(C, op);
    if (status == OPERATOR_FINISHED) {
      select_owner(C, ref);
    }
    refresh_now(C);
    return status;
  }
  /* From the keymap: the point under the mouse. From a menu: the point it was opened on. */
  if (!RNA_struct_property_is_set(op->ptr, "object") && event->type == LEFTMOUSE &&
      (event->modifier & KM_CTRL))
  {
    KeyRef ref;
    const PickHit hit = pick_at(C, event_mval(event), ref);
    if (hit.kind == PickKind::None) {
      return OPERATOR_PASS_THROUGH;
    }
    if (hit.kind != PickKind::Dot || refused_while_playing(C, op)) {
      return OPERATOR_CANCELLED;
    }
    ref_set(op, ref);
  }
  const wmOperatorStatus status = insert_exec(C, op);
  refresh_now(C);
  return status;
}

wmOperatorStatus delete_exec(bContext *C, wmOperator *op)
{
  KeyRef ref;
  const bool one = ref_get(op, ref);
  /* Only shown keys are deleted: which those are, as of now. */
  refresh_now(C);
  const bool changed = delete_key_columns(C, one ? &ref : nullptr, op->reports);
  refresh_now(C);
  return changed ? OPERATOR_FINISHED : OPERATOR_CANCELLED;
}

wmOperatorStatus handle_type_exec(bContext *C, wmOperator *op)
{
  refresh_now(C);
  const bool changed = set_handle_type_selected(C, RNA_enum_get(op->ptr, "type"), op->reports);
  refresh_now(C);
  return changed ? OPERATOR_FINISHED : OPERATOR_CANCELLED;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Pinned paths
 * \{ */

enum PinAction { PIN_ACTION_TOGGLE = 0, PIN_ACTION_PIN = 1, PIN_ACTION_UNPIN = 2 };

bool pin_poll(bContext *C)
{
  const Scene *scene = CTX_data_scene(C);
  if (!scene || !enabled_get(*scene)) {
    CTX_wm_operator_poll_msg_set(C, "Switch Motion View on first");
    return false;
  }
  if (!ID_IS_EDITABLE(&scene->id)) {
    CTX_wm_operator_poll_msg_set(C, "Cannot edit external library data");
    return false;
  }
  return true;
}

/** The paths meant: named ones, the point of the menu, else those of the selection. */
wmOperatorStatus pin_exec(bContext *C, wmOperator *op)
{
  Main *bmain = CTX_data_main(C);
  Scene *scene = CTX_data_scene(C);
  KeyRef ref;
  if (!ref_get(op, ref) && RNA_boolean_get(op->ptr, "point")) {
    ref = menu_point();
    ref_set(op, ref);
  }
  Vector<std::pair<Object *, std::string>> targets;
  if (!ref.object.empty()) {
    if (Object *ob = id_cast<Object *>(BKE_libblock_find_name(bmain, ID_OB, ref.object.c_str()))) {
      targets.append({ob, ref.bone});
    }
  }
  else {
    targets = selected_paths(C);
  }
  if (targets.is_empty()) {
    BKE_report(op->reports, RPT_ERROR, "Select a bone or object first");
    return OPERATOR_CANCELLED;
  }

  int action = RNA_enum_get(op->ptr, "action");
  if (action == PIN_ACTION_TOGGLE) {
    const Vector<Pin> pins = pins_resolved(*bmain, *scene);
    const bool all = std::all_of(targets.begin(), targets.end(), [&](const auto &target) {
      return std::any_of(pins.begin(), pins.end(), [&](const Pin &pin) {
        return pin.ob == target.first && pin.bone == target.second;
      });
    });
    action = all ? PIN_ACTION_UNPIN : PIN_ACTION_PIN;
  }
  bool changed = false;
  for (const auto &[ob, bone] : targets) {
    changed |= pin_set(*bmain, *scene, *ob, bone, action == PIN_ACTION_PIN);
  }
  if (!changed) {
    BKE_report(op->reports,
               RPT_INFO,
               action == PIN_ACTION_PIN ? "The path is already pinned" : "The path is not pinned");
    return OPERATOR_CANCELLED;
  }
  refresh_now(C);
  WM_event_add_notifier(C, NC_SPACE | ND_SPACE_VIEW3D, nullptr);
  return OPERATOR_FINISHED;
}

/** From a key press the path under the pointer is meant, a menu or button has no path there. */
wmOperatorStatus pin_invoke(bContext *C, wmOperator *op, const wmEvent *event)
{
  const ARegion *region = CTX_wm_region(C);
  if (!RNA_struct_property_is_set(op->ptr, "object") && !RNA_boolean_get(op->ptr, "point") &&
      ISKEYBOARD(event->type) && region && region->regiontype == RGN_TYPE_WINDOW &&
      CTX_wm_view3d(C))
  {
    KeyRef ref;
    if (pick_at(C, event_mval(event), ref).kind != PickKind::None && !ref.object.empty()) {
      ref_set(op, ref);
    }
  }
  return pin_exec(C, op);
}

bool pin_clear_poll(bContext *C)
{
  if (!pin_poll(C)) {
    return false;
  }
  if (!pins_exist(*CTX_data_scene(C))) {
    CTX_wm_operator_poll_msg_set(C, "No path is pinned");
    return false;
  }
  return true;
}

wmOperatorStatus pin_clear_exec(bContext *C, wmOperator * /*op*/)
{
  if (!pins_clear(*CTX_data_scene(C))) {
    return OPERATOR_CANCELLED;
  }
  refresh_now(C);
  WM_event_add_notifier(C, NC_SPACE | ND_SPACE_VIEW3D, nullptr);
  return OPERATOR_FINISHED;
}

/** \} */

}  // namespace

bool menu_point_pinned()
{
  return menu_pinned();
}

wmKeyMap *path_keymap_ensure(wmKeyConfig *keyconf)
{
  /* The items are in the keymap presets, all of them have this keymap. Items added here would be
   * lost when the presets are loaded. */
  return WM_keymap_ensure(keyconf, "3D View Motion Path", SPACE_VIEW3D, RGN_TYPE_WINDOW);
}

}  // namespace ed::motion_view

void ANIM_OT_motion_path_select(wmOperatorType *ot)
{
  using namespace ed::motion_view;
  ot->name = "Select Path Key";
  ot->idname = "ANIM_OT_motion_path_select";
  ot->description = "Select the key of a motion path point, also in the animation editors";
  ot->exec = select_exec;
  ot->invoke = select_invoke;
  ot->poll = path_poll;
  ot->flag = OPTYPE_UNDO;
  ref_properties(ot);
  rna::StructBuilder srna = ot->srna;
  srna.add_bool("toggle")
      .label("Toggle")
      .description("Add the key to the selection or remove it")
      .skip_save();
  srna.add_bool("menu").label("Menu").description("Open the menu of the path point").skip_save();
}

void ANIM_OT_motion_path_select_all(wmOperatorType *ot)
{
  using namespace ed::motion_view;
  ot->name = "Select All Path Keys";
  ot->idname = "ANIM_OT_motion_path_select_all";
  ot->description = "Select or deselect the keys of all shown motion paths";
  ot->exec = select_all_exec;
  ot->poll = path_poll;
  ot->flag = OPTYPE_REGISTER | OPTYPE_UNDO;
  WM_operator_properties_select_all(ot);
}

void ANIM_OT_motion_path_select_box(wmOperatorType *ot)
{
  using namespace ed::motion_view;
  ot->name = "Box Select Path Keys";
  ot->idname = "ANIM_OT_motion_path_select_box";
  ot->description =
      "Select the key points of the motion paths in a box, Shift adds, Ctrl takes away";
  ot->invoke = box_invoke;
  ot->modal = box_modal;
  ot->exec = box_exec;
  ot->cancel = WM_gesture_box_cancel;
  ot->poll = path_poll;
  ot->flag = OPTYPE_UNDO;
  WM_operator_properties_gesture_box(ot);
  /* Not the usual "mode" property: the gesture code overwrites that one with "Extend" or
   * "Subtract" at the end of every box, and this box sets the selection unless a key is held. */
  static const EnumPropertyItem action_items[] = {
      {SEL_OP_SET, "SET", 0, "Set", "Set a new selection"},
      {SEL_OP_ADD, "ADD", 0, "Extend", "Extend existing selection"},
      {SEL_OP_SUB, "SUB", 0, "Subtract", "Subtract existing selection"},
  };
  rna::StructBuilder srna = ot->srna;
  srna.add_enum("action").label("Mode").items(action_items).default_value(SEL_OP_SET).skip_save();
}

void ANIM_OT_motion_path_edit(wmOperatorType *ot)
{
  using namespace ed::motion_view;
  ot->name = "Edit Motion Path";
  ot->idname = "ANIM_OT_motion_path_edit";
  ot->description =
      "Drag a motion path point: move the key, with Ctrl in time, with Alt between its neighbors";
  ot->exec = edit_exec;
  ot->invoke = edit_invoke;
  ot->modal = edit_modal;
  ot->cancel = edit_cancel_op;
  ot->poll = path_poll;
  ot->flag = OPTYPE_REGISTER | OPTYPE_UNDO | OPTYPE_BLOCKING;
  rna::StructBuilder srna = ot->srna;
  srna.add_enum("kind")
      .label("Edit")
      .description("What the drag changes")
      .items(edit_kind_items)
      .default_value(int(EditKind::Move))
      .skip_save();
  ref_properties(ot);
  srna.add_bool("slide_ctrl_shift")
      .label("Slide with Ctrl Shift")
      .description("For keymaps that use Alt to navigate: Ctrl and Shift slide the key")
      .skip_save();
  srna.add_int("side").label("Side").description("Left or right handle").range(0, 1).skip_save();
  srna.add_float_array("delta", 3, PROP_TRANSLATION)
      .label("Move")
      .description("Movement of the path point")
      .range(-FLT_MAX, FLT_MAX)
      .soft_range(-100.0f, 100.0f)
      .skip_save();
  srna.add_int("frame_delta")
      .label("Frames")
      .description("Frames the key moves in time")
      .range(INT_MIN, INT_MAX)
      .soft_range(-1000, 1000)
      .skip_save();
  srna.add_float("frame_at")
      .label("Along")
      .description("Frame of the path that is aimed at")
      .range(-FLT_MAX, FLT_MAX)
      .soft_range(-10000.0f, 10000.0f)
      .skip_save();
  srna.add_float_array("position", 3, PROP_TRANSLATION)
      .label("Handle")
      .description("Where the handle goes")
      .range(-FLT_MAX, FLT_MAX)
      .soft_range(-100.0f, 100.0f)
      .skip_save();
}

void ANIM_OT_motion_path_smooth(wmOperatorType *ot)
{
  using namespace ed::motion_view;
  ot->name = "Smooth Motion Path";
  ot->idname = "ANIM_OT_motion_path_smooth";
  ot->description =
      "Brush over motion paths to even out their keys, the longer the stroke the smoother. The "
      "mouse wheel changes the radius";
  ot->invoke = smooth_invoke;
  ot->modal = smooth_modal;
  ot->cancel = smooth_cancel;
  ot->poll = path_poll;
  /* Not blocking: the continuous grab would warp the pointer away from the brush circle. */
  ot->flag = OPTYPE_UNDO;
}

void ANIM_OT_motion_path_key_insert(wmOperatorType *ot)
{
  using namespace ed::motion_view;
  ot->name = "Insert Path Key";
  ot->idname = "ANIM_OT_motion_path_key_insert";
  ot->description = "Insert a key on the motion path without changing the motion";
  ot->exec = insert_exec;
  ot->invoke = insert_invoke;
  ot->poll = path_poll;
  ot->flag = OPTYPE_REGISTER | OPTYPE_UNDO;
  ref_properties(ot);
  rna::StructBuilder srna = ot->srna;
  srna.add_bool("current_frame")
      .label("Current Frame")
      .description("Insert at the current frame on all shown paths")
      .skip_save();
}

void ANIM_OT_motion_path_key_delete(wmOperatorType *ot)
{
  using namespace ed::motion_view;
  ot->name = "Delete Path Keys";
  ot->idname = "ANIM_OT_motion_path_key_delete";
  ot->description = "Delete all keys of the bone or object at the selected path points";
  ot->exec = delete_exec;
  ot->poll = path_poll;
  ot->flag = OPTYPE_REGISTER | OPTYPE_UNDO;
  ref_properties(ot);
}

void ANIM_OT_motion_path_pin(wmOperatorType *ot)
{
  using namespace ed::motion_view;
  static const EnumPropertyItem actions[] = {
      {PIN_ACTION_TOGGLE, "TOGGLE", 0, "Toggle", ""},
      {PIN_ACTION_PIN, "PIN", 0, "Pin", ""},
      {PIN_ACTION_UNPIN, "UNPIN", 0, "Unpin", ""},
  };
  ot->name = "Pin Path";
  ot->idname = "ANIM_OT_motion_path_pin";
  ot->description =
      "Keep the motion path of the selected bones or objects on screen after you select something "
      "else";
  ot->exec = pin_exec;
  ot->invoke = pin_invoke;
  ot->poll = pin_poll;
  ot->flag = OPTYPE_REGISTER | OPTYPE_UNDO;
  ref_properties(ot);
  rna::StructBuilder srna = ot->srna;
  srna.add_enum("action")
      .label("Action")
      .items(actions)
      .default_value(PIN_ACTION_TOGGLE)
      .skip_save();
  srna.add_bool("point")
      .label("Menu Point")
      .description("The path of the point the menu was opened on")
      .skip_save();
}

void ANIM_OT_motion_path_pin_clear(wmOperatorType *ot)
{
  using namespace ed::motion_view;
  ot->name = "Clear Pinned Paths";
  ot->idname = "ANIM_OT_motion_path_pin_clear";
  ot->description = "Unpin all motion paths, only the selection keeps its paths";
  ot->exec = pin_clear_exec;
  ot->poll = pin_clear_poll;
  ot->flag = OPTYPE_REGISTER | OPTYPE_UNDO;
}

void ANIM_OT_motion_path_handle_type(wmOperatorType *ot)
{
  using namespace ed::motion_view;
  static const EnumPropertyItem items[] = {
      {HD_FREE, "FREE", ICON_HANDLE_FREE, "Free", ""},
      {HD_ALIGN, "ALIGNED", ICON_HANDLE_ALIGNED, "Aligned", ""},
      {HD_VECT, "VECTOR", ICON_HANDLE_VECTOR, "Vector", ""},
      {HD_AUTO, "AUTO", ICON_HANDLE_AUTO, "Automatic", ""},
      {HD_AUTO_ANIM, "AUTO_CLAMPED", ICON_HANDLE_AUTOCLAMPED, "Auto Clamped", ""},
  };
  ot->name = "Set Path Handle Type";
  ot->idname = "ANIM_OT_motion_path_handle_type";
  ot->description = "Set the handle type of the selected keys of the motion paths";
  ot->exec = handle_type_exec;
  ot->poll = path_poll;
  ot->flag = OPTYPE_REGISTER | OPTYPE_UNDO;
  rna::StructBuilder srna = ot->srna;
  srna.add_enum("type")
      .label("Type")
      .description("Handle type")
      .items(items)
      .default_value(HD_ALIGN);
}

}  // namespace blender
