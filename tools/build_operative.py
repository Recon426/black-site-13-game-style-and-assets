"""Puts the operative together: gear, clothes, gloves and hands on one humanoid skeleton, with animations.
python3 tools/build_operative.py   -> assets/player/operative/operative.glb
The skeleton keeps the bone names and rest directions of assets/animations/ual1_standard.glb, so clips made for it play as they are.
Everything was modelled in a natural stance (legs apart, arms lowered); it is moved into the skeleton's T-pose by undoing the exact blended turn each point would get."""
import bpy, math, os, sys
import numpy as np
from mathutils import Matrix, Vector
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); ROOT = HERE + '/../'; SRC = HERE + '/operative_source/'; HND = HERE + '/hands_source/'
import operative_gear as G; from operative_fit import dist, J, B; from soft_kit import unit, sst, clip
OUT = os.environ.get('OUT') or ROOT + 'assets/player/operative/operative.glb'; os.makedirs(os.path.dirname(OUT), exist_ok=True)
LIFT = .034                                               # boot soles below the bare foot
CLIPS = ['A_TPose', 'Idle_Loop', 'Walk_Loop', 'Jog_Fwd_Loop', 'Sprint_Loop', 'Crouch_Idle_Loop', 'Crouch_Fwd_Loop', 'Jump_Start', 'Jump_Loop', 'Jump_Land', 'Pistol_Idle_Loop', 'Pistol_Aim_Neutral', 'Pistol_Aim_Up', 'Pistol_Aim_Down', 'Pistol_Shoot', 'Pistol_Reload', 'Idle_Torch_Loop', 'Interact', 'PickUp_Table', 'Push_Loop', 'Fixing_Kneeling', 'Hit_Chest', 'Hit_Head', 'Death01']
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=ROOT + 'assets/animations/ual1_standard.glb'); C = bpy.context
for o in [o for o in bpy.data.objects if o.type != 'ARMATURE']: bpy.data.objects.remove(o)
for m in list(bpy.data.materials): bpy.data.materials.remove(m)
RIG = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; RIG.name = RIG.data.name = 'Operative'; BN = RIG.data.bones; R0 = {b.name: np.array(b.matrix_local.to_3x3()) for b in BN}; H0 = {b.name: np.array(b.head_local) for b in BN}; dirn = lambda n: R0[n][:, 1]

# ---- joints: the operative's own proportions on the skeleton's rest directions
JM = {k: v / 1000. for k, v in J.items()}; H = {}; up = np.array([0, 0, LIFT])
for n in ('root',): H[n] = np.zeros(3)
H['DEF-hips'] = np.array([0, .035, .965]) + up; H['DEF-spine.001'] = np.array([0, .005, 1.085]) + up; H['DEF-spine.002'] = np.array([0, -.008, 1.205]) + up; H['DEF-spine.003'] = np.array([0, -.006, 1.335]) + up; H['DEF-neck'] = JM['neck'] + up + [0, .005, 0]; H['DEF-head'] = JM['head'] + up + [0, .012, 0]
A2T = {}                                                  # per bone: how it turned from the modelled stance (x' = R x + t)
def rot(a, b):                                            # shortest turn from a to b
    a, b = unit(a), unit(b); v = np.cross(a, b); c = a @ b; K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3) + K + K @ K / (1 + c)
