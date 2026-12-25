"""標準配色からの変更を抑えつつ、識別しやすさを最大化する配色の探索。"""
import numpy as np
from scipy.optimize import differential_evolution

from .color import ciede2000, contrast_with_black, lab
from .metrics import COLOR_VISIONS, pair_diffs
from .palettes import STANDARD

HUE_TOL = 25.0      # 標準配色の色相からの許容ずれ (度)
MIN_CONTRAST = 4.5  # 地図の黒文字が読めること
MIN_CHROMA = 12.0   # 灰色 (浸水なしの下地) と紛れないこと
GRAY_STEP = 3.0     # 深いほど暗い、という順序を保つ最小の明度差 L*

_LAB0 = lab(STANDARD)
_HUE0 = np.degrees(np.arctan2(_LAB0[:, 2], _LAB0[:, 1]))


def shift_from_standard(p):
    return ciede2000(lab(p), _LAB0).mean(-1)


def violation(p):
    """制約違反量の合計 (0なら実行可能)。p: (..., 6, 3)"""
    L = lab(p)
    hue = np.degrees(np.arctan2(L[..., 2], L[..., 1]))
    dh = np.abs((hue - _HUE0 + 180) % 360 - 180)
    chroma = np.hypot(L[..., 1], L[..., 2])
    step = L[..., :-1, 0] - L[..., 1:, 0]
    return (np.maximum(dh - HUE_TOL, 0).sum(-1)
            + 10 * np.maximum(MIN_CONTRAST - contrast_with_black(p), 0).sum(-1)
            + np.maximum(MIN_CHROMA - chroma, 0).sum(-1)
            + 3 * np.maximum(GRAY_STEP - step, 0).sum(-1))


def worst(p, visions):
    return np.min([pair_diffs(p, v).min(-1) for v in visions], axis=0)


def search(budget, visions=COLOR_VISIONS, seed=0, maxiter=1500):
    """平均変更量 budget (ΔE00) 以内で、最悪条件の最小色差を最大化する。"""
    def f(x):
        p = x.T.reshape(-1, 6, 3)
        over = np.maximum(shift_from_standard(p) - budget, 0)
        return -worst(p, visions) + 5 * violation(p) + 5 * over

    r = differential_evolution(
        lambda x: f(x) if x.ndim == 2 else float(f(x[:, None])[0]),
        [(0, 255)] * 18, x0=STANDARD.ravel(), popsize=12, maxiter=maxiter, tol=1e-9,
        mutation=(0.4, 0.8), recombination=0.8, seed=seed,
        vectorized=True, updating="deferred", polish=False)
    p = np.round(r.x.reshape(6, 3))
    return p, float(worst(p, visions)), float(shift_from_standard(p)), float(violation(p))


def gray_bound():
    """黒文字コントラスト4.5を守る限り、白黒6段階で到達できる最小色差の上限。

    白から下限の明るさまでを ΔE00 が等間隔になるよう分割した値 (二分探索)。
    """
    y = np.linspace(MIN_CONTRAST * 0.05 - 0.05, 1, 20001)
    d = 6 / 29
    L = np.where(y > d ** 3, 116 * np.cbrt(y) - 16, y * 903.3)[::-1]
    G = np.stack([L, 0 * L, 0 * L], -1)

    def reachable(t):
        cur = 0
        for _ in range(5):
            ok = np.nonzero(ciede2000(G[cur], G[cur:]) >= t)[0]
            if len(ok) == 0:
                return False
            cur += ok[0]
        return True

    lo, hi = 0.0, 30.0
    for _ in range(30):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if reachable(m) else (lo, m)
    return lo


def refine(p, budget, visions, rng, iters=300, batch=256):
    """整数RGBのまま局所探索し、制約を厳密に満たす解だけを残す。"""
    def score(q):
        bad = violation(q) + np.maximum(shift_from_standard(q) - budget, 0)
        return np.where(bad > 1e-9, -100 * bad - 100, worst(q, visions))

    best, s = p.copy(), score(p[None])[0]
    for it in range(iters):
        step = rng.integers(-4, 5, (batch, 6, 3)) * (rng.random((batch, 6, 3)) < 0.3)
        q = np.clip(best + step, 0, 255)
        sq = score(q)
        k = sq.argmax()
        if sq[k] > s:
            best, s = q[k], sq[k]
    return best, float(s)


def best_of(budget, visions=COLOR_VISIONS, seeds=range(6), warm=()):
    """複数の初期乱数 + 与えられた解からの改良のうち最良のもの。"""
    out = []
    starts = [(search(budget, visions, s)[0], s) for s in seeds]
    starts += [(np.asarray(w, float), 100 + i) for i, w in enumerate(warm)]
    for p, s in starts:
        out.append(refine(p, budget, visions, np.random.default_rng(s)))
    out.sort(key=lambda t: -t[1])
    return out[0][0], out[0][1], [t[1] for t in out]
