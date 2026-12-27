"""読みやすさ調査の結果コードを集計する。

    python scripts/analyze_survey.py codes.txt

codes.txt には、受け取った結果コードを貼り付ける（ほかの文字が混ざっていてもよい）。
codes.txt は個人の回答なので、GitHubには上げないこと。
"""
import json
import re
import statistics as st
import sys

PATTERN = re.compile(r"(HZ1-([a-z2-9]{6})-([SAN])([SAN])([01239X])([MTP])-((?:[SA][1-6]{2}\d{1,4}\.){23}[SA][1-6]{2}\d{1,4}))-([0-9a-z]{3})")
VISION = {"0": "指摘なし", "1": "1型", "2": "2型", "3": "3型", "9": "型不明の色覚特性", "X": "無回答"}
MIN_GROUP = 3  # これより少ない区分は、個人がわかるおそれがあるので分けて出さない


def checksum(s):
    h = 0
    for c in s:
        h = (h * 31 + ord(c)) % 46656
    d = "0123456789abcdefghijklmnopqrstuvwxyz"
    return d[h // 1296] + d[h // 36 % 36] + d[h % 36]


def parse(text):
    """戻り値: ({番号: 回答}, 読めなかったコードの数)。同じ番号は最初の1つだけ使う。"""
    people, bad, text = {}, 0, re.sub(r"\s+", "", text)
    for x in PATTERN.finditer(text):
        body, pid, prefer, danger, vision, device, log, chk = x.groups()
        trials = [(t[0], int(t[1]), int(t[2]), int(t[3:]) / 10) for t in log.split(".")]
        if checksum(body) != chk or any(sum(t[:2] == (p, k) for t in trials) != 2 for p in "SA" for k in range(1, 7)):
            bad += 1
            continue
        people.setdefault(pid, dict(prefer=prefer, danger=danger, vision=vision, device=device, trials=trials))
    return people, bad + max(0, text.count("HZ1-") - len(PATTERN.findall(text)))


def score(trials, p):
    t = [x for x in trials if x[0] == p]
    deep = [x for x in t if x[1] >= 3]
    return dict(accuracy=sum(k == a for _, k, a, _ in t) / len(t),
                shallower=sum(a < k for _, k, a, _ in t) / sum(x[1] > 1 for x in t),
                missed_3m=sum(a <= 2 for _, _, a, _ in deep) / len(deep),
                median_seconds=st.median(x[3] for x in t))


def summarize(people):
    out = dict(participants=len(people))
    for p, name in (("S", "standard"), ("A", "proposal_A")):
        s = [score(x["trials"], p) for x in people.values()]
        out[name] = {k: round(st.mean(y[k] for y in s), 3) for k in s[0]}
    d = [score(x["trials"], "A")["accuracy"] - score(x["trials"], "S")["accuracy"] for x in people.values()]
    out["accuracy_by_person"] = dict(better_with_A=sum(x > 1e-9 for x in d), same=sum(abs(x) <= 1e-9 for x in d), better_with_standard=sum(x < -1e-9 for x in d))
    for q in ("prefer", "danger"):
        out[q] = {n: sum(x[q] == c for x in people.values()) for c, n in (("S", "standard"), ("A", "proposal_A"), ("N", "same"))}
    return out


def main(path):
    people, bad = parse(open(path, encoding="utf-8").read())
    if bad:
        print(f"読めないコードが{bad}件ありました。途中で切れていないか確かめてください。", file=sys.stderr)
    if not people:
        sys.exit("集計できるコードがありません。")
    out = dict(all=summarize(people), groups={}, note="少人数の調査なので、差は傾向として見る。")
    groups = {"色覚特性あり": "1239", "指摘なし": "0", **{VISION[c]: c for c in "123"}}
    for name, codes in groups.items():
        g = {k: v for k, v in people.items() if v["vision"] in codes}
        if len(g) >= MIN_GROUP:
            out["groups"][name] = summarize(g)
        elif g:
            out["groups"][name] = f"{MIN_GROUP}人未満のため非表示"
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
