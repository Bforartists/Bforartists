import bpy
class PUPPET_OT_bake(bpy.types.Operator):
    bl_idname = "puppet.bake"; bl_label = "x"
    def execute(self, context):
        print("RV self.bl_idname =", repr(self.bl_idname), "| type idname via rna:", repr(self.bl_rna.identifier), "| compare to 'PUPPET_OT_bake':", self.bl_idname != "PUPPET_OT_bake")
        return {'FINISHED'}
bpy.utils.register_class(PUPPET_OT_bake)
bpy.ops.puppet.bake()
print("RV window manager windows headless:", len(bpy.context.window_manager.windows))
