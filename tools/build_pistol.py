"""Builds the duty pistol, its weapon light, magazine and cartridge with baked textures:  python3 tools/build_pistol.py
Needs bpy, numpy, scipy, pillow, scikit-image and fast-simplification. H=<grid step> and SIZE=<texture size> make faster drafts."""
import multiprocessing as mp, math, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pistol_shapes as P, pistol_paint as K
OUT = os.environ.get('OUT') or os.path.join(HERE, '../assets/player/pistol/duty_pistol/'); H = float(os.environ.get('H', .38)); SIZE = int(os.environ.get('SIZE', 2048)); S = P.SCALE; U0, V0 = 240., 200.

def world(p): return np.stack([p[:, 2] * S, (U0 - p[:, 0]) * S, (V0 - p[:, 1]) * S], 1)         # barrel +Y, up +Z, right +X
def turn(n): return np.stack([n[:, 2], -n[:, 0], -n[:, 1]], 1)
def mesh(name):
    from skimage.measure import marching_cubes; import fast_simplification as fs; P.COARSE = True
    ax, g = P.grid(name, H); v, f, _, _ = marching_cubes(g, 0, spacing=(H,) * 3); v = v + [a[0] for a in ax]; want = P.PARTS[name][2]
    v, f = fs.simplify(v.astype(np.float32), f.astype(np.int32), target_count=want, agg=5) if len(f) > want else (v, f); return name, v, f

def raster(uv, n):                                       # triangle index and barycentrics for every texel
    T = np.full((n, n), -1, np.int32); B = np.zeros((n, n, 2), np.float32); q = uv * n - .5
    for i, (a, b, c) in enumerate(q):
        x0, y0 = np.floor(np.minimum(np.minimum(a, b), c)).astype(int) - 1; x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c)).astype(int) + 2; x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, n), min(y1, n)
        D = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(D) < 1e-9 or x1 <= x0 or y1 <= y0: continue
        X, Y = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1)); s = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Y - a[1])) / D; t = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / D
        m = (s >= -.001) & (t >= -.001) & (s + t <= 1.001); T[y0:y1, x0:x1][m] = i; B[y0:y1, x0:x1][m] = np.stack([s[m], t[m]], 1)
    return T, B

