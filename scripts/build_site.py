"""build_lod.py から呼ばれ、すべてのURIを開けるようにする静的ページを docs/ に書き出す。"""
import html
import json
import re
import shutil
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

from rdflib import BNode, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, FOAF, QB, RDF, RDFS, SKOS

import build_lod as L

DOCS, BASE, HZ = L.DOCS, L.BASE, L.HZ
P = urlparse(BASE).path
E = html.escape
ASSETS = Path(__file__).resolve().parent / "site"
WELL_KNOWN = {
    str(RDF.type): "種類", str(RDFS.label): "名前", str(RDFS.comment): "説明", str(SKOS.prefLabel): "名前",
    str(SKOS.inScheme): "属する区分表", str(SKOS.topConceptOf): "最上位の区分として属する表", str(SKOS.hasTopConcept): "含まれる区分",
    str(SKOS.notation): "コード", str(SKOS.exactMatch): "同じもの", str(SKOS.broadMatch): "含まれる先の区分", str(SKOS.relatedMatch): "関連する用語",
    str(DCTERMS.source): "出典", str(DCTERMS.subject): "主題（国立国会図書館件名標目）", str(DCTERMS.license): "ライセンス",
    str(DCTERMS.title): "名前", str(DCTERMS.creator): "作成者", str(DCTERMS.publisher): "提供者", str(DCTERMS.issued): "公開日",
    str(DCTERMS.description): "説明", str(DCTERMS.conformsTo): "仕様書", str(DCTERMS.bibliographicCitation): "文献",
    str(DCTERMS.references): "参考文献", str(DCTERMS.rights): "権利表示", str(DCTERMS.hasPart): "含まれるデータ",
    str(L.QUDT.hasUnit): "単位", str(L.SDO.color): "色", str(L.PROV.wasDerivedFrom): "元にした配色",
    str(L.PROV.wasGeneratedBy): "作った方法", str(L.PROV.used): "使ったもの", str(L.PROV.wasAssociatedWith): "行った人",
    str(L.DCAT.landingPage): "配布ページ", str(L.DCAT.distribution): "ダウンロード", str(FOAF.name): "名前", str(FOAF.homepage): "ホームページ",
    str(RDFS.seeAlso): "関連ページ", str(QB.structure): "データの構造", str(L.OWL.versionInfo): "版", str(L.VOID.triples): "トリプル数",
    str(L.VOID.exampleResource): "URIの例", str(L.VOID.vocabulary): "使っている語彙", str(L.VOID.uriSpace): "URIの共通部分",
}
KIND = {"DepthClass": "浸水深の区分", "DepthThreshold": "浸水深の境目", "Palette": "配色", "LegendColor": "凡例の色",
        "ViewingCondition": "見え方", "SimulationModel": "計算モデル", "ClassPair": "区分の組", "TileLayer": "地図タイル"}
NDL_NAMES = {"001348030": "ハザードマップ", "00571545": "水害", "00570954": "色覚異常", "00562820": "配色", "00566917": "洪水"}


def curie(x):
    s = str(x)
    for k, v in L.NS.items():
        if s.startswith(str(v)) and s != str(v):
            return f"{k}:{s[len(str(v)):]}"
    return s


def path(uri):
    return P + str(uri)[len(BASE):]


def label(g, x):
    for p in (SKOS.prefLabel, RDFS.label, DCTERMS.title, FOAF.name):
        for o in g.objects(x, p):
            if o.language == "ja":
                return str(o)
    s = str(x)
    if x in (L.CCBY, L.UNIT.M):
        return "CC BY 4.0" if x == L.CCBY else "メートル"
    if s.startswith(str(L.NDLSH)):
        return NDL_NAMES[s.rsplit("/", 1)[1]]
    return curie(x)


def page(title, body, head="", cls=""):
    return f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><link rel="stylesheet" href="{P}style.css"><link rel="icon" href="{P}icon.svg">{head}</head>
