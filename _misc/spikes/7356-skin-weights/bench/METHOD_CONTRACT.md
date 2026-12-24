# The contract every weighting method follows (#7356)

A method is one Python file with one function:

```python
def compute_weights(mesh_obj, arm_obj, options=None) -> dict
```

- `mesh_obj` is a mesh object, or a **list** of mesh objects when a character is several pieces.
- `arm_obj` is an armature. Weight to its bones that have `use_deform`.
- On entry: object mode, meshes not parented, no vertex groups for the deform bones.
- The method creates one vertex group per deform bone, named like the bone (empty ones too), and adds
  one Armature modifier with Vertex Groups on and Bone Envelopes off.
- Everything else stays as it was: object transforms, parent, mesh data, bones, selection, mode.
- It returns a dict with at least `ok` (bool), `seconds` (float) and `message` (str), plus anything else.
- It must work in a headless session.

The bench loads the file by path, with the file's folder on `sys.path`. It builds the scene from
empty for every case, in its own process. Changes to the things listed above are written into the
result under `contract_problems` (envelope radii are listed separately: writing them is a design choice).

## Template

```python
"""<method name> (issue #7356). Must not move objects, edit meshes or change the selection."""
import time
import bpy

def compute_weights(mesh_obj, arm_obj, options=None):
    start = time.perf_counter()
    meshes = list(mesh_obj) if isinstance(mesh_obj, (list, tuple)) else [mesh_obj]
    bones = [b for b in arm_obj.data.bones if b.use_deform]
    for obj in meshes:
        groups = {b.name: obj.vertex_groups.new(name=b.name) for b in bones}
        to_world = obj.matrix_world
        for v in obj.data.vertices:
            p = to_world @ v.co
            nearest = min(bones, key=lambda b: (p - arm_obj.matrix_world @ ((b.head_local + b.tail_local) / 2)).length)
            groups[nearest.name].add([v.index], 1.0, 'REPLACE')
        mod = obj.modifiers.new("Armature", 'ARMATURE')
        mod.object, mod.use_vertex_groups, mod.use_bone_envelopes = arm_obj, True, False
    return {"ok": True, "seconds": time.perf_counter() - start, "message": "nearest bone centre"}
```

## Run it

```
python run_bench.py --method <path to method.py> --cases all --out results
python make_tables.py --results results --methods native_auto,native_envelope,<method> --ref native_auto
```

The method's name in folders and tables is its file name without `.py`, so two methods need two
different file names. `--options '{"key": 1}'` is passed to the function as `options`.