for n in ('root', 'DEF-hips', 'DEF-spine.001', 'DEF-spine.002', 'DEF-spine.003', 'DEF-neck', 'DEF-head'): A2T[n] = (np.eye(3), up)
HD = np.load(HND + 'real_hand.npz'); FING = {'thumb': 'thumb', 'index': 'f_index', 'middle': 'f_middle', 'ring': 'f_ring', 'pinky': 'f_pinky'}; HNAMES = [str(n) for n in HD['names']]; HAND = {}                         # hand space -> T-pose, per side and hand bone
for s, sg in (('L', 1), ('R', -1)):
    n = 'DEF-shoulder.' + s; H[n] = JM['shoulder.' + s] + up + [0, -.02, 0]; A2T[n] = (np.eye(3), up)
    a, b, c = (JM[k + '.' + s] for k in ('upper_arm', 'forearm', 'hand')); u, f, h = (f'DEF-{k}.{s}' for k in ('upper_arm', 'forearm', 'hand')); H[u] = a + up; Q = rot(b - a, dirn(u)); A2T[u] = (Q, H[u] - Q @ a); LU = np.linalg.norm(b - a); H[f] = H[u] + dirn(u) * LU; H[h] = H[f] + dirn(f) * .265
    a, b, c, d = (JM[k + '.' + s] for k in ('thigh', 'shin', 'foot', 'toe')); th, sh, fo, to = (f'DEF-{k}.{s}' for k in ('thigh', 'shin', 'foot', 'toe')); H[th] = a + up; Q = rot(b - a, dirn(th)); A2T[th] = (Q, H[th] - Q @ a); H[sh] = H[th] + dirn(th) * np.linalg.norm(b - a); Q = rot(c - b, dirn(sh)); A2T[sh] = (Q, H[sh] - Q @ b); H[fo] = H[sh] + dirn(sh) * np.linalg.norm(c - b); A2T[fo] = (np.eye(3), H[fo] - c); H[to] = H[fo] + (np.array([0, d[1] - c[1], .012 - c[2]])); A2T[to] = A2T[fo]
    # hand: raw hand space is the left hand, x fingers, y towards the index finger, z out of the palm
    F = np.array([[sg, 0, 0], [0, -1, 0], [0, 0, -1]], float).T if s == 'L' else np.array([[-1, 0, 0], [0, -1, 0], [0, 0, -1]], float).T; X = {'hand': (F, H[h]), 'forearm': (F, H[h])}
    for g, d in FING.items():
        P = HD['J_' + g].astype(float) @ F.T + H[h]; k = f'DEF-{d}'; base = P[0]
        for i in range(3): bn = f'{k}.0{i + 1}.{s}'; H[bn] = base; Q = rot(P[i + 1] - P[i], dirn(bn)); X[f'{g}{i + 1}'] = (Q @ F, base - Q @ P[i] + Q @ H[h]); base = base + dirn(bn) * np.linalg.norm(P[i + 1] - P[i])
    HAND[s] = X
bpy.ops.object.select_all(action='DESELECT'); C.view_layer.objects.active = RIG; RIG.select_set(True); bpy.ops.object.mode_set(mode='EDIT'); E = RIG.data.edit_bones
for b in E: b.use_connect = False
for b in E:
    if b.name in H: L = b.tail - b.head; b.head = H[b.name]; b.tail = b.head + L
    else: print('bone left alone', b.name)
bpy.ops.object.mode_set(mode='OBJECT')
for b in BN: assert np.abs(np.array(b.matrix_local.to_3x3()) - R0[b.name]).max() < 1e-3, b.name
k_leg = (H['DEF-thigh.L'][2]) / H0['DEF-thigh.L'][2]; print('height of the hips x', round(k_leg, 3), 'soles at', round(H['DEF-foot.L'][2] - JM['foot.L'][2] - .030, 4))
for a in list(bpy.data.actions):
    if a.name not in CLIPS: bpy.data.actions.remove(a); continue
    a.use_fake_user = True
    for fc in [f for l in a.layers for st in l.strips for cb in st.channelbags for f in cb.fcurves]:
        if fc.data_path.endswith('location'):
            q = k_leg if ('DEF-hips' in fc.data_path or '"root"' in fc.data_path) else 0.
            for kp in fc.keyframe_points: kp.co[1] *= q; kp.handle_left[1] *= q; kp.handle_right[1] *= q

