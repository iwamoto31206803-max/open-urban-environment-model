# 国立市 Data Source Preflight v0.1

調査日: **2026-10-30 JST**。基準main:
`2295ce7051748e83c31577bf8ee19f26fc14202f`（PR #131 merged）。
状態: **実データ取得・読取診断までの探索的事前確認**。
Native登録、Converter、Standard生成、Height Envelope生成、VoxCity、GIS子処理・GUIは未実施。
既存設定・コード・Standard契約・狛江成果物・Acceptance・Technical E2E・Backlogは変更しない。

## 1. 結論と固定Study Area

[kunitachi_2km.yaml](../../config/study_areas/kunitachi_2km.yaml)を変更せず使用。
EPSG:6677、`[-36000,-34700,-34000,-32700]`、2,000×2,000m、4,000,000m²。
XYはeasting/northing。4326外接範囲は
`[139.4354989742,35.6865753994,139.4576849947,35.7046733794]`。
これは行政界・データ被覆・解析用contextを含む範囲と同義ではない。

| ソース | 実確認 | 2km全体についての判定 |
|---|---|---|
| 国立市PLATEAU 2025 / 製品仕様5.0 | API候補9メッシュ、LOD2掲載2ファイルを取得。既存Raw readerで299+8棟のLOD2を確認し、307棟すべてAOIと交差 | **全域LOD2利用準備は未成立**。残る7候補はAPI上LOD2=0。隣接市・全建物のLOD2充足は未確認 |
| 東京都多摩0.50m ground DEM | 公式配信索引から特定した35実交差タイル。AOIの16,000,000セルを重複なく被覆、全セル有効 | **ラスタの被覆・構造は確認**。35タイルのままで既存単一TIFFの下流処理へ渡せるわけではない |
| Meta/WRI CHMv2 | 既存取得CLIが1タイルを取得・crop。AOI中心判定4,261,587セルが全数有効、0mも有効値 | **ラスタの被覆は確認**。HAGの出典宣言は確認したが、実樹冠存在・DEMとの地盤整合・Standard Canopy受入ではない |

**推奨は2km設定を維持し、建物の対象自治体・LoD方針を先に決めること。**
2kmの全域LOD2を前提としたSource-H本処理へはまだ進めない。
公式関連データの国立市行政界との面積交差は約66.31%、約33.69%が市外である。
国立市2025だけでは市外の建物まで調べたことにならない。

## 2. 取得元・版・利用条件

すべて匿名公開元を使用。取得時の本文・メタデータ・hash・URLはローカルに保持。
Webツールで一部API/ページを取得できず、通常terminalのDNSも失敗したため、
承認されたネットワーク実行で公式URLへアクセスした。TLS検証を無効化していない。

