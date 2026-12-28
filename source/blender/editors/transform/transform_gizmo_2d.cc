/* SPDX-FileCopyrightText: 2023 Blender Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edtransform
 *
 * \name 2D Transform Gizmo
 *
 * Used for UV/Image Editor
 */

#include "MEM_guardedalloc.h"

#include "BLI_bounds.hh"
#include "BLI_listbase.hh"
#include "BLI_math_matrix_c.hh"
#include "BLI_math_rotation_c.hh"
#include "BLI_math_vector_c.hh"
#include "BLI_math_vector_types.hh"
#include "BLI_rect.hh"
#include "BLI_set.hh"

#include "DNA_action_types.h"
#include "DNA_anim_types.h"
#include "DNA_curve_types.h"
#include "DNA_object_types.h"
#include "DNA_screen_types.h"
#include "DNA_sequence_types.h"
#include "DNA_space_types.h"
#include "DNA_view3d_types.h"

#include "BKE_context.hh"
#include "BKE_global.hh"
#include "BKE_layer.hh"
#include "BKE_nla.hh"

#include "RNA_access.hh"

#include "UI_resources.hh"
#include "UI_view2d.hh"

#include "WM_api.hh"
#include "WM_message.hh"
#include "WM_types.hh"

#include "ED_anim_api.hh"
#include "ED_gizmo_library.hh"
#include "ED_gizmo_utils.hh"
#include "ED_image.hh"
#include "ED_mask.hh"
#include "ED_screen.hh"
#include "ED_space_graph.hh"
#include "ED_uvedit.hh"

#include "SEQ_channels.hh"
#include "SEQ_iterator.hh"
#include "SEQ_sequencer.hh"
#include "SEQ_transform.hh"

#include "transform.hh"
#include "transform_gizmo.hh"

