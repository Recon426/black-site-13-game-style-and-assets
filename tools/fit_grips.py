"""Fits both hands to the pistol and saves tools/hands_source/grips.npz. Run by:  FIT=1 python3 tools/build_hands.py
What a proper two-handed, thumbs-forward grip looks like (shooting instructors and service manuals agree on these points):
 firing hand   web pushed up into the beavertail, palm on the back strap, barrel in line with the forearm, middle finger tight under the
               trigger guard, pad of the index finger on the trigger, thumb forward and below the slide and slide stop
 support hand  wrist turned down, palm filling the bare left grip panel, index finger up under the trigger guard, fingers layered over the
               firing fingers, thumb forward on the frame, ahead of and below the firing thumb; neither thumb behind or on the slide
"""
import multiprocessing
from scipy.optimize import minimize
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from scipy.ndimage import map_coordinates
G0, GH, GN = np.array([-.085, -.115, -.03]), .0015, (114, 160, 134)
gx = np.stack(np.meshgrid(*[G0[k] + GH * np.arange(GN[k]) for k in range(3)], indexing='ij'), -1).reshape(-1, 3)
def field(v, f):
    """Signed distance to a dense closed mesh on a grid: negative inside."""
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]; n = np.cross(b - a, c - a); vn = np.zeros_like(v)
    for k in range(3): np.add.at(vn, f[:, k], n)
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-15; d, i = cKDTree(v).query(gx, workers=-1); return (d * np.where(((gx - v[i]) * vn[i]).sum(1) < 0, -1, 1)).reshape(GN).astype(np.float32)
def look(F, p): return map_coordinates(F, ((p - G0) / GH).T, order=1, mode='nearest')
SEG = [(g, i) for g in FING for i in (1, 2, 3)]; r1 = np.random.default_rng(4); ALLP, PADP, UPP = {}, {}, {}
for g, i in SEG:
    v = np.where((dom == NAMES.index(f'{g}{i}')) & (HW.max(1) > .6))[0]; pn = nrm[v] @ -unit(NAILDIR[g]) if i == 3 else nrm[v] @ unit(np.cross(HINGE[g][0], JO[g][i] - JO[g][i - 1]))
    pick = lambda w, k: HP[r1.choice(w, min(len(w), k), replace=False)] if len(w) else HP[:0]
    ALLP[g, i] = pick(v, 70); PADP[g, i] = pick(v[pn > .6], 35); UPP[g, i] = pick(v[nrm[v][:, 1] > .8], 30)
PALMN = np.where((HW[:, 0] + HW[:, 1] + HW[:, NAMES.index('thumb1')] > .5) & (HP[:, 0] > -.01))[0]; PALMN = PALMN[~((HP[PALMN, 0] > .055) & (HP[PALMN, 2] > .002) & (HP[PALMN, 2] < .034) & (HP[PALMN, 1] > 0))]; BODY = HP[r1.choice(PALMN, 600, replace=False)]      # the soft web may fold round the tail
WEBS = np.where((dom == 0) | (dom == 1) | (dom == NAMES.index('thumb1')))[0]; WEBS = HP[WEBS[HP[WEBS, 1] > .015]][::12]
heel = np.where((dom <= 1) & (nrm[:, 2] > .5) & (HP[:, 0] > .015) & (HP[:, 0] < .085))[0]; HEEL = HP[r1.choice(heel, 200, replace=False)]
def unpack(x, m0):
    m = np.eye(4); m[:3, :3] = Rotation.from_rotvec(x[3:6]).as_matrix() @ m0[:3, :3]; m[:3, 3] = m0[:3, 3] + x[:3] * .01; return m, {g: list(x[6 + 4 * k:10 + 4 * k] * 10) for k, g in enumerate(FING)}
