"""Builds and animates the realistic first-person hands:  python3 tools/build_hands.py   (needs: pip install bpy)

Camera space is +X right, +Y forward, +Z up, in metres. Weapon space has the barrel along +Y.
Hand space (used by real_hand.npz) is x = towards the fingers, y = towards the index finger, z = out of the palm.
"""
import bpy, math, os, sys
import numpy as np
from mathutils import Matrix, Vector, Euler
from mathutils.bvhtree import BVHTree
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'
SRC = ROOT + 'tools/hands_source/'
OUT = os.environ.get('OUT') or ROOT + 'assets/player/arms/fps_hands.glb'
FPS = 30
rad = math.radians
unit = lambda v: np.asarray(v, float) / np.linalg.norm(v)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.render.fps = FPS
COL = bpy.context.scene.collection

# ---- small matrix helpers (numpy 4x4)
def T4(p): m = np.eye(4); m[:3, 3] = p; return m
def R4(axis, deg):
    a = unit(axis); c, s = math.cos(rad(deg)), math.sin(rad(deg)); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    m = np.eye(4); m[:3, :3] = np.eye(3) + s * K + (1 - c) * K @ K; return m
def about(p, axis, deg): return T4(p) @ R4(axis, deg) @ T4(-np.asarray(p))
def tf(p, r=(0, 0, 0)): return T4(p) @ R4((0, 0, 1), r[2]) @ R4((1, 0, 0), r[0]) @ R4((0, 1, 0), r[1])   # pitch, roll, yaw
def ap(m, p): return np.asarray(p) @ m[:3, :3].T + m[:3, 3]
def mix(a, b, u):
    if u <= 0: return a
    if u >= 1: return b
    qa, qb = Matrix(a[:3, :3].tolist()).to_quaternion(), Matrix(b[:3, :3].tolist()).to_quaternion()
    m = np.eye(4); m[:3, :3] = np.array(qa.slerp(qb, u).to_matrix()); m[:3, 3] = a[:3, 3] * (1 - u) + b[:3, 3] * u; return m
def curve(ks, t):
    """Smooth curve through (time, value) keys that never overshoots them."""
    ts = [k[0] for k in ks]; vs = np.array([np.atleast_1d(k[1]) for k in ks], float)
    if t <= ts[0]: return vs[0]
    if t >= ts[-1]: return vs[-1]
    k = next(i for i in range(len(ts) - 1) if t <= ts[i + 1]); h = np.diff(ts); d = np.diff(vs, axis=0) / h[:, None]
    def m(i):
        if i == 0 or i == len(ts) - 1: return np.zeros(vs.shape[1])
        a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]; o = np.zeros(vs.shape[1]); ok = d[i - 1] * d[i] > 0
        o[ok] = (a + b) / (a / d[i - 1][ok] + b / d[i][ok]); return o
    u = (t - ts[k]) / h[k]
    return (2*u**3 - 3*u*u + 1) * vs[k] + (u**3 - 2*u*u + u) * h[k] * m(k) + (3*u*u - 2*u**3) * vs[k+1] + (u**3 - u*u) * h[k] * m(k+1)
one = lambda ks, t: float(curve(ks, t)[0])

# ---- hand data
HD = np.load(SRC + 'real_hand.npz'); HP = HD['P'].astype(float); HT = HD['T']; HUV = HD['uv']; HW = HD['W'].astype(float)
FING = ['thumb', 'index', 'middle', 'ring', 'pinky']; JO = {g: HD['J_' + g] for g in FING}; NAMES = [str(n) for n in HD['names']]
NAILDIR = dict(thumb=(-.07, .97, .23), index=(.77, .01, -.63), middle=(.9, -.07, -.42), ring=(.91, .05, -.41), pinky=(.92, .07, -.38))
HINGE = {}
for g in FING:
    a = unit(JO[g][3] - JO[g][2]); tipk = unit(np.cross(a, -np.array(NAILDIR[g])))      # turning about this moves the tip away from its nail
    b = unit(np.cross(unit(JO[g][1] - JO[g][0]), unit(JO[g][2] - JO[g][1])))
    HINGE[g] = [tipk] * 3 if g == 'thumb' else [unit(b + tipk * .5)] * 3