# ---- weights
BONES = [b.name for b in BN]; IX = {n: i for i, n in enumerate(BONES)}; BW = np.zeros((len(B['V']), len(BONES)))
for j, n in enumerate(B['names']): BW[:, IX[str(n)]] += B['W'][:, j]
TREE = cKDTree(B['V'] * 1000.)
def skin(p, k=24, r=22., move={}):                        # p in mm, modelled stance: blend of the nearby body
    d, i = TREE.query(p, k=k); w = np.exp(-((d - d[:, :1]) / r) ** 2); W = np.einsum('ij,ijk->ik', w / w.sum(1, keepdims=True), BW[i])
    for a, b in move.items():
        for s in ('', '.L', '.R'):
            if a + s in IX and (a + s) != (b + s): W[:, IX[b if b in IX else b + s]] += W[:, IX[a + s]]; W[:, IX[a + s]] = 0
    return W / W.sum(1, keepdims=True)
def rigid(n, **w): W = np.zeros((n, len(BONES))); [W.__setitem__((slice(None), IX[a]), b) for a, b in w.items()]; return W
def one(n, name): W = np.zeros((n, len(BONES))); W[:, IX[name]] = 1; return W
def pieces(T, n): e = np.concatenate([T[:, :2], T[:, 1:]]); return connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), directed=False)[1]
def smoothw(W, T, it):
    n = len(W); e = np.concatenate([T[:, :2], T[:, 1:], T[:, [2, 0]]]); A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)).tocsr(); A = ((A + A.T) > 0).astype(float); dg = np.asarray(A.sum(1)).ravel()[:, None] + 1e-9
    for _ in range(it): W = W * .4 + (A @ W) / dg * .6
    return W / W.sum(1, keepdims=True)
def top4(W): i = np.argsort(-W, 1)[:, 4:]; W = W.copy(); np.put_along_axis(W, i, 0, 1); W[W < .01] = 0; return W / W.sum(1, keepdims=True)
def unpose(P, W, N=None):                                 # metres, modelled stance -> T-pose
    M = np.zeros((len(P), 3, 3)); t = np.zeros((len(P), 3))
    for n, (R, d) in A2T.items(): w = W[:, IX[n]]; M += w[:, None, None] * R.T; t += w[:, None] * (-R.T @ d)          # T-pose -> stance, blended
    I = np.linalg.inv(M); Q = np.einsum('nij,nj->ni', I, P - t); return (Q, None) if N is None else (Q, unit(np.einsum('nji,nj->ni', M, N)))

# ---- meshes and materials
old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=ROOT + 'assets/player/pistol/duty_pistol/duty_pistol.glb'); PIST = [o for o in bpy.data.objects if o not in old]
def texmat(name, stem):
    mt = bpy.data.materials.get(name)
    if mt: return mt
    mt = bpy.data.materials.new(name); mt.use_nodes = True; nt = mt.node_tree; bs = nt.nodes['Principled BSDF']; I = {}; alt = stem.endswith('hand_skin')
    for a in ('', '_n', '_orm'): I[a] = nt.nodes.new('ShaderNodeTexImage'); I[a].image = bpy.data.images.load(f'{stem}{a}.jpg', check_existing=True); I[a].image.name = f'op_{os.path.basename(stem)}{a}'; I[a].image.colorspace_settings.name = 'Non-Color' if a else 'sRGB'
    nt.links.new(I[''].outputs[0], bs.inputs['Base Color']); nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(I['_n'].outputs[0], nm.inputs[1]); nt.links.new(nm.outputs[0], bs.inputs['Normal']); sp = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(I['_orm'].outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[1], bs.inputs['Roughness']); nt.links.new(sp.outputs[2], bs.inputs['Metallic'])
    g = bpy.data.node_groups.get('glTF Material Output') or bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
    if not g.interface.items_tree: g.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
    gn = nt.nodes.new('ShaderNodeGroup'); gn.node_tree = g; nt.links.new(sp.outputs[0], gn.inputs['Occlusion']); return mt
