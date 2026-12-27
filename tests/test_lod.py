"""公開用データ docs/ が、元のCSVと一致し、リンク切れがないことを確かめる。"""
import csv
import re
from decimal import Decimal
from pathlib import Path

import pytest

rdflib = pytest.importorskip("rdflib")
from rdflib import Graph, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import QB, RDF

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
BASE = "https://yamaguchiteppei.github.io/Hazardmap_color_accessibility/"
PRE = f"PREFIX hz: <{BASE}ns#> PREFIX qb: <{QB}> PREFIX schema: <https://schema.org/> PREFIX skos: <http://www.w3.org/2004/02/skos/core#> "
SLUG = {"standard": "mlit-standard6", "standard_detailed8": "mlit-detailed8", "proposal_A": "proposal-a", "proposal_B": "proposal-b", "ylorrd": "ylorrd6"}
VIS = {"normal": "normal", "protan": "protanopia", "deutan": "deuteranopia", "tritan": "tritanopia", "gray": "grayscale"}


def model(r):
    return {"normal": "none", "gray": "luminance"}.get(r["vision"]) or {"machado": "machado2009", "vienot": "vienot1999"}[r["cvd_model"]]


@pytest.fixture(scope="module")
def g():
    return Graph().parse(DOCS / "data/all.ttl")


def rows(name):
    return list(csv.DictReader(open(ROOT / "results" / name, encoding="utf-8")))


def tail(x):
    return str(x).rsplit("/", 1)[1]


def test_turtle_equals_jsonld():
    for n in ("legend", "vocabulary"):
        assert isomorphic(Graph().parse(DOCS / f"data/{n}.ttl"), Graph().parse(DOCS / f"data/{n}.jsonld"))
    for n in ("all", "color-difference", "legend-reading", "basemap"):
        a, b = Graph().parse(DOCS / f"data/{n}.ttl"), Graph().parse(DOCS / f"data/{n}.jsonld")
        assert len(a) == len(b)


def test_palettes_match_csv(g):
    got = {(tail(r.p), int(r.k)): (int(r.r), int(r.g), int(r.b), str(r.c)) for r in g.query(PRE + "SELECT ?p ?k ?r ?g ?b ?c {?x a hz:LegendColor; hz:palette ?p; hz:order ?k; hz:red ?r; hz:green ?g; hz:blue ?b; schema:color ?c}")}
    want, n = {}, {}
    for r in rows("palettes.csv"):
        s = SLUG[r["palette"]]; n[s] = n.get(s, 0) + 1
        want[s, n[s]] = (int(r["R"]), int(r["G"]), int(r["B"]), r["hex"])
    assert {k: v for k, v in got.items() if k[0] != "mlit-detailed8"} == want
    assert all(v[3] == "#%02x%02x%02x" % v[:3] for v in got.values())


def test_overlay_on_white_gives_legend_colour(g):
    q = g.query(PRE + "SELECT ?t ?r ?g ?b ?R ?G ?B {?x hz:overlay ?o; hz:red ?R; hz:green ?G; hz:blue ?B. ?o hz:transparency ?t; hz:red ?r; hz:green ?g; hz:blue ?b}")
    for r in q:
        t = int(r.t) / 255
        for f, c in ((r.r, r.R), (r.g, r.G), (r.b, r.B)):
            assert abs(int(f) * (1 - t) + 255 * t - int(c)) <= 2.5
    assert len(q) == 26


def test_differences_match_csv(g):
    got = {(tail(r.p), tail(r.m), tail(r.v), str(r.a) + " | " + str(r.b)): float(r.d) for r in g.query(PRE + """SELECT ?p ?m ?v ?a ?b ?d
      {?o hz:classPair ?c; hz:palette ?p; hz:simulationModel ?m; hz:viewingCondition ?v; hz:deltaE2000 ?d.
       ?c hz:shallowerClass/skos:prefLabel ?a; hz:deeperClass/skos:prefLabel ?b FILTER(lang(?a)='ja' && lang(?b)='ja')}""")}
    low = {(tail(r.p), tail(r.m), tail(r.v)): float(r.d) for r in g.query(PRE + "SELECT ?p ?m ?v ?d {?o hz:leastDistinguishablePair ?c; hz:palette ?p; hz:simulationModel ?m; hz:viewingCondition ?v; hz:deltaE2000 ?d}")}
    R = rows("color_difference.csv")
    for r in R:
        k = (SLUG[r["palette"]], model(r), VIS[r["vision"]])
        x = low[k] if r["pair"] == "min_all_pairs" else got[(*k, r["pair"])]
        assert x == pytest.approx(float(r["dE00"]), abs=6e-4)
    assert len(got) == 4 * 7 * 15 + 7 * 28 and len(low) == 35


