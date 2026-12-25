"""全実験を再実行し results/ にCSV・JSONを書き出す。 python scripts/run_experiments.py"""
import csv
import json
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import numpy as np
from hazardcolor import metrics as m, optimize as o, palettes as pal
from hazardcolor.color import composite, contrast_with_black, lab

OUT = ROOT / "results"
BUDGETS = list(range(2, 11))
SIGMAS = [0.5, 1, 1.5, 2, 2.5, 3, 4, 5, 6]
N = 40000


def write(name, header, rows):
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def job(a):
    b, key = a
    v = m.COLOR_VISIONS if key == "color" else m.VISIONS
    p, s, all_s = o.best_of(b, v, seeds=range(3))
    return b, key, p.astype(int).tolist(), s, all_s


def optimise():
    with Pool() as pool:
        res = pool.map(job, [(b, k) for k in ("color", "color+gray") for b in BUDGETS], chunksize=1)
    rows, picked = [], {}
    bound = o.gray_bound()
    # 事前に決めた選択規則: 目標に届く最小の変更量を採用する
    goals = {"color": 10.0, "color+gray": 0.9 * bound}
    for key in goals:
        best_s, best_p = -1, None
        for b, k, p, s, all_s in [r for r in res if r[1] == key]:
            if s > best_s:  # 小さい予算の解は大きい予算でも有効
                best_s, best_p = s, p
            rows.append([key, b, round(best_s, 3), round(min(all_s), 3), round(max(all_s), 3), json.dumps(best_p)])
            if key not in picked and best_s >= goals[key]:
                picked[key] = np.array(best_p, float)
                print("採用", key, "予算", b, best_p, round(best_s, 2))
    write("tradeoff.csv", ["objective", "budget_mean_dE00", "min_dE00", "worst_seed", "best_seed", "palette"], rows)
    return picked["color"], picked["color+gray"], bound


def rgbt_like(p):
    """標準と同じ透過率を基本に、色が表せる範囲まで透過率を下げた半透明表現。"""
    t = np.minimum(pal.STANDARD_RGBT[:, 3], np.floor(p.min(1)))
    fg = (p - 255 * (t / 255)[:, None]) / (1 - t / 255)[:, None]
    return np.clip(np.round(fg), 0, 255), t


def main():
    OUT.mkdir(exist_ok=True)
    A, B, bound = optimise()
    P = {"standard": pal.STANDARD, "proposal_A": A, "proposal_B": B, "ylorrd": pal.YLORRD}

    rows = []
    for n, p in P.items():
        fg, t = rgbt_like(p) if n.startswith("prop") else (None, None)
        if n == "standard":
            fg, t = pal.STANDARD_RGBT[:, :3], pal.STANDARD_RGBT[:, 3]
        L, c = lab(p)[:, 0], contrast_with_black(p)
        for k in range(6):
            rgb = p[k].astype(int)
            extra = [*map(int, fg[k]), int(t[k])] if fg is not None else [""] * 4
            rows.append([n, pal.LEVELS[k], *rgb, "#%02x%02x%02x" % tuple(rgb), *extra, round(L[k], 1), round(c[k], 1)])
    write("palettes.csv", ["palette", "level", "R", "G", "B", "hex", "fgR", "fgG", "fgB", "transparency",
                           "Lstar", "contrast_black"], rows)

    # 実験1: 階級間の色差。機構の異なるViénotモデルでも確認する
    rows = []
    for n, p, lv in [(n, p, pal.LEVELS) for n, p in P.items()] + [("standard_detailed8", pal.DETAILED, pal.LEVELS8)]:
        for model, vs in (("machado", m.VISIONS), ("vienot", ("protan", "deutan"))):
            for v in vs:
                for k, d in enumerate(m.adjacent_diffs(p, v, model)):
                    rows.append([n, model, v, lv[k] + " | " + lv[k + 1], round(float(d), 3)])
                rows.append([n, model, v, "min_all_pairs", round(float(m.min_diff(p, v, model)), 3)])
    write("color_difference.csv", ["palette", "cvd_model", "vision", "pair", "dE00"], rows)

    # 実験2: 凡例照合の観察者モデル
    rows = []
    for n, p in P.items():
        for model, vs in (("machado", m.VISIONS), ("vienot", ("protan", "deutan"))):
            for v in vs:
                for s in SIGMAS:
                    C = m.read_legend(p, v, s, N, seed=2026, model=model)
                    rows.append([n, model, v, s, round(1 - np.trace(C) / 6, 4),
                                 round(m.underestimate_rate(C), 4), round(m.missed_3m_rate(C), 4)])
    write("legend_reading.csv", ["palette", "cvd_model", "vision", "sigma", "error_rate",
                                 "underestimate_rate", "missed_3m_rate"], rows)

    # 実験3: 下地の明るさ。半透明で重ねた地図色を、白地の凡例と照合する
    rows = []
    for n in ("standard", "proposal_A", "proposal_B"):
        p = P[n]
        fg, t = (pal.STANDARD_RGBT[:, :3], pal.STANDARD_RGBT[:, 3]) if n == "standard" else rgbt_like(p)
        for g in range(255, 149, -5):
            shown = composite(fg, t, [g] * 3)
            for v in m.VISIONS:
                pick, d = m.nearest_legend(shown, p, v)
                for k in range(6):
                    rows.append([n, g, v, pal.LEVELS[k], pal.LEVELS[pick[k]], int(pick[k] - k), round(float(d[k, k]), 2)])
    write("basemap.csv", ["palette", "basemap_gray", "vision", "true_level", "nearest_legend", "shift", "dE_to_own_legend"], rows)

    json.dump({"gray_upper_bound_dE00": bound,
               "mean_shift": {n: float(o.shift_from_standard(p)) for n, p in P.items()},
               "violation": {n: float(o.violation(p)) for n, p in P.items()},
               "sigma_unit": "OKLab x100", "mc_samples_per_level": N}, open(OUT / "summary.json", "w"), indent=2)


if __name__ == "__main__":
    main()
