"""run_all.py - runs skeletonize() on the test meshes with ONE default parameter set, inside Bforartists (headless).

Usage (through run_bfa.sh):  run_all.py -- [--names a,b,c] [--out DIR] [--params '{"detail": 0.5}'] [--tag TAG]
Writes <out>/<name><tag>.skel.json and merges timing and statistics into <out>/timing<tag>.json.
Test meshes come from ../../meshes/out/<name>.blend (read only); object names from manifest.json.
"""
import sys, os, json, time
import bpy
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importlib
import skeletonize as sk
importlib.reload(sk)

def peak_mb():
    """peak working set of this process in MB (Windows); process-wide, so run one mesh per process to read it per mesh"""
    try:
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD), ('PeakWorkingSetSize', ctypes.c_size_t),
                        ('WorkingSetSize', ctypes.c_size_t), ('QuotaPeakPagedPoolUsage', ctypes.c_size_t),
                        ('QuotaPagedPoolUsage', ctypes.c_size_t), ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t),
                        ('QuotaNonPagedPoolUsage', ctypes.c_size_t), ('PagefileUsage', ctypes.c_size_t),
                        ('PeakPagefileUsage', ctypes.c_size_t)]
        pmc = PMC(); pmc.cb = ctypes.sizeof(PMC)
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = wintypes.HANDLE
        ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        ctypes.windll.psapi.GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
        return pmc.PeakWorkingSetSize / 1e6
    except Exception:
        return None


MESHES = os.path.normpath(os.path.join(HERE, '..', '..', 'meshes', 'out'))


def args():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    d = {'names': None, 'out': os.path.join(HERE, 'out'), 'params': {}, 'tag': ''}
    i = 0
    while i < len(a):
        if a[i] == '--names':
            d['names'] = a[i + 1].split(','); i += 2
        elif a[i] == '--out':
            d['out'] = a[i + 1]; i += 2
        elif a[i] == '--params':
            d['params'] = json.loads(a[i + 1]); i += 2
        elif a[i] == '--tag':
            d['tag'] = a[i + 1]; i += 2
        else:
            i += 1
    return d


def main():
    A = args()
    man = json.load(open(os.path.join(MESHES, 'manifest.json')))
    names = A['names'] or list(man.keys())
    os.makedirs(A['out'], exist_ok=True)
    tpath = os.path.join(A['out'], 'timing%s.json' % A['tag'])
    timing = json.load(open(tpath)) if os.path.exists(tpath) else {}
    for name in names:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(MESHES, name + '.blend'))
        objs = [bpy.data.objects[o] for o in man[name]['objects']]
        t = time.perf_counter()
        res = sk.skeletonize(objs, **A['params'])
        dt = time.perf_counter() - t
        meta = res.pop('meta', {})
        res['name'] = name
        json.dump(res, open(os.path.join(A['out'], '%s%s.skel.json' % (name, A['tag'])), 'w'))
        timing[name] = {'seconds': dt, 'nodes': len(res['nodes']), 'edges': len(res['edges']),
                        'timing': meta.get('timing'), 'stats': meta.get('stats'), 'peak_mb_process': peak_mb()}
        json.dump(timing, open(tpath, 'w'), indent=1, default=float)
        print('%-22s %7.2fs nodes %5d  h %.4f voxels %s skel_vox %s' % (
            name, dt, len(res['nodes']), meta['stats'].get('h', 0), meta['stats'].get('voxels'),
            meta['stats'].get('skeleton_voxels')), flush=True)


main()
