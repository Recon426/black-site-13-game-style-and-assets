"""Meshes and bakes the operative's gear (shapes: operative_gear.py):  python3 tools/build_gear.py [mesh [part ...] | cloth | vest | hard]   (no argument: everything)
mesh -> cached game meshes; then one run per texture sheet -> tools/operative_source/<part>.npz and <sheet>*.jpg"""
import multiprocessing as mp, os, sys, time, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import operative_gear as G
from soft_kit import *
from operative_fit import CACHE, dist
OUT = os.environ.get('OUT') or HERE + '/operative_source/'; SIZE = int(os.environ.get('SIZE', 2048)); COARSE = float(os.environ.get('COARSE', 1)); t0 = time.time(); say = lambda *a: print(f'{time.time() - t0:5.0f}s', *a, flush=True)
def mesh(name):
    from skimage.measure import marching_cubes; import fast_simplification as fs; f, lo, hi, want, _, h, _ = G.PARTS[name]; h *= COARSE; lo, hi = np.array(lo, float), np.array(hi, float); ax = [np.arange(a, b + h, h, f32) for a, b in zip(lo, hi)]; g = np.empty([len(a) for a in ax], f32); yz = np.stack(np.meshgrid(ax[1], ax[2], indexing='ij'), -1).reshape(-1, 2); step = max(1, 600000 // len(yz))
    for i in range(0, len(ax[0]), step): xs = ax[0][i:i + step]; p = np.empty((len(xs) * len(yz), 3), f32); p[:, 0] = np.repeat(xs, len(yz)); p[:, 1:] = np.tile(yz, (len(xs), 1)); g[i:i + step] = f(p).reshape(len(xs), len(ax[1]), len(ax[2]))
    v, t, _, _ = marching_cubes(g, 0, spacing=(h,) * 3); v += lo; 
    if np.einsum('ij,ij->', v[t[:, 0]] - v.mean(0), np.cross(v[t[:, 1]] - v.mean(0), v[t[:, 2]] - v.mean(0))) < 0: t = t[:, ::-1]
    # drop crumbs
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components; e = np.concatenate([t[:, :2], t[:, 1:]]); _, l = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(v), len(v))), directed=False); c = np.bincount(l); t = t[c[l[t[:, 0]]] > 150]; u = np.unique(t); m = np.zeros(len(v), int); m[u] = np.arange(len(u)); v, t = v[u], m[t]; n = len(t)
    v = v.astype(f32)
    if name in ('jacket', 'hood', 'boot'): v, t = fs.simplify(v, t.astype(np.int32), target_count=int(want * 3.5), agg=3)
    else:                                                # what lies inside the body is never seen; this simplifier would crowd its triangles along the cut, so Blender's does all of it
        if len(t) > 120000: v, t = fs.simplify(v, t.astype(np.int32), target_count=100000, agg=2)
        t, (v,), _ = clip(t, G.around(v)[0] + 5 if name in G.ONSLEEVE else dist(v, 9) - 2., v)
    import bpy; bpy.ops.wm.read_factory_settings(use_empty=True); me = bpy.data.meshes.new(name); me.from_pydata(v.tolist(), [], t.tolist()); o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); bpy.context.view_layer.objects.active = o
    import bmesh; bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.3); bmesh.ops.dissolve_degenerate(bm, dist=.05, edges=bm.edges); bmesh.ops.triangulate(bm, faces=bm.faces); bmesh.ops.delete(bm, geom=[x for x in bm.verts if not x.link_faces], context='VERTS'); bm.to_mesh(me); bm.free(); t = me.polygons
    if len(t) > want * 1.08: k = o.modifiers.new('d', 'DECIMATE'); k.ratio = want / len(t); k.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier='d')         # thin shells stall the first simplifier
    o.data.validate(); v, t = verts(o)
    np.savez(CACHE + f'gear_{name}.npz', V=v, T=t); return name, n, len(t)
def verts(o):
    me = o.data; v = np.empty(len(me.vertices) * 3, f32); me.vertices.foreach_get('co', v); t = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', t); return v.reshape(-1, 3), t.reshape(-1, 3)

# ---- what surrounds a point: one coarse field of the whole operative, for contact shadows between parts
G0, GH = np.array([-320., -270, -50]), 7.
def slab(a):
    i0, i1, shape = a; ax = [G0[k] + GH * np.arange(shape[k]) for k in range(3)]; g = np.stack(np.meshgrid(ax[0][i0:i1], ax[1], ax[2], indexing='ij'), -1).reshape(-1, 3).astype(f32); d = dist(g, 9) - 11 * (g[:, 2] > 60)
    for n, (f, lo, hi, _, _, _, mir) in G.PARTS.items():
        if n in G.ONSLEEVE: continue
        for s in ((1, -1) if mir else (1,)):
            q = g * f32([s, 1, 1]); m = ((q > f32(lo)) & (q < f32(hi))).all(1)
            if m.any(): d[m] = np.minimum(d[m], f(q[m]))
    return d.reshape(i1 - i0, shape[1], shape[2])
