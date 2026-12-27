"""results/ のCSVと src/hazardcolor から Linked Open Data を作り docs/ に書き出す。

    pip install -e ".[lod]"
    python scripts/build_lod.py

数値はすべて results/ のCSV、または同じ計算コードから取り、手入力しない。
"""
import csv
import html
import itertools
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import numpy as np
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCAT, DCTERMS, FOAF, OWL, PROV, QB, RDF, RDFS, SKOS, VOID, XSD
from hazardcolor import metrics as m, palettes as pal
from hazardcolor.color import MACHADO, contrast_with_black, lab

# 公開先を変えるときは、この1行だけを直して作り直す
BASE = "https://yamaguchiteppei.github.io/Hazardmap_color_accessibility/"
REPO = "https://github.com/yamaguchiteppei/Hazardmap_color_accessibility"
VERSION, ISSUED = "1.0.0", "2026-12-28"
DOCS = ROOT / "docs"

HZ = Namespace(BASE + "ns#")
SDO = Namespace("https://schema.org/")
QUDT = Namespace("http://qudt.org/schema/qudt/")
UNIT = Namespace("http://qudt.org/vocab/unit/")
WD = Namespace("http://www.wikidata.org/entity/")
OBO = Namespace("http://purl.obolibrary.org/obo/")
NDLSH = Namespace("http://id.ndl.go.jp/auth/ndlsh/")
CCBY = URIRef("https://creativecommons.org/licenses/by/4.0/")

TEBIKI = URIRef("https://www.mlit.go.jp/river/basic_info/jigyo_keikaku/saigai/tisiki/hazardmap/pdf/suigai_hazardmap_tebiki.pdf")
MANUAL = URIRef("https://nlftp.mlit.go.jp/ksj/gml/datalist/A31_manual.pdf")
KSJ_SPEC = URIRef("https://nlftp.mlit.go.jp/ksj/gml/product_spec/KS-PS-A31a-v4_2.pdf")
PORTAL = URIRef("https://disaportal.gsi.go.jp/hazardmapportal/hazardmap/copyright/opendata.html")
MACHADO_DOI = URIRef("https://doi.org/10.1109/TVCG.2009.113")
SHARMA_DOI = URIRef("https://doi.org/10.1002/col.20070")

NS = dict(hz=HZ, rdf=RDF, schema=SDO, qudt=QUDT, unit=UNIT, qb=QB, dcat=DCAT, dcterms=DCTERMS, foaf=FOAF, prov=PROV,
          skos=SKOS, void=VOID, owl=OWL, rdfs=RDFS, xsd=XSD, wd=WD, obo=OBO, ndlsh=NDLSH)


def u(path):
    return URIRef(BASE + path)


def ja(s):
    return Literal(s, lang="ja")


def en(s):
    return Literal(s, lang="en")


def dec(x):
    s = str(x)
    return Literal(s if "." in s else s + ".0", datatype=XSD.decimal)


def new_graph():
    g = Graph(bind_namespaces="none")
    for k, v in NS.items():
        g.bind(k, v)
    return g


def load(name):
    return list(csv.DictReader(open(ROOT / "results" / name, encoding="utf-8")))


# ---- 浸水深の区分 --------------------------------------------------------
STD = [("0", "0.5"), ("0.5", "3"), ("3", "5"), ("5", "10"), ("10", "20"), ("20", None)]
DET = [("0", "0.3"), ("0.3", "0.5"), ("0.5", "1"), ("1", "3"), ("3", "5"), ("5", "10"), ("10", "20"), ("20", None)]
DET_TO_STD = [1, 1, 2, 2, 3, 4, 5, 6]
THRESH = {"0.5": ("0_5m", "1階の床の高さに相当"), "3": ("3m", "2階の床下に相当"), "5": ("5m", "一般的な家屋の2階が水没")}
THRESH_EN = {"0.5": "About the height of the ground floor", "3": "About the underside of the second floor",
             "5": "Second floor of an ordinary house is submerged"}


def level_uri(scheme, k):  # k は1始まり
    return u(f"depth/{'rank' if scheme == 'std' else 'detail'}{k}")


def en_range(lo, hi):
    return f"under {hi} m" if lo == "0" else f"{lo} m or more" if hi is None else f"{lo} m to under {hi} m"


