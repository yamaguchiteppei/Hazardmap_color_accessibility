"""調査ページの配色が results/ と一致し、集計が正しいことを確かめる。"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import analyze_survey as a


def code(pid, answer, head="AS2M"):
    log = ".".join(f"{p}{k}{answer(p, k, r)}{20 + k}" for p in "SA" for k in range(1, 7) for r in range(2))
    body = f"HZ1-{pid}-{head}-{log}"
    return f"{body}-{a.checksum(body)}"


def test_page_colours_match_results():
    src = (ROOT / "docs/survey/index.html").read_text(encoding="utf-8")
    pal = {k: re.findall(r"#[0-9a-f]{6}", v) for k, v in re.findall(r"([SA]): \[([^\]]+)\]", src)}
    rows = list(csv.DictReader(open(ROOT / "results/palettes.csv", encoding="utf-8")))
    for k, n in (("S", "standard"), ("A", "proposal_A")):
        assert pal[k] == [r["hex"] for r in rows if r["palette"] == n]


def test_scores():
    # 標準では3〜5mを必ず0.5〜3mと読み、A案では全問正解する人
    people, bad = a.parse("届きました " + code("abcdef", lambda p, k, r: 2 if (p, k) == ("S", 3) else k) + "\nよろしく")
    assert bad == 0
    s = a.summarize(people)
    assert s["standard"] == dict(accuracy=round(10 / 12, 3), shallower=.2, missed_3m=.25, median_seconds=2.35)
    assert s["proposal_A"]["accuracy"] == 1 and s["accuracy_by_person"]["better_with_A"] == 1
    assert s["prefer"]["proposal_A"] == 1 and s["danger"]["standard"] == 1


def test_broken_and_duplicate_codes():
    c = code("abcdef", lambda p, k, r: k)
    assert a.parse(c + "\n" + c)[1] == 0 and len(a.parse(c + "\n" + c)[0]) == 1
    assert a.parse(c[:-1] + ("a" if c[-1] != "a" else "b")) == ({}, 1)
    assert a.parse(c[:80]) == ({}, 1)


def test_small_groups_are_hidden(tmp_path, capsys):
    f = tmp_path / "codes.txt"
    f.write_text("\n".join(code("abcde" + x, lambda p, k, r: k, h) for x, h in zip("abcd", ("AA2M", "AA0M", "AA0P", "NNXP"))), encoding="utf-8")
    a.main(str(f))
    out = json.loads(capsys.readouterr().out)
    assert out["all"]["participants"] == 4 and all(isinstance(v, str) for v in out["groups"].values())