def scene(pool):
    shape = (92, 68, 270); g = np.concatenate(pool.map(slab, [(i, min(i + 6, shape[0]), shape) for i in range(0, shape[0], 6)], chunksize=1)); np.save(CACHE + 'gear_scene.npy', g.astype(f32))

# ---- one bite of texels: settle onto the shape, then read fine normal, relief, edges and shadows off it
SC = None
def sample(a):
    global SC; from scipy.ndimage import map_coordinates; name, p, n, e = a; f = G.PARTS[name][0]; p = p.astype(f32); n = n.astype(f32); E = np.eye(3, dtype=f32)
    for _ in range(2):
        g = unit(np.stack([f(p + E[k] * .8) - f(p - E[k] * .8) for k in range(3)], 1)); g = np.where(((g * n).sum(1) > .3)[:, None], g, n).astype(f32); p = p - g * np.clip(f(p), -2, 2)[:, None]
    M = {}; d0 = f(p, M); g = np.zeros_like(p); lap = np.zeros(len(p), f32)
    for k in range(3): a_, b_ = f(p + E[k] * e, {}), f(p - E[k] * e, {}); g[:, k] = a_ - b_
    g = unit(g).astype(f32); bad = (g * n).sum(1) < .1; g[bad] = n[bad]; c0 = f(p)
    for k in range(3): lap += np.clip(f(p + E[k] * 2.6) - c0, -4, 4) + np.clip(f(p - E[k] * 2.6) - c0, -4, 4)
    own = sum(w * np.clip((d - f(p + n * d)) / d, 0, 1) for d, w in ((4., .30), (11., .35)))
    if name not in G.ONSLEEVE:
        SC = np.load(CACHE + 'gear_scene.npy', mmap_mode='r') if SC is None else SC
        for d, w in ((22., .35), (48., .35)): own = own + w * np.clip((d - 5 - map_coordinates(SC, (((p + n * d) - G0) / GH).T, order=1, mode='nearest', prefilter=False)) / d, 0, 1)
    return p, g, -d0, lap, np.clip(1 - own * 1.15, .12, 1), M

RGB = dict(base=(38, 38, 37), cloth=(54, 53, 52), web=(32, 32, 32), velcro=(23, 23, 23), white=(206, 203, 196), plastic=(31, 32, 33), rubber=(27, 27, 28), metal=(80, 79, 77), leather=(26, 25, 24), canvas=(33, 33, 32), lace=(33, 33, 33), thread=(62, 61, 59), glass=(9, 10, 11))
ROUGH = dict(base=.84, cloth=.88, web=.80, velcro=.96, white=.82, plastic=.46, rubber=.52, metal=.42, leather=.60, canvas=.86, lace=.78, thread=.76, glass=.055); METAL = dict(metal=.9)
def paint(name, p, n, h, lap, ao, M):
    N1, N2, N3 = fbm(p, .010), fbm(p, .05), noise(*(p * 1.2).T); one = np.ones(len(p), f32); get = lambda k: np.clip(M.get(k, 0 * one), 0, 1); c = np.tile(srgb(*RGB['base']), (len(p), 1)); r = ROUGH['base'] * one; m = 0 * one; soft = one.copy()
    for k in ('cloth', 'web', 'velcro', 'leather', 'rubber', 'canvas', 'plastic', 'metal', 'glass', 'lace', 'white', 'thread'):
        w = get(k)
        if k == 'thread': w = w * .8
        c = c * (1 - w[:, None]) + srgb(*RGB[k]) * w[:, None]; r = r * (1 - w) + ROUGH[k] * w; m = m * (1 - w) + METAL.get(k, 0) * w
        if k in ('leather', 'rubber', 'plastic', 'metal', 'glass'): soft = soft * (1 - w)
    glass = get('glass'); c = c * (.82 + .36 * N1 + .12 * (N2 - .5) + .06 * (N3 - .5))[:, None]; edge = np.clip(lap / 5., 0, 1); hollow = np.clip(-lap / 5., 0, 1); up = np.clip(n[:, 2], 0, 1); hard = 1 - soft
    if 'cloth' in M:                                     # ripstop grid
        w = get('cloth'); u, v = p[:, 0] + p[:, 1], p[:, 2]; g = np.maximum(sst(.5, .15, abs((u / 5.2) % 1 - .5) * 5.2), sst(.5, .15, abs((v / 5.2) % 1 - .5) * 5.2)); c *= (1 + .10 * g * w)[:, None]
    wear = np.clip(edge * 1.5 - .25 - .5 * N2, 0, 1); c = c + (srgb(98, 95, 91) - c) * (wear * (.42 * soft + .50 * hard) * (1 - glass))[:, None]; r = r - .10 * wear * hard                       # rubbed edges
    low = .34 * sst(260, 0, p[:, 2]) if name == 'boot' else (.35 if name == 'kneepad' else .0); dust = np.clip(sst(.40, .85, N1 * .6 + N2 * .4) * (.16 + .55 * low + .25 * up) + hollow * (.10 + .3 * low), 0, .7) * (1 - glass); c = c + (srgb(96, 89, 79) - c) * (dust * .55)[:, None]; r = r + (.9 - r) * dust * .8
    c = c * (1 - .35 * hollow * (1 - glass))[:, None]
    if 'metal' in M: w = get('metal'); r = r + .15 * (N2 - .5) * w
    if hard.any(): s = np.clip(1 - abs(noise(*(p * f32([.9, .25, .5])).T) - .5) * 26, 0, 1) * sst(.55, .75, N1); c = c + s[:, None] * hard[:, None] * (1 - glass)[:, None] * .010; r = r + hard * (.16 * (N1 - .5) + .10 * (N2 - .5)) * (1 - .7 * glass)
    return c, np.clip(r, .04, 1), m