def depth_graph():
    g = new_graph()
    for scheme, rows, labels, title, etitle in (
            ("std", STD, pal.LEVELS, "浸水深の区分（標準6段階）", "Flood depth classes (standard, 6 levels)"),
            ("det", DET, pal.LEVELS8, "浸水深の区分（詳細8段階）", "Flood depth classes (detailed, 8 levels)")):
        s = u("depth/standard6" if scheme == "std" else "depth/detailed8")
        g.add((s, RDF.type, SKOS.ConceptScheme))
        g.add((s, SKOS.prefLabel, ja(title))); g.add((s, SKOS.prefLabel, en(etitle)))
        g.add((s, DCTERMS.source, TEBIKI))
        g.add((s, DCTERMS.subject, NDLSH["001348030"])); g.add((s, DCTERMS.subject, NDLSH["00571545"]))
        if scheme == "std":
            g.add((s, DCTERMS.source, KSJ_SPEC))
        for k, ((lo, hi), lab_ja) in enumerate(zip(rows, labels), 1):
            c = level_uri(scheme, k)
            g.add((c, RDF.type, HZ.DepthClass)); g.add((c, RDF.type, SKOS.Concept))
            g.add((c, SKOS.inScheme, s)); g.add((c, SKOS.topConceptOf, s)); g.add((s, SKOS.hasTopConcept, c))
            g.add((c, SKOS.prefLabel, ja(lab_ja))); g.add((c, SKOS.prefLabel, en(en_range(lo, hi))))
            g.add((c, HZ.order, Literal(k)))
            g.add((c, HZ.minDepthInclusive, dec(lo)))
            if hi:
                g.add((c, HZ.maxDepthExclusive, dec(hi)))
            g.add((c, QUDT.hasUnit, UNIT.M))
            if scheme == "std":
                g.add((c, SKOS.notation, Literal(str(k), datatype=HZ.KsjDepthRankCode)))
                g.add((c, HZ.ksjDepthRankCode, Literal(str(k))))
            else:
                std = level_uri("std", DET_TO_STD[k - 1])
                g.add((c, SKOS.exactMatch if (lo, hi) in STD else SKOS.broadMatch, std))
            if k > 1:
                g.add((level_uri(scheme, k - 1), HZ.nextDeeper, c))
    for t, (slug, why) in THRESH.items():
        s = u(f"threshold/{slug}")
        g.add((s, RDF.type, HZ.DepthThreshold))
        g.add((s, RDFS.label, ja(f"浸水深 {t}m の境目"))); g.add((s, RDFS.label, en(f"{t} m depth threshold")))
        g.add((s, HZ.depth, dec(t))); g.add((s, QUDT.hasUnit, UNIT.M))
        g.add((s, RDFS.comment, ja(why))); g.add((s, RDFS.comment, en(THRESH_EN[t])))
        g.add((s, DCTERMS.source, MANUAL))
        for scheme, rows in (("std", STD), ("det", DET)):
            for k, (lo, hi) in enumerate(rows, 1):
                if hi == t:
                    g.add((s, HZ.shallowerClass, level_uri(scheme, k)))
                if lo == t:
                    g.add((s, HZ.deeperClass, level_uri(scheme, k)))
    return g


# ---- 配色 ----------------------------------------------------------------
PALETTES = {
    "standard": ("mlit-standard6", "国の標準配色（6段階）", "MLIT standard palette (6 levels)", "std"),
    "standard_detailed8": ("mlit-detailed8", "国の標準配色（詳細8段階）", "MLIT standard palette (detailed, 8 levels)", "det"),
    "proposal_A": ("proposal-a", "提案配色A（カラー表示向け）", "Proposed palette A (for colour display)", "std"),
    "proposal_B": ("proposal-b", "提案配色B（白黒コピーも考慮）", "Proposed palette B (also considers grayscale)", "std"),
    "ylorrd": ("ylorrd6", "ColorBrewer YlOrRd（比較用）", "ColorBrewer YlOrRd (for comparison)", "std"),
}


def pal_uri(name):
    return u("palette/" + PALETTES[name][0])


def palette_arrays():
    rows = {}
    for r in load("palettes.csv"):
        rows.setdefault(r["palette"], []).append(r)
    L, c = lab(pal.DETAILED)[:, 0], contrast_with_black(pal.DETAILED)
    rows["standard_detailed8"] = [
        dict(zip(("R", "G", "B"), map(int, p)), hex="#%02x%02x%02x" % tuple(map(int, p)),
             **dict(zip(("fgR", "fgG", "fgB", "transparency"), map(int, t))), Lstar=round(L[i], 1), contrast_black=round(c[i], 1))
        for i, (p, t) in enumerate(zip(pal.DETAILED, pal.DETAILED_RGBT))]
    return rows


