"""配色の評価指標と、凡例照合の観察者モデル。"""
import numpy as np
from .color import ciede2000, lab, linear_to_oklab100, simulate

COLOR_VISIONS = ("normal", "protan", "deutan", "tritan")
VISIONS = COLOR_VISIONS + ("gray",)


def pair_diffs(palette, vision, model="machado"):
    """palette (..., K, 3) の全ペアの ΔE00。戻り値 (..., K*(K-1)/2)。"""
    L = lab(palette, vision, model)
    i, j = np.triu_indices(L.shape[-2], 1)
    return ciede2000(L[..., i, :], L[..., j, :])


def adjacent_diffs(palette, vision, model="machado"):
    L = lab(palette, vision, model)
    return ciede2000(L[..., :-1, :], L[..., 1:, :])


def min_diff(palette, vision, model="machado"):
    return pair_diffs(palette, vision, model).min(axis=-1)


def read_legend(palette, vision, sigma, n, seed, model="machado"):
    """地図上の1点の色を凡例と見比べ、最も近い階級を選ぶ観察者を模擬する。

    地図色・凡例色それぞれの知覚に、OKLab(×100)上の等方正規ノイズ(標準偏差 sigma)を加える。
    sigma は実測値ではなく仮定なので、必ず幅を持たせて解釈する。
    戻り値: 混同行列 P[真の階級, 読んだ階級]
    """
    ok = linear_to_oklab100(simulate(palette, vision, model))
    K = len(ok)
    rng = np.random.default_rng(seed)
    P = np.zeros((K, K))
    for k in range(K):
        seen = ok[k] + sigma * rng.standard_normal((n, 3))
        legend = ok[None] + sigma * rng.standard_normal((n, K, 3))
        pick = ((legend - seen[:, None]) ** 2).sum(-1).argmin(1)
        P[k] = np.bincount(pick, minlength=K) / n
    return P


def underestimate_rate(P):
    """実際より浅い階級に読む確率 (最も浅い階級は浅く読みようがないので除く)。"""
    return np.tril(P, -1).sum(1)[1:].mean()


def missed_3m_rate(P):
    """3m以上 (階級3以降) を3m未満と読む確率。"""
    return P[2:, :2].sum(1).mean()


def nearest_legend(map_rgb, legend_rgb, vision):
    """ノイズなしで、地図色に最も近い凡例の番号と色差。"""
    d = ciede2000(lab(map_rgb, vision)[:, None], lab(legend_rgb, vision)[None])
    return d.argmin(1), d
