# M4 Stage 1 — 国立市候補AのBuilding・Terrain・Canopyと統合試行

**Building Consumer、09LD1112個別受入、Height Envelopeは成立。実ボクセル統合はBLOCKED。** 対象建物のEPSG:4326足跡が既存の形状ゲートで停止した。[作業承認](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/226) [候補Aの準備記録](M4_KUNITACHI_CANDIDATE_A_PREPARATION.md)

## 実データ準備

- 2025年国立市CityGMLの取得receiptに記載された同一配布の `codelists/` から、主GMLが参照する25件を個別取得した。合計471,894バイト。各URL・バイト数・SHA-256・取得時刻をreceiptに記録し、元の `udx/bldg/` からの相対配置を新規作業先に再現。固定nusamai 0.1.19の照合はLoD1が2,728件 `EXACT`、LoD2が299件 `ORDER_ONLY`。変換ログに辞書検索失敗は見られず、GeoPackageが対応しない点型属性の警告が各パス6件あった。Consumerは検査対象のID・LoD・属性・XYZ/H・範囲で不一致0、最大XY差0 m。全コードラベルの意味検証は対象外。
- 対象AOIは `[-35148,-33576,-34892,-33320]`、処理格子は `[-35174,-33593,-34877,-33308]`、EPSG:6677、297×285、1 m。Building StandardとConsumerは処理域に交差する225棟（LoD1 52・LoD2 173）を全形状で保持。対象179棟（LoD1 23・LoD2 156）と周辺46棟を区別する。EPSG:6677投影足跡で34周辺棟は処理域をまたぎ、12棟は域内に収まった。実中心を持つエンジン領域でも全形状の収まりを別に判定する。未保存メッシュからの越境や将来の環境解析用周辺領域は未検証。
- 09LD1112は原本と成果SHA、Native再読込、Standardの格子とT.P.タグを照合し、既存の480,000セル値・マスク保存QAを引用した。再生成は不要だった。[09LD1112個別受入](../../acceptance/OUEM_A2_Standard_Terrain_Kunitachi_09LD1112_Acceptance_20261130.md)
- 保存Meta CHMv2、09LD1112、CR=0.60でEnvelopeを一回生成した。有効84,645、CHM有効ゼロ78,550、正値6,095。上端H 73.518–89.465 m、下端H 73.518–80.634 m、全有効点でDEM≤下端≤上端。全state値を再読込し、入出力SHAと再現性fingerprintを照合した。T.P.は提供元宣言。モデル推定HAGをオフセットなしで足す用途限定試験であり、推定局所地盤とDEM地盤の一致や高さ精度は未検証。従来の公開ガードを維持し、WindowsではNativeの初回公開でWinError 5が出たため、新規出力先で一回限りの通常権限実行を使用した。

## 統合の停止点と可視化

VoxCity 1.7.0 CPUの代表高さ系に接続した。既存ゲートはEPSG:6677で有効な足跡をEPSG:4326へ変換した際、統合候補内に無効な形状があるため停止した。全225棟の診断では対象2棟、周辺2棟にこの事象がある。対象の `bldg_79de5bc2-67cd-44f5-a078-0cc6be38f7e6` は自己交差を生じ、既存AdapterのPR #42由来の修復でも `GeometryCollection` を返して拒否された。`bldg_d3dbc65d-6b26-450b-9dea-54e2cf28db90` は穴が外周の外へ出る判定となり、同じ修復で有効なMultiPolygonを得た。後者の診断上の対称差面積は0 m²、Hausdorff距離は約2.75 nmだった。この結果から他方の非面要素の破棄を正当化できず、対象棟だけに絞ると同じ障害が残る。保存形状、対象ID、閾値を保全した。

統合は足跡検証で止まり、所有ID別実効地盤、D0・Nz、Current／No-Canopy、TREEの実配列は未生成。合成試験では周辺境界の除外、公開VoxCityによる建物・地盤・TREE、両ケースの完全一致条件、EPSG:6677 PointZ GeoPackageの再読込とPNG生成まで確認した。実データの `prepared-inputs.png` はBuilding足跡、Envelope、失敗対象位置を示す投影平面図。QGISで `standard/standard.gpkg`、準備済みTerrain TIFF、`envelope/` の各GeoTIFFを開ける。実ボクセルのPointZ・3D画面は未生成。

次に必要なのは、既存Adapterの補修結果に非面要素を含む対象1棟について、EPSG:6677足跡の面・境界とエンジンセルへの影響を照合し、明示的に許容できる処理を独立レビューで決めること。その後、同じ入力SHAと格子で統合を再試行する。M4 Stage 1は継続。`terrain_integration_ready=false`、`scientific_validation=NOT_VERIFIED`、`formal_acceptance=NOT_VERIFIED` は統合に対する判定。

