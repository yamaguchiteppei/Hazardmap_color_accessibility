# 洪水ハザードマップの配色は、誰にとっても読み分けられるか

国土交通省が定める浸水深の標準配色を、色覚特性・白黒印刷・下地の濃さの3つの面から計算で評価し、標準色に近いまま見分けやすくした配色案を示します。

*English summary is at the bottom.*

![見本](figures/fig0_demo_map.png)

> [!IMPORTANT]
> これは計算機シミュレーションによる研究で、当事者による評価はまだ行っていません。配色案は検討用の候補であり、公的な基準ではありません。避難の判断には、お住まいの自治体の公式ハザードマップを使ってください。

## わかったこと

1. **2型色覚では、「3m」の境目が最も見分けにくい。** 0.5〜3mと3〜5mの色差は5.5で、一般色覚の14.5の約4割でした。国のマニュアルは、3mを2階床下に相当する深さとしています。
2. **白黒にすると、深い階級がほぼ同じ灰色になる。** 5〜10mと10〜20mの色差は2.0でした。
3. **小さな色の調整で、カラー表示は大きく改善できる。** A案は標準からの変更が平均4.0で、4種類の色覚すべてで全階級の色差が10を超えました。
4. **色だけでは解決できない問題も残る。** 白黒では、黒文字の読みやすさを保つ限り、どんな配色でも色差は7.7が上限です。また、下地が濃いと色が実際より深い階級に見える問題は、配色案でも解消しませんでした。

### 最も紛らわしい2階級の色差 (ΔE00、大きいほど見分けやすい)

| 見え方 | 国の標準 | A案 | B案 |
|---|---:|---:|---:|
| 一般色覚 | 8.0 | 12.4 | 9.9 |
| 1型色覚 | 6.6 | 12.7 | 9.0 |
| 2型色覚 | 5.5 | 10.7 | 7.3 |
| 3型色覚 | 3.4 | 10.7 | 8.0 |
| 白黒印刷 | 2.0 | 2.4 | 7.3 |

目安の10は、液状化ハザードマップを調べた Endo & Nakano (2019) の基準に合わせました。10未満なら必ず見分けられない、という意味ではありません。標準配色は一般色覚でも10を下回っています。

![最小色差](figures/fig2_min_difference.png)

## 配色案

- **A案**: 画面やカラー印刷が中心の場合。白黒印刷はほとんど改善しません。
- **B案**: 白黒コピーされる可能性がある場合。カラーでの改善はA案より小さくなります。

| 浸水深 | 国の標準 | A案 | B案 |
|---|---|---|---|
| 0.5m未満 | 247,245,169 | 251,248,164 | 255,255,178 |
| 0.5〜3m | 255,216,192 | 255,219,197 | 247,209,185 |
| 3〜5m | 255,183,183 | 242,177,192 | 240,168,169 |
| 5〜10m | 255,145,145 | 255,141,141 | 238,129,129 |
| 10〜20m | 242,133,201 | 196,151,196 | 212,98,166 |
| 20m以上 | 220,122,220 | 208,107,219 | 177,80,179 |

半透明で重ねる場合の値と16進表記は [results/palettes.csv](results/palettes.csv) にあります。

![見え方](figures/fig1_appearance.png)

## 実験

### 1. 階級間の色差

標準6色を、色覚シミュレーション (Machado ら 2009、最も強い特性の条件) と輝度による白黒化に通し、全ペアの色差 CIEDE2000 を求めました。詳細版8段階は差がさらに小さく、最小値は一般色覚で2.0、白黒で0.7でした。

### 2. 凡例との照合

地図の色を凡例と見比べ、最も近い階級を選ぶ読み手を模擬しました。次の表は、3m以上の場所を3m未満と読む確率です (知覚ノイズ σ=3 の場合)。

| 見え方 | 国の標準 | A案 | B案 |
|---|---:|---:|---:|
| 一般色覚 | 4.9% | 2.6% | 3.1% |
| 2型色覚 | 7.1% | 3.5% | 4.2% |
| 白黒印刷 | 6.1% | 3.1% | 3.6% |

