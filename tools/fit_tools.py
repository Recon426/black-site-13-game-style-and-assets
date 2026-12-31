"""Shared by fit_grips.py and fit_ammo_grips.py: finds the hand position and finger angles that best hold an object."""
import multiprocessing
from scipy.optimize import minimize
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from scipy.ndimage import map_coordinates
G0, GH, GSZ = np.array([-.085, -.115, -.03]), .0015, (114, 160, 134)
gx = np.stack(np.meshgrid(*[G0[k] + GH * np.arange(GSZ[k]) for k in range(3)], indexing='ij'), -1).reshape(-1, 3)
def field(v, f):
    """Signed distance to a dense closed mesh on a grid: negative inside."""
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]; n = np.cross(b - a, c - a); vn = np.zeros_like(v)
    for k in range(3): np.add.at(vn, f[:, k], n)
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-15; d, i = cKDTree(v).query(gx, workers=-1); return (d * np.where(((gx - v[i]) * vn[i]).sum(1) < 0, -1, 1)).reshape(GSZ).astype(np.float32)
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