## 保存証拠と実行

Windowsの既存OUEM venv（Python 3.11.9）、main基点 `d3d4e9a4cd6995b3b85d2e2940880522244aae36` の独立チェックアウト。EnvelopeはWindowsチェックアウトの改行差と作業ツリー状態をmanifestに記録。改行をLFへ戻したEnvelopeモジュールのバイト列はmain基点と一致した。実験準備の保存先は `data/work/m4-candidate-a-226/`。以下はその相対パス。取得した辞書と出力はGit管理外。

| ファイル | SHA-256 |
| --- | --- |
| `codelist-receipt.json` | `ad22f36d41acbb5bf13e1081594d5c5a1313ededa0c449febed7580ced8f9ae1` |
| `selector-context/manifest.json` | `57af7ce25cd066139440533cd88fe824b616ff7509eea1b406089bef3b829194` |
| `bridge/bridge.json` | `65f07cef31bae26082fe33c14138092ba2e50bd13bfaf350baa9af601fa4c6f1` |
| `native-published/manifest.json` | `88ac2b3a31a86557e93f872155e2b63412539626e879f949a2b4e8823663f2ee` |
| `standard/manifest.json` | `ecd90920fabf0b3202b313d3997d7e7b9afc048a47b09ce33ae3146d56a07008` |
| `standard/standard.gpkg` | `f78a3eda2ac555f93053ab4aac355e4de639ac88062b56701315ba8cc85aab28` |
| `consumer/receipt.json` | `22965c15d8304e6016793ed7b92aba6087a8b168bd0df63b4075a0b404e7e96d` |
| `envelope/height_envelope_manifest.json` | `9a3e9fa60313bbbe2085cb749cbe03feb5a63ba3938d5eb67e5b5a1292b4c6f9` |
| `post-crs-diagnostics.json` | `8c7e2199f65b39b6cec5582eb535a5ad3223b03cfe5b80fe594a87d26cc80d30` |
| `prepared-inputs.png` | `f3005f6f53c68e834c3dfdc11406adb12576e292cd10cc0b0cf2602e362a9b9e` |

直接GMLのBridgeは既存の引数のうち `--zip` を `--gml` に替え、同一配布のローカル `--codelist-receipt` を渡す。Native／Standard／Consumerは既存の検証入口を使う。Envelopeは `config/study_areas/kunitachi_m4_candidate_a.yaml` と `config/canopy_evidence/kunitachi_m4_candidate_a.json` を使用し、HAG出典snapshotはGit上のLFのバイト列を使う。統合試行の入口は `python -m ouem.kunitachi_candidate_a --help`。対象manifest、Consumer receiptとSHA、Envelope manifestとSHA、artifact root、新規出力先を渡す。

Building Native公開からConsumerまで約22.1秒。ローカルではMixed-LoD既存回帰109件PASS。最終のConsumer・実モデル接続・日射アダプタ・Envelope関連88件PASS（Rasterioの既存警告103件、前記セットとの重複あり）。全体回帰はPRのWindows・Ubuntu CIで確認する。

## Issue #228 — 数値補修と実統合の完了

上記の停止後、オーナーが限定実験での補修を承認した。保存済みBuilding Consumer、09LD1112とHeight Envelopeを既存ランナーでSHA照合し、一度の実統合を新規出力先で完了した。入力範囲・格子・元のStandard形状・ID・LoD・Hを保持した。[オーナー判断](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/228)

### 数値補修とエンジンセル

候補Aの経路で、投影元のポリゴンを検証し、EPSG:4326変換直後に妥当性を確認した。有効な足跡はバイト単位でそのまま使用。無効なものには既存PR #42の `make_valid` を使用し、面を全て保持した。GeometryCollectionに含まれる点・線の除外は、元境界からの距離と線長が数値予算内にあり、逆変換した面・境界も予算内にある場合に限った。距離予算はMixed-LoD Consumerの座標比較と同じ `1e-7 m`（1 mセルの1,000万分の1）。面積差・対称差の予算は両境界の長さの和に距離予算を掛けた値。正式Adapterの既存呼出しはGeometryCollectionを引き続き拒否する。