**σは仮定値なので、確率そのものは実際の誤読率ではありません。** 配色どうしの比較として見てください。計算した範囲では、差の付き方はσで変わるものの、どちらの案も標準より悪くなる条件はありませんでした。

![誤読](figures/fig3_missed_3m.png)

### 3. 下地の濃さ

手引きの半透明表現を、白から灰色までの下地に重ね、白地の凡例で最も近い色を調べました。標準配色では、下地の明るさが一般色覚で220、2型色覚で230、白黒で245まで下がると、別の階級の色に近づき始めます (255が白)。

ずれはすべて深い側でした。危険を小さく見せる方向ではありませんが、段階の区別は失われます。A案はずれ始めが一般色覚で190まで遅くなった一方、B案は220で標準と同じでした。

![下地](figures/fig4_basemap.png)

### 4. 配色の探索

次の条件を守りながら、標準からの平均変更量の上限を2〜10に変え、最も紛らわしいペアの色差を最大化しました。

- 色相のずれは標準から25度以内
- 黒文字とのコントラスト比は4.5以上
- 深いほど暗い
- 灰色と紛れない彩度を持つ

A案は「4種類の色覚で色差10以上」、B案は「白黒を含めて理論上限の9割以上」に届く、最小の変更量の解です。

探索に使っていない別の色覚モデル (Viénot ら 1999) でも、2型色覚の最小色差は標準の5.6に対し、A案11.2、B案7.4でした。

![トレードオフ](figures/fig5_tradeoff.png)

## 地図を作る人への示唆

- 凡例は、白地ではなく地図と同じ下地に重ねた色で示す。
- 浸水域の下地は、できるだけ白に近づける。
- 白黒で使われる可能性があるなら、色に加えて、斜線などの模様、境界線、深さの数字を入れる。
- 特に3mの境目には線を引く。

最初の2つは実験3、3つ目は白黒の上限値、4つ目は実験1の結果に基づく提案です。模様や線の効果そのものは、この研究では測っていません。

## Linked Open Data

凡例（浸水深の区分と色）と、このページの全計算結果を、Linked Open Dataとしても公開しています。

