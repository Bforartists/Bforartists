/* SPDX-FileCopyrightText: 2026 Blender Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup RNA
 */

#include "RNA_builder.hh"
#include "RNA_define.hh"
#include "RNA_enum_types.hh"

#include "WM_types.hh"

#include "rna_internal.hh"
#include "rna_nodetree_common.hh"

#ifndef RNA_RUNTIME

namespace blender {

static void def_texture(BlenderRNA * /*brna*/, rna::StructBuilder srna)
{
  srna.add_pointer("texture")
      .sdna("id")
      .struct_type("Texture")
      .editable()
      .overridable_library()
      .label("Texture")
      .update(NC_NODE | NA_EDITED, "rna_Node_update_relations");

  srna.add_int("node_output")
      .sdna("custom1")
      .label("Node Output")
      .description("For node-based textures, which output node to use")
      .update(NC_NODE | NA_EDITED, "rna_Node_update");
}

static void def_tex_combsep_color(BlenderRNA * /*brna*/, rna::StructBuilder srna)
{
  srna.add_enum("mode")
      .sdna("custom1")
      .items(rna_enum_node_combsep_color_items)
      .label("Mode")
      .description("Mode of color processing")
      .update(NC_NODE | NA_EDITED, "rna_Node_socket_update");
}

static void def_tex_output(BlenderRNA * /*brna*/, rna::StructBuilder srna)
{
  srna.sdna_from("TexNodeOutput", "storage");

  srna.add_string("filepath")
      .sdna("name")
      .label("Output Name")
      .update(NC_NODE | NA_EDITED, "rna_Node_update");
}

static void def_tex_image(BlenderRNA * /*brna*/, rna::StructBuilder srna)
{
  srna.add_pointer("image")
      .sdna("id")
      .struct_type("Image")
      .editable()
      .overridable_library()
      .label("Image")
      .update(NC_NODE | NA_EDITED, "rna_Node_update")
      .funcs(nullptr, nullptr, nullptr, "rna_Image_no_renderresult_or_viewer_poll");

  srna.add_pointer("image_user")
      .sdna("storage")
      .struct_type("ImageUser")
      .label("Image User")
      .description("Parameters defining the image duration, offset and related settings")
      .update(NC_NODE | NA_EDITED, "rna_Node_update");
}

static void def_tex_bricks(BlenderRNA * /*brna*/, rna::StructBuilder srna)
{
  srna.add_float("offset")
      .sdna("custom3")
      .range(0.0f, 1.0f)
      .default_value(0.5f)
      .label("Offset Amount")
      .description("Determines the brick offset of the various rows")
      .update(NC_NODE | NA_EDITED, "rna_Node_update");

  srna.add_int("offset_frequency")
      .sdna("custom1")
      .range(2, 99)
      .label("Offset Frequency")
      .description("Offset every N rows")
      .update(NC_NODE | NA_EDITED, "rna_Node_update");

  srna.add_float("squash")
      .sdna("custom4")
      .range(0.0f, 99.0f)
      .default_value(1.0f)
      .label("Squash Amount")
      .description(
          "Factor to adjust the brick's width for particular rows determined by the Offset "
          "Frequency")
      .update(NC_NODE | NA_EDITED, "rna_Node_update");

  srna.add_int("squash_frequency")
      .sdna("custom2")
      .range(2, 99)
      .label("Squash Frequency")
      .description("Squash every N rows")
      .update(NC_NODE | NA_EDITED, "rna_Node_update");
}

void RNA_def_nodes_texture(BlenderRNA *brna)
{
  /* BFA - override node type icons: Blender's helper plus an icon argument, the icon is always
   * set so nodes without a BFA icon show none. */
  const auto define = [&](const char *base_name,
                          const char *struct_name,
                          void (*func)(BlenderRNA *, rna::StructBuilder) = nullptr,
                          const int ui_icon = ICON_NONE) {
    rna::StructBuilder srna = define_specific_node(brna, struct_name, base_name);
    if (func) {
      func(brna, srna);
    }
    srna.icon(ui_icon);
  };

  /* clang-format off */

  define("TextureNode", "TextureNodeAt", nullptr, ICON_NODE_TEXCOORDINATE);
  define("TextureNode", "TextureNodeBricks", def_tex_bricks, ICON_NODE_BRICK);
  define("TextureNode", "TextureNodeChecker", nullptr, ICON_NODE_CHECKER);
  define("TextureNode", "TextureNodeCombineColor", def_tex_combsep_color, ICON_COMBINE_COLOR);
  define("TextureNode", "TextureNodeCompose", nullptr, ICON_NODE_COMBINERGB);
  define("TextureNode", "TextureNodeCoordinates", nullptr, ICON_NODE_TEXCOORDINATE);
  define("TextureNode", "TextureNodeCurveRGB", def_rgb_curve, ICON_NODE_RGBCURVE);
  define("TextureNode", "TextureNodeCurveTime", def_time, ICON_NODE_CURVE_TIME);
  define("TextureNode", "TextureNodeDecompose", nullptr, ICON_NODE_SEPARATERGB);
  define("TextureNode", "TextureNodeDistance", nullptr, ICON_DRIVER_DISTANCE);
  define("TextureNode", "TextureNodeHueSaturation", nullptr, ICON_NODE_HUESATURATION);
  define("TextureNode", "TextureNodeImage", def_tex_image, ICON_FILE_IMAGE);
  define("TextureNode", "TextureNodeInvert", nullptr, ICON_NODE_INVERT);
  define("TextureNode", "TextureNodeMath", def_math, ICON_NODE_MATH);
  define("TextureNode", "TextureNodeMixRGB", def_mix_rgb, ICON_NODE_MIXRGB);
  define("TextureNode", "TextureNodeOutput", def_tex_output, ICON_NODE_OUTPUT);
  define("TextureNode", "TextureNodeRGBToBW", nullptr, ICON_NODE_RGBTOBW);
  define("TextureNode", "TextureNodeRotate", nullptr, ICON_TRANSFORM_ROTATE);
  define("TextureNode", "TextureNodeScale", nullptr, ICON_TRANSFORM_SCALE);
  define("TextureNode", "TextureNodeSeparateColor", def_tex_combsep_color, ICON_SEPARATE_COLOR);
  define("TextureNode", "TextureNodeTexBlend", nullptr, ICON_NODE_MIXSHADER);
  define("TextureNode", "TextureNodeTexClouds", nullptr, ICON_NOISE_TEX);
  define("TextureNode", "TextureNodeTexDistNoise", nullptr, ICON_NODE_WHITE_NOISE);
  define("TextureNode", "TextureNodeTexMagic", nullptr, ICON_MAGIC_TEX);
  define("TextureNode", "TextureNodeTexMarble", nullptr, ICON_NONE); /*BFA - WIP*/
  define("TextureNode", "TextureNodeTexMusgrave", nullptr, ICON_NONE); /*BFA - WIP*/
  define("TextureNode", "TextureNodeTexNoise", nullptr, ICON_NOISE_TEX);
  define("TextureNode", "TextureNodeTexStucci", nullptr, ICON_NONE); /*BFA - WIP*/
  define("TextureNode", "TextureNodeTexture", def_texture, ICON_TEXTURE);
  define("TextureNode", "TextureNodeTexVoronoi", nullptr, ICON_VORONI_TEX);
  define("TextureNode", "TextureNodeTexWood", nullptr, ICON_NONE); /*BFA - WIP*/
  define("TextureNode", "TextureNodeTranslate", nullptr, ICON_TRANSFORM_MOVE);
  define("TextureNode", "TextureNodeValToNor", nullptr, ICON_NODE_NORMALMAP);
  define("TextureNode", "TextureNodeValToRGB", def_colorramp, ICON_NODE_COLORRAMP);
  define("TextureNode", "TextureNodeViewer", nullptr, ICON_NODE_VIEWER);
  define("TextureNode", "TextureNodeGroup", def_group, ICON_NONE); /* bfa - don't need 2 nodegroups icons */

  /* clang-format on */
}

}  // namespace blender

#endif