def test_reading_and_basemap_match_csv(g):
    got = {(tail(r.p), tail(r.m), tail(r.v), Decimal(r.s)): tuple(map(Decimal, (r.a, r.b, r.c))) for r in g.query(PRE + "SELECT ?p ?m ?v ?s ?a ?b ?c {?o hz:assumedNoise ?s; hz:palette ?p; hz:simulationModel ?m; hz:viewingCondition ?v; hz:errorRate ?a; hz:underestimateRate ?b; hz:missed3mRate ?c}")}
    want = {(SLUG[r["palette"]], model(r), VIS[r["vision"]], Decimal(r["sigma"])): tuple(Decimal(r[c]) for c in ("error_rate", "underestimate_rate", "missed_3m_rate")) for r in rows("legend_reading.csv")}
    assert got == want
    got = {(tail(r.p), int(r.y), tail(r.v), str(r.a)): (str(r.b), int(r.s), Decimal(r.d)) for r in g.query(PRE + "SELECT ?p ?y ?v ?a ?b ?s ?d {?o hz:basemapGray ?y; hz:palette ?p; hz:viewingCondition ?v; hz:depthClass/skos:prefLabel ?a; hz:nearestLegendClass/skos:prefLabel ?b; hz:classShift ?s; hz:deltaE2000 ?d FILTER(lang(?a)='ja' && lang(?b)='ja')}")}
    want = {(SLUG[r["palette"]], int(r["basemap_gray"]), VIS[r["vision"]], r["true_level"]): (r["nearest_legend"], int(r["shift"]), Decimal(r["dE_to_own_legend"])) for r in rows("basemap.csv")}
    assert got == want


def test_depth_classes_are_contiguous(g):
    for s in ("standard6", "detailed8"):
        q = list(g.query(PRE + f"SELECT ?a ?b {{?c skos:inScheme <{BASE}depth/{s}>; hz:minDepthInclusive ?a; hz:order ?k OPTIONAL {{?c hz:maxDepthExclusive ?b}}}} ORDER BY ?k"))
        assert float(q[0].a) == 0 and q[-1].b is None
        assert all(float(x.b) == float(y.a) for x, y in zip(q, q[1:]))


def test_observations_are_complete_and_unique(g):
    for ds in g.subjects(RDF.type, QB.DataSet):
        comp = list(g.objects(g.value(ds, QB.structure), QB.component))
        dims = [g.value(c, QB.dimension) for c in comp if g.value(c, QB.dimension)]
        meas = [g.value(c, QB.measure) for c in comp if g.value(c, QB.measure)]
        keys = [tuple(g.value(o, p) for p in dims) for o in g.subjects(QB.dataSet, ds)]
        assert len(keys) == len(set(keys)) > 0 and all(None not in k for k in keys)
        assert all(len(list(g.objects(o, p))) == 1 for o in g.subjects(QB.dataSet, ds) for p in dims + meas)


def test_shacl(g):
    pyshacl = pytest.importorskip("pyshacl")
    h = Graph()
    for t in Graph().parse(DOCS / "data/legend.ttl"): h.add(t)
    for t in Graph().parse(DOCS / "data/color-difference.ttl"): h.add(t)
    ok, _, text = pyshacl.validate(h, shacl_graph=str(DOCS / "shapes.ttl"))
    assert ok, text


def test_every_uri_opens(g):
    ids = {}
    for x in {x for t in g for x in t if isinstance(x, URIRef) and str(x).startswith(BASE)}:
        doc, _, frag = str(x)[len(BASE):].partition("#")
        f = DOCS / (doc or "index")
        if not f.is_file():
            f = f.with_name(f.name + ".html")
        assert f.is_file(), x
        if frag and not doc.startswith("dataset/") and not frag.startswith("colors"):
            ids.setdefault(f, set(re.findall(r'id="([^"]+)"', f.read_text(encoding="utf-8"))))
            assert frag in ids[f], x
    for o in g.subjects(RDF.type, QB.Observation):
        doc, _, frag = str(o)[len(BASE):].partition("#")
        f = DOCS / (doc + ".html")
        ids.setdefault(f, set(re.findall(r'id="([^"]+)"', f.read_text(encoding="utf-8"))))
        assert frag in ids[f], o


def test_no_undefined_terms(g):
    ns = BASE + "ns#"
    used = {x for t in g for x in t if str(x).startswith(ns)}
    assert not [x for x in used if (x, RDF.type, None) not in g]
