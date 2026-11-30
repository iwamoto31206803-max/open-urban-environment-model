# M4 Stage 3 — 国立市候補Cの複数タイル入力準備

**Terrainモザイク技術QA PASS。Buildingは主GMLのConsumer PASS、隣接GMLの変換HOLD。** 既存の保存入力を用いた。レビュー基点 `02d4a82070f8b2a05130c754d7daf3ea4744ee72`、Windows OUEM venv、Python 3.11.9。[作業範囲](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/234)

## 対象と建物の範囲

EPSG:6677の対象AOIは `[-35244,-33736,-34732,-33224]`（512×512 m）。両保存memberを厳格Raw選択ルールで調べ、**594棟**（LoD1 297、LoD2 297）、境界越え68棟を確認した。主member `53394335` は592棟（296/296）、隣接 `53394345` は2棟（1/1）。メッシュ矩形と建物の実形状が及ぶ範囲を区別する。保存2km索引と保存2件の実形状を照合した範囲の結果で、未保存member・市外を含む完全性は未確認。

全対象形状を収める最小整数メートルの処理域は **`[-35258,-33769,-34715,-33194]`（幅543×高さ575 m）**。隣接の対象LoD2 `bldg_551ed854-653f-4503-a84e-7effb1e3dcb3` の全頂点が北へ達するため、主memberだけから得た北端 `-33195` を1 m広げた。暫定クロップは別出力として保全し、確定範囲に対して同じ9タイルからモザイクを作成した。全594棟の水平包絡が確定処理域と実エンジン域の内側に入ることを確認した。地盤被覆の確認であり、今後の建物所有セルや形状補修の合格を意味しない。

| 保存member | 対象 | 周辺候補 | うち水平全形状支持 | 処理状態 |
| --- | ---: | ---: | ---: | --- |
| `53394335` | 592 | 42 | 23 | Consumer PASS。主member処理域の634棟（LoD1 335／LoD2 299）。北端1 m追加による選択IDの増加0 |
| `53394345` | 2 | 37 | 24 | Raw検証済み。Converter以降HOLD |

主memberは保存GML・取得receipt、既存の公式辞書25件、固定nusamaiを利用。旧Bridge証拠は選択範囲と出力先に結び付くため、今回の範囲で2パスを一度作成した。LoD1全2,728件完全一致、LoD2全299件は面順差のみ。Native／Standard／Consumerを通し、ID・LoD・XYZ/H・属性・AOIの不一致0、約41.8秒。主memberの記録は元の処理範囲を保持する。隣接memberは同じ配布の辞書29件を参照し、`RiverFloodingRiskAttribute_adminType.xml`、`RiverFloodingRiskAttribute_description.xml`、`RiverFloodingRiskAttribute_rank.xml`、`RiverFloodingRiskAttribute_scale.xml` を保存入力から特定できなかった。取得やラベル代用は行わなかった。両memberの全Raw建物IDに重複は見つからなかった。二つを結合したConsumerやボクセル化は未実施。

## Terrain・CHMの被覆と来歴

[既存Native検査](../../../src/ouem/native/terrain/__init__.py)を使い、明示指定した `09LD1101–1103`、`09LD1111–1113`、`09LD1121–1123` の9タイルを取得receiptとSHAで照合。各TIFFの実フットプリントが確定処理域に正面積で交差した。元格子の位相と0.5 m間隔を保ち、aligned windowをコピーした。Float32、EPSG:6677、北上。Affine `[0.5,0,-35258,0,-0.5,-33194]`、幅1,086×高さ1,150。全 **1,248,900** セル有効、未被覆・重複・欠測0。NoData宣言は `-9999`、有効値をビット単位で再読込照合。標高範囲72.668～82.089 m。`terrain_source_tile.tif` のコードとmanifestの元・先windowで各セルを元タイルへ逆引きできる。値の補間、再投影、優先順位による重複処理は無し。

継ぎ目は東西2,300・南北2,172の隣接セル対。最大標高差はそれぞれ1.071 m・3.668 m。最大は `09LD1102`／`09LD1112` 間、x≈−34923.25 m、y=−33300 m境界を挟む80.205 m／76.537 m。元標高値をそのまま保持しており、物理的な断差か測定差かは未確認。後の地盤・観測点解釈に引き継ぐ。

| サンプル | DEM・CHM有効 | CHM正値 | CHM有効ゼロ |
| --- | ---: | ---: | ---: |
| 対象AOIの公称1 m中心 | 262,144 | 46,600 | 215,544 |
| 確定処理域の公称1 m中心 | 312,225 | 58,940 | 253,285 |
| 保存条件から既存APIで求めたVoxCity実中心（575×543） | 312,225 | 58,944 | 253,281 |

