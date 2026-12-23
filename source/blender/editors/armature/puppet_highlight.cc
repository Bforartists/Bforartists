/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * Puppet pose tool (BFA), slice 2a (#7368): hover and highlight.
 *
 * - A gizmo group tied to the Puppet tool (`widget=` of the ToolDef). Its one gizmo only has a
 *   `test_select`, which runs on every mouse move, finds the section under the mouse with
 *   #puppet_pick and redraws the views when the section changed. Its `invoke` passes the event
 *   through, so a press reaches `POSE_OT_puppet` and the keymap of the tool. The gizmo never
 *   reports a hit (returns -1): it never becomes the highlighted gizmo, so it cannot take a click
 *   from selection, navigation or the other gizmos.
 * - A region draw callback (POST_VIEW, same slot as the Python prototype) draws the hovered
 *   section as a soft tint on the deformed surface of every mesh the armature deforms. Each
 *   gizmo group registers one on the shared #ARegionType but its callback draws only in the region
 *   that owns the group AND that the mouse is over (#PuppetHover::region). With several 3D views
 *   or Quad View the other views therefore draw nothing and build nothing, and a hover change
 *   redraws only the region that gains the tint and the one that loses it.
 * - Hidden viewport gizmos (`V3D_GIZMO_HIDE`, `V3D_GIZMO_HIDE_TOOL`) mean no hover and no tint.
 *   The tint is an overlay: with the overlays of the view turned off (`V3D_HIDE_OVERLAYS`) it is
 *   not drawn either. The hover state is kept, so it returns with the overlays.
 * - Preview while a setting is changed (#7368): the display settings sit in the Overlays popover
 *   of the view's header, and a setting can only be judged while the highlight is visible. The
 *   rule, one sentence: while the pointer is on THIS view's own header or tool header (also on
 *   their empty parts, where they overlap the 3D region), or a popover opened from them is open,
 *   the last part that was really lit in this view is drawn, and an empty pick there does not
 *   replace it. The path to the header crosses empty background, which clears the hover on the
 *   way, so the hover alone cannot carry this: #PuppetHover::last_visible remembers the last lit
 *   part and the draw callback (or the next mouse move over the header) puts it back. The limit
 *   (#PUPPET_PREVIEW_KEEP_SECONDS) is the WALK, from the part being lit to the pointer leaving the
 *   viewport for the header; once there, the preview stays as long as the pointer stays on the
 *   header or in a popover. A header button sends no event to this view and a popover does not
 *   redraw it, so a small main-thread timer (#puppet_preview_timer) asks for the redraw when the
 *   pointer arrives, and the part is visible before any setting is changed. It ends as before: on
 *   another area, another 3D view, another window or the viewport proper (hovering resumes there,
 *   empty background clears it again). The restored hover is display only
 *   (#PuppetHover::preview_only): Ctrl + wheel and a press on the strip ignore it.
 * - Known limits: (1) when the mouse leaves the 3D view for another editor, no event reaches the
 *   gizmo (upstream only clears gizmo highlights, and ours never highlights, and it redraws only
 *   the headers of the area), so the tint can stay in the last view until the mouse comes back or
 *   that view redraws for another reason. At that redraw `screen->active_region` is the other
 *   editor's region and the draw callback skips the view. (2) A popover swallows every mouse move
 *   while it is open, so with the pointer moving from it over another 3D view that view gets no
 *   hover and this view keeps its tint until the popover closes. (3) Without region overlap the
 *   header is not under the 3D region, nothing reaches the gizmo over it, and the preview needs a
 *   redraw of the view to come back (any setting change redraws it).
 *
 * Soft look (Puppet UX spec, section 8; the document is not in this tree): vertex alpha =
 * weight^1.2 times the opacity of the tint: 0.55 for a body section (the theme's "object selected"
 * color), 0.34 for a scanned control (the level color, blue for the smallest part to orange for
 * the broadest, spec section 8 "Level colors"). Hover only: pins, locks and drag colors are
 * slice 3.
 *
 * Part 2b-1: what is tinted is decided by #puppet_part_compute (`puppet_level.cc`) from the skin
 * point, the control scan (`puppet_scan.cc`) and the Level of the tool settings. A part is up to
 * two layers: a dimmed context (the hand) under the normal color (the finger). The part is
 * computed again in the draw callback when Level or the scan changed, so the header slider and
 * Ctrl+wheel need no mouse move.
 *
 * Part 2b-2 "Look" (#7368): the tint is drawn by its own shader (`gpu_shader_puppet_highlight`,
 * the only change in the gpu module) and the look is a display setting of the tool, see
 * #PuppetDisplay: Soft (the gradient) or Crisp (a firmer patch with an outline), Highlight
 * opacity, Tightness, section tint and bone colors. The GPU buffers hold only position and raw
 * weight, so a change of any of these settings rebuilds nothing, it is a handful of push constants
 * per draw.
 *
 * Not in this part (HOOKs below): the mode bubble, Show Control and the nearby controls.
 *
 * Deviations of the Look from the Python prototype (`look.py`, `puppet_window.py`,
 * `face_bridge.py`), complete as of #7368 "Look" (the prototype is the reference, a merger or
 * reviewer should know where the native tool differs and why):
 *  1. `pow(w, 1.2)` runs per vertex and is interpolated (the prototype: per fragment, `look.py`
 *     `_WF`). Soft stays pixel-identical to the first native tint; visible only in Soft and in
 *     Crisp with Tightness below 0.2.
 *  2. Tightness is hidden for Soft (the prototype greys it): the house rule is that children
 *     collapse under their parent, see `space_puppet.py`.
 *  3. The row order of the popover differs: Highlight, Style, Tightness, Highlight Sections (the
 *     Tint Strength slider in the right column of that row, a disclosure triangle there while it
 *     is off, as the Show Bone X-Ray row of the same popover), Bone Colors, Level Pop-up (the
 *     prototype: Style, Tightness, Highlight, ..., Bone Colors, then Highlight sections and Tint
 *     strength).
 *  4. The outline width follows #UI_SCALE_FAC (`U.scale_factor` = system DPI scale x the UI Scale
 *     preference, 1.0 at 100 % and UI Scale 1: what the text and the widgets of our own 2D drawing
 *     use), not "UI scale x native pixel size" as `look.py` `line_scale`. At 150 % Windows scaling
 *     the line is 1.5 px x 1.5; the prototype's would be 1 x.
 *  5. The dimmed hand around a lit finger has its own outline (strength 0.588 = 0.20 / 0.34).
 *     The prototype's dimmed context has none.
 *  6. The outline half width is 1.0 px, not 0.75, and the default Tightness is 0.8 ("a bit
 *     crisper", the user, #7368).
 * The body section tint is 1:1 since the review fix: fill and outline strength are
 * #PUPPET_TINT_OPACITY x Tint Strength (0.33 at the default 0.6), `puppet_window.py` 137 / 1736.
 */

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>

#include "MEM_guardedalloc.h"

#include "BLI_listbase.hh"
#include "BLI_map.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_vector.hh"
#include "BLI_rect.hh" /* BFA - header test of the preview (#7368) */
#include "BLI_set.hh"
#include "BLI_time.hh"
#include "BLI_timer.hh" /* BFA - preview timer (#7368) */
#include "BLI_utildefines.hh"

#include "DNA_armature_types.h"
#include "DNA_mesh_types.h"
#include "DNA_object_types.h"
#include "DNA_scene_types.h"
#include "DNA_screen_types.h"
#include "DNA_theme_types.h" /* BFA - UI_SCALE_FAC, the outline width (#7368) */
#include "DNA_userdef_types.h"
#include "DNA_view3d_types.h"
#include "DNA_windowmanager_types.h"

#include "ANIM_bonecolor.hh" /* BFA - "Bone Colors" display setting (#7368) */

#include "BKE_action.hh"
#include "BKE_context.hh"
#include "BKE_global.hh"
#include "BKE_main.hh" /* BFA - preview timer reads the window manager (#7368) */
#include "BKE_object.hh"
#include "BKE_screen.hh"
#include "BKE_view3d_runtime.hh"

#include "DEG_depsgraph.hh"

#include "ED_armature.hh"
#include "ED_gizmo_utils.hh"
#include "ED_screen.hh"
#include "ED_space_api.hh"

#include "GPU_batch.hh"
#include "GPU_index_buffer.hh"
#include "GPU_matrix.hh"
#include "GPU_shader.hh"
#include "GPU_state.hh"
#include "GPU_vertex_buffer.hh"
#include "GPU_vertex_format.hh"

#include "UI_resources.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "puppet_hud.hh" /* BFA - Level pop-up anchor (#7368) */
#include "puppet_pick.hh"
#include "puppet_scan.hh"

namespace blender {

/* -------------------------------------------------------------------- */
/** \name Constants
 * \{ */

/**
 * The prototype's `HOVER_ALPHA` (`puppet_window.py:137`): the factor of the hovered body section.
 * Its fill peak AND its outline strength are this times the Tint Strength setting
 * (`puppet_v57.py:171`: `gain = HOVER_ALPHA x strength`, `line = the same factor`), so 0.33 at the
 * default 0.6. Not the 0.55 of the spec's number, which is the factor, not the peak.
 */
static constexpr float PUPPET_TINT_OPACITY = 0.55f;
/** Triangles with no corner above this weight are not drawn. The Soft exponent (1.2) lives in the
 * shader, `gpu_shader_puppet_highlight.bsl.hh`. */
static constexpr float PUPPET_DRAW_MIN_WEIGHT = 0.02f;
/**
 * The tint is lifted towards the camera by this share of the size of the mesh (the prototype
 * lifts by 1.5 mm on a 1.8 m character): enough to stay in front of the real surface, small
 * enough to be invisible. Done in view space, so it is the same in perspective and orthographic
 * views and for a scaled object.
 */
static constexpr float PUPPET_LIFT_RATIO = 8.0e-4f;
/**
 * How long the walk may take from the moment a part was lit to the moment the pointer left the
 * viewport for the header of its view (see #PuppetHover::last_visible): across empty background to
 * a header button, with time to spare. Longer than that and the part is no longer what the user
 * was pointing at, and nothing is previewed. It does not count the time spent on the header
 * itself.
 */
static constexpr double PUPPET_PREVIEW_KEEP_SECONDS = 4.0;
/**
 * Half width of the Crisp outline in pixels at UI scale 1 (deviation 6 of the list in the file
 * header: the prototype used 0.75, a line 1.5 px wide; "a bit crisper", user, #7368).
 */
static constexpr float PUPPET_OUTLINE_HALF_WIDTH = 1.0f;
/** Peak opacity of a scanned control (face area, finger): the prototype's `SKIN_ALPHA`. */
static constexpr float PUPPET_CONTROL_OPACITY = 0.34f;
/** Peak opacity of the dimmed context (the hand around a lit finger). */
static constexpr float PUPPET_CONTEXT_OPACITY = 0.20f;

/** \} */

/* -------------------------------------------------------------------- */
/** \name Draw Cache
 *
 * One cache entry per mesh object of the hovered rig and per layer (the dimmed context is layer 0,
 * the main tint layer 1), in two parts with different lifetimes:
 *
 * - "Shape" (weight VBO + index buffer): the raw weight (0..1) of the layer per vertex, and the
 *   triangles that carry any weight of it. Rebuilt only when the layer, the skin table, the scan
 * or the mesh topology size (vertex and triangle count) change. Colour, opacity, style and
 *   tightness are NOT in the key (#7368, part 2b-2): they are push constants of the shader, so
 *   Soft and Crisp share these buffers and a display setting rebuilds nothing. Invariant: a
 *   topology edit that keeps both counts and the weights is not possible while posing, so the
 *   counts are enough here.
 * - "Positions" (position VBO + the batch that joins the three buffers): refreshed with a plain
 *   copy when the geometry stamp (#PuppetMeshStamp) says the object was re-evaluated, which is
 *   every pose change. The old code compared all positions every frame.
 *
 * Per gizmo group, i.e. per 3D view that has the tool (the group draws only in its own region, see
 * #puppet_highlight_draw), so every view owns the GPU resources it draws with. Sharing one cache
 * between the views is possible (batches are not tied to a region) but was left out: it needs a
 * lifetime owner for the batches that is not a group, and the cost is one extra copy per view.
 * \{ */

struct PuppetDrawMesh {
  /* Shape key. */
  bool has_shape = false;
  PuppetLayer layer;
  uint64_t skin_version = 0;
  uint64_t scan_version = 0;
  int verts_num = 0;
  int tris_num = 0;
  gpu::VertBuf *weight_vbo = nullptr;
  gpu::IndexBuf *ibo = nullptr;

  /* Positions key. */
  bool has_stamp = false;
  PuppetMeshStamp stamp;
  /** Bounding box of the positions in object space (for the lift). */
  float3 local_lo = float3(0.0f);
  float3 local_hi = float3(0.0f);
  /** Owns the position VBO; uses `weight_vbo` and `ibo` without owning them. */
  gpu::Batch *batch = nullptr;
};

struct PuppetDrawData {
  /** Key: `session_uid` of the mesh object times two, plus one for the main layer. */
  Map<uint64_t, PuppetDrawMesh> meshes;
  /** The region this group (and so this data) belongs to, see #puppet_highlight_draw. */
  const ARegion *region = nullptr;
  ARegionType *art = nullptr;
  void *draw_handle = nullptr;
};

static void draw_mesh_free_batch(PuppetDrawMesh &dm)
{
  /* The batch first: it references the other two buffers. */
  if (dm.batch) {
    GPU_batch_discard(dm.batch);
    dm.batch = nullptr;
  }
  dm.has_stamp = false;
}

static void draw_mesh_free(PuppetDrawMesh &dm)
{
  draw_mesh_free_batch(dm);
  if (dm.weight_vbo) {
    GPU_vertbuf_discard(dm.weight_vbo);
    dm.weight_vbo = nullptr;
  }
  if (dm.ibo) {
    GPU_indexbuf_discard(dm.ibo);
    dm.ibo = nullptr;
  }
  dm.has_shape = false;
}

/** Weight (0..1) of a layer at every vertex of one mesh. */
static void layer_weights(const PuppetLayer &layer,
                          const PuppetSkin &skin,
                          const PuppetSkinMesh &sm,
                          const PuppetControls *controls,
                          Array<float> &r_weights)
{
  r_weights = Array<float>(sm.verts_num, 0.0f);
  if (layer.kind == PuppetLayer::Kind::Sections) {
    Array<bool> in_layer(skin.section_names.size(), false);
    for (const int s : layer.sections) {
      if (s >= 0 && s < in_layer.size()) {
        in_layer[s] = true;
      }
    }
    for (const int v : IndexRange(sm.verts_num)) {
      float w = 0.0f;
      for (int i = sm.offsets[v]; i < sm.offsets[v + 1]; i++) {
        if (in_layer[sm.sections[i]]) {
          w = std::max(w, sm.weights[i]);
        }
      }
      r_weights[v] = std::min(w, 1.0f);
    }
  }
  else if (layer.kind == PuppetLayer::Kind::Control && controls != nullptr) {
    for (const PuppetControlMesh &cm : controls->meshes) {
      if (cm.ob_uid != sm.ob_uid || cm.verts_num != sm.verts_num ||
          layer.control >= cm.ctrl_offsets.size() - 1)
      {
        continue;
      }
      for (int i = cm.ctrl_offsets[layer.control]; i < cm.ctrl_offsets[layer.control + 1]; i++) {
        r_weights[cm.ctrl_verts[i]] = cm.ctrl_weights[i];
      }
    }
  }
}

/** Weight VBO and index buffer for `layer` (the "shape"). */
static void draw_mesh_build_shape(PuppetDrawMesh &dm,
                                  const PuppetRigMesh &rm,
                                  const PuppetSkin &skin,
                                  const PuppetSkinMesh &sm,
                                  const PuppetControls *controls,
                                  const PuppetLayer &layer)
{
  draw_mesh_free(dm);
  const int verts_num = rm.mesh_eval->verts_num;

  static GPUVertFormat format = {};
  static uint weight_id;
  if (format.attr_len == 0) {
    weight_id = GPU_vertformat_attr_add(&format, "weight", gpu::VertAttrType::SFLOAT_32);
  }

  /* The raw weight per vertex: the shader shapes it (Soft or Crisp). */
  Array<float> weights;
  layer_weights(layer, skin, sm, controls, weights);

  dm.weight_vbo = GPU_vertbuf_create_with_format(format);
  GPU_vertbuf_data_alloc(*dm.weight_vbo, verts_num);
  for (const int v : IndexRange(verts_num)) {
    const float w = std::min(weights[v], 1.0f);
    GPU_vertbuf_attr_set(dm.weight_vbo, weight_id, v, &w);
  }

  /* Triangles that carry weight of the layer. */
  const Span<int3> tris = rm.mesh_eval->corner_tris();
  const Span<int> corner_verts = rm.mesh_eval->corner_verts();
  GPUIndexBufBuilder builder;
  GPU_indexbuf_init(&builder, GPU_PRIM_TRIS, uint(tris.size()), uint(verts_num));
  for (const int3 &t : tris) {
    const int a = corner_verts[t.x], b = corner_verts[t.y], c = corner_verts[t.z];
    if (weights[a] > PUPPET_DRAW_MIN_WEIGHT || weights[b] > PUPPET_DRAW_MIN_WEIGHT ||
        weights[c] > PUPPET_DRAW_MIN_WEIGHT)
    {
      GPU_indexbuf_add_tri_verts(&builder, a, b, c);
    }
  }
  dm.ibo = GPU_indexbuf_build(&builder);

  dm.has_shape = true;
  dm.layer = layer;
  dm.verts_num = verts_num;
  dm.tris_num = int(tris.size());
}

/** Position VBO and the batch that joins it with the shape buffers. */
static void draw_mesh_build_positions(PuppetDrawMesh &dm, const PuppetRigMesh &rm)
{
  draw_mesh_free_batch(dm);
  const Span<float3> positions = rm.mesh_eval->vert_positions();

  static GPUVertFormat format = {};
  if (format.attr_len == 0) {
    GPU_vertformat_attr_add(&format, "pos", gpu::VertAttrType::SFLOAT_32_32_32);
  }
  gpu::VertBuf *pos_vbo = GPU_vertbuf_create_with_format(format);
  GPU_vertbuf_data_alloc(*pos_vbo, positions.size());
  pos_vbo->data<float3>().copy_from(positions);

  dm.batch = GPU_batch_create_ex(GPU_PRIM_TRIS, pos_vbo, dm.ibo, GPU_BATCH_OWNS_VBO);
  GPU_batch_vertbuf_add(dm.batch, dm.weight_vbo, false);
  /* BFA - own shader for Soft and Crisp (#7368), see gpu_shader_puppet_highlight.bsl.hh. */
  GPU_batch_program_set_builtin(dm.batch, GPU_SHADER_PUPPET_HIGHLIGHT);

  float3 lo(FLT_MAX), hi(-FLT_MAX);
  for (const float3 &p : positions) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  dm.local_lo = lo;
  dm.local_hi = hi;
  dm.stamp = rm.stamp;
  dm.has_stamp = true;
}

/** Size of the object-space box in world units (the lift is a share of it). */
static float draw_mesh_world_size(const PuppetDrawMesh &dm, const float4x4 &obmat)
{
  float3 lo(FLT_MAX), hi(-FLT_MAX);
  for (int i = 0; i < 8; i++) {
    const float3 corner((i & 1) ? dm.local_hi.x : dm.local_lo.x,
                        (i & 2) ? dm.local_hi.y : dm.local_lo.y,
                        (i & 4) ? dm.local_hi.z : dm.local_lo.z);
    const float3 w = math::transform_point(obmat, corner);
    lo = math::min(lo, w);
    hi = math::max(hi, w);
  }
  return math::distance(lo, hi);
}

static bool puppet_part_equal(const PuppetPart &a, const PuppetPart &b)
{
  return a.main == b.main && a.context == b.context && a.pos == b.pos && a.count == b.count &&
         a.full_body == b.full_body;
}

static bool puppet_part_visible(const PuppetPart &part)
{
  return part.main.kind != PuppetLayer::Kind::None;
}

/**
 * Compute the part again when something it depends on changed: the skin point, the Level of the
 * tool settings, the skin table or the scan. `write_auto`: with the automatic level, put the level
 * of the chosen part into the tool settings so the header slider shows it (spec 4.2, only from the
 * mouse move, never from drawing). Returns true when the part changed.
 */
static bool puppet_hover_update_part(const bContext *C, const bool write_auto)
{
  PuppetHover &hover = puppet_hover();
  Object *ob_arm = puppet_active_pose_armature(C);
  const PuppetSkin *skin = ob_arm ? puppet_skin_find(ob_arm) : nullptr;
  if (ob_arm == nullptr || skin == nullptr || hover.arm_uid != ob_arm->id.session_uid ||
      hover.vertex < 0)
  {
    const bool was_visible = puppet_part_visible(hover.part);
    hover.part = PuppetPart();
    hover.part_key = 0;
    return was_visible;
  }
  const PuppetControls *controls = puppet_controls_find(ob_arm);
  PuppetLevel level;
  /* BFA - read only (#7368): drawing must not create the stored settings group of the tool. */
  if (!puppet_tool_level_get(C, level, write_auto)) {
    /* The tool settings of this area are not Puppet's (the tool changed): the defaults. */
    level = PuppetLevel();
  }
  uint64_t key = 0x77aa;
  auto mix = [&](const uint64_t v) { key ^= v + 0x9e3779b97f4a7c15ull + (key << 6) + (key >> 2); };
  mix(hover.arm_uid);
  mix(uint64_t(hover.section + 1));
  mix(hover.mesh_uid);
  mix(uint64_t(hover.vertex + 1));
  mix(uint64_t(level.level));
  mix(level.automatic ? 1 : 0);
  mix(level.hands_puppet ? 1 : 0);
  mix(skin->version);
  mix(controls ? controls->version : 0);
  if (key == hover.part_key) {
    return false;
  }
  const PuppetPart before = hover.part;
  puppet_part_compute(
      *skin, controls, hover.mesh_uid, hover.vertex, hover.section, level, hover.part);
  hover.part_key = key;
  /* Auto level writes the header slider: not while the overlays are off (the user asked for the
   * highlight to follow the overlays, and a slider that moves under an invisible hover is a ghost
   * edit). */
  const View3D *v3d = CTX_wm_view3d(C);
  const bool overlays_on = v3d != nullptr && (v3d->flag2 & V3D_HIDE_OVERLAYS) == 0;
  if (write_auto && overlays_on && level.automatic && hover.part.count > 0) {
    /* The automatic level never turns Full Body on (spec 4.2): at most 99. */
    const int shown = std::min(
        int(std::lround(100.0f * puppet_level_share(hover.part.pos, hover.part.count))), 99);
    if (shown != level.level) {
      puppet_tool_level_set(C, shown, true);
    }
  }
  return !puppet_part_equal(before, hover.part);
}

/**
 * The Crisp curve of the prototype (`look.py`, `style_params`) from the Tightness `t`: `k` is the
 * share of the smoothstep in the curve, `lo` and `hi` its thresholds around a weight of 0.5. Soft
 * sends k = 0 and the thresholds 0 and 1 (never equal, see the shader).
 */
static void puppet_style_curve(const PuppetDisplay &display, float &r_k, float &r_lo, float &r_hi)
{
  if (!display.crisp) {
    r_k = 0.0f;
    r_lo = 0.0f;
    r_hi = 1.0f;
    return;
  }
  const float t = std::clamp(display.tightness, 0.0f, 1.0f);
  const float half_width = std::max(0.03f, 0.5f * std::pow(1.0f - t, 0.55f));
  r_k = std::min(1.0f, t * 5.0f);
  r_lo = 0.5f - half_width;
  r_hi = 0.5f + half_width;
}

/**
 * The color of a scanned control from its bone, for the display setting "Bone Colors": the pose
 * bone's own color set, else the bone's, in its "selected" tone (the prototype's `bone_color`).
 * False for a bone with the default color or no such bone: the caller keeps the level color.
 */
static bool puppet_bone_color(const Object *ob_arm, const std::string &bone, float3 &r_color)
{
  const bPoseChannel *pchan = BKE_pose_channel_find_name(ob_arm->pose, bone.c_str());
  const Bone *bone_data = pchan ? pchan->bone_get(*ob_arm) : nullptr;
  if (pchan == nullptr || bone_data == nullptr) {
    return false;
  }
  const ThemeWireColor *wire = animrig::ANIM_bonecolor_posebone_get(
                                   bke::PChanBoneConst(pchan, bone_data))
                                   .effective_color();
  if (wire == nullptr) {
    return false;
  }
  r_color = float3(wire->select[0], wire->select[1], wire->select[2]) / 255.0f;
  return true;
}

/** Draw one layer of the part (depth pass, then the tint) for every mesh of the rig. */
static void puppet_draw_layer(PuppetDrawData *dd,
                              const int layer_index,
                              const PuppetLayer &layer,
                              const PuppetSkin &skin,
                              const PuppetControls *controls,
                              const Object *ob_arm,
                              const PuppetDisplay &display,
                              Span<PuppetRigMesh> meshes,
                              const float4x4 &view_mat,
                              const float3 &theme_color,
                              Set<uint64_t> &seen)
{
  /* Color, peak opacity and the strength of the Crisp outline of this layer. The outline follows
   * the fill: a face or finger patch has a full line (the prototype's `line=None`), a body section
   * the same factor as its fill (0.55 x Tint Strength, `puppet_v57.py:171`), the dimmed hand its
   * own dimming. */
  float3 color = theme_color;
  const float section_factor = PUPPET_TINT_OPACITY * display.tint_strength;
  float peak = section_factor;
  float line_factor = section_factor;
  if (layer.dimmed) {
    /* Blue-grey: the hand around a lit finger. */
    color = float3(0.55f, 0.62f, 0.78f);
    peak = PUPPET_CONTEXT_OPACITY;
    line_factor = PUPPET_CONTEXT_OPACITY / PUPPET_CONTROL_OPACITY;
  }
  else if (layer.use_level_color) {
    color = layer.level_color;
    peak = PUPPET_CONTROL_OPACITY;
    line_factor = 1.0f;
    float3 bone_color;
    if (display.bone_colors && layer.kind == PuppetLayer::Kind::Control && controls != nullptr &&
        layer.control >= 0 && layer.control < controls->names.size() &&
        puppet_bone_color(ob_arm, controls->names[layer.control], bone_color))
    {
      color = bone_color;
    }
  }
  const float gain = peak * display.opacity;
  float k, lo, hi;
  puppet_style_curve(display, k, lo, hi);
  /* The outline's half width in pixels: #UI_SCALE_FAC = `U.scale_factor`, the system DPI scale
   * times the UI Scale preference, the same factor the text and widgets of our 2D drawing use
   * (deviation 4 of the list in the file header: the prototype uses UI scale x native pixel size
   * only). */
  const float line_px = display.crisp ? PUPPET_OUTLINE_HALF_WIDTH * UI_SCALE_FAC : 0.0f;
  const float line_alpha = std::min(1.0f, display.opacity * line_factor);
  if (puppet_debug_enabled()) {
    /* For tests only (env var BFA_PUPPET_DEBUG): what is sent to the shader, once per change. */
    static float last[2][10] = {};
    const float now[10] = {
        color.x, color.y, color.z, gain, k, lo, hi, line_px, line_alpha, float(display.crisp)};
    if (std::memcmp(last[layer_index & 1], now, sizeof(now)) != 0) {
      std::memcpy(last[layer_index & 1], now, sizeof(now));
      std::printf(
          "PUPPET_DRAW|layer=%d|rgb=%.5f,%.5f,%.5f|gain=%.4f|k=%.3f|lo=%.3f|hi=%.3f|line_px=%.2f|"
          "line_alpha=%.3f|crisp=%d\n",
          layer_index,
          color.x,
          color.y,
          color.z,
          gain,
          k,
          lo,
          hi,
          line_px,
          line_alpha,
          display.crisp ? 1 : 0);
      std::fflush(stdout);
    }
  }
  for (const PuppetRigMesh &rm : meshes) {
    const PuppetSkinMesh *sm = nullptr;
    for (const PuppetSkinMesh &candidate : skin.meshes) {
      if (candidate.ob_uid == rm.ob_orig->id.session_uid) {
        sm = &candidate;
        break;
      }
    }
    /* A table older than the mesh (the next mouse move rebuilds it): draw nothing for it. */
    if (sm == nullptr || sm->verts_num != rm.mesh_eval->verts_num) {
      continue;
    }
    const uint64_t key = (uint64_t(rm.ob_orig->id.session_uid) << 1) | uint64_t(layer_index);
    seen.add(key);
    PuppetDrawMesh &dm = dd->meshes.lookup_or_add_default(key);
    const int tris_num = int(rm.mesh_eval->corner_tris().size());
    const uint64_t scan_version = controls ? controls->version : 0;
    if (!dm.has_shape || dm.layer != layer || dm.skin_version != skin.version ||
        dm.scan_version != scan_version || dm.verts_num != sm->verts_num ||
        dm.tris_num != tris_num)
    {
      draw_mesh_build_shape(dm, rm, skin, *sm, controls, layer);
      dm.skin_version = skin.version;
      dm.scan_version = scan_version;
    }
    if (dm.batch == nullptr || !dm.has_stamp || dm.stamp != rm.stamp) {
      draw_mesh_build_positions(dm, rm);
    }
    if (dm.batch == nullptr) {
      continue;
    }

    /* Model-view with the lift: a translation of the view-space z (towards the camera). */
    const float4x4 obmat = rm.ob_eval->object_to_world();
    float4x4 lift = float4x4::identity();
    lift[3][2] = PUPPET_LIFT_RATIO * draw_mesh_world_size(dm, obmat);
    GPU_matrix_push();
    GPU_matrix_set((lift * view_mat * obmat).ptr());

    /* The look: push constants only, set while the shader is bound (the model-view-projection
     * matrix goes with the bind). They stay for both passes below. */
    GPU_shader_bind(dm.batch->shader);
    GPU_batch_uniform_4f(dm.batch, "color", color.x, color.y, color.z, 1.0f);
    GPU_batch_uniform_1f(dm.batch, "gain", gain);
    GPU_batch_uniform_1f(dm.batch, "k", k);
    GPU_batch_uniform_1f(dm.batch, "lo", lo);
    GPU_batch_uniform_1f(dm.batch, "hi", hi);
    GPU_batch_uniform_1f(dm.batch, "line_px", line_px);
    GPU_batch_uniform_1f(dm.batch, "line_alpha", line_alpha);

    /* Pass 1, depth only: so the tint of a part that overlaps itself is painted once, by the
     * front-most skin. It passes against the real surface because it is lifted in front of it. */
    GPU_blend(GPU_BLEND_NONE);
    GPU_depth_test(GPU_DEPTH_LESS_EQUAL);
    GPU_depth_mask(true);
    GPU_color_mask(false, false, false, false);
    GPU_batch_draw(dm.batch);

    /* Pass 2, the tint: blended, depth write off, only where pass 1 left the front-most layer. */
    GPU_color_mask(true, true, true, true);
    GPU_depth_mask(false);
    GPU_blend(GPU_BLEND_ALPHA);
    GPU_batch_draw(dm.batch);

    GPU_matrix_pop();
  }
}

/**
 * BFA - true when the window position `xy` is over a visible header or tool header of `area`
 * (#7368). With region overlap the 3D region extends under these, so for the 3D region's own
 * events this is also true for the empty parts of the header, where the pointer is "in the
 * viewport" as far as `ED_screen_set_active_region` goes.
 */
static bool puppet_xy_in_own_header(const ScrArea *area, const int xy[2])
{
  if (area == nullptr) {
    return false;
  }
  for (const ARegion &region : area->regionbase) {
    if (!ELEM(region.regiontype, RGN_TYPE_HEADER, RGN_TYPE_TOOL_HEADER) ||
        (region.flag & RGN_FLAG_HIDDEN))
    {
      continue;
    }
    if (BLI_rcti_isect_pt_v(&region.winrct, xy)) {
      return true;
    }
  }
  return false;
}

/**
 * BFA - put the last part that was really lit back as the hover (#7368, the preview while a
 * setting is changed, see the file header). Only for `region` itself, only while nothing is lit
 * there now, and only when the walk from that part to the header took less than
 * #PUPPET_PREVIEW_KEEP_SECONDS (`left - time`, not the time since it was lit: the pointer may rest
 * on the header or in a popover as long as it likes) and its armature is still the active one.
 * The restored hover is display only. Returns true when a part is lit afterwards by this call.
 */
static bool puppet_hover_restore_last(const bContext *C, const ARegion *region)
{
  PuppetHover &hover = puppet_hover();
  const PuppetHover::LastVisible &last = hover.last_visible;
  if (last.region != region || last.vertex < 0 || puppet_part_visible(hover.part) ||
      last.left - last.time > PUPPET_PREVIEW_KEEP_SECONDS)
  {
    return false;
  }
  const Object *ob_arm = puppet_active_pose_armature(C);
  if (ob_arm == nullptr || ob_arm->id.session_uid != last.arm_uid) {
    return false;
  }
  hover.arm_uid = last.arm_uid;
  hover.section = last.section;
  hover.mesh_uid = last.mesh_uid;
  hover.vertex = last.vertex;
  hover.region = region;
  hover.preview_only = true;
  hover.part_key = 0;
  /* Not from the mouse (`write_auto` false): nothing is written to the header slider. */
  puppet_hover_update_part(C, false);
  return puppet_part_visible(hover.part);
}

static void puppet_highlight_draw(const bContext *C, ARegion *region, void *arg)
{
  PuppetDrawData *dd = static_cast<PuppetDrawData *>(arg);
  /* The callback is registered on the ARegionType, which is shared by every 3D view region of
   * every window, and runs for each of them. Draw only in the region that owns this group: this
   * keeps the tint out of views and workspaces where Puppet is not the tool (their group does not
   * exist) and stops it stacking once per view (Quad View, two 3D views). */
  if (region != dd->region) {
    return;
  }
  const PuppetHover &hover = puppet_hover();
  if (hover.region != region) {
    /* Not the region under the mouse (another view of Quad View or of the window): draw nothing
     * and build nothing. The GPU buffers of this view are freed here, at its first redraw after it
     * lost the hover (a hover change tags it, see #puppet_hover_set): idle views hold no memory,
     * and coming back costs one rebuild, which happens once per view change, not per mouse move.
     */
    if (!dd->meshes.is_empty()) {
      for (PuppetDrawMesh &dm : dd->meshes.values()) {
        draw_mesh_free(dm);
      }
      dd->meshes.clear();
    }
    return;
  }
  const View3D *v3d = CTX_wm_view3d(C);
  /* The tint is an overlay: no tint when the view's overlays are turned off. The hover state is
   * kept, so the tint is back on the next redraw after they are turned on. The caches are kept as
   * well (the user toggles overlays for a moment, not for good). */
  if (v3d == nullptr || (v3d->flag2 & V3D_HIDE_OVERLAYS)) {
    return;
  }
  /* HOOK (#7368 part 2b): the overlay settings will decide the final rule for hidden gizmos. Until
   * then the tint follows the gizmo toggles, like the hover (see the group poll). */
  if (v3d->gizmo_flag & (V3D_GIZMO_HIDE | V3D_GIZMO_HIDE_TOOL)) {
    return;
  }
  /* The mouse left this region for another one without a hover change here (see the known limits
   * in the file header): a redraw for any other reason clears the tint. Compared, never used. */
  const bScreen *screen = CTX_wm_screen(C);
  if (screen == nullptr) {
    return;
  }
  /* BFA - the preview while a display setting is changed (#7368, see the file header): the pointer
   * is on this view's own header or tool header, or a popover opened from there is open. In both
   * the Overlays popover is the way to the settings and the highlight has to stay to judge them
   * by. Two things say so: the screen's active region is a header or tool header of this very area
   * (the pointer is on a header button, or in a popover, which never becomes the active region
   * itself, so the header it opened from stays), or the pointer is on an empty part of that
   * header, where it still counts as being in this region. */
  bool preview = false;
  if (screen->active_region != region) {
    const ARegion *active = screen->active_region;
    const ScrArea *area = CTX_wm_area(C);
    preview = active != nullptr && area != nullptr &&
              ELEM(active->regiontype, RGN_TYPE_HEADER, RGN_TYPE_TOOL_HEADER) &&
              BLI_findindex(&area->regionbase, active) != -1;
    if (puppet_debug_enabled()) {
      static int last_type = -2;
      const int type = active ? int(active->regiontype) : -1;
      if (type != last_type) {
        last_type = type;
        std::printf("PUPPET_ACTIVE_REGION|type=%d|preview=%d\n", type, preview);
        std::fflush(stdout);
      }
    }
    if (!preview) {
      return;
    }
  }
  else if (const wmWindow *win = CTX_wm_window(C); win && win->runtime->eventstate) {
    preview = puppet_xy_in_own_header(CTX_wm_area(C), win->runtime->eventstate->xy);
  }
  if (hover.vertex < 0 && !(preview && puppet_hover_restore_last(C, region))) {
    return;
  }
  /* Only while the mode is Pose Mode and the hovered armature is still the active one. */
  Object *ob_arm = puppet_active_pose_armature(C);
  if (ob_arm == nullptr || ob_arm->id.session_uid != hover.arm_uid) {
    return;
  }
  const PuppetSkin *skin = puppet_skin_find(ob_arm);
  Depsgraph *depsgraph = CTX_data_depsgraph_pointer(C);
  if (skin == nullptr || depsgraph == nullptr) {
    return;
  }
  /* Level, the scan or the skin table may have changed since the last mouse move (the header
   * slider, Ctrl+wheel, a scan that just finished). The hover is the shared state; this only
   * refreshes the part computed from it. */
  puppet_hover_update_part(C, false);
  const PuppetPart &part = hover.part;
  if (!puppet_part_visible(part)) {
    return;
  }
  const Vector<PuppetRigMesh> meshes = puppet_rig_meshes(depsgraph, v3d, ob_arm);
  if (meshes.is_empty()) {
    return;
  }
  const PuppetControls *controls = puppet_controls_find(ob_arm);

  float3 color;
  ui::theme::get_color_3fv(TH_SELECT, color);

  /* GPU state: remember it, the other overlays draw after us. */
  const GPUBlend blend_prev = GPU_blend_get();
  const GPUDepthTest depth_test_prev = GPU_depth_test_get();
  const bool depth_mask_prev = GPU_depth_mask_get();

  float4x4 view_mat;
  GPU_matrix_model_view_get(view_mat.ptr());

  /* The display settings of the tool (Soft or Crisp, Highlight, ...), read every draw: they are a
   * few IDProperty lookups and make a change show at once. */
  PuppetDisplay display;
  puppet_tool_display_get(C, display);

  if (puppet_debug_enabled()) {
    /* For tests only: this view really draws a tint now (which view: its left and bottom edge). */
    std::printf("PUPPET_DRAWN|x=%d|y=%d|part=%d\n",
                region->winrct.xmin,
                region->winrct.ymin,
                int(part.main.kind));
    std::fflush(stdout);
  }
  Set<uint64_t> seen;
  if (part.context.kind != PuppetLayer::Kind::None) {
    puppet_draw_layer(
        dd, 0, part.context, *skin, controls, ob_arm, display, meshes, view_mat, color, seen);
  }
  /* "Highlight sections" off: a body section (not a scanned control or a finger) is not tinted.
   * The buffers of the layer are dropped below like any layer that is not drawn. */
  const bool is_section = part.main.kind == PuppetLayer::Kind::Sections &&
                          !part.main.use_level_color && !part.main.dimmed;
  if (display.highlight_sections || !is_section) {
    puppet_draw_layer(
        dd, 1, part.main, *skin, controls, ob_arm, display, meshes, view_mat, color, seen);
  }

  /* Forget the meshes and layers that are not drawn any more (deleted, hidden, other rig, the hand
   * context that went away): they would keep their GPU buffers until the group dies. */
  Vector<uint64_t> stale;
  for (const auto item : dd->meshes.items()) {
    if (!seen.contains(item.key)) {
      stale.append(item.key);
    }
  }
  for (const uint64_t key : stale) {
    draw_mesh_free(dd->meshes.lookup(key));
    dd->meshes.remove(key);
  }

  /* HOOK (part 2b): fades in and out (needs a redraw timer, see the build indicator part). */
  /* HOOK (part 2b): the mode bubble in the navigation gizmo row. */
  /* HOOK (slice 3): pins (red-orange), locks (blue) and the drag color (theme "object active")
   * for the section that is being dragged. */

  GPU_blend(blend_prev);
  GPU_depth_test(depth_test_prev);
  GPU_depth_mask(depth_mask_prev);
  GPU_color_mask(true, true, true, true);
}

static void puppet_draw_data_free(void *arg)
{
  PuppetDrawData *dd = static_cast<PuppetDrawData *>(arg);
  for (PuppetDrawMesh &dm : dd->meshes.values()) {
    draw_mesh_free(dm);
  }
  MEM_delete(dd);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Preview Timer
 *
 * BFA (#7368). The pointer arrives on this view's header or tool header after walking across
 * empty background (which cleared the hover): nothing tells the view. A header button sends no
 * event to it, a popover does not redraw it, and the redraw of the first changed setting comes too
 * late for the person who wants to see the part before touching anything. This timer, on the main
 * thread like `bpy.app.timers`, looks ten times a second at one thing, a few pointer compares: is
 * the active region of a window the header of a 3D view whose last lit part could be restored and
 * is not lit now. If so it asks that view for ONE redraw per arrival, and the draw callback puts
 * the part back (#puppet_hover_restore_last). It exists while at least one Puppet gizmo group
 * does, and ends itself after the last one.
 * \{ */

static int g_preview_groups = 0;
/** The header region a redraw was asked for, so one arrival asks once. Pointer compare only. */
static const ARegion *g_preview_tagged = nullptr;
/** Test only: how often the timer asked for a redraw. */
static int g_preview_tags = 0;

static double puppet_preview_timer(uintptr_t /*uuid*/, void * /*user_data*/)
{
  if (g_preview_groups <= 0) {
    return -1.0;
  }
  const wmWindowManager *wm = G_MAIN ? G_MAIN->wm.first() : nullptr;
  if (wm == nullptr) {
    return 0.1;
  }
  const PuppetHover &hover = puppet_hover();
  const PuppetHover::LastVisible &last = hover.last_visible;
  bool header_active = false;
  if (last.region != nullptr && last.vertex >= 0) {
    for (const wmWindow &win : wm->windows) {
      const bScreen *screen = WM_window_get_active_screen(&win);
      const ARegion *active = screen ? screen->active_region : nullptr;
      if (active == nullptr || !ELEM(active->regiontype, RGN_TYPE_HEADER, RGN_TYPE_TOOL_HEADER)) {
        continue;
      }
      for (const ScrArea &area : screen->areabase) {
        if (BLI_findindex(&area.regionbase, active) == -1) {
          continue;
        }
        for (const ARegion &candidate : area.regionbase) {
          if (&candidate != last.region) {
            continue;
          }
          header_active = true;
          const bool lit = puppet_part_visible(hover.part) && hover.region == last.region;
          if (!lit && g_preview_tagged != active) {
            g_preview_tagged = active;
            g_preview_tags++;
            if (puppet_debug_enabled()) {
              std::printf("PUPPET_PREVIEW|tag|%d\n", g_preview_tags);
              std::fflush(stdout);
            }
            ED_region_tag_redraw_no_rebuild(const_cast<ARegion *>(&candidate));
          }
        }
      }
    }
  }
  if (!header_active) {
    g_preview_tagged = nullptr;
  }
  return 0.1;
}

static void puppet_preview_group_added()
{
  g_preview_groups++;
  if (!BLI_timer_is_registered(uintptr_t(&g_preview_groups))) {
    BLI_timer_register(
        uintptr_t(&g_preview_groups), puppet_preview_timer, nullptr, nullptr, 0.1, false);
  }
}

static void puppet_preview_group_removed()
{
  /* The timer ends itself at its next tick when the count is 0 (it may be gone already: file load
   * and exit remove timers before the gizmo groups are freed). */
  g_preview_groups = std::max(0, g_preview_groups - 1);
  if (g_preview_groups == 0) {
    BLI_timer_unregister(uintptr_t(&g_preview_groups));
    g_preview_tagged = nullptr;
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Hover Gizmo
 * \{ */

/**
 * Redraw one region. `region` may be a stale pointer (see #PuppetHover::region), so it is looked
 * up among the live 3D view regions first and only tagged when found. Searching costs a few
 * pointer compares (a handful of areas per window) and happens only when the hovered part or view
 * changes, not on every mouse move.
 */
static void puppet_tag_redraw_region(const bContext *C, const ARegion *region)
{
  const wmWindowManager *wm = CTX_wm_manager(C);
  if (wm == nullptr || region == nullptr) {
    return;
  }
  for (const wmWindow &win : wm->windows) {
    const bScreen *screen = WM_window_get_active_screen(&win);
    if (screen == nullptr) {
      continue;
    }
    for (const ScrArea &area : screen->areabase) {
      if (area.spacetype != SPACE_VIEW3D) {
        continue;
      }
      for (const ARegion &candidate : area.regionbase) {
        if (&candidate == region) {
          /* No UI rebuild: only the 3D draw callback changes. */
          ED_region_tag_redraw_no_rebuild(const_cast<ARegion *>(&candidate));
          return;
        }
      }
    }
  }
}

void puppet_hover_tag_redraw(const bContext *C)
{
  puppet_tag_redraw_region(C, puppet_hover().region);
}

/**
 * Store the hover and redraw what changes: the region the mouse is over now (it gains or changes
 * the tint) and, when the mouse came from another region, that one (it loses the tint). Nothing
 * else: the other 3D views draw no tint, so redrawing them on every hover change would be wasted
 * frames of a whole scene (the cost grew with the number of views).
 */
static void puppet_hover_set(const bContext *C,
                             ARegion *region,
                             const uint arm_uid,
                             const PuppetHit *hit)
{
  PuppetHover &hover = puppet_hover();
  const int section = hit ? hit->section : -1;
  const uint mesh_uid = hit ? hit->mesh_uid : 0;
  const int vertex = hit ? hit->vertex : -1;
  const ARegion *region_prev = hover.region;
  const bool visible_before = puppet_part_visible(hover.part);
  const bool same_point = hover.arm_uid == arm_uid && hover.section == section &&
                          hover.mesh_uid == mesh_uid && hover.vertex == vertex &&
                          hover.region == region;
  hover.arm_uid = arm_uid;
  hover.section = section;
  hover.mesh_uid = mesh_uid;
  hover.vertex = vertex;
  hover.region = region;
  /* A real pick: the part is the one under the pointer again. */
  hover.preview_only = false;

  /* The part follows the skin point, Level and the scan: it can change while the point does not
   * (the scan finished, Level moved) and the point can change without the part changing. */
  bool part_changed = puppet_hover_update_part(C, true);
  if (puppet_part_visible(hover.part) && region != nullptr) {
    /* BFA - the last lit part, for the preview while a setting is changed (#7368). */
    hover.last_visible.arm_uid = arm_uid;
    hover.last_visible.section = section;
    hover.last_visible.mesh_uid = mesh_uid;
    hover.last_visible.vertex = vertex;
    hover.last_visible.region = region;
    hover.last_visible.time = BLI_time_now_seconds();
    hover.last_visible.left = hover.last_visible.time;
  }
  if (same_point && !part_changed) {
    return;
  }
  const bool visible_after = puppet_part_visible(hover.part);

  if (visible_before && region_prev && region_prev != region) {
    puppet_tag_redraw_region(C, region_prev);
  }
  /* The current region needs a redraw when it shows a tint now, or showed one before (the mouse
   * stayed in it and the part changed or went away). A region that never showed one needs none. */
  if (region && (visible_after || (visible_before && region_prev == region))) {
    ED_region_tag_redraw_no_rebuild(region);
  }
}

static int gizmo_puppet_preselect_test_select(bContext *C, wmGizmo * /*gz*/, const int mval[2])
{
  /* Navigation in progress: the picture changes under the mouse every frame, nothing to compute
   * and the tint would trail behind (same rule as the mesh preselect gizmo). */
  if (G.moving) {
    return -1;
  }
  if (const RegionView3D *rv3d = CTX_wm_region_view3d(C)) {
    /* NDOF and trackpad navigation set this tag instead of G.moving. */
    if (rv3d->runtime->tags & bke::RV3D_TAG_NAVIGATING) {
      return -1;
    }
  }
  Object *ob_arm = puppet_active_pose_armature(C);
  ARegion *region = CTX_wm_region(C);
  if (ob_arm == nullptr || region == nullptr) {
    puppet_hover_set(C, region, 0, nullptr);
    return -1;
  }
  /* BFA - an overlapping region over this one: the header or tool header over the top, the tool
   * bar or the sidebar at the side. With region overlap the mouse moves over their buttons also
   * reach this (window) region, but the active region of the screen is that other region, and the
   * pointer is not over the body: keep the last hover, do not pick (#7368). Another 3D view's
   * region (two views, Quad View) is a window region too and is the normal case of the mouse
   * arriving from there: it updates the hover as before. A popover is not this case: it swallows
   * the mouse moves while it is open, nothing arrives here, and the active region stays the header
   * it opened from (see the file header). */
  if (const bScreen *screen = CTX_wm_screen(C);
      screen && screen->active_region && screen->active_region != region &&
      screen->active_region->regiontype != RGN_TYPE_WINDOW)
  {
    /* What is kept is not under the pointer: display only (#7368). */
    if (puppet_hover().region == region) {
      puppet_hover().preview_only = true;
    }
    return -1;
  }
  /* BFA - the pointer on an EMPTY part of this view's header or tool header (the 3D region extends
   * under them, so it is "the viewport" for the active region and the move reaches us): the
   * highlight preview of #7368. The pick there would be empty background or the body behind the
   * header, and replace the hover that the user is about to judge a setting by. Keep it, and bring
   * the last lit part back when the hover was cleared on the way (the path from the body crosses
   * background). Only for this view's hover: coming from another view the normal path below runs,
   * so that view loses its tint. */
  if (const wmWindow *win = CTX_wm_window(C);
      win && region->winrct.xmax > region->winrct.xmin && puppet_hover().region == region)
  {
    const int xy[2] = {region->winrct.xmin + mval[0], region->winrct.ymin + mval[1]};
    if (puppet_xy_in_own_header(CTX_wm_area(C), xy)) {
      /* The kept hover is not under the pointer: display only, nothing acts on it (#7368). */
      puppet_hover().preview_only = true;
      if (puppet_hover_restore_last(C, region)) {
        ED_region_tag_redraw_no_rebuild(region);
      }
      return -1;
    }
  }

  /* BFA - where the pointer is, for a Level pop-up that a panel starts (#7368). */
  puppet_hud_note_hover(region, mval);
  /* BFA - a pick in the viewport: the preview limit counts up to the last one before the pointer
   * goes to the header (#7368). */
  if (puppet_hover().last_visible.region == region) {
    puppet_hover().last_visible.left = BLI_time_now_seconds();
  }

  const bool debug = puppet_debug_enabled();
  const double t0 = debug ? BLI_time_now_seconds() : 0.0;
  PuppetHit hit;
  const bool found = puppet_pick(C, region, mval, hit);
  const int section = (found && hit.section >= 0) ? hit.section : -1;
  puppet_hover_set(C, region, ob_arm->id.session_uid, found ? &hit : nullptr);

  if (debug) {
    /* For tests only (env var BFA_PUPPET_DEBUG); never printed in normal use. */
    const double pick_us = (BLI_time_now_seconds() - t0) * 1.0e6;
    const PuppetHover &hover = puppet_hover();
    const PuppetPart &part = hover.part;
    const PuppetControls *controls = puppet_controls_find(ob_arm);
    std::string what = "-";
    if (part.main.kind == PuppetLayer::Kind::Control && controls) {
      what = "control:" + controls->names[part.main.control];
    }
    else if (part.main.kind == PuppetLayer::Kind::Sections) {
      const PuppetSkin *skin = puppet_skin_find(ob_arm);
      what = "sections:" + std::to_string(part.main.sections.size());
      if (skin && !part.main.sections.is_empty()) {
        what += ":" + skin->section_names[part.main.sections[0]];
      }
    }
    std::printf("PUPPET_PICK|%d|%d|%s|%s|%d|%.1f|%.3f|part=%s|pos=%d/%d|full=%d|ctx=%d\n",
                mval[0],
                mval[1],
                found ? hit.ob_orig->id.name + 2 : "-",
                section >= 0 ? hit.bone.c_str() : "-",
                found ? hit.tri : -1,
                pick_us,
                hit.build_ms,
                what.c_str(),
                part.pos,
                part.count,
                part.full_body ? 1 : 0,
                part.context.kind == PuppetLayer::Kind::None ? 0 :
                                                               int(part.context.sections.size()));
    std::fflush(stdout);
  }

  /* Never a hit: this gizmo only watches the mouse. */
  return -1;
}

static wmOperatorStatus gizmo_puppet_preselect_invoke(bContext * /*C*/,
                                                      wmGizmo * /*gz*/,
                                                      const wmEvent * /*event*/)
{
  /* Let the press reach the tool keymap (POSE_OT_puppet). */
  return OPERATOR_PASS_THROUGH;
}

static void gizmo_puppet_preselect_draw(const bContext * /*C*/, wmGizmo * /*gz*/)
{
  /* Nothing: the tint is a region draw callback (it needs the scene depth buffer). */
}

static void gizmo_puppet_preselect_setup(wmGizmo *gz)
{
  /* So it can be "highlighted" without the tweak operator handling its input (as the mesh
   * preselect gizmo does). */
  gz->flag |= WM_GIZMO_HIDDEN_KEYMAP;
}

static void GIZMO_GT_puppet_preselect_3d(wmGizmoType *gzt)
{
  gzt->idname = "GIZMO_GT_puppet_preselect_3d";
  gzt->invoke = gizmo_puppet_preselect_invoke;
  gzt->draw = gizmo_puppet_preselect_draw;
  gzt->test_select = gizmo_puppet_preselect_test_select;
  gzt->setup = gizmo_puppet_preselect_setup;
  gzt->struct_size = sizeof(wmGizmo);
}

void ED_gizmotypes_puppet_preselect_3d()
{
  WM_gizmotype_append(GIZMO_GT_puppet_preselect_3d);
  puppet_pick_callbacks_register();
  /* BFA - the "Building Puppet" panel draws in the 3D view's region (#7368). */
  puppet_hud_register();
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Gizmo Group
 * \{ */

static bool WIDGETGROUP_puppet_preselect_poll(const bContext *C, wmGizmoGroupType *gzgt)
{
  if (!ED_gizmo_poll_or_unlink_delayed_from_tool(C, gzgt)) {
    return false;
  }
  /* HOOK (#7368 part 2b): the overlay settings will decide the final rule for hidden gizmos. Until
   * then the hover follows the gizmo toggles (like the stencil and tool gizmos): no hover while
   * the viewport's gizmos or its tool gizmos are hidden. The poll also decides whether the hover
   * gizmo is tested at all, which is why this lives here and not in the draw callback only. */
  const View3D *v3d = CTX_wm_view3d(C);
  if (v3d == nullptr || (v3d->gizmo_flag & (V3D_GIZMO_HIDE | V3D_GIZMO_HIDE_TOOL))) {
    return false;
  }
  /* BFA - the highlight is an overlay: no hover (and so no Auto level write, no scan start) while
   * the overlays of this view are off (#7368). */
  if (v3d->flag2 & V3D_HIDE_OVERLAYS) {
    return false;
  }
  /* Pose Mode of an armature only. */
  return puppet_active_pose_armature(C) != nullptr;
}

static void WIDGETGROUP_puppet_preselect_setup(const bContext *C, wmGizmoGroup *gzgroup)
{
  const wmGizmoType *gzt = WM_gizmotype_find("GIZMO_GT_puppet_preselect_3d", true);
  WM_gizmo_new_ptr(gzt, gzgroup, nullptr);

  /* The region draw callback lives and dies with the group, so it exists only while the tool is
   * active in this view. The group, and with it this data, is freed together with the region's
   * gizmo map, so the region pointer cannot dangle. */
  ARegion *region = CTX_wm_region(C);
  BLI_assert(region != nullptr);
  /* The tool was chosen (again) in this view: a scan that Esc stopped earlier may start again. */
  if (Object *ob_arm = puppet_active_pose_armature(C)) {
    puppet_scan_forget_cancel(ob_arm);
  }
  PuppetDrawData *dd = MEM_new<PuppetDrawData>(__func__);
  dd->region = region;
  dd->art = region->runtime->type;
  dd->draw_handle = ED_region_draw_cb_activate(
      dd->art, puppet_highlight_draw, dd, REGION_DRAW_POST_VIEW);
  gzgroup->customdata = dd;
  puppet_preview_group_added();
  gzgroup->customdata_free = [](void *arg) {
    PuppetDrawData *dd = static_cast<PuppetDrawData *>(arg);
    puppet_preview_group_removed();
    ED_region_draw_cb_exit(dd->art, dd->draw_handle);
    puppet_draw_data_free(dd);
    /* No stale tint in the other views when the tool goes away here. Must not allocate the
     * storage: at exit this can run after #puppet_pick_exit. */
    puppet_hover_clear();
    /* BFA - the tool left this view (tool or mode change): no Level pop-up stays (#7368). */
    puppet_hud_popup_end();
  };
}

void VIEW3D_GGT_puppet_preselect(wmGizmoGroupType *gzgt)
{
  gzgt->name = "Puppet Preselect";
  gzgt->idname = "VIEW3D_GGT_puppet_preselect";

  /* No WM_GIZMOGROUPTYPE_TOOL_FALLBACK_KEYMAP: this gizmo never reports a hit, so with that flag
   * the fallback (select) keymap would run BEFORE the Puppet tool keymap whenever the header's
   * Drag is Select, and a plain drag would box-select instead of puppeting. */
  gzgt->flag = WM_GIZMOGROUPTYPE_3D;

  gzgt->gzmap_params.spaceid = SPACE_VIEW3D;
  gzgt->gzmap_params.regionid = RGN_TYPE_WINDOW;

  gzgt->poll = WIDGETGROUP_puppet_preselect_poll;
  gzgt->setup = WIDGETGROUP_puppet_preselect_setup;
}

void ED_puppet_pick_exit()
{
  puppet_pick_exit();
}

/** \} */

}  // namespace blender