COUNT = {}
def put(name, V, T, uv, mat, W, N=None, slot=None, tris=0):
    me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], T.tolist()); me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.asarray(uv, np.float32).ravel()); [me.materials.append(m) for m in (mat if isinstance(mat, list) else [mat])]; me.shade_smooth()
    if slot is not None: me.polygons.foreach_set('material_index', slot.astype(np.int32))
    if N is not None: me.normals_split_custom_set_from_vertices(N.tolist())
    o = bpy.data.objects.new(name, me); C.scene.collection.objects.link(o); W = top4(W)
    for j in np.nonzero(W.max(0) > 0)[0]:
        g = o.vertex_groups.new(name=BONES[j])
        for i in np.nonzero(W[:, j])[0]: g.add([int(i)], float(W[i, j]), 'REPLACE')
    if tris and len(T) > tris: C.view_layer.objects.active = o; m = o.modifiers.new('d', 'DECIMATE'); m.ratio = tris / len(T); m.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier='d')
    o.parent = RIG; m = o.modifiers.new('Rig', 'ARMATURE'); m.object = RIG; COUNT[name] = len(o.data.polygons); return o
def part(n): q = np.load(SRC + n + '.npz'); return q['V'].astype(float), q['T'], q['uv'], (q['N'].astype(float) if 'N' in q else None)
mir = lambda V, T, uv, N, W: (V * [-1, 1, 1], T[:, ::-1], uv[:, ::-1], None if N is None else N * [-1, 1, 1], W[:, [IX[n[:-1] + {'L': 'R', 'R': 'L'}[n[-1]] if n[-2:] in ('.L', '.R') else n] for n in BONES]])
def gear(name, obj, mat, weigh, mirror=False):
    V, T, uv, N = part(name); W = weigh(V * 1000, T)
    if not mirror: P, Q = unpose(V, W, N); return [put(obj, P, T, uv, mat, W, Q)]
    out = []
    for s in ('L', 'R'): v = (V, T, uv, N, W) if s == 'L' else mir(V, T, uv, N, W); P, Q = unpose(v[0], v[4], v[3]); out.append(put(f'{obj}_{s}', P, v[1], v[2], mat, v[4], Q))
    return out
M_ = {k: texmat('Op_' + k.capitalize(), SRC + k) for k in ('trousers', 'cloth', 'vest', 'hard')}
torso = dict([('DEF-upper_arm', 'DEF-spine.003'), ('DEF-forearm', 'DEF-spine.003'), ('DEF-shoulder', 'DEF-spine.003'), ('DEF-neck', 'DEF-spine.003'), ('DEF-head', 'DEF-spine.003'), ('DEF-thigh', 'DEF-hips')])
nohand = {'DEF-hand': 'DEF-forearm', 'DEF-thumb.01': 'DEF-forearm', 'DEF-thumb.02': 'DEF-forearm', 'DEF-thumb.03': 'DEF-forearm'}
def knee(p, s='L'): k = np.clip(.5 + (p[:, 2] - 532) / 210, .18, .82); f = sst(5, -45, p[:, 1]); k = (k * (1 - f) + (.12 + .33 * sst(520, 620, p[:, 2])) * f)[:, None]; return one(len(p), 'DEF-thigh.' + s) * k + one(len(p), 'DEF-shin.' + s) * (1 - k)          # the front of a knee pad rides on the shin
def trw(p, T):                                            # cloth bends at the joint itself: above it follows the thigh, below it the shin under the pad
    W = smoothw(skin(p, move={'DEF-spine.002': 'DEF-spine.001', 'DEF-foot': 'DEF-shin', 'DEF-toe': 'DEF-shin'}), T, 6); k = (sst(400, 445, p[:, 2]) * sst(665, 615, p[:, 2]))[:, None]; L = (p[:, 0] > 0)[:, None]; t = np.clip((p[:, 2] - 478) / 112, 0, 1); t = (t * t * (3 - 2 * t))[:, None]
    B_ = (one(len(p), 'DEF-thigh.L') * L + one(len(p), 'DEF-thigh.R') * ~L) * t + (one(len(p), 'DEF-shin.L') * L + one(len(p), 'DEF-shin.R') * ~L) * (1 - t); return W * (1 - k) + k * B_
