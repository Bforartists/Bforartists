/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edanimation
 *
 * BFA - Motion View: what the motion cache never evaluates. BFA-only.
 *
 * Purpose
 * -------
 * The motion cache evaluates private depsgraphs at frames other than the user's. Two kinds of data
 * cannot be evaluated that way without changing Blender's evaluation code, which BFA does not do:
 *
 * - Simulation state. Point caches and simulation data are shared between the original object
 *   and every evaluated copy of it, so a private graph would reset or write the user's caches
 *   (cloth, soft body, particles, rigid body, fluid, dynamic paint, ocean cache, geometry nodes
 *   simulation and bake).
 * - The user's scene frame. The Build modifier and geometry nodes that read the scene time take it
 *   from the input scene, so every frame of a private graph would look like the playhead frame.
 *
 * So the rule is applied here, at editor level: the graph is built (building does not evaluate),
 * every object in it is classified from its ORIGINAL data, and the cache only evaluates a graph
 * that holds none of these. anim_motion_cache.cc leaves out the meshes that bring such an object
 * in, or reports the subject as not cacheable. The inspection runs after every build and again
 * before every batch of evaluations, so an edit that adds such data without changing relations is
 * seen as well.
 *
 * The rigid body world is the one exception to "inspect after building": a scene with a rigid body
 * world gets its simulation operations (and all its members) into every graph of that scene,
 * whatever the graph was built from. It is therefore hidden from the graph builder for the
 * duration of the build (#RigidBodyWorldHidden). Objects that are part of it are still classified,
 * so one the subject depends on still makes it not cacheable.
 *
 * The scene also adds its camera and the marker cameras to every graph. If one of them brings in
 * an object that must not be evaluated, and nothing the cache evaluates depends on the camera, the
 * graph is built again with that camera hidden in the same way (#SceneCamerasHidden). This is only
 * done when needed: a graph without such an object is built with the scene as it is.
 *
 * Known limits (not detected)
 * ---------------------------
 * - Python drivers or frame change handlers that read `bpy.context.scene.frame_current`.
 * - A new way to read the input scene's frame or to store state added upstream. When merging
 *   Blender, check new users of `DEG_get_input_scene()` and of `PointCache`.
 *
 * Threading: main thread only. Nothing here keeps state between calls.
 */

#include <cstdlib>
#include <cstring>
#include <optional>

#include "BLI_listbase.hh"

#include "DNA_action_types.h"
#include "DNA_constraint_types.h"
#include "DNA_layer_types.h"
#include "DNA_modifier_types.h"
#include "DNA_node_tree_interface_types.h"
#include "DNA_node_types.h"
#include "DNA_object_types.h"
#include "DNA_rigidbody_types.h"
#include "DNA_scene_types.h"

#include "BKE_collection.hh"
#include "BKE_node.hh"
#include "BKE_node_runtime.hh"
#include "BKE_pointcache.h"

#include "NOD_node_declaration.hh"

#include "DEG_depsgraph_query.hh"

#include "SEQ_prefetch.hh"

#include "anim_motion_cache_intern.hh"

namespace blender::ed::motion_cache {

bool test_switch(const char *name)
{
#ifdef WITH_BFA_MOTION_VIEW_TESTS
  const char *value = getenv(name);
  return value && value[0] == '1';
#else
  UNUSED_VARS(name);
  return false;
#endif
}

/** Results per node tree, so a group used many times is walked once. */
using NodeTreeMemo = Map<const bNodeTree *, std::optional<ExclusionReason>>;

/** Does the tree (or a group in it) read the user's scene frame or hold simulation state? */
static std::optional<ExclusionReason> node_tree_reason(const bNodeTree &tree, NodeTreeMemo &memo)
{
  if (const std::optional<ExclusionReason> *known = memo.lookup_ptr(&tree)) {
    return *known;
  }
  /* Entered before recursing, so a (broken) recursive group cannot loop. */
  memo.add(&tree, std::nullopt);
  tree.ensure_topology_cache();

  std::optional<ExclusionReason> found;
  for (const bNode *node : tree.all_nodes()) {
    if (node->is_muted()) {
      continue;
    }
    const StringRef idname = node->idname;
    if (idname == "GeometryNodeInputSceneTime") {
      found = ExclusionReason::SceneTime;
    }
    else if (ELEM(idname,
                  "GeometryNodeSimulationInput",
                  "GeometryNodeSimulationOutput",
                  "GeometryNodeBake"))
    {
      found = ExclusionReason::SimulationNodes;
    }
    else if (node->is_group()) {
      if (node->id) {
        found = node_tree_reason(*reinterpret_cast<const bNodeTree *>(node->id), memo);
      }
    }
    if (!found) {
      /* Sockets that read the scene frame by themselves while nothing is connected. */
      for (const bNodeSocket &socket : node->inputs) {
        if (!socket.is_logically_linked() && socket.runtime->declaration &&
            socket.runtime->declaration->default_input_type == NODE_DEFAULT_INPUT_SCENE_FRAME)
        {
          found = ExclusionReason::SceneTime;
          break;
        }
      }
    }
    if (found) {
      break;
    }
  }
  memo.add_overwrite(&tree, found);
  return found;
}

static bool in_rigid_body_world(const Scene &scene, Object &ob)
{
  for (const Scene *sce = &scene; sce; sce = sce->set) {
    const RigidBodyWorld *rbw = sce->rigidbody_world;
    if (!rbw) {
      continue;
    }
    if ((rbw->group && BKE_collection_has_object_recursive(rbw->group, &ob)) ||
        (rbw->constraints && BKE_collection_has_object_recursive(rbw->constraints, &ob)))
    {
      return true;
    }
  }
  return false;
}

static bool object_reason(Scene &scene, Object &ob, NodeTreeMemo &memo, ExclusionReason &r_reason)
{
  auto found = [&](const ExclusionReason reason) {
    r_reason = reason;
    return true;
  };

  if (ob.rigidbody_object || ob.rigidbody_constraint || in_rigid_body_world(scene, ob)) {
    return found(ExclusionReason::RigidBody);
  }
  if (ob.soft) {
    return found(ExclusionReason::SoftBody);
  }
  /* The simulation mode of iTaSC continues from the last evaluated frame, and the cache evaluates
   * frames nearest to the center first. */
  if (ob.pose && ob.pose->iksolver == IKSOLVER_ITASC && ob.pose->ikparam &&
      (static_cast<const bItasc *>(ob.pose->ikparam)->flag & ITASC_SIMULATION))
  {
    for (const bPoseChannel &pchan : ob.pose->chanbase) {
      for (const bConstraint &con : pchan.constraints) {
        if (con.type == CONSTRAINT_TYPE_KINEMATIC) {
          return found(ExclusionReason::IkSimulation);
        }
      }
    }
  }
  if (!BLI_listbase_is_empty(&ob.particlesystem)) {
    return found(ExclusionReason::Particles);
  }
  /* Modifiers count whether or not they are enabled: the point cache reset covers disabled ones,
   * and enabling can be animated. */
  for (const ModifierData &md : ob.modifiers) {
    switch (md.type) {
      case eModifierType_Cloth:
        return found(ExclusionReason::Cloth);
      case eModifierType_Softbody:
        return found(ExclusionReason::SoftBody);
      case eModifierType_ParticleSystem:
        return found(ExclusionReason::Particles);
      case eModifierType_Fluid:
        return found(ExclusionReason::Fluid);
      case eModifierType_DynamicPaint:
        return found(ExclusionReason::DynamicPaint);
      case eModifierType_Ocean:
        if (reinterpret_cast<const OceanModifierData &>(md).cached) {
          return found(ExclusionReason::OceanCache);
        }
        break;
      case eModifierType_Build:
        return found(ExclusionReason::BuildModifier);
      case eModifierType_Nodes: {
        const NodesModifierData &nmd = reinterpret_cast<const NodesModifierData &>(md);
        if (nmd.node_group) {
          if (const std::optional<ExclusionReason> reason = node_tree_reason(*nmd.node_group,
                                                                             memo))
          {
            return found(*reason);
          }
        }
        break;
      }
      default:
        break;
    }
  }
  /* Whatever else owns a point cache. */
  if (BKE_ptcache_object_has(&scene, &ob, 0)) {
    return found(ExclusionReason::PointCache);
  }
  return false;
}

bool object_exclusion_reason(const Scene &scene, Object &ob, ExclusionReason &r_reason)
{
  if (test_switch("BFA_MC_EXCLUSION_OFF")) {
    return false;
  }
  NodeTreeMemo memo;
  return object_reason(const_cast<Scene &>(scene), ob, memo, r_reason);
}

Vector<Offender> graph_offenders(const Depsgraph *graph, const Scene &scene)
{
  Vector<Offender> offenders;
  if (test_switch("BFA_MC_EXCLUSION_OFF")) {
    return offenders;
  }
  NodeTreeMemo memo;
  DEG_foreach_ID(graph, [&](ID *id) {
    if (GS(id->name) != ID_OB) {
      return;
    }
    Object &ob = *reinterpret_cast<Object *>(id);
    ExclusionReason reason;
    if (object_reason(const_cast<Scene &>(scene), ob, memo, reason)) {
      offenders.append({id, id->name + 2, reason});
    }
  });
  return offenders;
}

bool scene_has_rigid_body_world(const Scene &scene)
{
  for (const Scene *sce = &scene; sce; sce = sce->set) {
    if (sce->rigidbody_world) {
      return true;
    }
  }
  return false;
}

RigidBodyWorldHidden::RigidBodyWorldHidden(Scene &scene)
{
  if (test_switch("BFA_MC_EXCLUSION_OFF")) {
    return;
  }
  /* The sequencer prefetch is a thread of its own, not a window manager job, and copies original
   * scenes when it evaluates its graph: it must not run while the pointer is null. */
  if (scene_has_rigid_body_world(scene)) {
    seq::prefetch_stop_all();
  }
  for (Scene *sce = &scene; sce; sce = sce->set) {
    if (sce->rigidbody_world) {
      hidden_.append({sce, sce->rigidbody_world});
      sce->rigidbody_world = nullptr;
    }
  }
}

RigidBodyWorldHidden::~RigidBodyWorldHidden()
{
  for (const std::pair<Scene *, RigidBodyWorld *> &item : hidden_) {
    item.first->rigidbody_world = item.second;
  }
}

Vector<Object **> scene_cameras_not_in(Scene &scene, const Set<const ID *> &needed)
{
  Vector<Object **> cameras;
  auto add = [&](Object *&camera) {
    if (camera && !needed.contains(&camera->id)) {
      cameras.append(&camera);
    }
  };
  for (Scene *sce = &scene; sce; sce = sce->set) {
    add(sce->camera);
    for (TimeMarker &marker : sce->markers) {
      add(marker.camera);
    }
  }
  return cameras;
}

SceneCamerasHidden::SceneCamerasHidden(const Span<Object **> cameras)
{
  /* The prefetch thread copies original scenes, see #RigidBodyWorldHidden. */
  if (!cameras.is_empty()) {
    seq::prefetch_stop_all();
  }
  for (Object **camera : cameras) {
    hidden_.append({camera, *camera});
    *camera = nullptr;
  }
}

SceneCamerasHidden::~SceneCamerasHidden()
{
  for (const std::pair<Object **, Object *> &item : hidden_) {
    *item.first = item.second;
  }
}

}  // namespace blender::ed::motion_cache