FRAME = {'R': np.array([[0, 1, 0], [-1, 0, 0], [0, 0, -1.]]).T, 'L': np.array([[0, 1, 0], [1, 0, 0], [0, 0, -1.]]).T}     # hand space -> rest pose
WRIST = {'R': np.array([.2, .3, 0]), 'L': np.array([-.2, .3, 0])}
def K4(s): m = np.eye(4); m[:3, :3] = FRAME[s]; m[:3, 3] = WRIST[s]; return m
def fk(pose):
    """pose: finger -> 4 angles in degrees, added to the relaxed model. Fingers: spread, base, middle, tip. Thumb: away from the palm, base, middle, tip."""
    out = {}
    for g in FING:
        sp, *an = pose[g]; cur = about(JO[g][0], (0, 0, 1) if g != 'thumb' else (0, -1, 0), sp)
        for i in range(3):
            cur = cur @ about(JO[g][i], HINGE[g][i], an[i]); out[f'{g}{i + 1}'] = cur
    return out
dom = HW.argmax(1); rng = np.random.default_rng(1); SAMP = {}
for i, n in enumerate(NAMES):
    v = np.where((dom == i) & (HW[:, i] > .6))[0]
    SAMP[n] = HP[rng.choice(v, min(len(v), 90), replace=False)] if len(v) else np.zeros((0, 3))
