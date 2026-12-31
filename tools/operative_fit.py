"""Distance to the operative's body, so clothes and gear can follow it. Millimetres, +Z up, facing -Y; the wearer's left is +X."""
import os, math
import numpy as np
from scipy.ndimage import map_coordinates, spline_filter, gaussian_filter, distance_transform_edt, binary_fill_holes
HERE = os.path.dirname(os.path.abspath(__file__)); CACHE = os.environ.get('CACHE') or os.path.join(HERE, '__pycache__/'); STEP = 3.
B = np.load(HERE + '/operative_source/body.npz'); J = {k[2:]: B[k].astype(float) * 1000 for k in B if k.startswith('J_')}; LO = np.array([-330., -290., -45.]); N = (221, 194, 640)
def build():
    from scipy.spatial import cKDTree; V, T = B['V'].astype(float) * 1000, B['T']; k = np.abs(V[T].mean(1)[:, 0]) < 420; P = V[T[k]]; n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); a = np.linalg.norm(n, axis=1); n /= a[:, None] + 1e-9; vn = np.zeros_like(V)
    for i in range(3): np.add.at(vn, T[:, i], np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]))
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-9; Q = vn[T[k]]; pts = []; nor = []
    for m in range(1, 9):                                 # spread sample points about 2 mm apart
        s = (np.ceil(np.sqrt(a / 2) / 2.2).clip(1, 8) == m)
        if not s.any(): continue
        for i in range(m):
            for j in range(m - i):
                for w in ([(i + 1 / 3) / m, (j + 1 / 3) / m], [(i + 2 / 3) / m, (j + 2 / 3) / m])[:2 if i + j < m - 1 else 1]: b = np.array([1 - w[0] - w[1], *w]); pts.append(np.einsum('i,nij->nj', b, P[s])); nor.append(np.einsum('i,nij->nj', b, Q[s]))
    pts, nor = np.concatenate(pts), np.concatenate(nor); print('samples', len(pts)); tr = cKDTree(pts); idx = np.round((pts - LO) / STEP).astype(int); ok = ((idx >= 0) & (idx < N)).all(1); sh = np.zeros(N, bool); sh[tuple(idx[ok].T)] = True; far = distance_transform_edt(~sh).astype(np.float32) * STEP; g = np.argwhere(far < 14); q = g * STEP + LO; d, i = tr.query(q, workers=-1); s = ((q - pts[i]) * nor[i]).sum(1)
    cap = far.copy(); cap[0] = cap[-1] = 0; solid = np.stack([binary_fill_holes(cap[:, :, k] < 5.5) for k in range(N[2])], 2); D = np.where(solid, -far, far); D[tuple(g.T)] = np.where(s < 0, -d, d); a, b = [np.round((np.array(c) - LO) / STEP).astype(int) for c in ((-32, -122, 1596), (32, -50, 1650))]; m = tuple(slice(i, j) for i, j in zip(a, b)); D[m] = -np.abs(D[m]) - 4; return D       # closed mouth
def field(blur=0):
    """spline-ready distance map; blur (mm) irons out small shapes"""
    f = f'{CACHE}/fit_{blur}.npy'
    if not os.path.exists(f):
        r = f'{CACHE}/fit_raw.npy'
        if not os.path.exists(r): np.save(r, build().astype(np.float32))
        D = np.load(r); np.save(f, spline_filter(gaussian_filter(D, blur / STEP) if blur else D, 3, output=np.float32))
    return np.load(f, mmap_mode='r')
_F = {}
def dist(p, blur=0, order=3):
    if blur not in _F: _F[blur] = np.array(field(blur))
    return map_coordinates(_F[blur], ((np.asarray(p, np.float32) - LO) / STEP).T, order=order, prefilter=False, mode='nearest', output=np.float32)
if __name__ == '__main__':
    for b in (0, 9, 24): field(b)
    print('ready', dist(np.array([[0, -200, 1200], [0, 0, 1200.], [110, 0, 700]])))
