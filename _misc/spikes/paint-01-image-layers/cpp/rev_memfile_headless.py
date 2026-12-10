# Headless (-b) probe of memfile undo vs generated layer pixels written from Python (what the second reviewer did).
import bpy, numpy as np
def px(i):
    p = np.empty(i.size[0]*i.size[1]*4, np.float32); i.pixels.foreach_get(p); return p.reshape(-1, 4)
ob = bpy.data.objects.new("Cube", None); bpy.context.scene.collection.objects.link(ob)
def trial(tag, use_update, packed, new_image):
    n = "t_" + tag
    im = bpy.data.images.new(n, 32, 32, alpha=True)
    im.pixels.foreach_set(np.tile([0.1, 0.7, 0.3, 1.0], 32*32).astype(np.float32))
    if use_update: im.update()
    if packed: im.pack()
    bpy.ops.ed.undo_push(message="a-" + tag)
    bpy.data.objects["Cube"].location.x += 1
    if new_image: bpy.data.images.new("extra_" + n, 4, 4)
    bpy.ops.ed.undo_push(message="b-" + tag)
    bpy.ops.ed.undo()
    im = bpy.data.images[n]
    ok = np.abs(px(im)[0] - [0.1, 0.7, 0.3, 1.0]).max() < 0.01
    print("RESULT headless %-34s update=%s packed=%s newimage=%s -> pixels %s %s" % (tag, use_update, packed, new_image, "kept" if ok else "LOST", np.round(px(im)[0], 2).tolist()))
    bpy.ops.ed.redo()
for i, (u, p, nw) in enumerate([(False, False, False), (True, False, False), (False, False, True), (True, False, True), (False, True, False), (True, True, False), (True, True, True)]):
    trial("c%d" % i, u, p, nw)
# Undo past the step that CREATED the image, then redo: the datablock is re-read as a new ID.
for tag, packed in (("created_unpacked", False), ("created_packed", True)):
    bpy.ops.ed.undo_push(message="before-" + tag)
    im = bpy.data.images.new(tag, 32, 32, alpha=True)
    im.pixels.foreach_set(np.tile([0.1, 0.7, 0.3, 1.0], 32*32).astype(np.float32)); im.update()
    if packed: im.pack()
    bpy.ops.ed.undo_push(message="create-" + tag)
    bpy.data.objects["Cube"].location.x += 1
    bpy.ops.ed.undo_push(message="move-" + tag)
    bpy.ops.ed.undo(); bpy.ops.ed.undo()
    gone = tag not in bpy.data.images
    bpy.ops.ed.redo(); bpy.ops.ed.redo()
    im = bpy.data.images[tag]
    print("RESULT headless undo past creation (%s): image removed by undo=%s; after redo pixel=%s -> %s" % (tag, gone, np.round(px(im)[0], 2).tolist(), "kept" if np.abs(px(im)[0] - [0.1, 0.7, 0.3, 1.0]).max() < 0.01 else "LOST"))
