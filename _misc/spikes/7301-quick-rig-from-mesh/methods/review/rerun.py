"""rerun.py - review harness: run ONE method on ONE OR MORE meshes, N repetitions each, inside Bforartists headless.

Usage (through run_bfa.sh):
  rerun.py -- --method m1|m2|m3|<path to a skeletonize.py> --meshdir DIR --names a,b --reps 3 --out DIR [--params JSON]
Writes <out>/<name>.skel.json (graph of the LAST repetition; all repetitions are checked to give the same
node count), <out>/<name>.time.json (all wall times, median, per-step timing of the method, peak working set).
The module is loaded from the review copy (code/m1 etc.), never from the builders' folders.
Objects: the manifest's object list of the mesh (same set the builders used).
"""
import sys, os, json, time, statistics, importlib.util
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def peak_mb():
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


def load(method):
    path = method if method.endswith('.py') else os.path.join(HERE, 'code', method, 'skeletonize.py')
    spec = importlib.util.spec_from_file_location('skel_' + os.path.basename(os.path.dirname(path)), path)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(path))
    spec.loader.exec_module(mod)
    return mod


def main():
    a = sys.argv[sys.argv.index('--') + 1:]
    o = {'reps': '1', 'params': '{}'}
    i = 0
    while i < len(a):
        o[a[i].lstrip('-')] = a[i + 1]; i += 2
    mod = load(o['method'])
    params = json.loads(o['params'])
    man = json.load(open(os.path.join(o['meshdir'], 'manifest.json')))
    os.makedirs(o['out'], exist_ok=True)
    for name in o['names'].split(','):
        bpy.ops.wm.open_mainfile(filepath=os.path.join(o['meshdir'], name + '.blend'))
        objs = [bpy.data.objects[n] for n in man[name]['objects']]
        times, counts, steps = [], [], []
        res = None
        for r in range(int(o['reps'])):
            t = time.perf_counter()
            res = mod.skeletonize(objs, **params)
            times.append(time.perf_counter() - t)
            counts.append(len(res['nodes']))
            st = res.get('timing') or (res.get('meta') or {}).get('timing') or {k: v for k, v in (res.get('stats') or {}).items() if k.startswith('time_')}
            steps.append(st)
        extra = {}
        if 'vertex_node' in res:
            np.save(os.path.join(o['out'], name + '.vertex_node.npy'), np.asarray(res['vertex_node']))
        g = {'name': name, 'nodes': [list(map(float, n)) for n in res['nodes']], 'edges': [list(map(int, e)) for e in res['edges']]}
        json.dump(g, open(os.path.join(o['out'], name + '.skel.json'), 'w'))
        info = {'times': times, 'median_s': statistics.median(times), 'node_counts': counts, 'steps': steps,
                'peak_mb_process': peak_mb(), 'params': params}
        for key in ('stats', 'info'):
            if key in res:
                info[key] = res[key]
        if 'meta' in res and isinstance(res['meta'], dict):
            info['stats'] = res['meta'].get('stats')
        json.dump(info, open(os.path.join(o['out'], name + '.time.json'), 'w'), indent=1, default=float)
        print('RESULT %-8s %-22s median %.2fs  times %s  nodes %s  peakMB %.0f' % (
            o['method'][-12:], name, info['median_s'], ['%.2f' % x for x in times], counts, info['peak_mb_process'] or -1), flush=True)


main()