def palette_graph(P):
    g = new_graph()
    summary = json.load(open(ROOT / "results/summary.json"))
    for name, (slug, lj, le, scheme) in PALETTES.items():
        s = pal_uri(name)
        g.add((s, RDF.type, HZ.Palette))
        g.add((s, RDFS.label, ja(lj))); g.add((s, RDFS.label, en(le)))
        g.add((s, HZ.classScheme, u("depth/standard6" if scheme == "std" else "depth/detailed8")))
        if name.startswith("standard"):
            g.add((s, HZ.status, u("ns#OfficialGuideline"))); g.add((s, DCTERMS.source, TEBIKI))
        elif name.startswith("proposal"):
            g.add((s, HZ.status, u("ns#ResearchProposal"))); g.add((s, PROV.wasDerivedFrom, pal_uri("standard")))
            g.add((s, PROV.wasGeneratedBy, u("activity/optimisation")))
            g.add((s, HZ.meanShiftFromStandard, dec(round(summary["mean_shift"][name], 2))))
            g.add((s, RDFS.comment, ja("計算による検討用の候補で、公的な基準ではありません。当事者による評価は行っていません。")))
        else:
            g.add((s, HZ.status, u("ns#ComparisonOnly"))); g.add((s, DCTERMS.source, URIRef("https://colorbrewer2.org/")))
            g.add((s, DCTERMS.rights, en("This product includes color specifications and designs developed by Cynthia Brewer (http://colorbrewer.org/).")))
        members = []
        for k, r in enumerate(P[name], 1):
            c = u(f"palette/{slug}/{k}"); members.append(c)
            d = level_uri(scheme, k)
            g.add((c, RDF.type, HZ.LegendColor))
            g.add((c, HZ.palette, s)); g.add((c, HZ.depthClass, d)); g.add((c, HZ.order, Literal(k)))
            lv = (pal.LEVELS if scheme == "std" else pal.LEVELS8)[k - 1]
            g.add((c, RDFS.label, ja(f"{lj} {lv}")))
            g.add((c, SDO.color, Literal(r["hex"])))
            for p, col in ((HZ.red, "R"), (HZ.green, "G"), (HZ.blue, "B")):
                g.add((c, p, Literal(int(r[col]))))
            if r["fgR"] != "":
                o = u(f"palette/{slug}/{k}#overlay")
                g.add((c, HZ.overlay, o)); g.add((o, RDF.type, HZ.OverlayColor))
                g.add((o, HZ.transparency, Literal(int(r["transparency"]))))
                for p, col in ((HZ.red, "fgR"), (HZ.green, "fgG"), (HZ.blue, "fgB")):
                    g.add((o, p, Literal(int(r[col]))))
            g.add((c, HZ.lightness, dec(r["Lstar"]))); g.add((c, HZ.contrastWithBlack, dec(r["contrast_black"])))
        head = u(f"palette/{slug}#colors")
        g.add((s, HZ.colors, head)); Collection(g, head, members)
    return g


# ---- 見え方と計算モデル ----------------------------------------------------
VISION = {
    "normal": ("normal", "一般色覚", "Normal colour vision", []),
    "protan": ("protanopia", "1型色覚（2色覚）", "Protanopia", [OBO.HP_0011522, OBO.MONDO_0010565, OBO.DOID_13910]),
    "deutan": ("deuteranopia", "2型色覚（2色覚）", "Deuteranopia", [WD.Q1201709, OBO.HP_0011520]),
    "tritan": ("tritanopia", "3型色覚（2色覚）", "Tritanopia", [OBO.HP_0000552, OBO.MONDO_0008610, OBO.DOID_11661]),
    "gray": ("grayscale", "白黒印刷", "Grayscale print", []),
}


def vis_uri(v):
    return u("vision/" + VISION[v][0])


def vision_graph():
    g = new_graph()
    sch = u("vision/scheme")
    g.add((sch, RDF.type, SKOS.ConceptScheme))
    g.add((sch, SKOS.prefLabel, ja("地図の見え方の条件"))); g.add((sch, SKOS.prefLabel, en("Viewing conditions")))
    for v, (slug, lj, le, links) in VISION.items():
        s = vis_uri(v)
        g.add((s, RDF.type, SKOS.Concept)); g.add((s, RDF.type, HZ.ViewingCondition))
        g.add((s, SKOS.inScheme, sch)); g.add((s, SKOS.prefLabel, ja(lj))); g.add((s, SKOS.prefLabel, en(le)))
        for x in links:  # 計算条件と医学用語は同じものではないので relatedMatch にとどめる
            g.add((s, SKOS.relatedMatch, x))
        if v in MACHADO:
            g.add((s, DCTERMS.subject, NDLSH["00570954"]))
            g.add((s, HZ.linearRgbMatrix, Literal(" ".join(str(x) for x in MACHADO[v].ravel()))))
    for slug, lj, le in (("none", "変換なし", "No simulation"),
                         ("luminance", "輝度を保つ白黒化（白黒コピーの理想化）", "Luminance-preserving grayscale conversion")):
        s = u("model/" + slug)
        g.add((s, RDF.type, HZ.SimulationModel)); g.add((s, RDFS.label, ja(lj))); g.add((s, RDFS.label, en(le)))
    for slug, lj, le, src in (
            ("machado2009", "Machadoら (2009) の色覚シミュレーション", "Machado et al. (2009) simulation, severity 1.0", MACHADO_DOI),
            ("vienot1999", "Viénotら (1999) の色覚シミュレーション", "Viénot et al. (1999) simulation", None)):
        s = u("model/" + slug)
        g.add((s, RDF.type, HZ.SimulationModel)); g.add((s, RDFS.label, ja(lj))); g.add((s, RDFS.label, en(le)))
        if src is not None:
            g.add((s, DCTERMS.source, src))
        else:
            g.add((s, DCTERMS.bibliographicCitation, en("Viénot, F., Brettel, H. & Mollon, J. D. (1999). Digital video colourmaps for checking the legibility of displays by dichromats. Color Research & Application, 24(4), 243-252.")))
    return g