| ID | 一次出典 / 実際の確認内容 |
|---|---|
| P1 | [国立市2025 CKAN API](https://www.geospatial.jp/ckan/api/3/action/package_show?id=plateau-13215-kunitachi-shi-2025): 市コード13215、製品仕様5.0、CityGML v5リソース、license_id=`plateau` |
| P2 | [PLATEAU BuildingファイルAPI](https://api.plateauview.mlit.go.jp/datacatalog/citygml/13215?types=bldg): year=2025、spec=5.0、17ファイル、各mesh/LoD件数・直接URL・メタデータZIP |
| P3 | [PLATEAU利用条件](https://www.mlit.go.jp/plateau/site-policy/): 現行§3はPDL1.0準拠、出典・加工明示、CC BY 4.0互換の説明。個別権利表示・測量法等の留保を含む。契約の無条件な利用許可を新たに判断していない |
| P4 | [座標・高さの公式説明](https://www.mlit.go.jp/plateau/learning/tpc03-4/)、取得metadata XMLの`JGD2011, TP / (B, L), H`: 標高と地盤相対高さを区別する根拠 |
| T1 | [東京都公式catalogue API](https://catalog.data.metro.tokyo.lg.jp/api/3/action/package_show?id=t000029d0000000020): CC-BY-4.0、JGD2011/平面直角IX系、標高=東京湾平均海面という提供元宣言。HTMLページは403、APIは200 |
| T2 | [多摩CKAN API](https://www.geospatial.jp/ckan/api/3/action/package_show?id=tokyopc-tama-2023): ground由来0.50m標高GeoTIFF、配信索引PBFと索引PDF ZIP。0.25m参考データやDSMとは別 |
| T3 | [東京都配信利用規約](https://gic-tokyo.s3.ap-northeast-1.amazonaws.com/2023/dig/doc/license.pdf): 免責・禁止行為等を確認。今回の対象限定取得を無制限の一括取得の許可と解釈しない |
| C1 | [Meta/WRI CHMv2 AWS registry](https://registry.opendata.aws/dataforgood-fb-forestsv2/): release prefix `forests/v2/global/dinov3_global_chm_v2_ml3/`、CC BY 4.0、機械学習推定データ、引用案内 |
| C2 | [提供者の探索notebook](https://github.com/facebookresearch/dinov3/blob/main/notebooks/chmv2_dataset_exploration.ipynb): 各バンドを地上から樹冠上端までの高さmと説明。notebookは本文を保存しただけで実行していない |

PLATEAUの「v5」は製品仕様版でありOGC CityGML 5という意味ではない。
実読取ファイルは既存readerが要求するCityGML 2 / 明示6697の構造を通過した。
東京都は2023配信prefixを使用したが、個別計測日・その後の標高改定適用は未確認。
CHMv2の画像日・モデル重みrevision・地上精度も未確認。
Last-Modifiedや年度ラベルを測量・撮影日と同一視しない。

## 3. PLATEAU実ファイル確認

### 選択と取得量

P2に掲載された第三次メッシュ矩形をXY変換してAOIとの候補交差を調べた。
メッシュは候補選択にのみ使用し、実建物の有無・survey coverageには置き換えない。

| 候補mesh | APIの建物数 | API LOD2 | 実ファイル確認 |
|---|---:|---:|---|
| 53394324 | 2,546 | 0 | 未取得 |
| 53394325 | 2,614 | 0 | 未取得 |
| 53394326 | 3,367 | 0 | 未取得 |
| 53394334 | 4,060 | 0 | 未取得 |
| 53394335 | 2,728 | 299 | 取得、Raw readerで299、うちAOI交差299 |
| 53394336 | 3,837 | 0 | 未取得 |
| 53394344 | 2,431 | 0 | 未取得 |
| 53394345 | 3,141 | 8 | 取得、Raw readerで8、うちAOI交差8 |
| 53394346 | 3,836 | 0 | 未取得 |

直接配信のベースURLは
`https://assets.cms.plateau.reearth.io/assets/0a/a234cd-ac3a-4b53-aedc-3beebe457341/13215_kunitachi-shi_pref_2025_citygml_1_op/udx/bldg/`。
取得ファイル名は`53394335_bldg_6697_op.gml`と`53394345_bldg_6697_op.gml`。
それぞれ**43,330,011 / 41,402,459 bytes**。
小さなmetadata ZIP **20,920 bytes**も取得し、source metadata XMLを確認した。

全ZIPの[P2掲載URL](https://assets.cms.plateau.reearth.io/assets/0a/a234cd-ac3a-4b53-aedc-3beebe457341/13215_kunitachi-shi_pref_2025_citygml_1_op.zip)は
HEAD **210,698,074 bytes**。候補9件のAPI fileSize合計378,160,849 bytesに対し、
LOD2掲載2件だけなら約85MBなので、全ZIPと残るLoD1ファイルは取得しなかった。
取得前の空き容量は約840GiBを確認した。容量不足ではなく必要性により選択取得とした。
CKAN掲載の別asset URLとP2のassetを同じbytesと仮定していない。
実GMLサイズはAPI fileSizeから+118 / -126 bytes異なる。API値は完全性hashではなく、
今回取得物自身のhashを使用した。全ZIP内メンバーとのbyte一致・CRCは未確認。

### Raw検証と互換性

既存[read_lod2](../../src/ouem/native/building/source_h_lod2.py)でファイルを読み、
6697、明示3D、有限座標、リング、対応LoD2表現・内部参照等の既存制約を検査した。
LoD2無しの除外数は2,429 / 3,133。この数は2ファイル全体の値でありAOI全体の欠損率ではない。
全2ファイル以外のCityGML構造、隣接市のファイル、全建物分母は実検証していない。

AOI判定は既存Source-Hの`map_xy` / `intersects`を使用し、
**6668→6677の水平2引数変換のみ**を行った。Hを変換・加減算・DEM吸着していない。
307棟の全頂点外接範囲は概ね
`[-35255.095,-33645.132,-34714.463,-33138.732]`で、約541×506mに集中する。
この矩形内のすべての建物がLOD2という意味ではない。

Raw profile検査の成功はConverter出力との対応確認ではない。
Source-H Nativeには実Converter GPKG・固定binary・plan・hash chainが別途必要。
既存`real_komae_source_h`は狛江2メンバー固定なので、国立GMLへそのまま置換できない。
旧Building経路も6697のRawを4979へラベル変更して取り込む経路ではない。
Native／Standard互換は**Raw段階で有望、全工程未検証**とする。

## 4. 東京都DEM実確認

公式PBFテンプレートは
`https://gic-tokyo.s3.ap-northeast-1.amazonaws.com/2023/dig/Vectortile/tama/grd50/{z}/{x}/{y}.pbf`。
AOIに重なるz14の`14537/6450`, `14537/6451`, `14538/6450`, `14538/6451`を取得。
GDAL MVT reader（既存Pyogrio）でEPSG:3857の索引を読み、6677へ変換した。
属性`MESH_NO`と`URL`から実配信先を得ており、狛江`09LD3451`は使っていない。
PDF索引ZIP14,585,621 bytesも保持したが、タイル選択の根拠は空間参照付きPBFである。

MVTの量子化境界を考慮してAOI+2mに触れる候補56タイルを取得し、実TIFFの
正面積交差で35タイルに絞って集計した。残る21は境界接触/周辺で、集計から除外。
ZIP合計**48,307,908 bytes**。各ZIPの指定名TIFFだけを読み、CRC・サイズ上限を確認した。
ZIP/展開TIFFの各hashはdownload receiptsに保持。

AOI実交差の35タイル:

```text
09LD0190 09LD0191 09LD0192 09LD0193 09LD0194
09LD1100 09LD1101 09LD1102 09LD1103 09LD1104
09LD1110 09LD1111 09LD1112 09LD1113 09LD1114
09LD1120 09LD1121 09LD1122 09LD1123 09LD1124
09LD1130 09LD1131 09LD1132 09LD1133 09LD1134
09LD1140 09LD1141 09LD1142 09LD1143 09LD1144
09LD1150 09LD1151 09LD1152 09LD1153 09LD1154
```

配信先は各索引の`URL`、形式は
`https://gic-tokyo.s3.ap-northeast-1.amazonaws.com/2023/dig/grd50/<tile>.zip`。
全35件で既存[inspect_dem](../../src/ouem/native/terrain/__init__.py)を実行。
EPSG:6677、800×600、0.5m、Float32、単バンドnorth-up、有限NoData
`1.701410009187828e38`、scale=1/offset=0を確認した。

AOIの**4,000×4,000=16,000,000セル**をnative grid上で集計し、被覆・有効とも100%。
NoData/未被覆0、重複被覆0。地盤の真値精度を確認した値ではない。
T1の高さは提供元宣言のT.P.で、水平EPSGから推測していない。
PLATEAUのTP宣言と名称が整合しても、測量epoch・基準改定・実現精度の一致は未検証。

個々のTIFFは現行Terrain Native/Standardの構造条件に適合する。
ただし既存取得CLIは狛江1タイルhash固定で使えず、今回は変更していない。
現行Standardizerはモザイクを作らず、Native登録やStandard化も実行していない。
2kmの単一地盤入力を作るには、値・格子・maskを保持する別の準備手順とprovenanceが必要。

## 5. Meta CHMv2実確認

既存[acquire.meta_chmv2](../../src/ouem/acquire/meta_chmv2.py)を変更せず実行:

```powershell
.venv/Scripts/python.exe -m ouem.acquire.meta_chmv2 `
  --study-area config/study_areas/kunitachi_2km.yaml `
  --raw-dir data/raw/canopy/meta_chmv2/kunitachi-20261030-01 `
  --work-dir data/work/kunitachi-source-preflight/20261030-01/chm `
  --max-tile-bytes 1073741824 --max-pixels 16000000
```

索引から選ばれた実タイルは**1330021122**。
元URLは`https://dataforgood-fb-data.s3.amazonaws.com/forests/v2/global/dinov3_global_chm_v2_ml3/chm/1330021122.tif`。
元COG **164,037,271 bytes**、索引58,856,501 bytes。17:35:11–17:45:28 JST、約617秒。
`COMPLETED`、`committed_code_identity_verified=true`、基準mainでの実行を記録。
転送待ちの診断でHEAD 200と先頭64KiBのRange 206も確認したが、全量の重複取得はしていない。

cropは**2,069列×2,078行、367,938 bytes、uint8、単バンド、EPSG:3857**。
元格子の約1.194328566956m/pixelを保持し、再投影・再サンプルしていない。
Web Mercator上の間隔は地上の等距離1m格子とは異なる。
scale=1/offset=0、unit tag=None、NoData tag=None、元maskを保持。
数値の意味はC2のHAG m宣言から判断し、タグ無しや0から推測していない。

AOIの辺を6677で25mごとに細分して3857へ変換し、cropの**セル中心がAOI内**かを判定。
外接crop全体をAOI統計の分母にしていない。

| AOI内native-centre集計 | 実測値 |
|---|---:|
| セル数 / 有効数 | 4,261,587 / 4,261,587 |
| mask欠損・非有限・負値 | 0 |
| 有効0m | 3,697,230（86.7571%） |
| 有効正値 | 564,357 |
| 最小 / 最大 | 0 / 24m |
| 平均 / 中央値 | 0.8537443915 / 0m |
| P05 / P95 | 0 / 7m |

有効0mは欠損ではなく、現地の樹冠不存在を独立に保証する値でもない。
画素の単純統計であり、投影歪み補正後の面積加重平均・測定された緑被率ではない。
CHM中心を6677に戻して0.5m DEMの所属セルを調べると、全4,261,587中心でDEMも有効。
高さ同士の加算・比較による鉛直基準の認定は行っていない。

現行Height Envelopeには、別途CHM意味のhash-bound evidence bridge・snapshot・
review、生成したStandard Terrainとmanifest、対象hashを明記した受入証拠が必要。
今回それらを架空作成しておらず、35 Raw DEMとcropだけでは生成条件は満たさない。
1mの2kmGridSpecは数値上4百万セルでPoC上限内だが、生成成功・全体性能は未検証。
**CHMv2 cropから直接Standard Canopyを生成できるとは扱わない。**

## 6. 重複・被覆図・AOI推奨

DEMはnative 0.5m格子で全面有効、CHMはnative中心判定で全面有効。
両方に共通して有効なCHM中心は4,261,587点。これが連続面・全将来格子での
同一被覆を数学的に保証するわけではない。307棟のLOD2位置はこのAOI内にある。
建物投影の面積を地域のデータ被覆率と見なさず、全建物LOD2率は未確認とする。

公式関連データ約18KBの行政界GeoJSONは**MultiLineString**であった。
既存shapeを6677へ変換し、snap/repairなしのpolygonizeで閉じた有効polygon 1件を得た。
AOI内面積2,652,433.59m²、市外1,347,566.41m²（33.6892%）。
国分寺市等の隣接市データは調べていないため、市外を「建物無し」と扱わない。

ローカル`coverage.geojson`はEPSG:6677、347 feature。
AOI、DEM tile矩形35件、307棟の**全頂点XY外接矩形**、LOD2全体外接矩形、
DEM/CHMのAOI支持範囲、行政界と市外部分を`kind`で区別できる。
建物外接矩形は正式footprint・建物網羅範囲ではない。
QGISへ通常のベクタとして読み込み、`kind`による分類表示が可能。
GeoJSONの再読取/CRS/feature数を確認したが、QGIS GUI表示は未検証。

選択肢は次のとおり。**設定は一切変更していない。**

1. 推奨: 2kmをデータ事前確認の基準として維持し、隣接市調査とLOD1/LOD2混在の
   許容をユーザーが判断する。LoD1 fallbackは現行Source-H profileの無断拡張になるため実装しない。
2. LOD2限定の小域試験なら候補矩形`[-35300,-33700,-34700,-33100]`（600m四方）を
   別途検討可能。ただし307棟の外接範囲を含むだけで、その内側のLOD2完全性は未確認。
   context/周辺遮蔽物の充足を保証しない。単純なAOI縮小だけで合格にはしない。

## 7. 来歴・保存先・未確認事項

以下はすべてGit除外領域。初回取得・失敗調査・再読取で既存狛江Runを使用/上書きしていない。

| ローカル保存先（repository相対） | 内容 |
|---|---|
| `data/work/kunitachi-source-preflight/20261030-01/` | API/出典snapshot、HEAD/取得receipts、索引PBF/PDF、各summary JSON、被覆GeoJSON |
| `data/raw/building/plateau_kunitachi/preflight-20261030-01/` | GML2件・metadata ZIP・download-receipts.json |
| `data/raw/terrain/tokyo_tama_dem_050m/kunitachi-preflight-20261030-01/` | 索引で選んだ56 ZIP/TIFFと各URL・hash・取得日時のdownload-receipts.json |
| `data/raw/canopy/meta_chmv2/kunitachi-20261030-01/` | 索引・元COG。今回国立用の新規取得 |
| work内`chm/` | 実cropとacquisition-record.json |

主要SHA-256:

| 対象 | SHA-256 |
|---|---|
| Study Area実作業コピー（開始/終了で不変） | `f10f7b8c7b875bcf583f145482fb27a4461593cac76860f1cac2905f630a806a` |
| PLATEAU API snapshot | `c1853b3abf29d66a28569418bac1f3bb1a624f4af8eefbbfd3605369d2836ab4` |
| 53394335 GML | `a8c291eb410b893861e978b20e2b85b64827a02c884e097801d6b4cda255e4b7` |
| 53394345 GML | `0fe3225e9bb275b84c2b8fae6713c4e19a5ef93b72770a2b73b5f541d20a04b6` |
| DEM56件receipts JSON | `047d6844f76d2b086f04379c81d5823e606ffefaf93b9d8e25b22a455819f381` |
| CHMv2元COG | `a82d9ad5b7fc7b6a96725c7e7e1f2497fb1e10999a31e8056aa68ba3e05f7d9d` |
| CHMv2 crop | `2355b33f4d14a728620ac7b9543c44cf85f0c7039c4efb6c426a61207d66982a` |
| CHMv2 acquisition record | `ddea23791505db046e42ef016d2759de308563e7ab7a15027b24f36f1dc9b4de` |
| coverage.geojson | `1349822fd64a5989821092c325545328bd744b65128c528fd2cfd6cc43db9a5e` |

DEM各タイルの個別hash/URLは上記receiptで追える。供給元を今回取得時点で固定する
記録であり、将来の同一URLが同一bytesとは保証しない。期限付きリダイレクトURLのqueryは
HEAD記録から除外し、公式の安定した入口URLを使用する。

検証環境: ordinary Windows OUEM venv Python3.11.9、NumPy2.4.6、Rasterio1.4.4、
GeoPandas1.2.0、Shapely2.2.0、PyProj3.7.2、Pyogrio0.13.0。
PDFの読取だけは既存bundled pypdfを使用し、OUEM/GIS環境へ導入していない。

失敗・訂正・限界:

- 通常環境のDNS失敗、Web/APIの一部403、PDF抽出exe不在、ZIP名表示のcp932エラーがあった。
  APIの別の公式入口、既存PDF読取環境、ASCII表示で確認し、資料取得と診断は完了した。
- 行政界を面だと思った初回診断は交差面積0を出したが、線だったため無効。
  `border-line-first-attempt.json`を保持し、閉じた線のpolygonizeによる値に訂正した。
- 初期の建物面投影は中庭・垂直面の退化を十分扱わないので面積やfootprintを採用しなかった。
  最終AOI判定は既存Source-H関数、表示は全頂点外接矩形を使用。Raw座標・H・リングは変更していない。
- 一時的な部分取得ファイルのサイズは通常sandboxと取得実環境で表示差があった。
  完了は実環境・moduleの最終record・最終bytes/hashで確認し、途中の表示を失敗扱いしていない。
- 新たな測量真値、全建物分母、他市LOD2、Converter/Native/Standard出力、QGIS GUI、
  2024以降の標高基準整合、科学的妥当性・Formal Acceptanceは未確認。

## 8. 関連テストと次工程

以下の既存テストをOUEM venvで実行:

```powershell
.venv/Scripts/python.exe -m pytest -q -ra tests/test_study_area.py tests/test_standard_terrain.py tests/test_source_h_xlink.py tests/test_source_h_ingestion.py tests/test_meta_chmv2_acquisition.py tests/test_tokyo_tama_dem_acquisition.py tests/test_height_envelope.py
```

**169 passed、123 warnings、263.48秒、失敗/skip 0**。
警告はRasterio/AffineのPendingDeprecationWarning。テスト内合成fixtureの検証であり、
国立市のStandard/Envelopeを生成した結果ではない。
新規本番コード・補助モジュールを追加せず、本報告と再読取用レシピのみとしたため、
全体pytestは再実行しない。既存設定・コードの不変性、相対リンクと`git diff --check`を確認。

次工程は(1)対象自治体/LoD方針の判断、(2)Source-Hの対象メンバー設定の別PR、
(3)DEMの値・grid/mask・来歴を保つ準備設計、(4)実際のStandard Terrain証拠と
CHM/DEM compatibility reviewを揃えてからEnvelope移行を別途判断する順が妥当。
現行[一般化監査](OUEM_Data_Pipeline_Generalization_Audit_v0.1.md)と
[B1](../status/B1_TECHNICAL_MILESTONE_CLOSEOUT.md) /
[B2](../status/B2_TECHNICAL_MILESTONE_CLOSEOUT.md)の境界を維持する。

## 9. 被覆判定の再現レシピ

取得は上記CLIと各receiptの公式URL・実hashを参照し、再試行は新規directoryへ行う。
既存local bytesがある場合、次のPythonをrepository rootのOUEM venvで実行すると
主要被覆数・LOD2数をネットワークなしで再計算できる。再取得時は今回のhashと比較し、
異なる版を黙って同一結果にしない。sourceを変更しない読取診断である。

```python
from pathlib import Path
import hashlib
import json
import numpy as np
import rasterio
from rasterio.features import geometry_mask
from rasterio.windows import from_bounds
from pyproj import Transformer
from shapely import segmentize
from shapely.geometry import box, mapping
from shapely.ops import transform, polygonize, unary_union
import geopandas as gpd
from ouem.study_area import load_study_area
from ouem.native.terrain import inspect_dem
from ouem.native.building.source_h_lod2 import read_lod2
from ouem.standardize.building.source_h_geometry import map_xy, intersects

work = Path('data/work/kunitachi-source-preflight/20261030-01')
dem_root = Path('data/raw/terrain/tokyo_tama_dem_050m/kunitachi-preflight-20261030-01')
bldg_root = Path('data/raw/building/plateau_kunitachi/preflight-20261030-01')
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
area = load_study_area('config/study_areas/kunitachi_2km.yaml')
assert area.epsg == 6677
x0, y0, x1, y1 = area.extent
aoi = box(*area.extent)
cover = np.zeros((round((y1-y0)/.5), round((x1-x0)/.5)), dtype='uint8')
valid = np.zeros_like(cover)
selected = []
for receipt in json.loads((dem_root/'download-receipts.json').read_text()):
    path = Path(receipt['path'])
    assert sha(path) == receipt['sha256']
    with rasterio.open(path) as src:
        overlap = box(*src.bounds).intersection(aoi)
        if overlap.area <= 0:
            continue
        metadata = inspect_dem(path)
        assert metadata['horizontal_crs'] == 'EPSG:6677'
        assert metadata['dtype'] == 'float32' and src.res == (.5, .5)
        assert src.scales == (1.0,) and src.offsets == (0.0,)
        win = from_bounds(*overlap.bounds, src.transform).round_offsets().round_lengths()
        data = src.read(1, window=win, masked=True)
        good = ~np.ma.getmaskarray(data) & np.isfinite(data.data)
        left, bottom, right, top = overlap.bounds
        row, col = round((y1-top)/.5), round((left-x0)/.5)
        slot = np.s_[row:row+data.shape[0], col:col+data.shape[1]]
        cover[slot] += 1
        valid[slot] += good
        selected.append(path.stem)
print('DEM', len(selected), int((cover > 0).sum()),
      int((valid > 0).sum()), 'duplicates', int((cover > 1).sum()))

acq = json.loads((work/'chm/acquisition-record.json').read_text())
crop = work/'chm/chmv2_aoi.tif'
assert acq['status'] == 'COMPLETED' and sha(crop) == acq['output']['sha256']
with rasterio.open(crop) as src:
    forward = Transformer.from_crs(6677, src.crs, always_xy=True)
    backward = Transformer.from_crs(src.crs, 6677, always_xy=True)
    polygon = transform(forward.transform, segmentize(aoi, 25))
    inside = geometry_mask([mapping(polygon)], src.shape, src.transform,
                           invert=True, all_touched=False)
    data = src.read(1, masked=True)
    good = inside & ~np.ma.getmaskarray(data) & np.isfinite(data.data) & (data.data >= 0)
    values = data.data[good]
    rows, cols = np.nonzero(inside)
    xs, ys = rasterio.transform.xy(src.transform, rows, cols)
    xs, ys = backward.transform(xs, ys)
    rr = np.floor((y1-np.asarray(ys))/.5).astype(int)
    cc = np.floor((np.asarray(xs)-x0)/.5).astype(int)
    supported = (rr >= 0) & (rr < valid.shape[0]) & (cc >= 0) & (cc < valid.shape[1])
    dem_good = np.zeros(len(rows), dtype=bool)
    dem_good[supported] = valid[rr[supported], cc[supported]] > 0
    print('CHM', int(inside.sum()), int(good.sum()), 'zero', int((values == 0).sum()),
          'min/max/mean/median', values.min(), values.max(), values.mean(), np.median(values))
    print('common DEM/CHM centres', int((dem_good & good[rows, cols]).sum()))

for receipt in json.loads((bldg_root/'download-receipts.json').read_text()):
    assert sha(receipt['path']) == receipt['sha256']
xy = Transformer.from_crs(6668, 6677, always_xy=True)
for path in sorted(bldg_root.glob('*.gml')):
    buildings, excluded = read_lod2([path])
    count = 0
    for faces in buildings.values():
        tree = ('GeometryCollection', tuple(('Polygon', face) for face in faces))
        count += bool(intersects(map_xy(tree, xy.transform), area.extent))
    print('LOD2', path.name, len(buildings), 'no-LOD2', len(excluded), 'AOI', count)
lines = unary_union(gpd.read_file(work/'municipality-border.geojson').to_crs(6677).geometry)
polygons = list(polygonize(lines))
assert len(polygons) == 1 and polygons[0].is_valid
print('AOI outside municipality m2', aoi.difference(polygons[0]).area)
```

今回このレシピをローカル再実行し、DEM 35 / 16,000,000有効、CHM 4,261,587有効、
共通中心4,261,587、LOD2 299+8、市外1,347,566.41m²を再確認した。
Shapely `ops.transform` のDeprecationWarningが出るが、依存・既存コードは変更していない。

## 10. Stage 4 自治体横断の取得準備

**2026-12-01 JST、基点 `19e9fa2f54be1e8444020faa5e80168ee27f7c8f`。** 候補Cの限定技術終了承認を受け、2 km級の実証を準備する。今回の取得は公式カタログ・行政界・メタデータとZIP索引の小さな照会に限定。CityGML本体、辞書ZIP、全市アーカイブの取得、モデル生成、B1/B2、正式受入は未実施。[Issue #240](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/240)

### 対象・処理域・報告域

基準の物理対象はEPSG:6677 `[-36000,-34700,-34000,-32700]`（2,000×2,000 m）。処理域候補は100 m外側の `[-36100,-34800,-33900,-32600]`（2,200×2,200 m）。公式の2025関連データの行政界線を閉合面へ変換し、EPSG:6677で矩形と交差させた。隙間・重複は数値丸めの範囲で0。市境は集計用で、建物・地盤・遮蔽をそこで切らない。隣接候補の日野市はどちらの処理候補にも正面積で交差しなかった。

| 自治体 | 基準対象内 m²（割合） | +100 m内 m² | 2025/spec 5.0 Buildingカタログ | 市全体ZIP HEAD bytes／辞書ZIP HEAD bytes |
| --- | ---: | ---: | --- | ---: |
| 国立 `13215` | 2,652,434（66.3108%） | 2,998,570 | [17件](https://api.plateauview.mlit.go.jp/datacatalog/citygml/13215?types=bldg) | 210,698,074／807,753 |
| 国分寺 `13214` | 1,196,651（29.9163%） | 1,567,930 | [21件](https://api.plateauview.mlit.go.jp/datacatalog/citygml/13214?types=bldg) | 259,057,249／807,753 |
| 府中 `13206` | 150,575（3.7644%） | 257,470 | [44件](https://api.plateauview.mlit.go.jp/datacatalog/citygml/13206?types=bldg) | 551,673,159／805,401 |
| 立川 `13202` | 340（0.0085%） | 16,030 | [40件](https://api.plateauview.mlit.go.jp/datacatalog/citygml/13202?types=bldg) | 790,468,377／742,486 |

まず基準矩形全体を評価候補とし、有効・支持不足・未確認のマスクを重ね、市別集計を追加する。+100 mは保存ラスタの被覆を確認できた**処理域候補**。Building全形状の支持を実データで確定してから最終処理域を決める。B1の真方位135°・高度35°では、仮の53～80層なら水平約76～114 mが目安。実際のNz、方位と格子軸、XY間隔、実観測点で太陽方向の出口距離を検証し、支持を満たす点の集計と不足点を明示する。B2の全方位には有限域の制約があり、100 mを十分条件にしない。隣接データが不足する場合に限り、市境と矩形端から100 m内側の約2.025 km²を診断候補として再レビューする。域外の未知は不在として扱わず、未知域を経由するB1を支持済みに数えない。B2は外部支持を確認できない有限域の参考値として扱う。

### PLATEAUの取得一覧と共有memberの根拠

公式一覧APIとG空間側metadataは上表の4市で**2025/spec 5.0**。製品メタデータはJGD2011の緯度・経度とT.P.のHを宣言し、対象member名は `6697`。実XMLのSRS・軸・Hは取得後に確認する。4市ともCKANは `license_id=plateau`。公開成果には自治体・データセット・版と加工を明記し、個別注記を確認する。[国立](https://www.geospatial.jp/ckan/dataset/plateau-13215-kunitachi-shi-2025) [国分寺](https://www.geospatial.jp/ckan/dataset/plateau-13214-kokubunji-shi-2025) [府中](https://www.geospatial.jp/ckan/dataset/plateau-13206-fuchu-shi-2025) [立川](https://www.geospatial.jp/ckan/dataset/plateau-13202-tachikawa-shi-2025) [配信API](https://docs.plateauview.mlit.go.jp/datasets/citygml/) [利用条件](https://www.mlit.go.jp/plateau/site-policy/)

3次メッシュの正面積交差を照合すると、基準・+100 mともに候補は**同じ9コード**。市別カタログを積むと18行あるが、該当する重複はHEADの弱いETagが一致し、4市の公式ZIP中央ディレクトリで同名memberの展開バイト数とCRC-32が一致した。ZIP索引だけをHTTP 206で読み、GML本文は未取得。API `fileSize` に差がある例として、`53394344`は国立31,346,190／立川30,474,794 bytesだが、ZIP索引は両方30,812,596 bytes・CRC `d6030d50`。キャッシュ済み`53394345`の実バイトも両市索引と一致し、保存Rawの`uro:city`は国分寺2,822件・国立319件。配布先の市名だけからデータを市境内と解釈しない。未取得7件の暗号学的同一性と建物の完全性は未確認。

| 優先 | メッシュ（国立配布の個別URL） | 矩形に正面積で交差する市のカタログ | API bytes | ZIP索引の展開 bytes／CRC-32 | LoD2件数（API、メッシュ全体） |
| --- | --- | --- | ---: | --- | ---: |
| 再利用 | `53394335` | 国立 | 43,329,893 | 43,330,011／`1b53e357` | 299 |
| 再利用 | `53394345` | 国立・国分寺 | 41,402,585 | 41,402,459／`b4fc7fef` | 8 |
| 1 | [53394336](https://assets.cms.plateau.reearth.io/assets/0a/a234cd-ac3a-4b53-aedc-3beebe457341/13215_kunitachi-shi_pref_2025_citygml_1_op/udx/bldg/53394336_bldg_6697_op.gml) | 国立・国分寺・府中 | 50,223,412 | 49,367,833／`661c15c3` | 0 |
| 1 | [53394325](https://assets.cms.plateau.reearth.io/assets/0a/a234cd-ac3a-4b53-aedc-3beebe457341/13215_kunitachi-shi_pref_2025_citygml_1_op/udx/bldg/53394325_bldg_6697_op.gml) | 国立 | 33,752,628 | 33,179,205／`4867020b` | 0 |
| 1 | [53394326](https://assets.cms.plateau.reearth.io/assets/0a/a234cd-ac3a-4b53-aedc-3beebe457341/13215_kunitachi-shi_pref_2025_citygml_1_op/udx/bldg/53394326_bldg_6697_op.gml) | 国立・府中 | 43,465,063 | 42,725,438／`830cf2dc` | 0 |
| 1 | [53394346](https://assets.cms.plateau.reearth.io/assets/0a/a234cd-ac3a-4b53-aedc-3beebe457341/13215_kunitachi-shi_pref_2025_citygml_1_op/udx/bldg/53394346_bldg_6697_op.gml) | 国分寺 | 50,258,434 | 49,403,686／`55d4bed3` | 0 |
| 2 | [53394334](https://assets.cms.plateau.reearth.io/assets/0a/a234cd-ac3a-4b53-aedc-3beebe457341/13215_kunitachi-shi_pref_2025_citygml_1_op/udx/bldg/53394334_bldg_6697_op.gml) | 国立 | 51,241,517 | 51,241,517／`70b39952` | 0 |
| 2 | [53394324](https://assets.cms.plateau.reearth.io/assets/0a/a234cd-ac3a-4b53-aedc-3beebe457341/13215_kunitachi-shi_pref_2025_citygml_1_op/udx/bldg/53394324_bldg_6697_op.gml) | 国立 | 33,141,127 | 32,578,203／`a92df06a` | 0 |
| 2 | [53394344](https://assets.cms.plateau.reearth.io/assets/0a/a234cd-ac3a-4b53-aedc-3beebe457341/13215_kunitachi-shi_pref_2025_citygml_1_op/udx/bldg/53394344_bldg_6697_op.gml) | 国立・国分寺・立川 | 31,346,190 | 30,812,596／`d6030d50` | 0 |

優先1は主な市境・大きな矩形交差を含む先行QA、優先2も全域実行に必要。未取得7件はAPI計 **293,428,371 bytes**、同じ7件のZIP索引の展開計 **289,308,478 bytes**。直接配信HEADに`Content-Length`が無いため、実転送量は未確認。市別の追加候補を別々に取得すると基準交差だけで13件・540,563,827 API bytes。推奨は国立配布を代表として7件を各1回取得し、受信時にSHA-256を固定し、ZIP索引の長さ・CRCと照合する方式。同名を推測で除外せず、相違時は配布の違いを調べる。全市ZIPは4市計1,811,896,859 bytes。国立ZIP単独は約211 MBと個別GMLより小さいが無関係な地物・保存済みmemberも含む。個別URLが使えない場合のレビュー候補として、既存ZIP selectorで必要memberだけ展開する方法を保持する。矩形の外のmemberから入る形状は未確認。完全形状の包絡と配布索引を見て、必要性が明確な周辺memberだけを追加選定する。

保存Raw 2件は§7のSHA-256と公式ZIP索引のCRCに一致。取得receipt `75834a2f29feb995058eff13181588771b6cffbf9ef3a7468adfc7560cbe3fa0` と、既存25件＋追加4件の公式辞書（計482,928 bytes、`data/work/m4-candidate-c-236/codelists/`、receipt `e048ecd4a7d01d81585e8589b4fb81cbda63aa280480d52758cb9a705ad00242`）を再利用できる。新7件の実`codeSpace`を調べ、既存辞書と対応しない参照があれば公式版の差分のみ取得候補にする。同名・同サイズのみで他配布の辞書を流用しない。元GMLの保存場所は§7。候補CのConsumer出力は旧範囲であり、選択集合が異なるmemberは必要な段階だけ再実行する。

### 保存Terrain・CHMの利用可能性

0.5 mの保存東京都多摩DEMは基準35枚・16,000,000セルの既存QA全有効。+100 mは保存56枚の格子窓を読み、19,360,000セルすべて有効・有限、矩形の隙間なしを確認した。取得receipt SHAは§7と同じ。Meta CHMv2の保存cropは基準矩形内のnative中心4,261,587点が有効。+100 mはcrop外に出るが保存元COG `1330021122` 内に入り、矩形内のnative中心5,156,531点の欠測・負値・非有限0。元COG、crop、取得記録は§7のSHAと一致。2 kmのモザイク、拡張crop、実エンジン中心のDEM/CHMサンプリングは未生成。整数エッジ、実セル中心、マスクと格子位置を最終領域で照合し、欠測時は停止して範囲を明示する。元DEMの継ぎ目3.668 m差の成因、T.P.の実現・時点、CHM推定地盤との一致は未解決。補正は加えない。

### 最小の次工程と実行見積り

1. **取得と適格性確認を一つの作業へ。** 7件を1回ずつ取得し、ZIP索引・来歴、実SRS/H、全ファイルのXML ID・参照、辞書、正式なmember別のLoD1/LoD2選択を照合。全対象の実形状支持、重複と越境、追加周辺memberの要否を確定する。市境では切らず、一棟一owner。共有ファイルは取得元・他配布索引の対応を保存して1回だけ入力する。異なるバイト列で同一ID、実体不明の跨member xref、根拠のない鉛直変換は停止対象。9件を同じ公式配布から束ねられれば、[同一releaseの現行結合](../../src/ouem/mixed_lod_members.py)を維持する。真正な別releaseが必須と確認された場合のみ、同じCRS/Hと意味を明示的に検証したrelease一覧、元配布＋member識別、ID・重複の明示チェックを別途レビューする。
2. **前提成立後にまとめて生成。** [モザイク](../../src/ouem/tama_dem_mosaic.py)と[由来付きTerrain](../../src/ouem/derived_tama_terrain.py)で0.5 m元値・マスク・逆引きを保ち、出力SHAの個別判断後に既存Envelopeへ接続する。候補Cで成立した[統合ランナー](../../src/ouem/mixed_lod_canopy_scene.py)と[保存シーンの評価](../../src/ouem/kunitachi_candidate_a_environment.py)を使用し、確定した域・証拠・入力ピンを設定化する。実形状・元標高値と建物Hの保存、受入とCR=0.60の用途限定根拠を保つ。新規契約は不要。GISは回転付き指標・マスクGeoTIFFと間引き外面PNGを基本にし、全占有PointZは任意とする。PointZを出さないシーンの評価ではモデル・segments・manifestだけを実際に照合する。形状支持・地盤・観測点・放射方向を初回処理で監査し、再実行の代わりに保存成果の再読込を使う。
3. **資源は取得後に見直す。** 候補Cは環境評価57.85秒、B2 37.02秒（2スレッド）、全体peak 872.4 MiB、統合＋GIS 85.4秒（統合peak未計測）。仮の53～80層のint8 1配列は4.00M列で212～320 MB、+100 mの4.84M列で257～387 MB。Current・対照・TREEの3配列だけで約0.64～0.96 GB／0.77～1.16 GB。float64の水平1面は32／38.7 MB。64-bit Pythonで各列に空listと参照を1つ持つだけでも概算256／310 MBで、実segments・auditコピー・JSON・GISは別。XY比例の目安ではbase／+100 mでsegments約0.32／0.39 GB、全PointZ約4.5／5.5 GB。候補Cと同じ非建物率ならB2は約61／74億方向、単純比例約8／10分。レイ長・早期終了・JITを含むため時間・ピークの保証はできない。今回のWindowsで空きディスク約810 GiB、物理RAM約27.7 GiB（調査時利用可能約15.3 GiB）。入力取得後に実Nz、占有・配列数と空き容量からCPU実行可否を決め、初回にpeakを記録する。制約が見つかったときだけ段階保存・メモリ削減を検討し、GVIの視線を途中で切る分割は同じ指標とみなさない。

候補Cの観測点は地盤上2.001～3.000 m。局所的な所有棟別平均の差、光学仮定、外部遮蔽物、B2有限域を引き継ぐ。今回の判断は実行準備であり、科学的妥当性・正式受入は `NOT_VERIFIED`、`terrain_integration_ready=false`。次にレビューする対象は、上表の7件、100 m処理域候補、追加memberおよび未知被覆が見つかった場合の扱い。

ローカル監査証拠は `data/work/m4-stage4-readiness-240/`。`catalogue-receipts.json` と `ancillary-receipts.json` に公式URL・取得日時・応答SHA、`zip-directory-receipts.json` に取得範囲・索引SHAとCRC、`member-heads.json` に各URL・ETag、`building-coverage.json` と `raster-readiness.json` に被覆・保存ラスタの診断を記録。元データと既存の実験出力を保持し、実行コード・契約に変更がないためローカルpytestは省略した。

## 11. Stage 4 入力準備の実行記録

2026-12-01 JST、Windows・OUEM venv Python 3.11.9、`ace654b44a4bab082f73ba6ff8bdba1ceb3e4f7f` を基点とする独立クローン。対象 `[-36000,-34700,-34000,-32700]` を維持し、`[-36100,-34800,-33900,-32600]` は**候補域の成果**として保存した。市境は報告と抽出にのみ使用。新規データと実行出力の保存基点は `data/work/m4-stage4-inputs-242/`。[Issue #242](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/242)

### Buildingの取得と9 memberの検証

取得した7件・289,308,478 bytesはすべて公式ZIP索引の展開サイズ・CRCに一致した。記録した取得元は§10の個別URL。`acquisition-receipt.json` SHA-256 `975cb4f7851527d1306e2f297611d26a031dbd1be87b064e3830603ae12ec00d` にURL、実日時、バイト数、CRC、SHAを保存。保存2件は元receiptを再利用（84,732,470 bytes）。追加辞書は実参照があった `LandSlideRiskAttribute_areaType.xml`（1,344 bytes、SHA `298368da7fa83e258f2e554cd0bac3b8b2565763c08e5ddbdbd56ff37ecc1529`）と `LandSlideRiskAttribute_description.xml`（1,042 bytes、SHA `dc98ff71d65ebd3e0ab85e6e35663d22cc659083d23843f920b83d1929e5339a`）のみ。既存29件はSHAを照合して保持。`codelist-receipt.json` SHA `8bb74251704984c8c76d8e4a261d846aef1144216056f91469875fc2b30730d2`。全市ZIP・別自治体の同名member・追加DEM/CHMは取得していない。

| member | 状態 | 受信／保存 bytes・CRC-32 | Raw SHA-256 | 全Raw／候補域／対象 | 候補域LoD2 |
| --- | --- | --- | --- | ---: | ---: |
| 53394324 | 新規 | 32,578,203・`a92df06a` | `4bb910626d18d2a9e5cebbab7bd4c1130add4328f4ebc7b5336ccdaf44c6d6a6` | 2,546／683／415 | 0 |
| 53394325 | 新規 | 33,179,205・`4867020b` | `309dec52e18f35bec8f114810511b90a054497ddb3f759757f9a6082c549b002` | 2,614／1,965／1,744 | 0 |
| 53394326 | 新規 | 42,725,438・`830cf2dc` | `cb84ceb9bb43b391662a543769e10fc35263f2ff0bfcad4045fd03b0ae50de9d` | 3,367／2,022／1,521 | 0 |
| 53394334 | 新規 | 51,241,517・`70b39952` | `55d514cbf7988b1a23776605442d5730f5826dbddd8b4d49c43a4b03d9a9b4e8` | 4,060／985／648 | 0 |
| 53394335 | 保存再利用 | 43,330,011・`1b53e357` | `a8c291eb410b893861e978b20e2b85b64827a02c884e097801d6b4cda255e4b7` | 2,728／2,728／2,728 | 299 |
| 53394336 | 新規 | 49,367,833・`661c15c3` | `0a6be84592f95d0060dc4483653e58613c1fe8f137d2bb6830ef0690fa2e3a98` | 3,837／2,996／2,651 | 0 |
| 53394344 | 新規 | 30,812,596・`d6030d50` | `56fe13c2a4d9bdf313af84e402af134279bde4260e6dc740fcf26b007635e890` | 2,431／542／338 | 0 |
| 53394345 | 保存再利用 | 41,402,459・`b4fc7fef` | `0fe3225e9bb275b84c2b8fae6713c4e19a5ef93b72770a2b73b5f541d20a04b6` | 3,141／1,945／1,517 | 8 |
| 53394346 | 新規 | 49,403,686・`55d4bed3` | `5380cbf94c798c4d87fb111054e05be225a59d9d6412d8bda3798c51a771c518` | 3,836／1,931／1,472 | 0 |

**全9 memberの独立Consumer PASS。** 全Raw 28,560件はID重複0。候補域15,797件（LoD1 15,490、LoD2 307）、対象13,034件（12,727／307）、背景候補2,763件。同一配布の既存結合で上記選択集合と15,797件の衝突なしの決定的な数値ID候補を確認した。選択は2025/spec 5.0配布で、実XMLのEPSG:6697 `(lat,lon,H)` と鉛直Hを検証。StandardはXYのみEPSG:6677へ変換。対象のRaw `uro:city` は国立8,339・国分寺4,064・府中626・立川5件。市コードは来歴の属性として保持し、所有や遮蔽を市境で分割しない。候補域の原形状の下端H 67.060～87.030 m、上端H 69.100～123.888 m、高さ差0.700～49.148 m。`measuredHeight` は15,751件（1.0～51.1 m）。実効地盤に対するエンジン高さは未計算。広域で選択集合が変わったため、2保存Rawも前回証拠を上書きせず、既存の固定 `nusamai 0.1.19` 経路で新しい範囲を検証した。

LoD2なしの7件では、固定Converterがexit 0で、地物テーブルを持たない空のGeoPackageを出力した。初回試行と証拠を保持した。Bridge・Native・独立Consumerは、**全RawからLoD2が0件と確認できる場合のみ**、正規のGeoPackageヘッダー・整合性を持ち、余計なテーブル／地物登録がない空出力を扱う。LoD1、有効LoD2、実ID、XYZ/H、辞書、受入の条件を維持した。停止した7件だけを修正版で別出力に処理し、属性参照を空分岐から外した後は保存StandardからConsumerのみ再開した。

### Terrain、CHM、Height Envelope

- 保存56 DEMから既存経路で作成した地盤は、EPSG:6677・4,400×4,400セル・0.5 m。全19,360,000有効、重複・欠測0、元値・マスク・元タイル逆引きを保存。標高66.731～88.072 m。0.5 m候補の19.36Mセルは既存Envelopeの16M上限を超えるため、**モザイク専用**の上限を20Mに設定した。Envelope自体の上限・位置・品質条件は従来どおり。逆引きTIFF SHA `670e1c570feaf0f242c40412d6f51e13050c338ba8e5c3a2c24527599a24338d`。[このTIFFと両manifestに限った個別受入](../acceptance/OUEM_A2_Derived_Terrain_Kunitachi_M4_2km_Context_20261201.md)
- 保存COG `1330021122` と保存索引を元バイトのまま使い、既存`--index`／`--tiles-dir`で新cropを一度生成した。crop SHA `d3ce932d4c2830eed3907f88b84dff320b8cace9f2624cd4c4e5868298ecaa01`、取得記録 SHA `5d76d7a5ba310bb8ad22bc90ab5a70d277380f0de7a6f7711f81c5d57741fe47`。モジュールSHAは基点mainと一致。新Study Areaの未追跡状態を取得記録に残しているため `committed_code_identity_verified=false`。記録は変更していない。
- 既存CLIでHeight Envelopeを一度生成。北上1 mで4,840,000有効、欠測・範囲外0、CHM有効ゼロ4,206,705。絶対上端66.740～109.174 m、下端66.740～95.974 m。独立した実セル中心の座標計算では2,200×2,200、軸0真方位約−0.233°、調整後XY間隔約1.000084 m、対象4,000,000点。実中心DEM・CHM・Envelopeの全4,840,000点に有効な入力があり、実中心で元CHM最近傍の正値633,245、有効ゼロ4,206,755。北上格子との差を保持する。T.P.は提供元宣言、HAGは推定値。CR=.60・オフセットなしの用途限定シナリオで、鉛直・現地精度は未検証。[Study Area](../../config/study_areas/kunitachi_m4_2km_context.yaml) [CHM根拠](../../config/canopy_evidence/kunitachi_m4_2km_context.json)

| 証拠 | SHA-256 |
| --- | --- |
| `envelope/height_envelope_manifest.json` | `2f9aa330981dd6f5d3b257f9b0e257b8a69a501bb185a2f17b7a9ed88f736c29` |
| `actual-grid.json` | `1a963d3615b5ef44c9fdde6a61c270c3f7dcbbee33aad63b69eb3cada8933f7c` |
| `building-selection.json` | `f61e30f91517c14aef824d5a53205b2d62faf886327717886af0f2daab744131` |
| `building-support.json` | `2cec73832b5080e8ae7b379f1fe8509028f55cd799cb253bd696bcc1b761a823` |
| `combined-building-receipt.json`（9 Consumer receiptのパス・SHA） | `a613bf47c52d8ca3cd5568fcc20098b7d8d1799013319e0f00a98f009c0f41ac` |

### 統合へ進む前の条件

**候補域は未確定（HOLD）。** 対象13,034件のうち13,033件は北上・実格子の両フットプリント内に収まる。対象境界越え293件のうち `53394344` の `bldg_20d15de5-9383-4b50-8155-4a0655c32f02` 1件は西端を16.860 m越える。全形状の範囲は約 `[-36116.86,-32717.72,-35995.11,-32636.27]`。背景候補2,763件のうち2,431件は両範囲で支持、327件は両範囲で不足、5件は北上のみで支持。経緯度へ変換した対象9件が補修前に無効で、既存の数値補修とセル影響の検証を統合時に要する。全体の所有・D0・Nzは未決定。

西側のみ18 m広げた `[-36118,-34800,-33900,-32600]` を最小レビュー候補とする。既存公式索引から新しい交差メッシュは見つからず、保存DEM56枚と元CHMの幾何被覆はある。外側100 mを含めた公式メッシュ照合でも追加候補は見つからなかったが、遠方・未取得memberからの流入の完全性は未検証。拡張案の実中心、追加窓マスク、選択集合と全対象の支持を確認してから確定する。背景だけの不足で処理域を再帰的に広げない。拡張後は同じ原本から必要なTerrain・CHM・Envelopeを新規作成し、出力に対応する受入記録を使う。今回の成果と受入を変更・転用しない。

実中心の元DEMは66.731～88.046 m、選択形状の最大屋根Hは123.888 m。元DEM最小から屋根・Envelope上端までの差に離散化を見込むと、実占有の目安は約60層。固定Voxelizerの一時容量には相対建物高、正規化DEM、相対樹冠上端が同じセルで加算される。各最大値を別々に足す保守上限は約123層で、実D0・Nzは所有別地盤と占有計算で確定する。4.84M列のint8は60～123層で約290～595 MB／配列、Current・対照・TREEの3配列で約0.87～1.79 GB。float64水平1面は38.7 MB、空listと参照だけで概算310 MB。重複するsegmentsのPythonオブジェクト・JSON再直列化・作業コピーは別。物理RAM約27.7 GiB、調査中利用可能約14.9 GiB、空きディスク約807 GiB。候補C環境peak 872.4 MiBは実測で、統合peakや2 km実時間は未計測。

次回は西端の変更を独立レビューし、確定域で入力を再束縛した後、一つのCPU格子で実行する。最小実装は、①候補固定の保存入力ピンを実行設定で受ける、②segmentの疎な保存とSHAによる再読込を使い、必要時だけAPIの格子表現に展開、③所有棟ごとの全格子走査と巨大JSONの複製をプロファイルし、必要なら同じ平均・順序を保持した集計に置換、④PointZを任意にし、未出力のGISをB1/B2の入力条件にしない。実軸でGeoTIFFを登録して指標・マスクと軽量3Dを主出力とする。B1の方向支持は最終Nz/D0／観測点で判定し、B2は外部未確認の有限域として報告。DEM継ぎ目、局所的な所有棟別平均、観測実高さと光学条件は候補Cの制限を引き継ぐ。

今回、実3Dボクセル、B1/B2、新領域の科学的妥当性・統合の正式受入は未実施。`terrain_integration_ready=false`。関連テストはTerrain・Envelope 50件PASS（Rasterio既存警告77件）、Building 84件PASS。全回帰は既存Windows／Ubuntu CI。

## 12. Stage 4 西側拡張と実格子での統合確認

2026-12-01 JST、`aa9646c7565f28a8d9572b1b656369a07b96b679`（PR #243マージ後）を基点とし、Windows OUEM venv、Python 3.11.9、固定VoxCity 1.7.0 CPUを使用。2 km対象域 `[-36000,-34700,-34000,-32700]`、西端を18 m広げた処理域 `[-36118,-34800,-33900,-32600]`。新規出力は `data/work/m4-stage4-final-244/`。行政界は評価抽出・集計に残す。[Issue #244](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/244)

### 入力と対象形状を確定

- 9件の既存Consumer receiptをSHAで束ね直した。対象13,034棟に増減なし。追加130棟はすべてLoD1の周辺棟（53394324で30、53394334で62、53394344で38）。追加130棟は、以前に全memberを照合したConverterの出力、元GML XYZ/H・属性、同一のXY変換から追加した。既存Standardの選択集合とreceiptsを変更せず、Converterは再実行していない。結果15,927棟、背景候補2,893棟。うち2,562棟の背景と全対象13,034棟が北上・実格子双方の支持内。西端の対象 `bldg_20d15de5-9383-4b50-8155-4a0655c32f02` も実格子内に収まった。これは水平フットプリントの判定。
- 保存56枚によるDerived TerrainはEPSG:6677、4,436×4,400・0.5 m、19,518,400セルすべて有効。既存QAで元値・マスクを保持し逆引きTIFFを保存。別途、拡張域の出力と両manifestだけに対応する個別受入を記録した。[拡張域Terrainの個別受入](../acceptance/OUEM_A2_Derived_Terrain_Kunitachi_M4_2km_Final_20261201.md)
- 保存COGと索引から新cropをオフライン生成し、面積を限定したCR=.60・オフセットなしのHAG加算でHeight Envelopeを生成した。北上1 mは4,879,600セル全有効、うちCHM有効ゼロ4,242,819。上端66.740～109.174 m、下端66.740～95.974 m。実格子2,200×2,218、軸0真方位約−0.233°、調整済みXY約1.000084 m。西帯39,600点を含む全実中心にDEM／CHM／Envelopeの有効値。中心座標で抽出した対象は4,000,003点。実中心の元CHM正値636,735、有効ゼロ4,242,865。Envelope経由で正の厚さがあるのは636,796点。北上と実格子の差を保持する。元DEMの継ぎ目、T.P.とHAGの現地整合は引き続き未検証。[実行設定](../../config/m4_stage4_final_scene.json) [CHM証拠](../../config/canopy_evidence/kunitachi_m4_2km_final.json)

| 証拠 | SHA-256 |
| --- | --- |
| `member-delta.json` | `e3b092ed883966691c9519369983dd32a49dd90e0d4bb86c68df1fbe595008da` |
| `readiness.json` | `f409694eee5b887175391774efa3c33f9090bfdd3df9a45589aa23d64075ae64` |
| `mosaic/terrain_source_tile.tif` | `d3a8724a1e7bb699a4ba86316dce2c1ba507657615b6b67be203df4d4b325aa0` |
| `chm/chmv2_aoi.tif` | `164080f917acab974361cbc075a4682fff201b5ea6a93ffed990802ae521ca14` |
| `chm/acquisition-record.json` | `cbdecbcbe9759c57c258e14ac292c56dcd9ffe8a144be1dd6d03c9abaa963a06` |
| `envelope/height_envelope_manifest.json` | `c414c4d903a52957614d515633c17e4a95663be8a42a29375f8c12d60abeb0cd` |

### 実装と資源

所有IDを安定ソートし、所有棟の元DEM標本順序を保って既存のfloat64平均・属性算定を適用する。VoxCity側の固定処理は変更しない。既存の疎な区間JSONを保ち、処理時の空セルリスト複製とJSON文字列全体の生成を削減。区間の順序・有限性・重複・所有セル支持を確認する。広域設定でPointZを省略し、統合成立時は保存モデル・区間と実格子の地盤／所有ID／TREE／ROIのGeoTIFF、表示用に間引いた側面付きPNGを作成する。旧来のPointZを出す入口は引き続き利用できる。

実行前の物理RAM 27.75 GiB、利用可能15.36 GiB、空き約807 GiB。前回の約60層／保守的な一時約123層を目安に、4.88M列のint8 1配列約293～600 MB、主要3配列約0.88～1.80 GBと見込んだ。Pythonオブジェクトと作業コピーには別容量が必要。`run_bound`はエンジンと検証、樹冠、出力の時間、プロセスpeakを記録する。関連pytestは74件PASS（13 warnings）。

### 実統合は高さ条件で停止（BLOCKED）

`python -B -m ouem.mixed_lod_canopy_scene --root . --configuration <checkout>/config/m4_stage4_final_scene.json --output <新規出力>` で一度実行。数値補修とそのセル判定を通過し、対象13,034棟と支持域内の周辺2,562棟をCPUの最初のラスタ化に投入した。実対象を削除せず、旧しきい値を保った。初期IDラスタの全棟所有確認を通過した後、所有セルの地盤から正の高さを導出できず、次の所有反復・3Dボクセル化へ進まなかった。終了コード1。基点確認と入力結合を含む停止までの実測225.98秒、プロセスpeak 2,120,425,472 bytes（1.97 GiB）。メモリ不足は観測されなかった。3D・樹冠・GISを含む全工程の実測ではない。

停止値に一致するのは `53394336` の対象LoD1 `bldg_83ef12a8-8044-4e5e-870f-870ae08bd8f4`。元形状の下端H 81.700 m、上端H 82.900 m、保存属性 `measuredHeight` 1.4 m。実セル52個の標高範囲81.270～83.391 m、平均82.909596 m、屋根H−平均地盤は **−0.009596 m**。局所診断で初回の0.3占有判定と所有順を再現し、該当セルで競合0、元DEMタイル `09LD1124` 一枚だった。所有棟の地盤平均値・配置を保ったまま正の押出し高さが成立する根拠は得られていない。元データの時点、地盤の意味・現地精度、追加の高さ不成立の有無は未検証。形状・標高・丸め・しきい値は変更していない。提出コードでは同じエラーにsource ID、owner ID、セル数も含める。

`integrated/failure.json`（SHA `00bab3f54c9877a6608d95f1c59f4ccf7cf1f832ac159e860a36060b6588629b`）を保持し、完成manifest・NPZ・占有PointZは存在しない。局所の元データから作った診断成果は `ground-stop-diagnostic.json`（SHA `d1f82ad15be302c6983ec55f3a01c80a3e1ee2c7ef83b97bdc1b5dddcbac676a`）、`ground-stop-footprint.geojson`、`ground-stop-dem.tif`、`ground-stop-preview.png`（SHA `23fc371bb5ccfb1d7c8c70c70cfa06ee38e7890766042d42c8ddab1c04b02361`）。3D図は元LoD1面と地盤の照合用。`integration-code.json` は実行時の関連モジュールSHAを記録。最終の地盤診断とラスター出力の該当pytestは14件PASS（12 warnings）。

次は該当棟のPLATEAUと保存DEMの由来・時点・地盤の意味をレビューし、同じ根拠で他の対象にも適用できる処理可否を判断する。適格性を確認できない間は統合を保留する。統合成立後のB1/B2は保存実格子、観測点XYZ、太陽方向支持、市別の報告マスクを読み、PointZの存在に依存させない。B2の外部支持は未確認で、候補域の100 mを十分とみなさない。B1/B2実行、科学的妥当性、統合正式受入は未実施。`terrain_integration_ready=false`。

## 13. Stage 4 建物と地盤の全棟高さ診断

[Issue #246](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/246) の範囲で、#245マージ後の `625fb26c5d884b0cf82c6c30593291c9fb729141` を基点にGEEKOM-A6（Windows、OUEM venv Python 3.11.9）で実施した。VoxCity 1.7.0 `fa212656305328a9a657973bae26f352bfe813bc` のインストール済み来歴とソースRECORDの136件を照合した。基準は[最終領域設定](../../config/m4_stage4_final_scene.json)。Readiness・Envelope manifest・受入済みTerrainのSHAは順に `f409694eee5b887175391774efa3c33f9090bfdd3df9a45589aa23d64075ae64`、`c414c4d903a52957614d515633c17e4a95663be8a42a29375f8c12d60abeb0cd`、`d13370d21ed1d028d80c76fd1e616f267b04b0d0960f4aba08865d4fb2dc54e2`。参照入力のSHAは前後一致した。

既存の全形状・Adapter補修・実セル中心・所有順を使用し、初期高さ1 mで公開Building rasterizerを1回実行した。実格子は2,200×2,218、対象内4,000,003中心。15,927候補から全対象13,034棟と完全支持の周辺2,562棟の初回所有IDが得られた。既存の支持判定で周辺331棟は格子外にまたがる。所有1,677,137セルのうち複数寄与1,055セル・281棟。898棟の所有セルは複数DEMタイルにまたがる。集計は各棟が実際に所有するセルのみを使う。所有セル平均 `math.fsum / count` とfloat64 `np.mean` の差は全棟で0 m。初回所有は高さに依存する安定化後の所有と区別する。

| 初回所有の集団 | 棟数 | 屋根−平均 ≤0 m | 正だが空区間候補 | 屋根−平均 <1 m | 下端と平均の絶対差 >3 m | 所有セルDEM幅 >3 m | 計測高さ欠測 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 全体 | 15,596 | 1 | 2 | 12 | 4 | 40 | 46 |
| 対象 | 13,034 | 1 | 1 | 9 | 4 | 38 | 39 |
| 周辺 | 2,562 | 0 | 1 | 3 | 0 | 2 | 7 |
| LoD1 | 15,289 | 1 | 2 | 12 | 4 | 38 | 46 |
| LoD2 | 307 | 0 | 0 | 0 | 0 | 2 | 0 |

正の高さで空区間となる2棟は両方とも0.5 m未満。既存の `int(float(high)+0.5)` では0.5 mは1層になり、その直前のfloat64値も加算後に1へ丸まる。正・非正、厳密な0.5 m未満と整数化の判定は別に保持した。主な4フラグ（非正・正の空区間・下端差・DEM幅）のいずれかは43棟。下端差とDEM幅の重複は3棟、正の空区間とDEM幅の重複は1棟。43棟中8棟は複数タイル、2棟は複数寄与セルを持つ。Rawの計測高さ `-9999.0` 46件を欠測として維持し、有効な計測高さ・元形状の上下端差に非正値はなかった。

| 超過幅 (m) | ⎮建物下端−所有平均⎮ | 所有セルDEMの最大−最小 | 所有セルDEMと平均の最大絶対差 |
|---:|---:|---:|---:|
| 0.5 | 952 | 2,460 | 952 |
| 1 | 248 | 570 | 236 |
| 2 | 51 | 114 | 64 |
| 3 | 4 | 40 | 18 |
| 5 | 0 | 6 | 2 |

下端−平均の中央値は−0.141 m、最小−3.565 m、最大+0.316 m。絶対差3 m超の4棟は全て下端が平均より低い。DEM幅の中央値は0.279 m、95百分位0.864 m、最大7.311 m。ここでの下端差3 mは既存Building検査の比較であり、Candidate Cのセル単位の地盤差とは対象が異なる。

**分布と代表例。** 43棟のうち `53394336` に24/2,944棟、`53394345` に12/1,884棟。行政コードでは13214に30/5,205棟、13215に13/9,319棟。タイル別では `09LD1124` が17/527棟で最多。タイル集計では、境界をまたぐ建物がそれぞれのタイルに現れる。空区間3棟、下端差3 m超4棟、DEM幅最大・正の下端差最大・代表的なLoD1各1棟について、所有セルの値を保存済み元0.5 mタイルから再サンプルして全点で一致を確認した。元タイルは取得receiptのSHAと一致。表の平面は所有セルDEMに対する最小二乗の説明率で、現地での原因は未確定。

| 代表例（source ID先頭8文字） | 所有セル | 下端−平均 (m) | 屋根−平均 (m) | DEM幅 (m) | 平面 R²、位置情報 |
|---|---:|---:|---:|---:|---|
| 83ef12a8、既知の停止棟 | 52 | −1.210 | −0.009596 | 2.121 | 0.25、09LD1124、競合なし |
| 60583c92、対象の正の空区間 | 891 | −1.575 | +0.325 | 3.078 | 0.11、09LD1151、競合なし |
| d154b854、周辺の正の空区間 | 6 | −0.296 | +0.404 | 0.249 | 0.67、09LD1059、競合なし。6点のみ |
| 37486be8、下端差最大 | 75 | −3.565 | +7.235 | 5.771 | 0.57、09LD1124、競合なし |
| 30a8b88c、大面積で下端差大 | 1,521 | −3.077 | +13.023 | 3.911 | 0.05、09LD1103、平面で説明できる変動は小さい |
| f6d51b18、DEM幅最大のLoD2 | 1,773 | −1.082 | +14.481 | 7.311 | 0.30、2タイル、競合5セル |
| eebe990d、DEM幅が中央値に近い棟 | 110 | −0.196 | +6.304 | 0.279 | 0.30、単一タイル、競合なし |

停止棟の元下端81.700 m・元上端82.900 m・計測高さ1.4 m、DEM 81.270～83.391 m、平均 **82.90959607637845 m** は§12と一致した。この棟ではタイル継ぎ目と所有競合は検出されなかった。局所地形、地盤定義、計測時期・測量差の寄与は分離できていない。広いDEM幅は傾斜の証明にならない。

**同じ所有地盤での比較。** Gを所有平均、T・Bを元形状の上端・下端H、Mを利用可能な `measuredHeight` とする。後二案の絶対上端は G＋相対高さ。空区間候補には非正を含む。通常群は現行計算で空区間にならず、かつ下端差が3 m以内。ここでは配置方式を選定していない。

| 診断に使った相対高さ | 適用棟 | p05 / 中央 / p95 (m) | 非正 / 空区間 | 絶対上端移動 p05 / 中央 / p95 (m) | ⎮移動⎮ >0.5 m（うち通常群） |
|---|---:|---|---:|---|---:|
| T−G、元上端Hを保持 | 15,596 | 2.835 / 6.318 / 9.262 | 1 / 3 | 0 / 0 / 0 | 0 |
| T−B、元形状の上下端差 | 15,596 | 3.000 / 6.500 / 9.500 | 0 / 0 | +0.029 / +0.141 / +0.556 | 952（946） |
| M、計測高さ | 15,550 | 3.400 / 7.500 / 10.955 | 0 / 0 | +0.261 / +1.106 / +2.834 | 13,328（13,321） |

元形状上下端差による上端移動は −0.316～+3.565 m、計測高さでは −9.084～+21.329 m。0.5 m超の内訳は元形状差がLoD1 938・LoD2 14棟、計測高さがLoD1 13,304・LoD2 24棟。LoD2の形状全体の上下端差からは、局所的な接地面・屋根面の対応や空洞を復元できない。三方式を比較したのは数値上の高さと上端移動までで、3D占有・影・視線への影響は評価していない。

**出典・制約。** 保存PLATEAUメタデータXMLの参照座標系は `JGD2011, TP / (B, L), H`。LoD1は都市計画基本図を航空写真測量点群の代表高さ（中央値）で押し出し、LoD2は航空写真・航空レーザー測量成果を用いた形状図化と記載。メタデータは建築物属性の計測高さに航空写真測量成果を使用したと記載する。国交省手順書では計測高さは地上の最低点から最高点までの計測値で、代表値によるLoD1押出しの高さとは一致しない場合があると説明する。2026-03-13等のメタデータ日付や2025年版表示は個々の建物の計測・撮影日を特定しない。品質記述は製品全体の範囲であり、個別形状の精度・更新時点は未確認。[製品仕様 第5.0版 §4.2.1](https://www.mlit.go.jp/plateau/file/libraries/doc/plateau_doc_0001_ver05.pdf#page=33) [LoD1作業手順](https://www.mlit.go.jp/plateaudocument02/tocC/tocC_03/tocC_03_01/tocC_03_01_02/) [計測高さの定義](https://www.mlit.go.jp/plateaudocument02/tocC/tocC_03/tocC_03_02/tocC_03_02_03/)

東京都多摩DEMは航空レーザ測量由来のground区分の0.50 mグリッド。東京都の保存カタログはJGD2011平面直角IX系・東京湾平均海面（T.P.）を宣言し、配信側はクリーニング後も外れ値があり得ると記載。取得receiptの日付と2023配信prefixから各タイルの測量時点を推定していない。PLATEAUとDEMの個々の測量日、鉛直基準の実現・改定、建物下の裸地グリッドの具体的な補間と精度は未確認。保存メタデータと元タイルの照合証拠は `supporting_diagnostics.json` に記録した。[東京都カタログ](https://catalog.data.metro.tokyo.lg.jp/api/3/action/package_show?id=t000029d0000000020) [多摩データ配信情報](https://www.geospatial.jp/ckan/dataset/tokyopc-tama-2023)

**保存と追試。** OUEM venvから、保存成果を持つリポジトリルートを指定して実行する。既存の出力を再利用して比較できる。新しい診断を実行するときは未使用の出力先を指定する。

```powershell
.venv/Scripts/python.exe -B -m ouem.stage4_ground_diagnostic --root . --configuration config/m4_stage4_final_scene.json --output data/work/m4-stage4-ground-new
```

[診断入口](../../src/ouem/stage4_ground_diagnostic.py)の実行時間は248.9秒（初回ラスタ201.6秒）、ピーク作業セットは2.10 GB。NPZの全配列を再読込し一致を確認。CSVを再読込して所有ID別のセル数をNPZと突き合わせ、GeoPackageはEPSG:6677と全点の座標・source IDを再読込で照合した。成果はGit管理外の `data/work/m4-stage4-ground-246/`。

| 保存物 | SHA-256 |
|---|---|
| `initial_ownership.npz` 所有ID、原DEM、実中心、対象マスク、寄与数、元タイルコード | `50c57cd4a4d403e2b98b06f3c0507316225880b3026b880a4fdb7afc1621d680` |
| `owners.csv` 全棟の診断・source ID対応 | `1059478981b3d88ad9ab867cdefe328733ec3386e150198b11a10dc7ad09405b` |
| `owner_centroids.gpkg` 形状重心の点（EPSG:6677） | `c95003ae1da735d29c6a93f58897beb2fbad137c723dd64d1b2940405a64ffcb` |
| `anomaly_map.png` | `7356b4db40627aed51d73f209b8a8f5bb1096ec13051beb10a8868ada22c2989` |
| `manifest.json` | `1ba5f03473845ab7c6eab632b617a99dfde6599e51c4ed04070400220161e94a` |
| `supporting_diagnostics.json` 元DEM突合、代表例、メッシュ・タイル・市別集計 | `7bac859840d7898d203dd19305add100f860f110d0660ea66032c61bb31db410` |

診断・共有経路の関連pytestは44件PASS、既存のAffine演算子に関するPendingDeprecationWarningが12件。配置方式のレビューでは絶対上端保持と相対高さの意味、傾斜地と平均地盤、地盤下・浮き・競合、日射や視線で未確定占有を扱う方法を検討する。保存した初回格子を比較に再利用できる。Stage 4の3D統合は **BLOCKED**、`terrain_integration_ready=false`、`scientific_validation=NOT_VERIFIED`、`formal_acceptance=NOT_VERIFIED`。
