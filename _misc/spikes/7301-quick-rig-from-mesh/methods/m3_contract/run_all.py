"""run_all.py - run m3_contract on the test meshes with default parameters (inside Bforartists, headless).

Usage:  bforartists -b -Y --factory-startup --python run_all.py -- [name ...] [--param key=value ...] [--tag tag]
Writes out/<name>.skel.json and merges the numbers into out/timing.json (per mesh: seconds per step, counts).
With --tag the files get the suffix .<tag> (used by the Detail comparison). Connected to: skeletonize.py,
run_scores.sh (scores), draw.py (pictures).
"""
import sys, os, json, time
import bpy
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import skeletonize as sk
MESHES = '" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig/meshes/out'
ALL = ["duck_rubber", "tree_bare", "tree_bare_shells", "tree_bare_dense", "tentacle", "snake_coiled", "tail_fluffy",
       "hose_loop", "octopus", "starfish", "glove_hand", "cactus", "teddy_biped", "balloon_dog", "flower_stalk",
       "lamp_desk", "scarf_ribbon", "duck_rubber_lowpoly", "tentacle_open", "robot_arm_blocks"]
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
params, tag, names = {}, '', []
i = 0
while i < len(args):
    if args[i] == '--param':
        k, v = args[i + 1].split('=')
        params[k] = float(v) if '.' in v or 'e' in v else int(v)
        i += 2
    elif args[i] == '--tag':
        tag = '.' + args[i + 1]
        i += 2
    else:
        names.append(args[i])
        i += 1
names = names or ALL
os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
tp = os.path.join(HERE, 'out', 'timing%s.json' % tag)
timing = json.load(open(tp)) if os.path.exists(tp) else {}
for name in names:
    bpy.ops.wm.open_mainfile(filepath='%s/%s.blend' % (MESHES, name))
    obs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    t0 = time.perf_counter()
    res = sk.skeletonize(obs, **params)
    wall = time.perf_counter() - t0
    g = {'name': name, 'nodes': res['nodes'], 'edges': res['edges']}
    json.dump(g, open(os.path.join(HERE, 'out', '%s%s.skel.json' % (name, tag)), 'w'))
    info = dict(res['info'])
    info['timing'] = res['timing']
    info['wall_s'] = wall
    timing[name] = info
    print(name, 'nodes', len(res['nodes']), 'time %.2f' % wall, res['timing'], res['info'])
json.dump(timing, open(tp, 'w'), indent=1)