def main():
    t0 = time.time(); say = lambda *a: print(f'{time.time() - t0:5.0f}s', *a, flush=True); pool = mp.get_context('spawn').Pool(4)
    M = {n: (v, f) for n, v, f in pool.imap_unordered(mesh, sorted(P.PARTS, key=lambda n: -np.prod([P.PARTS[n][1][2 * i + 1] - P.PARTS[n][1][2 * i] for i in range(3)])))}; say('meshes', {n: len(f) for n, (v, f) in M.items()})
    import bpy, bmesh; from PIL import Image; from scipy.ndimage import distance_transform_edt
    bpy.ops.wm.read_factory_settings(use_empty=True); C = bpy.context; O = {}; os.makedirs(OUT, exist_ok=True)
    for n, (v, f) in M.items():
        me = bpy.data.meshes.new(n); me.from_pydata(v.tolist(), [], f.tolist()); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.02); bmesh.ops.dissolve_degenerate(bm, dist=.02, edges=bm.edges); bmesh.ops.triangulate(bm, faces=bm.faces); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.delete(bm, geom=[x for x in bm.verts if not x.link_faces], context='VERTS'); bm.to_mesh(me); bm.free(); me.validate(); o = bpy.data.objects.new(n, me); C.collection.objects.link(o); O[n] = o
        if len(me.polygons) > P.PARTS[n][2] * 1.1:       # thin shells stall the first simplifier
            C.view_layer.objects.active = o; k = o.modifiers.new('d', 'DECIMATE'); k.ratio = P.PARTS[n][2] / len(me.polygons); k.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier='d'); o.data.validate()
    mats = {}
    for st in ('slide', 'frame', 'light', 'magazine'):
        ns = [n for n in O if P.PARTS[n][3] == st]; bpy.ops.object.select_all(action='DESELECT')
        for n in ns: O[n].select_set(True)
        C.view_layer.objects.active = O[ns[0]]; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=.0022, area_weight=0, scale_to_bounds=False); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.pack_islands(shape_method='CONCAVE', margin_method='FRACTION', margin=.0025, rotate=True); bpy.ops.object.mode_set(mode='OBJECT')
        col = np.zeros((SIZE, SIZE, 3), np.float32); nrm = np.zeros_like(col); nrm[:] = (.5, .5, 1); orm = np.zeros_like(col); done = np.zeros((SIZE, SIZE), bool)
        for n in ns:
            me = O[n].data; V = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3); L = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', L); F = L.reshape(-1, 3)
            uv = np.empty(len(L) * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 3, 2)
            vn, _, _, _ = K.sample((n, V, None)); fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); acc = np.zeros_like(V)
            for k in range(3): np.add.at(acc, F[:, k], fn)
            acc /= np.linalg.norm(acc, axis=1, keepdims=True) + 1e-9; flip = np.sign((acc * vn).sum()); acc *= flip; vn = np.where((np.linalg.norm(acc, axis=1) > .5)[:, None], acc, vn);      # weighted by face area, so flats stay flat
            vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-9
            me.vertices.foreach_set('co', world(V).astype(np.float32).ravel()); me.update()
            if (np.cross(*(world(V)[F[:, k]] - world(V)[F[:, 0]] for k in (1, 2))) * turn(vn)[F[:, 0]]).sum() < 0: me.flip_normals(); me.update(); me.loops.foreach_get('vertex_index', L); F = L.reshape(-1, 3); uv = np.empty(len(L) * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 3, 2)
            me.shade_smooth(); me.normals_split_custom_set_from_vertices(turn(vn).tolist())
            if n == 'magazine':                          # around the counting holes, let flat faces keep their own direction
                fw = np.cross(*(world(V)[F[:, k]] - world(V)[F[:, 0]] for k in (1, 2))); fw /= np.linalg.norm(fw, axis=1, keepdims=True) + 1e-12; ln = turn(vn)[F]; hard = (ln * fw[:, None]).sum(2) < .96; me.normals_split_custom_set(np.where(hard[:, :, None], fw[:, None], ln).reshape(-1, 3).tolist())
            me.calc_tangents(); q = lambda a, d: (lambda z: (me.loops.foreach_get(a, z), z.reshape(-1, 3, d))[1])(np.empty(len(L) * d, np.float32)); TT, NN, SG = q('tangent', 3), q('normal', 3), q('bitangent_sign', 1)
            T, B = raster(uv, SIZE); y, x = np.nonzero(T >= 0); i = T[y, x]; b = B[y, x]; W = np.stack([1 - b.sum(1), b[:, 0], b[:, 1]], 1)[:, :, None]; pos = (V[F[i]] * W).sum(1)
            way = (vn[F[i]] * W).sum(1); way /= np.linalg.norm(way, axis=1, keepdims=True) + 1e-9; k = max(1, len(pos) // 120000); parts = [(n, c, e) for c, e in zip(np.array_split(pos, k), np.array_split(way, k))]; R = pool.map(K.sample, parts, chunksize=1); wn = turn(np.concatenate([r[0] for r in R])); ed = np.concatenate([r[1] for r in R]); ao = np.concatenate([r[2] for r in R]); pp = np.concatenate([r[3] for r in R])
            t, nn = (TT[i] * W).sum(1), (NN[i] * W).sum(1); bt = np.cross(nn, t) * SG[i][:, 0]; Mx = np.stack([t, bt, nn], 2); ts = np.linalg.solve(Mx + np.eye(3) * 1e-7, wn[:, :, None])[:, :, 0]; ts /= np.linalg.norm(ts, axis=1, keepdims=True) + 1e-9; low = ts[:, 2] < .15; ts[low] = (0, 0, 1)
            c, r, m = K.paint(n, pp, ed, ao); col[y, x] = c; nrm[y, x] = ts * .5 + .5; orm[y, x] = np.stack([.35 + .65 * ao, r, m], 1); done[y, x] = True; say(st, n, len(me.polygons), 'triangles', len(pos), 'texels', 'odd normals', int(low.sum()))
        idx = distance_transform_edt(~done, return_distances=False, return_indices=True); say(st, 'filled', round(done.mean(), 2)); col = np.clip(col, 0, 1); col = np.where(col <= .0031308, col * 12.92, 1.055 * col ** (1 / 2.4) - .055)
        for a, im in (('albedo', col), ('normal', nrm), ('orm', orm)): Image.fromarray((np.clip(im[idx[0], idx[1]][::-1], 0, 1) * 255 + .5).astype(np.uint8)).save(f'{OUT}{st}_{a}.jpg', quality=93, subsampling=0)
        def texmat(name):
            mt = bpy.data.materials.new(name); mt.use_nodes = True; nt = mt.node_tree; bs = nt.nodes['Principled BSDF']; I = {}
            for a in ('albedo', 'normal', 'orm'): I[a] = nt.nodes.new('ShaderNodeTexImage'); I[a].image = bpy.data.images.load(f'{OUT}{st}_{a}.jpg', check_existing=True); I[a].image.colorspace_settings.name = 'sRGB' if a == 'albedo' else 'Non-Color'
            nt.links.new(I['albedo'].outputs[0], bs.inputs['Base Color']); nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(I['normal'].outputs[0], nm.inputs[1]); nt.links.new(nm.outputs[0], bs.inputs['Normal']); sp = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(I['orm'].outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[1], bs.inputs['Roughness']); nt.links.new(sp.outputs[2], bs.inputs['Metallic'])
            g = bpy.data.node_groups.get('glTF Material Output') or bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
            if not g.interface.items_tree: g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
            gn = nt.nodes.new('ShaderNodeGroup'); gn.node_tree = g; nt.links.new(sp.outputs[0], gn.inputs[0]); return mt
        mats[st] = texmat('Pistol_' + st.capitalize())
        for n in ns: O[n].data.materials.append(mats[st])
    for n, c, e in (('lens', None, 0), ('led', (1, .84, .38), .6), ('sight_dots', (.75, .85, .5), .25)):
        mt = bpy.data.materials.new('Pistol_' + n); mt.use_nodes = True; bs = mt.node_tree.nodes['Principled BSDF']; O[n].data.materials.clear(); O[n].data.materials.append(mt)
        if c: bs.inputs['Base Color'].default_value = (*c, 1); bs.inputs['Emission Color'].default_value = (*c, 1); bs.inputs['Emission Strength'].default_value = e; bs.inputs['Roughness'].default_value = .4
        else: bs.inputs['Base Color'].default_value = (.85, .9, .88, 1); bs.inputs['Alpha'].default_value = .14; bs.inputs['Roughness'].default_value = .03; mt.surface_render_method = 'BLENDED'
    def join(name, ns, pivot=(U0, V0, 0)):
        bpy.ops.object.select_all(action='DESELECT')
        for n in ns: O[n].select_set(True)
        C.view_layer.objects.active = O[ns[0]]
        if len(ns) > 1: bpy.ops.object.join()
        o = O[ns[0]]; o.name = o.data.name = name; pv = world(np.array([pivot], float))[0]; o.data.transform(__import__('mathutils').Matrix.Translation(-pv)); o.location = pv; return o
    root = bpy.data.objects.new('DutyPistol', None); C.collection.objects.link(root)
    fr, sl, ba, tr, co, li = join('Frame', ['frame']), join('Slide', ['slide', 'slide_bits', 'sight_dots']), join('Barrel', ['barrel']), join('Trigger', ['trigger'], (269, 160, 0)), join('Controls', ['controls']), join('Light', ['light', 'reflector', 'led', 'lens'])
    mg = join('Magazine', ['magazine'], (*P.MAG_O, 0)); fo = join('Follower', ['follower'], (*P.MAG_O, 0)); fo.parent = mg; C.view_layer.update(); fo.matrix_parent_inverse = mg.matrix_world.inverted(); ct = O['cartridge']; ct.name = ct.data.name = 'Cartridge'; mv = lambda n, u, v, w: (lambda e: (C.collection.objects.link(e), setattr(e, 'location', world(np.array([[u, v, w]], float))[0]), e)[2])(bpy.data.objects.new(n, None))
    # the cartridge was drawn base to tip along u: recentre its origin on its base, tip forward (+Y)
    ct.data.transform(__import__('mathutils').Matrix(((1, 0, 0, 0), (0, -1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))) @ __import__('mathutils').Matrix.Translation((0, -U0 * S, -V0 * S))); ct.data.flip_normals()
    for o in (fr, sl, ba, tr, co, li, mg, mv('Muzzle', 78, 100.8, 0), mv('Beam', 44, P.LV, 0), mv('Eject', 243, 92, 24)): o.parent = root
    C.view_layer.update(); c, s = math.cos(P.MAG_T), math.sin(P.MAG_T)
    for k, (t, w) in enumerate((P.slot(k), 0 if k == 0 else -1.5 * (-1) ** k) for k in range(P.SLOTS)):
        r = bpy.data.objects.new(f'Round{k + 1}', ct.data); C.collection.objects.link(r); q = (P.MAG_O[0] + 25.5 * c + t * s, P.MAG_O[1] - 25.5 * s + t * c, w); r.location = world(np.array([q]))[0]; r.rotation_euler = (-P.MAG_T * .45, 0, 0); r.parent = mg; r.matrix_parent_inverse = mg.matrix_world.inverted()
    def export(path, objs):
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs: o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=OUT + path, use_selection=True, export_image_format='AUTO', export_yup=True, export_animations=False, export_tangents=False); say('SAVED', path, os.path.getsize(OUT + path) // 1024, 'KB')
    mk = [o for o in mg.children]; export('duty_pistol.glb', [root, *root.children, *mk]); mg.parent = None; export('duty_pistol_magazine.glb', [mg, *mk]); export('duty_pistol_cartridge.glb', [ct])
    for st in ('slide', 'frame', 'light', 'magazine'):
        for a in ('albedo', 'normal', 'orm'): os.remove(f'{OUT}{st}_{a}.jpg')       # they are inside the GLB files
    pool.terminate()
if __name__ == '__main__': main()