**[浸水深凡例LOD を開く](https://yamaguchiteppei.github.io/Hazardmap_color_accessibility/)**：配色の比較、SPARQLの検索、ダウンロード

ハザードマップの凡例は、これまで主にPDFの表や画像で示されてきました。色と深さの対応に固有のURLを付け、次のデータと結んでいます。

| つなぎ先 | 使いみち |
|---|---|
| 国土数値情報の浸水ランクコード (1〜6) | コードから、深さの範囲と色を引く |
| 重ねるハザードマップの地図タイル | タイルの色が表す深さを知る、別の配色に塗り替える |
| 国立国会図書館件名標目 (NDLSH) | ハザードマップ、水害、色覚異常、配色の資料へたどる |
| HPO、MONDO、Disease Ontology、Wikidata | 色覚特性の用語へたどる |

| URIの形 | 例 |
|---|---|
| 浸水深の区分 | `depth/rank3`（3〜5m）、`depth/detail4`（詳細8段階の1〜3m） |
| 深さの境目 | `threshold/3m` |
| 配色と色 | `palette/mlit-standard6`、`palette/mlit-standard6/3` |
| 見え方 | `vision/deuteranopia` |
| 計算結果 | `dataset/color-difference#...`（RDF Data Cube） |

先頭に `https://yamaguchiteppei.github.io/Hazardmap_color_accessibility/` を付けると開けます。末尾に `.ttl` か `.jsonld` を付けると、データだけを取得できます。GitHub Pagesでは1つのURLで形式を切り替えられないため、この方法にしています。

```bash
pip install -e ".[lod,test]"
python scripts/build_lod.py   # docs/ を作り直す
pytest                        # 元のCSVとの全件一致、SHACL、リンク切れを確認
```

公開するときは、Settings → Pages で Branch を `main`、フォルダーを `/docs` にします。

国の手引きや仕様書が改定されたときは、`src/hazardcolor/palettes.py` の値を直して実験と変換をやり直し、版番号を上げて公開します。

## 限界

- 当事者を含む人での評価を行っていません。次の段階として最も重要です。
- 色覚の個人差は大きく、シミュレーションは近似です。特に3型はモデル自体の精度に限界があります。
- 画面や印刷機による色の違い、照明、加齢による見え方の変化は含みません。
- 下地は一様な灰色だけで、実際の地図の道路や文字は再現していません。
- A案の10〜20mは灰色がかった紫で、危険な印象が弱まる可能性があります。印象の評価はしていません。
- 探索は乱数を使う近似解法で、より良い配色が存在する可能性があります。
- 先行研究の調査は網羅的ではありません。

## 再現方法

Python 3.10以上が必要です。実験は2コアで約5分かかります。

```bash
pip install -e ".[test]"
pytest
python scripts/run_experiments.py   # results/ を作り直す
python scripts/make_figures.py      # figures/ を作り直す (日本語フォントが必要)
```

| 場所 | 内容 |
|---|---|
| `src/hazardcolor/` | 色変換、評価指標、配色探索 |
| `scripts/` | 実験と作図 |
| `results/` | 全結果のCSV |
| `tests/` | CIEDE2000の公表検証値との照合、LODの検証 |
| `docs/` | 公開ページとLinked Open Data |

## 出典

- 国土交通省『[水害ハザードマップ作成の手引き](https://www.mlit.go.jp/river/basic_info/jigyo_keikaku/saigai/tisiki/hazardmap/pdf/suigai_hazardmap_tebiki.pdf)』令和8年5月 (配色は3.4.1と表3-2)
- 国土交通省『[洪水浸水想定区域図作成マニュアル (第4版)](https://nlftp.mlit.go.jp/ksj/gml/datalist/A31_manual.pdf)』2017
- Endo, R. & Nakano, T. (2019). [Improvement suggestions for problems of hazard map from the viewpoint of color scheme](https://ica-proc.copernicus.org/articles/2/25/2019/ica-proc-2-25-2019.pdf). *Proc. ICA*, 2, 25.
- Machado, G. M., Oliveira, M. M. & Fernandes, L. A. F. (2009). [A physiologically-based model for simulation of color vision deficiency](https://www.inf.ufrgs.br/~oliveira/pubs_files/CVD_Simulation/CVD_Simulation.html). *IEEE TVCG*, 15(6), 1291–1298.
- Viénot, F., Brettel, H. & Mollon, J. D. (1999). Digital video colourmaps for checking the legibility of displays by dichromats. *Color Research & Application*, 24(4), 243–252.
- Sharma, G., Wu, W. & Dalal, E. N. (2005). The CIEDE2000 color-difference formula. *Color Research & Application*, 30(1), 21–30.

研究の設計、コード、文章の作成にはAI (Claude) を使用しました。

## English summary

We evaluated Japan's national colour standard for flood-depth maps under simulated colour vision deficiency, grayscale printing and darker basemaps. Under simulated deuteranopia the least distinguishable pair is the one that straddles the 3 m threshold (ΔE00 5.5, against 14.5 for normal vision). In grayscale, the 5–10 m and 10–20 m classes nearly merge (2.0). Palette A changes the standard by a mean ΔE00 of 4.0 and keeps every pair above 10 for all four simulated vision types. Palette B is a compromise that also covers grayscale. Colour alone cannot fix everything: with legible black labels, six grayscale classes cannot exceed ΔE00 7.7, and neither palette removes the class shifts caused by darker basemaps. This is a simulation study, and no human evaluation has been done yet.

The legend and all results are also published as [Linked Open Data](https://yamaguchiteppei.github.io/Hazardmap_color_accessibility/) (Turtle and JSON-LD, CC BY 4.0), linked to the depth rank codes of National Land Numerical Information, official hazard map tiles, NDL Subject Headings, HPO, MONDO, Disease Ontology and Wikidata.

## ライセンス

コードと配色案は [MIT License](LICENSE)、`docs/` のLinked Open Dataは [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ja) です。`docs/vendor/` のOxigraphはMITまたはApache-2.0です。