gear('trousers', 'Trousers', M_['trousers'], trw); gear('jacket', 'Jacket', M_['cloth'], lambda p, T: smoothw(skin(p, move={'DEF-forearm': 'DEF-upper_arm', 'DEF-thigh': 'DEF-hips'}), T, 5))
def headw(p, T): W = skin(p, move={'DEF-shoulder': 'DEF-spine.003', 'DEF-upper_arm': 'DEF-spine.003'}); k = sst(1590, 1622, p[:, 2])[:, None]; return smoothw(W * (1 - k) + one(len(p), 'DEF-head') * k, T, 3)
gear('hood', 'Hood', M_['cloth'], headw); head = lambda p, T: one(len(p), 'DEF-head')
for n, o in (('mask', 'GasMask'), ('visor', 'MaskVisor'), ('headstrap', 'HeadBuckle')): gear(n, o, M_['hard'], head)
def stiff(p, T):                                          # the carrier bends only a little
    W = skin(p, 40, 60., torso); return smoothw(W, T, 25)
def perpiece(p, T): l = pieces(T, len(p)); W = stiff(p, T); return np.stack([W[l == k].mean(0) for k in range(l.max() + 1)])[l]
gear('vest', 'PlateCarrier', M_['vest'], stiff); gear('pouches', 'Pouches', M_['vest'], perpiece); gear('straps', 'ShoulderBuckles', M_['hard'], perpiece); gear('radio', 'Radio', M_['hard'], perpiece); gear('belt', 'Belt', M_['vest'], lambda p, T: one(len(p), 'DEF-hips'))
def hol(p, T): k = sst(1010, 860, p[:, 2]); W = one(len(p), 'DEF-hips') * (1 - k[:, None]) + one(len(p), 'DEF-thigh.R') * k[:, None]; return W
gear('holster', 'Holster', M_['vest'], hol)
gear('kneepad', 'KneePad', M_['hard'], lambda p, T: knee(p), True)
def bootw(p, T): z, y = p[:, 2], p[:, 1]; s = sst(84, 170, z - .25 * (y + 15))[:, None]; t = sst(-138, -178, y)[:, None] * sst(75, 45, z)[:, None]; return one(len(p), 'DEF-shin.L') * s + (1 - s) * (one(len(p), 'DEF-toe.L') * t + one(len(p), 'DEF-foot.L') * (1 - t))
gear('boot', 'Boot', M_['hard'], bootw, True)

# ---- arms: gloves, hands and sleeves are the first-person ones, laid along the T-pose arm
GL_ = np.load(HND + 'glove.npz'); GS_ = np.load(HND + 'glove_skin.npz'); KEEP = GS_['keep']; GM = [texmat('Op_Gloves', HND + 'glove'), texmat('Op_Pads', HND + 'glove')]; SK = texmat('Op_Skin', HND + 'hand_skin')
from soft_kit import normals; TUCK = HD['P'].astype(float) - normals(HD['P'].astype(float), HD['T']) * (np.clip((GS_['edge'] + .4) / 2.4, 0, 1) * .0019)[:, None]
def hands(V, W, s): return sum(W[:, j:j + 1] * (V @ HAND[s][n][0].T + HAND[s][n][1]) for j, n in enumerate(HNAMES))
def hw(W, s):
    O = np.zeros((len(W), len(BONES)))
    for j, n in enumerate(HNAMES): O[:, IX[f'DEF-{n}.{s}' if n in ('hand', 'forearm') else f'DEF-{FING[n[:-1]]}.0{n[-1]}.{s}']] += W[:, j]
    return O
def along(P, s):                                          # sleeve space (mm: arm along -Y from the wrist) -> T-pose metres, following elbow and shoulder
    sg = 1 if s == 'L' else -1; f, u = f'DEF-forearm.{s}', f'DEF-upper_arm.{s}'; y = -P[:, 1] / 1000; q = np.stack([0 * y, sg * -P[:, 0] / 1000, P[:, 2] / 1000], 1); e = np.clip(y - .265, 0, None); e = e * np.interp(e, [0, .05, .29], [1, .97, .97]) ; x = np.where(y < .265, y, .265); c = H[f'DEF-hand.{s}'] - dirn(f) * x[:, None]; return c - dirn(u) * e[:, None] + q, e
