# M4 Stage 1 — 国立市候補Aの入力準備

候補Aの直接GML選択と09LD1112のTerrain候補作成は技術的に成立した。ConverterからBuilding Consumerまでの実データ準備は、国立市の同一配布物に対応するコードリストを保存入力から確認できず **BLOCKED**。[作業範囲とAOI採用判断](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/224)

## 建物と処理範囲

2025年国立市の個別配布 `53394335_bldg_6697_op.gml` 全2,728棟を既存Raw検証で読み、EPSG:6677の対象 `[-35148,-33576,-34892,-33320]` と境界接触を含めて交差する179棟を選択した。LoD1は23棟、LoD2は156棟。30棟が対象境界をまたぐ。全3D面とHを保持し、XY投影による全対象建物の包絡を外側の整数メートルに丸めた。

| 区分 | 実測・診断 |
| --- | --- |
| 全対象建物の投影包絡 | `[-35173.973,-33592.289,-34877.512,-33308.784]` m（0.001 m表示） |
| 1m処理格子 | `[-35174,-33593,-34877,-33308]`、幅297×高さ285、北上、84,645セル |
| 処理格子内の周辺建物 | 主memberから46棟が追加で交差。179棟の対象集計とは区別 |
| 隣接入力 | 保存済み `53394345` の全3,141棟を読んで処理格子との交差は0棟。保存カタログの正面積交差メッシュは `53394335` のみ。他member由来の越境建物は網羅未確認 |

処理格子は対象建物の全形状を収める最小の整数格子。周辺建物の全形状、将来の影や視界のための周辺領域、評価ROIの適切さは別途判断する。候補選定はLoD2を優先しており、市全体の代表性は未検証。

新規入口は `python -m ouem.mixed_lod_direct_gml`。既存Rawと同じ検証・出力処理を使用し、取得receiptの相対パス、配布URL上のrelease・member、サイズ・SHA-256を照合する。直接配布であることとreceipt SHAをmanifestに記録する。従来のZIPプロファイルと入出力形式を維持した。旧ZIP証拠を再生する際は、そのmanifestが固定する旧実装を使用する。現行実装とのSHA一致を要求する既存ゲートを維持している。

```powershell
$gmlRoot = 'data/raw/building/plateau_kunitachi/preflight-20261030-01'
.\.venv\Scripts\python.exe -B -m ouem.mixed_lod_direct_gml `
  --dataset-root . --gml "$gmlRoot/53394335_bldg_6697_op.gml" `
  --receipt "$gmlRoot/download-receipts.json" `
  --release 13215_kunitachi-shi_pref_2025_citygml_1_op `
  --bounds -35148 -33576 -34892 -33320 --output-dir 'data/work/<new-run>'
```