namespace blender::ed::transform {

/* -------------------------------------------------------------------- */
/** \name Shared Callback's
 * \{ */

static bool gizmo2d_generic_poll(const bContext *C, wmGizmoGroupType *gzgt)
{
  if (!ED_gizmo_poll_or_unlink_delayed_from_tool(C, gzgt)) {
    return false;
  }

  if ((U.gizmo_flag & USER_GIZMO_DRAW) == 0) {
    return false;
  }

  if (G.moving) {
    return false;
  }

  ScrArea *area = CTX_wm_area(C);
  if (area == nullptr) {
    return false;
  }

  /* NOTE: below this is assumed to be a tool gizmo.
   * If there are cases that need to check other flags - this function could be split. */
  switch (area->spacetype) {
    case SPACE_IMAGE: {
      const SpaceImage *sima = area->spacedata.first_as<SpaceImage>();
      Object *obedit = CTX_data_edit_object(C);
      if (!(ED_space_image_show_uvedit(sima, obedit) || ED_space_image_show_mask(sima))) {
        return false;
      }
      break;
    }
    case SPACE_SEQ: {
      const SpaceSeq *sseq = area->spacedata.first_as<SpaceSeq>();
      if (sseq->gizmo_flag & (SEQ_GIZMO_HIDE | SEQ_GIZMO_HIDE_TOOL)) {
        return false;
      }
      if (sseq->mainb != SEQ_DRAW_IMG_IMBUF) {
        return false;
      }
      Scene *scene = CTX_data_sequencer_scene(C);
      Editing *ed = seq::editing_get(scene);
      if (ed == nullptr) {
        return false;
      }
      break;
    }
    case SPACE_GRAPH: {
      const SpaceGraph *sipo = area->spacedata.first_as<SpaceGraph>();
      return (sipo->flag & SIPO_GIZMO_HIDE) == 0;
    }
    case SPACE_ACTION: {
      const SpaceAction *saction = area->spacedata.first_as<SpaceAction>();
      return saction->mode != SACTCONT_TIMELINE && (saction->overlays.flag & ADS_GIZMO_HIDE) == 0 && (saction->overlays.flag & ADS_OVERLAY_SHOW_OVERLAYS);
    }
  }

  return true;
}

static void gizmo2d_pivot_point_message_subscribe(const bContext *C,
                                                  wmGizmoGroup *gzgroup,
                                                  wmMsgBus *mbus /* Additional args. */)
{
  bScreen *screen = CTX_wm_screen(C);
  ScrArea *area = CTX_wm_area(C);
  ARegion *region = CTX_wm_region(C);

  wmMsgSubscribeValue msg_sub_value_gz_tag_refresh{};
  msg_sub_value_gz_tag_refresh.owner = region;
  msg_sub_value_gz_tag_refresh.user_data = gzgroup->parent_gzmap;
  msg_sub_value_gz_tag_refresh.notify = WM_gizmo_do_msg_notify_tag_refresh;

  switch (area->spacetype) {
    case SPACE_IMAGE: {
      SpaceImage *sima = area->spacedata.first_as<SpaceImage>();
      PointerRNA ptr = RNA_pointer_create_discrete(&screen->id, RNA_SpaceImageEditor, sima);
      {
        const PropertyRNA *props[] = {
            &rna_SpaceImageEditor_pivot_point,
            (sima->around == V3D_AROUND_CURSOR) ? &rna_SpaceImageEditor_cursor_location : nullptr,
        };
        for (int i = 0; i < ARRAY_SIZE(props); i++) {
          if (props[i] == nullptr) {
            continue;
          }
          WM_moverlays.flagrna(mbus, &ptr, props[i], &msg_sub_value_gz_tag_refresh, __func__);
        }
      }
      break;
    }
  }
}

/** \} */

static bool anim_gizmo2d_graph_has_selection(bAnimContext *ac, const bool include_handles)
{
  ListBaseT<bAnimListElem> anim_data = {nullptr, nullptr};
  const eAnimFilter_Flags filter = (ANIMFILTER_DATA_VISIBLE | ANIMFILTER_CURVE_VISIBLE |
                                    ANIMFILTER_FCURVESONLY | ANIMFILTER_NODUPLIS);
  ANIM_animdata_filter(ac, &anim_data, filter, ac->data, eAnimCont_Types(ac->datatype));

  bool found = false;
  for (bAnimListElem &ale : anim_data) {
    const FCurve *fcu = static_cast<const FCurve *>(ale.key_data);
    if (fcu == nullptr || fcu->bezt == nullptr) {
      continue;
    }
    for (int i = 0; i < fcu->totvert && !found; i++) {
      const BezTriple *bezt = &fcu->bezt[i];
      found = include_handles ? BEZT_ISSEL_ANY(bezt) : (bezt->f2 & SELECT) != 0;
    }
    if (found) {
      break;
    }
  }
  ANIM_animdata_freelist(&anim_data);
  return found;
}

/* -------------------------------------------------------------------- */
/** \name Animation Editor Bounds (Graph Editor / Dope Sheet)
 * \{ */

static bool anim_gizmo2d_graph_bounds(const bContext *C, rctf *r_bounds)
{
  bAnimContext ac;
  if (!ANIM_animdata_get_context(C, &ac)) {
    return false;
  }
  const SpaceGraph *sipo = CTX_wm_space_graph(C);
  const bool include_handles = sipo && (sipo->flag & SIPO_NOHANDLES) == 0 &&
                               (sipo->flag & SIPO_GIZMO_NO_HANDLES) == 0;

  if (!anim_gizmo2d_graph_has_selection(&ac, include_handles)) {
    return false;
  }

  float xmin = FLT_MAX, xmax = -FLT_MAX, ymin = FLT_MAX, ymax = -FLT_MAX;
  get_graph_keyframe_extents(&ac, &xmin, &xmax, &ymin, &ymax, true, include_handles);
  if (xmin > xmax || ymin > ymax) {
    return false;
  }
  BLI_rctf_init(r_bounds, xmin, xmax, ymin, ymax);
  return true;
}

/** True when this channel row displays at least one selected key. */
static bool anim_gizmo2d_row_has_selected_keys(const bAnimListElem &ale,
                                               const Set<const FCurve *> &curves,
                                               const Set<const ID *> &ids)
{
  switch (ale.type) {
    case ANIMTYPE_FCURVE:
      return curves.contains(static_cast<const FCurve *>(ale.key_data));
    case ANIMTYPE_GROUP: {
      const bActionGroup *agrp = static_cast<const bActionGroup *>(ale.data);
      for (const FCurve *fcu = agrp->channels.first(); fcu && fcu->grp == agrp; fcu = fcu->next) {
        if (curves.contains(fcu)) {
          return true;
        }
      }
      return false;
    }
    case ANIMTYPE_SUMMARY:
      return !curves.is_empty();
    default:
      return ale.id && ids.contains(ale.id);
  }
}

/** Frame range of the selected keys, and the channel rows that show them. */
static bool anim_gizmo2d_action_bounds(const bContext *C, rctf *r_bounds)
{
  ARegion *region = CTX_wm_region(C);
  bAnimContext ac;
  if (region == nullptr || !ANIM_animdata_get_context(C, &ac)) {
    return false;
  }

  Set<const FCurve *> selected_curves;
  Set<const ID *> selected_ids;
  float xmin = FLT_MAX;
  float xmax = -FLT_MAX;
  {
    ListBaseT<bAnimListElem> anim_data = {nullptr, nullptr};
    const eAnimFilter_Flags filter = (ANIMFILTER_DATA_VISIBLE | ANIMFILTER_NODUPLIS |
                                      ANIMFILTER_FCURVESONLY);
    ANIM_animdata_filter(&ac, &anim_data, filter, ac.data, eAnimCont_Types(ac.datatype));

    for (bAnimListElem &ale : anim_data) {
      const FCurve *fcu = static_cast<const FCurve *>(ale.key_data);
      if (fcu == nullptr || fcu->bezt == nullptr) {
        continue;
      }
      bool has_selected = false;
      for (int i = 0; i < fcu->totvert; i++) {
        const BezTriple *bezt = &fcu->bezt[i];
        if ((bezt->f2 & SELECT) == 0) {
          continue;
        }
        float frame = bezt->vec[1][0];
        if (ale.adt) { /* NOTE: `ale.data` is the F-Curve, the animation data is `ale.adt`. */
          frame = BKE_nla_tweakedit_remap(ale.adt, frame, NLATIME_CONVERT_MAP);
        }
        xmin = min_ff(xmin, frame);
        xmax = max_ff(xmax, frame);
        has_selected = true;
      }
      if (has_selected) {
        selected_curves.add(fcu);
        if (ale.id) {
          selected_ids.add(ale.id);
        }
      }
    }
    ANIM_animdata_freelist(&anim_data);
  }
  if (xmin > xmax) {
    return false;
  }

  f/* Only the rows of the curves themselves define the cage. Parent rows (Summary, object,
   * action, expanded groups) show the same keys again and would stretch it upwards.
   *   rank 0: F-Curve rows and collapsed groups (the lowest visible level)
   *   rank 1: other parent rows (objects, action, expanded groups)
   *   rank 2: the Summary row */
  float y_min[3] = {FLT_MAX, FLT_MAX, FLT_MAX};
  float y_max[3] = {-FLT_MAX, -FLT_MAX, -FLT_MAX};
  {
    ListBaseT<bAnimListElem> rows = {nullptr, nullptr};
    const eAnimFilter_Flags filter = (ANIMFILTER_DATA_VISIBLE | ANIMFILTER_LIST_VISIBLE |
                                      ANIMFILTER_LIST_CHANNELS);
    ANIM_animdata_filter(&ac, &rows, filter, ac.data, eAnimCont_Types(ac.datatype));

    float row_top = ANIM_UI_get_first_channel_top(&region->v2d);
    const float row_step = ANIM_UI_get_channel_step();
    const float row_height = ANIM_UI_get_channel_height();

    for (bAnimListElem &ale : rows) {
      if (anim_gizmo2d_row_has_selected_keys(ale, selected_curves, selected_ids)) {
        int rank = 1;
        if (ale.type == ANIMTYPE_FCURVE) {
          rank = 0;
        }
        else if (ale.type == ANIMTYPE_SUMMARY) {
          rank = 2;
        }
        else if (ale.type == ANIMTYPE_GROUP) {
          const bActionGroup *agrp = static_cast<const bActionGroup *>(ale.data);
          rank = EXPANDED_AGRP(&ac, agrp) ? 1 : 0;
        }
        y_max[rank] = max_ff(y_max[rank], row_top);
        y_min[rank] = min_ff(y_min[rank], row_top - row_height);
      }
      row_top -= row_step;
    }
    ANIM_animdata_freelist(&rows);
  }

  /* Use the lowest level that has rows. When everything is collapsed that is a parent row. */
  int rank = 0;
  while (rank < 3 && y_min[rank] > y_max[rank]) {
    rank++;
  }
  if (rank == 3) {
    return false;
  }

  BLI_rctf_init(r_bounds, xmin, xmax, y_min[rank], y_max[rank]);
  return true;
}

static bool anim_gizmo2d_calc_bounds(const bContext *C,
                                     const int spacetype,
                                     float r_min[2],
                                     float r_max[2])
{
  rctf bounds;
  const bool ok = (spacetype == SPACE_GRAPH) ? anim_gizmo2d_graph_bounds(C, &bounds) :
                                               anim_gizmo2d_action_bounds(C, &bounds);
  if (!ok) {
    return false;
  }
  r_min[0] = bounds.xmin;
  r_min[1] = bounds.ymin;
  r_max[0] = bounds.xmax;
  r_max[1] = bounds.ymax;
  return true;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Arrow / Cage Gizmo Group Defines
 * \{ */

/* Axes as index. */
enum {
  MAN2D_AXIS_TRANS_X = 0,
  MAN2D_AXIS_TRANS_Y,

  MAN2D_AXIS_LAST,
};

struct GizmoGroup2D {
  wmGizmo *translate_xy[3];
  wmGizmo *cage;

  /* Current origin in view space, used to update widget origin for possible view changes. */
  float origin[2];
  float min[2];
  float max[2];
  float rotation;

  bool no_cage;
  bool time_only; /* Dope Sheet */
};

/** \} */

/* -------------------------------------------------------------------- */
/** \name Utilities
 * \{ */

static void gizmo2d_get_axis_color(const int axis_idx, float *r_col, float *r_col_hi)
{
  const float alpha = 0.6f;
  const float alpha_hi = 1.0f;
  int col_id;

  switch (axis_idx) {
    case MAN2D_AXIS_TRANS_X:
      col_id = TH_AXIS_X;
      break;
    case MAN2D_AXIS_TRANS_Y:
      col_id = TH_AXIS_Y;
      break;
    default:
      BLI_assert(0);
      col_id = TH_AXIS_Y;
      break;
  }

  ui::theme::get_color_4fv(col_id, r_col);

  copy_v4_v4(r_col_hi, r_col);
  r_col[3] *= alpha;
  r_col_hi[3] *= alpha_hi;
}

static GizmoGroup2D *gizmogroup2d_init(const bContext *C, wmGizmoGroup *gzgroup)
{
  const wmGizmoType *gzt_arrow = WM_gizmotype_find("GIZMO_GT_arrow_3d", true);
  const wmGizmoType *gzt_cage = WM_gizmotype_find("GIZMO_GT_cage_2d", true);
  const wmGizmoType *gzt_button = WM_gizmotype_find("GIZMO_GT_button_2d", true);

  GizmoGroup2D *ggd = MEM_new_zeroed<GizmoGroup2D>(__func__);

  ggd->translate_xy[0] = WM_gizmo_new_ptr(gzt_arrow, gzgroup, nullptr);
  ggd->translate_xy[1] = WM_gizmo_new_ptr(gzt_arrow, gzgroup, nullptr);
  ggd->translate_xy[2] = WM_gizmo_new_ptr(gzt_button, gzgroup, nullptr);
  ggd->cage = WM_gizmo_new_ptr(gzt_cage, gzgroup, nullptr);

  ggd->time_only = (CTX_wm_area(C)->spacetype == SPACE_ACTION);

  RNA_enum_set(ggd->cage->ptr,
               "transform",
               ggd->time_only ?
                   (ED_GIZMO_CAGE_XFORM_FLAG_TRANSLATE | ED_GIZMO_CAGE_XFORM_FLAG_SCALE_X) :
                   (ED_GIZMO_CAGE_XFORM_FLAG_TRANSLATE | ED_GIZMO_CAGE_XFORM_FLAG_SCALE |
                    ED_GIZMO_CAGE_XFORM_FLAG_ROTATE));
  RNA_enum_set(ggd->cage->ptr,
               "draw_options",
               ggd->time_only ? 0 :
                                (ED_GIZMO_CAGE_DRAW_FLAG_XFORM_CENTER_HANDLE |
                                 ED_GIZMO_CAGE_DRAW_FLAG_CORNER_HANDLES));

  return ggd;
}

static bool seq_get_strip_pivot_median(const Scene *scene, float r_pivot[2])
{
  zero_v2(r_pivot);

  Editing *ed = seq::editing_get(scene);
  ListBaseT<Strip> *seqbase = seq::active_seqbase_get(ed);
  ListBaseT<SeqTimelineChannel> *channels = seq::channels_displayed_get(ed);
  VectorSet strips = seq::query_rendered_strips(scene, channels, seqbase, scene->r.cfra, 0);
  strips.remove_if([&](Strip *strip) { return (strip->flag & SEQ_SELECT) == 0; });
  bool has_select = !strips.is_empty();

  if (has_select) {
    for (Strip *strip : strips) {
      const float2 origin = seq::image_transform_origin_preview_offset_get(scene, strip);
      add_v2_v2(r_pivot, origin);
    }
    mul_v2_fl(r_pivot, 1.0f / strips.size());
  }

  return has_select;
}

/**
 * Calculates origin in view space, use with #gizmo2d_origin_to_region.
 */
static bool gizmo2d_calc_bounds(const bContext *C, float *r_center, float *r_min, float *r_max)
{
  float min_buf[2], max_buf[2];
  if (r_min == nullptr) {
    r_min = min_buf;
  }
  if (r_max == nullptr) {
    r_max = max_buf;
  }

  ScrArea *area = CTX_wm_area(C);
  bool has_select = false;
  if (area->spacetype == SPACE_IMAGE) {
    const SpaceImage *sima = area->spacedata.first_as<SpaceImage>();
    switch (sima->mode) {
      case SI_MODE_UV: {
        const Main *bmain = CTX_data_main(C);
        Scene *scene = CTX_data_scene(C);
        ViewLayer *view_layer = CTX_data_view_layer(C);
        Vector<Object *> objects =
            BKE_view_layer_array_from_objects_in_edit_mode_unique_data_with_uvs(
                *bmain, scene, view_layer, nullptr);
        if (ED_uvedit_minmax_multi(scene, objects, r_min, r_max)) {
          has_select = true;
        }
        break;
      }
      case SI_MODE_MASK: {
        if (ED_mask_selected_minmax(C, r_min, r_max, false, false)) {
          has_select = true;
        }
        break;
      }
      default:
        break;
    }
  }
  else if (area->spacetype == SPACE_SEQ) {
    Scene *scene = CTX_data_sequencer_scene(C);
    Editing *ed = seq::editing_get(scene);
    ListBaseT<Strip> *seqbase = seq::active_seqbase_get(ed);
    ListBaseT<SeqTimelineChannel> *channels = seq::channels_displayed_get(ed);
    VectorSet strips = seq::query_rendered_strips(scene, channels, seqbase, scene->r.cfra, 0);
    strips.remove_if([&](Strip *strip) { return (strip->flag & SEQ_SELECT) == 0; });
    int selected_strips = strips.size();
    has_select = selected_strips > 0;
    if (selected_strips == 1) {
      /* Gizmo system needs unrotated quad min and max to properly calculate matrices later. */
      const Array<float2> quad = seq::image_transform_quad_get(scene, strips[0], false);
      const Bounds<float2> box = *bounds::min_max(quad.as_span());
      copy_v2_v2(r_min, box.min);
      copy_v2_v2(r_max, box.max);
    }
    if (selected_strips > 1) {
      const int pivot_point = seq::tool_settings_pivot_point_get(scene);
      if (pivot_point == V3D_AROUND_CURSOR) {
        SpaceSeq *sseq = area->spacedata.first_as<SpaceSeq>();
        const float2 cursor_pixel = seq::image_preview_unit_to_px(scene, sseq->cursor);
        copy_v2_v2(r_center, cursor_pixel);
      }
      else if (pivot_point == V3D_AROUND_CENTER_BOUNDS) {
        const Bounds<float2> box = seq::image_transform_bounding_box_from_strips_get(scene,
                                                                                     strips);
        mid_v2_v2v2(r_center, box.min, box.max);
      }
      else {
        seq_get_strip_pivot_median(scene, r_center);
      }
      /* Don't draw the cage as transforming multiple strips isn't currently very useful as it
       * doesn't behave as one would expect.
       *
       * This is because our current transform system doesn't support shearing which would make the
       * scaling transforms of the bounding box behave weirdly.
       * In addition to this, the rotation of the bounding box can not currently be hooked up
       * properly to read the result from the transform system (when transforming multiple strips).
       */
      zero_v2(r_min);
      zero_v2(r_max);
      return has_select;
    }
  }
  else if (ELEM(area->spacetype, SPACE_GRAPH, SPACE_ACTION)) {
    has_select = anim_gizmo2d_calc_bounds(C, area->spacetype, r_min, r_max);
  }

  if (has_select == false) {
    zero_v2(r_min);
    zero_v2(r_max);
  }

  mid_v2_v2v2(r_center, r_min, r_max);
  return has_select;
}

static int gizmo2d_calc_transform_orientation(const bContext *C)
{
  ScrArea *area = CTX_wm_area(C);
  if (area->spacetype != SPACE_SEQ) {
    return V3D_ORIENT_GLOBAL;
  }

  Scene *scene = CTX_data_sequencer_scene(C);
  Editing *ed = seq::editing_get(scene);
  ListBaseT<Strip> *seqbase = seq::active_seqbase_get(ed);
  ListBaseT<SeqTimelineChannel> *channels = seq::channels_displayed_get(ed);
  VectorSet strips = seq::query_rendered_strips(scene, channels, seqbase, scene->r.cfra, 0);
  strips.remove_if([&](Strip *strip) { return (strip->flag & SEQ_SELECT) == 0; });

  bool use_local_orient = strips.size() == 1;

  if (use_local_orient) {
    return V3D_ORIENT_LOCAL;
  }
  return V3D_ORIENT_GLOBAL;
}

static float gizmo2d_calc_rotation(const bContext *C)
{
  ScrArea *area = CTX_wm_area(C);
  if (area->spacetype != SPACE_SEQ) {
    return 0.0f;
  }

  Scene *scene = CTX_data_sequencer_scene(C);
  Editing *ed = seq::editing_get(scene);
  ListBaseT<Strip> *seqbase = seq::active_seqbase_get(ed);
  ListBaseT<SeqTimelineChannel> *channels = seq::channels_displayed_get(ed);
  VectorSet strips = seq::query_rendered_strips(scene, channels, seqbase, scene->r.cfra, 0);
  strips.remove_if([&](Strip *strip) { return (strip->flag & SEQ_SELECT) == 0; });

  if (strips.size() == 1) {
    /* Only return the strip rotation if only one is selected. */
    Strip *strip = strips[0];
    StripTransform *transform = strip->data->transform;
    const float2 mirror = seq::image_transform_mirror_factor_get(strip);
    return transform->rotation * mirror[0] * mirror[1];
  }

  return 0.0f;
}

static bool gizmo2d_calc_transform_pivot(const bContext *C,
                                         bool handles_as_knot_selected_only,
                                         float r_pivot[2])
{
  ScrArea *area = CTX_wm_area(C);
  bool has_select = false;

  if (area->spacetype == SPACE_IMAGE) {
    const Main *bmain = CTX_data_main(C);
    Scene *scene = CTX_data_scene(C);
    const SpaceImage *sima = area->spacedata.first_as<SpaceImage>();
    ViewLayer *view_layer = CTX_data_view_layer(C);
    switch (sima->mode) {
      case SI_MODE_UV:
        ED_uvedit_center_from_pivot_ex(
            *bmain, sima, scene, view_layer, r_pivot, sima->around, &has_select);
        break;
      case SI_MODE_MASK:
        ED_mask_center_from_pivot_ex(
            C, area, sima->around, handles_as_knot_selected_only, r_pivot, &has_select);
        break;
      default:
        break;
    }
  }
  else if (area->spacetype == SPACE_SEQ) {
    Scene *scene = CTX_data_sequencer_scene(C);
    SpaceSeq *sseq = area->spacedata.first_as<SpaceSeq>();
    const int pivot_point = seq::tool_settings_pivot_point_get(scene);

    if (pivot_point == V3D_AROUND_CURSOR) {
      const float2 cursor_pixel = seq::image_preview_unit_to_px(scene, sseq->cursor);
      copy_v2_v2(r_pivot, cursor_pixel);

      Editing *ed = seq::editing_get(scene);
      ListBaseT<Strip> *seqbase = seq::active_seqbase_get(ed);
      ListBaseT<SeqTimelineChannel> *channels = seq::channels_displayed_get(ed);
      VectorSet strips = seq::query_rendered_strips(scene, channels, seqbase, scene->r.cfra, 0);
      strips.remove_if([&](Strip *strip) { return (strip->flag & SEQ_SELECT) == 0; });
      has_select = !strips.is_empty();
    }
    else if (pivot_point == V3D_AROUND_CENTER_BOUNDS) {
      has_select = gizmo2d_calc_bounds(C, r_pivot, nullptr, nullptr);
    }
    else {
      has_select = seq_get_strip_pivot_median(scene, r_pivot);
    }
  }
  else if (ELEM(area->spacetype, SPACE_GRAPH, SPACE_ACTION)) {
    /* Bounds center of the selected keys (the Dope Sheet has no pivot setting). */
    has_select = gizmo2d_calc_bounds(C, r_pivot, nullptr, nullptr);

    if (has_select && area->spacetype == SPACE_GRAPH) {
      const SpaceGraph *sipo = area->spacedata.first_as<SpaceGraph>();
      if (sipo->around == V3D_AROUND_CURSOR) {
        /* Same cursor the transform itself pivots on (see transform's Graph Editor center). */
        const Scene *scene = CTX_data_scene(C);
        r_pivot[0] = (sipo->mode == SIPO_MODE_DRIVERS) ? sipo->cursorTime : float(scene->r.cfra);
        r_pivot[1] = sipo->cursorVal;
      }
    }
  }
  else {
    BLI_assert_msg(0, "Unhandled space type!");
  }
  return has_select;
}

/**
 * Convert origin (or any other point) from view to region space.
 */
BLI_INLINE void gizmo2d_origin_to_region(ARegion *region, float *r_origin)
{
  ui::view2d_view_to_region_fl(&region->v2d, r_origin[0], r_origin[1], &r_origin[0], &r_origin[1]);
}

/**
 * Custom handler for gizmo widgets
 */
static wmOperatorStatus gizmo2d_modal(bContext *C,
                                      wmGizmo *widget,
                                      const wmEvent * /*event*/,
                                      eWM_GizmoFlagTweak /*tweak_flag*/)
{
  ARegion *region = CTX_wm_region(C);
  ScrArea *area = CTX_wm_area(C);
  if (ELEM(area->spacetype, SPACE_GRAPH, SPACE_ACTION)) {
    return OPERATOR_RUNNING_MODAL;
  }
  float origin[3];

  gizmo2d_calc_transform_pivot(C, false, origin);
  gizmo2d_origin_to_region(region, origin);
  WM_gizmo_set_matrix_location(widget, origin);

  ED_region_tag_redraw_editor_overlays(region);

  return OPERATOR_RUNNING_MODAL;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Arrow / Cage Gizmo Group
 *
 * Defines public functions, not the gizmo itself:
 *
 * - #ED_widgetgroup_gizmo2d_xform_callbacks_set
 * - #ED_widgetgroup_gizmo2d_xform_no_cage_callbacks_set
 * \{ */

static void gizmo2d_xform_setup(const bContext *C, wmGizmoGroup *gzgroup)
{
  wmOperatorType *ot_translate = WM_operatortype_find("TRANSFORM_OT_translate", true);
  GizmoGroup2D *ggd = gizmogroup2d_init(C, gzgroup);
  gzgroup->customdata = ggd;

  for (int i = 0; i < ARRAY_SIZE(ggd->translate_xy); i++) {
    wmGizmo *gz = ggd->translate_xy[i];

    /* Custom handler! */
    WM_gizmo_set_fn_custom_modal(gz, gizmo2d_modal);

    if (i < 2) {
      /* Axis arrows. */
      if (ggd->time_only) {
        /* Dope Sheet: never show the X/Y arrows. */
        gz->flag |= WM_GIZMO_HIDDEN;
        continue;
      }

      float color[4], color_hi[4];
      gizmo2d_get_axis_color(i, color, color_hi);

      RNA_float_set(gz->ptr, "length", 0.8f);
      float axis[3] = {0.0f};
      axis[i] = 1.0f;
      WM_gizmo_set_matrix_rotation_from_z_axis(gz, axis);

      float offset[3] = {0, 0, 0};
      offset[2] = 0.18f;
      WM_gizmo_set_matrix_offset_location(gz, offset);
      gz->flag |= WM_GIZMO_DRAW_OFFSET_SCALE;

      WM_gizmo_set_line_width(gz, GIZMO_AXIS_LINE_WIDTH);
      WM_gizmo_set_color(gz, color);
      WM_gizmo_set_color_highlight(gz, color_hi);
      WM_gizmo_set_scale(gz, 1.0f);
    }
    else {
      /* Center button (i == 2). */
      float color[4], color_hi[4];
      ui::theme::get_color_4fv(TH_GIZMO_VIEW_ALIGN, color);
      copy_v4_v4(color_hi, color);
      color[3] *= 0.6f;

      PropertyRNA *prop = RNA_struct_find_property(gz->ptr, "icon");
      RNA_property_enum_set(gz->ptr, prop, ICON_NONE);

      RNA_enum_set(gz->ptr, "draw_options", ED_GIZMO_BUTTON_SHOW_BACKDROP);
      WM_gizmo_set_line_width(gz, 2.0f);
      RNA_float_set(gz->ptr, "backdrop_fill_alpha", 0.0);
      WM_gizmo_set_color(gz, color);
      WM_gizmo_set_color_highlight(gz, color_hi);
      WM_gizmo_set_scale(gz, 0.2f);
    }

    /* Operator assignment. */
    if (ggd->time_only) {
      /* Dope Sheet: center button must slide keys in time. */
      wmOperatorType *ot_transform = WM_operatortype_find("TRANSFORM_OT_transform", true);
      PointerRNA *ptr = WM_gizmo_operator_set(gz, 0, ot_transform, nullptr);
      RNA_enum_set(ptr, "mode", TFM_TIME_TRANSLATE);
      RNA_boolean_set(ptr, "release_confirm", true);
    }
    else {
      PointerRNA *ptr = WM_gizmo_operator_set(gz, 0, ot_translate, nullptr);
      if (i < 2) {
        bool constraint[3] = {false};
        constraint[i] = true;
        if (RNA_struct_find_property(ptr, "constraint_axis")) {
          RNA_boolean_set_array(ptr, "constraint_axis", constraint);
        }
      }
      RNA_boolean_set(ptr, "release_confirm", true);
    }
  }

  {
    wmOperatorType *ot_resize = WM_operatortype_find("TRANSFORM_OT_resize", true);
    wmOperatorType *ot_rotate = WM_operatortype_find("TRANSFORM_OT_rotate", true);
    PointerRNA *ptr;

    /* Assign operator. */
    if (ggd->time_only) {
      wmOperatorType *ot_transform = WM_operatortype_find("TRANSFORM_OT_transform", true);
      const auto assign = [&](const int part, const int mode) {
        PointerRNA *ptr = WM_gizmo_operator_set(ggd->cage, part, ot_transform, nullptr);
        RNA_enum_set(ptr, "mode", mode);
        RNA_boolean_set(ptr, "release_confirm", true);
      };
      assign(ED_GIZMO_CAGE2D_PART_TRANSLATE, TFM_TIME_TRANSLATE);
      assign(ED_GIZMO_CAGE2D_PART_SCALE_MIN_Y, TFM_TIME_TRANSLATE);
      assign(ED_GIZMO_CAGE2D_PART_SCALE_MAX_Y, TFM_TIME_TRANSLATE);
      assign(ED_GIZMO_CAGE2D_PART_SCALE_MIN_X, TFM_TIME_SCALE);
      assign(ED_GIZMO_CAGE2D_PART_SCALE_MAX_X, TFM_TIME_SCALE);
      return;
    }

    ptr = WM_gizmo_operator_set(ggd->cage, 0, ot_translate, nullptr);
    RNA_boolean_set(ptr, "release_confirm", true);

    const bool constraint_x[3] = {true, false, false};
    const bool constraint_y[3] = {false, true, false};

    ptr = WM_gizmo_operator_set(ggd->cage, ED_GIZMO_CAGE2D_PART_SCALE_MIN_X, ot_resize, nullptr);
    PropertyRNA *prop_release_confirm = RNA_struct_find_property(ptr, "release_confirm");
    PropertyRNA *prop_constraint_axis = RNA_struct_find_property(ptr, "constraint_axis");
    RNA_property_boolean_set(ptr, prop_release_confirm, true);
    RNA_property_boolean_set_array(ptr, prop_constraint_axis, constraint_x);
    ptr = WM_gizmo_operator_set(ggd->cage, ED_GIZMO_CAGE2D_PART_SCALE_MAX_X, ot_resize, nullptr);
    RNA_property_boolean_set(ptr, prop_release_confirm, true);
    RNA_property_boolean_set_array(ptr, prop_constraint_axis, constraint_x);
    ptr = WM_gizmo_operator_set(ggd->cage, ED_GIZMO_CAGE2D_PART_SCALE_MIN_Y, ot_resize, nullptr);
    RNA_property_boolean_set(ptr, prop_release_confirm, true);
    RNA_property_boolean_set_array(ptr, prop_constraint_axis, constraint_y);
    ptr = WM_gizmo_operator_set(ggd->cage, ED_GIZMO_CAGE2D_PART_SCALE_MAX_Y, ot_resize, nullptr);
    RNA_property_boolean_set(ptr, prop_release_confirm, true);
    RNA_property_boolean_set_array(ptr, prop_constraint_axis, constraint_y);

    ptr = WM_gizmo_operator_set(
        ggd->cage, ED_GIZMO_CAGE2D_PART_SCALE_MIN_X_MIN_Y, ot_resize, nullptr);
    RNA_property_boolean_set(ptr, prop_release_confirm, true);
    ptr = WM_gizmo_operator_set(
        ggd->cage, ED_GIZMO_CAGE2D_PART_SCALE_MIN_X_MAX_Y, ot_resize, nullptr);
    RNA_property_boolean_set(ptr, prop_release_confirm, true);
    ptr = WM_gizmo_operator_set(
        ggd->cage, ED_GIZMO_CAGE2D_PART_SCALE_MAX_X_MIN_Y, ot_resize, nullptr);
    RNA_property_boolean_set(ptr, prop_release_confirm, true);
    ptr = WM_gizmo_operator_set(
        ggd->cage, ED_GIZMO_CAGE2D_PART_SCALE_MAX_X_MAX_Y, ot_resize, nullptr);
    RNA_property_boolean_set(ptr, prop_release_confirm, true);
    ptr = WM_gizmo_operator_set(ggd->cage, ED_GIZMO_CAGE2D_PART_ROTATE, ot_rotate, nullptr);
    RNA_property_boolean_set(ptr, prop_release_confirm, true);
  }
}

static void rotate_around_center_v2(float point[2], const float center[2], const float angle)
{
  float tmp[2];

  sub_v2_v2v2(tmp, point, center);
  rotate_v2_v2fl(point, tmp, angle);
  add_v2_v2(point, center);
}

static void gizmo2d_xform_refresh(const bContext *C, wmGizmoGroup *gzgroup)
{
  GizmoGroup2D *ggd = static_cast<GizmoGroup2D *>(gzgroup->customdata);
  bool has_select;
  if (ggd->no_cage) {
    has_select = gizmo2d_calc_transform_pivot(C, false, ggd->origin);
  }
  else {
    has_select = gizmo2d_calc_bounds(C, ggd->origin, ggd->min, ggd->max);
    ggd->rotation = gizmo2d_calc_rotation(C);
  }

  bool show_cage = !ggd->no_cage && (ggd->time_only || !equals_v2v2(ggd->min, ggd->max));

  if (has_select == false) {
    /* Nothing selected. Disable gizmo drawing and return. */
    ggd->cage->flag |= WM_GIZMO_HIDDEN;
    for (int i = 0; i < ARRAY_SIZE(ggd->translate_xy); i++) {
      ggd->translate_xy[i]->flag |= WM_GIZMO_HIDDEN;
    }
    return;
  }

  if (!show_cage) {
    /* Disable cage gizmo drawing and return. */
    ggd->cage->flag |= WM_GIZMO_HIDDEN;
    for (int i = 0; i < ARRAY_SIZE(ggd->translate_xy); i++) {
      ggd->translate_xy[i]->flag &= ~WM_GIZMO_HIDDEN;
    }
    return;
  }

  /* We will show the cage gizmo! Setup all necessary data. */
  ggd->cage->flag &= ~WM_GIZMO_HIDDEN;
  for (int i = 0; i < ARRAY_SIZE(ggd->translate_xy); i++) {
    ggd->translate_xy[i]->flag |= WM_GIZMO_HIDDEN;
  }
}

/* Height of the Dope Sheet cage strip, docked under the time scrub area. */
#define BFA_ANIM_CAGE_STRIP_PX 28.0f

static void gizmo2d_xform_draw_prepare(const bContext *C, wmGizmoGroup *gzgroup)
{
  ARegion *region = CTX_wm_region(C);
  ScrArea *area = CTX_wm_area(C);
  GizmoGroup2D *ggd = static_cast<GizmoGroup2D *>(gzgroup->customdata);

  float origin[3] = {UNPACK2(ggd->origin), 0.0f};
  gizmo2d_origin_to_region(region, origin);

  for (int i = 0; i < ARRAY_SIZE(ggd->translate_xy); i++) {
    wmGizmo *gz = ggd->translate_xy[i];
    WM_gizmo_set_matrix_location(gz, origin);
  }

  ui::view2d_view_to_region_m4(&region->v2d, ggd->cage->matrix_space);
  /* Define the bounding box of the gizmo in the offset transform matrix. */
  unit_m4(ggd->cage->matrix_offset);

  /* Animation editors can have degenerate bounds (a single key, keys on one frame),
   * so keep the cage grabbable there. */
  const bool is_anim = ELEM(area->spacetype, SPACE_GRAPH, SPACE_ACTION);
  const float min_gizmo_pixel_size = is_anim ? 24.0f * UI_SCALE_FAC : 0.001f;
  const float min_scale_axis_x = min_gizmo_pixel_size / ggd->cage->matrix_space[0][0];
  const float min_scale_axis_y = (ggd->time_only ? 0.001f : min_gizmo_pixel_size) /
                                 ggd->cage->matrix_space[1][1];

  /* Outset the drawn cage so the edge handles sit just outside the keys instead of on top of
   * them. Only the cage grows, the transform pivots keep using the real bounds. */
  const float pad_px = is_anim ? 6.0f * UI_SCALE_FAC : 0.0f;
  const float pad_x = pad_px / ggd->cage->matrix_space[0][0];
  const float pad_y = pad_px / ggd->cage->matrix_space[1][1];

  ggd->cage->matrix_offset[0][0] = max_ff(min_scale_axis_x, ggd->max[0] - ggd->min[0] + 2.0f * pad_x);
  ggd->cage->matrix_offset[1][1] = max_ff(min_scale_axis_y, ggd->max[1] - ggd->min[1] + 2.0f * pad_y);

  if (area->spacetype == SPACE_SEQ) {
    Scene *scene = CTX_data_sequencer_scene(C);
    seq_get_strip_pivot_median(scene, origin);

    float matrix_rotate[4][4];
    unit_m4(matrix_rotate);
    copy_v3_v3(matrix_rotate[3], origin);
    rotate_m4(matrix_rotate, 'Z', ggd->rotation);
    unit_m4(ggd->cage->matrix_basis);
    mul_m4_m4m4(ggd->cage->matrix_basis, matrix_rotate, ggd->cage->matrix_basis);

    float mid[2];
    sub_v2_v2v2(mid, origin, ggd->origin);
    mul_v2_fl(mid, -1.0f);
    copy_v2_v2(ggd->cage->matrix_offset[3], mid);
  }
  else {
    const float origin_aa[3] = {UNPACK2(ggd->origin), 0.0f};
    WM_gizmo_set_matrix_offset_location(ggd->cage, origin_aa);
  }
}

static void gizmo2d_xform_invoke_prepare(const bContext *C,
                                         wmGizmoGroup *gzgroup,
                                         wmGizmo * /*gz*/,
                                         const wmEvent * /*event*/)
{
  GizmoGroup2D *ggd = static_cast<GizmoGroup2D *>(gzgroup->customdata);
  wmGizmoOpElem *gzop;
  if (ggd->time_only) {
    const float e[3] = {ggd->max[0], ggd->origin[1], 0.0f};
    const float w[3] = {ggd->min[0], ggd->origin[1], 0.0f};
    const struct {
      int part;
      const float *pivot;
    } parts[] = {{ED_GIZMO_CAGE2D_PART_SCALE_MIN_X, e}, {ED_GIZMO_CAGE2D_PART_SCALE_MAX_X, w}};
    for (const auto &p : parts) {
      gzop = WM_gizmo_operator_get(ggd->cage, p.part);
      if (PropertyRNA *prop = RNA_struct_find_property(&gzop->ptr, "center_override")) {
        RNA_property_float_set_array(&gzop->ptr, prop, p.pivot);
      }
    }
    return;
  }
  const float *mid = ggd->origin;
  const float *min = ggd->min;
  const float *max = ggd->max;

  /* Define the different transform center points that will be used when grabbing the corners or
   * rotating with the gizmo.
   *
   * The coordinates are referred to as their cardinal directions:
   *
   *        N
   *        o
   * NW     |     NE
   *  x-----------x
   *  |           |
   * W|     C     |E
   *  |           |
   *  x-----------x
   * SW     S     SE
   */
  float n[3] = {mid[0], max[1], 0.0f};
  float w[3] = {min[0], mid[1], 0.0f};
  float e[3] = {max[0], mid[1], 0.0f};
  float s[3] = {mid[0], min[1], 0.0f};

  float nw[3] = {min[0], max[1], 0.0f};
  float ne[3] = {max[0], max[1], 0.0f};
  float sw[3] = {min[0], min[1], 0.0f};
  float se[3] = {max[0], min[1], 0.0f};

  float c[3] = {mid[0], mid[1], 0.0f};

  float orient_matrix[3][3];
  unit_m3(orient_matrix);

  ScrArea *area = CTX_wm_area(C);

  if (ggd->rotation != 0.0f && area->spacetype == SPACE_SEQ) {
    float origin[3];
    Scene *scene = CTX_data_sequencer_scene(C);
    seq_get_strip_pivot_median(scene, origin);
    /* We need to rotate the cardinal points so they align with the rotated bounding box. */

    rotate_around_center_v2(n, origin, ggd->rotation);
    rotate_around_center_v2(w, origin, ggd->rotation);
    rotate_around_center_v2(e, origin, ggd->rotation);
    rotate_around_center_v2(s, origin, ggd->rotation);

    rotate_around_center_v2(nw, origin, ggd->rotation);
    rotate_around_center_v2(ne, origin, ggd->rotation);
    rotate_around_center_v2(sw, origin, ggd->rotation);
    rotate_around_center_v2(se, origin, ggd->rotation);

    rotate_around_center_v2(c, origin, ggd->rotation);

    axis_angle_to_mat3_single(orient_matrix, 'Z', ggd->rotation);
  }

  int orient_type = gizmo2d_calc_transform_orientation(C);

  gzop = WM_gizmo_operator_get(ggd->cage, ED_GIZMO_CAGE2D_PART_SCALE_MIN_X);
  PropertyRNA *prop_center_override = RNA_struct_find_property(&gzop->ptr, "center_override");
  PropertyRNA *prop_mouse_dir = RNA_struct_find_property(&gzop->ptr, "mouse_dir_constraint");
  RNA_property_float_set_array(&gzop->ptr, prop_center_override, e);
  RNA_property_float_set_array(&gzop->ptr, prop_mouse_dir, orient_matrix[0]);
  RNA_enum_set(&gzop->ptr, "orient_type", orient_type);
  gzop = WM_gizmo_operator_get(ggd->cage, ED_GIZMO_CAGE2D_PART_SCALE_MAX_X);
  RNA_property_float_set_array(&gzop->ptr, prop_center_override, w);
  RNA_property_float_set_array(&gzop->ptr, prop_mouse_dir, orient_matrix[0]);
  RNA_enum_set(&gzop->ptr, "orient_type", orient_type);
  gzop = WM_gizmo_operator_get(ggd->cage, ED_GIZMO_CAGE2D_PART_SCALE_MIN_Y);
  RNA_property_float_set_array(&gzop->ptr, prop_center_override, n);
  RNA_property_float_set_array(&gzop->ptr, prop_mouse_dir, orient_matrix[1]);
  RNA_enum_set(&gzop->ptr, "orient_type", orient_type);
  gzop = WM_gizmo_operator_get(ggd->cage, ED_GIZMO_CAGE2D_PART_SCALE_MAX_Y);
  RNA_property_float_set_array(&gzop->ptr, prop_center_override, s);
  RNA_property_float_set_array(&gzop->ptr, prop_mouse_dir, orient_matrix[1]);
  RNA_enum_set(&gzop->ptr, "orient_type", orient_type);

  gzop = WM_gizmo_operator_get(ggd->cage, ED_GIZMO_CAGE2D_PART_SCALE_MIN_X_MIN_Y);
  RNA_property_float_set_array(&gzop->ptr, prop_center_override, ne);
  gzop = WM_gizmo_operator_get(ggd->cage, ED_GIZMO_CAGE2D_PART_SCALE_MIN_X_MAX_Y);
  RNA_property_float_set_array(&gzop->ptr, prop_center_override, se);
  gzop = WM_gizmo_operator_get(ggd->cage, ED_GIZMO_CAGE2D_PART_SCALE_MAX_X_MIN_Y);
  RNA_property_float_set_array(&gzop->ptr, prop_center_override, nw);
  gzop = WM_gizmo_operator_get(ggd->cage, ED_GIZMO_CAGE2D_PART_SCALE_MAX_X_MAX_Y);
  RNA_property_float_set_array(&gzop->ptr, prop_center_override, sw);

  gzop = WM_gizmo_operator_get(ggd->cage, ED_GIZMO_CAGE2D_PART_ROTATE);
  RNA_property_float_set_array(&gzop->ptr, prop_center_override, c);
}

void ED_widgetgroup_gizmo2d_xform_callbacks_set(wmGizmoGroupType *gzgt)
{
  gzgt->poll = gizmo2d_generic_poll;
  gzgt->setup = gizmo2d_xform_setup;
  gzgt->setup_keymap = WM_gizmogroup_setup_keymap_generic_maybe_drag;
  gzgt->refresh = gizmo2d_xform_refresh;
  gzgt->draw_prepare = gizmo2d_xform_draw_prepare;
  gzgt->invoke_prepare = gizmo2d_xform_invoke_prepare;
}

static void gizmo2d_xform_setup_no_cage(const bContext *C, wmGizmoGroup *gzgroup)
{
  gizmo2d_xform_setup(C, gzgroup);
  GizmoGroup2D *ggd = static_cast<GizmoGroup2D *>(gzgroup->customdata);
  ggd->no_cage = true;
}

void ED_widgetgroup_gizmo2d_xform_no_cage_callbacks_set(wmGizmoGroupType *gzgt)
{
  ED_widgetgroup_gizmo2d_xform_callbacks_set(gzgt);
  gzgt->setup = gizmo2d_xform_setup_no_cage;
  gzgt->message_subscribe = gizmo2d_pivot_point_message_subscribe;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Scale Handles
 *
 * Defines public functions, not the gizmo itself:
 *
 * - #ED_widgetgroup_gizmo2d_resize_callbacks_set
 *
 * \{ */

struct GizmoGroup_Resize2D {
  wmGizmo *gizmo_xy[3];
  float origin[2];
  float rotation;
};

static GizmoGroup_Resize2D *gizmogroup2d_resize_init(wmGizmoGroup *gzgroup)
{
  const wmGizmoType *gzt_arrow = WM_gizmotype_find("GIZMO_GT_arrow_3d", true);
  const wmGizmoType *gzt_button = WM_gizmotype_find("GIZMO_GT_button_2d", true);

  GizmoGroup_Resize2D *ggd = MEM_new_zeroed<GizmoGroup_Resize2D>(__func__);

  ggd->gizmo_xy[0] = WM_gizmo_new_ptr(gzt_arrow, gzgroup, nullptr);
  ggd->gizmo_xy[1] = WM_gizmo_new_ptr(gzt_arrow, gzgroup, nullptr);
  ggd->gizmo_xy[2] = WM_gizmo_new_ptr(gzt_button, gzgroup, nullptr);

  return ggd;
}

static void gizmo2d_resize_refresh(const bContext *C, wmGizmoGroup *gzgroup)
{
  GizmoGroup_Resize2D *ggd = static_cast<GizmoGroup_Resize2D *>(gzgroup->customdata);
  float origin[2];
  const bool has_select = gizmo2d_calc_transform_pivot(C, true, origin);

  if (has_select == false) {
    for (int i = 0; i < ARRAY_SIZE(ggd->gizmo_xy); i++) {
      ggd->gizmo_xy[i]->flag |= WM_GIZMO_HIDDEN;
    }
  }
  else {
    for (int i = 0; i < ARRAY_SIZE(ggd->gizmo_xy); i++) {
      ggd->gizmo_xy[i]->flag &= ~WM_GIZMO_HIDDEN;
    }
    copy_v2_v2(ggd->origin, origin);
    ggd->rotation = gizmo2d_calc_rotation(C);
  }
}

static void gizmo2d_resize_draw_prepare(const bContext *C, wmGizmoGroup *gzgroup)
{
  ARegion *region = CTX_wm_region(C);
  GizmoGroup_Resize2D *ggd = static_cast<GizmoGroup_Resize2D *>(gzgroup->customdata);
  float origin[3] = {UNPACK2(ggd->origin), 0.0f};

  gizmo2d_origin_to_region(region, origin);

  for (int i = 0; i < ARRAY_SIZE(ggd->gizmo_xy); i++) {
    wmGizmo *gz = ggd->gizmo_xy[i];
    WM_gizmo_set_matrix_location(gz, origin);

    if (i < 2) {
      float axis[3] = {0.0f}, rotated_axis[3];
      axis[i] = 1.0f;
      rotate_v3_v3v3fl(rotated_axis, axis, float3{0, 0, 1}, ggd->rotation);
      WM_gizmo_set_matrix_rotation_from_z_axis(gz, rotated_axis);
    }
  }
}

static void gizmo2d_resize_setup(const bContext * /*C*/, wmGizmoGroup *gzgroup)
{

  wmOperatorType *ot_resize = WM_operatortype_find("TRANSFORM_OT_resize", true);
  GizmoGroup_Resize2D *ggd = gizmogroup2d_resize_init(gzgroup);
  gzgroup->customdata = ggd;

  for (int i = 0; i < ARRAY_SIZE(ggd->gizmo_xy); i++) {
    wmGizmo *gz = ggd->gizmo_xy[i];

    /* Custom handler! */
    WM_gizmo_set_fn_custom_modal(gz, gizmo2d_modal);

    if (i < 2) {
      float color[4], color_hi[4];
      gizmo2d_get_axis_color(i, color, color_hi);

      /* Set up widget data. */
      RNA_float_set(gz->ptr, "length", 1.0f);
      RNA_enum_set(gz->ptr, "draw_style", ED_GIZMO_ARROW_STYLE_BOX);

      WM_gizmo_set_line_width(gz, GIZMO_AXIS_LINE_WIDTH);
      WM_gizmo_set_color(gz, color);
      WM_gizmo_set_color_highlight(gz, color_hi);

      WM_gizmo_set_scale(gz, 1.0f);
    }
    else {
      float color[4], color_hi[4];
      ui::theme::get_color_4fv(TH_GIZMO_VIEW_ALIGN, color);
      copy_v4_v4(color_hi, color);
      color[3] *= 0.6f;

      PropertyRNA *prop = RNA_struct_find_property(gz->ptr, "icon");
      RNA_property_enum_set(gz->ptr, prop, ICON_NONE);

      RNA_enum_set(gz->ptr, "draw_options", ED_GIZMO_BUTTON_SHOW_BACKDROP);
      /* Make the center low alpha. */
      WM_gizmo_set_line_width(gz, 2.0f);
      RNA_float_set(gz->ptr, "backdrop_fill_alpha", 0.0);
      WM_gizmo_set_color(gz, color);
      WM_gizmo_set_color_highlight(gz, color_hi);

      WM_gizmo_set_scale(gz, 1.2f);
    }

    /* Assign operator. */
    PointerRNA *ptr = WM_gizmo_operator_set(gz, 0, ot_resize, nullptr);
    if (i < 2) {
      bool constraint[3] = {false};
      constraint[i] = true;
      if (RNA_struct_find_property(ptr, "constraint_axis")) {
        RNA_boolean_set_array(ptr, "constraint_axis", constraint);
      }
    }
    RNA_boolean_set(ptr, "release_confirm", true);
  }
}

static void gizmo2d_resize_invoke_prepare(const bContext *C,
                                          wmGizmoGroup * /*gzgroup*/,
                                          wmGizmo *gz,
                                          const wmEvent * /*event*/)
{
  wmGizmoOpElem *gzop;
  int orient_type = gizmo2d_calc_transform_orientation(C);

  gzop = WM_gizmo_operator_get(gz, 0);
  RNA_enum_set(&gzop->ptr, "orient_type", orient_type);
}

void ED_widgetgroup_gizmo2d_resize_callbacks_set(wmGizmoGroupType *gzgt)
{
  gzgt->poll = gizmo2d_generic_poll;
  gzgt->setup = gizmo2d_resize_setup;
  gzgt->setup_keymap = WM_gizmogroup_setup_keymap_generic_maybe_drag;
  gzgt->refresh = gizmo2d_resize_refresh;
  gzgt->draw_prepare = gizmo2d_resize_draw_prepare;
  gzgt->invoke_prepare = gizmo2d_resize_invoke_prepare;
  gzgt->message_subscribe = gizmo2d_pivot_point_message_subscribe;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Rotate Handles
 *
 * Defines public functions, not the gizmo itself:
 *
 * - #ED_widgetgroup_gizmo2d_rotate_setup
 *
 * \{ */

struct GizmoGroup_Rotate2D {
  wmGizmo *gizmo;
  float origin[2];
};

static GizmoGroup_Rotate2D *gizmogroup2d_rotate_init(wmGizmoGroup *gzgroup)
{
  const wmGizmoType *gzt_button = WM_gizmotype_find("GIZMO_GT_button_2d", true);

  GizmoGroup_Rotate2D *ggd = MEM_new_zeroed<GizmoGroup_Rotate2D>(__func__);

  ggd->gizmo = WM_gizmo_new_ptr(gzt_button, gzgroup, nullptr);

  return ggd;
}

static void gizmo2d_rotate_refresh(const bContext *C, wmGizmoGroup *gzgroup)
{
  GizmoGroup_Rotate2D *ggd = static_cast<GizmoGroup_Rotate2D *>(gzgroup->customdata);
  float origin[2];
  const bool has_select = gizmo2d_calc_transform_pivot(C, true, origin);

  if (has_select == false) {
    ggd->gizmo->flag |= WM_GIZMO_HIDDEN;
  }
  else {
    ggd->gizmo->flag &= ~WM_GIZMO_HIDDEN;
    copy_v2_v2(ggd->origin, origin);
  }
}

static void gizmo2d_rotate_draw_prepare(const bContext *C, wmGizmoGroup *gzgroup)
{
  ARegion *region = CTX_wm_region(C);
  GizmoGroup_Rotate2D *ggd = static_cast<GizmoGroup_Rotate2D *>(gzgroup->customdata);
  float origin[3] = {UNPACK2(ggd->origin), 0.0f};

  gizmo2d_origin_to_region(region, origin);

  wmGizmo *gz = ggd->gizmo;
  WM_gizmo_set_matrix_location(gz, origin);
}

static void gizmo2d_rotate_setup(const bContext * /*C*/, wmGizmoGroup *gzgroup)
{

  wmOperatorType *ot_rotate = WM_operatortype_find("TRANSFORM_OT_rotate", true);
  GizmoGroup_Rotate2D *ggd = gizmogroup2d_rotate_init(gzgroup);
  gzgroup->customdata = ggd;

  /* Other setup functions iterate over axis. */
  {
    wmGizmo *gz = ggd->gizmo;

    /* Custom handler! */
    WM_gizmo_set_fn_custom_modal(gz, gizmo2d_modal);
    WM_gizmo_set_scale(gz, 1.2f);

    {
      float color[4];
      ui::theme::get_color_4fv(TH_GIZMO_VIEW_ALIGN, color);

      PropertyRNA *prop = RNA_struct_find_property(gz->ptr, "icon");
      RNA_property_enum_set(gz->ptr, prop, ICON_NONE);

      RNA_enum_set(gz->ptr, "draw_options", ED_GIZMO_BUTTON_SHOW_BACKDROP);
      /* Make the center low alpha. */
      WM_gizmo_set_line_width(gz, 2.0f);
      RNA_float_set(gz->ptr, "backdrop_fill_alpha", 0.0);
      WM_gizmo_set_color(gz, color);
      WM_gizmo_set_color_highlight(gz, color);
    }

    /* Assign operator. */
    PointerRNA *ptr = WM_gizmo_operator_set(gz, 0, ot_rotate, nullptr);
    RNA_boolean_set(ptr, "release_confirm", true);
  }
}

void ED_widgetgroup_gizmo2d_rotate_callbacks_set(wmGizmoGroupType *gzgt)
{
  gzgt->poll = gizmo2d_generic_poll;
  gzgt->setup = gizmo2d_rotate_setup;
  gzgt->setup_keymap = WM_gizmogroup_setup_keymap_generic_maybe_drag;
  gzgt->refresh = gizmo2d_rotate_refresh;
  gzgt->draw_prepare = gizmo2d_rotate_draw_prepare;
  gzgt->message_subscribe = gizmo2d_pivot_point_message_subscribe;
}

/** \} */

}  // namespace blender::ed::transform
