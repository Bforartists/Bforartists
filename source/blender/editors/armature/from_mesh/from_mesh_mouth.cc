/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, puppet jaws (#7373): an open mouth (a sock puppet, a crocodile, a wolf
 * head, a dragon) gets a lower and an upper jaw bone with one hinge, at every Detail. The other
 * head paths need shoulders or two pairs of legs and look for no mouth, so this step looks at the
 * mesh alone and works on every mesh with a mirror plane (Symmetry on).
 *
 * Finding the mouth. The mirror plane cuts the mesh in a flat outline. Seen along a forward
 * direction, lines across this outline cross one stretch of solid behind the mouth and two in the
 * mouth, the upper and the lower jaw. Where one stretch forks into two that both end by themselves
 * is the corner of the mouth. Cross sections across the forward direction then have to show two
 * separate outlines that are both wide: a fin, a forked tail or a horn is thin. All sizes are
 * shares of the height of the head at the mouth or of the size of the mesh.
 *
 * A mouth lies on the plane between left and right. A round head is mirror symmetric from front to
 * back too: when the rig was built about that plane, the mouth on the other one says so and the
 * rig is made again (#analyse_rig).
 *
 * Invariants:
 * - No open mouth found: the rig is not touched.
 * - Every mouth has one `jaw` and one `jaw.upper`, both deform bones on the mirror plane, with the
 *   same head (the hinge). Neither has a child that was not inside its jaw before.
 * - The hinge frame (#PuppetMouth) is orthonormal: forward and up lie in the mirror plane, side is
 *   its normal.
 * - In front of the hinge a vertex has weight on one jaw only: the one its skin leads back to, or
 *   where that is not known, the one on its side of the mouth line. A loose piece (a tooth, an
 *   eyeball) follows one bone as a whole.
 * - Vertices at the same place get the same weights (split edges do not open).
 * - A `head` far from the mouth, and the jaw of another figure in the same mesh, are left alone.
 * - Bones named head, neck, spine, arm, leg, ear, hand or shoulder are never taken away.
 */

#include <algorithm>
#include <limits>
#include <optional>

#include "BKE_deform.hh"
#include "BKE_mesh.hh"
#include "BKE_object_deform.h"

#include "BLI_map.hh"
#include "BLI_math_base.hh"
#include "BLI_math_geom_c.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_vector.hh"
#include "BLI_string_ref.hh"

#include "DEG_depsgraph.hh"

#include "DNA_mesh_types.h"
#include "DNA_meshdata_types.h"
#include "DNA_object_types.h"

#include "from_mesh.hh"
#include "from_mesh_mouth.hh"
#include "from_mesh_section.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** Outlines below this share of the area of the largest one (a tooth, an eye) are not looked at.
 */
constexpr float SMALL_OUTLINE = 0.04f;
/** Lines across the outline, per box diagonal of the mesh. */
constexpr float LINES_PER_DIAGONAL = 300.0f;
/** The forward directions tried, degrees above and below level. */
constexpr int PITCH_MAX = 50, PITCH_STEP = 10;
/** The shorter jaw is at least this long, as a share of the size of the mesh. */
constexpr float LENGTH_OF_SIZE_MIN = 0.05f;
/** Both jaws together: head height D = thickness of the two. The mouth is this long, in D. */
constexpr float LENGTH_MIN = 0.4f, LENGTH_MAX = 6.0f;
/** Each jaw is at least this thick and this wide, in D. */
constexpr float THICK_MIN = 0.12f, WIDTH_MIN = 0.3f;
/** Longer jaw / shorter jaw, and thicker / thinner, at most. */
constexpr float LENGTH_RATIO_MAX = 1.8f, THICK_RATIO_MAX = 4.0f;
/** The two jaws are about equally wide where the mouth is measured first (two tails, the arm and
 * the table of a microscope are not). */
constexpr float WIDTH_RATIO_MAX = 1.5f;
/** Just behind the mouth the head is at most this much wider than a jaw: a notch between the
 * spikes of a mane is narrow beside what is behind it. */
constexpr float BEHIND_WIDTH_MAX = 2.8f;
/** The middle of the open mouth looks at most this far up or down, degrees: the notch between a
 * chin and a chest or a neck looks down. */
constexpr float BISECTOR_MAX = 35.0f;
/** Neither jaw points further up or down than this from the level, degrees: the gap between a head
 * and the body part under it (an abdomen, a coiled neck) is a fork too, with one side hanging. */
constexpr float JAW_PITCH_MAX = 55.0f;
/** Half of the mouth's width in lengths of the longer jaw: a flat box with a notch under it (a
 * seat, a table top) is far wider than any muzzle is long. */
constexpr float WIDTH_OF_LENGTH_MAX = 2.0f;
/** The mouth opens between these angles, in degrees. */
constexpr float OPEN_MIN = 7.0f, OPEN_MAX = 68.0f;
/** Nothing of the outline reaches further forward than the mouth by more than this share of its
 * length: a mouth is at the end of a head, a chin over a chest is not. */
constexpr float AHEAD_MAX = 0.35f;
/** The hinge lies behind the corner of the mouth by this, in D. */
constexpr float HINGE_BACK = 0.1f;
/** Where the underside of the lower jaw drops steeper than #NECK_DROP on its way back to the hinge
 * (50 degrees, over #NECK_WINDOW in D), a neck or a chest starts and the jaw goes on above it with
 * the slope #THROAT_SLOPE. Looked for from #THROAT_FROM of the jaw's length back: the chin itself
 * is round. */
constexpr float NECK_DROP = 1.2f, NECK_WINDOW = 0.08f, THROAT_SLOPE = 0.35f, THROAT_FROM = 0.6f;
/** Skin this far below the outline of the lower jaw still belongs to it, in its thickness. */
constexpr float JAW_ROOM = 0.45f;
/** The skin of a jaw is at least this long (share of the shorter jaw) when it meets the other jaw,
 * and the middle of its height is this far from the mouth line (share of half its height). */
constexpr float JAW_PATCH_LENGTH = 0.35f, JAW_PATCH_SIDE = 0.4f;
/** Skin that never reaches the upper lip, and past the lower one by less than this (share of the
 * thickness of the lower jaw), is a tongue. */
constexpr float TONGUE_PAST = 0.3f;
/** A loose piece smaller than this (box diagonal in D) moves as a whole: an eyeball, a nostril. */
constexpr float SMALL_PIECE = 0.8f;
/** A bone called head further from the hinge than this, in D, is not the head of this mouth. */
constexpr float HEAD_REACH = 1.5f;
/** Behind the hinge the jaw weights fade out over this, in D. */
constexpr float FADE_BACK = 0.2f;

float ramp(const float x)
{
  const float t = std::clamp(x, 0.0f, 1.0f);
  return t * t * (3.0f - 2.0f * t);
}

float median(Vector<float> values)
{
  if (values.is_empty()) {
    return 0.0f;
  }
  std::sort(values.begin(), values.end());
  return values[values.size() / 2];
}

/* -------------------------------------------------------------------- */
/** \name The outline on the mirror plane
 * \{ */

/** The outlines in the mirror plane, as (horizontal coordinate, height). */
struct Profile {
  Vector<Vector<float2>> loops;
  /** The mirror plane: points are `origin + along * q.x + Z * q.y`. */
  float3 origin, along, normal;
};

struct Span1 {
  float lo, hi;
  float length() const
  {
    return hi - lo;
  }
  float middle() const
  {
    return 0.5f * (lo + hi);
  }
  float overlap(const Span1 &other) const
  {
    return std::min(hi, other.hi) - std::max(lo, other.lo);
  }
};

/** The solid stretches on the lines `s = s_min + (i + 0.5) * step` across the outlines, seen in
 * the direction `forward`. */
struct Scan {
  float2 forward, up;
  float s_min = 0.0f, step = 1.0f;
  Vector<Vector<Span1>> lines;

  float s(const int i) const
  {
    return s_min + (i + 0.5f) * step;
  }
};

Scan scan_outline(const Profile &profile, const float2 &forward, const float step)
{
  Scan scan;
  scan.forward = forward;
  scan.up = float2(-forward.y, forward.x);
  if (scan.up.y < 0.0f) {
    scan.up = -scan.up;
  }
  scan.step = step;
  float lo = std::numeric_limits<float>::max(), hi = std::numeric_limits<float>::lowest();
  for (const Vector<float2> &loop : profile.loops) {
    for (const float2 &q : loop) {
      const float s = math::dot(q, forward);
      lo = std::min(lo, s);
      hi = std::max(hi, s);
    }
  }
  scan.s_min = lo;
  const int count = std::clamp(int((hi - lo) / step) + 1, 1, 2000);
  scan.lines.resize(count);
  Vector<Vector<float>> crossings(count);
  for (const Vector<float2> &loop : profile.loops) {
    for (Vector<float> &c : crossings) {
      c.clear();
    }
    for (const int i : loop.index_range()) {
      const float2 a = loop[i], b = loop[(i + 1) % loop.size()];
      const float sa = math::dot(a, forward), sb = math::dot(b, forward);
      if (sa == sb) {
        continue;
      }
      const float ta = math::dot(a, scan.up), tb = math::dot(b, scan.up);
      const float from = std::min(sa, sb), to = std::max(sa, sb);
      const int first = std::max(int(std::floor((from - lo) / step - 0.5f)), 0);
      for (int line = first; line < count && scan.s(line) < to; line++) {
        const float s = scan.s(line);
        if (s >= from) {
          crossings[line].append(ta + (tb - ta) * (s - sa) / (sb - sa));
        }
      }
    }
    for (const int line : IndexRange(count)) {
      Vector<float> &c = crossings[line];
      std::sort(c.begin(), c.end());
      for (int i = 0; i + 1 < c.size(); i += 2) {
        scan.lines[line].append({c[i], c[i + 1]});
      }
    }
  }
  /* The outlines of nested or touching shells count as one solid. */
  for (Vector<Span1> &line : scan.lines) {
    std::sort(
        line.begin(), line.end(), [](const Span1 &a, const Span1 &b) { return a.lo < b.lo; });
    Vector<Span1> merged;
    for (const Span1 &span : line) {
      if (!merged.is_empty() && span.lo <= merged.last().hi) {
        merged.last().hi = std::max(merged.last().hi, span.hi);
      }
      else {
        merged.append(span);
      }
    }
    line = std::move(merged);
  }
  return scan;
}

/** The stretch of `line` that goes on from `span`: the one that shares the most with it. */
const Span1 *next_span(const Vector<Span1> &line, const Span1 &span)
{
  const Span1 *best = nullptr;
  for (const Span1 &other : line) {
    if (other.overlap(span) > 0.0f && (!best || other.overlap(span) > best->overlap(span))) {
      best = &other;
    }
  }
  return best;
}

/** A fork of the outline: the last line with one stretch and the two jaws in front of it. */
struct Fork {
  int corner = 0;
  Span1 behind;
  /** Per line from `corner + 1`. */
  Vector<Span1> upper, lower;
  float length_up = 0.0f, length_low = 0.0f;
  float thick_up = 0.0f, thick_low = 0.0f;
  /** Height of the middle of the mouth at the corner. */
  float middle = 0.0f;
  float open_angle = 0.0f;

  float length_min() const
  {
    return std::min(length_up, length_low);
  }
  float depth() const
  {
    return thick_up + thick_low;
  }
};

bool follow_fork(
    const Scan &scan, const int corner, const Span1 &behind, const float size, Fork &r)
{
  const Vector<Span1> &first = scan.lines[corner + 1];
  const Span1 *low = nullptr, *high = nullptr;
  int children = 0;
  for (const Span1 &span : first) {
    if (span.overlap(behind) <= 0.0f || span.length() < 0.02f * size) {
      continue;
    }
    low = low ? low : &span;
    high = &span;
    children++;
  }
  if (children < 2) {
    return false;
  }
  r = Fork();
  r.corner = corner;
  r.behind = behind;
  r.middle = 0.5f * (low->hi + high->lo);
  r.lower.append(*low);
  r.upper.append(*high);
  bool go_low = true, go_up = true;
  for (int line = corner + 2; line < scan.lines.size() && (go_low || go_up); line++) {
    const Span1 *l = go_low ? next_span(scan.lines[line], r.lower.last()) : nullptr;
    const Span1 *u = go_up ? next_span(scan.lines[line], r.upper.last()) : nullptr;
    if (l && u && l == u) {
      /* Closed again in front: a hole, not a mouth. */
      return false;
    }
    go_low = l != nullptr;
    go_up = u != nullptr;
    if (l) {
      r.lower.append(*l);
    }
    if (u) {
      r.upper.append(*u);
    }
  }
  r.length_low = r.lower.size() * scan.step;
  r.length_up = r.upper.size() * scan.step;
  const float length = r.length_min();
  if (length < LENGTH_OF_SIZE_MIN * size ||
      std::max(r.length_low, r.length_up) > LENGTH_RATIO_MAX * length)
  {
    return false;
  }
  const int count = std::min<int>(int(length / scan.step),
                                  std::min(r.lower.size(), r.upper.size()));
  if (count < 4) {
    return false;
  }
  Vector<float> low_thick, up_thick;
  for (const int i : IndexRange(count)) {
    low_thick.append(r.lower[i].length());
    up_thick.append(r.upper[i].length());
  }
  r.thick_low = median(low_thick);
  r.thick_up = median(up_thick);
  const float depth = r.depth();
  if (std::min(r.thick_low, r.thick_up) < THICK_MIN * depth ||
      std::max(r.thick_low, r.thick_up) > THICK_RATIO_MAX * std::min(r.thick_low, r.thick_up) ||
      length < LENGTH_MIN * depth || std::max(r.length_low, r.length_up) > LENGTH_MAX * depth)
  {
    return false;
  }
  const int at = std::min<int>(int(0.8f * length / scan.step), count - 1);
  const int half = std::min<int>(int(0.45f * length / scan.step), count - 1);
  const float gap = r.upper[at].lo - r.lower[at].hi;
  if (gap <= 0.0f || r.upper[half].lo - r.lower[half].hi <= 0.0f) {
    return false;
  }
  r.open_angle = math::atan(gap / ((at + 1) * scan.step));
  if (r.open_angle < float(M_PI) * OPEN_MIN / 180.0f ||
      r.open_angle > float(M_PI) * OPEN_MAX / 180.0f)
  {
    return false;
  }
  /* Nothing further forward than the mouth. */
  const int front = corner + int(std::max(r.lower.size(), r.upper.size()));
  return (scan.lines.size() - 1 - front) * scan.step <= AHEAD_MAX * length;
}

/** The two jaws as the cross sections see them. */
struct Widths {
  float half = 0.0f;
};

/** The extent of an outline of a cross section across the mirror plane. */
float2 sideways_extent(const Section &section, const SectionLoop &loop, const float3 &normal)
{
  float2 extent(0.0f);
  for (const float2 &corner : loop.corners) {
    const float x = math::dot(section.axis_u * corner.x + section.axis_v * corner.y, normal);
    extent = float2(std::min(extent.x, x), std::max(extent.y, x));
  }
  return extent;
}

/** Two separate outlines that are both wide, at two places of the mouth. */
bool sections_confirm(const AnalysisInput &input,
                      const Profile &profile,
                      const Scan &scan,
                      const Fork &fork,
                      Widths &r_widths)
{
  const float3 forward = profile.along * scan.forward.x + float3(0.0f, 0.0f, scan.forward.y);
  const float3 up = profile.along * scan.up.x + float3(0.0f, 0.0f, scan.up.y);
  const float depth = fork.depth();
  r_widths.half = 0.0f;
  for (const float share : {0.35f, 0.65f}) {
    const int i = std::clamp(int(share * fork.length_min() / scan.step),
                             0,
                             int(std::min(fork.lower.size(), fork.upper.size())) - 1);
    const float3 origin = profile.origin + forward * scan.s(fork.corner + 1 + i);
    const Section section = section_mesh(input.mesh.positions, input.mesh.tris, origin, forward);
    int found[2] = {-1, -1};
    for (const int jaw : IndexRange(2)) {
      const Span1 &span = jaw == 0 ? fork.lower[i] : fork.upper[i];
      /* A little beside the plane, where no outline runs along the ray of the test. */
      const float3 p = origin + up * span.middle() + profile.normal * (0.003f * depth);
      float largest = 0.0f;
      for (const int k : section.loops.index_range()) {
        if (section.loops[k].area > largest && section.contains(section.loops[k], p)) {
          found[jaw] = k;
          largest = section.loops[k].area;
        }
      }
    }
    if (found[0] < 0 || found[1] < 0 || found[0] == found[1]) {
      return false;
    }
    float width[2];
    for (const int jaw : IndexRange(2)) {
      const float2 x = sideways_extent(section, section.loops[found[jaw]], profile.normal);
      width[jaw] = x.y - x.x;
      if (width[jaw] < WIDTH_MIN * depth || std::abs(x.x + x.y) > 0.5f * width[jaw]) {
        return false;
      }
      r_widths.half = std::max(r_widths.half, 0.5f * width[jaw]);
    }
    if (share < 0.5f &&
        std::max(width[0], width[1]) > WIDTH_RATIO_MAX * std::min(width[0], width[1]))
    {
      return false;
    }
  }
  /* Just behind the corner, where the two jaws are one. */
  const float3 origin = profile.origin + forward * (scan.s(fork.corner) - 0.15f * depth);
  const Section section = section_mesh(input.mesh.positions, input.mesh.tris, origin, forward);
  const float3 p = origin + up * fork.middle + profile.normal * (0.003f * depth);
  for (const SectionLoop &loop : section.loops) {
    if (section.contains(loop, p)) {
      const float2 x = sideways_extent(section, loop, profile.normal);
      if (x.y - x.x > BEHIND_WIDTH_MAX * 2.0f * r_widths.half) {
        return false;
      }
    }
  }
  return true;
}

struct Found {
  Scan scan;
  Fork fork;
  Widths widths;
  float pitch = 0.0f, bisector = 0.0f;
};

std::optional<Found> find_mouth(const AnalysisInput &input,
                                const Profile &profile,
                                const float size)
{
  const float step = size / LINES_PER_DIAGONAL;
  Vector<Found> all;
  for (const float side : {1.0f, -1.0f}) {
    for (int degrees = -PITCH_MAX; degrees <= PITCH_MAX; degrees += PITCH_STEP) {
      const float pitch = degrees * float(M_PI) / 180.0f;
      const float2 forward(side * math::cos(pitch), math::sin(pitch));
      const Scan scan = scan_outline(profile, forward, step);
      Vector<Fork> forks;
      Fork fork;
      for (const int i : IndexRange(std::max<int>(scan.lines.size() - 1, 0))) {
        for (const Span1 &behind : scan.lines[i]) {
          if (follow_fork(scan, i, behind, size, fork)) {
            forks.append(fork);
          }
        }
      }
      std::stable_sort(forks.begin(), forks.end(), [](const Fork &a, const Fork &b) {
        return a.length_min() > b.length_min();
      });
      for (const Fork &candidate : forks) {
        Widths widths;
        if (!sections_confirm(input, profile, scan, candidate, widths)) {
          continue;
        }
        const int at = std::min<int>(int(0.7f * candidate.length_min() / step),
                                     std::min(candidate.lower.size(), candidate.upper.size()) - 1);
        const float rise = 0.5f * (candidate.lower[at].hi + candidate.upper[at].lo) -
                           candidate.middle;
        /* `up` points up, so a positive rise turns the mouth upward. */
        const float bisector = pitch + math::atan(rise / ((at + 1) * step));
        if (std::abs(bisector) > float(M_PI) * BISECTOR_MAX / 180.0f) {
          continue;
        }
        if (widths.half >
            WIDTH_OF_LENGTH_MAX * std::max(candidate.length_low, candidate.length_up))
        {
          continue;
        }
        /* The elevation of each jaw: from the corner to its middle line near the tip. */
        const int near_tip = int(0.9f * std::min(candidate.lower.size(), candidate.upper.size()));
        bool hanging = false;
        for (const int jaw : IndexRange(2)) {
          const Span1 &span = jaw == 0 ? candidate.lower[near_tip] : candidate.upper[near_tip];
          const float thick = jaw == 0 ? candidate.thick_low : candidate.thick_up;
          const float half = 0.5f * std::min(span.length(), thick);
          const float height = jaw == 0 ? span.hi - half : span.lo + half;
          const float elevation = pitch + math::atan((height - candidate.middle) /
                                                     ((near_tip + 1) * step));
          hanging |= std::abs(elevation) > float(M_PI) * JAW_PITCH_MAX / 180.0f;
        }
        if (hanging) {
          continue;
        }
        all.append({scan, candidate, widths, pitch, bisector});
        break;
      }
    }
  }
  float longest = 0.0f;
  for (const Found &f : all) {
    longest = std::max(longest, f.fork.length_min());
  }
  /* Of the directions that see about the whole mouth, the one that looks straight into it. */
  const Found *best = nullptr;
  for (const Found &f : all) {
    if (f.fork.length_min() >= 0.85f * longest &&
        (!best || std::abs(f.pitch - f.bisector) < std::abs(best->pitch - best->bisector)))
    {
      best = &f;
    }
  }
  return best ? std::optional<Found>(*best) : std::nullopt;
}

/** Under a head on a neck the lines across the lower jaw run on into the neck: the underside of
 * the jaw goes straight on instead, and its thickness is measured again. In front of that the chin
 * hangs over the neck: `gaps` is the air under the jaw at every station, down to the next part. */
void leave_out_neck(PuppetMouth &mouth, const Span<float> gaps, const float step)
{
  const int last = mouth.stations.size() - 1;
  const int window = std::max(int(NECK_WINDOW * mouth.depth / step), 1);
  Vector<float> under;
  for (const MouthStation &st : mouth.stations) {
    under.append(st.lo);
  }
  /* The station where the neck starts, seen from the chin. */
  int neck = -1;
  for (int i = last - window; i >= 0 && neck < 0; i--) {
    const MouthStation &front = mouth.stations[i + window];
    const float back = front.s - mouth.stations[i].s;
    if (front.s < THROAT_FROM * mouth.length_low &&
        under[i + window] - under[i] > NECK_DROP * back)
    {
      neck = i + window;
    }
  }
  if (neck < 0) {
    return;
  }
  for (int i = neck; i >= 0; i--) {
    MouthStation &st = mouth.stations[i];
    const float line = under[neck] - THROAT_SLOPE * (mouth.stations[neck].s - st.s);
    if (st.lo < line) {
      st.lo = line;
      st.free_below = 0.0f;
    }
  }
  Vector<float> thick;
  for (const MouthStation &st : mouth.stations) {
    if (st.s > mouth.corner && st.s <= mouth.length_low) {
      thick.append(st.lip_low - st.lo);
    }
  }
  if (!thick.is_empty()) {
    mouth.thick_low = std::clamp(median(thick), 0.3f * mouth.thick_low, mouth.thick_low);
  }
  /* The room under a jaw (#JAW_ROOM) ends where the neck begins. */
  for (int i = std::max(neck - window, 0); i <= last; i++) {
    MouthStation &st = mouth.stations[i];
    if (gaps[i] < std::numeric_limits<float>::max()) {
      st.free_below = std::min(st.free_below, gaps[i] / (JAW_ROOM * mouth.thick_low));
    }
    else if (i > neck) {
      break;
    }
  }
}

PuppetMouth make_mouth(const Profile &profile, const Found &found)
{
  const Scan &scan = found.scan;
  const Fork &fork = found.fork;
  PuppetMouth mouth;
  mouth.forward = profile.along * scan.forward.x + float3(0.0f, 0.0f, scan.forward.y);
  mouth.up = profile.along * scan.up.x + float3(0.0f, 0.0f, scan.up.y);
  mouth.side = profile.normal;
  mouth.depth = fork.depth();
  const float s_corner = scan.s(fork.corner);
  const float s_hinge = s_corner - HINGE_BACK * mouth.depth;
  mouth.hinge = profile.origin + mouth.forward * s_hinge + mouth.up * fork.middle;
  mouth.corner = s_corner - s_hinge;
  mouth.half_width = found.widths.half;
  /* A line across a chin can run on into the chest: one jaw is not much thicker than the other. */
  mouth.thick_up = std::min(fork.thick_up, 1.5f * fork.thick_low);
  mouth.thick_low = std::min(fork.thick_low, 1.5f * fork.thick_up);
  mouth.length_up = s_corner + fork.length_up - s_hinge;
  mouth.length_low = s_corner + fork.length_low - s_hinge;

  auto station = [&](const float s, const Span1 &low, const Span1 &high, const bool open) {
    MouthStation st;
    st.s = s - s_hinge;
    st.lo = low.lo - fork.middle;
    st.hi = high.hi - fork.middle;
    st.lip_low = open ? low.hi - fork.middle : 0.0f;
    st.lip_up = open ? high.lo - fork.middle : 0.0f;
    st.middle = 0.5f * (st.lip_low + st.lip_up);
    return st;
  };
  /* The air between a stretch and the next one below it. */
  Vector<float> gaps;
  auto gap_below = [&](const int line, const Span1 &span) {
    float gap = std::numeric_limits<float>::max();
    for (const Span1 &other : scan.lines[line]) {
      if (other.hi <= span.lo) {
        gap = std::min(gap, span.lo - other.hi);
      }
    }
    return gap;
  };
  /* Behind the corner: the one stretch, some way back. */
  Vector<MouthStation> behind;
  Span1 span = fork.behind;
  const int back = int((HINGE_BACK + FADE_BACK + 0.1f) * mouth.depth / scan.step) + 1;
  for (int i = fork.corner; i >= 0 && i > fork.corner - back; i--) {
    const Span1 *next = next_span(scan.lines[i], span);
    if (!next) {
      break;
    }
    span = *next;
    behind.append(station(scan.s(i), span, span, false));
  }
  for (int i = behind.size() - 1; i >= 0; i--) {
    mouth.stations.append(behind[i]);
    gaps.append(std::numeric_limits<float>::max());
  }
  const int count = std::max(fork.lower.size(), fork.upper.size());
  for (const int i : IndexRange(count)) {
    mouth.stations.append(station(scan.s(fork.corner + 1 + i),
                                  fork.lower[std::min<int>(i, fork.lower.size() - 1)],
                                  fork.upper[std::min<int>(i, fork.upper.size() - 1)],
                                  true));
    gaps.append(i < fork.lower.size() ? gap_below(fork.corner + 1 + i, fork.lower[i]) :
                                        std::numeric_limits<float>::max());
  }
  leave_out_neck(mouth, gaps, scan.step);
  return mouth;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name The regions of the two jaws
 * \{ */

/** The station at `s` (from the hinge), the first or last one beyond the ends. */
MouthStation station_at(const PuppetMouth &mouth, const float s)
{
  const Vector<MouthStation> &st = mouth.stations;
  const MouthStation *next = std::lower_bound(
      st.begin(), st.end(), s, [](const MouthStation &a, const float value) {
        return a.s < value;
      });
  if (next == st.begin()) {
    return st.first();
  }
  if (next == st.end()) {
    return st.last();
  }
  const MouthStation &a = *(next - 1), &b = *next;
  const float t = (s - a.s) / std::max(b.s - a.s, 1e-9f);
  return {s,
          math::interpolate(a.lo, b.lo, t),
          math::interpolate(a.lip_low, b.lip_low, t),
          math::interpolate(a.middle, b.middle, t),
          math::interpolate(a.lip_up, b.lip_up, t),
          math::interpolate(a.hi, b.hi, t),
          math::interpolate(a.free_below, b.free_below, t)};
}

/** The point in the frame of the hinge: forward, up, sideways. */
float3 in_mouth(const PuppetMouth &mouth, const float3 &p)
{
  const float3 rel = p - mouth.hinge;
  return float3(
      math::dot(rel, mouth.forward), math::dot(rel, mouth.up), math::dot(rel, mouth.side));
}

/** How much a point belongs to the mouth at all, apart from its height: in front of the hinge and
 * not beside the jaws. Behind the hinge the share fades out over #FADE_BACK. */
float mouth_share(const PuppetMouth &mouth, const float3 &p)
{
  const float depth = mouth.depth;
  const float length = std::max(mouth.length_low, mouth.length_up);
  if (p.x < -FADE_BACK * depth || p.x > length + 0.15f * depth) {
    return 0.0f;
  }
  const float side = 1.0f -
                     ramp((std::abs(p.z) - 1.15f * mouth.half_width) / (0.35f * mouth.half_width));
  return side * ramp((p.x + FADE_BACK * depth) / (FADE_BACK * depth));
}

/** 1 in the height of the lower jaw (x) and of the upper jaw (y), 0 under and above them. */
float2 height_shares(const PuppetMouth &mouth, const MouthStation &st, const float height)
{
  /* From the lips on: the wider the mouth is open, the farther the jaws are from its line. */
  const float low_floor = std::max(st.lo - (JAW_ROOM * st.free_below - 0.2f) * mouth.thick_low,
                                   st.lip_low - 1.6f * mouth.thick_low);
  const float up_ceiling = std::min(st.hi + 0.25f * mouth.thick_up,
                                    st.lip_up + 1.5f * mouth.thick_up);
  return float2(ramp((height - low_floor + 0.2f * mouth.thick_low) / (0.2f * mouth.thick_low)),
                ramp((up_ceiling + 0.3f * mouth.thick_up - height) / (0.3f * mouth.thick_up)));
}

/**
 * How much the point belongs to the lower (x) and the upper jaw (y), 0 to 1. In front of the
 * hinge the mouth line cuts hard between the two. `jaw`: the skin the point is on is known to be
 * the lower (0) or the upper (1) jaw, whatever side of the line it is on; -1: the line decides.
 */
float2 jaw_shares(const PuppetMouth &mouth, const float3 &point, const int jaw = -1)
{
  const float3 p = in_mouth(mouth, point);
  const float share = mouth_share(mouth, p);
  if (share <= 0.0f) {
    return float2(0.0f);
  }
  const MouthStation st = station_at(mouth, p.x);
  const float2 inside = height_shares(mouth, st, p.y);
  if (jaw >= 0) {
    return jaw == 0 ? float2(share * inside.x, 0.0f) : float2(0.0f, share * inside.y);
  }
  /* Between the hinge and the corner the two jaws are one skin: a narrow band there. */
  const float band = 0.06f * mouth.depth * (1.0f - ramp(p.x / std::max(mouth.corner, 1e-6f)));
  const float low_side = band > 1e-6f ? 1.0f - ramp((p.y - st.middle + band) / (2.0f * band)) :
                                        float(p.y < st.middle);
  return float2(share * low_side * inside.x, share * (1.0f - low_side) * inside.y);
}

/** A bone end inside one of the jaws, in front of the hinge: 0 lower, 1 upper, -1 neither. */
int jaw_of_point(const PuppetMouth &mouth, const float3 &point)
{
  const float3 p = in_mouth(mouth, point);
  if (p.x <= 0.02f * mouth.depth || std::abs(p.z) > 1.3f * mouth.half_width) {
    return -1;
  }
  const MouthStation st = station_at(mouth, p.x);
  const float room = 0.3f;
  if (p.y < st.middle) {
    return p.y >= std::max(st.lo - room * mouth.thick_low, st.lip_low - 1.7f * mouth.thick_low) &&
                   p.x <= mouth.length_low + room * mouth.depth ?
               0 :
               -1;
  }
  return p.y <= std::min(st.hi + room * mouth.thick_up, st.lip_up + 1.6f * mouth.thick_up) &&
                 p.x <= mouth.length_up + room * mouth.depth ?
             1 :
             -1;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Loose pieces (teeth, tongue, gums)
 * \{ */

/** Vertices of connected edges in groups. The name of a group is its smallest vertex. */
class VertexGroups {
  Array<int> parent_;

 public:
  VertexGroups(const int verts_num) : parent_(verts_num)
  {
    for (const int i : parent_.index_range()) {
      parent_[i] = i;
    }
  }
  int find(int i)
  {
    while (parent_[i] != i) {
      parent_[i] = parent_[parent_[i]];
      i = parent_[i];
    }
    return i;
  }
  int join(const int a, const int b)
  {
    const int low = std::min(a, b);
    parent_[std::max(a, b)] = low;
    return low;
  }
};

/** The first vertex at the same place, for every vertex. An imported mesh is often split along its
 * hard edges and UV seams, down to single faces: that is one skin all the same. */
Array<int> first_at_place(const Span<float3> points)
{
  Array<int> first(points.size());
  Map<float3, int> places;
  places.reserve(points.size());
  for (const int i : points.index_range()) {
    first[i] = places.lookup_or_add(points[i], i);
  }
  return first;
}

/** The first vertex of the connected piece of every vertex. */
Array<int> pieces_of(const Span<int> place, const Span<int2> edges)
{
  VertexGroups groups(place.size());
  for (const int2 &e : edges) {
    const int a = groups.find(place[e.x]), b = groups.find(place[e.y]);
    if (a != b) {
      groups.join(a, b);
    }
  }
  Array<int> piece(place.size());
  for (const int i : place.index_range()) {
    piece[i] = groups.find(place[i]);
  }
  return piece;
}

/**
 * The jaw every vertex in front of the hinge grows on (0 lower, 1 upper), or -1: the mouth line
 * has to decide. A fang, a lip or a palate hangs over the mouth line, it still belongs to the jaw
 * its skin leads back to. So the skin is followed from the tips of the mouth back to the hinge:
 * the two jaws are two patches of skin that grow and meet somewhere at the corner of the mouth.
 * What was in either patch before they met is that jaw. Teeth that are welded to both jaws join
 * them before a patch is as long as a jaw, then nothing is known and the line cuts as before.
 */
Array<int> jaws_by_skin(const PuppetMouth &mouth,
                        const Span<float3> points,
                        const Span<int> place,
                        const Span<int2> edges,
                        const Span<int> whole)
{
  Array<int> result(points.size(), -1);
  /* Position in the mouth, `along` is negative outside of it. `past`: how far below the lower (x)
   * and above the upper lip (y), in thicknesses of that jaw. */
  Array<float> along(points.size(), -1.0f), height(points.size(), 0.0f);
  Array<float2> past(points.size(), float2(0.0f));
  Vector<int> verts;
  for (const int i : points.index_range()) {
    if (whole[i] >= 0) {
      continue;
    }
    const float3 p = in_mouth(mouth, points[i]);
    if (p.x <= 0.0f || mouth_share(mouth, p) < 0.5f) {
      continue;
    }
    const MouthStation st = station_at(mouth, p.x);
    const float2 inside = height_shares(mouth, st, p.y);
    if (std::min(inside.x, inside.y) < 0.5f) {
      continue;
    }
    along[i] = p.x;
    height[i] = p.y - st.middle;
    past[i] = float2((st.lip_low - p.y) / mouth.thick_low, (p.y - st.lip_up) / mouth.thick_up);
    verts.append(i);
  }
  struct Join {
    float s;
    int a, b;
  };
  Vector<Join> joins;
  for (const int2 &e : edges) {
    if (along[e.x] > 0.0f && along[e.y] > 0.0f) {
      joins.append({std::min(along[e.x], along[e.y]), place[e.x], place[e.y]});
    }
  }
  std::stable_sort(
      joins.begin(), joins.end(), [](const Join &a, const Join &b) { return a.s > b.s; });

  struct Patch {
    float tip = 0.0f, lo = std::numeric_limits<float>::max(),
          hi = std::numeric_limits<float>::lowest();
    float2 past = float2(std::numeric_limits<float>::lowest());
    /** Both jaws, met already. */
    bool both = false;
  };
  Array<Patch> patches(points.size());
  for (const int i : verts) {
    Patch &patch = patches[place[i]];
    patch.tip = std::max(patch.tip, along[i]);
    patch.lo = std::min(patch.lo, height[i]);
    patch.hi = std::max(patch.hi, height[i]);
    patch.past = math::max(patch.past, past[i]);
  }
  /* A jaw is long, and lies on one side of the mouth line with most of its height. */
  const float long_enough = JAW_PATCH_LENGTH * std::min(mouth.length_low, mouth.length_up);
  constexpr int TONGUE = 2;
  auto jaw_of_patch = [&](const Patch &patch, const float s) {
    if (patch.both || patch.tip - s < long_enough) {
      return -1;
    }
    if (patch.past.x < TONGUE_PAST && patch.past.y < 0.0f) {
      return TONGUE;
    }
    const float middle = 0.5f * (patch.lo + patch.hi), half = 0.5f * (patch.hi - patch.lo);
    return std::abs(middle) < JAW_PATCH_SIDE * half ? -1 : (middle < 0.0f ? 0 : 1);
  };
  VertexGroups groups(points.size());
  /* The jaw of a patch by its name at the moment it was known, and the vertices of the patch. */
  Array<Vector<int, 0>> members(points.size());
  for (const int i : verts) {
    members[place[i]].append(i);
  }
  auto settle = [&](const int patch, const int jaw) {
    for (const int i : members[patch]) {
      result[i] = jaw;
    }
  };
  for (const Join &join : joins) {
    const int a = groups.find(join.a), b = groups.find(join.b);
    if (a == b) {
      continue;
    }
    const int jaw_a = jaw_of_patch(patches[a], join.s), jaw_b = jaw_of_patch(patches[b], join.s);
    Patch patch;
    if ((jaw_a == TONGUE) != (jaw_b == TONGUE)) {
      /* A tongue that grows out of the throat or the lower jaw: it goes with the lower jaw, and
       * the skin it meets stays what it was. */
      const int tongue = jaw_a == TONGUE ? a : b;
      settle(tongue, 0);
      members[tongue].clear_and_shrink();
      patch = patches[tongue == a ? b : a];
    }
    else {
      const bool meet = jaw_a >= 0 && jaw_b >= 0 && jaw_a != jaw_b;
      if (meet) {
        settle(a, jaw_a);
        settle(b, jaw_b);
      }
      patch.tip = std::max(patches[a].tip, patches[b].tip);
      patch.lo = std::min(patches[a].lo, patches[b].lo);
      patch.hi = std::max(patches[a].hi, patches[b].hi);
      patch.past = math::max(patches[a].past, patches[b].past);
      patch.both = meet || patches[a].both || patches[b].both;
    }
    const int name = groups.join(a, b), other = name == a ? b : a;
    patches[name] = patch;
    /* The shorter list goes to the longer one. */
    if (members[name].size() < members[other].size()) {
      std::swap(members[name], members[other]);
    }
    members[name].extend(members[other]);
    members[other].clear_and_shrink();
  }
  /* Two jaws that are separate shells never meet. */
  for (const int i : verts) {
    if (place[i] == i && groups.find(i) == i) {
      const int jaw = jaw_of_patch(patches[i], 0.0f);
      if (jaw >= 0) {
        settle(i, jaw == TONGUE ? 0 : jaw);
      }
    }
  }
  return result;
}

/** How close the nearest fifth of the points of a piece comes to the lower (x) and the upper lip
 * (y), as a mean distance. */
float2 lip_distances(const PuppetMouth &mouth, const Span<float3> points, const Span<int> verts)
{
  Vector<float> low, up;
  for (const int v : verts) {
    const float3 p = in_mouth(mouth, points[v]);
    const MouthStation st = station_at(mouth, p.x);
    low.append(std::abs(p.y - st.lip_low));
    up.append(std::abs(p.y - st.lip_up));
  }
  auto near_mean = [](Vector<float> &values) {
    std::sort(values.begin(), values.end());
    const int count = values.size() / 5 + 1;
    float sum = 0.0f;
    for (const int i : IndexRange(std::min<int>(count, values.size()))) {
      sum += values[i];
    }
    return sum / std::min<int>(count, values.size());
  };
  return float2(near_mean(low), near_mean(up));
}

/**
 * Whether a whole piece lies in the mouth: 4 of 5 of its points inside the two jaws, and some of
 * it close to a lip. An eye sits higher up, in the skull.
 */
bool piece_in_mouth(const PuppetMouth &mouth, const Span<float3> points, const Span<int> verts)
{
  int inside = 0;
  for (const int v : verts) {
    const float3 p = in_mouth(mouth, points[v]);
    const MouthStation st = station_at(mouth, p.x);
    inside += p.x > -0.05f * mouth.depth &&
              p.x < std::max(mouth.length_low, mouth.length_up) + 0.1f * mouth.depth &&
              std::abs(p.z) < 1.15f * mouth.half_width &&
              p.y >
                  std::max(st.lo - 0.25f * mouth.thick_low, st.lip_low - 1.2f * mouth.thick_low) &&
              p.y < std::min(st.hi + 0.25f * mouth.thick_up, st.lip_up + 1.2f * mouth.thick_up);
  }
  if (inside * 5 < verts.size() * 4) {
    return false;
  }
  const float2 near = lip_distances(mouth, points, verts);
  return near.x < 0.25f * mouth.thick_low || near.y < 0.25f * mouth.thick_up;
}

/** The jaw a piece in the mouth grows on: the one whose lip it comes closest to (0 lower, 1
 * upper). The nearest fifth of its points decides, a long tooth reaches both. */
int jaw_of_piece(const PuppetMouth &mouth, const Span<float3> points, const Span<int> verts)
{
  /* A piece wholly beyond one lip belongs to that side. Near the corner the two lips are almost
   * one line, and the bias below would hand the lower jaw everything above it. */
  int above = 0, below = 0;
  for (const int v : verts) {
    const float3 p = in_mouth(mouth, points[v]);
    const MouthStation st = station_at(mouth, p.x);
    above += p.y > st.lip_up;
    below += p.y < st.lip_low;
  }
  if (above * 5 >= verts.size() * 4) {
    return 1;
  }
  if (below * 5 >= verts.size() * 4) {
    return 0;
  }
  /* A long tooth reaches both lips: it grows on the jaw its thick end is in. */
  float lo = std::numeric_limits<float>::max(), hi = std::numeric_limits<float>::lowest();
  float past_low = -lo, past_up = -lo;
  for (const int v : verts) {
    const float3 p = in_mouth(mouth, points[v]);
    const MouthStation st = station_at(mouth, p.x);
    lo = std::min(lo, p.y);
    hi = std::max(hi, p.y);
    past_low = std::max(past_low, st.lip_low - p.y);
    past_up = std::max(past_up, p.y - st.lip_up);
  }
  if (past_low > 0.0f && past_up > 0.0f) {
    float3 low_min(std::numeric_limits<float>::max()), up_min = low_min;
    float3 low_max(std::numeric_limits<float>::lowest()), up_max = low_max;
    for (const int v : verts) {
      const float height = in_mouth(mouth, points[v]).y;
      if (height < math::interpolate(lo, hi, 0.3f)) {
        low_min = math::min(low_min, points[v]);
        low_max = math::max(low_max, points[v]);
      }
      if (height > math::interpolate(lo, hi, 0.7f)) {
        up_min = math::min(up_min, points[v]);
        up_max = math::max(up_max, points[v]);
      }
    }
    const float low_size = math::distance(low_min, low_max);
    const float up_size = math::distance(up_min, up_max);
    if (std::max(low_size, up_size) > 1.5f * std::min(low_size, up_size)) {
      return low_size > up_size ? 0 : 1;
    }
  }
  const float2 near = lip_distances(mouth, points, verts);
  /* A tongue lies loose between the two: in doubt a piece goes with the lower jaw. */
  return near.x <= 1.3f * near.y ? 0 : 1;
}

/** The jaw a small loose piece on the outside of the head sits on (an eyeball, a nostril), so that
 * it keeps its shape and its place: 0 lower, 1 upper, 2 the skull, -1 it is not small. */
int jaw_under_piece(const PuppetMouth &mouth, const Span<float3> points, const Span<int> verts)
{
  float3 lo(std::numeric_limits<float>::max()), hi(std::numeric_limits<float>::lowest());
  float2 sum(0.0f);
  for (const int v : verts) {
    lo = math::min(lo, points[v]);
    hi = math::max(hi, points[v]);
    sum += jaw_shares(mouth, points[v]);
  }
  if (math::distance(lo, hi) > SMALL_PIECE * mouth.depth) {
    return -1;
  }
  sum /= float(verts.size());
  return sum.x + sum.y < 0.5f ? 2 : (sum.x > sum.y ? 0 : 1);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name The bones
 * \{ */

bool is_kept_name(const StringRef name)
{
  for (const char *part : {"head", "neck", "spine", "arm", "leg", "ear", "hand", "shoulder"}) {
    if (name.find(part) != StringRef::not_found) {
      return true;
    }
  }
  return false;
}

/** Replace the bones inside the two jaws by `jaw` and `jaw.upper`. False: Max Bones. */
bool set_mouth_bones(RigResult &rig, PuppetMouth &mouth, const int max_bones)
{
  const int n = rig.bones.size();
  auto reach = [&](const int i) {
    const BoneSpec &b = rig.bones[i];
    return std::sqrt(dist_squared_to_line_segment_v3(mouth.hinge, b.head, b.tail));
  };
  /* The bone that carries the skull: the nearest `head`. The name alone proves nothing: the chain
   * rules call the tail of some fishes a head, and a rig of several figures has several. */
  int carrier = -1;
  for (const int i : IndexRange(n)) {
    const StringRef name = rig.bones[i].name;
    if (!rig.bones[i].no_deform && (name == "head" || name.endswith(".head")) &&
        reach(i) < HEAD_REACH * mouth.depth && (carrier < 0 || reach(i) < reach(carrier)))
    {
      carrier = i;
    }
  }
  /* -1 = stays, 0 = goes, its children hang on the lower jaw, 1 = on the upper jaw. */
  Vector<int> gone(n, -1);
  for (const int i : IndexRange(n)) {
    BoneSpec &b = rig.bones[i];
    if (b.no_deform) {
      continue;
    }
    const StringRef name = b.name;
    const bool replaced = name.endswith("snout");
    const int head_jaw = jaw_of_point(mouth, b.head), tail_jaw = jaw_of_point(mouth, b.tail);
    const int middle_jaw = jaw_of_point(mouth, math::midpoint(b.head, b.tail));
    if (replaced) {
      const int jaw = middle_jaw >= 0 ? middle_jaw : tail_jaw;
      if (jaw >= 0) {
        gone[i] = jaw;
      }
    }
    else if (!is_kept_name(name) && middle_jaw >= 0 && tail_jaw >= 0 &&
             (head_jaw >= 0 || in_mouth(mouth, b.head).x > -0.25f * mouth.depth))
    {
      gone[i] = middle_jaw;
    }
  }

  if (carrier < 0) {
    /* Else the middle bone nearest to the hinge. */
    for (const int i : IndexRange(n)) {
      const StringRef name = rig.bones[i].name;
      if (rig.bones[i].no_deform || gone[i] >= 0 || name.endswith(".L") || name.endswith(".R") ||
          name.endswith("jaw"))
      {
        continue;
      }
      if (carrier < 0 || reach(i) < reach(carrier)) {
        carrier = i;
      }
    }
  }
  /* A rig of jaws alone would have no bone to hold the skull. */
  const bool new_head = carrier < 0;

  std::string prefix;
  if (carrier >= 0) {
    /* The letters of a rig of several pieces ("A."). */
    const std::string &name = rig.bones[carrier].name;
    size_t at = 0;
    while (at < name.size() && name[at] >= 'A' && name[at] <= 'Z') {
      at++;
    }
    prefix = at > 0 && at < name.size() && name[at] == '.' ? name.substr(0, at + 1) : "";
  }
  mouth.jaw = prefix + "jaw";
  mouth.upper = prefix + "jaw.upper";
  int removed = 0;
  bool named_head = false;
  for (const int i : IndexRange(n)) {
    /* The jaw of the older head paths: ours takes its place. Another figure keeps its own. */
    if (rig.bones[i].name == mouth.jaw) {
      gone[i] = 0;
    }
    removed += gone[i] >= 0;
    named_head |= rig.bones[i].name == prefix + "head";
  }
  if (n - removed + 2 + int(new_head) > max_bones) {
    return false;
  }
  if (carrier >= 0 && !named_head) {
    const std::string &name = rig.bones[carrier].name;
    /* A chain name on the bone of the skull would mislead: it is the head. */
    const StringRef base = StringRef(name).drop_prefix(prefix.size());
    if (base.startswith("limb") || base.startswith("tail") || base.startswith("snout")) {
      rig.bones[carrier].name = prefix + "head";
    }
  }

  auto jaw_bone = [&](const std::string &name, const int jaw, const int joint) {
    const float length = jaw == 0 ? mouth.length_low : mouth.length_up;
    const float thick = jaw == 0 ? mouth.thick_low : mouth.thick_up;
    const float s = 0.9f * length;
    const MouthStation st = station_at(mouth, s);
    const float height = jaw == 0 ? 0.5f * (std::max(st.lo, st.lip_low - thick) + st.lip_low) :
                                    0.5f * (st.lip_up + std::min(st.hi, st.lip_up + thick));
    BoneSpec b;
    b.name = name;
    b.head = mouth.hinge;
    b.tail = mouth.hinge + mouth.forward * s + mouth.up * height;
    b.radius_head = b.radius_tail = b.weight_radius_head = 0.5f * thick;
    b.group = BoneGroup::Center;
    b.joint_head = joint;
    b.joint_tail = joint + 1;
    return b;
  };

  /* Parents before children again, in the old order. `n` and on: the new bones. */
  Vector<BoneSpec> extra;
  if (new_head) {
    BoneSpec b;
    b.name = "head";
    b.head = mouth.hinge - mouth.forward * (0.8f * mouth.depth);
    b.tail = mouth.hinge;
    b.radius_head = b.radius_tail = b.weight_radius_head = 0.5f * mouth.depth;
    b.group = BoneGroup::Center;
    b.parent = n > 0 && rig.bones[0].no_deform ? 0 : -1;
    b.joint_head = 3000000;
    b.joint_tail = 3000001;
    extra.append(b);
  }
  const int skull = new_head ? n : carrier;
  const int jaw_at = n + extra.size();
  extra.append(jaw_bone(mouth.jaw, 0, 3000002));
  extra.append(jaw_bone(mouth.upper, 1, 3000004));
  extra[extra.size() - 2].parent = extra.last().parent = skull;
  mouth.carrier = new_head ? "head" : rig.bones[carrier].name;

  Vector<BoneSpec> all = rig.bones;
  all.extend(extra);
  /* The skull's own bones: they never come to hang on a jaw, that would close a circle. */
  Vector<bool> holds_skull(all.size(), false);
  for (int i = skull; i >= 0; i = all[i].parent) {
    holds_skull[i] = true;
  }
  Vector<int> parent(all.size());
  for (const int i : all.index_range()) {
    int p = all[i].parent, jaw = -1;
    /* Up past the bones that go. */
    while (p >= 0 && p < n && gone[p] >= 0) {
      jaw = jaw < 0 ? gone[p] : jaw;
      p = all[p].parent;
    }
    if (jaw >= 0 && !holds_skull[i]) {
      /* A child in the mouth hangs on the jaw it was in, one behind the hinge on the skull. */
      const float3 at = in_mouth(mouth, all[i].head);
      const MouthStation st = station_at(mouth, at.x);
      /* Between the two lips it is a tongue, which goes with the lower jaw. */
      jaw = at.y > st.lip_low && at.y < st.lip_up ? 0 : jaw;
      p = at.x > HINGE_BACK * mouth.depth ? jaw_at + jaw : skull;
    }
    parent[i] = p;
  }
  Vector<int> new_index(all.size(), -1);
  Vector<BoneSpec> out;
  bool placed = true;
  while (placed) {
    placed = false;
    for (const int i : all.index_range()) {
      if (new_index[i] >= 0 || (i < n && gone[i] >= 0) ||
          (parent[i] >= 0 && new_index[parent[i]] < 0))
      {
        continue;
      }
      BoneSpec b = all[i];
      b.parent = parent[i] >= 0 ? new_index[parent[i]] : -1;
      b.connect = b.connect && b.parent >= 0 && math::distance(b.head, out[b.parent].tail) < 1e-5f;
      new_index[i] = out.size();
      out.append(std::move(b));
      placed = true;
      /* One at a time keeps the old order. */
      break;
    }
  }
  rig.bones = std::move(out);
  return true;
}

/** The open mouth on this mirror plane, if there is one. */
std::optional<PuppetMouth> mouth_on_plane(const AnalysisInput &input,
                                          const MirrorPlane &plane,
                                          const float size)
{
  const float3 normal = math::normalize(float3(plane.normal.x, plane.normal.y, 0.0f));
  Profile profile;
  profile.normal = normal;
  profile.along = float3(-normal.y, normal.x, 0.0f);
  /* A hair beside the plane: a symmetric mesh has vertices exactly on it. */
  profile.origin = normal * (plane.d + 1.7e-4f * size);
  const Section section = section_mesh(
      input.mesh.positions, input.mesh.tris, profile.origin, normal);
  float largest = 0.0f;
  for (const SectionLoop &loop : section.loops) {
    largest = std::max(largest, loop.area);
  }
  for (const SectionLoop &loop : section.loops) {
    if (loop.area < SMALL_OUTLINE * largest) {
      continue;
    }
    Vector<float2> corners;
    for (const float2 &c : loop.corners) {
      const float3 p = section.point + section.axis_u * c.x + section.axis_v * c.y;
      corners.append(float2(math::dot(p, profile.along), p.z));
    }
    profile.loops.append(std::move(corners));
  }
  if (profile.loops.is_empty()) {
    return std::nullopt;
  }
  const std::optional<Found> found = find_mouth(input, profile, size);
  if (!found) {
    return std::nullopt;
  }
  return make_mouth(profile, *found);
}

/** \} */

}  // namespace

std::optional<MirrorPlane> add_puppet_mouth(RigResult &rig,
                                            const AnalysisInput &input,
                                            const RigOptions &options)
{
  if (!options.recognize_parts || !options.symmetry || !rig.vertex_bone.is_empty() ||
      ELEM(rig.method, "PIECES", "BLOCKS") || input.mesh.positions.is_empty())
  {
    return std::nullopt;
  }
  float3 lo = input.mesh.positions[0], hi = lo;
  for (const float3 &p : input.mesh.positions) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  const float size = math::distance(lo, hi);
  if (!(size > 0.0f)) {
    return std::nullopt;
  }
  /* The plane of the rig first. A rig that is plain (the center line came out uneven) can still
   * have a mirrored mesh: its planes are tried too. */
  const bool symmetric = rig.symmetry_status == SymmetryStatus::Symmetric;
  Vector<MirrorPlane> planes;
  if (symmetric) {
    MirrorPlane own;
    own.normal = rig.plane_normal;
    own.d = rig.plane_d;
    planes.append(own);
  }
  if (rig.planes_known) {
    for (const MirrorPlane &plane : rig.planes) {
      if (!symmetric || std::abs(math::dot(plane.normal, rig.plane_normal)) < 0.7f) {
        planes.append(plane);
      }
    }
  }
  else if (!symmetric) {
    const SurfaceBVH bvh(input.mesh.positions, input.mesh.tris);
    Vector<PlaneCandidate> candidates;
    candidates.append({input.local_x, input.object_origin, PlaneNormalSource::LocalX});
    candidates.append({input.world_x, input.world_origin, PlaneNormalSource::WorldX});
    planes = find_planes(input.mesh, bvh, size, options.symmetry_tolerance * size, candidates);
  }
  for (const int i : planes.index_range()) {
    std::optional<PuppetMouth> mouth = mouth_on_plane(input, planes[i], size);
    if (!mouth) {
      continue;
    }
    if (symmetric && i > 0) {
      /* A recognized head or hand has settled where the front is. */
      return rig.heads.is_empty() && rig.hands.is_empty() ? std::optional<MirrorPlane>(planes[i]) :
                                                            std::nullopt;
    }
    if (!set_mouth_bones(rig, *mouth, options.max_bones)) {
      return std::nullopt;
    }
    /* The older split of a head with a jaw does not know the upper jaw, ours takes its place. */
    for (RecognizedHead &head : rig.heads) {
      head.has_mouth &= head.prefix + "jaw" != mouth->jaw;
    }
    rig.mouths.append(std::move(*mouth));
    return std::nullopt;
  }
  return std::nullopt;
}

Set<int> mouth_bones(const RigResult &rig)
{
  Set<int> out;
  for (const PuppetMouth &mouth : rig.mouths) {
    for (const int i : rig.bones.index_range()) {
      if (ELEM(rig.bones[i].name, mouth.jaw, mouth.upper)) {
        out.add(i);
      }
    }
  }
  return out;
}

void apply_mouth_weights(Object &body, const RigResult &rig, const bool rigid)
{
  if (rig.mouths.is_empty()) {
    return;
  }
  Mesh &mesh = *id_cast<Mesh *>(body.data);
  const float4x4 object_to_world = body.object_to_world();
  const Span<float3> local = mesh.vert_positions();
  Array<float3> points(local.size());
  for (const int i : local.index_range()) {
    points[i] = math::transform_point(object_to_world, local[i]);
  }
  const Array<int> place = first_at_place(points);
  const Array<int> piece = pieces_of(place, mesh.edges());
  Map<int, Vector<int>> members;
  for (const int i : piece.index_range()) {
    members.lookup_or_add_default(piece[i]).append(i);
  }
  int body_size = 0;
  for (const Vector<int> &verts : members.values()) {
    body_size = std::max<int>(body_size, verts.size());
  }

  for (const PuppetMouth &mouth : rig.mouths) {
    /* The loose pieces in the mouth follow one jaw as a whole. */
    Array<int> whole(mesh.verts_num, -1);
    for (const Vector<int> &verts : members.values()) {
      if (verts.size() < body_size) {
        const int jaw = piece_in_mouth(mouth, points, verts) ?
                            jaw_of_piece(mouth, points, verts) :
                            jaw_under_piece(mouth, points, verts);
        for (const int v : verts) {
          whole[v] = jaw;
        }
      }
    }
    const Array<int> skin = jaws_by_skin(mouth, points, place, mesh.edges(), whole);
    /* With Rigid weights a jaw can have no vertex yet, and then no group. */
    auto ensure_group = [&](const std::string &name) {
      const int group = BKE_object_defgroup_name_index(&body, name);
      if (group >= 0) {
        return group;
      }
      BKE_object_defgroup_add_name(&body, name.c_str());
      return BKE_object_defgroup_name_index(&body, name);
    };
    const int jaw_group = ensure_group(mouth.jaw);
    const int up_group = ensure_group(mouth.upper);
    const int skull_group = BKE_object_defgroup_name_index(&body, mouth.carrier);
    if (jaw_group < 0 || up_group < 0) {
      continue;
    }
    Set<int> bone_groups;
    for (const BoneSpec &b : rig.bones) {
      if (!b.no_deform) {
        bone_groups.add(BKE_object_defgroup_name_index(&body, b.name));
      }
    }
    MutableSpan<MDeformVert> dverts = mesh.deform_verts_for_write();
    for (const int i : dverts.index_range()) {
      MDeformVert &dvert = dverts[i];
      float2 share = whole[i] < 0 ? jaw_shares(mouth, points[i], skin[i]) :
                                    float2(whole[i] == 0, whole[i] == 1);
      if (rigid) {
        share = float2(share.x > 0.5f, share.y > 0.5f);
      }
      float total = 0.0f, rest = 0.0f;
      for (const MDeformWeight &w : Span(dvert.dw, dvert.totweight)) {
        if (bone_groups.contains(w.def_nr)) {
          total += w.weight;
          rest += ELEM(w.def_nr, jaw_group, up_group) ? 0.0f : w.weight;
        }
      }
      const float wanted = share.x + share.y;
      if (wanted <= 0.0f && total == rest) {
        continue;
      }
      total = total > 0.0f ? total : 1.0f;
      const float keep = std::max(1.0f - wanted, 0.0f);
      /* Everything the jaws do not take stays with the other bones, in their proportion. */
      if (rest > 1e-6f) {
        for (MDeformWeight &w : MutableSpan(dvert.dw, dvert.totweight)) {
          if (bone_groups.contains(w.def_nr) && !ELEM(w.def_nr, jaw_group, up_group)) {
            w.weight *= keep * total / rest;
          }
        }
      }
      else if (keep > 1e-4f && skull_group >= 0) {
        BKE_defvert_ensure_index(&dvert, skull_group)->weight = keep * total;
      }
      const int groups[2] = {jaw_group, up_group};
      for (const int k : IndexRange(2)) {
        if (share[k] > 1e-4f) {
          BKE_defvert_ensure_index(&dvert, groups[k])->weight = share[k] * total;
        }
        else if (MDeformWeight *w = BKE_defvert_find_index(&dvert, groups[k])) {
          BKE_defvert_remove_group(&dvert, w);
        }
      }
      for (int k = dvert.totweight - 1; k >= 0; k--) {
        if (bone_groups.contains(dvert.dw[k].def_nr) && dvert.dw[k].weight <= 1e-4f) {
          BKE_defvert_remove_group(&dvert, &dvert.dw[k]);
        }
      }
    }
  }
  DEG_id_tag_update(&mesh.id, ID_RECALC_GEOMETRY);
}

int mouth_bone_holding(const RigResult &rig,
                       const StringRef name,
                       const Span<float3> world_points,
                       const Span<int2> edges,
                       const bool prop,
                       VertexWeights &r_weights)
{
  if (rig.mouths.is_empty() || world_points.is_empty()) {
    return -1;
  }
  const PuppetMouth &mouth = rig.mouths.first();
  int jaw = -1, upper = -1;
  for (const int i : rig.bones.index_range()) {
    jaw = rig.bones[i].name == mouth.jaw ? i : jaw;
    upper = rig.bones[i].name == mouth.upper ? i : upper;
  }
  if (jaw < 0 || upper < 0) {
    return -1;
  }
  const int n = world_points.size();
  Vector<int> all(n);
  for (const int i : all.index_range()) {
    all[i] = i;
  }
  if (!piece_in_mouth(mouth, world_points, all)) {
    /* An eyeball or a hat sits on the outside of a jaw. */
    const int side = prop ? jaw_under_piece(mouth, world_points, all) : -1;
    return side == 0 ? jaw : (side == 1 ? upper : -1);
  }
  const Array<int> piece = pieces_of(first_at_place(world_points), edges);
  Map<int, Vector<int>> members;
  for (const int i : piece.index_range()) {
    members.lookup_or_add_default(piece[i]).append(i);
  }
  r_weights.bone = Array<int4>(n, int4(-1));
  r_weights.weight = Array<float4>(n, float4(0.0f));
  bool used[2] = {false, false};
  /* A tongue goes with the lower jaw, whatever it touches. */
  const bool tongue = name.find("tongue") != StringRef::not_found ||
                      name.find("Tongue") != StringRef::not_found;
  for (const Vector<int> &verts : members.values()) {
    const int side = tongue ? 0 : jaw_of_piece(mouth, world_points, verts);
    used[side] = true;
    for (const int v : verts) {
      r_weights.bone[v][0] = side == 0 ? jaw : upper;
      r_weights.weight[v][0] = 1.0f;
    }
  }
  return used[0] && used[1] ? MOUTH_BOTH : (used[0] ? jaw : upper);
}

}  // namespace blender::ed::armature::from_mesh