def armw(P, e, s): k = sst(215, 315, -P[:, 1])[:, None]; return one(len(P), f'DEF-forearm.{s}') * (1 - k) + one(len(P), f'DEF-upper_arm.{s}') * k
JK = np.load(SRC + 'jacket.npz'); JV = JK['V'].astype(float); JW = smoothw(skin(JV * 1000, move={'DEF-forearm': 'DEF-upper_arm', 'DEF-thigh': 'DEF-hips'}), JK['T'], 5); JT = cKDTree(JV)
for s, sg in (('L', 1), ('R', -1)):
    W = GL_['W'].astype(float); W /= W.sum(1, keepdims=True); put('Glove_' + s, hands(GL_['V'].astype(float), W, s), GL_['T'] if s == 'L' else GL_['T'][:, ::-1], GL_['uv'] if s == 'L' else GL_['uv'][:, ::-1], GM, hw(W, s), slot=GL_['mat'], tris=3400)
    HT = HD['T']; t = HT[KEEP[HT].all(1)]; used = np.unique(t); m = np.zeros(len(HD['P']), int); m[used] = np.arange(len(used)); W = HD['W'][used].astype(float); W /= W.sum(1, keepdims=True); uv = HD['uv'][KEEP[HT].all(1)]; put('Hand_' + s, hands(TUCK[used], W, s), m[t] if s == 'L' else m[t][:, ::-1], uv if s == 'L' else uv[:, ::-1], SK, hw(W, s), tris=1500)
    q = np.load(HND + f'sleeve_{s}.npz'); V = q['V'].astype(float) * 1000; T, (V,), (uvs,) = clip(q['T'], V[:, 1] + 265 + (LU * 1000 - 66) / .97, V, corner=[q['uv']])          # cut square at the top
    flat = lambda P: P * [sg, 1, 1]
    for f, lo, hi in ((G.elbowpad, -345, -190), (G.armpatch, -462, -362), (G.watch, -72, -44) if s == 'L' else (G.armpatch, 0, 1)):                         # press the cloth under what is worn on it
        d = f(flat(V).astype(np.float32)); m = (d < 2) & (V[:, 1] > lo) & (V[:, 1] < hi); a = G.around(flat(V).astype(np.float32))[0]; r = np.hypot(V[:, 0], V[:, 2]); V[m] *= np.stack([1 - np.maximum(a + 1.5, 0) / r, np.ones(len(r)), 1 - np.maximum(a + 1.5, 0) / r], 1)[m]
    P, e = along(V, s); W = armw(V, e, s)
    # shoulder: the last stretch settles onto the jacket and moves with it
    R, d = A2T[f'DEF-upper_arm.{s}']; A = (P - d) @ R; k = sst(LU - .135, LU - .085, e)
    for _ in range(6):
        g = unit(np.stack([G.jacket((A * 1000 + v).astype(np.float32)) - G.jacket((A * 1000 - v).astype(np.float32)) for v in np.eye(3) * 3], 1)); f = G.jacket((A * 1000).astype(np.float32)) / 1000; A -= g * ((f - (.0012 + .010 * (1 - k))) * k * (np.abs(A[:, 0]) > .15))[:, None] * (e > LU - .15)[:, None]
    dd, i = JT.query(A, k=6); ww = 1 / (dd + 1e-4); JWn = np.einsum('ij,ijk->ik', ww / ww.sum(1, keepdims=True), JW[i]); kk = k[:, None]; W2 = W * (1 - kk) + JWn * kk; P2, _ = unpose(A, np.where(k[:, None] > 0, W2, one(len(A), f'DEF-upper_arm.{s}'))); P = np.where((k > 0)[:, None], P2, P); W = W2
    put('Sleeve_' + s, P, T, uvs, texmat('Op_Sleeve_' + s, HND + 'sleeve_' + s), W, tris=3600)
    for n, o, mt in (('elbowpad', 'ElbowPad', 'hard'), ('armpatch', 'ArmPatch', 'vest')) + ((('watch', 'Watch', 'hard'),) if s == 'L' else ()):
        V, T, uv, N = part(n); P = V * 1000; W0 = one(len(P), f'DEF-forearm.{s}')
        if s == 'R': P = P * [-1, 1, 1]; T = T[:, ::-1]; uv = uv[:, ::-1]; N = N * [-1, 1, 1]
        X, e = along(P, s); N = np.stack([N[:, 1] * sg, N[:, 0] * -sg, N[:, 2]], 1); k = np.clip(.5 + (-P[:, 1] - 268) / 190, .2, .8)[:, None] if n == 'elbowpad' else (1. if n == 'armpatch' else 0.); put(f'{o}_{s}' if n != 'watch' else o, X, T, uv, M_[mt], one(len(P), f'DEF-forearm.{s}') * (1 - k) + one(len(P), f'DEF-upper_arm.{s}') * k, N)

