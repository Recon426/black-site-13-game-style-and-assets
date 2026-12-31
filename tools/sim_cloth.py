"""A small position-based cloth solver for the operative's clothes. The cloth is cut larger than the body, so it buckles into natural folds."""
import numpy as np
def tube(nu, nv): q = lambda j, i: j * nu + i % nu; return np.array([(q(j, i), q(j, i + 1), q(j + 1, i + 1), q(j + 1, i)) for j in range(nv - 1) for i in range(nu)])
def colour(P, n):
    """Splits links into groups that share no point, so each group can be solved at once."""
    used = [0] * n; c = np.empty(len(P), np.int32)
    for k, (a, b) in enumerate(P.tolist()):
        m = used[a] | used[b]; j = (~m & (m + 1)).bit_length() - 1; c[k] = j; b_ = 1 << j; used[a] |= b_; used[b] |= b_
    return c
class Cloth:
    def __init__(s, X): s.X = np.array(X, np.float32); s.n = len(X); s.sets = []; s.free = np.ones(s.n, np.float32)
    def link(s, P, L, k=1., lo=1., hi=1.):
        """keeps each pair between lo and hi times its length L, with strength k"""
        P = np.asarray(P, np.int64); L = np.asarray(L, np.float32); o = np.random.default_rng(0).permutation(len(P)); P, L = P[o], L[o]; c = colour(P, s.n)
        for j in range(c.max() + 1): m = c == j; s.sets.append((P[m, 0], P[m, 1], L[m], k, lo, hi))
    def run(s, steps, collide, force=(0, 0, 0), damp=.93, iters=2, tick=None):
        X = s.X; V = np.zeros_like(X); f = np.asarray(force, np.float32); w = s.free
        for q in range(steps):
            old = X.copy(); X += (V * damp + f) * w[:, None]
            for _ in range(iters):
                for a, b, L, k, lo, hi in s.sets:
                    d = X[b] - X[a]; l = np.sqrt(np.einsum('ij,ij->i', d, d)) + 1e-9; t = np.clip(l, L * lo, L * hi); wa, wb = w[a], w[b]; g = (k * (l - t) / (l * np.maximum(wa + wb, 1e-6)))[:, None] * d; X[a] += g * wa[:, None]; X[b] -= g * wb[:, None]
                X += collide(X) * w[:, None]
            V = X - old
            if tick: tick(q, X)
        s.X = X; return X
def grid_links(nu, nv, su, sv, ring=True):
    """pairs (j,i)-(j+sv,i+su) on a tube or sheet"""
    j, i = np.meshgrid(np.arange(nv - sv), np.arange(nu if ring else nu - su), indexing='ij'); return np.stack([(j * nu + i).ravel(), ((j + sv) * nu + (i + su) % nu).ravel()], 1)