DENS = dict(mask=1.5, visor=.7, radio=1.3, straps=1.3, headstrap=1.2, hood=1.25, boot=1.05, elbowpad=1.0, watch=1.6)
def bake(sheet, pool):
    import bpy; bpy.ops.wm.read_factory_settings(use_empty=True); names = [n for n in G.PARTS if G.PARTS[n][4] == sheet]; Q = {n: np.load(CACHE + f'gear_{n}.npz') for n in names}; obs = []
    for n in names: me = bpy.data.meshes.new(n); me.from_pydata((Q[n]['V'] * DENS.get(n, 1)).tolist(), [], Q[n]['T'].tolist()); o = bpy.data.objects.new(n, me); bpy.context.collection.objects.link(o); o.select_set(True); obs.append(o)
    bpy.context.view_layer.objects.active = obs[0]; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.002, area_weight=.3, scale_to_bounds=False); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(shape_method='CONCAVE', margin_method='FRACTION', margin=.0022, rotate=True); bpy.ops.object.mode_set(mode='OBJECT'); A = Atlas(SIZE); say(sheet, 'unwrapped')
    for o in obs:
        n = o.name; me = o.data; V, T = verts(o); V = V / DENS.get(n, 1); me.vertices.foreach_set('co', V.ravel()); uv = np.empty(len(T) * 6, f32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 3, 2); fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); N = np.zeros_like(V); [np.add.at(N, T[:, k], fn) for k in range(3)]; N = unit(N).astype(f32); me.update(); me.shade_smooth(); me.normals_split_custom_set_from_vertices(N.tolist())
        L = Layout(V, T, uv, SIZE, N); p = L.get(V); nn = unit(L.get(N)); area = np.linalg.norm(fn, axis=1).sum() / 2; e = float(np.clip(math.sqrt(area / max(len(p), 1)) * .5, .15, .6)); k = max(4, len(p) // 60000); R = pool.map(sample, [(n, a, b, e) for a, b in zip(np.array_split(p, k), np.array_split(nn, k))], chunksize=1)
        q, g, h, lap, ao = (np.concatenate([r[i] for r in R]) for i in range(5)); keys = set().union(*(r[5] for r in R)); M = {a: np.concatenate([np.broadcast_to(r[5].get(a, 0), len(r[0])) for r in R]) for a in keys}; c, ro, mt = paint(n, q, g, h, lap, ao, M); A.put(L.y, L.x, c, g * 0 + (0, 0, 1), ao, ro, mt); img = np.zeros((SIZE, SIZE, 3), f32); img[L.y, L.x] = g; ts = tangent(o, img, SIZE); m = L.idx >= 0; A.nrm[m] = ts[m] * .5 + .5
        np.savez_compressed(OUT + n + '.npz', V=V / 1000, T=T, uv=uv, N=N); say(sheet, n, len(T), 'triangles', len(p), 'texels', f'{2 * e:.2f} mm')
    A.save(OUT + sheet)
if __name__ == '__main__':
    what = sys.argv[1:]; sheets = [w for w in what if w in ('cloth', 'vest', 'hard')] if what[:1] != ['mesh'] else []; sheets = sheets or ([] if what else ['cloth', 'vest', 'hard'])
    with mp.get_context('spawn').Pool(int(os.environ.get('CPUS', 4))) as pool:
        if not sheets or not what:
            names = [n for n in what[1:] if n in G.PARTS] or sorted(G.PARTS, key=lambda n: -np.prod(np.subtract(G.PARTS[n][2], G.PARTS[n][1]) / G.PARTS[n][5])); [say(*r) for r in pool.imap_unordered(mesh, names)]; scene(pool); say('surroundings')
        for s in sheets: bake(s, pool)
