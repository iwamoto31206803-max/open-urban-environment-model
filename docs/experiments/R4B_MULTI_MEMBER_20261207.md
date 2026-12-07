# R4-B 国立1024 mの複数建物memberと入力適格性

[Issue #271](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/271) の結果。基準mainは `45e5155ec706e4c9ba886783dd4edc8007e20d11`。**1024 mの都市ベース生成は元TINの被覆不足でBLOCKED**。建物6 memberの公開生成APIが使うフォルダ読込経路は検証できた。最大E2E完走は[R4-Aの768 m](R4A_CPU_SCALE_20261206.md)。1 m CPU経路の計算上限は未確定。

## 元TINによる停止

EPSG:6677のモデル範囲は `[-34793,-34181,-33769,-33157]`。1 m計算格子、読込余白20 m、元TIN事前切出し40 mを使用した。保存していた国分寺市PLATEAU 2025／仕様5.0の `533943_dem_6697_op.gml.gz` を[R1の来歴](R1_CITYGML_BASE_CITY_20261203.md)とSHAで照合した。元1,791,620面から82,562面を全三角形の元バイトのまま選択した。最初に現行の独立TIN検査が余白内175,085点の欠落で停止し、別の被覆診断でも同じ結果を再現した。切出し判定は三角形の包絡交差を含むので、読込範囲を覆う元面が40 m切出しで落ちる条件は成立しない。

| 1 m診断格子 | 全中心 | 元TINなし | 国立／国分寺／府中の内訳 | 土地利用の元ポリゴンなし | 元ポリゴンの不明クラス内 |
| --- | ---: | ---: | --- | ---: | ---: |
| モデル範囲 | 1,048,576 | 133,745（12.76%） | 123,739／25／9,981 | 0 | 336 |
| 読込余白20 m込み | 1,132,096 | 175,085（15.47%） | 157,751／25／17,309 | 0 | 337 |

市別内訳は公式行政界の保存線を閉合面に変換し、同じ実中心に重ねた値。国分寺市内の25点も元TINの被覆不足として残った。土地利用「不明」の数は上流分類14の元ポリゴンに入る点の数。元CHMv2 `1330021122` は余白のnative外接窓1,222,124画素でマスク・非有限・負値が0。撮影日GeoJSONは両格子の全点で2020-02-09。元CHMと日付のSHAはR4-Aの固定receiptと一致した。[CHMv2 配布と CC BY 4.0](https://registry.opendata.aws/dataforgood-fb-forestsv2/)

ローカルに保存されている対象TIN原典はこの1件。公式目録には同じ `533943` の国立市版505,519,194 bytes、府中市版539,443,906 bytes、国分寺市版632,445,992 bytesが載る。いずれも2025／仕様5.0。版が同じでもファイルは別で、他市版の実面・全域支持は未照合。次の判断は、不足域を対象とする追加原典を承認し、元面の支持・重複・標高差を確認して地盤入力を確定できるか。東京都多摩DEMは旧M4の別の地盤ソース。目録のbytesはデータ転送量の見積もりには使っていない。[国立市目録](https://api.plateauview.mlit.go.jp/datacatalog/citygml/13215?types=dem) [府中市目録](https://api.plateauview.mlit.go.jp/datacatalog/citygml/13206?types=dem) [国分寺市目録](https://api.plateauview.mlit.go.jp/datacatalog/citygml/13214?types=dem)

base・樹冠統合・B1/B2・HDF5とGIS読戻しは **NOT_EXECUTED**。実Z層・占有・観測点・中央48 mの比較も未取得。科学的妥当性・正式Acceptanceは **NOT_VERIFIED**。旧M4 Stage 4は **PAUSED/BLOCKED**。

## 建物6 member

国立市の2025／仕様5.0配布原典6件、259,408,632 bytes。取得receiptと各SHAを、保存済み公式ZIP索引の展開サイズ・CRCと照合した。各ファイルは明示EPSG:6697、軸は緯度・経度・H、T.P.を宣言。XML先頭棟の `creationDate` は6件とも2024-03-15。作成日・公開年・観測時点を区別し、個々の観測日は未確認。出典は国土交通省Project PLATEAUと各自治体。元GMLは無加工で複写し、診断はOUEMで行った。[旧M4取得根拠](../planning/OUEM_Kunitachi_Data_Source_Preflight_v0.1.md#10-stage-4-自治体横断の取得準備) [PLATEAU利用条件](https://www.mlit.go.jp/plateau/site-policy/)

| 建物member | 全原典棟 | 読込余白に実形状が交差 | 上流メッシュ | 上流LoD2 | 原典の市コード（余白） |
| --- | ---: | ---: | ---: | ---: | --- |
| 53394325 | 2,614 | 33 | 33 | 0 | 国立33 |
| 53394326 | 3,367 | 236 | 237 | 0 | 国立146／府中90 |
| 53394335 | 2,728 | 295 | 295 | 27 | 国立295 |
| 53394336 | 3,837 | 3,318 | 3,318 | 0 | 国立1,604／国分寺1,614／府中100 |
| 53394345 | 3,141 | 49 | 49 | 0 | 国立39／国分寺10 |
| 53394346 | 3,836 | 353 | 353 | 0 | 国分寺353 |
| 合計 | 19,523 | 4,284 | 4,285 | 27 | — |

余白全体の行政界面積は国立538,231 m²、国分寺509,851 m²、府中84,014 m²。市別とメッシュ別の交差に対し、同名配布のZIP索引と保存原典の展開サイズ・CRCが一致。例外は `53394335` の国分寺側33.87 m²で、同市の公式建物一覧に当該memberがない。ただし国立配布内のLoD1棟 `bldg_e81de9af-30b8-45e8-acef-28332913eac6` の水平形状がそのうち25.62 m²に達する。他の包絡候補2棟には実形状交差がなかった。元の土地利用は全33.87 m²を上流クラス13に分類する。残る面積の現地建物有無および外側のmemberからの全形状到達は未確認。

全19,523棟で重複 `gml:id` と選択LoDの同一XYZ形状は各0。読込余白に交差した棟の凸包で、配布メッシュ越境147、自治体境界越境候補96、読込余白端越境136。member間で凸包に正の面積重複かつZ区間に重複がある対は0。代表例 `53394326/bldg_065a7dda-f501-4030-b80e-7f840e7ef594` は国立・府中境界と名目メッシュをまたぐ1件で、原典IDのままLoD1で一度読まれた。市境で形状を切らなかった。

VoxCityGML 0.3.0固定版の `generate_voxcity` はPLATEAUフォルダを `parse_citygml_directory` に渡す。診断は同じパーサを20 m余白、`building_lod=None`、1 worker、parse cache無効で直接呼んだ。6ファイルから4,285件（LoD1 4,258／LoD2 27）、163,636頂点・91,968面。元形状が読込範囲に触れる4,284棟を全件照合し、追加の1件はパーサのbbox交差による。旧M4停止棟 `bldg_83ef12a8-8044-4e5e-870f-870ae08bd8f4` はLoD1で読込、元形状H 81.70–82.90 m。1024 mのボクセル占有は未評価。[固定版の公開生成入口](https://github.com/kunifujiwara/VoxCityGML/blob/19628c033b1cbbbdee80fe781f516672765d1eee/voxcitygml/pipeline.py)

## 工程別の資源

R4-Aと同じGEEKOM-A6、Windows、検証済みVoxCity 1.9.0／VoxCityGML 0.3.0環境とCPU2スレッド設定。R4-A監視をワーカー指定で再利用し、各コマンド30分、空き物理とcommit余裕各6 GiB、空きディスク10 GiB、ツリーprivate予算6 GiBを適用した。0.5秒サンプルの観測値で、OS割当上限としては機能しない。ページング・CPU温度の計測は今回の監視に含まない。

| 1024 mで実行した工程 | 監視込み壁時計 秒 | ワーカーCPU 秒 | ツリーWS／private最大 GiB | 個別プロセスWS／commit peak GiB | 最小空き物理／commit余裕 GiB |
| --- | ---: | ---: | --- | --- | --- |
| 最初の入力準備と現行TINゲート | 53.25 | — | 0.69／1.56 | 0.71／1.58 | 14.55／12.73 |
| 建物原典検査と上流パース | 49.70 | 44.94 | 0.60／1.48 | 0.60／1.48 | 14.71／11.86 |
| 元TIN再切出しと被覆の分解 | 58.75 | 55.97 | 1.81／2.97 | 2.09／2.97 | 13.60／10.35 |

建物診断のうち上流パーサは壁時計12.07秒／CPU11.98秒、独立地盤診断のうち元TIN切出しは26.47秒／26.44秒。モデル・余白の元TIN照合は合計1.72秒、土地利用ポリゴン取得は11.59秒、撮影日照合は2.63秒。診断中の空きディスクは約850 GB以上。監視による資源停止は0、元TINのゲートで停止。最初のステージ済み入力は591.36 MB、再診断は建物259.41 MBとTIN・土地利用331.95 MB。欠落マスクと実中心のNPZは計21.22 MB、都市モデル・評価・GISの成果サイズは未計測。

| E2E比較 | 768 m R4-Aの実測 | 1024 m R4-B |
| --- | --- | --- |
| 完了範囲 | 入力準備からGIS読戻しまで296.8秒 | 入力適格性診断まで |
| 都市ベース／B2両シナリオ／境界診断 | 上流生成31.36秒／129.03秒／43.41秒 | NOT_EXECUTED |
| モデル・全域観測点・B2要求方向／シナリオ | 22,413,312ボクセル／332,444点／797,865,600方向 | 未測定 |
| E2Eの最大ツリーprivate | 2.58 GiB | 未測定 |

## 2048 mの事前調査

モデル範囲 `[-35305,-34693,-33257,-32645]`。20 m余白で建物9 memberにまたがる。東側3件は未保存。公式メッシュ厳密検索で `53394327`・`53394337` は国分寺／府中配布、`53394347` は国分寺配布の2025／仕様5.0を確認。各目録サイズ20,667,114／28,827,249／38,626,487 bytes、各memberを1件だけ数えた目録合計88,120,850 bytes。同名配布の実バイト同一性、実収録範囲、TIN・土地利用・CHMの実値と日付の全域支持は取得・実行前の確認事項。取得候補は公式目録の個別URL、またはZIP索引で対象だけを選ぶ方式。[公式ファイル目録API](https://docs.plateauview.mlit.go.jp/api/rest/operations/datacatalogcitygmlconditions/) [東側3件の公式目録](https://api.plateauview.mlit.go.jp/datacatalog/citygml/mm:53394327,53394337,53394347?types=bldg)

| 仮定 | 水平セル | 38層のボクセル数 | int16占有1枚 | int64同形一時配列1枚 |
| --- | ---: | ---: | ---: | ---: |
| 1024 m | 1,048,576 | 39,845,888 | 76 MiB | 304 MiB |
| 2048 m | 4,194,304 | 159,383,552 | 304 MiB | 1,216 MiB |

38層はR4-A 768 mの実績による比較仮定。1024 mに切り出せたTIN頂点は68.679–86.83 m、6原典のファイル包絡H上端の最大は123.888 m。仮に60層でも単一int16は120 MiB。実層数は適格な地盤と上流生成から確定する。2048 mは33層以上で現行の256 MiB配列ガードを超える。ガードの値は維持した。モデル・監査・I/Oの一時コピーとOS余裕は単一配列と別に見積もる必要がある。

## 再実行

ローカルの `data/work/r4b-271/` に公式目録、最初の入力停止ログ、後続診断を保存。監視アウトプットの `*.samples.jsonl`、`*.status.json` と `building-source-audit.json`、`building-public-parse.json`、`source-support.json`、実中心座標付き `tin-support-{0,20}.npz` が証拠。R4-Aの保存原典と `larger-input-screen.json`、旧M4の保存ZIP索引・行政界を参照する。

```powershell
$p = 'data/work/voxcity-190-259/code/.venv/Scripts/python.exe'
$env:PYTHONPATH = "$((Resolve-Path src).Path);$((Resolve-Path tests).Path)"
$env:NUMBA_NUM_THREADS = '2'
$env:PYTHONIOENCODING = 'utf-8'
$out = 'data/work/r4b-replay'
New-Item -ItemType Directory -Path $out
& $p -B tests/integration/run_r4b_input_audit.py buildings $out
& $p -B tests/integration/run_r4b_input_audit.py support $out
```

保存原典での期待終了コードは建物診断0、入力支持診断1。後者は結果JSONと欠落マスクを書いたうえで元TIN不足を報告する。

| 再診断の主要成果（`data/work/r4b-271/final/`） | SHA-256 |
| --- | --- |
| `building-source-audit.json` | `2f3a6b295c1e2cec97382342c9bca7c556610557f50dfc81ec2fd0cdd58d67cf` |
| `building-public-parse.json` | `d51d82d8c34ed8b5d9396b7555b836a36f720a47a0d594e41d42af5cec73b0e0` |
| `source-support.json` | `4c552e3970460f9cffcf003580bc4917214305f57d259403c2e095ece83b34ae` |
| `tin-support-0.npz` | `8ebad35c8df222e39b27209aefc8e1c1fe943fe8756b931dfa12998069dd3259` |
| `tin-support-20.npz` | `6fc2c4490f46509401f57776c80b5ae58f2a20638157eb792b5bb84419b1676a` |

焦点pytest71件成功。国立96 m・狛江120 mは保存Base Cityから評価を再実行し、別プロセスで読戻し。各42配列が等値、各16固定成果のSHAが #267 と一致した。保存済みR4-A 768 mの主要成果18件もSHAで照合した。環境の来歴は `runtime.json`、小領域の比較は `regression/comparison.txt` に保存。共通の都市生成・評価コードは現行mainと同一。変更範囲は実験用の入力診断・計測と記録。
