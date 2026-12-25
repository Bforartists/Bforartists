/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, smart parts (#7373), stage 1: recognize hands, then fit a simple hand
 * template to what was measured.
 *
 * The idea, for whoever maintains this: the centre line follows the collapsed volume of the mesh
 * and does not know what a part is. On a hand it fails in typical ways (the arm chain runs on into
 * one finger, the palm collapses into one hub, fingers hang from the wrist). So a hand is not read
 * from the chains. It is read from the SURFACE, in three steps, and only where the rig says a hand
 * can be:
 *
 *   1. Where. The chains of a mirror symmetric rig carry roles (#assign_roles). A hand is only
 *      looked for at the end of a chain with the role "arm": a mirrored limb that hangs from the
 *      body line, does not stand on the ground and is not a flat sheet. A selection that is a
 *      hand and nothing else (cut at the forearm) has no arms; it is tested as a whole, with a
 *      stricter rule (#analyse_patch with `lone == true`).
 *   2. Tips. The surface of the arm (the vertices nearest to the bones of the arm and of what
 *      hangs on it) is a graph. The geodesic distance from the shoulder is a landscape in which
 *      every fingertip is a summit. The merge tree of that landscape (a sweep from the top, with
 *      union-find) gives every summit a persistence: how far it sticks out before it merges into
 *      a higher one. Digits are the summits that stick out far enough and are thin (length against
 *      radius). This does not look at edge flow, names or the centre line. The thumb is the digit
 *      that merges deepest. The experiment of the research note (`SMART_PARTS.md`, section 5)
 *      counted 16 of 19 hands right this way.
 *   3. Template. The axis of every digit is the chain of centroids of the vertices of its branch,
 *      cut by distance from the tip. The finger length is the length up to the web times a
 *      constant (#WEB_TO_FINGER), the joints sit at human proportions of it (#FINGER_PROPORTION).
 *      The wrist is the narrowest ring about one palm length below the knuckles. Bones from the
 *      wrist on are replaced; the arm chain ends at the wrist.
 *
 * A mitten (a thumb and one lump for the other fingers) has no row of fingertips to measure, so
 * when the tests above do not take it, #analyse_mitten reads it from the shape: two summits, a
 * narrowing at the wrist, a thumb that sticks out sideways. Both ways end in the same bones: hand
 * bone to the knuckles, the lump as one finger chain, the thumb.
 *
 * Invariants:
 * - "None of these" is an answer: when any test fails nothing is changed, the rig is the one the
 *   chains made.
 * - A mirrored rig is fitted once (the `L` arm) and mirrored exactly (`x -> 2 x0 - x`).
 * - Everything is a fixed-order loop over arrays: the result does not depend on the number of
 *   threads or on hash order.
 */

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <functional>
#include <queue>

#include "BLI_map.hh"
#include "BLI_math_vector.hh"
#include "BLI_ordered_edge.hh"

#include "from_mesh_intern.hh"
#include "from_mesh_parts.hh"
#include "from_mesh_patch.hh"

namespace blender::ed::armature::from_mesh {

HandDepth hand_depth(const float detail)
{
  return detail >= HAND_DEPTH_HIGH_FROM   ? HandDepth::High :
         detail >= HAND_DEPTH_MEDIUM_FROM ? HandDepth::Medium :
                                            HandDepth::Mitten;
}

namespace {

/* -------------------------------------------------------------------- */
/** \name Constants (starting values from human hands, to be tuned on the test set)
 * \{ */

/** A summit is a digit when it sticks out at least this share of the longest geodesic distance. */
constexpr float DIGIT_MIN_SHARE_ARM = 0.020f;
constexpr float DIGIT_MIN_SHARE_LONE = 0.060f;
/** ... and its length (persistence) is at least this many of its radii (thin, not a bump). */
constexpr float DIGIT_MIN_ASPECT = 1.2f;
/** Finger length from the tip to the knuckle = the length up to the web times this. */
constexpr float WEB_TO_FINGER = 1.30f;
/** The same for the thumb (its web is lower, at the base of the metacarpal). */
constexpr float WEB_TO_THUMB = 2.2f;
/** The thumb's total length is this many times the length up to its web, at least and at most; its
 * base is searched in between, nearest to the first part of the palm axis. */
constexpr float THUMB_TOTAL_MIN = 1.4f, THUMB_TOTAL_MAX = 3.2f;
constexpr float THUMB_BASE_PALM = 0.5f;
/** Joints of a finger as the share of its length measured from the tip: DIP, PIP, MCP. */
constexpr float FINGER_PROPORTION[3] = {0.335f, 0.634f, 1.0f};
/** Joints of a thumb from the tip: IP, MCP, CMC. */
constexpr float THUMB_PROPORTION[3] = {0.294f, 0.675f, 1.0f};
/** Palm length (wrist to knuckles) as a multiple of the median finger length. */
constexpr float PALM_PER_FINGER = 1.36f;
/** Digit tips lie within this many finger lengths of the highest tip. */
constexpr float DIGIT_CLUSTER_REACH = 3.2f;
/** The thumb merges at least this share of the finger length deeper than the fingers do. */
constexpr float THUMB_DEPTH_SHARE = 0.20f;
/** Fingers: length against the median of the fingers. */
constexpr float FINGER_LENGTH_MIN = 0.45f, FINGER_LENGTH_MAX = 1.8f;
/** A lone hand: the stump is this much thicker than the digits. */
constexpr float STUMP_THICKER = 1.35f;
/** A lone hand has a stump and at most this many summits, seen from its middle. */
constexpr int LONE_MAX_SUMMITS = 8;
/** Fingers: length against radius (median), for an arm and for a lone mesh. Toes are stubbier. */
constexpr float FINGER_ASPECT_ARM = 2.2f, FINGER_ASPECT_LONE = 3.0f;
/** Fingers point within this angle of the palm axis, the thumb within the wider one. */
constexpr float FINGER_CONE = 1.25f, THUMB_CONE = 1.9f;
/** The arm (shoulder to wrist) is at least this many times the hand (wrist to longest tip). */
constexpr float ARM_PER_HAND = 1.0f;
/** A lone hand reaches at least this share of the longest distance from its cut. */
constexpr float LONE_HAND_SHARE = 0.4f;
/** A limb without a mirror twin must lie this far (share of the diagonal) off the plane. */
constexpr float SINGLE_OFF_PLANE = 0.08f;
/** Thickest finger against the thinnest, and the thumb tip's distance to the palm end in finger
 * lengths. */
constexpr float FINGER_RADIUS_SPREAD = 2.6f, THUMB_REACH = 1.7f;
/** Distance of neighbouring knuckles in finger lengths (a hand: about 0.25). */
constexpr float KNUCKLE_GAP_MIN = 0.12f, KNUCKLE_GAP_MAX = 0.55f;
/** The largest gap of two neighbouring knuckles, in finger lengths. Measured on the 74 recognized
 * hands of the test sets (review 7): 0.28 to 0.73 (a heavy flat hand); a fox taken for a hand:
 * 1.08. */
constexpr float KNUCKLE_GAP_LARGEST = 0.9f;
/** The wrist is the narrowest ring within this share of a palm length around the estimate; the
 * bias makes a ring further away count as that much wider (at the edge of the scan). */
constexpr int WRIST_SCAN_STEPS = 10;
constexpr float WRIST_SCAN_SPAN = 0.5f, WRIST_BIAS = 0.25f;
/** BFA - the wrist joint lies this many palm lengths further toward the fingers than the narrowest
 * ring (see the use in #analyse_patch). */
constexpr float WRIST_TOWARD_FINGERS = 0.16f;
/** Arm bones this share of the palm length behind the wrist (in front of it: removed). */
constexpr float CUT_MARGIN = 0.15f;
/** BFA - hands round 2: a chain that does not hang on the arm but lies wholly in the hand (every
 * joint beyond the wrist plane and within this many hand lengths of the wrist) is a stray of the
 * shell (a cuff, a glove seam, the end of a sleeve) and goes with the fingers. Measured: the
 * strays left in the clothed MakeHuman bodies and the Quaternius characters have their last joint
 * 1.2 to 1.5 hand lengths from the wrist, the fingers' own tips lie at 1.0. */
constexpr float STRAY_CHAIN_REACH = 1.6f;
/** BFA - a stray must touch the hand (review 9, D3): at least this share of the vertices nearest
 * to the chain would belong to the arm if the chain were not there, and there are at least
 * #STRAY_MIN_VERTICES of them (a chain that owns no surface is not a stray of the hand's shell).
 * Measured at Detail High on the 281 units: three units have a candidate. The belt chains of the
 * adventurer own 36 to 56 vertices, 0 to 2 of them would be arm (they are real parts); the two
 * chains of the woman with a dress and mittens hang on the head beside the raised hands, 0.42
 * and 0.65 (mesh noise between the two sides, so the limit sits above both: both stay); the
 * candidates of the beach figure own 0 to 5 vertices. */
constexpr float STRAY_HAND_SHARE = 0.7f;
constexpr int STRAY_MIN_VERTICES = 3;

/** BFA - reason codes of the two curl failures; they used to reuse 11 ("no palm axis"), which
 * made the reason lists of the test runs ambiguous. 17 and 18 were free (16 is the last of the
 * arm tests, 21 and up are the lone hand tests). */
constexpr int REASON_CURL_FEW_VERTICES = 17;
constexpr int REASON_CURL_NO_REACH = 18;
/** BFA - a digit whose radius could not be measured carries this value (no vertex in the ring);
 * the tests ask #radius_unset, not a bare 1e29. */
constexpr float RADIUS_UNSET = 1e30f;
static inline bool radius_unset(const float radius)
{
  return radius > 0.5f * RADIUS_UNSET;
}

/* BFA - hands round 2 (#7373): cartoon and curled hands. All numbers below were measured on the
 * arm candidates of the 281 test units (reasons and shape numbers of every try); the units named
 * are those that set the limit. */

/** A digit longer than this many times the median digit is no finger: it is a limb or a sleeve
 * that hangs on the hand patch (`qt_sam`: the thumb candidate was a 5.0 x longer branch down the
 * arm). Digits of the 20 recognized hands of the realistic bodies stay below 1.6 x. */
constexpr float DIGIT_LENGTH_OUTLIER = 3.0f;

/** Stubby cartoon fingers (`qt_sam`, `qt_astronaut`, `qt_zombie`: length over radius 2.5 to 3.2,
 * knuckle gap 0.74 to 0.82 finger lengths, thumb tip 1.6 to 2.1 finger lengths from the palm end).
 * Only for hands on an arm with three or more fingers and a thumb. They must still point along the
 * palm (the winged `hywirl` has stubby digits too, but its cone is 1.17; these three 0.38 to
 * 0.82). */
constexpr float STUBBY_ASPECT_MIN = 2.0f, STUBBY_ASPECT_MAX = 3.6f;
constexpr float STUBBY_FINGER_CONE = 1.0f;
constexpr float STUBBY_GAP_MAX = 0.90f, STUBBY_GAP_LARGEST = 1.2f;
constexpr float STUBBY_THUMB_REACH = 2.2f;

/** A fist or half curled hand on an arm: the fingers point back (cone beyond #FINGER_CONE), the
 * knuckles lie 0.66 to 0.86 finger lengths apart (the curled lengths are long). Measured: the
 * fist 0.70, the half curl 0.86, the zombie 0.66; every false try that fails the cone has 1.2 and
 * more (antlers, stag, bull) or 0.4 and less (trees, no curl at all). It is then built as a mitten
 * (hand and thumb): a clean hand bone is better than a tangle. */
constexpr float CURL_GAP_MIN = 0.55f, CURL_GAP_MAX = 1.0f;
constexpr float CURL_ASPECT_MAX = 5.5f;

/** Two summits on a hand patch (the block and one more): the block is a mitten with a thumb when
 * the other summit is thin (length over radius 3.5 to 8, the mittens of the test set 4.3 to 5.8; a
 * dragon spike 14, a bull horn 17, a tree 12), clearly thinner than the block (radius ratio at
 * least 2.4; the mittens 3.2 to 4.6, trees and ribs 1.1 to 1.9), shorter than the block (at most
 * 0.9 of it; the mittens 0.43 to 0.78) and the block is no limb (at most 0.55 of the patch height;
 * mittens 0.11 to 0.46, legs and trees 0.6 and more). */
constexpr float MITTEN_THUMB_ASPECT_MIN = 3.5f, MITTEN_THUMB_ASPECT_MAX = 8.0f;
constexpr float MITTEN_RADIUS_RATIO = 2.4f, MITTEN_THUMB_LENGTH_SHARE = 0.9f;
constexpr float MITTEN_BLOCK_SHARE = 0.55f;

/* BFA - mitten hands (#7373): the cartoon mittens the rules above miss (short thick thumbs, very
 * low poly, a mitten that is a mesh of its own). They are read by #analyse_mitten, which only runs
 * where the other recognition found no hand, so it cannot change a hand with fingers. */

/** The knuckle line of a mitten: this share of the way from the wrist to the end of the lump (a
 * human palm is a little over half of the hand). The hand bone ends here, the lump bones start. */
constexpr float MITTEN_KNUCKLE = 0.52f;
/** The patch gets at least about this many vertices, evenly spread: a low poly mitten of 100
 * vertices has too few to measure a ring at the wrist. An edge is halved every round, the caps
 * only stop a mesh with a few extremely long triangles. */
constexpr int MITTEN_DENSE_VERTICES = 2500;
constexpr int MITTEN_DENSE_ROUNDS = 10;
constexpr int MITTEN_DENSE_TRIS_MAX = 200000;
/** A second summit is the thumb when it sticks out this share of the longest distance. */
constexpr float MITTEN_SUMMIT_SHARE = 0.025f;
/** ... and lies at least this share of the longest distance away from the body end (an elbow or a
 * cuff bump does not). */
constexpr float MITTEN_SUMMIT_HEIGHT = 0.6f;
/* The limits below were measured on the 281 units of the test sets, 84 low poly and block
 * characters and 69 meshes made for this (review 24), on evenly spread vertices (#dense_patch).
 * In brackets: the mittens, and the nearest shape that is none. Nearly every shape that is no
 * mitten fails two of them or more. */
/** The hand is at least this many times as wide as the wrist (the mittens 1.35 to 3.3; hands that
 * are only a bump on the arm 0.95 to 1.17). Its width, not its thickness: a flat hand on a round
 * wrist is wider but no thicker. A block without a narrowing stays as it is. */
constexpr float MITTEN_NECK_WIDTH = 1.25f;
/** ... and its mean radius is at most this many times the wrist's: a wider body on a thin stalk
 * is no palm (the mittens up to 2.3; an axe 3.8, a fish 4.1, a cow's leg 5.8). */
constexpr float MITTEN_NECK_MAX = 2.5f;
/** The thumb is at most this thick against the palm (the mittens 0.22 to 0.48; the two claws of
 * `ns_trex` 0.64). */
constexpr float MITTEN_THUMB_THICKNESS = 0.6f;
/** The share of the hand's surface that is thumb: less is a corner, a nose tip or a toe (the
 * mittens 0.021 to 0.114; a finger joint 0.007), more is a second limb of the same kind, a snout
 * or a body (a voxel arm 0.18, a head on its neck 0.32). */
constexpr float MITTEN_THUMB_SHARE_MIN = 0.015f, MITTEN_THUMB_SHARE_MAX = 0.16f;
/** The thumb tip lies this far along the hand (wrist 0, end of the lump 1) ... */
constexpr float MITTEN_TIP_MIN = 0.15f, MITTEN_TIP_MAX = 0.95f;
/** ... seen from the wrist at this angle to the hand (radians, about 12 to 75 degrees) ... */
constexpr float MITTEN_ANGLE_MIN = 0.21f, MITTEN_ANGLE_MAX = 1.31f;
/** ... and outside the palm, but not far off it: this many times as far from the axis as the
 * palm's own surface (the mittens 1.2 to 3.1; `ns_trex` 3.8, a head 4.8, a squid 19). */
constexpr float MITTEN_THUMB_OUT_MIN = 1.1f, MITTEN_THUMB_OUT_MAX = 3.5f;
/** The hand is at most this many palm radii long, a longer part is a limb (the mittens 3.1 to
 * 7.1; a voxel arm 7.9, a cactus 8.2). */
constexpr float MITTEN_LENGTH_PER_RADIUS = 7.5f;
/** ... and at least this many (the mittens 3.1 to 7.1; the head of a rattlesnake 2.7, the shield
 * of `neg_kaykit_knight_joined` 2.4, a paw 2.4, heads 2.0). */
constexpr float MITTEN_LENGTH_MIN = 2.9f;
/** A lone mitten is this share of the whole mesh, the rest is the forearm (0.35 to 0.62) or the
 * whole arm (0.23; the head of a guitar on its neck 0.17). */
constexpr float MITTEN_LONE_SHARE_MIN = 0.2f, MITTEN_LONE_SHARE_MAX = 0.8f;
/** A lone mesh has no body to say where its hand is: behind the wrist a forearm goes on, this
 * thick against the palm at least (the mittens 0.66 to 1.05; a hammer or an axe 0.3, a jug 0). */
constexpr float MITTEN_LONE_FOREARM = 0.55f;
/** The thumb's bones together are at least this share of the hand. */
constexpr float MITTEN_THUMB_BONES_MIN = 0.3f;
/** A mesh with a mirrored pair of limbs longer than this share of its diagonal is a body, not a
 * lone mitten (the bumps of a hand can pair, its chains stay short). */
constexpr float MITTEN_LONE_PAIR_MAX = 0.2f;

/** \} */

/* -------------------------------------------------------------------- */
/** \name Digits of a hand
 * \{ */

struct Digit {
  int branch = -1;
  /** Summit vertex (the tip). */
  int peak = -1;
  float birth = 0.0f;
  /** Height where it joins the rest (for the oldest digit: set from the others). */
  float death = 0.0f;
  float length = 0.0f;
  float radius = 0.0f;
  bool thumb = false;
  Vector<int> verts;
  /** Joints from the base (knuckle, or the metacarpal for a thumb) to the tip, 4 points. */
  float3 joint[4] = {};
  float3 base_dir = float3(0.0f);
  /** Centre line from the tip to the web, and its length (the base of the digit is extended). */
  Vector<float3> poly;
  float web_arc = 0.0f;
};

/** The fitted hand, in the frame of the mesh. */
struct HandFit {
  float3 wrist = float3(0.0f);
  float3 palm_end = float3(0.0f);
  float3 axis = float3(0.0f);
  float3 normal = float3(0.0f);
  float wrist_radius = 0.0f;
  float palm_length = 0.0f;
  float palm_radius = 0.0f;
  /** From the thumb side: index first. */
  Vector<Digit> fingers;
  bool has_thumb = false;
  Digit thumb;
  bool mitten = false;
  /** The digit tests found a block and a thumb (not a curled hand): #analyse_mitten may read it
   * again. */
  bool two_tips = false;
  /** A mitten by its shape (#analyse_mitten): the block beyond the knuckles gets bones of its
   * own. */
  bool lump = false;
  /** Mitten: the end of the hand block. */
  float3 block_tip = float3(0.0f);
  float block_radius = 0.0f;
  /** A lone hand: the stump end (where the forearm stub starts). */
  float3 stump = float3(0.0f);
  /** Wrist to the farthest digit joint (the block end for a curled hand). */
  float hand_length = 0.0f;
};

static float median_of(Vector<float> v)
{
  if (v.is_empty()) {
    return 0.0f;
  }
  std::sort(v.begin(), v.end());
  const int m = v.size();
  return m % 2 ? v[m / 2] : 0.5f * (v[m / 2 - 1] + v[m / 2]);
}

/** Centroid and mean distance to it of the vertices with height in [lo, hi]. */
struct Ring {
  float3 centre = float3(0.0f);
  float radius = 0.0f;
  int count = 0;
};

static Ring ring_at(
    const Patch &p, const MergeTree &t, Span<float> d, const float lo, const float hi)
{
  Ring r;
  const auto first = std::lower_bound(t.by_height.begin(),
                                      t.by_height.end(),
                                      lo,
                                      [&](const int v, const float x) { return d[v] < x; });
  double3 sum(0.0);
  for (auto it = first; it != t.by_height.end() && d[*it] <= hi; ++it) {
    sum += double3(p.P[*it]);
    r.count++;
  }
  if (r.count == 0) {
    return r;
  }
  r.centre = float3(sum / double(r.count));
  double rad = 0.0;
  for (auto it = first; it != t.by_height.end() && d[*it] <= hi; ++it) {
    rad += double(math::distance(p.P[*it], r.centre));
  }
  r.radius = float(rad / double(r.count));
  return r;
}

/** Eigenvector of the smallest eigenvalue of a symmetric 3x3 matrix (Jacobi rotations). */
static float3 smallest_axis(const double c[3][3])
{
  double a[3][3], v[3][3] = {{1, 0, 0}, {0, 1, 0}, {0, 0, 1}};
  for (int i = 0; i < 3; i++) {
    for (int j = 0; j < 3; j++) {
      a[i][j] = c[i][j];
    }
  }
  for (int sweep = 0; sweep < 24; sweep++) {
    for (int p = 0; p < 2; p++) {
      for (int q = p + 1; q < 3; q++) {
        if (std::abs(a[p][q]) < 1e-18) {
          continue;
        }
        const double theta = (a[q][q] - a[p][p]) / (2.0 * a[p][q]);
        const double t = (theta >= 0 ? 1.0 : -1.0) /
                         (std::abs(theta) + std::sqrt(theta * theta + 1));
        const double cs = 1.0 / std::sqrt(t * t + 1), sn = t * cs;
        for (int k = 0; k < 3; k++) {
          const double akp = a[k][p], akq = a[k][q];
          a[k][p] = cs * akp - sn * akq;
          a[k][q] = sn * akp + cs * akq;
        }
        for (int k = 0; k < 3; k++) {
          const double apk = a[p][k], aqk = a[q][k];
          a[p][k] = cs * apk - sn * aqk;
          a[q][k] = sn * apk + cs * aqk;
        }
        for (int k = 0; k < 3; k++) {
          const double vkp = v[k][p], vkq = v[k][q];
          v[k][p] = cs * vkp - sn * vkq;
          v[k][q] = sn * vkp + cs * vkq;
        }
      }
    }
  }
  int lo = 0;
  for (int i = 1; i < 3; i++) {
    if (a[i][i] < a[lo][lo]) {
      lo = i;
    }
  }
  return float3(float(v[0][lo]), float(v[1][lo]), float(v[2][lo]));
}

/** Point at arc length `s` along the polyline (clamped to its ends). */
static float3 along(Span<float3> line, float s)
{
  if (s <= 0.0f || line.size() < 2) {
    return line[0];
  }
  for (int i = 0; i + 1 < line.size(); i++) {
    const float seg = math::distance(line[i], line[i + 1]);
    if (s <= seg && seg > 0.0f) {
      return math::interpolate(line[i], line[i + 1], s / seg);
    }
    s -= seg;
  }
  return line.last();
}

static float arc_length(Span<float3> line)
{
  float s = 0.0f;
  for (int i = 0; i + 1 < line.size(); i++) {
    s += math::distance(line[i], line[i + 1]);
  }
  return s;
}

/** Joints of a digit of the given total length: the centre line from the tip to the web, extended
 * beyond the web along its last direction. */
static void place_joints(Digit &g, const bool thumb, const float total)
{
  Vector<float3> poly = g.poly;
  poly.append(poly.last() + g.base_dir * std::max(total - g.web_arc, 0.0f));
  const float *prop = thumb ? THUMB_PROPORTION : FINGER_PROPORTION;
  g.joint[3] = poly[0];
  g.joint[2] = along(poly, prop[0] * total);
  g.joint[1] = along(poly, prop[1] * total);
  g.joint[0] = along(poly, prop[2] * total);
}

/**
 * The surface patch of one limb as a graph, with the vertices `sources` at the body end (the
 * shoulder of an arm, the cut of a lone hand). Finds the digits and fits the hand. `lone`: no body
 * around it, the stricter rules of a separate hand mesh. Returns false for "none of these".
 */
static bool analyse_patch(const Patch &patch,
                          Span<int> sources,
                          const bool lone,
                          HandFit &r_fit,
                          int &r_reason,
                          Vector<Digit> *r_probe = nullptr,
                          const float3 *shoulder = nullptr,
                          const bool relaxed = true)
{
  const int n = patch.P.size();
  r_reason = 0;
  if (n < 30 || sources.is_empty()) {
    r_reason = 1;
    return false;
  }
  const Vector<float> d = geodesic(patch, sources);
  float dmax = 0.0f;
  for (const float x : d) {
    dmax = std::max(dmax, x);
  }
  if (!(dmax > 0.0f)) {
    r_reason = 2;
    return false;
  }
  const MergeTree tree = merge_tree(patch, d);
  const int nb = tree.branches.size();
  /* The oldest branch is the one with the highest summit. */
  int root = 0;
  for (int b = 1; b < nb; b++) {
    if (tree.branches[b].parent < 0 && tree.branches[b].birth > tree.branches[root].birth) {
      root = b;
    }
  }
  const float min_length = (lone ? DIGIT_MIN_SHARE_LONE : DIGIT_MIN_SHARE_ARM) * dmax;

  /* Round 1: the candidates are the summits that stick out far enough. Everything below them is
   * handed to the branch it merges into (noise bumps become part of the digit they sit on). */
  Vector<char> is_digit(nb, 0);
  is_digit[root] = 1;
  for (int b = 0; b < nb; b++) {
    if (b != root && tree.branches[b].birth - tree.branches[b].death >= min_length) {
      is_digit[b] = 1;
    }
  }
  Vector<int> effective(nb, -1);
  auto resolve = [&]() {
    /* Parents have higher summits: handle branches by decreasing birth. */
    Vector<int> by_birth(nb);
    for (int b = 0; b < nb; b++) {
      by_birth[b] = b;
    }
    std::sort(by_birth.begin(), by_birth.end(), [&](const int a, const int b) {
      return tree.branches[a].birth != tree.branches[b].birth ?
                 tree.branches[a].birth > tree.branches[b].birth :
                 a < b;
    });
    for (const int b : by_birth) {
      effective[b] = (is_digit[b] || tree.branches[b].parent < 0) ?
                         b :
                         effective[tree.branches[b].parent];
    }
  };
  resolve();
  auto digit_of = [&](const int v) { return tree.owner[v] < 0 ? -1 : effective[tree.owner[v]]; };

  /* A digit is thin: its length against its radius at the middle. */
  Vector<Digit> digits;
  auto measure = [&](const int b, Digit &g) {
    const Branch &br = tree.branches[b];
    g.branch = b;
    g.peak = br.peak;
    g.birth = br.birth;
    g.death = br.death;
    g.length = br.birth - br.death;
    g.verts.clear();
    for (const int v : tree.by_height) {
      if (digit_of(v) == b) {
        g.verts.append(v);
      }
    }
  };
  for (int b = 0; b < nb; b++) {
    if (is_digit[b]) {
      Digit g;
      measure(b, g);
      digits.append(std::move(g));
    }
  }
  /* The oldest digit has no merge of its own: it ends where the others join it. */
  auto settle_root = [&]() {
    Vector<float> joins;
    for (const Digit &g : digits) {
      if (g.branch != root && tree.branches[g.branch].parent >= 0) {
        joins.append(g.death);
      }
    }
    return joins;
  };
  /* Pass 2: radius at the middle of the digit, drop what is not thin. */
  bool changed = true;
  int guard = 0;
  while (changed && guard++ < 4) {
    changed = false;
    float root_death = 0.0f;
    {
      Vector<float> joins = settle_root();
      std::sort(joins.begin(), joins.end());
      root_death = joins.is_empty() ? 0.0f : joins.last();
    }
    for (Digit &g : digits) {
      if (g.branch == root) {
        g.death = root_death;
        g.length = g.birth - g.death;
      }
      /* The middle third of the digit's length. */
      double3 sum(0.0);
      int cnt = 0;
      const float lo = g.birth - 0.7f * g.length, hi = g.birth - 0.3f * g.length;
      for (const int v : g.verts) {
        if (d[v] >= lo && d[v] <= hi) {
          sum += double3(patch.P[v]);
          cnt++;
        }
      }
      if (cnt < 3) {
        g.radius = RADIUS_UNSET;
        continue;
      }
      const float3 c = float3(sum / double(cnt));
      double rad = 0.0;
      for (const int v : g.verts) {
        if (d[v] >= lo && d[v] <= hi) {
          rad += double(math::distance(patch.P[v], c));
        }
      }
      g.radius = float(rad / double(cnt));
    }
    for (int i = digits.size() - 1; i >= 0; i--) {
      const Digit &g = digits[i];
      if (radius_unset(g.radius) || g.length / std::max(g.radius, 1e-9f) < DIGIT_MIN_ASPECT) {
        is_digit[g.branch] = 0;
        if (g.branch == root) {
          is_digit[g.branch] = 1; /* the oldest branch stays the base of the tree */
        }
        else {
          digits.remove(i);
          changed = true;
        }
      }
    }
    if (changed) {
      resolve();
      for (Digit &g : digits) {
        measure(g.branch, g);
      }
    }
  }
  if (r_probe != nullptr) {
    /* The digits as they are, for the search of the stump of a lone hand. */
    *r_probe = digits;
    return !digits.is_empty();
  }
  /* A hand is one cluster: summits far from the highest one (a bump of the elbow, the other end of
   * a lone mesh) are not digits. The reach is a few finger lengths around the highest tip. */
  {
    Vector<float> tops;
    for (const Digit &g : digits) {
      tops.append(g.length);
    }
    std::sort(tops.begin(), tops.end());
    const float typical = tops[tops.size() / 2];
    const float reach = DIGIT_CLUSTER_REACH * WEB_TO_FINGER * typical;
    const float3 root_tip = patch.P[tree.branches[root].peak];
    for (int i = digits.size() - 1; i >= 0; i--) {
      if (digits[i].branch != root &&
          (math::distance(patch.P[tree.branches[digits[i].branch].peak], root_tip) > reach ||
           digits[i].length > DIGIT_LENGTH_OUTLIER * typical))
      {
        digits.remove(i);
      }
    }
  }
  /* Final root bookkeeping. */
  int root_index = -1;
  for (const int i : digits.index_range()) {
    if (digits[i].branch == root) {
      root_index = i;
    }
  }
  if (root_index < 0) {
    r_reason = 3;
    return false;
  }
  const int count = digits.size();
  if (count < 2) {
    r_reason = 4;
    return false;
  }
  /* The thumb merges deepest: lowest death, clearly below the fingers' median. */
  int thumb_index = -1;
  {
    float lowest = 1e30f;
    for (const int i : digits.index_range()) {
      if (i != root_index && digits[i].death < lowest) {
        lowest = digits[i].death;
        thumb_index = i;
      }
    }
  }
  Vector<float> finger_death, finger_length;
  for (const int i : digits.index_range()) {
    if (i != thumb_index) {
      finger_death.append(digits[i].death);
      finger_length.append(digits[i].length);
    }
  }
  bool has_thumb = false;
  if (thumb_index >= 0 && median_of(finger_death) - digits[thumb_index].death >=
                              THUMB_DEPTH_SHARE * median_of(finger_length))
  {
    has_thumb = true;
  }
  else if (count == 2 && !lone && relaxed && thumb_index >= 0 && shoulder != nullptr) {
    /* BFA - hands round 2: a mitten has a block and a thumb and nothing else, so there is no
     * finger the thumb could merge deeper than. It is the thin short summit next to a thick block
     * (see #MITTEN_THUMB_ASPECT_MIN). The radius of the block is measured at the middle of its
     * height here, as the digit radius is not set when the block is short. */
    const Digit &blk = digits[root_index];
    const Digit &thm = digits[thumb_index];
    const Ring mid = ring_at(
        patch, tree, d, blk.birth - 0.75f * blk.length, blk.birth - 0.25f * blk.length);
    const float thm_aspect = thm.length / std::max(thm.radius, 1e-9f);
    if (mid.count >= 3 && !radius_unset(thm.radius) && thm_aspect >= MITTEN_THUMB_ASPECT_MIN &&
        thm_aspect <= MITTEN_THUMB_ASPECT_MAX && mid.radius >= MITTEN_RADIUS_RATIO * thm.radius &&
        thm.length <= MITTEN_THUMB_LENGTH_SHARE * blk.length &&
        blk.length <= MITTEN_BLOCK_SHARE * dmax)
    {
      has_thumb = true;
    }
  }
  if (!has_thumb) {
    thumb_index = -1;
    finger_death.clear();
    finger_length.clear();
    for (const Digit &g : digits) {
      finger_death.append(g.death);
      finger_length.append(g.length);
    }
  }
  const float med_death = median_of(finger_death);
  const float med_length = median_of(finger_length);
  if (!has_thumb) {
    r_reason = 5;
    return false;
  }
  const int finger_count = count - (has_thumb ? 1 : 0);
  /* Mitten: a thumb and one block. Not accepted on a lone mesh (an oven glove is not a hand). */
  const bool mitten = has_thumb && finger_count == 1;
  if (mitten && lone) {
    r_reason = 6;
    return false;
  }
  if (finger_count < 1 || (!mitten && finger_count < 2)) {
    r_reason = 7;
    return false;
  }
  if (!mitten) {
    const float m = median_of(finger_length);
    for (const int i : digits.index_range()) {
      if (i != thumb_index) {
        const float ratio = digits[i].length / std::max(m, 1e-9f);
        if (ratio < FINGER_LENGTH_MIN || ratio > FINGER_LENGTH_MAX) {
          r_reason = 8;
          return false;
        }
      }
    }
  }

  /* Axes of the digits: centroids of the vertices of the branch in slices from the tip. */
  auto fit_digit = [&](Digit &g, const bool thumb, const float k_web) {
    const int slices = std::clamp(int(g.length / std::max(0.8f * g.radius, 1e-9f)), 3, 8);
    Vector<float3> line;
    float3 first_centre(0.0f);
    for (int s = 0; s < slices; s++) {
      const float hi = g.birth + 1e-6f - g.length * float(s) / float(slices);
      const float lo = g.birth - g.length * float(s + 1) / float(slices);
      double3 sum(0.0);
      int cnt = 0;
      for (const int v : g.verts) {
        if (d[v] > lo && d[v] <= hi) {
          sum += double3(patch.P[v]);
          cnt++;
        }
      }
      if (cnt > 0) {
        line.append(float3(sum / double(cnt)));
      }
    }
    if (line.size() < 2) {
      return false;
    }
    /* The tip: the farthest vertex of the digit along the direction at its end, pulled in by half
     * a radius so that the joint lies inside the mesh. */
    const float3 tip_dir = math::normalize(line[0] - line[1]);
    float smax = 0.0f;
    for (const int v : g.verts) {
      smax = std::max(smax, math::dot(patch.P[v] - line[0], tip_dir));
    }
    const float3 tip = line[0] + tip_dir * std::max(smax - 0.55f * g.radius, 0.0f);
    Vector<float3> poly;
    poly.append(tip);
    for (const float3 &q : line) {
      poly.append(q);
    }
    const float web_arc = arc_length(poly);
    const float total = web_arc * k_web;
    /* BFA - finger bases that cross (#7373, maintainer feedback): the knuckle lies #WEB_TO_FINGER
     * minus 1 finger lengths beyond the web, along the direction of the digit there. The direction
     * of the last segment of the centre line is noise (the slices near the web are few and the web
     * pulls them sideways), so the knuckle of one finger landed on the line of its neighbour and
     * the base segments crossed. A finger now continues along its OWN overall axis, tip to web:
     * its knuckle lies on the line of its own finger. The thumb keeps the local direction (its
     * base is searched along it, see below). */
    const float3 local_dir = math::normalize(poly.last() - poly[poly.size() - 2]);
    const float3 overall_dir = math::normalize(poly.last() - poly[0]);
    const float3 base_dir = thumb ? local_dir : overall_dir;
    g.poly = poly;
    g.web_arc = web_arc;
    g.base_dir = base_dir;
    place_joints(g, thumb, total);
    return true;
  };
  for (const int i : digits.index_range()) {
    if (!fit_digit(digits[i], i == thumb_index, i == thumb_index ? WEB_TO_THUMB : WEB_TO_FINGER)) {
      r_reason = 9;
      return false;
    }
  }

  /* The wrist: about one palm length below the knuckles, at the narrowest ring. The webs between
   * the fingers lie a fifth of a finger above the knuckles. */
  const float finger_len = med_length * WEB_TO_FINGER;
  const float d_knuckle = med_death - (finger_len - med_length);
  float palm_len = PALM_PER_FINGER * finger_len;
  if (mitten) {
    palm_len = 0.7f * (digits[root_index].birth - digits[thumb_index].death) * 1.5f;
  }
  const float d_wrist_est = std::max(d_knuckle - palm_len, 0.05f * dmax);
  const float band = std::max(0.5f * digits[root_index].radius, 1.5f * patch.mean_edge);
  float best_score = 1e30f, d_wrist = d_wrist_est;
  Ring wrist_ring;
  for (int s = -WRIST_SCAN_STEPS; s <= WRIST_SCAN_STEPS; s++) {
    const float level = d_wrist_est +
                        WRIST_SCAN_SPAN * palm_len * float(s) / float(WRIST_SCAN_STEPS);
    if (level < 0.0f) {
      continue;
    }
    const Ring r = ring_at(patch, tree, d, level - band, level + band);
    if (r.count < 6) {
      continue;
    }
    const float score = r.radius *
                        (1.0f + WRIST_BIAS * std::abs(float(s)) / float(WRIST_SCAN_STEPS));
    if (score < best_score) {
      best_score = score;
      d_wrist = level;
      wrist_ring = r;
    }
  }
  if (wrist_ring.count < 6) {
    r_reason = 10;
    return false;
  }
  /* BFA - review 7: the narrowest ring lies proximal to the wrist joint of the reference hands
   * (the ring is the narrowest of the forearm, the joint is where the palm starts). Measured on
   * the 49 recognized reference hands of the test sets: the rig wrist sat a median 0.16 palm
   * lengths toward the elbow, 27 of 49 more than 0.15 behind. The wrist is taken
   * #WRIST_TOWARD_FINGERS palms further toward the fingers (on the surface: the ring at that
   * level), the middle knuckle does not move. Then median 0.00 to 0.02, 96 % within 0.15 palms,
   * wrist hits of the hand scores 35 of 48 and 16 of 22 (tune and held out, Medium) against 15
   * and 13. */
  {
    const float level = d_wrist + WRIST_TOWARD_FINGERS * palm_len;
    const Ring moved = ring_at(patch, tree, d, level - band, level + band);
    if (level < d_knuckle && moved.count >= 6) {
      wrist_ring = moved;
      d_wrist = level;
    }
  }
  r_fit = HandFit();
  r_fit.wrist = wrist_ring.centre;
  r_fit.wrist_radius = wrist_ring.radius;
  r_fit.has_thumb = has_thumb;
  r_fit.mitten = mitten;
  r_fit.two_tips = mitten;
  float3 sum_base(0.0f);
  int nbase = 0;
  for (const int i : digits.index_range()) {
    if (i != thumb_index) {
      sum_base += digits[i].joint[0];
      nbase++;
    }
  }
  r_fit.palm_end = sum_base / float(std::max(nbase, 1));
  float3 axis = r_fit.palm_end - r_fit.wrist;
  r_fit.palm_length = math::length(axis);
  if (!(r_fit.palm_length > 1e-9f)) {
    r_reason = 11;
    return false;
  }
  r_fit.axis = axis / r_fit.palm_length;
  if (has_thumb) {
    /* The thumb's web lies far from its base: the base is where the thumb's line comes closest to
     * the first half of the palm axis (the thumb joins the hand near the wrist). */
    Digit &t = digits[thumb_index];
    const float3 q = t.poly.last(), dir = t.base_dir;
    float best_s = THUMB_TOTAL_MIN * t.web_arc, best = 1e30f;
    for (int i = 0; i <= 40; i++) {
      const float total = t.web_arc * (THUMB_TOTAL_MIN +
                                       (THUMB_TOTAL_MAX - THUMB_TOTAL_MIN) * float(i) / 40.0f);
      const float3 base = q + dir * (total - t.web_arc);
      const float along_palm = std::clamp(
          math::dot(base - r_fit.wrist, r_fit.axis), 0.0f, THUMB_BASE_PALM * r_fit.palm_length);
      const float gap = math::distance(base, r_fit.wrist + r_fit.axis * along_palm);
      if (gap < best) {
        best = gap;
        best_s = total;
      }
    }
    place_joints(t, true, best_s);
    r_fit.thumb = t;
  }
  if (mitten) {
    r_fit.block_tip = digits[root_index].joint[3];
    /* BFA - pieces and presets (#7373): a block whose ring had too few vertices has no measured
     * radius (#RADIUS_UNSET). The marker became the hand bone's radius, so the hand's capsule
     * covered the whole body and Smooth and Rigid gave the legs to the hands; the wrist's radius
     * stands in. */
    r_fit.block_radius = radius_unset(digits[root_index].radius) ?
                             std::max(r_fit.wrist_radius, 1e-6f) :
                             digits[root_index].radius;
  }
  /* The normal of the palm: the thin direction of the vertices between the wrist and the
   * knuckles. */
  {
    double3 mean(0.0);
    int cnt = 0;
    const float lo = d_wrist, hi = d_knuckle;
    for (const int v : tree.by_height) {
      if (d[v] >= lo && d[v] <= hi) {
        mean += double3(patch.P[v]);
        cnt++;
      }
    }
    if (cnt >= 8) {
      mean /= double(cnt);
      double c[3][3] = {};
      for (const int v : tree.by_height) {
        if (d[v] >= lo && d[v] <= hi) {
          const double3 q = double3(patch.P[v]) - mean;
          for (int a = 0; a < 3; a++) {
            for (int b = 0; b < 3; b++) {
              c[a][b] += q[a] * q[b];
            }
          }
        }
      }
      r_fit.normal = smallest_axis(c);
    }
    else {
      r_fit.normal = math::cross(r_fit.axis, float3(0.0f, 0.0f, 1.0f));
    }
    r_fit.normal -= r_fit.axis * math::dot(r_fit.normal, r_fit.axis);
    if (math::length_squared(r_fit.normal) < 1e-12f) {
      r_fit.normal = math::cross(r_fit.axis, float3(1.0f, 0.0f, 0.0f));
    }
    r_fit.normal = math::normalize(r_fit.normal);
    /* The sign: toward the front of the shape (-Y of the frame), else up. The mirror of a hand
     * keeps the sign, as the mirror only flips X. */
    const float front = math::dot(r_fit.normal, float3(0.0f, -1.0f, 0.0f));
    if (std::abs(front) > 0.2f ? front < 0.0f : r_fit.normal.z < 0.0f) {
      r_fit.normal = -r_fit.normal;
    }
  }
  /* The fingers from the thumb side: the width direction across the palm. */
  Vector<int> fi;
  for (const int i : digits.index_range()) {
    if (i != thumb_index) {
      fi.append(i);
    }
  }
  const float3 width = math::normalize(math::cross(r_fit.axis, r_fit.normal));
  float3 side_ref;
  if (has_thumb) {
    side_ref = digits[thumb_index].joint[1];
  }
  else {
    side_ref = r_fit.palm_end + width * (1.0f);
  }
  const float3 thumb_side = side_ref - r_fit.palm_end;
  const float sign = math::dot(thumb_side, width) >= 0.0f ? 1.0f : -1.0f;
  std::sort(fi.begin(), fi.end(), [&](const int a, const int b) {
    const float wa = sign * math::dot(digits[a].joint[0] - r_fit.palm_end, width);
    const float wb = sign * math::dot(digits[b].joint[0] - r_fit.palm_end, width);
    return wa != wb ? wa > wb : a < b;
  });
  for (const int i : fi) {
    r_fit.fingers.append(digits[i]);
  }
  float pr = 0.0f;
  for (const Digit &g : r_fit.fingers) {
    pr += g.radius;
  }
  r_fit.palm_radius = pr / float(std::max<int>(r_fit.fingers.size(), 1));

  /* Shape tests of a hand against everything else that has tips: thin digits (toes are stubby),
   * a hand that is small against its arm (an ear against a head is not), digits that point the
   * same way (a tree's twigs do not), and a thumb. */
  float curl_reach = 0.0f;
  if (!mitten) {
    const int nf = r_fit.fingers.size();
    Vector<float> aspects;
    float rmin = 1e30f, rmax = 0.0f, min_dot = 1.0f;
    for (const Digit &g : r_fit.fingers) {
      aspects.append(g.length / std::max(g.radius, 1e-9f));
      rmin = std::min(rmin, g.radius);
      rmax = std::max(rmax, g.radius);
      min_dot = std::min(min_dot, math::dot(math::normalize(g.joint[3] - g.joint[0]), r_fit.axis));
    }
    const float aspect = median_of(aspects);
    Vector<float> gaps;
    for (int i = 0; i + 1 < nf; i++) {
      gaps.append(math::distance(r_fit.fingers[i].joint[0], r_fit.fingers[i + 1].joint[0]) /
                  std::max(finger_len, 1e-9f));
    }
    const float gap = gaps.is_empty() ? 0.0f : median_of(gaps);
    const float gap_largest = gaps.is_empty() ? 0.0f : *std::max_element(gaps.begin(), gaps.end());
    const float thumb_reach = math::distance(r_fit.thumb.joint[3], r_fit.palm_end) /
                              std::max(finger_len, 1e-9f);
    /* BFA - hands round 2: stubby cartoon fingers on an arm (see #STUBBY_ASPECT_MAX). */
    const bool stubby = !lone && relaxed && shoulder != nullptr && has_thumb && nf >= 3 &&
                        aspect >= STUBBY_ASPECT_MIN && aspect < STUBBY_ASPECT_MAX &&
                        min_dot >= std::cos(STUBBY_FINGER_CONE);
    /* The tests in the order of the earlier rounds; the first that fails gives the reason. */
    int fail = 0;
    if (aspect < (lone ? FINGER_ASPECT_LONE : (stubby ? STUBBY_ASPECT_MIN : FINGER_ASPECT_ARM))) {
      fail = 12;
    }
    else if (min_dot < std::cos(FINGER_CONE)) {
      fail = 13;
    }
    else if (r_fit.has_thumb &&
             math::dot(math::normalize(r_fit.thumb.joint[3] - r_fit.thumb.joint[0]), r_fit.axis) <
                 std::cos(THUMB_CONE))
    {
      fail = 14;
    }
    /* Fingers are about equally thick, and the thumb stands near the palm, not far off. */
    else if (rmax > FINGER_RADIUS_SPREAD * rmin) {
      fail = 17;
    }
    /* At least three fingers, side by side at about a quarter of a finger length. */
    else if (nf < 3) {
      fail = 19;
    }
    else if (gap < KNUCKLE_GAP_MIN || gap > (stubby ? STUBBY_GAP_MAX : KNUCKLE_GAP_MAX)) {
      fail = 20;
    }
    /* No finger stands a finger length apart from its neighbour: the median alone let a standing
     * fox through (legs and tail as fingers, one gap of 1.08 finger lengths between its front and
     * hind legs). */
    else if (gap_largest > (stubby ? STUBBY_GAP_LARGEST : KNUCKLE_GAP_LARGEST)) {
      fail = 25;
    }
    else if (thumb_reach > (stubby ? STUBBY_THUMB_REACH : THUMB_REACH)) {
      fail = 18;
    }
    if (fail != 0) {
      /* BFA - hands round 2: curled fingers (fist, half curl) cannot be separated, but the arm
       * ends in a hand. Only a curl is taken for this (see #CURL_GAP_MIN); the hand is a mitten:
       * the hand bone to the end of the block, and the thumb. */
      const bool curled = fail == 13 && !lone && relaxed && shoulder != nullptr && has_thumb &&
                          nf >= 3 && aspect >= STUBBY_ASPECT_MIN && aspect <= CURL_ASPECT_MAX &&
                          gap >= CURL_GAP_MIN && gap <= CURL_GAP_MAX &&
                          rmax <= FINGER_RADIUS_SPREAD * rmin;
      if (!curled) {
        r_reason = fail;
        return false;
      }
      /* The block: the vertices beyond the wrist. Its end is the 90th percentile along the axis
       * (a stray vertex does not stretch the hand), its radius half the 95th percentile of the
       * distance to the axis. */
      Vector<float> along_axis, across;
      for (const int v : tree.by_height) {
        if (d[v] >= d_wrist) {
          const float3 q = patch.P[v] - r_fit.wrist;
          const float t = math::dot(q, r_fit.axis);
          along_axis.append(t);
          across.append(math::length(q - r_fit.axis * t));
        }
      }
      if (along_axis.size() < 6) {
        r_reason = REASON_CURL_FEW_VERTICES;
        return false;
      }
      std::sort(along_axis.begin(), along_axis.end());
      std::sort(across.begin(), across.end());
      const float reach_90 = along_axis[int(0.90f * float(along_axis.size() - 1))];
      if (!(reach_90 > 0.0f)) {
        r_reason = REASON_CURL_NO_REACH;
        return false;
      }
      curl_reach = reach_90;
      r_fit.mitten = true;
      r_fit.block_tip = r_fit.wrist + r_fit.axis * reach_90;
      r_fit.block_radius = 0.5f * across[int(0.95f * float(across.size() - 1))];
    }
  }
  float hand_length = 0.0f;
  for (const Digit &g : digits) {
    hand_length = std::max(hand_length, math::distance(g.joint[3], r_fit.wrist));
  }
  if (curl_reach > 0.0f) {
    /* The tips of curled digits are no measure of the hand: the block is. */
    hand_length = curl_reach;
  }
  r_fit.hand_length = hand_length;
  if (shoulder != nullptr) {
    if (math::distance(*shoulder, r_fit.wrist) < ARM_PER_HAND * hand_length) {
      r_reason = 15;
      return false;
    }
  }
  else if (hand_length < LONE_HAND_SHARE * dmax) {
    r_reason = 16;
    return false;
  }
  return true;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Mitten hands
 * \{ */

/**
 * The kept part of the mesh with its long edges split until the vertices lie about evenly on the
 * surface, #MITTEN_DENSE_VERTICES of them or more. Even matters as much as many: the tests below
 * average and count vertices, and a low poly hand has its vertices at the thumb and the edges (its
 * wrist joint landed beside the thumb, at the skin, when every triangle was split the same way).
 */
static Patch dense_patch(Span<float3> V, Span<int3> tris, Span<char> keep)
{
  Vector<float3> P(V);
  Vector<int3> T;
  double area = 0.0;
  for (const int3 &t : tris) {
    if (keep[t.x] && keep[t.y] && keep[t.z]) {
      T.append(t);
      area += 0.5 * double(math::length(math::cross(P[t.y] - P[t.x], P[t.z] - P[t.x])));
    }
  }
  /* The edge of an even triangle when that many vertices share the surface. Only the length of an
   * edge decides, so the two triangles at an edge agree and the surface stays closed. */
  const float edge = float(std::sqrt(area / (0.866 * double(MITTEN_DENSE_VERTICES))));
  const float limit = 1.4f * edge;
  for (int round = 0; round < MITTEN_DENSE_ROUNDS && T.size() < MITTEN_DENSE_TRIS_MAX; round++) {
    Map<OrderedEdge, int> middle;
    auto split = [&](const int a, const int b) {
      if (math::distance(P[a], P[b]) <= limit) {
        return -1;
      }
      return middle.lookup_or_add_cb(OrderedEdge(a, b), [&]() {
        const float3 m = math::midpoint(P[a], P[b]);
        P.append(m);
        return int(P.size()) - 1;
      });
    };
    Vector<int3> next;
    next.reserve(T.size() * 2);
    for (const int3 &t : T) {
      int c[3] = {t.x, t.y, t.z};
      int m[3] = {split(c[0], c[1]), split(c[1], c[2]), split(c[2], c[0])};
      const int cuts = (m[0] >= 0) + (m[1] >= 0) + (m[2] >= 0);
      if (cuts == 0) {
        next.append(t);
        continue;
      }
      if (cuts == 3) {
        next.append(int3(c[0], m[0], m[2]));
        next.append(int3(m[0], c[1], m[1]));
        next.append(int3(m[2], m[1], c[2]));
        next.append(int3(m[0], m[1], m[2]));
        continue;
      }
      /* Turn the triangle: one cut lies on its first edge, two cuts leave its last edge whole. */
      while (cuts == 1 ? m[0] < 0 : m[2] >= 0) {
        std::rotate(c, c + 1, c + 3);
        std::rotate(m, m + 1, m + 3);
      }
      if (cuts == 1) {
        next.append(int3(c[0], m[0], c[2]));
        next.append(int3(m[0], c[1], c[2]));
      }
      else {
        next.append(int3(m[0], c[1], m[1]));
        next.append(int3(c[0], m[0], m[1]));
        next.append(int3(c[0], m[1], c[2]));
      }
    }
    T = std::move(next);
    if (middle.is_empty()) {
      break;
    }
  }
  Vector<char> all(P.size(), 0);
  for (const int3 &t : T) {
    all[t.x] = all[t.y] = all[t.z] = 1;
  }
  return make_patch(P, T, all);
}

/** The value below which the share `q` of the values lies (`v` is sorted here). */
static float quantile(Vector<float> &v, const float q)
{
  if (v.is_empty()) {
    return 0.0f;
  }
  std::sort(v.begin(), v.end());
  return v[int(q * float(v.size() - 1))];
}

/** Half the widest extent of the points across `axis` (a flat hand is as wide as this, whatever
 * its thickness; the mean radius of a flat ring says little about its width). */
static float half_width(Span<float3> points, const float3 &axis)
{
  const float3 u = math::normalize(math::orthogonal(axis));
  const float3 w = math::cross(axis, u);
  constexpr int DIRECTIONS = 12;
  float widest = 0.0f;
  for (int i = 0; i < DIRECTIONS; i++) {
    const float a = float(M_PI) * float(i) / float(DIRECTIONS);
    const float3 dir = u * std::cos(a) + w * std::sin(a);
    float lo = 1e30f, hi = -1e30f;
    for (const float3 &q : points) {
      const float t = math::dot(q, dir);
      lo = std::min(lo, t);
      hi = std::max(hi, t);
    }
    widest = std::max(widest, 0.5f * (hi - lo));
  }
  return widest;
}

/**
 * Is this limb (or lone mesh) an arm that ends in a mitten? `sources` are the vertices at the body
 * end. `shoulder` is null for a lone mesh. Returns false and leaves `r_fit` alone otherwise.
 */
static bool analyse_mitten(const Patch &patch,
                           Span<int> sources,
                           const float3 *shoulder,
                           HandFit &r_fit)
{
  if (patch.P.size() < 30 || sources.is_empty()) {
    return false;
  }
  const Vector<float> d = geodesic(patch, sources);
  float dmax = 0.0f;
  for (const float x : d) {
    dmax = std::max(dmax, x);
  }
  if (!(dmax > 0.0f)) {
    return false;
  }
  const MergeTree tree = merge_tree(patch, d);
  int root = -1;
  for (const int b : tree.branches.index_range()) {
    if (tree.branches[b].parent < 0 &&
        (root < 0 || tree.branches[b].birth > tree.branches[root].birth))
    {
      root = b;
    }
  }
  if (root < 0) {
    return false;
  }
  /* Exactly two tips: the end of the lump (the highest) and the thumb. More are fingers, fewer is
   * no thumb. */
  int thumb = -1;
  for (const int b : tree.branches.index_range()) {
    const Branch &br = tree.branches[b];
    if (b != root && br.parent >= 0 && br.birth - br.death >= MITTEN_SUMMIT_SHARE * dmax &&
        br.birth >= MITTEN_SUMMIT_HEIGHT * dmax)
    {
      if (thumb >= 0) {
        return false;
      }
      thumb = b;
    }
  }
  if (thumb < 0) {
    return false;
  }
  const Branch &tip_branch = tree.branches[root];
  const Branch &thumb_branch = tree.branches[thumb];
  /* The vertices of the thumb: its branch and every bump that merged into it. */
  auto in_thumb = [&](const int v) {
    for (int b = tree.owner[v]; b >= 0; b = tree.branches[b].parent) {
      if (b == thumb) {
        return true;
      }
    }
    return false;
  };
  Vector<char> is_thumb(patch.P.size(), 0);
  for (const int v : tree.by_height) {
    is_thumb[v] = in_thumb(v);
  }
  const float web = thumb_branch.death;
  const float thumb_length = thumb_branch.birth - web;
  const float scale = std::max(tip_branch.birth - web, thumb_length);

  /* The wrist: the narrowest ring below the web of the thumb. */
  const float band = 1.5f * patch.mean_edge;
  constexpr int STEPS = 30;
  float best = 1e30f, d_wrist = -1.0f;
  Ring wrist_ring;
  for (int i = 0; i <= STEPS; i++) {
    const float level = web - scale * (2.5f - 2.4f * float(i) / float(STEPS));
    if (level < 0.05f * dmax) {
      continue;
    }
    const Ring r = ring_at(patch, tree, d, level - band, level + band);
    if (r.count < 6) {
      continue;
    }
    const float score = r.radius * (1.0f + 0.15f * std::abs(level - (web - 0.9f * scale)) / scale);
    if (score < best) {
      best = score;
      d_wrist = level;
      wrist_ring = r;
    }
  }
  if (d_wrist < 0.0f) {
    return false;
  }
  const float3 wrist = wrist_ring.centre;

  /* The axis of the hand points at the middle of the end of the lump. */
  const float cap = tip_branch.birth - 0.25f * (tip_branch.birth - d_wrist);
  double3 sum(0.0);
  int count = 0;
  for (const int v : tree.by_height) {
    if (!is_thumb[v] && d[v] >= cap) {
      sum += double3(patch.P[v]);
      count++;
    }
  }
  if (count == 0) {
    return false;
  }
  float3 axis = float3(sum / double(count)) - wrist;
  if (!(math::length(axis) > 1e-9f)) {
    return false;
  }
  axis = math::normalize(axis);
  auto away = [&](const float3 &p) {
    const float3 q = p - wrist;
    return q - axis * math::dot(q, axis);
  };
  float length = 0.0f;
  for (const int v : tree.by_height) {
    if (!is_thumb[v] && d[v] >= d_wrist) {
      length = std::max(length, math::dot(patch.P[v] - wrist, axis));
    }
  }
  if (!(length > 0.0f)) {
    return false;
  }

  /* The thickest ring of the palm and the lump. */
  float palm_radius = 0.0f, palm_width = 0.0f;
  for (int i = 1; i <= 8; i++) {
    const float level = d_wrist + (tip_branch.birth - d_wrist) * float(i) / 10.0f;
    double3 centre(0.0);
    Vector<float3> ring;
    const float width = std::max(band, 0.05f * (tip_branch.birth - d_wrist));
    for (const int v : tree.by_height) {
      if (!is_thumb[v] && d[v] >= level - width && d[v] <= level + width) {
        ring.append(patch.P[v]);
        centre += double3(patch.P[v]);
      }
    }
    if (ring.size() < 6) {
      continue;
    }
    const float3 c = float3(centre / double(ring.size()));
    float r = 0.0f;
    for (const float3 &p : ring) {
      r += math::distance(p, c);
    }
    palm_radius = std::max(palm_radius, r / float(ring.size()));
    palm_width = std::max(palm_width, half_width(ring, axis));
  }
  Vector<float3> wrist_points;
  for (const int v : tree.by_height) {
    if (!is_thumb[v] && d[v] >= d_wrist - band && d[v] <= d_wrist + band) {
      wrist_points.append(patch.P[v]);
    }
  }
  const float wrist_width = half_width(wrist_points, axis);

  /* The thumb: its middle, its tip, its web. */
  double3 mid_sum(0.0), web_sum(0.0);
  int mid_count = 0, web_count = 0;
  for (const int v : tree.by_height) {
    if (!is_thumb[v]) {
      continue;
    }
    const float h = (d[v] - web) / std::max(thumb_length, 1e-9f);
    if (h >= 0.3f && h <= 0.7f) {
      mid_sum += double3(patch.P[v]);
      mid_count++;
    }
    if (h <= 0.25f) {
      web_sum += double3(patch.P[v]);
      web_count++;
    }
  }
  if (mid_count < 3 || web_count < 3) {
    return false;
  }
  const float3 mid = float3(mid_sum / double(mid_count));
  const float3 web_centre = float3(web_sum / double(web_count));
  float thumb_radius = 0.0f;
  for (const int v : tree.by_height) {
    const float h = (d[v] - web) / std::max(thumb_length, 1e-9f);
    if (is_thumb[v] && h >= 0.3f && h <= 0.7f) {
      thumb_radius += math::distance(patch.P[v], mid);
    }
  }
  thumb_radius /= float(mid_count);
  const float3 thumb_tip = patch.P[thumb_branch.peak];

  int hand_vertices = 0, thumb_vertices = 0;
  for (const int v : tree.by_height) {
    if (d[v] >= d_wrist) {
      hand_vertices++;
      thumb_vertices += is_thumb[v];
    }
  }

  /* Is it a mitten? */
  const float3 to_thumb = thumb_tip - wrist;
  const float tip_along = math::dot(to_thumb, axis) / length;
  const float3 side = away(thumb_tip);
  const float out = math::length(side);
  const float angle = std::atan2(out, math::dot(to_thumb, axis));
  /* The palm's own surface around the height of the thumb tip, on the thumb's side. */
  const float3 side_dir = math::normalize(side);
  Vector<float> palm_side;
  for (const int v : tree.by_height) {
    if (!is_thumb[v] && d[v] >= d_wrist &&
        std::abs(math::dot(patch.P[v] - wrist, axis) / length - tip_along) < 0.15f)
    {
      palm_side.append(std::max(math::dot(away(patch.P[v]), side_dir), 0.0f));
    }
  }
  const float share = float(thumb_vertices) / float(hand_vertices);
  const float palm_out = quantile(palm_side, 0.9f);
  if (!(palm_width >= MITTEN_NECK_WIDTH * wrist_width) ||
      palm_radius > MITTEN_NECK_MAX * wrist_ring.radius || share < MITTEN_THUMB_SHARE_MIN ||
      share > MITTEN_THUMB_SHARE_MAX || !(thumb_radius <= MITTEN_THUMB_THICKNESS * palm_radius) ||
      tip_along < MITTEN_TIP_MIN || tip_along > MITTEN_TIP_MAX || angle < MITTEN_ANGLE_MIN ||
      angle > MITTEN_ANGLE_MAX || out < MITTEN_THUMB_OUT_MIN * palm_out ||
      out > MITTEN_THUMB_OUT_MAX * palm_out || length > MITTEN_LENGTH_PER_RADIUS * palm_radius ||
      length < MITTEN_LENGTH_MIN * palm_radius)
  {
    return false;
  }
  if (shoulder != nullptr) {
    /* As long as the hand in a straight line, and along the surface: a hand whose patch hardly
     * goes on behind the wrist hangs on something else than an arm (a sword, a shield). */
    if (std::min(math::distance(*shoulder, wrist), d_wrist) < ARM_PER_HAND * length) {
      return false;
    }
  }
  else {
    if (length < MITTEN_LONE_SHARE_MIN * dmax || length > MITTEN_LONE_SHARE_MAX * dmax) {
      return false;
    }
    float forearm = 0.0f;
    for (const float back : {0.3f, 0.6f, 1.0f}) {
      const float level = d_wrist - back * (tip_branch.birth - d_wrist);
      if (level > 0.0f) {
        forearm = std::max(forearm, ring_at(patch, tree, d, level - band, level + band).radius);
      }
    }
    if (forearm < MITTEN_LONE_FOREARM * palm_radius) {
      return false;
    }
  }

  HandFit fit;
  fit.wrist = wrist;
  fit.wrist_radius = wrist_ring.radius;
  fit.axis = axis;
  fit.mitten = true;
  fit.lump = true;
  fit.has_thumb = true;
  fit.hand_length = length;
  fit.palm_length = MITTEN_KNUCKLE * length;
  fit.palm_end = wrist + axis * fit.palm_length;
  fit.palm_radius = palm_radius;
  /* The end joint stays inside: a little short of the surface. */
  fit.block_tip = wrist + axis * (0.92f * length);
  fit.block_radius = palm_radius;
  /* The thumb's base: on the line of the thumb, continued past its web to where it comes nearest
   * to the first part of the hand's axis. */
  const float3 thumb_dir = math::normalize(thumb_tip - web_centre);
  const float reach = math::distance(thumb_tip, web_centre);
  float3 base = web_centre;
  float gap = 1e30f;
  for (int i = 0; i <= 30; i++) {
    const float3 p = web_centre - thumb_dir * ((1.5f * reach + palm_radius) * float(i) / 30.0f);
    const float t = std::clamp(math::dot(p - wrist, axis), 0.1f * length, 0.4f * length);
    const float g = math::distance(p, wrist + axis * t);
    if (g < gap) {
      gap = g;
      base = p;
    }
  }
  const float3 anchor = wrist + axis * (0.2f * length);
  base = math::interpolate(base, anchor, 0.25f);
  const float3 end = thumb_tip - thumb_dir * (0.5f * thumb_radius);
  /* A short thumb barely sticks out: its bones still reach back into the palm, where it turns. */
  const float shortest = MITTEN_THUMB_BONES_MIN * length;
  if (math::distance(base, end) < shortest) {
    base = math::interpolate(
        end, anchor, std::min(shortest / std::max(math::distance(end, anchor), 1e-9f), 1.0f));
  }
  fit.thumb.joint[0] = base;
  fit.thumb.joint[1] = math::interpolate(base, end, 1.0f / 3.0f);
  fit.thumb.joint[2] = math::interpolate(base, end, 2.0f / 3.0f);
  fit.thumb.joint[3] = end;
  fit.thumb.radius = thumb_radius;
  fit.normal = math::cross(axis, side_dir);
  const float front = math::dot(fit.normal, float3(0.0f, -1.0f, 0.0f));
  if (std::abs(front) > 0.2f ? front < 0.0f : fit.normal.z < 0.0f) {
    fit.normal = -fit.normal;
  }
  r_fit = std::move(fit);
  return true;
}

/**
 * A lone mitten with its forearm (or cut at the wrist). The forearm end is one of the two ends of
 * the longest direction of the mesh; both are tried, the one that reads as a mitten wins.
 */
static bool analyse_lone_mitten(const Patch &patch, HandFit &r_fit)
{
  const int n = patch.P.size();
  if (n < 60) {
    return false;
  }
  double3 mean(0.0);
  for (const float3 &q : patch.P) {
    mean += double3(q);
  }
  mean /= double(n);
  double c[3][3] = {};
  for (const float3 &q : patch.P) {
    const double3 e = double3(q) - mean;
    for (int i = 0; i < 3; i++) {
      for (int j = 0; j < 3; j++) {
        c[i][j] -= e[i] * e[j];
      }
    }
  }
  /* The smallest axis of the negated spread is the longest one. */
  const float3 longest = math::normalize(smallest_axis(c));
  float lo = 1e30f, hi = -1e30f;
  for (const float3 &q : patch.P) {
    const float t = math::dot(q, longest);
    lo = std::min(lo, t);
    hi = std::max(hi, t);
  }
  float best = 0.0f;
  for (const bool upper : {false, true}) {
    Vector<int> cut;
    float3 cut_sum(0.0f);
    for (int i = 0; i < n; i++) {
      const float t = math::dot(patch.P[i], longest);
      if (upper ? t >= hi - 0.05f * (hi - lo) : t <= lo + 0.05f * (hi - lo)) {
        cut.append(i);
        cut_sum += patch.P[i];
      }
    }
    HandFit fit;
    if (cut.is_empty() || !analyse_mitten(patch, cut, nullptr, fit)) {
      continue;
    }
    fit.stump = cut_sum / float(cut.size());
    /* Both ends can pass on an odd shape: the clearer narrowing at the wrist wins. */
    const float neck = fit.block_radius / std::max(fit.wrist_radius, 1e-9f);
    if (neck > best) {
      best = neck;
      r_fit = std::move(fit);
    }
  }
  return best > 0.0f;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Bones of the template
 * \{ */

static float3 mirror_point(const float3 &p, const float x0)
{
  return float3(2.0f * x0 - p.x, p.y, p.z);
}

static float3 mirror_dir(const float3 &p)
{
  return float3(-p.x, p.y, p.z);
}

/** Names of the fingers: index, middle, ring, pinky; fewer fingers keep the ends. */
static const char *finger_name(const int count, const int index)
{
  static const char *four[4] = {"f_index", "f_middle", "f_ring", "f_pinky"};
  static const char *three[3] = {"f_index", "f_middle", "f_pinky"};
  static const char *two[2] = {"f_index", "f_pinky"};
  static const char *five[5] = {"finger.01", "finger.02", "finger.03", "finger.04", "finger.05"};
  static const char *more[8] = {"finger.01",
                                "finger.02",
                                "finger.03",
                                "finger.04",
                                "finger.05",
                                "finger.06",
                                "finger.07",
                                "finger.08"};
  switch (count) {
    case 1:
      return "f_index";
    case 2:
      return two[index];
    case 3:
      return three[index];
    case 4:
      return four[index];
    case 5:
      return five[index];
    default:
      return more[std::min(index, 7)];
  }
}

struct HandBuild {
  Vector<BoneSpec> bones;
  Vector<int> parent_local;
  /** Index into `bones` of the hand bone (the one that hangs on the arm). */
  int hand = -1;
};

/**
 * The bones of one hand. Positions are mirrored about `x0` when `mirror` is set. The first bone,
 * the hand, has parent -1 here: the caller hangs it on the arm. Parents of the others are indices
 * into the returned list.
 */
static void build_hand(const HandFit &fit,
                       const HandDepth depth,
                       const bool mirror,
                       const float x0,
                       const char side,
                       const std::string &prefix,
                       const int first_joint_id,
                       HandBuild &out)
{
  auto P = [&](const float3 &p) { return mirror ? mirror_point(p, x0) : p; };
  const std::string suffix = side ? std::string(".") + side : std::string();
  int next_joint = first_joint_id;
  out.bones.clear();
  out.parent_local.clear();
  const float3 normal = mirror ? mirror_dir(fit.normal) : fit.normal;
  auto add = [&](const std::string &name,
                 const float3 &head,
                 const float3 &tail,
                 const float rh,
                 const float rt,
                 const int parent,
                 const bool connect,
                 const int joint_head,
                 const int joint_tail) {
    BoneSpec b;
    b.name = prefix + name + suffix;
    b.head = P(head);
    b.tail = P(tail);
    b.radius_head = rh;
    b.radius_tail = rt;
    b.weight_radius_head = rh;
    b.parent = parent;
    b.connect = connect;
    b.joint_head = joint_head;
    b.joint_tail = joint_tail;
    b.roll_axis = normal;
    out.bones.append(std::move(b));
    out.parent_local.append(parent);
    return int(out.bones.size()) - 1;
  };
  const int wrist_joint = next_joint++;
  const bool mitten_only = fit.mitten || depth == HandDepth::Mitten;
  /* The hand bone runs from the wrist to the knuckles; a mitten to the end of the block. */
  float3 hand_tail = fit.palm_end;
  float hand_tail_radius = std::max(fit.palm_radius, 1e-6f) * 1.3f;
  if (fit.lump) {
    /* A true mitten: the hand bone ends at the knuckles, the lump has bones of its own. */
    hand_tail = math::interpolate(fit.wrist, fit.block_tip, MITTEN_KNUCKLE);
    hand_tail_radius = fit.block_radius;
  }
  else if (fit.mitten) {
    hand_tail = fit.block_tip;
    hand_tail_radius = fit.block_radius;
  }
  else if (mitten_only) {
    /* Fingers are not built: the hand covers them, up to the longest fingertip. */
    float best = 0.0f;
    for (const Digit &g : fit.fingers) {
      const float l = math::distance(g.joint[3], fit.wrist);
      if (l > best) {
        best = l;
        hand_tail = g.joint[3];
      }
    }
  }
  const int hand_tail_joint = next_joint++;
  const int hand = add("hand",
                       fit.wrist,
                       hand_tail,
                       std::max(fit.wrist_radius * 0.8f, 1e-6f),
                       hand_tail_radius,
                       -1,
                       false,
                       wrist_joint,
                       hand_tail_joint);
  out.hand = hand;
  auto chain = [&](const std::string &base,
                   Span<float3> joints,
                   const int count,
                   const int parent,
                   const bool connect_first,
                   const int first_head_joint,
                   const float radius) {
    /* `joints` run from the base to the tip; `count` bones, the first ones take the long end. */
    int prev = parent;
    int head_joint = first_head_joint;
    for (int k = 0; k < count; k++) {
      const float3 &h = joints[k];
      const float3 &t = joints[k + 1];
      const int tail_joint = next_joint++;
      char num[8];
      std::snprintf(num, sizeof(num), ".%02d", k + 1);
      const float f0 = 1.0f - 0.25f * float(k) / float(count);
      const float f1 = 1.0f - 0.25f * float(k + 1) / float(count);
      prev = add(base + num,
                 h,
                 t,
                 radius * f0,
                 radius * f1,
                 prev,
                 k > 0 || connect_first,
                 head_joint,
                 tail_joint);
      head_joint = tail_joint;
    }
    return prev;
  };
  if (fit.has_thumb) {
    const Digit &g = fit.thumb;
    if (mitten_only) {
      /* A mitten's thumb: two bones when it is long enough, from its base to its tip. */
      const float3 mid = math::interpolate(g.joint[0], g.joint[3], 0.5f);
      const float3 joints[3] = {g.joint[0], mid, g.joint[3]};
      if (depth == HandDepth::Mitten) {
        /* One bone: base to tip. */
        const float3 one[2] = {g.joint[0], g.joint[3]};
        chain("thumb", one, 1, hand, false, next_joint++, g.radius);
      }
      else {
        chain("thumb", joints, 2, hand, false, next_joint++, g.radius);
      }
    }
    else {
      const float3 joints[4] = {g.joint[0], g.joint[1], g.joint[2], g.joint[3]};
      chain("thumb", joints, 3, hand, false, next_joint++, g.radius);
    }
  }
  if (fit.lump) {
    /* The lump is one finger (the name a single finger gets), one bone at Low, two above. */
    const std::string base = finger_name(1, 0);
    if (depth == HandDepth::Mitten) {
      const float3 one[2] = {hand_tail, fit.block_tip};
      chain(base, one, 1, hand, true, hand_tail_joint, fit.block_radius * 0.8f);
    }
    else {
      const float3 two[3] = {hand_tail, math::midpoint(hand_tail, fit.block_tip), fit.block_tip};
      chain(base, two, 2, hand, true, hand_tail_joint, fit.block_radius * 0.8f);
    }
  }
  if (!mitten_only) {
    const int nf = fit.fingers.size();
    for (const int i : fit.fingers.index_range()) {
      const Digit &g = fit.fingers[i];
      const std::string base = finger_name(nf, i);
      if (depth == HandDepth::High) {
        char pname[16];
        std::snprintf(pname, sizeof(pname), "palm.%02d", i + 1);
        const int knuckle_joint = next_joint++;
        const int palm = add(pname,
                             fit.wrist,
                             g.joint[0],
                             std::max(fit.wrist_radius * 0.5f, 1e-6f),
                             g.radius,
                             hand,
                             false,
                             wrist_joint,
                             knuckle_joint);
        const float3 joints[4] = {g.joint[0], g.joint[1], g.joint[2], g.joint[3]};
        chain(base, joints, 3, palm, true, knuckle_joint, g.radius);
      }
      else {
        /* BFA - polish round 13 (#7373): the finger has its three bones at Medium too (hands-on
         * test: the finger count should be right from the start); only the palm is for High. */
        const float3 joints[4] = {g.joint[0], g.joint[1], g.joint[2], g.joint[3]};
        chain(base, joints, 3, hand, false, next_joint++, g.radius);
      }
    }
  }
  /* Parents in the list: the hand has none (-1), the rest hang on bones of this list. */
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Putting the hands into the bones of a piece
 * \{ */

/** Chains that hang on `root` (directly or through other chains), `root` included. */
static Vector<char> subtree_chains(const Vector<Chain> &chains, const int root)
{
  Vector<char> in(chains.size(), 0);
  in[root] = 1;
  for (int round = 0; round < chains.size(); round++) {
    bool grew = false;
    for (const int i : chains.index_range()) {
      if (!in[i] && chains[i].parent >= 0 && in[chains[i].parent]) {
        in[i] = 1;
        grew = true;
      }
    }
    if (!grew) {
      break;
    }
  }
  return in;
}

/** Reach of an arm (box diagonal) and the height under which a chain stands on the ground. */
constexpr float ARM_MIN_REACH = 0.12f;
constexpr float PARTS_LEG_HEIGHT = 0.06f;
/** A patch is a sheet when its thinnest direction is under this share of its middle one. */
constexpr float SHEET_RATIO = 0.30f;

/** Shell (connected piece) number of every patch vertex, in order of the lowest vertex. */
static Vector<int> patch_shells(const Patch &p)
{
  const int n = p.P.size();
  Vector<int> label(n, -1);
  int next = 0;
  Vector<int> stack;
  for (int i = 0; i < n; i++) {
    if (label[i] >= 0) {
      continue;
    }
    label[i] = next;
    stack.append(i);
    while (!stack.is_empty()) {
      const int u = stack.pop_last();
      for (int k = p.start[u]; k < p.start[u + 1]; k++) {
        if (label[p.nbr[k]] < 0) {
          label[p.nbr[k]] = next;
          stack.append(p.nbr[k]);
        }
      }
    }
    next++;
  }
  return label;
}

/** The shells of #patch_shells, biggest first, and the vertex count of each. */
static Vector<int> shells_by_size(Span<int> shell, Vector<int> &r_size)
{
  int shells = 0;
  for (const int sh : shell) {
    shells = std::max(shells, sh + 1);
  }
  r_size = Vector<int>(shells, 0);
  for (const int sh : shell) {
    r_size[sh]++;
  }
  Vector<int> order(shells);
  for (int i = 0; i < shells; i++) {
    order[i] = i;
  }
  std::stable_sort(
      order.begin(), order.end(), [&](const int x, const int y) { return r_size[x] > r_size[y]; });
  return order;
}

/** A plain rig tries at most this many limb chains (every try builds a patch). */
constexpr int PARTS_MAX_TRIES = 8;

/** Shells of a limb patch smaller than this many vertices are not looked at. */
constexpr int PARTS_MIN_SHELL = 60;

/** The surface of a limb is a flat sheet (a wing): the spread of its vertices. */
static bool patch_is_sheet(const Patch &p)
{
  const int n = p.P.size();
  if (n < 8) {
    return false;
  }
  double3 mean(0.0);
  for (const float3 &q : p.P) {
    mean += double3(q);
  }
  mean /= double(n);
  double c[3][3] = {};
  for (const float3 &q : p.P) {
    const double3 e = double3(q) - mean;
    for (int i = 0; i < 3; i++) {
      for (int j = 0; j < 3; j++) {
        c[i][j] += e[i] * e[j];
      }
    }
  }
  /* Eigenvalues by the characteristic polynomial of the symmetric matrix. */
  const double q0 = (c[0][0] + c[1][1] + c[2][2]) / 3.0;
  double b2 = 0.0;
  for (int i = 0; i < 3; i++) {
    for (int j = 0; j < 3; j++) {
      b2 += (c[i][j] - (i == j ? q0 : 0.0)) * (c[i][j] - (i == j ? q0 : 0.0));
    }
  }
  const double pp = std::sqrt(b2 / 6.0);
  if (pp < 1e-18) {
    return false;
  }
  double bm[3][3];
  for (int i = 0; i < 3; i++) {
    for (int j = 0; j < 3; j++) {
      bm[i][j] = (c[i][j] - (i == j ? q0 : 0.0)) / pp;
    }
  }
  const double det = bm[0][0] * (bm[1][1] * bm[2][2] - bm[1][2] * bm[2][1]) -
                     bm[0][1] * (bm[1][0] * bm[2][2] - bm[1][2] * bm[2][0]) +
                     bm[0][2] * (bm[1][0] * bm[2][1] - bm[1][1] * bm[2][0]);
  const double phi = std::acos(std::clamp(det / 2.0, -1.0, 1.0)) / 3.0;
  const double e1 = q0 + 2.0 * pp * std::cos(phi);
  const double e3 = q0 + 2.0 * pp * std::cos(phi + 2.0 * M_PI / 3.0);
  const double e2 = 3.0 * q0 - e1 - e3;
  return e2 > 1e-18 && std::sqrt(std::max(e3, 0.0) / e2) < double(SHEET_RATIO);
}

/**
 * A lone hand: the whole mesh. The stump (where the forearm is cut) is the thickest summit of the
 * landscape seen from the middle of the mesh; the digits are then measured from there. False when
 * the mesh does not look like a hand with a stump.
 */
static bool analyse_lone(const Patch &patch, HandFit &r_fit, int &r_reason)
{
  const int n = patch.P.size();
  if (n < 60) {
    r_reason = 21;
    return false;
  }
  /* The largest shell only. */
  const Vector<int> shell = patch_shells(patch);
  int shells = 0;
  for (const int sh : shell) {
    shells = std::max(shells, sh + 1);
  }
  Vector<int> size(shells, 0);
  for (const int sh : shell) {
    size[sh]++;
  }
  int main_shell = 0;
  for (int i = 1; i < shells; i++) {
    if (size[i] > size[main_shell]) {
      main_shell = i;
    }
  }
  if (float(size[main_shell]) < 0.5f * float(n)) {
    r_reason = 21;
    return false;
  }
  double3 mean(0.0);
  for (const float3 &q : patch.P) {
    mean += double3(q);
  }
  const float3 centre = float3(mean / double(n));
  int c0 = 0;
  float best = 1e30f;
  for (int i = 0; i < n; i++) {
    const float dist = math::distance_squared(patch.P[i], centre);
    if (shell[i] == main_shell && dist < best) {
      best = dist;
      c0 = i;
    }
  }
  Vector<Digit> probe;
  HandFit unused;
  int reason = 0;
  const Vector<int> from_centre = {c0};
  if (!analyse_patch(patch, from_centre, true, unused, reason, &probe) || probe.size() < 4 ||
      probe.size() > LONE_MAX_SUMMITS)
  {
    r_reason = 22;
    return false;
  }
  int stump = 0;
  for (const int i : probe.index_range()) {
    if (probe[i].radius > probe[stump].radius) {
      stump = i;
    }
  }
  Vector<float> radii;
  for (const int i : probe.index_range()) {
    if (i != stump) {
      radii.append(probe[i].radius);
    }
  }
  if (probe[stump].radius < STUMP_THICKER * median_of(radii)) {
    r_reason = 23;
    return false;
  }
  /* The cut: everything within about one radius (geodesic) of the stump's summit. */
  const Vector<int> peak = {probe[stump].peak};
  const Vector<float> near = geodesic(patch, peak);
  Vector<int> cut;
  float3 cut_sum(0.0f);
  for (int i = 0; i < n; i++) {
    if (near[i] >= 0.0f && near[i] <= 1.2f * probe[stump].radius) {
      cut.append(i);
      cut_sum += patch.P[i];
    }
  }
  if (cut.is_empty()) {
    r_reason = 24;
    return false;
  }
  if (!analyse_patch(patch, cut, true, r_fit, reason)) {
    r_reason = reason;
    return false;
  }
  r_fit.stump = cut_sum / float(cut.size());
  return true;
}

/**
 * Give the arm its hand back: a low poly lump that hangs beside a thick leg has its end vertices
 * nearer to the leg, so the patch of the arm lost the end of the hand. What the arm cuts off from
 * the rest of the mesh, beyond the middle of the arm, and that is smaller than the arm itself, can
 * only be a part of the arm.
 */
static void take_cut_off_ends(Span<float3> positions,
                              Span<int3> tris,
                              const float3 &shoulder,
                              const float reach,
                              Vector<char> &keep)
{
  /* The pieces that stay connected when the arm is taken away (union by the lowest vertex). */
  Array<int> up(positions.size());
  for (const int i : up.index_range()) {
    up[i] = i;
  }
  auto find = [&](int x) {
    while (up[x] != x) {
      up[x] = up[up[x]];
      x = up[x];
    }
    return x;
  };
  const auto edges = [&](const int3 &t, const auto &fn) {
    fn(t.x, t.y);
    fn(t.y, t.z);
    fn(t.z, t.x);
  };
  for (const int3 &t : tris) {
    edges(t, [&](const int a, const int b) {
      if (!keep[a] && !keep[b]) {
        const int ra = find(a), rb = find(b);
        up[std::max(ra, rb)] = std::min(ra, rb);
      }
    });
  }
  Array<int> size(positions.size(), 0);
  int arm_size = 0;
  for (const int v : positions.index_range()) {
    keep[v] ? arm_size++ : size[find(v)]++;
  }
  /* 1: touches the arm in its outer half only, 2: touches it nearer to the shoulder too. */
  Array<char> touch(positions.size(), 0);
  for (const int3 &t : tris) {
    edges(t, [&](const int a, const int b) {
      if (bool(keep[a]) != bool(keep[b])) {
        const int arm = keep[a] ? a : b, other = keep[a] ? b : a;
        const bool outer = math::distance(positions[arm], shoulder) > 0.5f * reach;
        char &state = touch[find(other)];
        state = std::max(state, char(outer ? 1 : 2));
      }
    });
  }
  Vector<int> taken;
  for (const int v : positions.index_range()) {
    if (!keep[v] && touch[find(v)] == 1 && size[find(v)] < arm_size) {
      taken.append(v);
    }
  }
  for (const int v : taken) {
    keep[v] = 1;
  }
}

/**
 * #analyse_mitten for a limb: the vertices with `keep`, seen from the first joint of the arm.
 * Shell by shell, biggest first: a piece of the body may lie nearer to the shoulder than an arm
 * that is a shell of its own.
 */
static bool analyse_mitten_arm(Span<float3> positions,
                               Span<int3> tris,
                               Span<char> keep,
                               const float3 &shoulder,
                               HandFit &r_fit)
{
  const Patch dense = dense_patch(positions, tris, keep);
  const Vector<int> shell = patch_shells(dense);
  Vector<int> size;
  for (const int sh : shells_by_size(shell, size)) {
    if (size[sh] < PARTS_MIN_SHELL) {
      break;
    }
    int src = -1;
    float best = 1e30f;
    for (const int i : dense.P.index_range()) {
      const float dist = math::distance_squared(dense.P[i], shoulder);
      if (shell[i] == sh && dist < best) {
        best = dist;
        src = i;
      }
    }
    const Vector<int> sources = {src};
    if (src >= 0 && analyse_mitten(dense, sources, &shoulder, r_fit)) {
      return true;
    }
  }
  return false;
}

/**
 * The mean of a mitten and its twin (already mirrored to the same side). The rig is an exact
 * mirror image, a hand-modelled character is not: measured on one hand only, the bones of the
 * other one lay outside its thin palm. The mean shares the difference between the two.
 */
static void average_mittens(HandFit &fit, const HandFit &twin)
{
  fit.wrist = math::midpoint(fit.wrist, twin.wrist);
  fit.block_tip = math::midpoint(fit.block_tip, twin.block_tip);
  for (int i = 0; i < 4; i++) {
    fit.thumb.joint[i] = math::midpoint(fit.thumb.joint[i], twin.thumb.joint[i]);
  }
  fit.wrist_radius = 0.5f * (fit.wrist_radius + twin.wrist_radius);
  fit.palm_radius = 0.5f * (fit.palm_radius + twin.palm_radius);
  fit.block_radius = 0.5f * (fit.block_radius + twin.block_radius);
  fit.thumb.radius = 0.5f * (fit.thumb.radius + twin.thumb.radius);
  fit.hand_length = 0.5f * (fit.hand_length + twin.hand_length);
  fit.palm_length = MITTEN_KNUCKLE * fit.hand_length;
  fit.axis = math::normalize(fit.block_tip - fit.wrist);
  fit.palm_end = fit.wrist + fit.axis * fit.palm_length;
  if (math::dot(fit.normal, twin.normal) > 0.0f) {
    fit.normal = math::normalize(fit.normal + twin.normal);
  }
}

/** What a recognized hand does to the bones: which go, where the arm ends. */
struct Attachment {
  int arm_chain = -1;
  HandFit fit;
  bool mirror = false;
  char side = 0;
  /** The mirror twin chain of the arm (-1 = none). */
  int partner = -1;
  /** Bones of the piece that go (indices in the piece), the bone that ends at the wrist. */
  Vector<int> cut_bones;
  int wrist_bone = -1;
};

/** The forearm stub of a lone hand is made when the cut lies at least this many palms away. */
constexpr float LONE_FOREARM_MIN = 0.25f;

/** The selection is one hand (cut at the forearm): the rig is a forearm stub and the template.
 * `mitten`: look for a mitten (#analyse_lone_mitten), tried when no hand with fingers is found. */
static bool recognize_lone_hand(const PartsContext &ctx,
                                const bool mitten,
                                const HandDepth depth,
                                PieceBones &pb,
                                JointIds &joints,
                                Vector<RecognizedHand> &report)
{
  const Vector<char> all(ctx.positions.size(), 1);
  HandFit fit;
  int reason = 0;
  if (mitten ? !analyse_lone_mitten(dense_patch(ctx.positions, ctx.tris, all), fit) :
               !analyse_lone(make_patch(ctx.positions, ctx.tris, all), fit, reason))
  {
    return false;
  }
  constexpr int JOINT_BLOCK = 64;
  const int first_joint = int(joints.size());
  for (int i = 0; i < JOINT_BLOCK; i++) {
    joints.emplace(std::array<int, 4>{ctx.piece_index, 7, i, 0}, int(joints.size()));
  }
  HandBuild hb;
  build_hand(fit, depth, false, 0.0f, 0, ctx.prefix, first_joint, hb);
  PieceBones out;
  int offset = 0;
  if (math::distance(fit.stump, fit.wrist) > LONE_FOREARM_MIN * fit.palm_length) {
    BoneSpec f;
    f.name = ctx.prefix + "forearm";
    f.head = fit.stump;
    f.tail = fit.wrist;
    f.radius_head = f.radius_tail = f.weight_radius_head = std::max(fit.wrist_radius, 1e-6f);
    f.parent = -1;
    f.joint_head = first_joint + JOINT_BLOCK - 1;
    f.joint_tail = hb.bones[hb.hand].joint_head;
    out.bones.append(std::move(f));
    out.chain.append(0);
    out.side.append(0);
    out.part.append(0);
    offset = 1;
  }
  for (const int i : hb.bones.index_range()) {
    BoneSpec b = hb.bones[i];
    if (i == hb.hand) {
      b.parent = offset ? 0 : -1;
      b.connect = offset != 0;
    }
    else {
      b.parent = offset + hb.parent_local[i];
    }
    out.bones.append(std::move(b));
    out.chain.append(1);
    out.side.append(0);
    out.part.append(1);
  }
  pb = std::move(out);
  RecognizedHand rh;
  rh.count = 1;
  rh.fingers = (fit.mitten || depth == HandDepth::Mitten) ? 0 : int(fit.fingers.size());
  rh.thumb = fit.has_thumb;
  rh.mitten = fit.mitten || depth == HandDepth::Mitten;
  rh.separate = true;
  report.append(rh);
  return true;
}

}  // namespace

void recognize_hands(const PartsContext &ctx,
                     const Vector<Chain> &chains,
                     PieceBones &pb,
                     JointIds &joints,
                     Vector<RecognizedHand> &report)
{
  const int nb = pb.bones.size();
  if (nb == 0 || ctx.positions.is_empty()) {
    return;
  }
  const HandDepth depth = hand_depth(ctx.detail);
  Vector<Attachment> found;
  /* A plain rig of a single piece may be a hand and nothing else: tried first, because the chains
   * of a hand (its fingers) would be taken for limbs below. */
  if (chains.size() >= 2 && !ctx.symmetric && !ctx.multi &&
      recognize_lone_hand(ctx, false, depth, pb, joints, report))
  {
    return;
  }
  /* BFA - mitten hands (#7373): a lone mitten may be a single chain (a short thumb makes none of
   * its own), and seen along the thumb it is mirror symmetric without having a pair of limbs. */
  bool paired = false;
  for (const Chain &c : chains) {
    paired |= c.pairs >= 0 && c.length() > MITTEN_LONE_PAIR_MAX * ctx.diagonal;
  }
  if (!paired && !ctx.multi && recognize_lone_hand(ctx, true, depth, pb, joints, report)) {
    return;
  }
  if (chains.size() < 2) {
    return;
  }

  /* 1. Arms: the limbs that hang on the main chain. On a mirrored rig the L chain of a pair is
   * fitted and its twin gets the mirror image; a single limb on a plain rig is fitted as it is. */
  Vector<WeightBone> capsules;
  bool have_capsules = false;
  Vector<char> claimed(chains.size(), 0);
  /* Which side of the mirror plane the chains called L are on. */
  bool left_is_positive = true;
  for (const Chain &lc : chains) {
    if (lc.side == 'L' && lc.pairs >= 0 && lc.pts.size() > 1) {
      left_is_positive = lc.pts.last().x > ctx.x0;
      break;
    }
  }
  int tried = 0;
  for (const int ci : chains.index_range()) {
    const Chain &c = chains[ci];
    if (ci == 0 || c.pts.size() < 2) {
      continue;
    }
    if (ctx.symmetric) {
      /* A pair whose parent is the body, not another limb (the hand of an arm is a limb too). A
       * limb that has no twin (the mirror step could not pair it) is taken alone when it is off
       * the mirror plane. */
      if (c.parent < 0 || chains[c.parent].pairs >= 0) {
        continue;
      }
      if (c.pairs >= 0 ? c.side != 'L' :
                         std::abs(c.pts.last().x - ctx.x0) < SINGLE_OFF_PLANE * ctx.diagonal)
      {
        continue;
      }
    }
    else if (c.pairs >= 0 || claimed[c.parent] || tried >= PARTS_MAX_TRIES) {
      continue;
    }
    /* A role says what the chain is; without one (more than three pairs on the main chain gives
     * none) the chain must look like an arm: off the ground, long enough. */
    /* BFA - hands round 2: the role "wing" is also given to the arms of realistic bodies (the
     * thin woman at Low, the body with shoes). Such a chain is tried with the strict rules only: a
     * wing never has five digits that pass them, an arm does. */
    const bool wing_role = c.role == "wing";
    if (!c.role.empty() && c.role != "arm" && !wing_role) {
      continue;
    }
    const Vector<char> in_arm = subtree_chains(chains, ci);
    float3 lo(1e30f), hi(-1e30f);
    float max_r = 0.0f, zlow = 1e30f, reach = 0.0f;
    Vector<char> bone_in(nb, 0);
    for (const int k : pb.bones.index_range()) {
      if (pb.chain[k] >= 0 && in_arm[pb.chain[k]]) {
        bone_in[k] = 1;
        const BoneSpec &b = pb.bones[k];
        lo = math::min(lo, math::min(b.head, b.tail));
        hi = math::max(hi, math::max(b.head, b.tail));
        max_r = std::max(max_r, std::max(b.radius_head, b.radius_tail));
        zlow = std::min(zlow, std::min(b.head.z, b.tail.z));
        reach = std::max(
            reach, std::max(math::distance(b.head, c.pts[0]), math::distance(b.tail, c.pts[0])));
      }
    }
    if (c.role.empty()) {
      if (ctx.ground.has_value() &&
          zlow - *ctx.ground <= std::max(PARTS_LEG_HEIGHT * ctx.diagonal, 2.0f * max_r))
      {
        continue; /* it stands on the ground: a leg */
      }
      if (reach < ARM_MIN_REACH * ctx.diagonal) {
        continue;
      }
    }
    if (!have_capsules) {
      for (const BoneSpec &b : pb.bones) {
        WeightBone w;
        w.head = b.head;
        w.tail = b.tail;
        w.radius_head = b.weight_radius_head > 0.0f ? b.weight_radius_head : b.radius_head;
        w.radius_tail = b.radius_tail;
        capsules.append(w);
      }
      have_capsules = true;
    }
    /* Candidate vertices: the box of the arm's bones, grown. */
    const float pad = 3.0f * max_r + 0.03f * ctx.diagonal;
    lo -= float3(pad);
    hi += float3(pad);
    Vector<int> cand;
    Vector<float3> cand_pos;
    for (const int v : ctx.positions.index_range()) {
      const float3 &q = ctx.positions[v];
      if (q.x >= lo.x && q.x <= hi.x && q.y >= lo.y && q.y <= hi.y && q.z >= lo.z && q.z <= hi.z) {
        cand.append(v);
        cand_pos.append(q);
      }
    }
    if (cand.size() < 30) {
      continue;
    }
    tried++;
    const Array<int> nearest = nearest_bones(cand_pos, capsules);
    Vector<char> keep(ctx.positions.size(), 0);
    for (const int i : cand.index_range()) {
      keep[cand[i]] = bone_in[nearest[i]];
    }
    Patch patch = make_patch(ctx.positions, ctx.tris, keep);
    if (c.role.empty() && patch_is_sheet(patch)) {
      continue; /* a flat sheet: a wing, not an arm */
    }
    /* The source: the patch vertex nearest to the first joint of the arm. A limb made of several
     * shells (a hand that is a mesh of its own) is tried shell by shell, biggest first. */
    const Vector<int> shell = patch_shells(patch);
    Vector<int> shell_size;
    const Vector<int> shell_order = shells_by_size(shell, shell_size);
    Attachment a;
    a.arm_chain = ci;
    a.side = c.side;
    a.partner = c.pairs;
    if (ctx.symmetric && c.pairs < 0) {
      a.side = (c.pts.last().x > ctx.x0) == left_is_positive ? 'L' : 'R';
    }
    bool ok = false;
    for (const int sh : shell_order) {
      if (shell_size[sh] < PARTS_MIN_SHELL) {
        break;
      }
      int src = -1;
      float best = 1e30f;
      for (const int i : patch.P.index_range()) {
        if (shell[i] == sh) {
          const float dist = math::distance_squared(patch.P[i], c.pts[0]);
          if (dist < best) {
            best = dist;
            src = i;
          }
        }
      }
      int reason = 0;
      const Vector<int> sources = {src};
      const bool got = src >= 0 &&
                       analyse_patch(
                           patch, sources, false, a.fit, reason, nullptr, &c.pts[0], !wing_role);
      if (got) {
        ok = true;
        break;
      }
    }
    if ((!ok || a.fit.two_tips) && !(wing_role && patch_is_sheet(patch))) {
      /* BFA - mitten hands (#7373): no hand with fingers, is it a mitten? A mitten the digit tests
       * took is read again from its shape, which places the thumb better and gives the lump bones;
       * their result stays as it was when the shape tests say no (parts of a voxel head pass the
       * digit tests). */
      take_cut_off_ends(ctx.positions, ctx.tris, c.pts[0], reach, keep);
      if (analyse_mitten_arm(ctx.positions, ctx.tris, keep, c.pts[0], a.fit)) {
        ok = true;
        if (ctx.symmetric && c.pairs >= 0) {
          /* The other hand of the pair, read as the mirror image of this one. */
          Vector<float3> mirrored;
          Vector<int> twin_cand;
          Vector<float3> twin_pos;
          for (const int v : ctx.positions.index_range()) {
            const float3 q = mirror_point(ctx.positions[v], ctx.x0);
            mirrored.append(q);
            if (q.x >= lo.x && q.x <= hi.x && q.y >= lo.y && q.y <= hi.y && q.z >= lo.z &&
                q.z <= hi.z)
            {
              twin_cand.append(v);
              twin_pos.append(q);
            }
          }
          const Array<int> twin_nearest = nearest_bones(twin_pos, capsules);
          Vector<char> twin_keep(ctx.positions.size(), 0);
          for (const int i : twin_cand.index_range()) {
            twin_keep[twin_cand[i]] = bone_in[twin_nearest[i]];
          }
          take_cut_off_ends(mirrored, ctx.tris, c.pts[0], reach, twin_keep);
          HandFit twin;
          if (analyse_mitten_arm(mirrored, ctx.tris, twin_keep, c.pts[0], twin) &&
              math::distance(twin.wrist, a.fit.wrist) < 0.5f * a.fit.hand_length)
          {
            average_mittens(a.fit, twin);
          }
        }
      }
    }
    if (!ok) {
      continue;
    }
    for (const int k : chains.index_range()) {
      claimed[k] |= in_arm[k];
    }
    found.append(std::move(a));
  }
  if (found.is_empty()) {
    return;
  }

  /* 2. Replace the bones. Each found hand is applied to the L arm and, mirrored, to its twin. */
  /* Two single hands on the two sides of a mirrored rig (the mirror step could not pair the arms)
   * become a pair when they have the same digits and lie where the mirror image puts them: the
   * rig then keeps exact twins, which Max Bones needs to drop them together. */
  if (ctx.symmetric) {
    for (int i = 0; i < found.size(); i++) {
      for (int j = i + 1; j < found.size(); j++) {
        Attachment &a = found[i];
        Attachment &b = found[j];
        if (a.partner >= 0 || b.partner >= 0 || a.side == b.side ||
            a.fit.fingers.size() != b.fit.fingers.size() || a.fit.has_thumb != b.fit.has_thumb ||
            /* A mitten's wrist is read from the shape and its palm is short: the whole hand
             * measures how far apart the two may be. */
            math::distance(mirror_point(a.fit.wrist, ctx.x0), b.fit.wrist) >
                0.5f * (a.fit.lump ? a.fit.hand_length : a.fit.palm_length))
        {
          continue;
        }
        Attachment &left = a.side == 'L' ? a : b;
        Attachment &right = a.side == 'L' ? b : a;
        left.partner = right.arm_chain;
        right.arm_chain = -1; /* taken into the pair */
      }
    }
    Vector<Attachment> kept;
    for (Attachment &a : found) {
      if (a.arm_chain >= 0) {
        kept.append(std::move(a));
      }
    }
    found = std::move(kept);
  }
  Vector<Attachment> applied;
  int single_count = 0;
  for (const Attachment &a : found) {
    Attachment l = a;
    if (a.partner >= 0) {
      Attachment r = a;
      r.mirror = true;
      r.side = 'R';
      r.arm_chain = a.partner;
      applied.append(std::move(l));
      applied.append(std::move(r));
    }
    else {
      /* No .L/.R on a hand that has no twin: the first has no suffix, the next ones get .B, .C ...
       * like the chains. */
      l.side = single_count == 0 ? 0 : char('A' + single_count);
      single_count++;
      applied.append(std::move(l));
    }
  }
  Vector<char> removed(nb, 0);
  /* The stray chains of the last hand that is not a mirror image. */
  Vector<int> left_strays;
  for (Attachment &a : applied) {
    if (!a.mirror) {
      left_strays.clear();
    }
    const HandFit &f = a.fit;
    const float3 wrist = a.mirror ? mirror_point(f.wrist, ctx.x0) : f.wrist;
    const float3 axis = a.mirror ? mirror_dir(f.axis) : f.axis;
    const Vector<char> in_arm = subtree_chains(chains, a.arm_chain);
    const float wrist_at = math::dot(wrist, axis);
    const float limit = wrist_at - CUT_MARGIN * f.palm_length;
    /* A chain that hangs on the arm and reaches past the wrist is part of the hand: all of it
     * goes (the fingers that hang from the forearm). */
    Vector<char> chain_goes(chains.size(), 0);
    for (const int k : pb.bones.index_range()) {
      const int c = pb.chain[k];
      if (c >= 0 && in_arm[c] && c != a.arm_chain && math::dot(pb.bones[k].tail, axis) >= wrist_at)
      {
        chain_goes[c] = 1;
      }
    }
    /* BFA - hands round 2: strays lying in the hand (see #STRAY_CHAIN_REACH). Chain 0 is the body
     * and a chain of the other arm is a hand of its own: neither is taken, and neither is a chain
     * that does not touch the hand. A chain touches the hand when most of the vertices it owns
     * (#STRAY_HAND_SHARE) would belong to the arm if the chain itself were left out (review 9 D3:
     * the ears and the nose of a head with a hand raised beside it lie 0.4 to 0.9 hand lengths
     * from the wrist, the stray of a dress that runs from the hip into a mitten 0.8 to 1.0, so no
     * distance separates them; the surface does). */
    {
      Vector<char> stray(chains.size(), 1);
      Vector<char> any(chains.size(), 0);
      /* The vertices near the wrist, each with the bone that is nearest to it (all bones). */
      Vector<float3> zone;
      for (const float3 &q : ctx.positions) {
        if (math::distance(q, wrist) <= STRAY_CHAIN_REACH * f.hand_length) {
          zone.append(q);
        }
      }
      Vector<WeightBone> capsules_all;
      for (const BoneSpec &bs : pb.bones) {
        WeightBone w;
        w.head = bs.head;
        w.tail = bs.tail;
        w.radius_head = bs.weight_radius_head > 0.0f ? bs.weight_radius_head : bs.radius_head;
        w.radius_tail = bs.radius_tail;
        capsules_all.append(w);
      }
      const Array<int> zone_bone = nearest_bones(zone, capsules_all);
      /* A chain touches the hand when most of its own vertices (the ones nearest to it) would
       * belong to the arm if the chain were not there. */
      auto touches_hand = [&](const int chain) {
        Vector<float3> own;
        for (const int i : zone.index_range()) {
          if (pb.chain[zone_bone[i]] == chain) {
            own.append(zone[i]);
          }
        }
        if (own.size() < STRAY_MIN_VERTICES) {
          return false;
        }
        Vector<WeightBone> others;
        Vector<int> bone_of;
        for (const int k : pb.bones.index_range()) {
          if (pb.chain[k] != chain) {
            others.append(capsules_all[k]);
            bone_of.append(k);
          }
        }
        if (others.is_empty()) {
          return false;
        }
        const Array<int> without = nearest_bones(own, others);
        int in_hand = 0;
        for (const int i : own.index_range()) {
          const int c_near = pb.chain[bone_of[without[i]]];
          in_hand += c_near >= 0 && in_arm[c_near];
        }
        return float(in_hand) >= STRAY_HAND_SHARE * float(own.size());
      };
      /* The other arms are hands of their own (the comment above used to promise this, the code
       * only left out chain 0 and this arm). */
      for (const Attachment &o : applied) {
        if (o.arm_chain >= 0 && o.arm_chain != a.arm_chain) {
          const Vector<char> in_other = subtree_chains(chains, o.arm_chain);
          for (const int c : chains.index_range()) {
            if (in_other[c]) {
              stray[c] = 0;
            }
          }
        }
      }
      for (const int k : pb.bones.index_range()) {
        const int c = pb.chain[k];
        if (c < 0) {
          continue;
        }
        any[c] = 1;
        const BoneSpec &b = pb.bones[k];
        if (c == 0 || in_arm[c] || math::dot(b.head, axis) < limit ||
            math::distance(b.head, wrist) > STRAY_CHAIN_REACH * f.hand_length ||
            math::distance(b.tail, wrist) > STRAY_CHAIN_REACH * f.hand_length)
        {
          stray[c] = 0;
        }
      }
      for (const int c : chains.index_range()) {
        if (stray[c] && any[c] && chains[c].parent >= 0 && !in_arm[chains[c].parent] &&
            touches_hand(c))
        {
          /* BFA - mitten hands (#7373): the two chains of a pair go together, or the rig is no
           * longer a mirror image and the plain rig replaces it (the dress beside a mitten: one
           * side just passed #STRAY_HAND_SHARE, the other did not). The mirrored mitten follows
           * what was decided on the other side. */
          if (a.mirror && a.fit.lump && chains[c].pairs >= 0) {
            continue;
          }
          chain_goes[c] = 1;
          if (!a.mirror) {
            left_strays.append(c);
          }
        }
      }
      if (a.mirror && a.fit.lump) {
        for (const int c : left_strays) {
          if (chains[c].pairs >= 0) {
            chain_goes[chains[c].pairs] = 1;
          }
        }
      }
    }
    int last_arm_bone = -1;
    for (const int k : pb.bones.index_range()) {
      const int c = pb.chain[k];
      if (c < 0 || !(in_arm[c] || chain_goes[c])) {
        continue;
      }
      if (c == a.arm_chain) {
        if (math::dot(pb.bones[k].head, axis) >= limit) {
          removed[k] = 1;
        }
        else {
          last_arm_bone = k;
        }
      }
      else if (chain_goes[c] || math::dot(pb.bones[k].head, axis) >= limit) {
        removed[k] = 1;
      }
    }
    if (last_arm_bone < 0) {
      return;
    }
    a.wrist_bone = last_arm_bone;
  }
  /* A bone whose parent goes, goes. */
  for (const int k : pb.bones.index_range()) {
    const int p = pb.bones[k].parent;
    if (p >= 0 && removed[p]) {
      removed[k] = 1;
    }
  }
  for (const Attachment &a : applied) {
    if (removed[a.wrist_bone]) {
      return;
    }
  }

  /* 3. The new bones. Every hand gets a block of joint ids of its own (bones that share a joint id
   * blend their weights there). */
  constexpr int JOINT_BLOCK = 64;
  int joint_counter = 0;
  for (const auto &item : joints) {
    if (item.first[1] == 7 && item.first[0] == ctx.piece_index) {
      joint_counter = std::max(joint_counter, item.first[2] + 1);
    }
  }
  Vector<HandBuild> builds;
  for (const Attachment &a : applied) {
    const int first_joint = int(joints.size());
    for (int i = 0; i < JOINT_BLOCK; i++) {
      joints.emplace(std::array<int, 4>{ctx.piece_index, 7, joint_counter + i, 0},
                     int(joints.size()));
    }
    joint_counter += JOINT_BLOCK;
    HandBuild hb;
    build_hand(a.fit, depth, a.mirror, ctx.x0, a.side, ctx.prefix, first_joint, hb);
    /* The arm ends at the wrist. */
    BoneSpec &arm = pb.bones[a.wrist_bone];
    arm.tail = hb.bones[hb.hand].head;
    arm.radius_tail = std::max(a.fit.wrist_radius, 1e-6f);
    arm.joint_tail = hb.bones[hb.hand].joint_head;
    builds.append(std::move(hb));
  }

  /* 4. Compact the bones and append the hands. */
  Vector<int> new_index(nb, -1);
  PieceBones out;
  for (const int k : pb.bones.index_range()) {
    if (!removed[k]) {
      new_index[k] = out.bones.size();
      out.bones.append(pb.bones[k]);
      out.chain.append(pb.chain[k]);
      out.side.append(pb.side[k]);
      out.part.append(k < pb.part.size() ? pb.part[k] : 0);
    }
  }
  for (BoneSpec &b : out.bones) {
    b.parent = b.parent >= 0 ? new_index[b.parent] : -1;
  }
  for (const int h : applied.index_range()) {
    const Attachment &a = applied[h];
    const HandBuild &hb = builds[h];
    const int offset = out.bones.size();
    for (const int i : hb.bones.index_range()) {
      BoneSpec b = hb.bones[i];
      if (i == hb.hand) {
        b.parent = new_index[a.wrist_bone];
        b.connect = true;
      }
      else {
        b.parent = offset + hb.parent_local[i];
      }
      out.bones.append(std::move(b));
      out.chain.append(a.arm_chain);
      out.side.append(a.side);
      out.part.append(1);
    }
  }
  pb = std::move(out);

  /* One entry per group of equal hands (a pair is one entry with count 2). The hands of one piece
   * can differ (a mitten and a hand with fingers), so every hand is counted under its own build
   * and the text of the summary never takes the finger count of the first for all. */
  for (const Attachment &a : applied) {
    const bool mitten = a.fit.mitten || depth == HandDepth::Mitten;
    const int fingers = mitten ? 0 : int(a.fit.fingers.size());
    bool counted = false;
    for (RecognizedHand &entry : report) {
      if (!entry.separate && entry.fingers == fingers && entry.thumb == a.fit.has_thumb &&
          entry.mitten == mitten && entry.piece == ctx.piece_index)
      {
        entry.count++;
        counted = true;
        break;
      }
    }
    if (!counted) {
      RecognizedHand rh;
      rh.count = 1;
      rh.fingers = fingers;
      rh.thumb = a.fit.has_thumb;
      rh.mitten = mitten;
      rh.piece = ctx.piece_index;
      report.append(rh);
    }
  }
}

}  // namespace blender::ed::armature::from_mesh