# ---- 国の配信タイル ---------------------------------------------------------
TILES = {
    "flood-l2": ("洪水浸水想定区域（想定最大規模）", "Flood inundation (maximum assumed scale)", "01_flood_l2_shinsuishin_data"),
    "flood-l1": ("洪水浸水想定区域（計画規模）", "Flood inundation (design scale)", "01_flood_l1_shinsuishin_newlegend_data"),
    "storm-surge": ("高潮浸水想定区域", "Storm surge inundation", "03_hightide_l2_shinsuishin_data"),
    "tsunami": ("津波浸水想定", "Tsunami inundation", "04_tsunami_newlegend_data"),
}


def tile_graph():
    g = new_graph()
    for slug, (lj, le, path) in TILES.items():
        s = u("layer/" + slug)
        g.add((s, RDF.type, HZ.TileLayer)); g.add((s, RDF.type, DCAT.Dataset))
        g.add((s, DCTERMS.title, ja(lj + " 重ねるハザードマップ"))); g.add((s, DCTERMS.title, en(le + ", Kasaneru Hazard Map tiles")))
        g.add((s, HZ.tileUrlTemplate, Literal(f"https://disaportaldata.gsi.go.jp/raster/{path}/{{z}}/{{x}}/{{y}}.png")))
        g.add((s, HZ.minZoom, Literal(2))); g.add((s, HZ.maxZoom, Literal(17)))
        g.add((s, HZ.legendPalette, pal_uri("standard")))
        g.add((s, DCAT.landingPage, PORTAL)); g.add((s, DCTERMS.source, PORTAL))
        g.add((s, DCTERMS.publisher, ja("国土交通省・国土地理院 ハザードマップポータルサイト")))
        g.add((s, DCTERMS.subject, NDLSH["001348030"]))
    g.add((u("layer/flood-l2"), RDFS.comment, ja("2026-12-28に東京都江東区付近と愛媛県大洲市付近の2枚のタイルで、3〜5mと10〜20mの色が標準配色と一致することを確認。")))
    g.add((u("layer/tsunami"), RDFS.comment, ja("津波では、浸水深に代えて基準水位が使われることがあります。")))
    ksj = u("layer/ksj-a31a")
    g.add((ksj, RDF.type, DCAT.Dataset))
    g.add((ksj, DCTERMS.title, ja("国土数値情報 洪水浸水想定区域（河川単位）")))
    g.add((ksj, DCTERMS.conformsTo, KSJ_SPEC)); g.add((ksj, HZ.classScheme, u("depth/standard6")))
    g.add((ksj, DCTERMS.publisher, ja("国土交通省"))); g.add((ksj, DCTERMS.subject, NDLSH["00566917"]))
    g.add((ksj, RDFS.comment, ja("浸水ランクコード1〜6が、depth/rank1〜rank6に対応します。")))
    return g


# ---- 測定結果 (RDF Data Cube) ------------------------------------------------
def dsd(g, ds, title_ja, title_en, dims, measures):
    d = u(f"dataset/{ds}"); s = u(f"dataset/{ds}#structure")
    g.add((d, RDF.type, QB.DataSet)); g.add((d, QB.structure, s))
    g.add((d, DCTERMS.title, ja(title_ja))); g.add((d, DCTERMS.title, en(title_en)))
    g.add((d, DCTERMS.license, CCBY))
    g.add((d, DCTERMS.issued, Literal(ISSUED, datatype=XSD.date)))
    g.add((s, RDF.type, QB.DataStructureDefinition))
    for i, p in enumerate(dims, 1):
        c = u(f"dataset/{ds}#d{i}")
        g.add((s, QB.component, c)); g.add((c, RDF.type, QB.ComponentSpecification))
        g.add((c, QB.dimension, p)); g.add((c, QB.order, Literal(i)))
    for i, p in enumerate(measures, 1):
        c = u(f"dataset/{ds}#m{i}")
        g.add((s, QB.component, c)); g.add((c, RDF.type, QB.ComponentSpecification)); g.add((c, QB.measure, p))
    return d


def obs(g, d, frag, triples):
    o = URIRef(f"{d}#{frag}")
    g.add((o, RDF.type, QB.Observation)); g.add((o, QB.dataSet, d))
    for p, v in triples:
        g.add((o, p, v))
    return o