実中心DEM範囲72.671～82.088 m。CHMの最大HAGは24 m。北上格子中心と実エンジン中心の差を保持する。東京都DEMのT.P.は提供元宣言、Meta CHMv2は提供元資料に記載の推定HAG[m]。同じ推定地盤を仮定するオフセットなし・CR=0.60は次の用途限定候補。推定地盤の一致、時点、鉛直基準の実現・精度は未確認。[既存CHM根拠とデータ事前調査](../../planning/OUEM_Kunitachi_Data_Source_Preflight_v0.1.md)

## 使用方法と保存証拠

既存venvから `python -B -m ouem.tama_dem_mosaic --help`。`--root` に取得記録の相対パス基点、`--receipt` と `--receipt-sha` に取得記録、9個の `--tile`、確定 `--bounds`、新規 `--output` を指定。実データのreadbackはPASS、関連pytest 91件PASS（Rasterio既存警告8件）。全回帰はWindows・Ubuntuの既存CI。入力データと実行出力はGit管理外のローカルに保持。

| 保管名 | SHA-256 |
| --- | --- |
| `m4-candidate-c-terrain-full-234/manifest.json` | `8dde25e425cb2d1883778745d89baf449fbb5d5d754bcd6211362796d5ad6383` |
| `m4-candidate-c-terrain-full-234/terrain_candidate.tif` | `a6b717ef59d0449566796bce99fcb55c47050d3991abbbb83cd8ca874e9609f3` |
| `m4-candidate-c-terrain-full-234/terrain_source_tile.tif` | `ed917a51c15da586c0d0fa9a706ce2c299a13b6d8e5730ccabf8ce866873d3be` |
| `m4-candidate-c-building-234/standard/standard.gpkg` | `2ff3d8d7c3ca883debbd570f5d0bd905a98f00fbed218b01d070d301653bb7f0` |
| `m4-candidate-c-building-234/consumer/receipt.json` | `99139fb9d38974d11369e69dd1d325281b4e1316f98a95a1abe0be78b313a82c` |
| `m4-candidate-c-full-readiness-234.json` | `00ebb49076a7742d77da12883c5abf867a5cbd9260a9f36efadcb6e3ea1a3e20` |

全保管名は `data/work/` 基点。モザイクmanifestに取得receipt `047d6844f76d2b086f04379c81d5823e606ffefaf93b9d8e25b22a455819f381`、各入力SHA、タイルコード、格子と鉛直宣言を記録。CHM crop `2355b33f4d14a728620ac7b9543c44cf85f0c7039c4efb6c426a61207d66982a`、取得記録 `ddea23791505db046e42ef016d2759de308563e7ab7a15027b24f36f1dc9b4de`。`terrain_integration_ready=false`、`formal_acceptance=NOT_VERIFIED`、`scientific_validation=NOT_VERIFIED`。

## 次の実行判断

1. **Building** — 辞書4件の同一配布内での取得を別途判断し、隣接memberに既存Converter／Native／Standard／Consumerを適用する。最小の結合単位は、共通release・CRS/H・処理域と、個別receiptで結ばれたmemberごとの検証済み成果。全体でsource_id／OUEM IDの重複と所属memberを検証する。xrefは既存の文書内対応を維持し、跨member参照は根拠が得られるまで拒否。同一建物を再混入させず、境界条件を記録して一つの実格子で所有・地盤を決める。主memberは処理域の差を明示し、選択集合の一致を根拠に既存証拠を再利用する案をレビューする。
2. **Terrain・Envelope** — [既存validator](../../../src/ouem/height_envelope.py)はStandard v0.1 manifest、実TIFFのSHAとタグ、正確な同一SHAの個別Acceptance、CHMのsource snapshotと用途限定の互換性レビューを要求する。今回のモザイクは実験候補でありEnvelopeはHOLD。9原本→モザイク→Standard出力をSHAで結ぶ由来記録を審査したうえで、合意したDerived来歴を保持するNative／Standard経路で一件の個別レビューを行う案を推奨する。既存Native登録を使う場合もモザイクの生成来歴を明示し、既存原本や単一タイル受入の文言を転用しない。候補のまま扱う場合は別の実験プロファイルとしてレビューし、正式ゲートを維持する。
3. **統合と広域化** — 上記が揃えば候補Aの固定ランナーから入力SHA・対象/計算域だけを設定化し、既存の実中心、建物別実効地盤、D0、所有・高さ離散化、TREE優先QAを使用する。環境評価では保存実中心・観測点H・太陽方向支持を再利用し、足跡未支持の周辺、外部遮蔽物と全方位視界の限界を保つ。2kmでは既存56候補DEMのうち既知矩形交差35、CHM crop、GML 2件を起点とする。未保存の候補memberは `53394324/25/26/34/36/44/46`、カタログ計約293 MB。行政境界を越える矩形のため市外必要範囲と配布を先に同定し、取得対象を分割する。0.5 mで1,600万セル、1 mのXY400万セルにZ容量が掛かり、モデル・対照・作業配列とB2のレイ計算が主な資源要因となる。今回、取得、2km処理、Envelope、ボクセル、B1/B2を実行していない。
