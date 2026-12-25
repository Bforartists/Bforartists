# Weights Test (issue #7356): colour the compare copies by their difference from today, or by points to repaint.
# Must never: paint on the artist's own meshes (only compare copies get the colour attribute).
import bpy
import numpy as np

from . import common as C

ATTRIBUTE = "weights_test"
GREY, YELLOW, RED, MAGENTA = (0.55, 0.55, 0.55), (1.0, 0.75, 0.0), (0.85, 0.02, 0.02), (0.8, 0.0, 0.8)
_shading = {}


def dense(obj, names):
    index = {g.index: names.index(g.name) for g in obj.vertex_groups if g.name in names}
    w = np.zeros((len(obj.data.vertices), len(names)), np.float32)
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group in index:
                w[v.index, index[g.group]] = g.weight
    return w


def _paint(obj, colors):
    me = obj.data
    attr = me.color_attributes.get(ATTRIBUTE) or me.color_attributes.new(ATTRIBUTE, 'FLOAT_COLOR', 'POINT')
    flat = np.ones((len(me.vertices), 4), np.float32)
    flat[:, :3] = colors
    attr.data.foreach_set("color", flat.ravel())
    me.color_attributes.active_color = attr
    me.update()


def _spaces():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                yield area.spaces.active


def colour_shading(context):
    for space in _spaces():
        key = space.as_pointer()
        _shading.setdefault(key, (space.shading.type, space.shading.color_type))
        space.shading.type, space.shading.color_type = 'SOLID', 'VERTEX'


def normal_shading(context):
    for space in _spaces():
        old = _shading.pop(space.as_pointer(), None)
        if old:
            space.shading.type, space.shading.color_type = old


def _by_method():
    from .compare import copies
    out = {}
    for o in copies():
        if "wtest_method" in o:
            out.setdefault(o["wtest_method"], []).append(o)
    return out


def _reference_weights(context, names, sources, arm):
    """Today's weights for the same meshes, on throwaway copies weighed at the origin."""
    from . import compare
    col = bpy.data.collections[compare.COLLECTION]
    made, _ = compare.weigh_copies(context, C.reference(), sources, arm, col, True, "reference")
    out = {o["wtest_source"]: dense(o, names) for o in made}
    meshes = [o.data for o in made]
    bpy.data.batch_remove(made)
    bpy.data.batch_remove([m for m in meshes if m.users == 0])
    return out


class WTEST_OT_difference(bpy.types.Operator):
    bl_idname = "wtest.difference"
    bl_label = "Colour Differences from Today"
    bl_description = ("Colour every compare copy by how much its weights differ from today's method: grey the same, "
                      "yellow a quarter, red half or more of the weight on other bones, pink no weight")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        groups = _by_method()
        arm = C.target_arm(context)
        if not groups or arm is None:
            self.report({'ERROR'}, "Make compare copies first")
            return {'CANCELLED'}
        names = C.deform_names(arm)
        first = next(iter(groups.values()))
        sources = [bpy.data.objects.get(o["wtest_source"]) for o in first]
        if None in sources:
            self.report({'ERROR'}, "The original meshes are gone; compare again")
            return {'CANCELLED'}
        with C.object_mode(context):
            ref = _reference_weights(context, names, sources, arm)
        lines = []
        for method, objs in groups.items():
            over = total = 0
            for o in objs:
                w, base = dense(o, names), ref[o["wtest_source"]]
                norm = lambda a: a / np.maximum(a.sum(1, keepdims=True), 1e-6)
                diff = 0.5 * np.abs(norm(w) - norm(base)).sum(1)
                stops = np.array([0.0, 0.25, 0.5])
                ramp = np.array([GREY, YELLOW, RED])
                colors = np.stack([np.interp(diff, stops, ramp[:, k]) for k in range(3)], 1)
                colors[w.sum(1) < 0.5] = MAGENTA
                _paint(o, colors)
                over += int((diff > 0.1).sum())
                total += len(diff)
            lines.append("%s: %.0f%% differ" % (C.method(method)["short"], 100.0 * over / max(total, 1)))
        C.last["difference"] = lines
        C.last.pop("repaint", None)
        colour_shading(context)
        self.report({'INFO'}, ", ".join(lines))
        return {'FINISHED'}


def repaint_mask(obj, arm):
    """The bench's "points to repaint": no weight, on an unrelated part, on a wrong segment, or a hard border.
    Needs the test skeletons' bone names, because the body parts are read from them."""
    b = C.bench()
    from .posing import bone_list, kind_of
    bones = bone_list(arm)
    kind = kind_of(arm)
    if kind is None:
        return None
    mw = obj.matrix_world
    co = np.array([mw @ v.co for v in obj.data.vertices], np.float64)
    faces = [list(p.vertices) for p in obj.data.polygons]
    edges = b["cases"].edges_of(faces)
    home, names = b["parts"].label(co, edges, bones, kind)
    allowed, radius = b["parts"].allowed_parts(co, faces, home, names, bones, kind)
    w = dense(obj, [x["name"] for x in bones])
    X = b["extra"]
    _, unrelated, ok = X.split_wrong(w, bones, names, home, allowed, kind)
    segment, limb = X.wrong_segment(co, w, bones, names, home, kind, radius)
    hard = X.hard_borders(w, edges, bones, 0.9)[1]
    return ~ok | (unrelated > 0.1) | (limb & (segment > 0.1)) | hard


class WTEST_OT_repaint(bpy.types.Operator):
    bl_idname = "wtest.repaint"
    bl_label = "Colour Points to Repaint"
    bl_description = ("Colour red the points the test bench would call wrong on every compare copy. A rough guide "
                      "from the skeleton, not a judgement. Needs the test skeletons' bone names")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        groups = _by_method()
        arm = C.target_arm(context)
        if not groups or arm is None:
            self.report({'ERROR'}, "Make compare copies first")
            return {'CANCELLED'}
        from .posing import kind_of
        if kind_of(arm) not in ("biped", "hand", "quad", "wing"):
            self.report({'ERROR'}, "This needs the test skeletons' bone names (DEF-...)")
            return {'CANCELLED'}
        lines = []
        with C.object_mode(context):
            for method, objs in groups.items():
                bad = total = 0
                for o in objs:
                    mask = repaint_mask(o, arm)
                    _paint(o, np.where(mask[:, None], np.array(RED), np.array(GREY)))
                    bad += int(mask.sum())
                    total += len(mask)
                lines.append("%s: %.0f%% to repaint" % (C.method(method)["short"], 100.0 * bad / max(total, 1)))
        C.last["repaint"] = lines
        C.last.pop("difference", None)
        colour_shading(context)
        self.report({'INFO'}, ", ".join(lines))
        return {'FINISHED'}


class WTEST_OT_normal_shading(bpy.types.Operator):
    bl_idname = "wtest.normal_shading"
    bl_label = "Normal Colours"
    bl_description = "Show the viewport colours as they were before"

    def execute(self, context):
        normal_shading(context)
        return {'FINISHED'}


_CLASSES = (WTEST_OT_difference, WTEST_OT_repaint, WTEST_OT_normal_shading)


def register():
    for c in _CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(_CLASSES):
        bpy.utils.unregister_class(c)
    _shading.clear()
