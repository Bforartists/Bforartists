/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup spview3d
 *
 * BFA - Motion View: the gizmo of the editable motion paths. BFA-only, see
 * ED_anim_motion_path.hh.
 *
 * One gizmo per 3D view covers all points of all paths: it hit-tests them itself and the gizmo
 * system gives it its own keymap while the mouse is on one. Everywhere else every click, drag and
 * key goes on as without it. One gizmo per point would be far too many.
 *
 * The rule for what a press does, "what lights up is what drags": a highlighted path point or line
 * edits the path. Only a handle of the transform gizmo that is really under the pointer (an arrow,
 * a plane, a ring) comes first, except right on a key point: a drag there always edits the path.
 * The centre disc comes first too, except over a key point, which lies exactly there on a keyed
 * frame. Anywhere else the active tool works as always. The hover highlight of the runtime follows
 * the same decision (#edit_pick_report).
 *
 * The gizmo is the editing half of Motion View: it is only there with Show Overlays and Show
 * Gizmos (#view_edits_motion). The window manager would pick it also with gizmos hidden, its poll
 * keeps it out.
 *
 * The group is linked before the transform gizmo groups (`space_view3d.cc`): the window manager
 * stops at the first gizmo that answers, so this one looks for their handles itself
 * (#transform_handle_under) and steps aside for them.
 *
 * Drawing: the paths and key points are drawn by the overlay, this draws what belongs to the
 * interaction on top: handles of selected keys, the highlight, the dragged point and the guide
 * arc. It only reads the immutable snapshot, on the main thread.
 *
 * Also here, as the other view drawing of Motion View: the cache state and notices as text at the
 * top left of the view (#draw_view_status).
 *
 * Handles look like those of curve Edit Mode: the theme's handle colour of their type, its vertex
 * colours and Vertex Size for the end points, its Edge Width for the lines. Like the overlays
 * they are smoothed with the Overlay Smooth Wires preference only.
 */

#include "BLI_listbase.hh"
#include "BLI_math_vector.hh"
#include "BLI_rect.hh"
#include "BLI_string.hh"

#include "DNA_curve_types.h"
#include "DNA_scene_types.h"
#include "DNA_userdef_types.h"
#include "DNA_view3d_types.h"
#include "DNA_windowmanager_types.h"
#include "DNA_workspace_types.h"

#include "BKE_context.hh"
#include "BKE_screen.hh"
#include "BKE_wm_runtime.hh"

#include "BLF_api.hh"

#include "GPU_framebuffer.hh"
#include "GPU_immediate.hh"
#include "GPU_matrix.hh"
#include "GPU_select.hh"
#include "GPU_state.hh"
#include "GPU_viewport.hh"

#include "UI_resources.hh"

#include "WM_api.hh"
#include "WM_toolsystem.hh"
#include "WM_types.hh"

#include "ED_anim_motion_path.hh"
#include "ED_anim_motion_view.hh"
#include "ED_screen.hh"
#include "ED_view3d.hh"

#include "view3d_intern.hh" /* own include */

namespace blender {

namespace {

struct MotionPathGizmo {
  wmGizmo gizmo;
  /** The point under the mouse, of the last test. */
  ed::motion_view::PickHit hit;
};

enum class TransformHandle : int8_t {
  None = 0,
  /** The centre disc of the move or scale gizmo. */
  Center = 1,
  /** An arrow, plane square, ring or cage handle. */
  Handle = 2,
};

/* At UI scale 1, in pixels: this close the pointer is right on a key point or on the pivot of the
 * transform gizmo, not just within their reach. */
constexpr float ON_POINT = 8.0f;
/* At UI scale 1, in pixels: keys closer than this, each with a reach of twice #ON_POINT, cover
 * more than about 40% of a handle that lies along them, see #keys_are_dense. */
constexpr float DENSE_KEYS = 40.0f;

/**
 * What of the transform gizmos is under the mouse, found the way the window manager finds it: by
 * drawing their selection shapes into the GPU select buffer at the pointer. Only these gizmos
 * know their shapes, a distance to the gizmo centre would take away far more than the handles
 * (dots and lines of the path pass through the object, and so through its gizmo).
 *
 * The big disc of the trackball rotation is left out: it is not drawn until hovered and covers the
 * whole inside of the rotate gizmo.
 */
TransformHandle transform_handle_under(bContext *C, ARegion *region, const float2 &mval)
{
  wmGizmoMap *gzmap = region->runtime->gizmo_map;
  View3D *v3d = CTX_wm_view3d(C);
  wmWindow *win = CTX_wm_window(C);
  if (!gzmap || !v3d || !win) {
    return TransformHandle::None;
  }
  Vector<wmGizmo *, 64> gizmos;
  for (const char *idname : {"VIEW3D_GGT_xform_gizmo",
                             "VIEW3D_GGT_xform_gizmo_context",
                             "VIEW3D_GGT_xform_cage",
                             "VIEW3D_GGT_xform_shear"})
  {
    wmGizmoGroup *group = WM_gizmomap_group_find(gzmap, idname);
    if (!group || group->hide.any != 0 || !WM_gizmo_group_type_poll(C, group->type)) {
      continue;
    }
    for (wmGizmo &gz : group->gizmos) {
      if (!(gz.flag & (WM_GIZMO_HIDDEN | WM_GIZMO_HIDDEN_SELECT | WM_GIZMO_SELECT_BACKGROUND)) &&
          gz.type->draw_select)
      {
        gizmos.append(&gz);
      }
    }
  }
  GPUViewport *viewport = WM_draw_region_get_viewport(region);
  if (gizmos.is_empty() || !viewport) {
    return TransformHandle::None;
  }

  gpu::FrameBuffer *depth_fb = nullptr;
  GPU_framebuffer_ensure_config(
      &depth_fb,
      {GPU_ATTACHMENT_TEXTURE(GPU_viewport_depth_texture(viewport)), GPU_ATTACHMENT_NONE});
  GPU_framebuffer_bind(depth_fb);

  Depsgraph *depsgraph = CTX_data_depsgraph_pointer(C);
  wmWindowManager *wm = CTX_wm_manager(C);
  /* The small radius of the window manager's own first try: on the handle, not beside it. */
  rcti rect;
  const int co[2] = {int(mval.x), int(mval.y)};
  BLI_rcti_init_pt_radius(&rect, co, int(3.0f * UI_SCALE_FAC));
  ED_view3d_draw_setup_view(
      wm, win, depsgraph, CTX_data_scene(C), region, v3d, nullptr, nullptr, &rect);
  GPUSelectBuffer buffer;
  GPU_select_begin(&buffer, &rect, GPU_SELECT_ALL, 0);
  GPU_depth_test(GPU_DEPTH_NONE);
  for (const int i : gizmos.index_range()) {
    /* The select id of the window manager: the last 8 bits are the part of the gizmo. */
    gizmos[i]->type->draw_select(C, gizmos[i], i << 8);
  }
  const int hits = GPU_select_end();
  ED_view3d_draw_setup_view(
      wm, win, depsgraph, CTX_data_scene(C), region, v3d, nullptr, nullptr, nullptr);
  GPU_framebuffer_restore();
  GPU_framebuffer_free(depth_fb);

  /* At the pivot the centre comes first, as for the window manager (its disc has a select bias).
   * Without this no key there can be dragged with the Transform and Rotate tools in an axis
   * aligned view: their rings are seen edge-on, as lines through the pivot. On the frames after
   * the last key the object stands exactly on that key. */
  float pivot[2];
  const bool at_pivot = ED_view3d_project_float_global(region,
                                                       gizmos.first()->matrix_basis[3],
                                                       pivot,
                                                       V3D_PROJ_TEST_CLIP_NEAR) ==
                            V3D_PROJ_RET_OK &&
                        math::distance(float2(pivot), mval) < ON_POINT * UI_SCALE_FAC;

  TransformHandle result = TransformHandle::None;
  for (const GPUSelectResult &hit : buffer.storage.as_span().take_front(std::max(hits, 0))) {
    const int i = int(hit.id >> 8);
    if (i < 0 || i >= gizmos.size()) {
      continue;
    }
    /* Only the centre discs are primitive gizmos. */
    if (!at_pivot && !STREQ(gizmos[i]->type->idname, "GIZMO_GT_primitive_3d")) {
      return TransformHandle::Handle;
    }
    result = TransformHandle::Center;
  }
  return result;
}

/** A tool that places or draws wherever the pointer is. */
bool tool_uses_any_point(const bContext *C)
{
  const bToolRef *tref = WM_toolsystem_ref_from_context(C);
  if (!tref) {
    return false;
  }
  const StringRef idname = tref->idname;
  return idname == "builtin.cursor" || idname.startswith("builtin.annotate");
}

/**
 * True when the key at \a point has another key of its path closer on screen than #DENSE_KEYS:
 * baked or captured motion, keys on every few frames. A handle that lies along such a path would
 * be covered by key points over most of its length and could not be grabbed, so there the key
 * gives way. Only the neighbors in time are looked at, past those on the same spot: a held pose
 * has two keys there, and they cover no more of the handle than one.
 */
bool keys_are_dense(const ARegion *region, const ed::motion_view::PathData &path, const int point)
{
  using namespace ed::motion_view;
  float co[2];
  if (ED_view3d_project_float_global(region, path.positions[point], co, V3D_PROJ_TEST_CLIP_NEAR) !=
      V3D_PROJ_RET_OK)
  {
    return false;
  }
  for (const int step : {-1, 1}) {
    for (int i = point + step; path.positions.index_range().contains(i); i += step) {
      if (!(path.flags[i] & PATH_FRAME_KEY)) {
        continue;
      }
      float other[2];
      if (ED_view3d_project_float_global(
              region, path.positions[i], other, V3D_PROJ_TEST_CLIP_NEAR) != V3D_PROJ_RET_OK)
      {
        break;
      }
      const float distance = math::distance(float2(co), float2(other));
      if (distance < ON_POINT * UI_SCALE_FAC) {
        continue;
      }
      if (distance < DENSE_KEYS * UI_SCALE_FAC) {
        return true;
      }
      break;
    }
  }
  return false;
}

int motion_path_test_select(bContext *C, wmGizmo *gz, const int mval[2])
{
  using namespace ed::motion_view;
  MotionPathGizmo &self = *reinterpret_cast<MotionPathGizmo *>(gz);
  const std::shared_ptr<const Snapshot> snapshot = snapshot_get();
  if (!snapshot) {
    return -1;
  }
  ARegion *region = CTX_wm_region(C);
  const float2 co{float(mval[0]), float(mval[1])};
  PickHit hit = pick_path_target(C, region, *snapshot, co);
  bool blocked = false;
  /* With the 3D Cursor or an Annotate tool a path line (dots are part of it) is left to the tool,
   * only what is clearly grabbed stays the path's: key points and handles. */
  const bool on_line = hit.kind == PickKind::Dot || (hit.kind == PickKind::Key && hit.on_line);
  if (on_line && tool_uses_any_point(C)) {
    hit = {};
    blocked = true;
  }
  if (hit.kind != PickKind::None) {
    const TransformHandle handle = transform_handle_under(C, region, co);
    /* A key point is small and what was aimed at, a handle has room elsewhere. Not between dense
     * keys, see #keys_are_dense. */
    const bool on_key = hit.kind == PickKind::Key && !hit.on_line &&
                        hit.distance < ON_POINT * UI_SCALE_FAC &&
                        !keys_are_dense(region, *snapshot->paths[hit.path], hit.point);
    if ((handle == TransformHandle::Handle && !on_key) ||
        (handle == TransformHandle::Center && (hit.kind != PickKind::Key || hit.on_line)))
    {
      hit = {};
      blocked = true;
    }
  }
  edit_pick_report(region, co, hit, blocked);
  if (hit.kind == PickKind::None) {
    return -1;
  }
  self.hit = hit;
  /* The number only has to differ between points, a change redraws. */
  return (hit.path % 1024) * 65536 * 8 + (hit.point % 65536) * 8 + int(hit.kind) * 2 + hit.side;
}

/**
 * While an animation plays the window manager asks no 3D gizmo (#WM_gizmo_context_check_drawstep),
 * so a drag on a path point would reach the active tool and move the object. A second gizmo, a 2D
 * one that only exists during playback, takes the press on the points. It draws nothing, and the
 * path operators it starts refuse to edit while playing. Handles are not drawn then, not taken.
 */
int motion_path_playback_test_select(bContext *C, wmGizmo * /*gz*/, const int mval[2])
{
  using namespace ed::motion_view;
  const std::shared_ptr<const Snapshot> snapshot = snapshot_get();
  if (!snapshot) {
    return -1;
  }
  const float2 co{float(mval[0]), float(mval[1])};
  const PickHit hit = pick_path_target(C, CTX_wm_region(C), *snapshot, co);
  const bool on_line = hit.kind == PickKind::Dot || (hit.kind == PickKind::Key && hit.on_line);
  if (hit.kind == PickKind::None || hit.kind == PickKind::Handle ||
      (on_line && tool_uses_any_point(C)))
  {
    return -1;
  }
  return 0;
}

void motion_path_playback_draw(const bContext * /*C*/, wmGizmo * /*gz*/) {}

bool motion_path_playback_group_poll(const bContext *C, wmGizmoGroupType * /*gzgt*/)
{
  return CTX_wm_view3d(C) && ED_screen_animation_playing(CTX_wm_manager(C)) &&
         ed::motion_view::path_edit_available(C);
}

void motion_path_playback_group_setup(const bContext * /*C*/, wmGizmoGroup *gzgroup)
{
  wmGizmo *gz = WM_gizmo_new("VIEW3D_GT_motion_path_playback", gzgroup, nullptr);
  WM_gizmo_set_flag(gz, WM_GIZMO_NO_TOOLTIP, true);
}

void draw_points(const Span<float3> points, const float size, const float color[4])
{
  if (points.is_empty()) {
    return;
  }
  GPUVertFormat *format = immVertexFormat();
  const uint pos = GPU_vertformat_attr_add(format, "pos", gpu::VertAttrType::SFLOAT_32_32_32);
  immBindBuiltinProgram(GPU_SHADER_3D_POINT_UNIFORM_COLOR);
  immUniform1f("size", size);
  immUniformColor4fv(color);
  immBegin(GPU_PRIM_POINTS, uint(points.size()));
  for (const float3 &point : points) {
    immVertex3fv(pos, point);
  }
  immEnd();
  immUnbindProgram();
}

void draw_lines(const Span<float3> pairs,
                const float width,
                const float color[4],
                const bool strip)
{
  if (pairs.size() < 2) {
    return;
  }
  GPUVertFormat *format = immVertexFormat();
  const uint pos = GPU_vertformat_attr_add(format, "pos", gpu::VertAttrType::SFLOAT_32_32_32);
  immBindBuiltinProgram(GPU_SHADER_3D_POLYLINE_UNIFORM_COLOR);
  float viewport[4];
  GPU_viewport_size_get_f(viewport);
  immUniform2fv("viewportSize", &viewport[2]);
  immUniform1f("lineWidth", width);
  immUniformColor4fv(color);
  immBegin(strip ? GPU_PRIM_LINE_STRIP : GPU_PRIM_LINES, uint(pairs.size()));
  for (const float3 &point : pairs) {
    immVertex3fv(pos, point);
  }
  immEnd();
  immUnbindProgram();
}

/** Round points with a smooth edge or a hard one, as the Overlay Smooth Wires preference says. */
void draw_handle_point(const float3 &point, const float size, const float color[4])
{
  GPUVertFormat *format = immVertexFormat();
  const uint pos = GPU_vertformat_attr_add(format, "pos", gpu::VertAttrType::SFLOAT_32_32_32);
  if (U.gpu_flag & USER_GPU_FLAG_OVERLAY_SMOOTH_WIRE) {
    immBindBuiltinProgram(GPU_SHADER_3D_POINT_UNIFORM_SIZE_UNIFORM_COLOR_AA);
    immUniform1f("size", size);
    immUniformColor4fv(color);
    immBegin(GPU_PRIM_POINTS, 1);
  }
  else {
    const uint col = GPU_vertformat_attr_add(
        format, "color", gpu::VertAttrType::SFLOAT_32_32_32_32);
    const uint siz = GPU_vertformat_attr_add(format, "size", gpu::VertAttrType::SFLOAT_32);
    immBindBuiltinProgram(GPU_SHADER_3D_POINT_VARYING_SIZE_VARYING_COLOR);
    immBegin(GPU_PRIM_POINTS, 1);
    immAttr4fv(col, color);
    immAttr1f(siz, size);
  }
  immVertex3fv(pos, point);
  immEnd();
  immUnbindProgram();
}

/** Theme colour of a handle of the type, selected keys use the selection colours. */
int handle_color(const int type)
{
  switch (type) {
    case HD_FREE:
      return TH_HANDLE_SEL_FREE;
    case HD_AUTO:
      return TH_HANDLE_SEL_AUTO;
    case HD_VECT:
      return TH_HANDLE_SEL_VECT;
    case HD_AUTO_ANIM:
      return TH_HANDLE_SEL_AUTOCLAMP;
    default:
      return TH_HANDLE_SEL_ALIGN;
  }
}

void motion_path_draw(const bContext *C, wmGizmo *gz)
{
  using namespace ed::motion_view;
  const std::shared_ptr<const Snapshot> snapshot = snapshot_get();
  if (!snapshot) {
    return;
  }
  const MotionPathGizmo &self = *reinterpret_cast<MotionPathGizmo *>(gz);
  const float scale = UI_SCALE_FAC;
  const float vertex = std::max(ui::theme::get_value_f(TH_VERTEX_SIZE), 3.0f) * scale;
  const EditFeedback *feedback = edit_feedback_get();

  GPU_blend(GPU_BLEND_ALPHA);
  const GPUDepthTest depth = GPU_depth_test_get();
  GPU_depth_test(GPU_DEPTH_NONE);
  GPU_program_point_size(true);
  const bool line_smooth = GPU_line_smooth_get();
  GPU_line_smooth((U.gpu_flag & USER_GPU_FLAG_OVERLAY_SMOOTH_WIRE) != 0);
  float color[4];

  /* The guide: the arc from before the edit. In a time slip or a spacing edit the path keeps its
   * shape, so the guide lies right on it: a band wider than the path line in the highlight colour,
   * see-through so the frame dots, which show the timing, stay readable under it. */
  if (feedback && feedback->guide.size() > 1 && feedback->kind != EditKind::Move) {
    ui::theme::get_color_4fv(TH_GIZMO_HI, color);
    color[3] = 0.45f;
    draw_lines(feedback->guide, 4.0f * line_scale(), color, true);
  }

  /* The locked axis or plane of a move, through the point where the drag began. */
  if (feedback && !feedback->lock_dirs.is_empty() && feedback->lock_region == CTX_wm_region(C)) {
    const RegionView3D *rv3d = CTX_wm_region_view3d(C);
    /* Long enough to leave the view on both sides at any zoom. */
    const float reach = std::max(rv3d ? rv3d->dist * 20.0f : 0.0f, 100.0f);
    for (const int i : feedback->lock_dirs.index_range()) {
      ui::theme::get_color_4fv(TH_AXIS_X + feedback->lock_axis[i], color);
      color[3] = 1.0f;
      const float3 line[2] = {feedback->lock_origin - feedback->lock_dirs[i] * reach,
                              feedback->lock_origin + feedback->lock_dirs[i] * reach};
      draw_lines(Span(line, 2), 1.5f * line_scale(), color, false);
    }
  }

  /* The sizes of curve Edit Mode, as the overlay engine computes them. */
  const float handle_width = std::max(1.0f, ui::theme::get_value_f(TH_EDGE_WIDTH)) * line_scale();
  const float handle_size = 2.0f * U.pixelsize *
                            std::max(1.0f,
                                     ui::theme::get_value_f(TH_VERTEX_SIZE) * float(M_SQRT2) *
                                         0.5f);

  /* The overlay draws the paths of shown objects only, handles without a path must not stay. */
  const Set<uint32_t> visible = view_visible_objects(C);
  for (const int pi : snapshot->paths.index_range()) {
    const std::shared_ptr<const PathData> &path = snapshot->paths[pi];
    /* A faint path (Focus on Active) has no handles. */
    if (path->handles.is_empty() || snapshot->is_faint(pi, CTX_wm_view3d(C)) ||
        !visible.contains(path->object_uid))
    {
      continue;
    }
    for (const PathHandle &handle : path->handles) {
      for (const int side : IndexRange(2)) {
        if (!handle.has[side]) {
          continue;
        }
        ui::theme::get_color_4fv(handle_color(handle.type[side]), color);
        color[3] = 1.0f;
        const float3 line[2] = {handle.key, handle.pos[side]};
        draw_lines(Span(line, 2), handle_width, color, false);
        ui::theme::get_color_4fv(handle.selected[side] ? TH_VERTEX_SELECT : TH_VERTEX, color);
        color[3] = 1.0f;
        draw_handle_point(handle.pos[side], handle_size, color);
      }
    }
  }

  /* The dragged point, else the point under the mouse. */
  float3 point;
  bool have = false;
  int color_id = TH_GIZMO_HI;
  if (feedback) {
    /* The brush has its circle at the cursor, no point of its own. */
    for (const std::shared_ptr<const PathData> &path : snapshot->paths) {
      const int i = snapshot->hover_frame - path->frame_start;
      if (feedback->kind != EditKind::Smooth && path->subject_id == snapshot->hover_subject &&
          path->label == snapshot->hover_label && i >= 0 && i < path->positions.size())
      {
        point = path->positions[i];
        have = true;
        color_id = feedback->kind == EditKind::Spacing ? TH_GIZMO_SECONDARY : TH_GIZMO_PRIMARY;
      }
    }
  }
  else if ((gz->state & WM_GIZMO_STATE_HIGHLIGHT) && self.hit.path >= 0 &&
           self.hit.path < snapshot->paths.size())
  {
    const PathData &path = *snapshot->paths[self.hit.path];
    if (self.hit.point >= 0 && self.hit.point < path.positions.size()) {
      if (self.hit.kind == PickKind::Handle) {
        for (const PathHandle &handle : path.handles) {
          if (handle.frame == path.frame_start + self.hit.point) {
            point = handle.pos[self.hit.side];
            have = true;
          }
        }
      }
      else {
        point = path.positions[self.hit.point];
        have = true;
      }
    }
  }
  if (have) {
    ui::theme::get_color_4fv(color_id, color);
    color[3] = 1.0f;
    draw_points(Span(&point, 1), vertex * 3.0f, color);
  }

  GPU_line_smooth(line_smooth);
  GPU_program_point_size(false);
  GPU_depth_test(depth);
  GPU_blend(GPU_BLEND_NONE);
}

bool motion_path_group_poll(const bContext *C, wmGizmoGroupType * /*gzgt*/)
{
  return CTX_wm_view3d(C) && ed::motion_view::path_edit_available(C);
}

void motion_path_group_setup(const bContext * /*C*/, wmGizmoGroup *gzgroup)
{
  wmGizmo *gz = WM_gizmo_new("VIEW3D_GT_motion_path", gzgroup, nullptr);
  WM_gizmo_set_flag(gz, WM_GIZMO_NO_TOOLTIP, true);
}

wmKeyMap *motion_path_setup_keymap(const wmGizmoGroupType * /*gzgt*/, wmKeyConfig *kc)
{
  return ed::motion_view::path_keymap_ensure(kc);
}

}  // namespace

namespace ed::motion_view {

void draw_view_status(const bContext *C,
                      const BLFStyle &font_style,
                      const BLFDrawParams &params,
                      const int xoffset,
                      int *yoffset,
                      const int line_height)
{
  const std::shared_ptr<const Snapshot> snapshot = snapshot_get();
  const View3D *v3d = CTX_wm_view3d(C);
  const Scene *scene = CTX_data_scene(C);
  const ARegion *region = CTX_wm_region(C);
  if (!snapshot || !v3d || !scene || !region || snapshot->scene_uid != scene->id.session_uid ||
      !snapshot->settings.status_text || (v3d->overlay.flag & V3D_OVERLAY_HIDE_TEXT) ||
      (v3d->overlay.flag & V3D_OVERLAY_HIDE_MOTION_PATHS))
  {
    return;
  }
  /* Quad view: in the top left quarter only, like the statistics. */
  if (region->alignment == RGN_ALIGN_QSPLIT &&
      region->runtime->quadview_index != bke::ARegionQuadviewIndex::TopLeft)
  {
    return;
  }
  std::string text = snapshot->status;
  for (const std::string &notes : {notices_get(*scene), pointer_note_get(*scene, CTX_wm_area(C))})
  {
    if (!notes.empty()) {
      text += (text.empty() ? "" : "\n") + notes;
    }
  }
  BLFDrawParams line_params = params;
  StringRef rest = text;
  while (!rest.is_empty()) {
    const int64_t end = rest.find('\n');
    const StringRef line = end == StringRef::not_found ? rest : rest.substr(0, end);
    rest = end == StringRef::not_found ? StringRef() : rest.drop_prefix(end + 1);
    *yoffset -= line_height;
    line_params.position = float3(xoffset, *yoffset, 0.0f);
    BLF_draw(font_style, line_params, line);
  }
}

}  // namespace ed::motion_view

void VIEW3D_GT_motion_path(wmGizmoType *gzt)
{
  gzt->idname = "VIEW3D_GT_motion_path";
  gzt->test_select = motion_path_test_select;
  gzt->draw = motion_path_draw;
  gzt->struct_size = sizeof(MotionPathGizmo);
}

void VIEW3D_GGT_motion_path(wmGizmoGroupType *gzgt)
{
  gzgt->name = "Motion Path";
  gzgt->idname = "VIEW3D_GGT_motion_path";
  gzgt->flag = WM_GIZMOGROUPTYPE_3D | WM_GIZMOGROUPTYPE_PERSISTENT |
               WM_GIZMOGROUPTYPE_DRAW_MODAL_ALL;
  gzgt->gzmap_params.spaceid = SPACE_VIEW3D;
  gzgt->gzmap_params.regionid = RGN_TYPE_WINDOW;
  gzgt->poll = motion_path_group_poll;
  gzgt->setup = motion_path_group_setup;
  gzgt->setup_keymap = motion_path_setup_keymap;
}

void VIEW3D_GT_motion_path_playback(wmGizmoType *gzt)
{
  gzt->idname = "VIEW3D_GT_motion_path_playback";
  gzt->test_select = motion_path_playback_test_select;
  gzt->draw = motion_path_playback_draw;
  gzt->struct_size = sizeof(wmGizmo);
}

void VIEW3D_GGT_motion_path_playback(wmGizmoGroupType *gzgt)
{
  gzgt->name = "Motion Path (Playback)";
  gzgt->idname = "VIEW3D_GGT_motion_path_playback";
  /* Not #WM_GIZMOGROUPTYPE_3D: those are off during playback. */
  gzgt->flag = WM_GIZMOGROUPTYPE_PERSISTENT;
  gzgt->gzmap_params.spaceid = SPACE_VIEW3D;
  gzgt->gzmap_params.regionid = RGN_TYPE_WINDOW;
  gzgt->poll = motion_path_playback_group_poll;
  gzgt->setup = motion_path_playback_group_setup;
  gzgt->setup_keymap = motion_path_setup_keymap;
}

}  // namespace blender