<body class="{cls}">{body}
<footer><p>山口 哲平（愛媛大学）が個人で作成した研究データです。公的機関のデータではありません。避難の判断には、お住まいの自治体の公式ハザードマップを使ってください。</p>
<p>ライセンスは<a href="{L.CCBY}">CC BY 4.0</a>です。<a href="{L.REPO}">ソースコード</a></p></footer></body></html>"""


def value(g, o):
    if isinstance(o, URIRef):
        s = str(o)
        if s.startswith(BASE):
            sw = swatch(g, o)
            return f'{sw}<a href="{E(path(o))}">{E(label(g, o))}</a>'
        return f'<a href="{E(s)}">{E(label(g, o))}</a>'
    if isinstance(o, BNode):
        return ""
    if re.fullmatch(r"#[0-9a-f]{6}", str(o)):
        return f'<i class="sw" style="background:{o}"></i>{o}'
    return E(str(o)) + (' <small>英語</small>' if o.language == "en" else "")


def swatch(g, x):
    c = g.value(x, L.SDO.color)
    return f'<i class="sw" style="background:{c}"></i>' if c else ""


def prop(g, p):
    return WELL_KNOWN.get(str(p)) or label(g, p)


def rows_of(g, s, skip=()):
    by = defaultdict(list)
    for p, o in g.predicate_objects(s):
        if p not in skip:
            by[p].append(o)
    order = [SKOS.prefLabel, RDFS.label, DCTERMS.title, RDF.type, RDFS.comment]
    out = []
    for p in sorted(by, key=lambda p: (order.index(p) if p in order else 9, prop(g, p))):
        vs = by[p]
        if p == HZ.colors:
            vs = list(Collection(g, vs[0]))
        else:
            vs = sorted(vs, key=lambda o: (getattr(o, "language", "") != "ja", str(o)))
        inner = "".join(f"<li>{value(g, o)}</li>" for o in vs if not (p == RDF.type and o == SKOS.Concept))
        out.append(f'<tr><th scope="row">{E(prop(g, p))}<code>{E(curie(p))}</code></th><td><ul>{inner}</ul></td></tr>')
    return "".join(out)


def describe(g, doc):
    """docのURIと、その#付きの子の記述だけを取り出す。"""
    sub = L.new_graph()
    for s in {doc, *[x for x in g.subjects() if str(x).startswith(str(doc) + "#")]}:
        todo = [s]
        while todo:
            x = todo.pop()
            for t in g.triples((x, None, None)):
                if t not in sub:
                    sub.add(t)
                    if isinstance(t[2], BNode):
                        todo.append(t[2])
    return sub


def write_doc(doc, body, sub, title, cls="", embed=True):
    rel = str(doc)[len(BASE):]
    f = DOCS / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    jl = sub.serialize(format="json-ld", context=L.CONTEXT, indent=0, ensure_ascii=False)
    f.with_name(f.name + ".ttl").write_text(sub.serialize(format="turtle"), encoding="utf-8")
    f.with_name(f.name + ".jsonld").write_text(jl, encoding="utf-8")
    head = (f'<link rel="canonical" href="{doc}"><link rel="alternate" type="text/turtle" href="{P}{rel}.ttl">'
            f'<link rel="alternate" type="application/ld+json" href="{P}{rel}.jsonld">')
    if embed:
        head += '<script type="application/ld+json">' + jl.replace("</", "<\\/") + "</script>"
    nav = f'<header class="mini"><a href="{P}">浸水深凡例LOD</a></header>'
    foot = (f'<p class="files">このページのデータ：<a href="{P}{rel}.ttl">Turtle</a>、<a href="{P}{rel}.jsonld">JSON-LD</a></p>')
    out = page(f"{title}｜浸水深凡例LOD", f"{nav}<main>{body}{foot}</main>", head, cls)
    f.with_name(f.name + ".html").write_text(out, encoding="utf-8")
    if any(str(x).startswith(str(doc) + "/") for x in ALL):  # 同名フォルダがあるときも開けるように
        f.mkdir(exist_ok=True)
        (f / "index.html").write_text(out, encoding="utf-8")