MODELS = (("machado", "machado2009", m.VISIONS), ("vienot", "vienot1999", ("protan", "deutan")))


def model_slug(csv_name, vision):
    """CSVでは一般色覚と白黒印刷にも machado と書いてあるが、実際には色覚モデルを使っていない。"""
    return {"normal": "none", "gray": "luminance"}.get(vision) or dict((a, b) for a, b, _ in MODELS)[csv_name]


def pair_uri(scheme, i, j):
    return u(f"pair/{'rank' if scheme == 'std' else 'detail'}{i}-{j}")


def difference_graph():
    """全ペアの色差。隣り合うペアと最小値は results/color_difference.csv と一致することを確かめる。"""
    g = new_graph()
    ref = {(r["palette"], r["cvd_model"], r["vision"], r["pair"]): float(r["dE00"]) for r in load("color_difference.csv")}
    d = dsd(g, "color-difference", "浸水深区分どうしの色差", "Colour differences between depth classes",
            [HZ.palette, HZ.viewingCondition, HZ.simulationModel, HZ.classPair], [HZ.deltaE2000])
    d2 = dsd(g, "least-distinguishable", "最も見分けにくい2区分", "Least distinguishable pair of classes",
             [HZ.palette, HZ.viewingCondition, HZ.simulationModel], [HZ.deltaE2000, HZ.leastDistinguishablePair])
    g.add((d, DCTERMS.references, SHARMA_DOI))
    for scheme, n, labels in (("std", 6, pal.LEVELS), ("det", 8, pal.LEVELS8)):
        for i, j in itertools.combinations(range(1, n + 1), 2):
            p = pair_uri(scheme, i, j)
            g.add((p, RDF.type, HZ.ClassPair)); g.add((p, RDFS.label, ja(f"{labels[i-1]} と {labels[j-1]}")))
            g.add((p, HZ.shallowerClass, level_uri(scheme, i))); g.add((p, HZ.deeperClass, level_uri(scheme, j)))
    colors = {k: np.array([[float(r[c]) for c in "RGB"] for r in v]) for k, v in palette_arrays().items()}
    for name, (slug, _, _, scheme) in PALETTES.items():
        labels = pal.LEVELS if scheme == "std" else pal.LEVELS8
        pairs = list(itertools.combinations(range(len(labels)), 2))
        for model, _, visions in MODELS:
            for v in visions:
                mslug = model_slug(model, v)
                val = m.pair_diffs(colors[name], v, model)
                for (i, j), x in zip(pairs, val):
                    if j == i + 1:
                        assert abs(ref[name, model, v, f"{labels[i]} | {labels[j]}"] - x) < 6e-4
                    obs(g, d, f"{slug}.{mslug}.{VISION[v][0]}.{i+1}-{j+1}", [
                        (HZ.palette, pal_uri(name)), (HZ.viewingCondition, vis_uri(v)), (HZ.simulationModel, u("model/" + mslug)),
                        (HZ.classPair, pair_uri(scheme, i + 1, j + 1)), (HZ.deltaE2000, dec(f"{x:.3f}"))])
                k = int(np.argmin(val)); i, j = pairs[k]
                assert abs(ref[name, model, v, "min_all_pairs"] - val[k]) < 6e-4
                obs(g, d2, f"{slug}.{mslug}.{VISION[v][0]}", [
                    (HZ.palette, pal_uri(name)), (HZ.viewingCondition, vis_uri(v)), (HZ.simulationModel, u("model/" + mslug)),
                    (HZ.deltaE2000, dec(f"{val[k]:.3f}")), (HZ.leastDistinguishablePair, pair_uri(scheme, i + 1, j + 1))])
    return g


def reading_graph():
    g = new_graph()
    d = dsd(g, "legend-reading", "凡例との照合の計算結果", "Simulated legend matching",
            [HZ.palette, HZ.viewingCondition, HZ.simulationModel, HZ.assumedNoise],
            [HZ.errorRate, HZ.underestimateRate, HZ.missed3mRate])
    g.add((d, RDFS.comment, ja("知覚ノイズは実測値ではなく仮定値です。確率は実際の誤読率ではなく、配色どうしの比較に使ってください。")))
    for r in load("legend_reading.csv"):
        mslug = model_slug(r["cvd_model"], r["vision"])
        obs(g, d, f"{PALETTES[r['palette']][0]}.{mslug}.{VISION[r['vision']][0]}.s{r['sigma'].replace('.', '_')}", [
            (HZ.palette, pal_uri(r["palette"])), (HZ.viewingCondition, vis_uri(r["vision"])),
            (HZ.simulationModel, u("model/" + mslug)), (HZ.assumedNoise, dec(r["sigma"])),
            (HZ.errorRate, dec(r["error_rate"])), (HZ.underestimateRate, dec(r["underestimate_rate"])),
            (HZ.missed3mRate, dec(r["missed_3m_rate"]))])
    return g


