/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * Puppet pose tool (BFA), part 2b-1 (#7368): the Level rule.
 *
 * Which part of the rig is the pointer over, given the skin point, the control scan and the Level
 * of the tool settings. This is the behaviour of the prototype's `candidates_at`, `default_pos`
 * and `level_pos` (Puppet UX spec, sections 5.2 and 5.5; the document is not in this tree), in
 * the same constants, with these differences that are on purpose:
 * - No name tables and no joint dots yet: the "prefer body" rule of spec 5.3 needs the dots of the
 *   solver (slice 3), so the automatic level here only decides between the controls and the body
 *   by influence.
 * - Full Body does not use the orphan highlight of the prototype (it needs the joint map of the
 *   solver). A hand is the cluster of sections under a deform bone with at least four finger
 *   chains; the head is the broadest control that reaches this skin point (see
 *   `PUPPET_GROUP_MASS_MIN`). Where neither exists, the section is lit.
 *
 * Pure function of its inputs: no GPU, no context, no Blender data (so it can be tested, and
 * called from the draw callback).
 */

#include <cmath>

#include "BLI_math_vector.hh"

#include "puppet_scan.hh"

namespace blender {

/** Full Body lights a control as "the whole part" only when it moves at least this much. */
static constexpr float PUPPET_GROUP_MASS_MIN = 0.5f;

float puppet_level_share(const int pos, const int count)
{
  return count > 1 ? float(pos) / float(count - 1) : 1.0f;
}

float3 puppet_level_color_at(const float t)
{
  /* Blue = the smallest control here, orange = the broadest, the orange of the puppet selector.
   * The middle keeps the half way point from going grey (spec 8, "Level colours"). */
  const float3 low(0.20f, 0.45f, 0.95f);
  const float3 mid(0.78f, 0.50f, 0.62f);
  const float3 high(1.0f, 0.55f, 0.0f);
  return t < 0.5f ? low + (mid - low) * (2.0f * t) : mid + (high - mid) * (2.0f * t - 1.0f);
}

float3 puppet_level_color(const int pos, const int count)
{
  return puppet_level_color_at(puppet_level_share(pos, count));
}

/** Layer of one section, or its finger when it sits in a hand, see #PuppetCluster. */
static void section_layers(const PuppetSkin &skin,
                           const int section,
                           const bool whole_cluster,
                           PuppetPart &r_part)
{
  r_part.main = PuppetLayer();
  r_part.context = PuppetLayer();
  if (section < 0 || section >= skin.section_names.size()) {
    return;
  }
  const int cluster = section < skin.section_cluster.size() ? skin.section_cluster[section] : -1;
  r_part.main.kind = PuppetLayer::Kind::Sections;
  if (cluster < 0) {
    r_part.main.sections.append(section);
    return;
  }
  const PuppetCluster &cl = skin.clusters[cluster];
  if (whole_cluster) {
    r_part.main.sections = cl.sections;
    return;
  }
  /* A finger (the chain below the hand bone) lights in the normal colour, the hand around it is
   * drawn dimmed (user request: "the hand dims when a finger is the hovered part"). The hand bone
   * itself lights alone. */
  const int ray = skin.section_ray[section];
  if (ray >= 0) {
    r_part.main.sections = cl.rays[ray];
    r_part.context.kind = PuppetLayer::Kind::Sections;
    r_part.context.sections = cl.sections;
    r_part.context.dimmed = true;
  }
  else {
    r_part.main.sections.append(section);
  }
}

void puppet_part_compute(const PuppetSkin &skin,
                         const PuppetControls *controls,
                         const uint mesh_uid,
                         const int vertex,
                         const int section,
                         const PuppetLevel &level,
                         PuppetPart &io)
{
  const int previous_control = io.control;
  io = PuppetPart();

  /* The controls that reach this skin point, small to big (the scan sorted them by mass). */
  Vector<int> cands;
  Vector<float> cand_weight;
  if (controls != nullptr && vertex >= 0) {
    for (const PuppetControlMesh &cm : controls->meshes) {
      if (cm.ob_uid != mesh_uid || vertex >= cm.verts_num) {
        continue;
      }
      /* The scan was made on the evaluated mesh of a private graph. When it has another vertex
       * count than the viewport's (a subdivision that only the viewport does on the GPU), the
       * vertex index of the hover does not mean the same point: no control is offered. */
      bool same_mesh = false;
      for (const PuppetSkinMesh &sm : skin.meshes) {
        same_mesh = same_mesh || (sm.ob_uid == mesh_uid && sm.verts_num == cm.verts_num);
      }
      if (!same_mesh) {
        break;
      }
      for (int i = cm.vert_offsets[vertex]; i < cm.vert_offsets[vertex + 1]; i++) {
        const int c = cm.vert_controls[i];
        const float w = cm.vert_weights[i];
        /* Offered when it reaches this point at 0.35, or at 0.12 when it has real reach (the jaw
         * at the corner of the lip). Spec 5.2. */
        if (w >= PUPPET_PICK_MIN ||
            (w >= PUPPET_PICK_MIN_BROAD && controls->mass[c] >= PUPPET_DEFAULT_MASS))
        {
          cands.append(c);
          cand_weight.append(w);
        }
      }
      break;
    }
  }
  const int controls_num = int(cands.size());
  /* The body entry closes the list when anything reaches the point (spec 5.2). */
  const int count = controls_num > 0 ? controls_num + 1 : 0;
  io.count = count;

  /* Full Body (level 100): the whole group. Spec 5.5: "the candidate list is emptied". */
  if (level.level >= 100) {
    io.full_body = true;
    const int cluster = (section >= 0 && section < skin.section_cluster.size()) ?
                            skin.section_cluster[section] :
                            -1;
    if (cluster >= 0) {
      section_layers(skin, section, true, io);
    }
    else if (controls_num > 0 && controls->mass[cands.last()] >= PUPPET_GROUP_MASS_MIN) {
      io.main.kind = PuppetLayer::Kind::Control;
      io.main.control = cands.last();
    }
    else {
      section_layers(skin, section, false, io);
      io.context = PuppetLayer();
    }
    io.pos = count > 0 ? count - 1 : -1;
    return;
  }

  /* The position in the list. */
  int pos = -1;
  if (count > 0) {
    bool all_hand = controls_num > 0;
    for (int i = 0; i < controls_num; i++) {
      all_hand = all_hand && controls->on_hand[cands[i]];
    }
    if (level.automatic && level.hands_puppet && all_hand) {
      /* "Prefer body" (spec 5.3, first rule): with the Puppet moving the hands, a point where only
       * finger and palm controls reach belongs to the body tool, so the finger and the hand are
       * lit as body parts (finger normal, hand dimmed). With Hands set to Controls the finger
       * controls are offered like any other. Held levels reach the controls as usual. */
      pos = count - 1;
    }
    else if (level.automatic) {
      /* Best of "influence times the square root of the reach, damped when the control moves most
       * of the head" among the controls that reach at 0.35 (spec 5.2, `default_pos`). */
      float best = -1.0f;
      pos = 0;
      for (int i = 0; i < controls_num; i++) {
        const float mass = controls->mass[cands[i]];
        const float damp = std::min(1.0f, 0.15f / mass);
        const float score = cand_weight[i] >= PUPPET_PICK_MIN ?
                                cand_weight[i] * std::sqrt(mass) * damp * damp :
                                -1.0f;
        if (score > best) {
          best = score;
          pos = i;
        }
      }
    }
    else {
      /* A held level is a share of the list: 0 = the smallest, 1 = the broadest. The control that
       * was chosen stays while it is within one step of the share, so it does not flicker while
       * the pointer moves (spec 5.2, `level_pos`). */
      const float share = float(level.level) / 100.0f;
      const float want = share * float(count - 1);
      int current = -1;
      for (int i = 0; i < controls_num; i++) {
        if (cands[i] == previous_control) {
          current = i;
        }
      }
      if (current >= 0 && share > 0.0f && share < 1.0f && std::abs(float(current) - want) <= 1.0f)
      {
        pos = current;
      }
      else {
        pos = int(std::floor(want + 0.5f));
      }
    }
    pos = std::clamp(pos, 0, count - 1);
  }
  io.pos = pos;

  if (pos >= 0 && pos < controls_num) {
    io.control = cands[pos];
    io.main.kind = PuppetLayer::Kind::Control;
    io.main.control = io.control;
    io.main.use_level_color = true;
    io.main.level_color = puppet_level_color(pos, count);
    /* A control that sits in a hand: the hand around it dims too. */
    const int cluster = (section >= 0 && section < skin.section_cluster.size()) ?
                            skin.section_cluster[section] :
                            -1;
    if (cluster >= 0) {
      io.context.kind = PuppetLayer::Kind::Sections;
      io.context.sections = skin.clusters[cluster].sections;
      io.context.dimmed = true;
    }
    return;
  }
  /* The body entry, or no control reaches the point: the section of part 2a. */
  section_layers(skin, section, false, io);
}

}  // namespace blender