| source_id末尾 | 区分 | 逆変換した境界Hausdorff距離 | 対称差 | 除外した数値残差 | 実行時セル照合 |
| --- | --- | ---: | ---: | --- | --- |
| `0cc6be38f7e6` | 対象 | 2.41 nm | 1.49×10⁻⁸ m² | LineString 2本、計5.06 nm | 195検査、71占有、変更0 |
| `54e2cf28db90` | 対象 | 2.75 nm | 0 m²（計算値） | なし | 418検査、167占有、変更0 |
| `af93925af069` | 周辺 | 1.42 nm | 7.03×10⁻⁹ m² | LineString 2本、計18.41 nm | 全足跡支持の条件で対象外 |
| `76be742044bdc` | 周辺 | 2.68 nm | 0 m²（計算値） | なし | 全足跡支持の条件で対象外 |

準備診断では4棟の周辺計1,010件の建物・セルの組み合わせで判定差0。実行時は使用した2棟の613件を比較し、EPSG:6677の有効な元足跡を基準に、逆変換した補修形状とEPSG:4326エンジン形状で既存の面積率 `>0.30` 判定が一致した。最小の判定余裕は0.001625（0.163ポイント）。実行時の全所有IDとセグメントの既存QAも合格した。

### 実モデルと可視化

| 指標 | 処理域全体 | 対象AOI内 |
| --- | ---: | ---: |
| 実XY中心 | 84,645 | 65,536 |
| 建物占有列 | 34,003 | 28,355 |
| BUILDINGボクセル | 634,000 | 531,847 |
| TREE占有列 | 5,401 | 4,689 |
| TREEボクセル | 18,686 | 17,208 |
| SURFACEボクセル | 84,645 | 65,536 |
| GROUNDボクセル | 108,243 | 81,531 |
| AIRボクセル | 3,132,741 | 2,384,070 |

- 179対象棟すべてと周辺12棟に所有セルがある。周辺34棟は全足跡支持の条件で除外し、個別IDはmanifestの `context_excluded_without_full_support` に保存。建物の代表上端Hと整数化後の差は最大1.871 m。実中心で取得したDEMの範囲は73.519–79.076 m、建物別地盤処理の差は−0.723～+0.918 m。
- D0は73.51899719238281 m、保存形状は `285×297×47`。全84,645中心でモデル上の樹冠有無を判定し、未知0。樹冠候補6,095列のうち実効地盤下で9列を除外し、建物優先で1,171 TREE候補ボクセルを除外。Tree→AIRの全配列はNo-Canopyと一致した。TREE上端の離散化差は+0.310～+1.792 m。APIの49層割当のうち保存域外の2層はAIRのみ。
- QGISでは `scene_points.gpkg` の `surface`、`building`、`tree` を読み込み、プロジェクトCRSをEPSG:6677とする。3Dビューで各レイヤーの3Dポイントシンボルを有効にし、標高は絶対配置でPointZを用いる。`h_m` は `D0+k+0.5` のボクセル中心H。GeoPackageのXYZ・属性は再読込一致。`scene_preview.png` は列ごとの上端表示。別保存の `data/work/m4-candidate-a-228-view/integrated_3d.png` は建物・TREEの外側ボクセルと間引いた地表を表示する。いずれも保存配列のレンダリング。

成果は `data/work/m4-candidate-a-228/` に保存した。基点 `b660bdea71cd60ddbc7b5818fb92a689c409a088`、既存Windows OUEM venv、Python 3.11.9、VoxCity 1.7.0固定CPU。実行約49.2秒（GIS出力・再読込を含む）。ピークメモリは取得できなかった。関連pytestは18件PASS、Rasterioの既存警告11件。Windows／Ubuntuの全回帰はPRの既存CIを使用。

| 出力 | SHA-256 |
| --- | --- |
| `manifest.json` | `a1d323e664f342c780725f4d45230def33f8f7c9970ad34050638eda39a6a0fa` |
| `model.npz` | `ddb95a1ee58e988e5ea58c73b84faf3655abc1999eee1335477ef5a6736c2df3` |
| `building_segments.json` | `380fb8725b00f42c088c6ddf29de4e465e493a07d3509eb1577f2d761414eabf` |
| `scene_points.gpkg` | `ab86696da429c2765502e37185bffc6bab7e318389a518c9c1a74643e899d2b4` |
| `scene_preview.png` | `cf46ffb9b0502b1a6a0763f447dbbe6aec82a051aa93b186954cb3ef24474efb` |
| 別保存 `integrated_3d.png` | `72db988e7e9a4bce1ebf7b74295dc77b240a1dd3773108089da10fc193cc8408` |

