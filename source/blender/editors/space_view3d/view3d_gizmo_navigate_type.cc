/* SPDX-FileCopyrightText: 2023 Blender Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup wm
 *
 * \name Custom Orientation/Navigation Gizmo for the 3D View
 *
 * \brief Simple gizmo to axis and translate.
 *
 * - scale_basis: used for the size.
 * - matrix_basis: used for the location.
 * - matrix_offset: used to store the orientation.
 */

#include <algorithm>

#include "BLI_math_matrix_c.hh"
#include "BLI_math_rotation_c.hh" /* BFA - roll gizmo */
#include "BLI_math_vector_c.hh"
#include "BLI_math_vector_types.hh"
#include "BLI_sort_utils.hh"

#include "BKE_context.hh"

#include "GPU_immediate.hh"
#include "GPU_matrix.hh"
#include "GPU_state.hh"

#include "BLF_api.hh"

#include "BLI_string.hh"     /* BFA - roll gizmo angle text (#6932) */
#include "ED_screen.hh"      /* BFA - roll gizmo redraw while dragging (#6932) */
#include "MEM_guardedalloc.h" /* BFA - roll gizmo interaction data (#6932) */

#include "UI_interface.hh"
#include "UI_resources.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "view3d_intern.hh"

namespace blender {

/* Radius of the entire background. */
#define WIDGET_RADIUS ((U.gizmo_size_navigate_v3d / 2.0f) * UI_SCALE_FAC)

/* Sizes of axis spheres containing XYZ characters in relation to above. */
#define AXIS_HANDLE_SIZE 0.20f

#define AXIS_LINE_WIDTH ((U.gizmo_size_navigate_v3d / 40.0f) * U.pixelsize)
#define AXIS_RING_WIDTH ((U.gizmo_size_navigate_v3d / 60.0f) * U.pixelsize)
#define AXIS_TEXT_SIZE (WIDGET_RADIUS * AXIS_HANDLE_SIZE * 1.25f)

/* distance within this from center is considered positive. */
#define AXIS_DEPTH_BIAS 0.01f

/* BFA - #6839: the rotate circle and the roll ring around it share one look: a faint white that is
 * always visible, so users can find them, and a lighter white when the mouse is over one of them
 * (each lights up on its own, so it is clear which one the click goes to).
 * Amount of white over the viewport background. */
#define NAVIGATE_CIRCLE_FADE 0.3f /* Filled circle. */
#define NAVIGATE_RING_FADE 0.25f  /* Thin ring, a bit less so it doesn't read brighter than the fill. */
#define NAVIGATE_CIRCLE_FADE_HIGHLIGHT 0.45f

static void gizmo_axis_draw(const bContext *C, wmGizmo *gz)
{
  struct {
    float depth;
    char index;
    char axis;
    char axis_opposite;
    bool is_pos;
  } axis_order[6] = {
      {-gz->matrix_offset[0][2], 0, 0, 1, false},
      {+gz->matrix_offset[0][2], 1, 0, 0, true},
      {-gz->matrix_offset[1][2], 2, 1, 3, false},
      {+gz->matrix_offset[1][2], 3, 1, 2, true},
      {-gz->matrix_offset[2][2], 4, 2, 5, false},
      {+gz->matrix_offset[2][2], 5, 2, 4, true},
  };

  int axis_align = -1;
  for (int axis = 0; axis < 3; axis++) {
    if (len_squared_v2(gz->matrix_offset[axis]) < 1e-6f) {
      axis_align = axis;
      break;
    }
  }

  qsort(&axis_order, ARRAY_SIZE(axis_order), sizeof(axis_order[0]), BLI_sortutil_cmp_float);

  /* When the cursor is over any of the gizmos (show circle backdrop). */
  const bool is_active = ((gz->state & WM_GIZMO_STATE_HIGHLIGHT) != 0);

  /* Background color of the View3D, used to mix colors. */
  float view_color[4];
  ED_view3d_background_color_get(CTX_data_scene(C), CTX_wm_view3d(C), view_color);
  view_color[3] = 1.0f;

  float matrix_screen[4][4];
  float matrix_unit[4][4];
  unit_m4(matrix_unit);

  wmGizmoMatrixParams params{};
  params.matrix_offset = matrix_unit;
  WM_gizmo_calc_matrix_final_params(gz, &params, matrix_screen);
  GPU_matrix_push();
  GPU_matrix_mul(matrix_screen);

  GPUVertFormat *format = immVertexFormat();
  const uint pos_id = GPU_vertformat_attr_add(format, "pos", gpu::VertAttrType::SFLOAT_32_32_32);
  const uint color_id = GPU_vertformat_attr_add(
      format, "color", gpu::VertAttrType::SFLOAT_32_32_32_32);
  float viewport_size[4];
  GPU_viewport_size_get_f(viewport_size);

  static float axis_color[3][4];

  struct {
    float matrix[4][4];
    float matrix_m3[3][3];
    float matrix_m3_invert[3][3];
    BLFStyle style;
  } font;

  font.style = BLF_default_style();
  font.style.flags |= BLF_BOLD;
  font.style.size = AXIS_TEXT_SIZE;

  /* Calculate the inverse of the (matrix_final * matrix_offset).
   * This allows us to use the final location, while reversing the rotation so fonts
   * show without any rotation. */
  float m3[3][3];
  float m3_offset[3][3];
  copy_m3_m4(m3, matrix_screen);
  copy_m3_m4(m3_offset, gz->matrix_offset);
  mul_m3_m3m3(m3, m3, m3_offset);
  copy_m3_m3(font.matrix_m3_invert, m3);
  invert_m3(m3);
  copy_m3_m3(font.matrix_m3, m3);
  copy_m4_m3(font.matrix, m3);

  bool use_project_matrix = (gz->scale_final >= -GPU_MATRIX_ORTHO_CLIP_NEAR_DEFAULT);
  if (use_project_matrix) {
    GPU_matrix_push_projection();
    GPU_matrix_ortho_set_z(-gz->scale_final, gz->scale_final);
  }

  draw_roundbox_corner_set(ui::CNR_ALL);
  GPU_polygon_smooth(false);

  /* Circle defining active area. */
  /* BFA - always shown faintly (Blender: only on hover), lighter on hover, matching the roll ring. */
  {
    /* Premultiplied alpha (like Blender's grey 0.5 / alpha 0.5): white mixed in by the fade amount. */
    const float fade = is_active ? NAVIGATE_CIRCLE_FADE_HIGHLIGHT : NAVIGATE_CIRCLE_FADE;
    const float circle_color[4] = {fade, fade, fade, fade};
    const float rad = WIDGET_RADIUS;
    GPU_matrix_push();
    GPU_matrix_scale_1f(1.0f / rad);

    rctf rect{};
    rect.xmin = -rad;
    rect.xmax = rad;
    rect.ymin = -rad;
    rect.ymax = rad;
    ui::draw_roundbox_4fv(&rect, true, rad, circle_color); /* BFA - was gz->color_hi */
    GPU_matrix_pop();
  }

  GPU_matrix_mul(gz->matrix_offset);

  for (int axis_index = 0; axis_index < ARRAY_SIZE(axis_order); axis_index++) {
    const int index = axis_order[axis_index].index;
    const int axis = axis_order[axis_index].axis;
    const bool is_pos = axis_order[axis_index].is_pos;
    const float depth = axis_order[axis_index].depth;
    const bool is_behind = (depth <= (AXIS_DEPTH_BIAS * (is_pos ? -1 : 1)));
    bool is_aligned_front = (axis_align != -1 && axis_align == axis && !is_behind);
    bool is_aligned_back = (axis_align != -1 && axis_align == axis && is_behind);

    const float v[3] = {0, 0, (1.0f - AXIS_HANDLE_SIZE) * (is_pos ? 1 : -1)};
    const float v_final[3] = {v[(axis + 2) % 3], v[(axis + 1) % 3], v[axis]};

    bool is_highlight = index + 1 == gz->highlight_part;
    /* Check if highlight part is the other side when axis aligned. */
    if (is_aligned_front && (axis_order[axis_index].axis_opposite + 1 == gz->highlight_part)) {
      is_highlight = true;
    }

    ui::theme::get_color_3fv(TH_AXIS_X + axis, axis_color[axis]);
    axis_color[axis][3] = 1.0f;

    /* Color that is full at front, but 50% view background when in back. */
    float fading_color[4];
    interp_v4_v4v4(fading_color, view_color, axis_color[axis], ((depth + 1) * 0.25) + 0.5);

    /* Color that is midway between front and back. */
    float middle_color[4];
    interp_v4_v4v4(middle_color, view_color, axis_color[axis], 0.75f);

    GPU_blend(GPU_BLEND_ALPHA);

    /* Axis Line. */
    if (is_pos || axis_align != -1) {

      /* Extend slightly to meet better at the center. */
      float v_start[3] = {0.0f, 0.0f, 0.0f};
      mul_v3_v3fl(v_start, v_final, -(AXIS_LINE_WIDTH / WIDGET_RADIUS * 0.66f));

      /* Decrease length of line by ball radius. */
      float v_end[3] = {0.0f, 0.0f, 0.0f};
      mul_v3_v3fl(v_end, v_final, 1.0f - AXIS_HANDLE_SIZE);

      immBindBuiltinProgram(GPU_SHADER_3D_POLYLINE_SMOOTH_COLOR);
      immUniform2fv("viewportSize", &viewport_size[2]);
      immUniform1f("lineWidth", AXIS_LINE_WIDTH);
      immBegin(GPU_PRIM_LINES, 2);
      immAttr4fv(color_id, middle_color);
      immVertex3fv(pos_id, v_start);
      immAttr4fv(color_id, fading_color);
      immVertex3fv(pos_id, v_end);
      immEnd();
      immUnbindProgram();
    }

    /* Axis Ball. */
    if (!is_aligned_back) {
      float *inner_color = fading_color;
      float *outline_color = fading_color;
      float negative_color[4];
      if (!is_pos) {
        if (is_aligned_front) {
          interp_v4_v4v4(negative_color, float4{1.0f, 1.0f, 1.0f, 1.0f}, axis_color[axis], 0.5f);
          negative_color[3] = std::min(depth + 1, 1.0f);
          outline_color = negative_color;
        }
        else {
          interp_v4_v4v4(negative_color, view_color, axis_color[axis], 0.25f);
          negative_color[3] = std::min(depth + 1, 1.0f);
          inner_color = negative_color;
        }
      }

      GPU_matrix_push();
      GPU_matrix_translate_3fv(v_final);
      GPU_matrix_mul(font.matrix);
      /* Size change from back to front: 0.92f - 1.08f. */
      float scale = ((depth + 1) * 0.08f) + 0.92f;
      const float rad = WIDGET_RADIUS * AXIS_HANDLE_SIZE * scale;
      rctf rect{};
      rect.xmin = -rad;
      rect.xmax = rad;
      rect.ymin = -rad;
      rect.ymax = rad;
      ui::draw_roundbox_4fv_ex(
          &rect, inner_color, nullptr, 0.0f, outline_color, AXIS_RING_WIDTH, rad);
      GPU_matrix_pop();
    }

    /* Axis XYZ Character. */
    if ((is_pos || is_highlight || (axis == axis_align)) && !is_aligned_back) {
      float axis_str_width, axis_string_height;
      char axis_str[3] = {char('X' + axis), 0, 0};
      if (!is_pos) {
        axis_str[0] = '-';
        axis_str[1] = 'X' + axis;
      }
      BLF_width_and_height(font.style, axis_str, &axis_str_width, &axis_string_height);

      /* Calculate pixel-aligned location, without this text draws fuzzy. */
      float v_final_px[3];
      mul_v3_m3v3(v_final_px, font.matrix_m3_invert, v_final);
      /* Center the text and pixel align, it's important to round once
       * otherwise the characters are noticeably not-centered.
       * If this wasn't an issue we could use #BLFDrawParams::position to place the text. */
      v_final_px[0] = roundf(v_final_px[0] - (axis_str_width * (is_pos ? 0.5f : 0.55f)));
      v_final_px[1] = roundf(v_final_px[1] - (axis_string_height / 2.0f));
      mul_m3_v3(font.matrix_m3, v_final_px);
      GPU_matrix_push();
      GPU_matrix_translate_3fv(v_final_px);
      GPU_matrix_mul(font.matrix);
      BLFDrawParams params;
      if (!is_highlight) {
        params.color = float4(0.0f, 0.0f, 0.0f, is_active ? 1.0f : 0.9f);
      }
      BLF_draw(font.style, params, axis_str);
      GPU_matrix_pop();
    }
  }

  if (use_project_matrix) {
    GPU_matrix_pop_projection();
  }

  GPU_blend(GPU_BLEND_NONE);
  GPU_matrix_pop();
}

static int gizmo_axis_test_select(bContext * /*C*/, wmGizmo *gz, const int mval[2])
{
  float point_local[2] = {float(mval[0]), float(mval[1])};
  sub_v2_v2(point_local, gz->matrix_basis[3]);
  mul_v2_fl(point_local, 1.0f / gz->scale_final);

  const float len_sq = len_squared_v2(point_local);
  if (len_sq > 1.0) {
    return -1;
  }

  int part_best = -1;
  int part_index = 1;
  /* Use 'SQUARE(HANDLE_SIZE)' if we want to be able to _not_ focus on one of the axis. */
  float i_best_len_sq = FLT_MAX;
  for (int i = 0; i < 3; i++) {
    for (int is_pos = 0; is_pos < 2; is_pos++) {
      const float co[2] = {
          gz->matrix_offset[i][0] * (is_pos ? 1 : -1),
          gz->matrix_offset[i][1] * (is_pos ? 1 : -1),
      };

      bool ok = true;

      /* Check if we're viewing on an axis,
       * there is no point to clicking on the current axis so show the reverse. */
      if (len_squared_v2(co) < 1e-6f && (gz->matrix_offset[i][2] > 0.0f) == is_pos) {
        ok = false;
      }

      if (ok) {
        const float len_axis_sq = len_squared_v2v2(co, point_local);
        if (len_axis_sq < i_best_len_sq) {
          part_best = part_index;
          i_best_len_sq = len_axis_sq;
        }
      }
      part_index += 1;
    }
  }

  if (part_best != -1) {
    return part_best;
  }

  /* The 'gz->scale_final' is already applied when projecting. */
  if (len_sq < 1.0f) {
    return 0;
  }

  return -1;
}

static int gizmo_axis_cursor_get(wmGizmo * /*gz*/)
{
  return WM_CURSOR_DEFAULT;
}

static bool gizmo_axis_screen_bounds_get(const bContext *C, wmGizmo *gz, rcti *r_bounding_box)
{
  ScrArea *area = CTX_wm_area(C);
  const float rad = WIDGET_RADIUS;
  r_bounding_box->xmin = gz->matrix_basis[3][0] + area->totrct.xmin - rad;
  r_bounding_box->ymin = gz->matrix_basis[3][1] + area->totrct.ymin - rad;
  r_bounding_box->xmax = gz->matrix_basis[3][0] + area->totrct.xmin + rad;
  r_bounding_box->ymax = gz->matrix_basis[3][1] + area->totrct.ymin + rad;
  return true;
}

static void gizmo_axis_setup(wmGizmo *gz)
{
  WM_gizmo_set_flag(gz, WM_GIZMO_NO_GROUPING, true);
}

void VIEW3D_GT_navigate_rotate(wmGizmoType *gzt)
{
  /* identifiers */
  gzt->idname = "VIEW3D_GT_navigate_rotate";

  /* API callbacks. */
  gzt->setup = gizmo_axis_setup;
  gzt->draw = gizmo_axis_draw;
  gzt->test_select = gizmo_axis_test_select;
  gzt->cursor_get = gizmo_axis_cursor_get;
  gzt->screen_bounds_get = gizmo_axis_screen_bounds_get;

  gzt->struct_size = sizeof(wmGizmo);
}

/* -------------------------------------------------------------------- */
/** \name BFA - View Roll Arc Gizmo
 *
 * Thin arc around the lower left of the navigation gizmo, drag it to roll the view (#6839).
 * Makes view and camera roll discoverable, instead of only through Ctrl+Alt+MMB.
 * Shares the location and size of #VIEW3D_GT_navigate_rotate, where 1.0 is the ball radius.
 * \{ */

/* Arc radius relative to the ball radius: hugs the ball, so it scales with the gizmo size
 * and stays clear of the navigation buttons. */
#define ROLL_ARC_RADIUS VIEW3D_NAVIGATE_ROLL_RING_RADIUS
/* Line width in pixels, thin like the white view circle of the rotate gizmo. */
#define ROLL_ARC_LINE_WIDTH (2.0f * U.pixelsize)
#define ROLL_ARC_LINE_WIDTH_HIGHLIGHT (3.0f * U.pixelsize)
/* Grab zone beyond the ring, relative to the ball radius (about 8 px at the default size). Inwards
 * the zone reaches the edge of the rotate circle (radius 1) but never inside it. */
#define ROLL_ARC_HIT_MARGIN 0.2f
/* Arc span, lower left, turned down a bit to stay clear of the navigation buttons. */
#define ROLL_ARC_ANGLE_MID DEG2RADF(235.0f)
#define ROLL_ARC_ANGLE_HALF DEG2RADF(180.0f) /* Full circle. */

/* BFA - #6932: angle feedback while dragging the ring, like the object rotate gizmo. */
#define ROLL_ANGLE_FILL_ALPHA 0.18f
#define ROLL_ANGLE_TEXT_POINTS 11.0f

/** Drag state, from press to release (#6932). The angle uses the same function as the roll
 * operator, so the indicator always shows the actual roll. */
struct RollInteraction {
  int start_x;
  float angle;
};

static void gizmo_roll_polar(float r_co[3], const float radius, const float angle)
{
  r_co[0] = radius * cosf(angle);
  r_co[1] = radius * sinf(angle);
  r_co[2] = 0.0f;
}

static void gizmo_roll_draw(const bContext *C, wmGizmo *gz)
{
  /* Only the ring lights up, so it is clear the click rolls (the rotate circle lights on its own). */
  const bool is_highlight = (gz->state & (WM_GIZMO_STATE_HIGHLIGHT | WM_GIZMO_STATE_MODAL)) != 0;

  /* Opaque colors mixed with the view background, so overlapping line joins don't show.
   * Same faint white as the rotate circle, lighter and a bit thicker when highlighted. */
  float view_color[4];
  ED_view3d_background_color_get(CTX_data_scene(C), CTX_wm_view3d(C), view_color);
  view_color[3] = 1.0f;
  const float4 white = {1.0f, 1.0f, 1.0f, 1.0f};
  float color[4];
  interp_v4_v4v4(
      color, view_color, white, is_highlight ? NAVIGATE_CIRCLE_FADE_HIGHLIGHT : NAVIGATE_RING_FADE);

  float matrix_final[4][4];
  WM_gizmo_calc_matrix_final(gz, matrix_final);

  GPU_matrix_push();
  GPU_matrix_mul(matrix_final);

  float viewport[4];
  GPU_viewport_size_get_f(viewport);

  /* Line smoothing (anti-aliasing) needs blending. */
  GPU_blend(GPU_BLEND_ALPHA);

  const uint pos = GPU_vertformat_attr_add(
      immVertexFormat(), "pos", gpu::VertAttrType::SFLOAT_32_32_32);
  immBindBuiltinProgram(GPU_SHADER_3D_POLYLINE_UNIFORM_COLOR);
  immUniform2fv("viewportSize", &viewport[2]);
  immUniform1f("lineWidth", is_highlight ? ROLL_ARC_LINE_WIDTH_HIGHLIGHT : ROLL_ARC_LINE_WIDTH);
  immUniformColor4fv(color);

  const float angle_start = ROLL_ARC_ANGLE_MID - ROLL_ARC_ANGLE_HALF;
  const float angle_end = ROLL_ARC_ANGLE_MID + ROLL_ARC_ANGLE_HALF;
  float co[3];

  /* Arc. */
  const int segments = 64;
  immBegin(GPU_PRIM_LINE_STRIP, segments + 1);
  for (int i = 0; i <= segments; i++) {
    gizmo_roll_polar(co, ROLL_ARC_RADIUS, angle_start + (angle_end - angle_start) * i / segments);
    immVertex3fv(pos, co);
  }
  immEnd();

  immUnbindProgram();

  /* BFA - #6932: while dragging, show how far the view is rolled: a wedge from the top of the
   * ring, a line at the start and one at the current angle, and the angle in degrees. */
  const RollInteraction *inter = static_cast<const RollInteraction *>(gz->interaction_data);
  const bool show_angle = (gz->state & WM_GIZMO_STATE_MODAL) && (inter != nullptr);
  if (show_angle) {
    const float angle_top = float(M_PI_2);
    const float sweep = std::clamp(inter->angle, -2.0f * float(M_PI), 2.0f * float(M_PI));

    /* Wedge. */
    const uint pos_fill = GPU_vertformat_attr_add(
        immVertexFormat(), "pos", gpu::VertAttrType::SFLOAT_32_32_32);
    immBindBuiltinProgram(GPU_SHADER_3D_UNIFORM_COLOR);
    immUniformColor4f(1.0f, 1.0f, 1.0f, ROLL_ANGLE_FILL_ALPHA);
    const int fill_segments = std::max(2, int(fabsf(sweep) / float(M_PI) * 32.0f));
    immBegin(GPU_PRIM_TRI_FAN, fill_segments + 2);
    immVertex3f(pos_fill, 0.0f, 0.0f, 0.0f);
    for (int i = 0; i <= fill_segments; i++) {
      gizmo_roll_polar(co, ROLL_ARC_RADIUS, angle_top + sweep * i / fill_segments);
      immVertex3fv(pos_fill, co);
    }
    immEnd();
    immUnbindProgram();

    /* Start line (dim) and current line (white), from the center to the ring. */
    const uint pos_line = GPU_vertformat_attr_add(
        immVertexFormat(), "pos", gpu::VertAttrType::SFLOAT_32_32_32);
    immBindBuiltinProgram(GPU_SHADER_3D_POLYLINE_UNIFORM_COLOR);
    immUniform2fv("viewportSize", &viewport[2]);
    immUniform1f("lineWidth", ROLL_ARC_LINE_WIDTH);
    for (int line = 0; line < 2; line++) {
      if (line == 0) {
        immUniformColor4fv(color);
      }
      else {
        immUniformColor4f(1.0f, 1.0f, 1.0f, 1.0f);
      }
      immBegin(GPU_PRIM_LINES, 2);
      immVertex3f(pos_line, 0.0f, 0.0f, 0.0f);
      gizmo_roll_polar(co, ROLL_ARC_RADIUS, line == 0 ? angle_top : angle_top + sweep);
      immVertex3fv(pos_line, co);
      immEnd();
    }
    immUnbindProgram();
  }

  GPU_blend(GPU_BLEND_NONE);
  GPU_matrix_pop();

  if (show_angle) {
    /* Angle in degrees below the ring, on a dark backdrop so it reads over any viewport.
     * Positive when rolling clockwise (dragging right). Region pixel space. */
    char str[32];
    SNPRINTF(str, "%.0f\xc2\xb0", RAD2DEGF(-inter->angle));
    /* BFA - 4006a4c9365 made BLF stateless: style (font, size) and draw params (color, position)
     * are passed to the calls instead of being set on the font. */
    BLFStyle font_style = BLF_default_style();
    font_style.size = ROLL_ANGLE_TEXT_POINTS * UI_SCALE_FAC;
    float text_w, text_h;
    BLF_width_and_height(font_style, str, &text_w, &text_h);
    const float pad = 4.0f * UI_SCALE_FAC;
    const float cx = gz->matrix_basis[3][0];
    const float top = gz->matrix_basis[3][1] - ROLL_ARC_RADIUS * WIDGET_RADIUS - pad * 2.0f;
    rctf rect{};
    rect.xmin = roundf(cx - text_w / 2.0f - pad);
    rect.xmax = roundf(cx + text_w / 2.0f + pad);
    rect.ymax = roundf(top);
    rect.ymin = roundf(top - text_h - pad * 2.0f);
    const float backdrop[4] = {0.0f, 0.0f, 0.0f, 0.6f};
    draw_roundbox_corner_set(ui::CNR_ALL);
    ui::draw_roundbox_4fv(&rect, true, pad, backdrop);
    BLFDrawParams draw_params;
    draw_params.color = float4(1.0f, 1.0f, 1.0f, 1.0f);
    draw_params.position = float3(rect.xmin + pad, rect.ymin + pad, 0.0f);
    BLF_draw(font_style, draw_params, str);
  }
}

/* BFA - #6932: remember where the drag started; the roll operator runs alongside. */
static wmOperatorStatus gizmo_roll_invoke(bContext * /*C*/, wmGizmo *gz, const wmEvent *event)
{
  RollInteraction *inter = MEM_new_zeroed<RollInteraction>(__func__);
  inter->start_x = event->xy[0];
  gz->interaction_data = inter;
  return OPERATOR_RUNNING_MODAL;
}

/* BFA - #6932: follow the drag to draw the angle (the roll itself is done by the operator). */
static wmOperatorStatus gizmo_roll_modal(bContext *C,
                                         wmGizmo *gz,
                                         const wmEvent *event,
                                         eWM_GizmoFlagTweak /*tweak_flag*/)
{
  RollInteraction *inter = static_cast<RollInteraction *>(gz->interaction_data);
  if (inter != nullptr) {
    inter->angle = view3d_roll_drag_angle(float(event->xy[0] - inter->start_x),
                                          (event->modifier & KM_CTRL) != 0);
    ED_region_tag_redraw(CTX_wm_region(C));
  }
  return OPERATOR_RUNNING_MODAL;
}

static int gizmo_roll_test_select(bContext * /*C*/, wmGizmo *gz, const int mval[2])
{
  float point_local[2] = {float(mval[0]), float(mval[1])};
  sub_v2_v2(point_local, gz->matrix_basis[3]);
  mul_v2_fl(point_local, 1.0f / gz->scale_final);

  /* Generous band around the arc so the thin line is easy to grab. */
  const float len = len_v2(point_local);
  /* From the edge of the rotate circle (never inside it) to a margin beyond the ring. */
  if (len < 1.0f || len > ROLL_ARC_RADIUS + ROLL_ARC_HIT_MARGIN) {
    return -1;
  }
  const float angle = atan2f(point_local[1], point_local[0]);
  /* Angle difference to the arc middle, wrapped to [-pi, pi]. */
  const float angle_delta = angle_wrap_rad(angle - ROLL_ARC_ANGLE_MID);
  if (ROLL_ARC_ANGLE_HALF < float(M_PI) && fabsf(angle_delta) > ROLL_ARC_ANGLE_HALF + DEG2RADF(5.0f)) {
    return -1;
  }
  return 0;
}

static int gizmo_roll_cursor_get(wmGizmo * /*gz*/)
{
  return WM_CURSOR_DEFAULT;
}

static bool gizmo_roll_screen_bounds_get(const bContext *C, wmGizmo *gz, rcti *r_bounding_box)
{
  ScrArea *area = CTX_wm_area(C);
  const float rad = WIDGET_RADIUS * (ROLL_ARC_RADIUS + ROLL_ARC_HIT_MARGIN);
  r_bounding_box->xmin = gz->matrix_basis[3][0] + area->totrct.xmin - rad;
  r_bounding_box->ymin = gz->matrix_basis[3][1] + area->totrct.ymin - rad;
  r_bounding_box->xmax = gz->matrix_basis[3][0] + area->totrct.xmin + rad;
  r_bounding_box->ymax = gz->matrix_basis[3][1] + area->totrct.ymin + rad;
  return true;
}

void VIEW3D_GT_navigate_roll(wmGizmoType *gzt)
{
  /* identifiers */
  gzt->idname = "VIEW3D_GT_navigate_roll";

  /* API callbacks. */
  gzt->setup = gizmo_axis_setup;
  gzt->draw = gizmo_roll_draw;
  gzt->invoke = gizmo_roll_invoke; /* BFA - #6932 */
  gzt->modal = gizmo_roll_modal;   /* BFA - #6932 */
  gzt->test_select = gizmo_roll_test_select;
  gzt->cursor_get = gizmo_roll_cursor_get;
  gzt->screen_bounds_get = gizmo_roll_screen_bounds_get;

  gzt->struct_size = sizeof(wmGizmo);
}

/** \} */

}  // namespace blender