LO = {'thumb': (-45, -45, -35, -30), 'index': (-10, -35, -30, -18), 'middle': (-6, -35, -30, -18), 'ring': (-8, -35, -30, -18), 'pinky': (-12, -35, -30, -18)}; HI = {'thumb': (40, 35, 35, 50), **{g: (8, 65, 75, 45) for g in FING[1:]}}
def fit(name, F, m0, p0, extra, starts=12, touch=dict(middle=1, ring=1, pinky=1), soft=.0015, palm=1., lock=()):
    def cost(x, parts=False):
        m, pose = unpack(x, m0); X = fk(pose); c = {}
        wp_ = {k: ap(m @ X[f'{k[0]}{k[1]}'], ALLP[k]) for k in SEG}; q = look(F, np.concatenate(list(wp_.values()))); c['inside'] = 60 * (np.maximum(0, -q - .0006) * 1000).__pow__(2).mean()
        c['palm in'] = 60 * ((np.maximum(0, -look(F, ap(m, BODY)) - soft) * 1000) ** 2).mean(); c['palm'] = palm * np.minimum(np.abs(look(F, ap(m, HEEL))) * 1000, 14).mean()
        c['touch'] = sum(w * np.abs(look(F, ap(m @ X[f'{g}{i}'], PADP[g, i])) * 1000).mean() * (.5, .8, 1.)[i - 1] for g, w in touch.items() for i in (1, 2, 3))
        J = {g: np.array([ap(m @ X[f'{g}{min(i + 1, 3)}'], JO[g][i]) for i in range(4)]) for g in FING}; s = np.linspace(0, 1, 5)[:, None]
        L = {g: np.concatenate([j[i] * (1 - s) + j[i + 1] * s for i in range(3)]) for g, j in J.items()}; e = 0
        for a, b in zip(FING[1:4], FING[2:]):
            d = np.linalg.norm(L[a][:, None] - L[b][None], axis=2).min(1)[4:] * 1000; e += (np.maximum(0, 15.5 - d) ** 2).mean() * 3 + (.4 * np.maximum(0, d - 18) ** 2).mean() * (a != 'index' or name == 'support')
        c['fingers apart'] = e; c['joints'] = sum(.004 * (pose[g][3] - .55 * pose[g][2]) ** 2 + .02 * pose[g][0] ** 2 for g in FING[1:]) * .3 + .0006 * sum(a * a for a in pose['thumb'])
        c['stay'] = .6 * (x[:3] ** 2).sum() + 12 * (x[3:6] ** 2).sum(); c.update(extra(m, pose, X, J, F)); return c if parts else sum(c.values())
    x0 = np.concatenate([np.zeros(6), np.array([p0[g] for g in FING], float).reshape(-1) / 10]); bnd = [(-3, 3)] * 3 + [(-.7, .7)] * 3 + [(a / 10, b / 10) for g in FING for a, b in zip(LO[g], HI[g])]; xs = [np.clip(x0 + (k > 0) * np.random.default_rng(k).normal(size=26) * np.concatenate([[.5] * 3, [.12] * 3, [.8] * 20]), [b[0] for b in bnd], [b[1] for b in bnd]) for k in range(starts)]
    global job
    def job(k): o = minimize(cost, xs[k], method='L-BFGS-B', bounds=bnd, options=dict(maxiter=60, maxfun=9000, eps=2e-3)); return o.fun, o.x
    with multiprocessing.get_context('fork').Pool(4) as pool: rs = sorted(pool.map(job, range(starts), chunksize=1), key=lambda r: r[0])
    print('  starts', [round(r[0], 1) for r in rs]); xs = [r[1] for r in rs[:4]]
    def job(k): o = minimize(cost, xs[k], method='L-BFGS-B', bounds=bnd, options=dict(maxiter=120, maxfun=9000, eps=5e-4)); return o.fun, o.x
    with multiprocessing.get_context('fork').Pool(4) as pool: ox = min(pool.map(job, range(4), chunksize=1), key=lambda r: r[0])[1]
    m, pose = unpack(ox, m0); c = cost(ox, True)
    print('FIT', name, round(sum(c.values()), 2), {k: round(float(v), 2) for k, v in c.items()}, 'moved cm', ox[:3].round(1), 'turned', np.degrees(ox[3:6]).round(), {g: [round(a) for a in v] for g, v in pose.items()}); return m, pose