# ---- the duty pistol, once in the holster and once in the hand (show one of the two)
C.view_layer.update(); obs = [o for o in PIST if o.type == 'MESH' and not o.name.startswith(('Round', 'Follower', 'Cartridge'))]
PV = []
for o in obs: o.data = o.data.copy(); o.data.transform(o.matrix_world); o.parent = None; o.matrix_world = Matrix()
for o in set(PIST) - set(obs): bpy.data.objects.remove(o)
bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in obs]; C.view_layer.objects.active = obs[0]; bpy.ops.object.join(); gun = obs[0]; n0 = len(gun.data.polygons); m = gun.modifiers.new('d', 'DECIMATE'); m.ratio = min(1, 4000 / n0); m.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier='d')
co = np.empty(len(gun.data.vertices) * 3, np.float32); gun.data.vertices.foreach_get('co', co); co = co.reshape(-1, 3); print('pistol', n0, '->', len(gun.data.polygons), co.min(0).round(3), co.max(0).round(3))
o_, A_ = G.HOL; ax = np.stack([A_[:, 2], -A_[:, 1], A_[:, 0]], 1)      # pistol x (right side out), y (muzzle down), z (sights) in the holster
if np.linalg.det(ax) < 0: ax[:, 0] *= -1
Mh = np.eye(4); Mh[:3, :3] = ax; Mh[:3, 3] = (o_ + A_ @ np.array([4., 40., 24.])) / 1000 - ax @ np.array([0, .02, -.02])
gr = np.load(HND + 'grips.npz')['GR']; AT = np.array([0, .033, .0916]); X = HAND['R']['hand']; HM = np.eye(4); HM[:3, :3] = X[0]; HM[:3, 3] = X[1]
Mr = np.eye(4); Mr[:3, :3] = np.diag([1, 1, 1]); Mr[:3, 3] = AT; G4 = np.array(gr); MIR = np.diag([1, 1, 1, 1.])
Mg = HM @ np.linalg.inv(G4) @ Mr
def gunput(name, M, bone, T=None):
    o = gun.copy(); o.data = gun.data.copy(); o.name = o.data.name = name; C.scene.collection.objects.link(o); M = np.array(M); flip = np.linalg.det(M[:3, :3]) < 0; print(name, 'mirrored' if flip else 'ok'); o.data.transform(Matrix(M.tolist()))
    if flip: o.data.flip_normals()
    o.vertex_groups.clear(); o.vertex_groups.new(name=bone).add(range(len(o.data.vertices)), 1, 'REPLACE'); o.parent = RIG; m = o.modifiers.new('Rig', 'ARMATURE'); m.object = RIG; COUNT[name] = len(o.data.polygons)