def basemap_graph():
    g = new_graph()
    d = dsd(g, "basemap", "下地の濃さによる読み取りのずれ", "Class shifts caused by darker basemaps",
            [HZ.palette, HZ.viewingCondition, HZ.basemapGray, HZ.depthClass],
            [HZ.nearestLegendClass, HZ.classShift, HZ.deltaE2000])
    idx = {s: i for i, s in enumerate(pal.LEVELS, 1)}
    for r in load("basemap.csv"):
        k = idx[r["true_level"]]
        obs(g, d, f"{PALETTES[r['palette']][0]}.{VISION[r['vision']][0]}.g{r['basemap_gray']}.{k}", [
            (HZ.palette, pal_uri(r["palette"])), (HZ.viewingCondition, vis_uri(r["vision"])),
            (HZ.basemapGray, Literal(int(r["basemap_gray"]))), (HZ.depthClass, level_uri("std", k)),
            (HZ.nearestLegendClass, level_uri("std", idx[r["nearest_legend"]])),
            (HZ.classShift, Literal(int(r["shift"]))), (HZ.deltaE2000, dec(r["dE_to_own_legend"]))])
    return g


# ---- 語彙 ----------------------------------------------------------------
CLASSES = {
    "DepthClass": ("浸水深の区分", "Flood depth class", SKOS.Concept),
    "DepthThreshold": ("浸水深の境目", "Depth threshold", None),
    "Palette": ("凡例の配色", "Legend palette", None),
    "LegendColor": ("凡例の1色", "Legend colour", None),
    "OverlayColor": ("地図に重ねる半透明色", "Semi-transparent overlay colour", None),
    "ViewingCondition": ("見え方の条件", "Viewing condition", SKOS.Concept),
    "SimulationModel": ("見え方を計算するモデル", "Simulation model", None),
    "ClassPair": ("浸水深区分の組", "Pair of depth classes", None),
    "TileLayer": ("地図タイル", "Map tile layer", DCAT.Dataset),
    "PaletteStatus": ("配色の位置づけ", "Palette status", None),
}
O, D = OWL.ObjectProperty, OWL.DatatypeProperty
PROPS = {
    "minDepthInclusive": (D, "下限（以上、m）", "Lower bound, inclusive (m)", "DepthClass", XSD.decimal),
    "maxDepthExclusive": (D, "上限（未満、m）", "Upper bound, exclusive (m)", "DepthClass", XSD.decimal),
    "ksjDepthRankCode": (D, "国土数値情報の浸水ランクコード", "Depth rank code in National Land Numerical Information", "DepthClass", XSD.string),
    "nextDeeper": (O, "次に深い区分", "Next deeper class", "DepthClass", HZ.DepthClass),
    "order": (D, "浅い順の番号", "Order from shallowest", None, XSD.integer),
    "depth": (D, "深さ（m）", "Depth (m)", "DepthThreshold", XSD.decimal),
    "shallowerClass": (O, "浅い側の区分", "Shallower class", None, HZ.DepthClass),
    "deeperClass": (O, "深い側の区分", "Deeper class", None, HZ.DepthClass),
    "classScheme": (O, "使っている区分", "Class scheme used", None, SKOS.ConceptScheme),
    "status": (O, "配色の位置づけ", "Status", "Palette", HZ.PaletteStatus),
    "colors": (O, "色のリスト（浅い順）", "Colours, shallowest first", "Palette", RDF.List),
    "meanShiftFromStandard": (D, "標準配色からの平均変更量（CIEDE2000）", "Mean change from the standard (CIEDE2000)", "Palette", XSD.decimal),
    "palette": (O, "配色", "Palette", None, HZ.Palette),
    "depthClass": (O, "浸水深の区分", "Depth class", None, HZ.DepthClass),
    "red": (D, "R (0-255)", "Red (0-255)", None, XSD.integer),
    "green": (D, "G (0-255)", "Green (0-255)", None, XSD.integer),
    "blue": (D, "B (0-255)", "Blue (0-255)", None, XSD.integer),
    "overlay": (O, "地図に重ねるときの半透明色", "Overlay colour", "LegendColor", HZ.OverlayColor),
    "transparency": (D, "透過率 (0-255、大きいほど透ける)", "Transparency (0-255, larger is clearer)", "OverlayColor", XSD.integer),
    "lightness": (D, "明度 L*", "Lightness L*", "LegendColor", XSD.decimal),
    "contrastWithBlack": (D, "黒文字とのコントラスト比", "Contrast ratio with black text", "LegendColor", XSD.decimal),
    "linearRgbMatrix": (D, "線形RGBに掛ける3×3行列（行優先）", "3x3 matrix applied to linear RGB, row-major", "ViewingCondition", XSD.string),
    "tileUrlTemplate": (D, "タイルのURL", "Tile URL template", "TileLayer", XSD.string),
    "minZoom": (D, "最小ズーム", "Minimum zoom", "TileLayer", XSD.integer),
    "maxZoom": (D, "最大ズーム", "Maximum zoom", "TileLayer", XSD.integer),
    "legendPalette": (O, "凡例に使われている配色", "Palette used by the layer", "TileLayer", HZ.Palette),
}
CUBE = {
    "viewingCondition": (QB.DimensionProperty, "見え方", "Viewing condition", HZ.ViewingCondition),
    "simulationModel": (QB.DimensionProperty, "計算モデル", "Simulation model", HZ.SimulationModel),
    "classPair": (QB.DimensionProperty, "比べた2区分", "Pair of classes compared", HZ.ClassPair),
    "assumedNoise": (QB.DimensionProperty, "仮定した知覚ノイズ（OKLab×100）", "Assumed perceptual noise (OKLab x100)", XSD.decimal),
    "basemapGray": (QB.DimensionProperty, "下地の明るさ（255が白）", "Basemap gray level (255 is white)", XSD.integer),
    "deltaE2000": (QB.MeasureProperty, "色差 CIEDE2000", "Colour difference CIEDE2000", XSD.decimal),
    "leastDistinguishablePair": (QB.MeasureProperty, "最も見分けにくい2区分", "Least distinguishable pair", HZ.ClassPair),
    "errorRate": (QB.MeasureProperty, "別の区分に読む確率（仮定下）", "Misreading rate under the assumed noise", XSD.decimal),
    "underestimateRate": (QB.MeasureProperty, "浅い区分に読む確率（仮定下）", "Underestimate rate under the assumed noise", XSD.decimal),
    "missed3mRate": (QB.MeasureProperty, "3m以上を3m未満と読む確率（仮定下）", "Rate of reading 3 m or more as under 3 m", XSD.decimal),
    "nearestLegendClass": (QB.MeasureProperty, "最も近い色の凡例区分", "Class with the nearest legend colour", HZ.DepthClass),
    "classShift": (QB.MeasureProperty, "区分のずれ（正は深い側）", "Shift in classes (positive is deeper)", XSD.integer),
}