def incoming(g, doc):
    by = defaultdict(set)
    for s, p in g.subject_predicates(doc):
        if (s, RDF.type, QB.Observation) in g or not str(s).startswith(BASE) or str(s).split("#")[0] == str(doc):
            continue
        by[p].add(s)
    if not by:
        return ""
    r = "".join(f'<tr><th scope="row">「{E(prop(g, p))}」として<code>{E(curie(p))}</code></th><td><ul>' +
                "".join(f"<li>{value(g, s)}</li>" for s in sorted(v)) + "</ul></td></tr>" for p, v in sorted(by.items()))
    return f"<h2>ここを参照しているデータ</h2><table class=props>{r}</table>"


def resource_page(g, doc):
    sub = describe(g, doc)
    kinds = [KIND[str(t)[len(str(HZ)):]] for t in g.objects(doc, RDF.type) if str(t).startswith(str(HZ)) and str(t)[len(str(HZ)):] in KIND]
    title = label(g, doc)
    strip = ""
    if (doc, RDF.type, HZ.Palette) in g:
        strip = '<div class="strip">' + "".join(
            f'<a href="{path(c)}" style="background:{g.value(c, L.SDO.color)}">{E(label(g, g.value(c, HZ.depthClass)))}</a>'
            for c in Collection(g, g.value(doc, HZ.colors))) + "</div>"
    elif g.value(doc, L.SDO.color):
        strip = f'<div class="strip one"><span style="background:{g.value(doc, L.SDO.color)}">{g.value(doc, L.SDO.color)}</span></div>'
    children = "".join(f'<h2 id="{E(str(x).split("#")[1])}">{E(label(g, x)) if label(g, x) != str(x) and ":" not in label(g, x) else "地図に重ねるときの色"}</h2><table class=props>{rows_of(g, x)}</table>'
                       for x in sorted(set(sub.subjects())) if "#" in str(x) and not (x, RDF.rest, None) in g
                       and not (x, RDF.type, L.DCAT.Distribution) in g)
    lead = f'<p class="kind">{"、".join(kinds)}</p>' if kinds else ""
    body = f'<h1>{E(title)}</h1>{lead}<p class="uri">{doc}</p>{strip}<table class=props>{rows_of(g, doc)}</table>{children}{incoming(g, doc)}'
    write_doc(doc, body, sub, title)


def dataset_page(g, doc):
    sub = describe(g, doc)
    comps = [(int(g.value(c, QB.order) or 99), g.value(c, QB.dimension) or g.value(c, QB.measure))
             for c in g.objects(g.value(doc, QB.structure), QB.component)]
    cols = [p for _, p in sorted(comps, key=lambda t: (t[0], str(t[1])))]
    obs = sorted(g.subjects(QB.dataSet, doc), key=lambda o: [str(g.value(o, c)) for c in cols])
    names = {}

    def cell(o):
        if isinstance(o, URIRef):
            if o not in names:
                names[o] = f'<a href="{path(o)}">{E(label(g, o))}</a>'
            return names[o]
        return E(str(o))
    th = "".join(f'<th scope="col"><a href="{path(c)}">{E(label(g, c))}</a></th>' for c in cols)
    tr = "\n".join(f'<tr id="{E(str(o).split("#")[1])}">' + "".join(f"<td>{cell(g.value(o, c))}" for c in cols) for o in obs)
    skip = {QB.structure}
    title = label(g, doc)
    body = (f'<h1>{E(title)}</h1><p class="uri">{doc}</p><table class=props>{rows_of(g, doc, skip)}</table>'
            f'<h2>{len(obs):,}件の結果</h2><div class="scroll"><table class="data"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>')
    write_doc(doc, body, sub, title, "wide", embed=False)


def vocab_page(g):
    doc = URIRef(BASE + "ns")
    sub = describe(g, doc)
    terms = sorted(x for x in set(sub.subjects()) if "#" in str(x))
    secs = "".join(f'<section id="{E(str(x).split("#")[1])}"><h2>{E(label(g, x))}<code>{E(curie(x))}</code></h2><table class=props>{rows_of(g, x, {RDFS.isDefinedBy, RDFS.label})}</table></section>' for x in terms)
    write_doc(doc, f'<h1>浸水深凡例の語彙</h1><p>接頭辞は hz: です。既存の語彙（SKOS、RDF Data Cube、DCAT、PROV、QUDT）にない言葉だけを定義しています。</p><p class="uri">{HZ}</p>{secs}', sub, "語彙", embed=False)