mm = lambda a, b: 1000 * np.linalg.norm(np.asarray(a) - b)
padof = lambda g, k=.85: JO[g][2] * (1 - k) + JO[g][3] * k - np.array(NAILDIR[g]) * .007
near = lambda F, p, n=6: 1000 * np.sort(np.abs(look(F, p)))[:n].mean()
FG = field(gv, gf)
import time; T0 = time.time()
# ---- firing hand
WEBP = (.074, .024, .017); TANG = wp(397, 172); GUARD = wp(291, 211)
def firing(m, pose, X, J, F):
    c = dict(web=.10 * mm(ap(m, WEBP), TANG) ** 2, trigger=.12 * mm(ap(m @ X['index3'], padof('index')), TRIG) ** 2)
    c['high'] = .5 * near(F, np.concatenate([ap(m @ X[f'middle{i}'], UPP['middle', i]) for i in (1, 2)])) + .04 * max(0, mm(J['middle'][1][[1, 2]] * 0 + J['middle'][1][2], J['middle'][1][2])) + .02 * (1000 * (GUARD[2] - .011 - (J['middle'][1][2] + J['middle'][2][2]) / 2)) ** 2
    t = J['thumb']; d = unit(t[3] - t[1]); c['thumb'] = 60 * (1 - d.dot(unit((-.12, 1, .02)))) + .03 * mm(ap(m @ X['thumb3'], padof('thumb')), wp(292, 138, -36)) ** 2 + 3 * np.maximum(0, (t[:, 2] - wp(0, 130)[2]) * 1000).sum()
    f = m[:3, 0]; b = ap(m, WEBS); b = b[(np.abs(b[:, 0]) < .017) & (b[:, 1] < wp(392, 0)[1])]; c['under tail'] = .6 * (np.maximum(0, b[:, 2] - wp(0, 158)[2]) * 1000).sum() / 20
    c['wrist'] = 25 * (np.degrees(math.atan2(f[2], f[1])) + 4) ** 2 / 400 + 25 * (np.degrees(math.atan2(f[0], f[1])) - 12) ** 2 / 400; return c
m0 = GR.copy(); m0[:3, 3] += TANG - ap(m0, WEBP); GR, PR = fit('firing', FG, m0, {**{g: [0, 38, 45, 22] for g in FING[2:]}, 'index': [0, 5, 20, 8], 'thumb': [10, -5, -5, 0]}, firing); print('  web gap mm', round(mm(ap(GR, WEBP), TANG), 1), 'pad to trigger mm', round(mm(ap(GR @ fk(PR)['index3'], padof('index')), TRIG), 1), round(time.time() - T0), 's')
PR = {g: list(map(float, v)) for g, v in PR.items()}
def straight(a, F=FG):                                  # trigger finger resting straight along the frame, above the trigger guard
    X = fk({**PR, 'index': list(a)}); q = np.concatenate([look(F, ap(GR @ X[f'index{i}'], ALLP['index', i])) for i in (1, 2, 3)]) * 1000; j = [ap(GR @ X[f'index{min(i + 1, 3)}'], JO['index'][i]) for i in range(4)]
    return 30 * (np.maximum(0, -q - .6) ** 2).mean() + 2 * np.sort(np.abs(look(F, ap(GR @ X['index3'], PADP['index', 3]))) * 1000)[:12].mean() + 60 * (1 - unit(j[3] - j[1]).dot((0, 1, 0))) + .05 * (1000 * (j[3][2] - wp(0, 147)[2])) ** 2 + .002 * (a[2] - a[3]) ** 2
