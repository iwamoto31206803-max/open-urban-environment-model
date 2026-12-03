# R2初回限定実証 — 国立96 mのCHMv2樹冠配置

**HAGでの配置・二つのシナリオの保存復元まで成立。実データB1/B2は地盤基準の判断待ちでBLOCKED。** [Issue #257](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/257)の範囲で、基準main `7acd9528c93c1ca54488a56c5792473851f08214`、GEEKOM-A6上で実行した。CHM由来の推定・技術結果。科学的妥当性、正式Acceptance、派生成果の個別利用許諾は未判定。[第2世代設計 §3–5](../OUEM_Concept_Architecture_v0.5.md#3-canopy-envelope) [R1総合終了記録](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/255#issuecomment-7393614406)

## 対象と入力

- **国立周辺96 mを採用。** [保存R1](R1_CITYGML_BASE_CITY_20261203.md)のLoD1／元TIN／土地利用、1 m、EPSG:6677対象範囲 `[-34329,-33717,-34233,-33621]`、南から北への行順。9,216実3Dセル中心でCHMv2のPRESENT 930、ABSENT 8,286、UNKNOWN 0、BUILDING 4,429列。そのうちCHM正値との重なりは301列。原典のEPSG:3857上で対象を囲む10,506画素の窓にもマスク・欠損・負値なし。旧国立cropの外に出た中心は0。別候補の[狛江R1](R1_CITYGML_LOD2_KOMAE_20261204.md)は旧狛江cropから全14,400中心が外れる。保存原典タイルで1,788正値／12,612ゼロ／未知0を確認し、国立を先行した。狛江は入力・容量の予備照合まで。
- 原典はMeta／WRIの `dinov3_global_chm_v2_ml3`、quadkey `1330021122`。CHMv2は光学画像から推定した整数mの樹冠上端HAG。明示的マスクを読み、変換後の実中心が入る画素をnearestで取得。独立生態観測を伴わないモデル上の存在判定として有効H>0をPRESENT、H=0をABSENT、マスク・NoData・負値・非有限・対象外をUNKNOWNとした。高さの有効性はHAGと絶対Zで個別に保持した。CR=.60は継承した実験値。旧 [Height Envelope](../CHM_Height_Envelope_PoC_v0.1.md)のサンプリングを再利用し、[Canopy案 §14](../OUEM_Standard_Canopy_v0.1_Draft.md#14-roadmap-m1-raster-first-canopy-and-optional-geometry-exports-current-proposal-2026-11-14)のモデル上の意味を参照した。[公開レジストリ](https://registry.opendata.aws/dataforgood-fb-forestsv2/) [配布元の仕様](https://github.com/facebookresearch/dinov3/blob/main/notebooks/chmv2_dataset_exploration.ipynb)
- 入力画像は、公式日付GeoJSONを全実中心に重ねて全9,216点が各1回 **2020-02-09** に該当。保存タイルの2026-01-27 Last-Modifiedや2026-10-30取得日とは異なる。PLATEAUは2025配布、TIN作成日2024-03-15、撮影・測量時点と時点差の影響は未確定。AWSレジストリと査読版論文はCHMv2データをCC BY 4.0と記載する。今回の追加取得は公開日付GeoJSON 1点（10,085,823 bytes）。[公式日付データ](https://dataforgood-fb-data.s3.amazonaws.com/forests/v2/global/dinov3_global_chm_v2_ml3/metadata/1330021122.geojson) [査読版論文](https://pmc.ncbi.nlm.nih.gov/articles/PMC13774449/) [PLATEAU利用条件](https://www.mlit.go.jp/plateau/site-policy/)

| 証拠 | SHA-256 |
| --- | --- |
| R1 `run-b/model.h5` | `451685de4668fcff59c6745363ed0dea1dd306f87bffc91cf23b6ed2ab69985c` |
| R1限定TINのGML | `66e51a31bc05a00926356d6821bdc79217f667b375ed79b1d91d532b2d9f409a` |
| 保存CHMv2原典 | `a82d9ad5b7fc7b6a96725c7e7e1f2497fb1e10999a31e8056aa68ba3e05f7d9d` |
| CHMv2取得記録 | `ddea23791505db046e42ef016d2759de308563e7ab7a15027b24f36f1dc9b4de` |
| 公式日付GeoJSON | `63300e54088ff2a0d62a498d344b263630922abf51af79f061ed1d8785962baa` |

## 配置と判断材料

1. HDF5を読んでR1の実3D中心、`voxel_min_z=70.66 m`、空のmesh植生マスクを復元した。既存P1環境の[固定reapply_canopy](https://github.com/kunifujiwara/VoxCityGML/blob/19628c033b1cbbbdee80fe781f516672765d1eee/voxcitygml/reapply.py)に、保存格子と同じshape・同じsouth-upの上下端HAG（`H`と`H×(1−CR)`）をコピーしたCityに渡す。各列の座面は最終地盤占有（GROUNDまたは地表コード）の上面。地盤占有がない列は固定APIのDEMフォールバック対象だが、正値列への適用は0。APIは相対上下端を最近接層境界に丸め、半開区間のAIRだけをTREEに書く。
2. 連続地盤候補は同じ実3D中心で元PLATEAU TIN三角形の内挿値を使用した。EPSG:6697のR1のT.P.参照上で、TIN＋HAGを両端の絶対Zとした。比べる際は同じ格子底面に対し絶対Zの最近接層境界を取って固定ベースのAIRと重なる期待位置のみを計数した。元TIN候補のシナリオは生成していない。補間済みR1 DEM・最終地盤占有上面・格子底面を個別に保存した。
3. HAGと元TINの要求はともに19層。R1の21層（上端91.66 m）に収まり、切断・拡張・原点変更は0。HAG候補は2,396 voxel相当のうち建物競合479、AIRに1,917 TREE（653列）。正値でTREEのない277列は建物との競合で全て埋まり、量子化だけで空になる列は0。CHM H=1 mは300列あり、閾値による除外はない。元TIN候補ではAIR該当1,914、非AIR競合463（うちBUILDING 441）。
4. HAGの座面−元TINは全正値列で **−2.762〜+1.130 m**、非建物の正値列でも中央値 **+0.448 m**、最大+1.130 m。補間DEM−元TINは正値列で−0.455〜+0.400 m。HAG配置の丸め済み下端−TIN連続下端は−3.162〜+1.500 m。両方式が要求するAIR内の位置は **587 voxel／396列** で異なり、非建物359列、中央48 m候補ROI内73列。区間・空き位置を全配列で照合し、別の手計算で例えばrow 5 col 5（H=8 m、TIN 72.892 m）を確認した。HAGのTREE層は0始まり6–10、元TIN候補は5–9。row 37 col 43（H=1 m）では座面がTINより2.762 m低く、HAG層10はBUILDINGだった。
5. CurrentのTREEを全てAIRに戻すとNo-Canopyと完全一致。No-Canopyの再保存HDF5は元ファイルとSHAが異なり、読戻した占有は完全一致。地盤占有、補間DEM、建物・IDと区間、土地被覆、格子中心・原点・空の植生マスクは一致。固定B1とgeneric B2の観測点選択をソース照合し、既存の独立診断で両シナリオの実XYZ・採否が一致（4,787有効／4,429除外）。CurrentはAIR起点4,610／TREE起点177、No-Canopyは4,787 AIR。元TIN候補は同じXYZでTREE起点197となり、**110点**の起点クラスが変わる。観測点中心は元TIN+1.058〜2.914 m。旧M2と同様に、要求高1.5 mは地表クラスからの格子内基準である。[旧M2の観測点方針](../status/M2_LIMITED_TECHNICAL_EXIT_CLOSEOUT.md#観測点の報告方針)

**オーナー判断。** ① 最終占有上面を使うHAG維持を限定モデルの条件として承認すれば、公開APIの現状でB1/B2へ進める。占有上面の量子化・建物優先と起点クラス変化を含む。② 元TINベースの絶対Z維持を採るなら、保存地盤・HAG原値・鉛直原点を保ったまま絶対Zを指定できる配置接続と、その追加検証が必要。現行の `reapply_canopy` はHAGを受け取る。③ どちらも現地妥当性の根拠が不足する場合、地盤・樹冠の独立参照を先に比較する。差分が観測点と評価域に及ぶため、今回どちらの配置でも実データB1/B2を実行していない。

## 評価領域と支持

R1の読込余白20 mは、保存96 mモデルの外に占有を供給しない。評価候補は格子の中央 `[24:72,24:72]`、有効1,078点。B1固定人工太陽（方位135°、高度35°、DNI 800 W/m²、k=.6／LAD=1、屋上除外、要求高1.5 m）について、上流の回転補正を使った方向で、既知の上端90.66 mに届く前に側面を抜け得る点は全域889／4,787、中央候補0／1,078。モデル外により高い遮蔽物がある場合の十分性は未評価。

B2は固定generic CPU weighted first-TREE（k=.5／LAD=1、120×20、等重み、仰角−30°〜+30°、屋上除外、要求高1.5 m）。遮蔽物に当たらないとした直線の箱出口だけを数えると、中央候補でも **1,016,518／2,587,200（39.3%）** が上下端より先に側面へ到達。|仰角|≤2°の258,720方向・観測点組はすべて側面へ到達可能。これは実際のヒット・退出数ではなく、外部を未支持とみる根拠。現時点では有限モデル内の指標に限定し得る候補ROIであり、外部支持のあるB2域は確定していない。日射低減、B2の有効ゼロ対照、評価値とそのGeoTIFFはBLOCKED。

## 再現と保存

GEEKOM-A6のWindows、本件範囲で指定の既存P1環境。Python 3.11.9、Numba 0.68.1、NumPy 2.4.6、Rasterio 1.4.4、PyProj 3.7.2、VoxCity 1.7.0 `fa212656305328a9a657973bae26f352bfe813bc`、VoxCityGML 0.3.0 `19628c033b1cbbbdee80fe781f516672765d1eee`。既存のインストール来歴と、保存ソースとインストール済みの樹冠・voxelizerモジュールのバイト一致を確認。MeshLibなしの上流警告が出た。mesh再生成は呼んでいない。入力を前後にSHA照合した。

```powershell
$env:PYTHONPATH = 'src'
$env:NUMBA_NUM_THREADS = '2'
$env:NUMBA_CACHE_DIR = "$PWD/data/work/r2-257-cache"
$env:MPLBACKEND = 'Agg'
$p1 = 'C:/dev/ouem-voxcitygml-p1/Scripts/python.exe'
$base = 'data/work/r1-253/run-b'
$receipt = 'data/work/kunitachi-source-preflight/20261030-01/chm/acquisition-record.json'
$out = 'data/work/r2-257-new-run'
& $p1 -B -m ouem.r2_canopy_trial trial $base $receipt $out
& $p1 -B -m ouem.r2_canopy_trial read "$base/model.h5" $out "$out/readback.json"
```

[実験入口](../../src/ouem/r2_canopy_trial.py)は単一の記録済みCHMv2タイルと保存R1モデルを対象とし、未知や地盤参照の不足時は解析用AIRへ置換しない。結果は `data/work/r2-257-kunitachi-c/`（前回 `-b/`）。`diagnostics.npz`に実座標、HAG／TIN絶対Z・有効性、地盤、層区間、観測点、箱の側面診断を保存。日付の照合には公式GeoJSONの図形とNPZのWGS84 `lon,lat` 全点の交差判定を使った。 `section.png` はCHM分布、建物、候補ROI、TREE差とrow 5の断面。10枚の診断GeoTIFFはEPSG:6677、南から北への保存行順を反転し、全実中心に合わせた表示affine（最大残差1.91 µm）を使用、値の再標本化なし。データ・CRS・affine・NoDataマスクをファイルから再読込して一致した。

反復でHDF5、NPZ、診断GeoTIFF、断面PNGはSHA一致。別プロセスで全成果ハッシュと両HDF5の占有・実XY・観測点kを再照合した。`-c` の試行は入口のエンジンimport後から2.40秒、プロセスピーク作業セット309,571,584 bytes。生成物と入力の全SHAは `report.json`／`input_report.json` に保存。

| 主な成果 | SHA-256 |
| --- | --- |
| `current.h5` | `6a9145686dd99ba0352780352d7e25c8bf895824cbbc5885471b0a2a08a18b40` |
| `no_canopy.h5` | `f152c396ff4363ed3149b6a1ae1ba7adf2d0a620930ec7c6705a73bdd19664c0` |
| `diagnostics.npz` | `c4f7014b7e199b4c47085b85658edf47f950ab751b8c48a11ee32b5e7bc88570` |
| `section.png` | `d2ce3703e754e104416981b49fecb3a7a93b4f3fe7bbd0148ffe10f6e75c7fb0` |
| `readback.json` | `a41834dce44c287eb1f23fded61db87a9639f5c2cd7d1388204a54e0b958a733` |