nrm = np.zeros_like(HP); fn = np.cross(HP[HT[:, 1]] - HP[HT[:, 0]], HP[HT[:, 2]] - HP[HT[:, 0]])
for k in range(3): np.add.at(nrm, HT[:, k], fn)
nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
palmv = np.where((dom == 0) & (nrm[:, 2] > .5) & (HP[:, 0] > .02))[0]; PALM = HP[palmv[::max(1, len(palmv) // 250)]]
def skin_hand(pose, m, sel=slice(None)):
    HP, HW = globals()['HP'][sel], globals()['HW'][sel]
    X = fk(pose); acc = HW[:, :1] * HP + HW[:, 1:2] * HP
    for i, n in enumerate(NAMES[2:], 2): acc = acc + HW[:, i:i+1] * ap(X[n], HP)
    return ap(m, acc)
def depth(bvhs, pts, reach=.012):
    """How far each point is inside the nearest surface; negative when outside."""
    o = np.full(len(pts), -reach)
    for b in bvhs:
        for i, p in enumerate(pts):
            l, n, _, d = b.find_nearest(Vector(p), reach)
            if l is not None:
                q = -(Vector(p) - l).dot(n); o[i] = max(o[i], d if q > 0 else -d)
    return o
def place(side, point, f, c, bvhs, at=(.065, 0.), press=.0015):
    """Puts the palm on an item: f = finger direction, c = palm direction; slides it in until the palm presses the surface."""
    f = unit(f); c = np.asarray(c, float); c = unit(c - f * f.dot(c)); return _place(point, f, np.cross(c, f) * (-1 if side == 'R' else 1), bvhs, at, press, side)
def _place(point, f, q, bvhs, at, press, side):
    c = np.cross(f, q) * (-1 if side == 'R' else 1); F = np.array([f, q, c]).T; best = None
    for off in np.arange(.07, -.005, -.001):
        m = np.eye(4); m[:3, :3] = F; m[:3, 3] = np.asarray(point) - F @ np.array([at[0], at[1], off])
        if depth(bvhs, ap(m, PALM)).max() > press: break
        best = m
    print('  palm offset', round(off, 3)); return best
def close(m, bvhs, start, ratio=(1, 1.1, .7), limit=(75, 95, 55), fingers=FING[1:], skin=.0006):
    pose = {g: list(v) for g, v in start.items()}
    for g in fingers:
        live = [True] * 3
        for _ in range(110):
            if not any(live): break
            for i in range(3):
                if live[i]: pose[g][i + 1] += ratio[i]; live[i] = pose[g][i + 1] < limit[i]
            X = fk(pose)
            for i in (2, 1, 0):
                if depth(bvhs, ap(m @ X[f'{g}{i + 1}'], SAMP[f'{g}{i + 1}']), .006).max() > skin:
                    for k in range(i + 1):
                        if live[k]: pose[g][k + 1] -= ratio[k]; live[k] = False
                    break
    return pose
def reach(m, bvhs, pose, g, target, lim, pad=None, stay=.02):
    """Bends one finger so its pad lands on a target point without going through anything."""
    j = JO[g]; pad = (j[2] * .15 + j[3] * .85) - np.array(NAILDIR[g]) * .007 if pad is None else pad; p0 = list(pose[g])
    def cost(a):
        X = fk({**pose, g: a}); d = np.linalg.norm(ap(m @ X[g + '3'], pad) - target); pen = 0
        for i in (1, 2, 3): pen += max(0, depth(bvhs, ap(m @ X[f'{g}{i}'], SAMP[f'{g}{i}'][::2]), .006).max() - .0008)
        return d + pen * 4 + stay * 1e-3 * sum(abs(x - y) for x, y in zip(a, p0))
    a = p0; c = cost(a); st = 16.
    while st > .7:
        hit = False
        for i in range(4):
            for s in (st, -st):
                b = list(a); b[i] += s
                if lim[i][0] <= b[i] <= lim[i][1]:
                    k = cost(b)
                    if k < c: a, c, hit = b, k, True
        if not hit: st /= 2
    print('  reach', g, [round(x) for x in a], 'miss mm', round(c * 1000, 1)); return {**pose, g: a}

# ---- pistol, its light, and the magazines
def import_gltf(path):
    old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path); bpy.context.view_layer.update(); return [o for o in set(bpy.data.objects) - old]
rz = Matrix.Rotation(rad(90), 4, 'Z'); BONEOF = {'Pistol_Slide': 'slide', 'Pistol_Slide4': 'slide', 'Pistol_Magazine.001': 'magazine', 'Pistol_Trigger': 'trigger', 'Pistol_Hammer': 'hammer'}
new = import_gltf(ROOT + 'assets/player/pistol/animatable_pistol/animatable_pistol.glb'); parts = []
def tag(o, g): o.vertex_groups.clear(); o.vertex_groups.new(name=g).add(range(len(o.data.vertices)), 1, 'REPLACE')
for o in new:
    if o.type != 'MESH' or o.name == 'Pistol_Magazine': continue
    m = o.matrix_world.copy(); o.parent = None; o.data = o.data.copy(); o.data.transform(rz @ m); o.matrix_world = Matrix(); g = BONEOF.get(o.name, 'weapon'); tag(o, g); o['bone'] = g; parts.append(o)
    if g == 'magazine':
        o2 = o.copy(); o2.data = o.data.copy(); COL.objects.link(o2); tag(o2, 'magazine2'); o2['bone'] = 'magazine2'; parts.append(o2)
def bvh_of(objs, m=None):
    vs, fs = [], []
    for o in objs:
        n = len(vs); vs += [((m or Matrix()) @ v.co)[:] for v in o.data.vertices]; fs += [[n + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(vs, fs)
frame_parts = [o for o in parts if o['bone'] in ('weapon', 'slide')]; mag = next(o for o in parts if o['bone'] == 'magazine')
co = np.array([v.co for o in frame_parts for v in o.data.vertices]); print('PISTOL', co.min(0).round(3), co.max(0).round(3))
under = co[(co[:, 1] > .07) & (co[:, 1] < .14)][:, 2].min(); print('under barrel z', round(float(under), 4))
def principled(n, col, rough, metal=0., emit=None):
    m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emit: b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = 1.
    return m
def lathe(prof, seg, y0):   # profile of (y, radius) turned about the Y axis
    vs = [(r * math.cos(2*math.pi*k/seg), y0 + y, LZ + r * math.sin(2*math.pi*k/seg)) for y, r in prof for k in range(seg)]
    return vs, [(i*seg+k, i*seg+(k+1) % seg, (i+1)*seg+(k+1) % seg, (i+1)*seg+k) for i in range(len(prof)-1) for k in range(seg)]
def add(n, vs, fs, mt, bevel=0):
    me = bpy.data.meshes.new(n); me.from_pydata(vs, [], fs); o = bpy.data.objects.new(n, me); COL.objects.link(o); me.materials.append(mt)
    bpy.context.view_layer.objects.active = o; bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
    if bevel: b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = 3; bpy.ops.object.modifier_apply(modifier='b')
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.shade_smooth_by_angle(angle=rad(35)); me.uv_layers.new(name='UVMap'); tag(o, 'weapon'); o['bone'] = 'weapon'; parts.append(o); return o
black, lens = principled('LightBody', (.022, .023, .025), .5, .3), principled('LightLens', (.9, .95, 1), .08, 0, (1, .95, .85))
LZ = under - .0135; LY = .092
def box(a, b): (x0, y0, z0), (x1, y1, z1) = a, b; return [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
lt = [add('LightBox', *box((-.0125, LY - .034, LZ - .010), (.0125, LY + .012, LZ + .0125)), black, .003)]
lt.append(add('LightRail', *box((-.0105, LY - .026, LZ + .009), (.0105, LY + .008, LZ + .0175)), black, .001))
lt.append(add('LightHead', *lathe([(0, .0085), (.002, .0118), (.010, .0122), (.0105, .0112), (.0125, .0112), (.013, .0122), (.0155, .0122), (.016, .0112), (.018, .0112), (.0185, .0128), (.034, .0132), (.035, .0126), (.035, .0112), (.031, .0106)], 40, LY + .008), black))
lt.append(add('LightLens', *lathe([(0, 0.0001), (0, .0109)], 32, LY + .0392), lens))
lt.append(add('LightSwitch', *box((-.0165, LY - .041, LZ - .003), (.0165, LY - .033, LZ + .004)), black, .0015))
GUN = bvh_of(frame_parts + lt); MAGB = bvh_of([mag])

# ---- grips
REST = {g: [0, 0, 0, 0] for g in FING}
OPENP = {'thumb': [0, -8, -12, -12], 'index': [3, -22, -26, -14], 'middle': [0, -22, -28, -16], 'ring': [-2, -22, -26, -18], 'pinky': [-4, -20, -24, -16]}
START = {'thumb': [0, -10, -10, -8], 'index': [0, -25, -25, -20], 'middle': [0, -25, -28, -22], 'ring': [0, -25, -26, -22], 'pinky': [0, -25, -25, -20]}
print('right hand on the pistol')
WEB = np.where(((dom == 0) | (dom == NAMES.index('thumb1'))) & (HP[:, 0] > .0))[0]; WEB = WEB[::max(1, len(WEB) // 500)]
PHI = 20; WX = .004; WZ = .107; TH0 = [32, -8, -5, -5]
def seat(phi, web, tilt=.05, press=.003):
    """Firing hand: the web between thumb and index finger slides forward onto the backstrap, high under the beavertail."""
    c = np.array([-math.cos(rad(phi)), math.sin(rad(phi)), 0]); f = unit(np.array([math.sin(rad(phi)), math.cos(rad(phi)), -tilt])); c = unit(c - f * f.dot(c)); F = np.array([f, -np.cross(c, f) * 1., c]).T
    F[:, 1] = np.cross(f, c); m = np.eye(4); m[:3, :3] = F; m[:3, 3] = np.asarray(web) - F @ np.array([.050, .022, .024])
    print('  index base to trigger mm', round(1000 * np.linalg.norm(ap(m, JO['index'][0]) - np.array([.002, .029, .107])))); return m
GR = seat(PHI, (WX, -.050, WZ))
PR = close(GR, [GUN], START, fingers=['middle', 'ring', 'pinky'])
PR = reach(GR, [GUN], {**PR, 'index': [0, 10, 10, 5]}, 'index', np.array([.002, .029, .107]), [(-14, 14), (-35, 60), (-30, 80), (-20, 45)])
PR = reach(GR, [GUN], {**PR, 'thumb': TH0}, 'thumb', np.array([-.0165, .022, .1185]), [(-10, 55), (-35, 45), (-30, 45), (-25, 60)])
PR['thumb'][0] += 2.5     # keeps the frame's edges from poking through the thumb
RH = skin_hand(PR, GR); RB = BVHTree.FromPolygons(RH.tolist(), HT[:, ::-1].tolist())
print('left hand supporting')
GS = place('L', (-.020, .004, .066), (.45, .84, -.32), (.88, -.47, 0), [GUN, RB], at=(.066, .002), press=.004)
PS = close(GS, [GUN, RB], START); PS = reach(GS, [GUN, RB], {**PS, 'thumb': [-25, -30, -8, -10]}, 'thumb', np.array([-.030, .056, .100]), [(-45, 20), (-65, 20), (-35, 30), (-30, 40)], stay=.05)
print('left hand on a magazine')
AX = unit((0, .3, 1)); MB = np.array([0, -.06, 0])       # magazine direction and bottom, in pistol space
RELOAD = tf((.09, .30, -.075), (48, 20, 48))[:3, :3]       # how the pistol is held during a reload; the grip below is given as the camera sees it
GM = place('L', MB + AX * .004, RELOAD.T @ np.array((.60, .70, .40)), RELOAD.T @ np.array((.55, -.60, .55)), [MAGB], at=(.066, .002))
PM = close(GM, [MAGB], START); PM = reach(GM, [MAGB], {**PM, 'thumb': [45, 0, -6, -6]}, 'thumb', MB + AX * .055 + np.array([-.0085, -.002, 0]), [(-10, 55), (-35, 45), (-30, 45), (-25, 60)])
S1 = .0095
MAG2 = [bvh_of([mag], Matrix.Translation((d, 0, 0))) for d in (-S1, S1)]
print('left hand on two magazines')
PM2 = close(GM @ T4((0, 0, 0)), MAG2, START); PM2['thumb'] = PM['thumb']; GM2 = T4((-S1, 0, 0)) @ GM
PM2 = close(GM2, MAG2, START); PM2 = reach(GM2, MAG2, {**PM2, 'thumb': PM['thumb']}, 'thumb', MB + AX * .055 + np.array([-.0085 - S1, -.002, 0]), [(-10, 55), (-35, 45), (-30, 45), (-25, 60)])
def blend(*pw):
    s = sum(w for _, w in pw); return {g: [sum(p[g][i] * w for p, w in pw) / s for i in range(4)] for g in FING}

# ---- skeleton: every bone rests unrotated, so poses are plain matrices
L1, L2 = .30, .265; HEAD = {'root': (0, 0, 0)}; PAR = {'root': None}
for s in 'RL':
    w = WRIST[s]; HEAD['upper_arm.' + s] = w - np.array([0, L1 + L2, 0]); HEAD['forearm.' + s] = w - np.array([0, L2, 0]); HEAD['hand.' + s] = w; PAR['upper_arm.' + s] = 'root'; PAR['forearm.' + s] = 'upper_arm.' + s; PAR['hand.' + s] = 'forearm.' + s
    for g in FING:
        for i in range(3): n = f'{g}{i+1}.{s}'; HEAD[n] = ap(K4(s), JO[g][i]); PAR[n] = 'hand.' + s if i == 0 else f'{g}{i}.{s}'
HEAD.update(weapon=(0, 0, 0), slide=(0, .139, .137), magazine=(0, -.055, .004), magazine2=(0, -.055, .004), trigger=(0, .022, .113), hammer=(0, -.054, .125), muzzle=(0, .158, .137), beam=(0, LY + .043, LZ))
for b in ('slide', 'magazine', 'magazine2', 'trigger', 'hammer', 'muzzle', 'beam'): PAR[b] = 'weapon'
PAR['weapon'] = 'root'; ad = bpy.data.armatures.new('Arms'); A = bpy.data.objects.new('Arms', ad); COL.objects.link(A); bpy.context.view_layer.objects.active = A; bpy.ops.object.mode_set(mode='EDIT')
for b, h in HEAD.items(): e = ad.edit_bones.new(b); e.head = h; e.tail = Vector(h) + Vector((0, .02, 0)); e.roll = 0
for b, p in PAR.items():
    if p: ad.edit_bones[b].parent = ad.edit_bones[p]
bpy.ops.object.mode_set(mode='OBJECT')
def solve(w, hl, pl, pr=None, slide=0, mag=None, mag2=None, trig=0, ham=0, gr=None):
    """w: pistol. hl, pl: left hand matrix and finger pose. Returns each bone's movement from rest, in camera space."""
    X = {'root': np.eye(4), 'weapon': w}
    for s, G, pose in (('R', w @ (GR if gr is None else gr), pr or PR), ('L', hl, pl)):
        Ki = np.linalg.inv(K4(s)); M = G @ Ki; X['hand.' + s] = M
        for n, c in fk(pose).items(): X[f'{n}.{s}'] = G @ c @ Ki
        sg = 1 if s == 'R' else -1; wr = G[:3, 3]; sh = np.array([.21 * sg, -.10, -.30]); d = wr - sh; mx = (L1 + L2) * .985
        if np.linalg.norm(d) > mx: sh = wr - unit(d) * mx; d = wr - sh
        D = np.linalg.norm(d); a = (L1 * L1 - L2 * L2 + D * D) / (2 * D); hh = math.sqrt(max(0, L1 * L1 - a * a)); n = d / D; pole = np.array([.8 * sg, -.1, -1.]); pole = unit(pole - n * pole.dot(n)); el = sh + n * a + pole * hh
        def aim(b, p0, p1, up):   # rest: along +Y, back of the hand along +Z
            y = unit(p1 - p0); z = unit(up - y * y.dot(up)); x = np.cross(y, z); m = np.eye(4); m[:3, :3] = np.array([x, y, z]).T; m[:3, 3] = p0; return m @ T4(-np.asarray(HEAD[b]))
        back = M[:3, :3] @ np.array([0, 0, 1.]); X['forearm.' + s] = aim('forearm.' + s, el, wr, back)
        y = unit(el - sh); tw = unit(back - y * y.dot(back)); X['upper_arm.' + s] = aim('upper_arm.' + s, sh, el, tw)
    p = np.asarray(HEAD['trigger']); q = np.asarray(HEAD['hammer'])
    X.update(slide=w @ T4((0, -slide, 0)), magazine=w if mag is None else mag, magazine2=w @ T4((0, -.3, -1.5)) if mag2 is None else mag2, trigger=w @ about(p, (1, 0, 0), trig), hammer=w @ about(q, (1, 0, 0), ham), muzzle=w, beam=w); return X
def clip(name, n, fn):
    prev = {}; A.animation_data_create(); act = bpy.data.actions.new(name); act.use_fake_user = True; A.animation_data.action = act
    for f in range(n + 1):
        X = solve(**fn(f))
        for b, p in PAR.items():
            if p is None: continue
            pb = A.pose.bones[b]; h = np.asarray(HEAD[b]); hp = np.asarray(HEAD[p]); L = np.linalg.inv(X[p] @ T4(hp)) @ X[b] @ T4(h); l, q, _ = Matrix(L.tolist()).decompose(); pb.rotation_mode = 'QUATERNION'
            if b in prev and q.dot(prev[b]) < 0: q.negate()
            prev[b] = q.copy(); pb.location = l - Vector(h - hp); pb.rotation_quaternion = q; pb.keyframe_insert('location', frame=f); pb.keyframe_insert('rotation_quaternion', frame=f)
    print('CLIP', name, n)

exec(open(ROOT + 'tools/hand_clips.py').read())

# ---- meshes
def bind(o):
    o.parent = A; o.modifiers.new('Armature', 'ARMATURE').object = A
def texmat(n, alb, nor=None, orm=None, rough=.9):
    m = bpy.data.materials.new(n); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = 0
    def tex(f, data): t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(SRC + f); t.image.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; return t
    nt.links.new(tex(alb, 0).outputs[0], b.inputs['Base Color'])
    if nor: k = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tex(nor, 1).outputs[0], k.inputs[1]); nt.links.new(k.outputs[0], b.inputs['Normal'])
    if orm: k = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(tex(orm, 1).outputs[0], k.inputs[0]); nt.links.new(k.outputs[1], b.inputs['Roughness']); nt.links.new(k.outputs[2], b.inputs['Metallic'])
    return m
def clean(o):
    """Removes sliver triangles, in space or in the texture layout; they render as black dots."""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.triangulate(bm, faces=bm.faces); uv = bm.loops.layers.uv.active
    for _ in range(4):
        es = set()
        for f in bm.faces:
            a, b, c = (l[uv].uv for l in f.loops); d1, d2 = b - a, c - a
            if f.calc_area() < 2e-9 or abs(d1.x * d2.y - d1.y * d2.x) < 2e-9: es.add(min(f.edges, key=lambda e: e.calc_length()))
        if not es: break
        bmesh.ops.collapse(bm, edges=list(es), uvs=True); bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges); bmesh.ops.triangulate(bm, faces=bm.faces)
    for _ in range(2):                          # folded triangles: relax the spot until its normals agree
        bm.normal_update(); vs = {v for f in bm.faces for v in f.verts if min(a.normal.dot(b.normal) for a in f.verts for b in f.verts) < .1}
        if not vs: break
        vs |= {e.other_vert(v) for v in list(vs) for e in v.link_edges}; print('  relaxing', len(vs), 'points'); bmesh.ops.smooth_vert(bm, verts=list(vs), factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.to_mesh(o.data); bm.free()
SKIN = texmat('Skin', 'hand_skin.jpg', 'hand_skin_n.jpg', 'hand_skin_orm.jpg'); CLOTH = texmat('Sleeve', 'sleeve.jpg', 'sleeve_n.jpg')
for s in 'RL':
    me = bpy.data.meshes.new('Hand_' + s); me.from_pydata(ap(K4(s), HP).tolist(), [], (HT[:, ::-1] if s == 'R' else HT).tolist()); me.uv_layers.new(name='UVMap').data.foreach_set('uv', (HUV[:, ::-1] if s == 'R' else HUV).reshape(-1)); me.materials.append(SKIN); o = bpy.data.objects.new('Hand_' + s, me); COL.objects.link(o)
    for i, n in enumerate(NAMES):
        v = o.vertex_groups.new(name=f'{n}.{s}')
        for k in np.where(HW[:, i] > .004)[0]: v.add([int(k)], float(HW[k, i]), 'REPLACE')
    bpy.context.view_layer.objects.active = o; dm = o.modifiers.new('d', 'DECIMATE'); dm.ratio = .4; bpy.ops.object.modifier_apply(modifier='d'); clean(o); o.data.shade_smooth(); print('HAND', s, len(o.data.polygons)); bind(o)
    # jacket sleeve: a tube from the cuff to the shoulder, with folds that gather at the elbow
    NU, NV = 72, 120; LEN = L1 + L2 - .012; r0 = np.random.default_rng(3 if s == 'R' else 8); ph = r0.random(40) * 6.283; vs = []; uvs = []; ww = []
    for j in range(NV + 1):
        t = j / NV; d = t * LEN; el = math.exp(-((d - L2) / .075) ** 2); base = .0325 + .020 * (1 - math.exp(-d / .07)) + .012 * t
        for i in range(NU + 1):
            a = 2 * math.pi * i / NU; ca, sa = math.cos(a), math.sin(a); f = 0
            for k, (am, fd, fa, sk) in enumerate([(.0032, 52, 1, 1.1), (.0026, 83, 2, -.8), (.0017, 131, 3, .7), (.0011, 210, 2, 1.9), (.0022, 31, 1, 2.2)]):
                f += am * (1 - abs(math.sin(.5 * (d * fd + sk * math.sin(a * fa + ph[k]) * 1.6 + ph[k + 9]))) ** .7 * 1.7)
            f *= (.35 + 1.5 * el + .8 * math.exp(-((d - .05) / .04) ** 2)) * min(1, max(0, (d - .022) / .02))
            cuff = .0022 if d < .020 else (-.0012 if d < .024 else 0); r = base + f + cuff - (.003 if j == 0 else 0)
            vs.append((WRIST[s][0] + ca * r * 1.10, WRIST[s][1] - .010 - d, sa * r * .92 - .002)); uvs.append((3 * i / NU, d / .09))
            e = min(1, max(0, (d + .010 - (L2 - .05)) / .10)); ww.append(e * e * (3 - 2 * e))
    nv = len(vs)
    for i in range(NU + 1): a = 2 * math.pi * i / NU; vs.append((WRIST[s][0] + math.cos(a) * .029 * 1.1, WRIST[s][1] - .045, math.sin(a) * .029 * .92)); uvs.append((3 * i / NU, .3)); ww.append(0)
    q = lambda j, i: j * (NU + 1) + i
    fs = [(q(j, i), q(j, i + 1), q(j + 1, i + 1), q(j + 1, i)) for j in range(NV) for i in range(NU)] + [(nv + i, nv + i + 1, i + 1, i) for i in range(NU)]
    me = bpy.data.meshes.new('Sleeve_' + s); me.from_pydata(vs, [], fs); ul = me.uv_layers.new(name='UVMap'); ul.data.foreach_set('uv', np.array([uvs[l.vertex_index] for l in me.loops]).reshape(-1)); me.materials.append(CLOTH); me.shade_smooth()
    if np.dot(me.polygons[NU * 60].normal, np.array(me.polygons[NU * 60].center) - np.array([WRIST[s][0], me.polygons[NU * 60].center[1], 0])) < 0: me.flip_normals()
    o = bpy.data.objects.new('Sleeve_' + s, me); COL.objects.link(o); vf, vu = o.vertex_groups.new(name='forearm.' + s), o.vertex_groups.new(name='upper_arm.' + s)
    for i, x in enumerate(ww):
        if x < .999: vf.add([i], 1 - x, 'REPLACE')
        if x > .001: vu.add([i], x, 'REPLACE')
    bind(o)
bpy.ops.object.select_all(action='DESELECT')
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active = next(o for o in parts if o.name == 'Pistol_Frame'); bpy.ops.object.join(); G = bpy.context.object; G.name = G.data.name = 'Pistol'; G.modifiers.clear(); bind(G)
import bmesh                                    # the pistol model has slivers and unmapped triangles that render as black dots
bm = bmesh.new(); bm.from_mesh(G.data); bmesh.ops.triangulate(bm, faces=bm.faces); uvl = bm.loops.layers.uv.active; dead = []
for f in bm.faces:
    a, b, c = (l[uvl].uv for l in f.loops)
    if f.calc_area() < 1e-10: dead.append(f)
    elif abs((b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)) < 1e-9:
        m0 = (a + b + c) / 3
        for l, d in zip(f.loops, ((0, 0), (.0008, 0), (0, .0008))): l[uvl].uv = m0 + Vector(d)
print('pistol: removed', len(dead), 'sliver triangles'); bmesh.ops.delete(bm, geom=dead, context='FACES_ONLY'); bm.to_mesh(G.data); bm.free(); G.data.shade_smooth_by_angle(angle=rad(40)) if hasattr(G.data, 'shade_smooth_by_angle') else None
for o in list(bpy.data.objects):
    if o is not A and o.parent is not A: bpy.data.objects.remove(o)
A.animation_data.action = bpy.data.actions['idle']; bpy.context.scene.frame_set(0)
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_animations=True, export_animation_mode='ACTIONS', export_image_format='JPEG', export_jpeg_quality=92, export_optimize_animation_size=True, export_tangents=False); print('SAVED', OUT, os.path.getsize(OUT) // 1000, 'KB')