def vocab_graph():
    g = new_graph()
    o = URIRef(BASE + "ns")
    g.add((o, RDF.type, OWL.Ontology)); g.add((o, OWL.versionInfo, Literal(VERSION))); g.add((o, DCTERMS.license, CCBY))
    g.add((o, DCTERMS.title, ja("浸水深凡例の語彙"))); g.add((o, DCTERMS.title, en("Flood depth legend vocabulary")))

    def term(n, t, lj, le):
        g.add((HZ[n], RDF.type, t)); g.add((HZ[n], RDFS.isDefinedBy, o))
        g.add((HZ[n], RDFS.label, ja(lj))); g.add((HZ[n], RDFS.label, en(le)))
    for n, (lj, le, sup) in CLASSES.items():
        term(n, OWL.Class, lj, le)
        if sup is not None:
            g.add((HZ[n], RDFS.subClassOf, sup))
    for n, (t, lj, le, dom, rng) in PROPS.items():
        term(n, t, lj, le); g.add((HZ[n], RDFS.range, rng))
        if dom:
            g.add((HZ[n], RDFS.domain, HZ[dom]))
    for n, (t, lj, le, rng) in CUBE.items():
        term(n, t, lj, le); g.add((HZ[n], RDF.type, RDF.Property)); g.add((HZ[n], RDFS.range, rng))
    for n in ("palette", "depthClass"):
        g.add((HZ[n], RDF.type, QB.DimensionProperty))
    g.add((HZ.basemapGray, RDFS.comment, ja("RGBが等しい灰色の値。")))
    for n, lj, le in (("OfficialGuideline", "公的な手引きの配色", "Published in an official guideline"),
                      ("ResearchProposal", "研究による提案", "Research proposal"), ("ComparisonOnly", "比較用", "For comparison only")):
        term(n, HZ.PaletteStatus, lj, le)
    g.add((HZ.KsjDepthRankCode, RDF.type, RDFS.Datatype)); g.add((HZ.KsjDepthRankCode, RDFS.isDefinedBy, o))
    g.add((HZ.KsjDepthRankCode, RDFS.label, ja("国土数値情報の浸水ランクコード")))
    g.add((HZ.KsjDepthRankCode, RDFS.label, en("Depth rank code of National Land Numerical Information")))
    return g


# ---- データセット全体の説明 ----------------------------------------------------
FILES = [("legend", "区分・配色・見え方・地図タイル"), ("color-difference", "区分どうしの色差"),
         ("legend-reading", "凡例との照合"), ("basemap", "下地の濃さ"), ("vocabulary", "語彙")]


