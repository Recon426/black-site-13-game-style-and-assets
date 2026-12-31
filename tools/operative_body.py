"""The operative's body, only used to fit the clothes on: MakeHuman's CC0 base mesh shaped into an athletic man.
MH=<folder with base.obj, default.mhskel, default_weights.mhw and the .target files> python3 tools/operative_body.py  ->  tools/operative_source/body.npz (metres, +Z up, facing -Y)"""
import json, os, sys, re
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); M = os.environ['MH'] + '/'; V = []; F = []; G = {}; g = ''
for l in open(M + 'base.obj'):
    if l.startswith('v '): V.append([float(x) for x in l.split()[1:4]])
    elif l.startswith('g '): g = l.split()[1]
    elif l.startswith('f '): f = [int(x.split('/')[0]) - 1 for x in l.split()[1:]]; G.setdefault(g, []).append(f)
V = np.array(V); print(len(V), {k: len(v) for k, v in G.items() if not k.startswith('joint')})
for name, w in (('caucasian-male-young', 1.), ('universal-male-young-averagemuscle-averageweight', .45), ('universal-male-young-maxmuscle-averageweight', .55), ('male-young-averagemuscle-averageweight-idealproportions', .8), ('male-young-averagemuscle-averageweight-maxheight', .18)):
    for l in open(M + name + '.target'):
        q = l.split()
        if len(q) == 4 and q[0].isdigit(): V[int(q[0])] += w * np.array([float(x) for x in q[1:]])
V = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1); used = np.unique([i for f in G['body'] for i in f]); H = 1.79; z = V[used, 2]; k = H / (z.max() - z.min()); V = (V - [0, 0, z.min()]) * k
sk = json.load(open(M + 'default.mhskel')); J = {n: V[i].mean(0) for n, i in sk['joints'].items()}
def group(n):
    s = '.L' if n.endswith('.L') else '.R'; b = n[:-2] if n[-2:] in ('.L', '.R') else n
    if re.match('finger1-', b): return None if 0 else 'DEF-thumb.0' + b[-1] + s
    if re.match('finger|metacarpal|wrist', b): return 'DEF-hand' + s
    for a, r in (('upperarm', 'upper_arm'), ('lowerarm', 'forearm'), ('clavicle', 'shoulder'), ('shoulder', 'shoulder'), ('upperleg', 'thigh'), ('lowerleg', 'shin'), ('foot', 'foot'), ('toe', 'toe')):
        if b.startswith(a): return f'DEF-{r}{s}'
    if b in ('root', 'pelvis'): return 'DEF-hips'
    if b.startswith('breast'): return 'DEF-spine.003'
    if b.startswith('spine'): return {'5': 'DEF-spine.001', '4': 'DEF-spine.001', '3': 'DEF-spine.002', '2': 'DEF-spine.003', '1': 'DEF-spine.003'}[b[-1]]
    return 'DEF-neck' if b.startswith('neck') else 'DEF-head'
W = {}
for n, ws in json.load(open(M + 'default_weights.mhw'))['weights'].items():
    a = W.setdefault(group(n), np.zeros(len(V)))
    for i, w in ws: a[i] += w
names = sorted(W); W = np.stack([W[n] for n in names], 1); m = np.zeros(len(V), int); m[used] = np.arange(len(used)); T = np.array([t for f in G['body'] for t in ([f[0], f[1], f[2]], [f[0], f[2], f[3]])[:len(f) - 2]])
JN = {'hips': 'spine05____head', 'neck': 'neck01____head', 'head': 'head____head', 'headtop': 'head____tail', **{f'{a}.{s}': f'{b}.{s}____head' for s in 'LR' for a, b in (('shoulder', 'clavicle'), ('upper_arm', 'upperarm01'), ('forearm', 'lowerarm01'), ('hand', 'wrist'), ('thigh', 'upperleg01'), ('shin', 'lowerleg01'), ('foot', 'foot'), ('toe', 'toe1-1'))}}
print({a: J[b].round(3).tolist() for a, b in JN.items() if not a.endswith('.R')}); W = W[used]; W /= W.sum(1, keepdims=True)
np.savez_compressed(HERE + '/operative_source/body.npz', V=V[used].astype(np.float32), T=m[T].astype(np.int32), W=W.astype(np.float32), names=np.array(names), **{'J_' + a: J[b].astype(np.float32) for a, b in JN.items()})