PI = min((minimize(straight, (sp, b, c, -10), method='Nelder-Mead', bounds=[(-25, 25), (-60, 40), (-50, 40), (-35, 30)], options=dict(maxiter=500)) for sp in (-12, 0, 12) for b, c in ((-30, -20), (0, 0), (-45, 10))), key=lambda o: o.fun); print('  straight finger', round(PI.fun, 1), PI.x.round()); PI = PI.x.tolist()
RH = skin_hand(PR, GR); FR = np.minimum(FG, field(RH, HT[:, ::-1] if np.einsum('ij,ij->', RH[HT[:, 0]] - RH.mean(0), np.cross(RH[HT[:, 1]] - RH[HT[:, 0]], RH[HT[:, 2]] - RH[HT[:, 0]])) < 0 else HT))
# ---- support hand
RP = HP[(dom <= 1) & (nrm[:, 2] > .4) & (HP[:, 0] > .01) & (HP[:, 0] < .05)][::15]
def REAR(m): return ap(m, RP)
def support(m, pose, X, J, F):
    i = J['index']; c = dict(guard=.7 * near(F, np.concatenate([ap(m @ X[f'index{k}'], UPP['index', k]) for k in (1, 2)])) + .03 * (1000 * (GUARD[2] - .009 - i[1:3, 2].mean())) ** 2 + .015 * max(0, 1000 * (i[1:3, 1].max() - wp(262, 0)[1])) ** 2)
    c['heel'] = .05 * mm(ap(m, (.030, .006, .034)), wp(384, 222, -29)) ** 2      # heel of the palm on the bare rear part of the left panel
    c['panel'] = 1.2 * np.abs(look(FG, REAR(m)) * 1000).mean(); f = m[:3, 0]
    c['wrist'] = 25 * (np.degrees(math.atan2(f[2], math.hypot(f[0], f[1]))) + 35) ** 2 / 300; t = J['thumb']; d = unit(t[3] - t[1]); c['thumb'] = 50 * (1 - d.dot(unit((.02, 1, .10)))) + .03 * mm(ap(m @ X['thumb3'], padof('thumb')), wp(222, 157, -27)) ** 2 + 3 * np.maximum(0, (t[:, 2] - wp(0, 154)[2]) * 1000).sum()
    b = ap(m, BODY); c['below thumb'] = 4 * (np.maximum(0, b[:, 2] - wp(0, 156)[2]) * 1000).mean(); return c          # the firing thumb rests on top
f0 = unit((.35, .72, -.55)); c0 = np.array([.9, -.42, 0]); c0 = unit(c0 - f0 * f0.dot(c0)); GS = np.eye(4); GS[:3, :3] = np.array([f0, np.cross(c0, f0), c0]).T; GS[:3, 3] = wp(345, 242, -34) - GS[:3, :3] @ np.array([.05, 0, .012])
GS, PS = fit('support', FR, GS, {**{g: [0, 15, 20, 10] for g in FING[1:]}, 'thumb': [-10, -15, -5, -5]}, support, touch=dict(index=1, middle=1, ring=1, pinky=1), soft=.002); PS = {g: list(map(float, v)) for g, v in PS.items()}
# ---- firing thumb pressing the slide stop down
STOPP = wp(319, 123, -32)
def press(a):
    X = fk({**PR, 'thumb': list(a)}); q = np.concatenate([look(FG, ap(GR @ X[f'thumb{i}'], ALLP['thumb', i])) for i in (2, 3)]) * 1000
    return .3 * mm(ap(GR @ X['thumb3'], padof('thumb')), STOPP) ** 2 + 20 * (np.maximum(0, -q - 1) ** 2).mean() + .002 * sum((x - y) ** 2 for x, y in zip(a, PR['thumb']))