def catalog_graph(counts):
    g = new_graph()
    s, me = u("dataset/all"), u("about#creator")
    g.add((s, RDF.type, DCAT.Dataset)); g.add((s, RDF.type, VOID.Dataset))
    g.add((s, DCTERMS.title, ja("浸水深凡例LOD"))); g.add((s, DCTERMS.title, en("Flood Depth Legend LOD")))
    g.add((s, DCTERMS.description, ja("洪水ハザードマップの凡例（浸水深の区分と色）と、色覚特性ごとの見分けやすさの計算結果をつないだデータです。")))
    g.add((s, DCTERMS.creator, me)); g.add((s, DCTERMS.license, CCBY)); g.add((s, OWL.versionInfo, Literal(VERSION)))
    g.add((s, DCTERMS.issued, Literal(ISSUED, datatype=XSD.date))); g.add((s, DCAT.landingPage, URIRef(BASE)))
    for x in ("001348030", "00571545", "00570954", "00562820"):
        g.add((s, DCTERMS.subject, NDLSH[x]))
    for x in (TEBIKI, MANUAL, KSJ_SPEC, PORTAL, URIRef(REPO)):
        g.add((s, DCTERMS.source, x))
    g.add((s, VOID.uriSpace, Literal(BASE))); g.add((s, VOID.triples, Literal(counts["all"])))
    for v in (SKOS, QB, PROV, DCAT, DCTERMS):
        g.add((s, VOID.vocabulary, URIRef(str(v))))
    for ex in ("depth/rank3", "palette/mlit-standard6/3", "vision/deuteranopia", "layer/flood-l2"):
        g.add((s, VOID.exampleResource, u(ex)))
    for n in ("color-difference", "least-distinguishable", "legend-reading", "basemap"):
        g.add((s, DCTERMS.hasPart, u("dataset/" + n)))
    for f in ("all", *[n for n, _ in FILES]):
        for ext, mt in (("ttl", "text/turtle"), ("jsonld", "application/ld+json")):
            x = u(f"dataset/all#{f}.{ext}")
            g.add((s, DCAT.distribution, x)); g.add((x, RDF.type, DCAT.Distribution))
            g.add((x, DCAT.downloadURL, u(f"data/{f}.{ext}")))
            g.add((x, DCAT.mediaType, URIRef("https://www.iana.org/assignments/media-types/" + mt))); g.add((x, DCTERMS.license, CCBY))
    g.add((me, RDF.type, FOAF.Person)); g.add((me, FOAF.name, ja("山口 哲平"))); g.add((me, FOAF.name, en("Teppei Yamaguchi")))
    g.add((me, FOAF.homepage, URIRef("https://yamaguchiteppei.github.io/homepage/")))
    a = u("activity/optimisation")
    g.add((a, RDF.type, PROV.Activity)); g.add((a, RDFS.label, ja("標準配色に近いまま見分けやすい配色の探索")))
    g.add((a, RDFS.label, en("Search for more distinguishable palettes close to the standard")))
    g.add((a, PROV.used, pal_uri("standard"))); g.add((a, PROV.wasAssociatedWith, me)); g.add((a, RDFS.seeAlso, URIRef(REPO)))
    g.add((a, RDFS.comment, ja("研究の設計、コード、文章の作成に生成AI (Claude) を使用。")))
    return g


CONTEXT = {k: str(v) for k, v in NS.items()}


def dump(g, name):
    (DOCS / "data").mkdir(parents=True, exist_ok=True)
    g.serialize(DOCS / "data" / f"{name}.ttl", format="turtle", encoding="utf-8")
    g.serialize(DOCS / "data" / f"{name}.jsonld", format="json-ld", context=CONTEXT, auto_compact=False, indent=1, encoding="utf-8", ensure_ascii=False)


def merge(*gs):
    g = new_graph()
    for x in gs:
        for t in x:
            g.add(t)
    return g


def build():
    parts = {
        "legend": merge(depth_graph(), palette_graph(palette_arrays()), vision_graph(), tile_graph()),
        "color-difference": difference_graph(), "legend-reading": reading_graph(),
        "basemap": basemap_graph(), "vocabulary": vocab_graph()}
    counts = {k: len(v) for k, v in parts.items()}
    cat = catalog_graph({"all": 0})
    counts["all"] = len(merge(*parts.values(), cat))
    cat = catalog_graph(counts)
    parts["legend"] = merge(parts["legend"], cat)
    full = merge(*parts.values())
    assert len(full) == counts["all"]
    return parts, full, counts


if __name__ == "__main__":
    import build_site
    parts, full, counts = build()
    for d in ("data", "depth", "threshold", "palette", "vision", "model", "layer", "pair", "dataset", "activity"):
        shutil.rmtree(DOCS / d, ignore_errors=True)
    for n, g in parts.items():
        dump(g, n)
    dump(full, "all")
    build_site.write(full, counts)
    print(counts)