# in the hand: held as the first-person hand holds it, then levelled so it points straight ahead in the aiming clip
act = bpy.data.actions['Pistol_Aim_Neutral']; RIG.animation_data_create(); RIG.animation_data.action = act; RIG.animation_data.action_slot = act.slots[0]; C.scene.frame_set(int(sum(act.frame_range) / 2)); C.view_layer.update(); pb = RIG.pose.bones['DEF-hand.R']; MP = np.array(pb.matrix @ pb.bone.matrix_local.inverted()); fw = MP[:3, :3] @ Mg[:3, 1]; up_ = MP[:3, :3] @ Mg[:3, 2]; print('aim before levelling', fw.round(3), up_.round(3)); T_ = np.array([[-1, 0, 0], [0, -1, 0], [0, 0, 1.]]).T; Q = MP[:3, :3].T @ T_ @ np.linalg.inv(Mg[:3, :3]); Qr = Matrix(Q.tolist()).to_quaternion(); print('levelled by', round(math.degrees(Qr.angle), 1)); web = Mg @ np.array([0, -.075, .03, 1.]); L4 = np.eye(4); L4[:3, :3] = Q; L4[:3, 3] = web[:3] - Q @ web[:3]; Mg = L4 @ Mg
R, d = A2T['DEF-thigh.R']; Mt = np.eye(4); Mt[:3, :3] = R; Mt[:3, 3] = d; gunput('Pistol_Holstered', Mt @ Mh, 'DEF-thigh.R'); gunput('Pistol_Hand', Mg, 'DEF-hand.R'); bpy.data.objects.remove(gun)
print('TRIANGLES', sum(v for k, v in COUNT.items() if k != 'Pistol_Hand'), COUNT)
# ---- a standing pose: exactly the stance the gear was modelled in, hands relaxed
st = bpy.data.actions.new('Stand'); st.use_fake_user = True; RIG.animation_data_create(); RIG.animation_data.action = st; C.scene.frame_set(0)
def m4(R, t): m = np.eye(4); m[:3, :3] = R; m[:3, 3] = t; return m
UPM = m4(np.eye(3), up); POSE = {}
for b in BN:
    n = b.name
    if n in A2T: POSE[n] = UPM @ np.linalg.inv(m4(*A2T[n]))
for s in 'LR':
    sg = 1 if s == 'L' else -1; u, f, h = (f'DEF-{k}.{s}' for k in ('upper_arm', 'forearm', 'hand')); a, b, c = (JM[k + '.' + s] for k in ('upper_arm', 'forearm', 'hand')); el = (POSE[u] @ [*H[f], 1])[:3]
    d = unit(np.array([sg * .20, -.34, -1.])); x = sg * d; bk = unit(np.array([sg * .75, -.55, .1])); bk = unit(bk - d * bk.dot(d)); T_ = np.stack([dirn(f), np.array([0, 0, 1.]), np.cross(dirn(f), [0, 0, 1.])], 1); A_1 = np.stack([d, bk, np.cross(d, bk)], 1); R = A_1 @ np.linalg.inv(T_); POSE[f] = m4(R, el - R @ H[f]); POSE[h] = POSE[f]
    for g, k in FING.items():
        for i in range(3): POSE[f'DEF-{k}.0{i + 1}.{s}'] = POSE[h] @ m4(*HAND[s]['hand']) @ np.linalg.inv(m4(*HAND[s][f'{g}{i + 1}']))
for b in sorted(BN, key=lambda b: len(b.parent_recursive)):
    if b.name in POSE:
        pb = RIG.pose.bones[b.name]; m = POSE[b.name] @ np.array(b.matrix_local); q = m.copy(); U, _, Vt = np.linalg.svd(q[:3, :3]); q[:3, :3] = U @ Vt; pb.matrix = Matrix(q.tolist()); C.view_layer.update()
for b in BN:
    pb = RIG.pose.bones[b.name]; pb.rotation_mode = 'QUATERNION'
    for fr in (0, 30): pb.keyframe_insert('rotation_quaternion', frame=fr); pb.keyframe_insert('location', frame=fr)
RIG.animation_data.action = bpy.data.actions['A_TPose']; RIG.animation_data.action_slot = bpy.data.actions['A_TPose'].slots[0]; C.scene.frame_set(0)
if os.environ.get('BLEND'): bpy.ops.wm.save_as_mainfile(filepath=os.environ['BLEND'])
bpy.ops.object.select_all(action='SELECT'); bpy.ops.export_scene.gltf(filepath=OUT, export_yup=True, export_animations=True, export_animation_mode='ACTIONS', export_force_sampling=False, export_optimize_animation_size=True, export_tangents=False, export_image_format='AUTO', export_extras=False); print('SAVED', OUT, os.path.getsize(OUT) // 1024, 'KB')
