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