def index_data(g):
    pals = {}
    for n in ("mlit-standard6", "proposal-a", "proposal-b"):
        x = L.u("palette/" + n)
        pals[n] = dict(label=label(g, x), uri=str(x), colors=[str(g.value(c, L.SDO.color)) for c in Collection(g, g.value(x, HZ.colors))])
    vis = [dict(id=L.VISION[v][0], label=label(g, L.vis_uri(v)), matrix=str(g.value(L.vis_uri(v), HZ.linearRgbMatrix) or "")) for v in ("normal", "protan", "deutan", "tritan", "gray")]
    least = {}
    for o in g.subjects(QB.dataSet, L.u("dataset/least-distinguishable")):
        if g.value(o, HZ.simulationModel) == L.u("model/vienot1999"):
            continue
        p, v = (str(g.value(o, q)).rsplit("/", 1)[1] for q in (HZ.palette, HZ.viewingCondition))
        pr = g.value(o, HZ.leastDistinguishablePair)
        least[f"{p}|{v}"] = [float(g.value(o, HZ.deltaE2000)), label(g, g.value(pr, HZ.shallowerClass)), label(g, g.value(pr, HZ.deeperClass)),
                             int(g.value(g.value(pr, HZ.shallowerClass), HZ.order)), int(g.value(g.value(pr, HZ.deeperClass), HZ.order))]
    return dict(palettes=pals, visions=vis, least=least, tiles=str(g.value(L.u("layer/flood-l2"), HZ.tileUrlTemplate)), path=P)


def index_page(g, counts):
    d = index_data(g)
    rows = ""
    for k in range(1, 7):
        c = L.level_uri("std", k)
        sw = "".join(f'<td><a class="cell" href="{P}palette/{n}/{k}" style="background:{v["colors"][k-1]}">{v["colors"][k-1]}</a></td>' for n, v in d["palettes"].items())
        rows += f'<tr><th scope="row"><a href="{path(c)}">{E(label(g, c))}</a></th><td class="num">{k}</td>{sw}</tr>'
    dl = "".join(f'<tr><th scope="row">{E(t)}</th><td class="num">{counts[n]:,}</td><td><a href="{P}data/{n}.ttl">Turtle</a></td><td><a href="{P}data/{n}.jsonld">JSON-LD</a></td></tr>'
                 for n, t in [("all", "すべて"), *L.FILES])
    t = (ASSETS / "index.html").read_text(encoding="utf-8")
    cat = describe(g, L.u("dataset/all")).serialize(format="json-ld", context=L.CONTEXT, indent=0, ensure_ascii=False)
    for k, v in {"ROWS": rows, "DOWNLOADS": dl, "P": P, "BASE": BASE, "REPO": L.REPO, "TRIPLES": f"{counts['all']:,}",
                 "DATA": json.dumps(d, ensure_ascii=False)}.items():
        t = t.replace("{{" + k + "}}", v)
    head = f'<meta name="description" content="洪水ハザードマップの凡例（浸水深の区分と色）を、色覚特性ごとの見分けやすさまでつないだLinked Open Dataです。"><script type="application/ld+json">{cat}</script>'
    (DOCS / "index.html").write_text(page("浸水深凡例LOD", t, head, "home"), encoding="utf-8")


ALL = set()


def write(g, counts):
    DOCS.mkdir(exist_ok=True)
    for f in ("style.css", "app.js", "sparql.js", "icon.svg"):
        shutil.copy(ASSETS / f, DOCS / f)
    docs = {URIRef(str(s).split("#")[0]) for s in g.subjects() if str(s).startswith(BASE)}
    ALL.update(docs)
    for doc in sorted(docs):
        rel = str(doc)[len(BASE):]
        if rel == "ns":
            vocab_page(g)
        elif (doc, RDF.type, QB.DataSet) in g:
            dataset_page(g, doc)
        elif rel == "about":
            me = L.u("about#creator")
            write_doc(doc, f'<h1 id="creator">作成者</h1><table class=props>{rows_of(g, me)}</table>', describe(g, doc), "作成者")
        elif rel:
            resource_page(g, doc)
    index_page(g, counts)
    (DOCS / ".nojekyll").write_text("")