候補Aの有限領域について、実Building・Terrain・推定Canopyを一つの3Dボクセルモデルへ接続し、GISへの出力を確認するM4 Stage 1限定技術実証の完了を提案する。未保存メッシュからの越境、周辺34棟の全形状地盤支持、環境解析に必要な周辺領域、鉛直整合と現地精度は未検証。統合の `terrain_integration_ready=false`、`scientific_validation=NOT_VERIFIED`、`formal_acceptance=NOT_VERIFIED` を維持する。

## M4 Stage 1 限定技術終了記録

**2026-11-30（JST）、国立市候補Aに限り技術実証完了。** [オーナー承認 #230](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/230) は、独立レビュー済み [PR #229](https://github.com/iwamoto31206803-max/open-urban-environment-model/pull/229)（HEAD `92c4056f7cc91719ff534d5d702c102d460741dc`、mainマージ `fe59db600ef30fbbe4ee6f107b9c36ddb876e730`）の実行記録と、[Windows・Ubuntu双方の全回帰PASS](https://github.com/iwamoto31206803-max/open-urban-environment-model/actions/runs/46407964074)に基づく。この終了記録は保存証拠を継承する。

- **領域と入力** — EPSG:6677、対象256×256 m、処理297×285 m、名目1 m。2025年PLATEAU個別GML・同じ公式配布の辞書25件から作成したMixed-LoD代表高さ、個別受入済み東京都多摩09LD1112のStandard TIFF、Meta CHMv2推定HAG・CR=0.60。共通樹冠Adapterと固定VoxCity 1.7.0 CPUで構築した。
- **配置とQA** — Building Consumerの225棟中、対象179棟と周辺12棟に所有セルを確認した。周辺34棟は足跡全体に対する処理域支持が不足したため除外しており、樹木や建物の実在判定には用いない。実配列は285×297×47（3,978,315ボクセル）、D0=73.51899719238281 m。全域・対象別クラス数と配置QAは[実モデルと可視化](#実モデルと可視化)に記録。TREE→AIRはNo-Canopyと全配列一致し、GIS PointZの再読込も一致した。1×10⁻⁷ mの数値補修は実験用Adapterに限定し、最大境界Hausdorff距離2.75 nm、実行時に使用した補修対象2棟の613件の建物・セル照合で `>0.30` 判定の変化0。Standard形状と正式Adapterの挙動を維持した。
- **保存と判定** — [出力SHA表](#実モデルと可視化)にmanifest、NPZ、PointZ GeoPackage、PNGの保管場所と識別情報を記録。実行約49.2秒はGIS出力・再読込を含む。ピークメモリは未計測。判定対象は候補Aの統合とGIS出力。M1全体・M4全体、自治体全域や全国への適用、環境評価への適格性は未確定。`terrain_integration_ready=false`、`scientific_validation=NOT_VERIFIED`、`formal_acceptance=NOT_VERIFIED` を継承する。次段階の条件は[ロードマップM4](../../planning/OUEM_Integrated_Roadmap_v0.2.md#m4--都市モデル環境解析の広域化)の提案に記す。

## M4 Stage 2 — 保存候補Aの有限領域CPU評価

**限定技術終了承認済み（2026-11-30、JST）。** [Issue #234](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/234) は、[PR #233](https://github.com/iwamoto31206803-max/open-urban-environment-model/pull/233) と[保存実行報告](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/232#issuecomment-7278930634)に基づき、候補Aの有限モデルと内側ROIのCPU評価を承認した。8,011点、B1平均低減79.252 W/m²、B2平均0.075423、全体15.07秒。B1の方向支持は保存モデル内の判定。文中の実行記録と光学・観測高さ・コンテキストの制約を継承し、科学的妥当性と正式統合受入は未検証。

**技術実行 COMPLETED。** [Issue #232](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/232) の条件に従い、Stage 1の `manifest.json`、`model.npz`、`building_segments.json` を上記SHAで照合。元モデル285×297×47を再利用し、地形・建物・樹冠の再構築なし。全域で計算し、EPSG:6677の実XY中心から報告ROI `[-35076,-33504,-34964,-33392]`（112×112 m）を選んだ。対象AOIは256×256 m、処理域は297×285 m。

- **観測点** — D0=73.51899719238281 m、建物列を除き、APIの要求値1.5 mに対する実配置は `k = surface index + 2`、`H = D0 + k + 0.5 m`。全域50,642点（AIR 49,540、TREE 1,102、除外34,003）。内側ROIは12,544中心、有効8,011点（AIR 7,747、TREE 264、除外4,533）。ROIの `k=2–4`、絶対H 76.019–78.019 m、実中心DEM・実効地盤の上約2.001–3.000 m（中央値2.536 m）。ケース対と両指標のvalid支持、保存実XY・Zを照合した。建物外点の歩道位置は未検証。
- **B1** — 公開CPU `get_direct_solar_irradiance_map` をCurrent／No-Canopyに各1回。真方位135°、高度35°、DNI 800 W/m²、`k=.6`、`LAD=1`、屋根除外。保存回転−0.226794°と実軸の刻みを使用。ROI内の最短太陽方向退出距離は124.247 mで、保存47層を用いた保守的距離67.129 mを全8,011点で満たした。水平面瞬間直達の上限458.861149 W/m²、許容1×10⁻⁹ W/m²。負の低減0件、TREEなしケースは遮蔽ゼロまたは無遮蔽上限に一致。日照時間、実気象、散乱・積算は評価対象外。
- **B2** — 公開CPU weighted first-TREE view indexのCurrent 1回。`mode=None`、`hit_values=(-2,)`、`inclusion_mode=True`、`fast_path=False`、`k=.5`、`LAD=1`、120方位×20仰角（±30°）、2スレッド。無次元。TREEをAIRへ置換した保存ケースと既存対照を根拠に、No-Canopyは共通有効点で理論値0、除外点はNaNとして保存。No-Canopy APIは呼び出していない。写真式緑視率や二値樹冠ヒット率への換算は未検証。

| 指標 | 全域（診断） | 内側ROI |
| --- | ---: | ---: |
| B1 Current / No-Canopy平均（W/m²） | 209.306 / 238.718 | 131.992 / 211.245 |
| B1 Current / No-Canopyの有効ゼロ | 25,291 / 24,296 | 4,929 / 4,323 |
| B1低減平均（W/m²） | 29.412 | 79.252 |
| B1正の低減点 | 4,343（8.58%） | 1,667（20.81%） |
| B2 Current平均 / 中央値 | 0.033377 / 0.004138 | 0.075423 / 0.055781 |
| B2有効ゼロ / 正値 | 12,489 / 38,153 | 258 / 7,753 |

ROIのCurrent起点別平均は、B1低減 AIR 74.216／TREE 227.030 W/m²、B2 AIR 0.069277／TREE 0.255775。B2のTREE起点264点は同じ値を返した。起点別は同じ保存モデル内の条件付き分布で、因果解釈や現地の精度への外挿はしない。B1の方向条件は保存域内の幾何に限る。周辺34棟の除外、未取得の隣接メッシュ・領域外遮蔽物、B2の全方位支持は未解決。Stage 1の地盤変化−0.723～+0.918 m、建物上端差最大1.871 m、TREE上端差+0.310～1.792 mと、光学係数の未校正を継承する。`terrain_integration_ready=false`、科学的妥当性・正式統合受入 `NOT_VERIFIED`。

### Stage 2保存結果とGIS

Windows既存OUEM環境、VoxCity 1.7.0 CPU固定。実行基点 `23839778653ee2aabf3636fef4bcdda4508b9e18`、実行時ソースSHAはmanifest。B1の検査込み3.15秒、終了時working set約336 MiB（peak未計測）。B2公開API 10.12秒、標本peak約336 MiB（JIT・キャッシュ時間は分離せず）、保存・GIS・読戻し約1.03秒、全体約15.07秒。関連pytest 38件PASS（Rasterio・Affine・VoxCity／Matplotlib警告5件）。Windows／Ubuntu全体回帰は通常CI。

`data/work/m4-candidate-a-environment-232/` の4枚の指標TIFFと `report_roi.tif`、`observer_valid.tif`、`observer_origin_display.tif`、`b1_directional_support.tif` をQGISで利用できる。EPSG:4326の実軸Affineは元の全中心と照合し、`row=nu−1−u, col=v`。値・CRS・Affine・マスクを再読込した。数値TIFFの除外はNaN NoData、指標の有効0は数値0。PNGのシアンは内側ROI、灰色は除外点。

| ファイル | SHA-256 |
| --- | --- |
| `manifest.json` | `b9df05488731358cbc4cba063311819852c949cc334e9c63dc0092a22c188c78` |
| `environment.npz` | `9d8fd7238955bd311c5b6489a795b94bb220d58a63a9d9378ef67d0aa61acf7a` |
| `environment.png` | `9e18367ab3786017d47899703ccb0011ee489b936032e7d23f115b9d71f72ac3` |

各TIFFと出力条件のSHAはmanifestを参照。実行入口は既存venvの `python -B -m ouem.kunitachi_candidate_a_environment --source data/work/m4-candidate-a-228 --output <新規作業先>`。候補Aの有限モデル内でのB1・B2評価とGIS出力について、Stage 2の限定技術終了を提案する。
