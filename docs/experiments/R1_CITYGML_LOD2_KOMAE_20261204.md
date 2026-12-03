# R1 LoD2追加実証 — 狛江120 mの建物・TIN・無樹冠モデル

[Issue #255](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/255)、基準 main `69da344a4022da7585bc6cd3f98a380df6200b18`。2026-12-03 JSTにモデルを生成し、12-04に補足診断した。**公開APIによるLoD2＋TIN統合、無樹冠モデル、保存再利用は限定技術PASS。** 同じ1 mセル内に複数高さの屋根面が入る箇所では、低い屋根がBUILDING上面として失われる。R1全体とR2着手はレビュー対象。科学的妥当性・正式受入は **NOT_VERIFIED**、`terrain_integration_ready=false`。[R1初回実証](R1_CITYGML_BASE_CITY_20261203.md) [P1終了記録](../reviews/OUEM_VoxCityGML_P1_Architecture_Closeout_20261110.md)

## 入力と公開経路

P1のF/S/M/C全4棟を含むEPSG:6677 `[-22612,-39932,-22492,-39812]` の120 m四方を選択。読込余白20 m、TINの事前選択は40 m拡張bbox。元三角形1,089,035面から、bboxに交差する3,367面をXYZ・トポロジーを変えずに抽出し、上流フィルター後は2,178面。保存元ZIPから必要なTIN・luse memberを読み、新規取得は0件。

| 同一狛江市2025／仕様5.0の入力 | 同一性 |
|---|---|
| 保存元ZIP | `data/raw/building/plateau_komae/2025_v5_api/13219_komae-shi_pref_2025_citygml_1_op.zip`、1,192,172,043 bytes、SHA-256 `659fe9f96eb8a45b57e788b52d6e80edef154ddc3aa9b4f2c1ea117c61a5a555` |
| `udx/bldg/53393466_bldg_6697_op.gml` | ZIP内とP1保存memberのSHAが同一 `6128aa2a2bd637e51dbef89ee42bd54620eae6a2fab82b082149a4dc4924c0c9` |
| `udx/dem/533934_dem_6697_op.gml` | 384,432,573 bytes、ZIP CRC32 `d3b7ca5e`、事前選択後SHA `b62ced262c902017e522ff087923768538f93ada15e48eeeca98c161e1ee5669` |
| `udx/luse/533934_luse_6697_op.gml` | 183,952,059 bytes、ZIP CRC32 `d8c2ef42`、SHA `612e66bcaeb881155a67117739f4ee0106c69e4893ae47bf27b265849934e569` |

出典はProject PLATEAU狛江市2025データをOUEMで加工。GMLの宣言はEPSG:6697（JGD2011＋T.P.のH）。保存メタデータは地形の原典を航空写真測量成果と記載。2022年度の測量参照があるが、2024-03-15のGML作成日や2025の配布版とは区別し、各棟・TINの正確な観測時点、元TINの公称解像度、鉛直実現と現地精度は未確認。ZIPとサイトにおける権利表示の差と今後の表示要件は既存監査を継承し、派生成果の公開・個別用途の許諾は判断していない。[元データ・権利監査](height_distribution/STEP4_0_REAL_LOD2_ACCEPTANCE_AUDIT.md#source-and-licence-declarations)

GEEKOM-A6の既存P1独立環境（Windows、Python 3.11.9、Numba 0.68.1、CPU 2 threads）。VoxCity 1.7.0 `fa212656305328a9a657973bae26f352bfe813bc`、VoxCityGML 0.3.0 `19628c033b1cbbbdee80fe781f516672765d1eee`。既存の `generate_voxcity(VoxelizerConfig(...))` に `use_3d_voxelizer=True`、`building_lod=None`（各棟の最高利用可能）、inclusive、CityGML Terrain、CityGML land use、Static 0、水域平坦化無効、植生・橋梁入力なしを指定した。外部取得・DEM置換・再アンカーなし。土地利用は44地物をラスタ化し、水域セルは0。土地利用と物理被覆の同一性は未検証。水域専用試験、樹冠統合、環境評価は未実施。

## 結果

- 実配列 **120×120×13（int16）**、south-up、1 m、底面 `voxel_min_z=22.688 m`。建物 **51,583ボクセル／6,889列**、地盤内部16,073、地表分類14,400、AIR 105,144、**TREE 0**。読込146棟はLoD2 91棟・LoD1 55棟。実3D中心は四隅・中心・局所メートル枠から復元し、EPSG:6677で2D中心との差は中央値0.338 mm、P95 0.751 mm、最大1.137 mm。双方の全14,400中心が元TINに支持され、重なる元三角形間の高さ差最大0 m。F/S/M/Cの投影内判定は両フレームで一致した。
- 元三角形での補間に対する上流の再三角網化DEMの差は−0.252〜+0.165 m、絶対P95 0.044 m、0.25 m超4列、0.5 m超0列。地盤solidのBoolean結合は失敗し、上流の水密押出しsolidとNumba Z-scanline、DEM補完を使用。最終地盤上面−補間DEMは、非建物7,511列で+0.000002〜+1.000 m、全列がDEM含有層の上面で、1 m超は0列。建物6,889列は−1.513〜+0.124 m、中央値−0.503 m、−1 m未満1,138列。建物の占有優先で地盤クラスが置き換わるため、最終地盤上面を元地盤の独立推定と扱わない。
- F/S/M/Cの解析meshは**LoD2と三角形XYZのマルチセットがP1の監査済み形状に完全一致**。S/M/CはP1で面種が確定したRoofSurface、Fは平屋根対照として全元面の上端を、実3Dセル中心で独立に評価した。全BUILDING列のうち1,054列は近傍補完の2D ID。下表の屋根支持中心では全列にBUILDINGがあり、2D IDも一致、他棟投影との同一セル接触・近傍補完ともに0。個別ボクセルの所有IDは未取得。

| 棟 | 元屋根中心Hの範囲 (m) | BUILDING上面Hの範囲／段数 | 屋根中心数／上面差>1 m | 上面−中心屋根H 中央／最大 (m) |
|---|---|---|---:|---|
| F | 27.086一定 | 27.688／1 | 24／0 | 0.602／0.602 |
| S | 26.449–33.666 | 31.688–33.688／3 | 218／65 | 0.775／5.239 |
| M | 27.647–32.353 | 28.688–32.688／4 | 95／42 | 0.912／4.028 |
| C | 28.379–31.921 | 28.688–32.688／3 | 68／13 | 0.723／3.309 |

**詳細形状の保持と限界。** Fの平面、S・M・Cの屋根の高さの違いは占有上面に現れる。低い屋根端の一部は、同じ1 mセルに入る高い屋根面と同じBUILDING列になる。各棟の最大中心差セルを元屋根と水平セルの交差から再評価したところ、Sは中心26.449／セル内最高30.717／BUILDING上面31.688 m、Mは27.660／30.708／31.688 m、Cは28.379／30.906／31.688 m。3例ともセル内の別の高さと1 m量子化で中心からの差を説明できる。面単位の境界や細部の保存は保証されない。中心比較の1 mは記述用で、科学的許容値ではない。下端は、元メッシュの中心での最下面に対してF/S/M/Cの順に−0.201／−0.190／−0.919／−0.134 m。診断列のBUILDING下端と最終地盤上面は接触し、元地形上での物理的な浮き・埋没の正否は未検証。

**建物の水密化と占有。** MeshLibは未導入。固定ソースはこの場合、自動水密化後に内部占有を試し、不成立時に元面のsurface seal経路へ進む。対象4棟の保存解析meshを同じ局所座標へ変換し、水密化のみ単独で照合すると全棟でmergeが成立し、面数12／146／108／52は変わらなかった。この確認は各棟の本番内部占有／surface fallbackの個別トレースを含まない。R1で実際に確認した詳細の保持範囲は上の平面・断面データに基づく。[固定版の建物3D経路](https://github.com/kunifujiwara/VoxCityGML/blob/19628c033b1cbbbdee80fe781f516672765d1eee/voxcitygml/voxelizer3d.py#L1170-L1240)

## 保存・再実行

`data/work/r1-255/` に保存。独立2回でHDF5、初期スナップショット、実格子診断、4棟解析meshのSHAがすべて一致。別プロセスから占有、格子、区間、`voxel_min_z` と空植生マスクを復元し、変化はライブCityGMLコレクションの欠落のみ。アーカイブ、ステージ済み入力、P1面証拠を再診断用に保全した。公開APIの経過時間16.76／12.36秒、プロセスピーク作業セット1.38／1.37 GB。入力展開・診断・別プロセス読戻しはAPI計測外。

| 保全物 | SHA-256 |
|---|---|
| `dataset/inputs.json` | `c1d6b0a32bda35b173c21d187b915cc5e17770d2a4404c98aacc9dcd719b1d38` |
| `run-b/model.h5` | `901228b1f219b163d7cf47e39b52836815bc762766d118441e281bcd48b57904` |
| `run-b/manifest.json` | `c9105faec52cbdef694ce24084eab6e2a575e1f0a02c897e4297b052b8a0d1cf` |
| `run-b/case_meshes.npz` | `f90135a686a54850da847328decf041b624d4b647ab2083bfc51f49d6cb2ea2c` |
| `readback.json` | `3840393d72c2612c71a8e81080f7519eb246ac28ba0b2e7195b815baef160f36` |
| `ground-and-ids.json` | `830b2949a985f300b96e64498745bedaae5123f4646e09d5a882f76bf69cbe45` |
| `roof-detail/roof_profiles.json` | `a2e0393d589cad2e01dc8adcf92873f199657c7f6258e7f78b9e97910f8619c3` |
| `roof-detail/roof_profiles.npz` | `fa49b8be32d13d629454975d812889fa77a43bfbd46deda5cb2fc6d3ce111763` |
| `roof-audit/roof-comparison.png`（平面・横断） | `875eb779501cd3927fbf4288a19c6f8efeb0c71b28ac7d58ba8abb3a5b65f996` |

[P1とOUEMの実行環境・手順](R1_CITYGML_BASE_CITY_20261203.md#保存検証と再現)で、P1 PythonからOUEMソースを参照する。未使用の出力先を指定する。

```text
python -B -m ouem.r1_base_city prepare-archive <zip> <verified-P1-building> udx/dem/533934_dem_6697_op.gml udx/luse/533934_luse_6697_op.gml <dataset> --bounds -22612 -39932 -22492 -39812
python -B -m ouem.r1_base_city run <dataset> <run> --bounds -22612 -39932 -22492 -39812 --source-id <F> --source-id <S> --source-id <M> --source-id <C>
python -B -m ouem.r1_base_city read <run>/model.h5 <new-readback.json>
python -B -m ouem.r1_base_city_audit <run> <repeat> <dataset> <new-ground-and-ids.json>
python -B -m ouem.r1_lod2_roof_audit <run> data/work/voxcitygml_p1 <ground-and-ids.json> <new-roof-detail>
```

F/S/M/CのIDは[P1の証拠](voxcitygml_p1/evidence/source_identity.json)を参照。横断図はNPZの南から数えた行83／108／14／105を左から元屋根、BUILDING上面、断面の順に表示。灰色はクラス占有、赤線は元屋根、青破線は元メッシュ下端。関連pytest **35件PASS**。総合レビューでは、2地域のR1技術成立と地盤上面の意味、同一セルに入る低い屋根の損失、HDF5外に保持する来歴を別々に判断する。