固定Converterはnusamai 0.1.19、commit `ce7766df9788ce391b149c55df16d33082d0bc72`、実行ファイルSHA-256 `0195a11df4fd0ef30dcd5578175035a918c41285b1fcc329f3399f5337326f1b`。GMLには `../../codelists/` 以下の25種類の参照がある。保存 `metadata.zip` と `plateau_related.zip` に該当ファイルはなく、別自治体の辞書で代用できる同一性証拠は得られなかった。固定版は辞書の参照に失敗するとコード値で続行できるため、変換終了だけでは属性の同等性を示せない。Converter実行、Native、Standard、Consumerは未実施。次は同一配布のコードリストを来歴付きで確保し、元の相対配置を新規作業先に再現し、既存2-pass照合を直接ファイルの来歴に接続する。[固定版の辞書解決とフォールバック](https://github.com/MIERUNE/plateau-gis-converter/blob/ce7766df9788ce391b149c55df16d33082d0bc72/nusamai-citygml/src/values.rs#L105-L137)

## Terrainと樹冠の接続準備

- 東京都09LD1112単一タイルで1m処理格子を被覆できた。既存のNative登録とStandard化で、800×600、0.5m、EPSG:6677 Float32の元タイル全体を保持した。Affineは `[0.5,0,-35200,0,-0.5,-33300]`。再読込で全480,000有効値、マスク、格子が元データと一致し、NoData値は `-9999.0` に正規化された。T.P.は提供元宣言であり、鉛直基準の実現・時点・精度は未検証。この候補には個別Acceptanceが必要で、09LD1122の受入は適用されない。[東京都の出典](https://catalog.data.metro.tokyo.lg.jp/dataset/t000029d0000000020) [09LD1122受入の対象範囲](../../acceptance/OUEM_A2_Standard_Terrain_Kunitachi_09LD1122_Acceptance_20261121.md)
- 北上1m格子でDEM・CHMとも84,645/84,645中心が有効。CHMは正値6,095・有効ゼロ78,550、範囲0–15m。新しいEnvelopeには、今回のCHM crop・取得記録・HAG出典に結び付く証拠と、今回のTerrain SHAに対する用途限定の互換性審査も必要。推定地盤とDEMが同じであることは未確認。
- `terrain_centres()` で生成したVoxCity 1.7.0の実中心でも、285×297の全点でDEMを取得し、全点を北上1m格子内に対応付けた。絶対DEM範囲73.519–79.076m。北上格子中心の範囲は73.518–79.055mで、実中心と同一のサンプルとは扱わない。既存の座標対応付けを再利用する。
- 次の統合時は、既存の建物ラスタ化・owner別実効地盤・D0・占有QAを持つ `real_komae_voxel` と、既存 `integrate_common_canopy()` を接続する。所有ID確定後に実効地盤とD0を求め、建物・地盤・表面の優先、絶対樹冠上下端からの換算、Z容量、範囲外・欠測、TREE除去時のNo-Canopy完全一致を確かめる。国立市64mの建物なしランナーは固定入力のため、そのまま再実行する用途には適さない。今回はD0・最終Nz・建物占有・TREEを生成していない。

## 保存証拠と検証

Windows、OUEM既存venvのPython 3.11.9、main基点 `18a5164a50d4ff63b3d51ca6c499ca22fa61439b` の分離チェックアウト。VoxCityは既存のPEP 610・RECORD検査で1.7.0／`fa212656305328a9a657973bae26f352bfe813bc`。Raw選択の経過は約4.7秒、成果はmanifest 4.46 MB、JSONL 6.83 MB、Terrain TIFF 1.12 MB。元入力は読み取り専用で扱い、新規成果はGit対象外の `data/work/m4-candidate-a-224-d5f163b4/` に保存した。

| 入力・出力 | SHA-256 |
| --- | --- |
| 主GML | `a8c291eb410b893861e978b20e2b85b64827a02c884e097801d6b4cda255e4b7` |
| 隣接GML | `0fe3225e9bb275b84c2b8fae6713c4e19a5ef93b72770a2b73b5f541d20a04b6` |
| GML取得receipt | `75834a2f29feb995058eff13181588771b6cffbf9ef3a7468adfc7560cbe3fa0` |
| Raw選択manifest | `ae7cd6d87215dc4ab699ad5d12a6aa5151f20f8e9c3d27c15e7ac6ab943e3233` |
| Raw選択面JSONL | `035bcddfbd2d26c30c378706a953c8e94ecc5b946f9818094b62bb350cbc533f` |
| DEM 09LD1112のRAW | `08251a4fad3de3cf6962217b0214fc1764b2066412b9d50d2ca27c95bde77a1b` |
| DEM取得receipt | `047d6844f76d2b086f04379c81d5823e606ffefaf93b9d8e25b22a455819f381` |
| DEM Native manifest | `01745fba67c03f1033d8297efebb887388e09300bc23d89170ddbc7fe9b8ce96` |
| DEM Standard候補TIFF | `95bb96b1845fee4257fd64eab7ff18bc924f54e1862013b02f558e7250ad81e1` |
| DEM Standard manifest | `abb013a0e3cbb59577057af19b973ec7bf3c2686ad961518a796a40a452d114e` |
| CHM事前調査crop | `2355b33f4d14a728620ac7b9543c44cf85f0c7039c4efb6c426a61207d66982a` |
| CHM取得記録 | `ddea23791505db046e42ef016d2759de308563e7ab7a15027b24f36f1dc9b4de` |

関連pytestはMixed-LoD 109件PASS、Terrain・地盤樹冠21件PASS（Rasterio既存警告8件）。全体回帰はPRのWindows・Ubuntu CIで確認する。

次工程はコードリストを既存の保存資料で特定するか、その確認に必要な限定取得を判断し、Buildingの既存QAを通す。並行して09LD1112の個別受入とCHMの証拠を審査する。この二つが揃った時点で、既存Envelopeと建物・地形・樹冠を接続する一回の統合実行を検討する。`terrain_integration_ready=false`、`scientific_validation=NOT_VERIFIED`、`formal_acceptance=NOT_VERIFIED`。
