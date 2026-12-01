# M4 Stage 3 — 国立市候補Cの複数タイル入力準備と統合

以下の準備記録は #234 時点。**Terrainモザイク技術QA PASS。Buildingは主GMLのConsumer PASS、隣接GMLの変換HOLD。** 既存の保存入力を用いた。レビュー基点 `02d4a82070f8b2a05130c754d7daf3ea4744ee72`、Windows OUEM venv、Python 3.11.9。[作業範囲](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/234)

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

## #236 の実行と技術検証

[Issue #236](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/236) の承認範囲で、PR #235マージ後の `b7f215cee847e44a4fd79bdfc4c52e5ff95ea669` を基点に実行。Windows、OUEM venv Python 3.11.9、VoxCity 1.7.0 `fa212656305328a9a657973bae26f352bfe813bc` CPU。

- Buildingは前記4件の公式辞書に限って既存配布から追加取得し、既存25件を照合して流用した。隣接memberのRaw 3,141件を既存処理に通し、LoD1は全3,141件一致、LoD2は8件とも面順差のみ。Consumerの選択39件がPASS。主memberの634件を再生成せず、両memberの選択集合を最終処理域の全Raw面で再確認した。選択673件、対象594件、背景候補79件。背景のうち完全支持を持つ47件を投入し、32件は支持不足のため除外した。[memberの結合](../../../src/ouem/mixed_lod_members.py)
- Terrainは保存の0.5 mモザイクを既存の9原本・取得receipt・元タイル逆引きとSHAで照合し、同じTIFFバイト列を由来付きプロファイルとして個別受入した。最大3.668 mの継ぎ目は該当する2原本でも確認し、補正は行わなかった。T.P.は提供元宣言。元の測量精度、継ぎ目の成因、CHM推定地盤との一致は未検証。[個別受入の範囲とSHA](../../acceptance/OUEM_A2_Derived_Terrain_Kunitachi_Candidate_C_20261201.md)
- Height Envelopeは `kunitachi_m4_candidate_c` の北上1 m格子、最近傍、CR=0.60、補正オフセットなしで既存処理を使用。312,225セル有効、うち有効ゼロ253,285。上端72.668–98.779 m、下端72.668–84.416 m。保存のMeta推定HAGを提供元宣言のT.P.標高へ足す用途限定の技術シナリオ。[入力根拠](../../../config/canopy_evidence/kunitachi_m4_candidate_c.json)
- 初回統合は1棟の投影逆変換後の微小重複で停止した。入力面同士の重なりは約 `9.68×10⁻¹² m²`。既存許容値 `10⁻⁷ m` と周長由来の面積予算で比較用の面積和集合のみを認めた。VoxCityに渡す有効な地理座標形状を変更せず、比較時の境界Hausdorff差は約 `1.52×10⁻⁹ m`。実質的な重複・無効な成分は引き続き拒否する。

新しい保存先は `data/work/m4-candidate-c-236/`。辞書取得receipt `e048ecd4a7d01d81585e8589b4fb81cbda63aa280480d52758cb9a705ad00242`、隣接Consumer receipt `d535ae6805215263d501462859f15487ffe5bd777ee1ada54b21d240b1b216bf`、Envelope manifest `405dfc1e8755f3ca15da5025687c4e01593cf77127e7ac3e6f671fbe737a23e3`。

### 統合モデルとGIS

**限定技術実証 PASS。** `integrated-reviewed/` にCurrent、No-Canopy、TREEマスク、実セル中心、地盤など29配列を保存。VoxCity CPUの公称1 m実格子は `575×543×53`（おおむね北・東・上）。D0は `72.6709976196 m`。北上Envelope格子と実中心の差を保持し、保存ROIマスクは262,144セル。全対象594棟と背景47棟に所有IDが割り当てられた。建物列113,871、建物ボクセル1,792,252。独立した占有・セル寄与QAはPASS。元屋根区間の上端とボクセル上面との差は+0.033～+1.951 m。実行時間はGIS生成込み85.4秒。

TREEは全処理域55,443列・372,425ボクセル、ROI内43,692列・296,125ボクセル。建物優先で7,307のTREE候補ボクセルを除外し、実効地盤以下の15列を除外した。CurrentとNo-Canopyの全配列差は、AIRからTREEになったセルと完全一致。建物、所有ID、地盤、地表面を保持した。共通Zへの追加入力AIRは0層。

実中心DEMは全312,225セル有効。既存の所有棟別平均地盤による実効地盤−元DEMは −6.195～+1.879 m。3.668 m差の位置に最も近い継ぎ目両側の実中心は、x約−34923.518 m、元DEM 80.771 m／81.518 mで、いずれも非建物のため実効地盤は同値。0.5 m原本の極値箇所と1 m実中心は異なり、別位置の地形や将来の観測点の影響は未確認。

`scene_points.gpkg` はEPSG:6677のPointZで、地表312,225点、建物1,792,252点、TREE372,425点。XYは実エンジン中心、Zは `D0 + k + 0.5 m`。元配列と座標・属性を再読込照合した。QGISでは各レイヤーを読み込み、3D表示の高度をジオメトリの絶対Zに設定する。`candidate-c-3d-exterior.png` は保存配列のクラス別・列別最上端を描画した診断図。元runのプレビューとmanifestも保全した。

| 保管名 | SHA-256 |
| --- | --- |
| `integrated-reviewed/manifest.json` | `d5e8420028e4358a29200ae7705b86cf20b74cc939a07064e4af2e572c704516` |
| `integrated-reviewed/model.npz` | `26350e99c0b454d6b6a0b207f436f29ff17eba090dfb925e2d85d88611430d4f` |
| `integrated-reviewed/scene_points.gpkg` | `216578bafbfb23a09f66f4b7e40818cc3e26040a4424eeacba0522021e688cb7` |
| `candidate-c-3d-exterior.png` | `812462823103665f0a54d9d09caa57a7227f81d136bc61dd23f3e5511a06f68c` |

同じ入力の再利用は [設定](../../../config/m4_candidate_c_scene.json) と `python -B -m ouem.mixed_lod_canopy_scene --root <保存成果の基点> --configuration <設定JSON> --output <未使用パス>`。入力・出力はGit管理外。成功した実統合は1回。実行中のピークメモリは未計測。B1/B2、2 km、外部遮蔽物の影響、現地の鉛直・樹冠精度は未検証。`terrain_integration_ready=false`、統合モデルの `scientific_validation=NOT_VERIFIED`、`formal_acceptance=NOT_VERIFIED` を維持する。次の環境評価では、保存した実中心と地盤・ROIを使用し、除外した周辺建物と処理境界の影響を用途別に評価する。広域化は既存索引で不足memberと複数DEMの被覆を絞り込み、対象と周辺候補の支持不足時の扱いを決めてから、2 kmのメモリとGIS容量を見積もる。

Windowsの関連pytestは100件PASS（Rasterioの非推奨警告90件）。最終プレビュー調整後にPointZと描画のテストを単独再実行し、1件PASS。全回帰は既存のWindows／Ubuntu CIを使用する。

## #238 保存モデルの環境評価とStage 3終了案

**Stage 3 限定技術終了承認（2026-12-01 JST）。** オーナーは候補Cの複数member・複数タイル入力統合、保存モデルのB1/B2・GISまでを承認した。PR #239マージ `19e9fa2f54be1e8444020faa5e80168ee27f7c8f`、Windows／Ubuntu CI PASS。以下の数値と未検証事項は当時の記録。2 kmの方針は行政界を越える処理を優先する[Stage 4準備調査](../../planning/OUEM_Kunitachi_Data_Source_Preflight_v0.1.md#10-stage-4-自治体横断の取得準備)へ引き継ぐ。[オーナー承認](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/240) [環境評価のCI](https://github.com/iwamoto31206803-max/open-urban-environment-model/actions/runs/46557206706)

[承認範囲](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/238)に従い、`20477e94b560bb62c8e2ae933d954ae339fd345a` を基点にWindowsのOUEM venv、Python 3.11.9、固定VoxCity 1.7.0 CPUで1回実行。上記モデル・manifest・PointZと、segments `273aca7d27f2d9862f527d711aa00359a0d0fc94d8edcf8d0940822bdd25fe7c` を照合し、実中心、D0、格子の回転・登録、建物除外、Current／No-Canopyの全ボクセル差を再利用した。

**実効地盤診断 PASS。** 実効地盤−元DEMは −6.195～+1.879 m。絶対差が1／2／5 mを超えたのは1,176／513／466セル。1 m超はowner 298・555・616の3棟、5 m超は298・616の2棟。5 m超の範囲は約X −34978.5～−34950.5 m、Y −33306.5～−33286.5 m。全ownerの保存値は所有セルの元DEM平均と一致し、非建物198,354セルの地盤変更は0。

| 極値 | 実中心XY（EPSG:6677） | owner・原本 | 元DEM → 実効地盤 |
| --- | --- | --- | --- |
| −6.195 m | (−34977.515, −33299.504) | 298、`09LD1102` | 82.061 → 75.866 m。1,774所有セルの元DEMは74.750～82.061 m |
| +1.879 m | (−34946.516, −33305.504) | 555、`09LD1112` | 79.521 → 81.400 m。63所有セルの元DEMは79.521～81.879 m |

最小点はタイル境界の北約0.5 mで、近傍3×3実中心は80.036～82.061 m、ownerの面積は約1,685 m²。最大点の近傍は79.032～81.390 m、ownerの面積は約61 m²。位置と所有規則で保存値を説明でき、今回の計算を妨げる実装不一致は見つからなかった。元DEMの3.668 m継ぎ目の成因は未確認。所有棟内の占有・遮蔽や樹冠優先に影響し得るため、元DEMと実効地盤を区別する。観測は非建物列でのみ行い、保存モデルにおける地表面インデックス+2の観測点は、元・実効地盤とも2.001～3.000 m上。APIへの要求1.5 mはこの実座標の高さや歩行可能性を保証しない。

**B1/B2ともに実行完了。** 処理域全体で計算してから、EPSG:6677 `[-35164,-33656,-34812,-33304]` の352×352 mを集計。B1は真方位135°、高度35°、DNI 800 W/m²、`k=.6`、LAD=1、屋根除外。同一観測点でCurrent／No-Canopyを各1回計算し、低減はNo-Canopy−Current。水平面直達成分の上限458.861 W/m²、負の低減0。ROIの123,904セルのうち53,258は建物列除外、有効70,646点すべてが太陽方向の必要距離75.698 mを満たす（最短138.448 m、支持不足0）。これは有限ボクセル域の判定であり、領域外・未収録の遮蔽物は未評価。

| 範囲 | 有効（AIR／TREE起点） | B1平均 Current／No-Canopy／低減（W/m²） | B1低減が正 | B2平均／中央値／最大 | B2正値 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 全域312,225セル | 198,354（193,534／4,820） | 151.973／259.634／107.661 | 51,990（26.21%） | .055307／.009718／.276086 | 159,170（80.25%） |
| 内側ROIの有効点（B1方向支持も全点） | 70,646（68,786／1,860） | 160.232／213.602／53.369 | 9,740（13.79%） | .042290／.006372／.265188 | 59,082（83.63%） |

B1低減の中央値は両範囲0、最大458.861 W/m²。ROIでのAIR／TREE起点別の低減平均は49.470／197.573 W/m²。B2は `mode=None`、weighted first-TREE、`hit_values=(-2,)`、`inclusion_mode=True`、`fast_path=False`、`k=.5`・LAD=1、120×20方向（仰角−30～+30°）、2スレッドでCurrentのみ計算。ROIでのAIR／TREE起点別平均は.036517／.255775。TREE起点はこの計算規則のため全点.255775であり、光学特性や写真式緑視率の実測値ではない。No-Canopyの有効点は対象クラスが存在しないことから理論値0、無効点はNaN。B2の全方位支持は未確認。領域外、未取得member、配置から除外した32の周辺棟の影響を含まない。

**保存と再利用。** `data/work/m4-candidate-c-environment-238/`。GeoTIFFは保存実格子と同じ回転付きEPSG:4326で、画素中心をEPSG:6677の保存実中心にも照合。主B2図は0～1、補助コントラストは表示専用0～.3。`scene_exterior.png` は列最上端と水平に露出した建物ボクセル中心の間引き表示。元PointZとモデルは保全した。全体57.85秒、B1ペア9.49秒、B2公開API 37.02秒（サンプルpeak 464.5 MiB、JIT／キャッシュ読み込みを含む）、出力7.09秒、プロセス全体peak 872.4 MiB。QGISアプリ上での表示は未確認。

| 出力 | SHA-256 |
| --- | --- |
| `manifest.json` | `98a26754dfdbec8e6cf1809b089cbc411992e16c837500a988323f197bfe77b0` |
| `environment.npz` | `5cd24acd7ff355515fe9b0b01659a934808b4eff93e735643c01ccbb2c6a5035` |
| `ground_diagnostic.json` | `b368386c17031bad5689f0f7f2b07d9b7e530764e0562e621979550373197470` |
| `environment.png` | `342eef19e2f32e697559536552aea24f9f45e4f4dd873e66583b4448a90e7567` |
| `b2_contrast.png` | `fc2c66f1e215e461b765cd27bcd9975dbcacd47e700b2bbc7c2d53a116cd4eea` |
| `scene_exterior.png` | `d78e7397e74abdce1e6ebe740be0f4181c3e175acff4223a831d6911405d5e7d` |

`python -B -m ouem.kunitachi_candidate_a_environment --candidate C --source <integrated-reviewed> --output <新規ディレクトリ>`。実データ成果はGit管理外。実runはレビュー済みmain上に本PRの実装を置いて実行し、manifestの `git_head` と実際に import した実装の `code_sha256` を分けて保存。関連pytest 58件PASS・9 warnings、保存入力の合成照合テスト追加後に該当ファイル8件PASS・3 warnings。Stage 3は候補Cの複数入力統合、保存モデルによるB1/B2への接続、GISまでの限定技術終了を提案する。統合 `terrain_integration_ready=false`、`scientific_validation=NOT_VERIFIED`、`formal_acceptance=NOT_VERIFIED`。M1全体・Canopy Standard・M3の課題は継続する。

### 次の実証案：2 km処理域と国立市内評価

1. **座標と範囲。** [既存2 km矩形](../../planning/OUEM_Kunitachi_Data_Source_Preflight_v0.1.md) `[-36000,-34700,-34000,-32700]` を最初の処理域候補とする。保存行政界との交差は2.652 km²（66.31%）で、市外は1.348 km²（33.69%）。初回の評価範囲は処理矩形端と市境の双方から100 m内側の市内域（保存ベクタで概算2.025 km²）を提案。対象棟は全形状を取得し、処理域に収まらなければ入出力範囲を記録して再判断。市外と未支持の周辺は不在として扱わず、被覆不足・対象外を分ける。B1距離は実格子と実際のNzで再確認し、100 mを全方位の保証に使わない。長い視線が必要なB2は有限域の結果として報告する。隣接市を揃えた矩形全体評価を次の選択肢とする。
2. **Building取得候補。** 保存APIは国立市 `13215`／2025／spec 5.0のみ。`53394335/45` のGMLと辞書を再利用できる。未取得は `53394324/25/26/34/36/44/46` の7件、カタログ **293,428,371 bytes**。優先確認は既存矩形とのメッシュ交差面積が大きい `36/25/26/46`、次に `34/24/44`。メッシュと実建物の交差は区別し、選択と対象の完全性を取得後に確定する。隣接市（国分寺市等）の自治体境界との交差、各公式releaseとBuilding member集合・バイト数は保存資料から未確定。2 km矩形の市外まで評価する場合、隣接市のカタログ調査を先に行い、配布ごとのID、境界重複、CRS・Hと鉛直宣言を確認する。現行の同release照合を弱める変更はこのPRに含めない。
3. **Terrain／CHM被覆。** 保存TIFF境界を再確認し、2 km矩形は35枚、全周+100 mの予備範囲 `[-36100,-34800,-33900,-32600]` は56枚（うち21枚追加）で矩形の幾何被覆に隙間0。35枚の全有効性は事前調査済み、+100 mの有効マスク・継ぎ目は未検証。必要になれば新規取得なしで保存原本から監査できる。保存CHM cropは2 km矩形の変換boundsを覆い、+100 mはcrop外だが同じ保存元COG `1330021122` のbounds内。拡張時はそのCOGから別cropを作り、マスク・最近傍実中心・Derived Terrainの来歴と各成果の受入を確認する。
4. **資源と実行順。** 1 mの4,000,000列×仮の53～80層でint8は1配列212～320 MB、+100 mは257～387 MB。Current・対照・TREE各1配列だけで約0.64～0.96 GB（+100 mは約0.77～1.16 GB）、処理中コピー・JSON・GIS・JITを別に見込む。候補Cの実績をXY比12.8倍で単純換算するとsegments約0.32 GB、全占有PointZ約4.5 GB、環境出力約112 MB。B2は候補Cと同率の非建物なら約254万点・最大約61億方向（全列有効の上限96億方向）。37秒を列比で換算した約8分は幾何とレイ長が同じ場合の参考であり、実行時間の保証ではない。GISはまず指標・マスクのGeoTIFFと表示用外面サンプルを既定とし、全占有PointZは必要時のみ。CPUの小規模試行で時間とピークを計測し、分割は資源制約が出た場合に検討する。B2の計算領域を安易に切らず、分割結果と全域の同一性を前提にしない。

次の一件は、評価範囲と市外扱いをレビューで決めた後、保存索引で対象・周辺memberを絞り、承認を得たBuilding取得と正確な被覆の棚卸しを行う。欠測・対象外・背景のみの扱いと、全対象建物の支持を記録してからモデル生成へ進む。今回、新規取得や2 km実処理は行っていない。