PT = min((minimize(press, np.array(PR['thumb']) + d, method='Nelder-Mead', bounds=list(zip(LO['thumb'], HI['thumb'])), options=dict(maxiter=500)) for d in ((0, 0, 0, 0), (-8, 8, 8, 8), (8, -8, 8, 0))), key=lambda o: o.fun); print('  thumb on the slide stop', round(PT.fun, 1), PT.x.round()); PT = PT.x
# ---- magazine: base in the palm, index finger up its front towards the top round, thumb on the left side, the other fingers on the right
FM = field(mv, mf); on = lambda s, t, w=0: wp(PS_.MAG_O[0] + s * math.cos(PS_.MAG_T) + t * math.sin(PS_.MAG_T), PS_.MAG_O[1] + t * math.cos(PS_.MAG_T) - s * math.sin(PS_.MAG_T), w)
def carry(m, pose, X, J, F):
    i, t = J['index'], J['thumb']; c = dict(index=.05 * mm(ap(m @ X['index3'], padof('index')), on(-34, 42, 2)) ** 2 + 25 * (1 - unit(i[3] - i[1]).dot(AX)), base=.03 * mm(ap(m, (.052, 0, .038)), MB + AX * .006 + np.array([-.004, .006, 0])) ** 2)
    c['thumb'] = .04 * mm(ap(m @ X['thumb3'], padof('thumb')), on(-6, 105, -22)) ** 2 + 20 * (1 - unit(t[3] - t[1]).dot(AX)); return c
old = RELOAD.T @ np.array((.60, .70, .40)); f0 = unit(AX * 1.1 + unit(old) * .5); c0 = unit(np.array([.75, -.65, 0])); c0 = unit(c0 - f0 * f0.dot(c0)); GM = np.eye(4); GM[:3, :3] = np.array([f0, np.cross(c0, f0), c0]).T; GM[:3, 3] = MB - GM[:3, :3] @ np.array([.052, 0, .038])
print('  magazine axis as seen', (RELOAD @ AX).round(2), 'old fingers', old.round(2)); GM, PM = fit('magazine', FM, GM, {**{g: [0, 5, 20, 10] for g in FING[1:]}, 'thumb': [20, 0, -5, -5]}, carry, touch=dict(index=1, middle=1, ring=1, pinky=.5))
# the L hold of a tactical reload: the last three fingers curl round the fresh magazine, which lies across them and sticks out past the
# little finger; thumb and index finger pinch the used one, which stands up square to it
F2 = np.minimum(FM, field(ap(LM, mv), mf))
def ell(m, pose, X, J, F):
    a = MB + AX * .045; c = dict(index=.05 * mm(ap(m @ X['index3'], padof('index')), a - EN * .015 + AX * .012) ** 2, thumb=.05 * mm(ap(m @ X['thumb3'], padof('thumb')), a + EN * .015 - AX * .008) ** 2)
    c['lies'] = .02 * mm(ap(m, (.078, .022, .030)), LB) ** 2; c['curl'] = 30 * sum(1 - unit(J[g][3] - J[g][2]).dot(unit(EN * .75 - AX * .65)) for g in FING[2:]) / 3; return c
f0 = AX; c0 = EN; GL = np.eye(4); GL[:3, :3] = np.array([f0, np.cross(c0, f0), c0]).T; GL[:3, 3] = LB - GL[:3, :3] @ np.array([.078, .022, .030])
print('  index side as seen', (RT @ GL[:3, 1]).round(2), 'palm', (RT @ GL[:3, 2]).round(2)); GL, PL = fit('L hold', F2, GL, {'index': [0, 5, 10, 5], 'middle': [0, 45, 50, 25], 'ring': [0, 45, 50, 25], 'pinky': [0, 45, 50, 25], 'thumb': [0, 0, 0, 0]}, ell, touch=dict(index=.5, middle=1, ring=1, pinky=1))
np.savez(SRC + 'grips.npz', GR=GR, GS=GS, PR=[PR[g] for g in FING], PS=[PS[g] for g in FING], PI=PI, PT=PT, GM=GM, GL=GL, PL=[PL[g] for g in FING], PM=[PM[g] for g in FING]); print('fitted in', round(time.time() - T0), 's')
