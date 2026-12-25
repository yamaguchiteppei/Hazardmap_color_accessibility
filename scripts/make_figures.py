"""results/ のCSVから figures/ を作る。 python scripts/make_figures.py"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from scipy.ndimage import gaussian_filter
from hazardcolor.color import linear_to_srgb, simulate
from hazardcolor.metrics import VISIONS
from hazardcolor.palettes import LEVELS

plt.rcParams.update({
    "font.family": ["Noto Sans CJK JP", "Hiragino Sans", "Yu Gothic", "sans-serif"],
    "font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#b0b0b0", "text.color": "#191919", "axes.labelcolor": "#666666",
    "xtick.color": "#666666", "ytick.color": "#666666", "axes.titlesize": 12, "savefig.dpi": 160,
    "figure.facecolor": "white", "axes.unicode_minus": False})
VN = dict(normal="一般色覚", protan="1型色覚", deutan="2型色覚", tritan="3型色覚", gray="白黒印刷")
PN = dict(standard="国の標準", proposal_A="A案", proposal_B="B案")
COL = dict(standard="#666666", proposal_A="#257de0", proposal_B="#d95a1e")
MARK = dict(standard="s", proposal_A="o", proposal_B="D")


def load(name):
    return list(csv.DictReader(open(ROOT / "results" / name, encoding="utf-8")))


PAL = {}
for r in load("palettes.csv"):
    PAL.setdefault(r["palette"], []).append([float(r[c]) for c in "RGB"])
PAL = {k: np.array(v) for k, v in PAL.items()}


def seen(rgb, v):
    return linear_to_srgb(simulate(rgb, v))


def save(fig, name):
    fig.savefig(ROOT / "figures" / name, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)


def swatches():
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), gridspec_kw=dict(wspace=0.06))
    for ax, n in zip(axes, PN):
        for y, v in enumerate(VISIONS):
            for x, c in enumerate(seen(PAL[n], v)):
                ax.add_patch(plt.Rectangle((x, y), 1, 0.86, color=c, lw=0))
        ax.set(xlim=(0, 6), ylim=(5, -0.1), title=PN[n])
        ax.set_xticks(np.arange(6) + 0.5, [s.replace("〜", "–\n") if "〜" in s else s.replace("m", "m\n") for s in LEVELS], fontsize=9)
        ax.set_yticks(np.arange(5) + 0.43, [VN[v] for v in VISIONS] if n == "standard" else [""] * 5)
        ax.tick_params(length=0)
        ax.spines[:].set_visible(False)
    save(fig, "fig1_appearance.png")


def min_difference():
    D = {(r["palette"], r["vision"]): float(r["dE00"]) for r in load("color_difference.csv")
         if r["pair"] == "min_all_pairs" and r["cvd_model"] == "machado"}
    fig, ax = plt.subplots(figsize=(9, 4))
    for y, v in enumerate(VISIONS):
        xs = [D[n, v] for n in PN]
        ax.plot([min(xs), max(xs)], [y, y], color="#e0e0e0", lw=2, zorder=1)
        for n in PN:
            ax.scatter(D[n, v], y, s=75, color=COL[n], marker=MARK[n], edgecolor="white", lw=1.2, zorder=3, label=PN[n] if y == 0 else None)
        ax.annotate(f"{D['standard', v]:.1f}", (D["standard", v], y), (0, 9), textcoords="offset points", ha="center", fontsize=9.5)
    ax.axvline(10, color="#191919", lw=1, ls=(0, (4, 3)))
    ax.text(10.1, -0.62, "目安 10", fontsize=9.5)
    ax.set_yticks(range(5), [VN[v] for v in VISIONS])
    ax.set(ylim=(4.5, -0.8), xlim=(0, 14), xlabel="最も紛らわしい2階級の色差 ΔE00 (大きいほど見分けやすい)")
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(1, 1))
    save(fig, "fig2_min_difference.png")


def missed():
    R = [r for r in load("legend_reading.csv") if r["cvd_model"] == "machado"]
    fig, axes = plt.subplots(1, 5, figsize=(14, 3.4), sharey=True, gridspec_kw=dict(wspace=0.12))
    for ax, v in zip(axes, VISIONS):
        for n in PN:
            q = [r for r in R if r["palette"] == n and r["vision"] == v]
            ax.plot([float(r["sigma"]) for r in q], [100 * float(r["missed_3m_rate"]) for r in q],
                    color=COL[n], lw=2, marker=MARK[n], ms=4.5, label=PN[n])
        ax.set(title=VN[v], ylim=(0, 16), xlim=(0, 6.2))
        ax.grid(axis="y", color="#e7e7e7", lw=0.8)
        ax.set_axisbelow(True)
    axes[0].set_ylabel("3m以上を3m未満と読む確率 (%)")
    axes[2].set_xlabel("仮定した知覚ノイズの大きさ σ (OKLab×100)")
    axes[0].legend(frameon=False, fontsize=10)
    save(fig, "fig3_missed_3m.png")


def basemap():
    R = load("basemap.csv")
    G = sorted({int(r["basemap_gray"]) for r in R}, reverse=True)
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.1), sharey=True, gridspec_kw=dict(wspace=0.06))
    cmap = ListedColormap(["#f2f2f2", "#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#1c5cab", "#0d366b"])
    for ax, n in zip(axes, PN):
        Z = np.array([[sum(r["shift"] != "0" for r in R if r["palette"] == n and r["vision"] == v and int(r["basemap_gray"]) == g)
                       for g in G] for v in VISIONS])
        im = ax.imshow(Z, cmap=cmap, vmin=-0.5, vmax=6.5, aspect="auto")
        ax.set_xticks(range(0, len(G), 5), G[::5])
        ax.set_yticks(range(5), [VN[v] for v in VISIONS])
        ax.set(title=PN[n])
        ax.tick_params(length=0)
        ax.spines[:].set_visible(False)
        ax.set_xticks(np.arange(len(G)) - .5, minor=True)
        ax.set_yticks(np.arange(5) - .5, minor=True)
        ax.grid(which="minor", color="white", lw=1.5)
        ax.tick_params(which="minor", length=0)
    axes[1].set_xlabel("下地の明るさ (255 = 白、右ほど濃い)")
    fig.colorbar(im, ax=axes, pad=0.015, ticks=range(7)).set_label("別の階級に見える数 (6階級中)", color="#666666")
    save(fig, "fig4_basemap.png")


def tradeoff():
    R = load("tradeoff.csv")
    bound = json.load(open(ROOT / "results/summary.json"))["gray_upper_bound_dE00"]
    fig, ax = plt.subplots(figsize=(8.5, 4))
    for key, n, lab in (("color", "proposal_A", "4種類の色覚だけを考慮"), ("color+gray", "proposal_B", "白黒印刷も考慮")):
        q = [r for r in R if r["objective"] == key]
        x, y = [int(r["budget_mean_dE00"]) for r in q], [float(r["min_dE00"]) for r in q]
        ax.plot(x, y, color=COL[n], lw=2, marker=MARK[n], ms=5)
        ax.text(10.15, y[-1], lab, va="center", fontsize=10)
        k = 4 if key == "color" else 6
        ax.scatter(k, y[x.index(k)], s=170, facecolor="none", edgecolor=COL[n], lw=2, zorder=4)
        ax.annotate(PN[n], (k, y[x.index(k)]), (0, 13), textcoords="offset points", ha="center")
    ax.axhline(bound, color="#666666", lw=1, ls=(0, (4, 3)))
    ax.text(6.4, bound + 0.2, f"黒文字が読める範囲での白黒の理論上限 {bound:.1f}", fontsize=9.5, color="#666666", va="bottom")
    ax.set(xlim=(1.8, 10), ylim=(4, 16), xlabel="標準配色からの平均変更量の上限 (ΔE00)", ylabel="最悪条件での最小色差 (ΔE00)")
    ax.grid(axis="y", color="#e7e7e7", lw=0.8)
    save(fig, "fig5_tradeoff.png")


def demo_map():
    rng = np.random.default_rng(7)
    h, w = 300, 380
    f = gaussian_filter(rng.standard_normal((h, w)), 28)
    f /= f.std()
    yy, xx = np.mgrid[0:h, 0:w]
    river = np.abs(yy - (150 + 45 * np.sin(xx / 60)))
    depth = 2.6 * f + 13 * np.exp(-river / 55) - 2.5
    k = np.digitize(depth, [0, 0.5, 3, 5, 10, 14]) - 1  # 見本用に最深階級の境界だけ縮めた
    fig, axes = plt.subplots(3, 3, figsize=(11, 9), gridspec_kw=dict(wspace=0.04, hspace=0.05))
    for j, n in enumerate(PN):
        img = np.where(k[..., None] >= 0, PAL[n][np.maximum(k, 0)], 255.0)
        for i, v in enumerate(("normal", "deutan", "gray")):
            ax = axes[i, j]
            ax.imshow(seen(img, v))
            ax.set_xticks([]); ax.set_yticks([])
            for s in ax.spines.values():
                s.set_visible(True); s.set_color("#b0b0b0")
            if i == 0: ax.set_title(PN[n])
            if j == 0: ax.set_ylabel(VN[v], color="#191919", fontsize=12)
    fig.text(0.5, 0.085, "架空の地形による見本です。実在の場所の浸水想定ではありません。", ha="center", color="#666666", fontsize=10)
    save(fig, "fig0_demo_map.png")


if __name__ == "__main__":
    (ROOT / "figures").mkdir(exist_ok=True)
    for fn in (swatches, min_difference, missed, basemap, tradeoff, demo_map):
        fn()
