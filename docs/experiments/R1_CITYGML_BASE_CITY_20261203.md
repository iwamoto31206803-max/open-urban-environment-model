# R1 初回限定実証 — 国立周辺の無樹冠都市ベース

[Issue #253](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/253)の範囲で、GEEKOM-A6（Windows、CPU 2 Numba threads）上の既存P1独立環境を用いた。基準mainは `a8d804fb846fcef60092d5a8d01da8b25284c064`。Python 3.11.9、NumPy 2.4.6、Numba 0.68.1、VoxCity 1.7.0 `fa212656305328a9a657973bae26f352bfe813bc`、VoxCityGML 0.3.0 `19628c033b1cbbbdee80fe781f516672765d1eee`。VoxCityの導入来歴、P1のVoxCityGMLソースのGit HEADと既存導入記録を確認した。MeshLibは入れていない。[第2世代設計](../OUEM_Concept_Architecture_v0.5.md) [R1計画](../planning/OUEM_Integrated_Roadmap_v0.3.md#2-r1初回の限定実証候補)

**限定技術結果。** 実PLATEAU建物とTINから公開APIで無樹冠の3D都市ベースが成立し、別プロセスからHDF5を復元できた。地盤のBoolean unionのフォールバック、補間と最終地盤占有の差、meshコレクションの保存省略を確認したため、R1全体とR2への接続は未判定。科学的妥当性と正式受入は **NOT_VERIFIED**、`terrain_integration_ready=false`。第1世代M4 Stage 4の保留・停止状態は[復帰点](../status/M4_STAGE4_PAUSE_RESTART_20261201.md)に従う。

## 入力と処理条件

停止棟（`bldg_83ef12a8-8044-4e5e-870f-870ae08bd8f4`）の既知位置を中心に、EPSG:6677 `[-34329,-33717,-34233,-33621]` の96 m四方を取った。同一メッシュの住宅と変化のある地盤を含む。APIには20 m読込バッファを与え、読み込むTIN三角形の事前選択は40 m拡張域の経緯度bboxで行った。出力は96 m対象のみ。バッファの十分性は本例の入力準備に限る。

| 2025／仕様5.0のmember | 入手と同一性 |
|---|---|
| `53394336_bldg_6697_op.gml` | #242の国立市配布member（国分寺市所在の停止棟を収録）を再利用。49,367,833 bytes、既存receipt SHA `0a6be84592f95d0060dc4483653e58613c1fe8f137d2bb6830ef0690fa2e3a98` と一致。 |
| `533943_dem_6697_op.gml` | 国分寺市配布の地形1 member。公式gzip 52,880,302 bytes、展開サイズ632,445,992 bytes。元gzip SHA `51c7a857287261c27e7d27769a0a8b848f0de09b9bcacb12f42049a126ca2247`。1,791,620面中2,631面を元バイトのまま選択し、解析時の上流フィルター後は1,575面。 |
| `533943_luse_6697_op.gml` | 同じ国分寺市配布。公式gzip 32,326,640 bytes、展開サイズ302,798,028 bytes。元gzip SHA `1e3ec0cb2ee32ee4675253d7ac0a2924be8731a6b6135c057469202046ffcd0c`。モデルで31地物を上流のCityGML土地利用経路でラスタ化。 |

GML包絡の宣言はEPSG:6697。保存製品メタデータはJGD2011、T.P.、地形の原典は航空写真測量成果と記載。TINの作成日は2024-03-15。配布年・作成日と観測日を区別し、個別測量時点、鉛直基準の実現、TINの元解像度と現地精度は未確認。元TINの三角形で全9,216実セル中心を被覆した。出典はProject PLATEAUの国立市・国分寺市2025データ。OUEMで選択・ボクセル化した技術成果として扱う。出典・加工表示に関する提供条件を参照し、個別用途・成果配布の権利は未判定。[国分寺市地形カタログ](https://api.plateauview.mlit.go.jp/datacatalog/citygml/13214?types=dem) [土地利用カタログ](https://api.plateauview.mlit.go.jp/datacatalog/citygml/13214?types=luse) [PLATEAU利用条件](https://www.mlit.go.jp/plateau/site-policy/)

`generate_voxcity(VoxelizerConfig(...))` に `use_3d_voxelizer=True`、`dem_source="CityGML Terrain"`、`land_cover_source="CityGML"`、`canopy_height_source="Static"` と高さ0を指定。入力ツリーは建物・TIN・土地利用のみで、説明用の土地利用分類を実被覆の検証済み分類としない。出力の水域コードは0セル。水面平坦化を明示的に無効化し、水域ルートの実挙動は未検証。DEM置換と再アンカーを行わず、解析キャッシュを無効化した。実行はローカル入力を指定し、Pythonのsocket接続とDNS要求を拒否した。[固定ソース](https://github.com/kunifujiwara/VoxCityGML/tree/19628c033b1cbbbdee80fe781f516672765d1eee)

## モデル・地盤・建物

- 配列は south-up（row＝南から北、col＝西から東）、`int16`、**96×96×21**。HDF5格子メタデータはEPSG:4326、初回診断は2Dラスタの中心をEPSG:6677に戻してQAした。南西／北東の2D中心は概ね `(-34328.500,-33716.500)`／`(-34233.500,-33621.500)` m。南西近傍のEW／SN間隔は1.000011／1.000000 m。名目セル1 m、`voxel_min_z=70.66 m` は第0層の底面。建物35,834 voxel（4,429列）、地盤内部88,796、地表分類9,216、AIR 59,690、TREE **0**。
- 公開経路は元TIN頂点からDEMを再三角網化した。元三角形を使う独立補間との差は **−0.972～+0.688 m**（中央値0、絶対1 cm超2,596セル）。公開APIの実行前に元TINが全2Dラスタ中心を支持することを確認した。元TINの観測時点や測量精度はこの差から推定できない。
- terrain solidのBoolean unionは失敗し、上流はベース箱との結合を省いて水密な押出しsolidを使用した。Numba Z-scanlineが実行され、次いで上流ログ上9,216列をDEM上面に合わせて補完した。最終地盤上面−DEMは−4.022～+1.392 m。−1 m未満の2,823列は全てBUILDING占有と同じ列にある。これは建物優先の占有後に残る地盤・表面クラスから求めた差で、元TIN、補間DEM、建物下の最終地盤位置を区別する。
- 読込バッファ内で99棟を取得し、最高利用可能LoDの設定で全てLoD1となった。LoD2の公開統合は今回未実施。下表の2棟は元GMLの選択LoDと頂点Hの両端が解析meshと一致した。地盤との上下関係は投影mesh内かつ対応するIDの列で確認した。各列の建物底面は最終地盤上面に接し、投影内で建物占有を欠く中心は0。この照合は列単位であり、ボクセル別の建物所属は未取得。建物下の連続地表や現地の浮き・埋没の正しさは未検証。

| 事例 | 元形状下／上端 H (m) | 占有底面／上面 H (m) | 投影・2D ID一致のBUILDING列／voxel |
|---|---|---|---:|
| 旧停止棟 `83ef12a8…` | 81.70／82.90 | 81.66／83.66 | 47／94 |
| 周辺通常棟 `ec1795ef…` | 75.86／83.12 | 75.66／83.66 | 151／1,208 |

上面差には1 m格子とinclusive占有の端面量子化が含まれる。以前の東京都DEM・平均地盤による押出しと数値の一致は評価していない。地盤ソースと形状占有方式を同時に変えており、個別要因の因果分離は未実施。

## 保存・検証と再現

保存先は `data/work/r1-253/`。独立2プロセスの実行でHDF5（279,364 bytes）と実座標・診断配列NPZのSHAが一致した。独立の読戻しでは全グリッド・建物区間、格子・四隅、`voxel_min_z`、空の `mesh_vegetation_mask` とスカラー設定が一致した。ライブのCityGMLコレクションだけはHDF5に残らない。形状の再診断やmeshを使う後続処理に備え、来歴・元GMLと限定入力を保持する。R2の樹冠配置による容量や地表参照は未実証。

| 保存証拠（主に `run-b/`） | SHA-256 |
|---|---|
| `dataset/inputs.json` | `fca692dafcb9af2aaa5474171952cdd15bca9ebd65b2f32b6c5bcc8ac1c2b995` |
| `model.h5` | `451685de4668fcff59c6745363ed0dea1dd306f87bffc91cf23b6ed2ab69985c` |
| `manifest.json` | `29b0ff9454382913a4b7b14b8010fef8163c042967c67f6b64b2243052663aeb` |
| `grid_diagnostics.npz` | `b4382dcdce1146e06ce31842ce4cb48265339c292877605f65aec084493b0f6d` |
| `readback.json` | `a81ea2a1a243629fec754ebda3c44b8291fa8c5828c3551c743b90d8fb657f43` |
| `diagnostic.png`（補間差、占有平面、停止棟横断） | `a368b247f588f346b13013a4a60852e2f368e7b05ff9e54b9aa0665955856a79` |
| `verification.json` | `ea08dba77711e0b8bb8291d4adb4d498000da5d938cdc91ccc1c5d65a082191a` |
| `run-b.log`（上流処理） | `483fc8a28722982f75093c895a00f8158414b49b1895dee95edd44e453ffa47b` |

公開APIは13.97秒（初回）／8.62秒（反復）。主プロセスの起動からのピーク作業セットは1.73／1.72 GB。入力取得・三角形選択・別プロセス読戻しの時間は公開API時間に含まれない。入力3点とステージ済みファイルのSHAを記録し、実行後にステージ済みファイルの不変性を確認した。

固定P1環境とOUEM作業ツリーの `src` を指定する。既存の完全な `dataset/` はそのまま利用できる。新しい入力準備には[入口](../../src/ouem/r1_base_city.py)の `prepare BUILDING TERRAIN_GZ LUSE_GZ DATASET 632445992 302798028` を用いる。結果とキャッシュは未使用のパスまたは本件専用キャッシュを指定する。

```powershell
$env:PYTHONPATH = "<OUEM checkout>/src"
$env:NUMBA_NUM_THREADS = '2'
$env:NUMBA_CACHE_DIR = '<R1 working directory>/numba-cache'
& '<P1 venv>/Scripts/python.exe' -B -m ouem.r1_base_city run '<saved dataset>' '<new result directory>'
& '<P1 venv>/Scripts/python.exe' -B -m ouem.r1_base_city read '<new result directory>/model.h5' '<new result directory>/readback.json'
```

関連pytestは20件PASS。小領域の技術レビューでは、保全したTIN／グリッドの差が用途上どこまで許容できるか、別小領域でLoD2確認を追加するか、保存HDF5だけでR2に必要な地盤参照を確定できるかを判断する。

## 独立レビューに対する保存モデルの追加診断

[レビューコメント](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/253#issuecomment-7373393034)に基づき、保存 `run-a/b` のHDF5と `run-b` のNPZを再読込した。3D生成は再実行せず、建物GMLの再読込、上流の2D建物ラスタの再構成、元TINでの3D中心の補間を行った。入力・モデルのSHAを照合し、生成ログと保存配列を参照した。

### 実格子の対応

2Dラスタは `compute_grid_params` の経緯度アフィンを反転してsouth-upにしたもの。上の初回診断NPZのXY、lon/lat全9,216点と完全一致した。3Dは保存された四隅と中心経緯度を `frame_extent` に渡し、局所メートル座標の西端 `min_x`・北端 `max_y` と1 m間隔からセル中心を逆投影した。south-upの行0では `y=max_y−(96−0.5)×1 m`。格子の軸、両フレームの全座標が保存2run間で完全一致した。

- EPSG:6677上で3D中心−2D中心の距離は中央値 **0.895 mm**、P95 **1.269 mm**、最大 **1.429 mm**（軸別最大は東西1.373 mm、南北1.384 mm）。同じ配列添字で座標がわずかに異なる。
- 元TINは両フレームで **9,216/9,216** 中心を支持した。元TIN面上の補間Hを3D中心で求め直した差は−0.559〜+0.378 mm。複数の元三角形が同一中心を支持する場合の高さ差最大は両フレームとも0 mだった。これは面全体に重複がないことを証明しない。
- 下の2棟では、2D・3D中心で投影内マスクの変化は0列。差の小ささは本試験範囲の結果とし、広域や回転が異なるモデルには外挿しない。[2D格子](https://github.com/kunifujiwara/VoxCityGML/blob/19628c033b1cbbbdee80fe781f516672765d1eee/voxcitygml/grid_utils.py) [3D局所格子](https://github.com/kunifujiwara/VoxCityGML/blob/19628c033b1cbbbdee80fe781f516672765d1eee/voxcitygml/voxelizer3d.py#L437-L516)

### 2D IDと3D占有

上流の2Dラスタをnorth-upで再構成し、保存3D占有を同じ向きに戻して `fill_building_id_gaps` を適用すると、保存IDに全セルで一致した。全4,429 BUILDING列のうち **848列** は近傍からIDが付与されていた。2Dラスタでは被覆中心とDEMからの高さで建物が選ばれ、競合時は相対上端が高い建物のIDが残る。3DのBUILDINGはクラスであり、個別棟を識別するIDは持たない。[固定版の建物ラスタ・ID補完](https://github.com/kunifujiwara/VoxCityGML/blob/19628c033b1cbbbdee80fe781f516672765d1eee/voxcitygml/buildings/processor.py#L146-L312)

| 3D中心での元投影 | 総中心 | BUILDINGあり／なし | BUILDINGありの2D ID一致／不一致 | 近傍補完ID | 他棟投影が中心を覆う／1 mセルに接触 |
|---|---:|---:|---:|---:|---:|
| 旧停止棟 | 47 | 47／0 | 47／0 | 0 | 0／0 |
| 周辺通常棟 | 151 | 151／0 | 151／0 | 0 | 0／0 |

競合は入力から再読込した99棟の投影で確認した。これら2棟の投影内では近傍補完も他棟の平面接触も観測されなかった。47列94ボクセルと151列1,208ボクセルは、投影と2D IDで絞ったクラス占有の数として解釈する。

### 地盤差の分布と影響

| 差（m）、列区分 | 列数 | 符号付き最小／中央値／最大 | 絶対値の中央値／P95 | 絶対0.25 m超／0.5 m超 | −1 m未満／+1 m超 |
|---|---:|---|---|---:|---:|
| 補間DEM−元TIN、全体（2D同位置） | 9,216 | −0.972／0／+0.688 | ほぼ0／0.196 | 276／44 | 0／0 |
| 同、BUILDINGあり | 4,429 | −0.972／ほぼ0／+0.688 | ほぼ0／0.208 | 160／27 | 0／0 |
| 同、BUILDINGなし | 4,787 | −0.912／0／+0.588 | ほぼ0／0.176 | 116／17 | 0／0 |
| 最終地盤上面−補間DEM、BUILDINGあり | 4,429 | −4.022／−1.172／+0.306 | 1.172／2.376 | 4,343／4,175 | 2,823／0 |
| 同、BUILDINGなし | 4,787 | ほぼ0／+0.456／+1.392 | 0.456／0.958 | 3,673／2,129 | 0／8 |

元TINと再三角網化DEMの差は同じ2D中心で算出した。3D中心の元TINと同添字のDEMを参考比較しても0.25／0.5 m超の件数は同じ。初回ログにあるBoolean結合失敗は地盤solid側の事象で、DEM再三角網化はそれより前に行われる。地盤ボクセル化後はAIRのみをDEM含有層まで埋めるため、solidが高い列は削られず、さらに建物が地盤を上書きした列では残った地盤上面が低くなり得る。

非建物4,787列のうち4,779列はDEMを含むボクセルの上面（1 m量子化）、残る8列はいずれもその1層上だった。最大は保存配列の行76・列8（0始まりsouth-up）、元TIN（3D中心）83.144 m、DEM 82.268 m、地盤上面83.660 m（差1.392 m）。一方、行46・列14ではTINとDEMの差が0.2 mm未満でも地盤上面が約1.002 m高かった。これらはraise-onlyの補完で残る地盤solid側の占有と整合する。ログと最終配列からは、8列の各差をsolid生成・フォールバック・scanline離散化へ個別に帰属できない。地盤高さの用途判断には8列の差を残し、科学的な許容値は設定しない。[地盤補完と占有順](https://github.com/kunifujiwara/VoxCityGML/blob/19628c033b1cbbbdee80fe781f516672765d1eee/voxcitygml/voxelizer3d.py#L323-L351) [補完の含有層規則](https://github.com/kunifujiwara/VoxCityGML/blob/19628c033b1cbbbdee80fe781f516672765d1eee/voxcitygml/voxelizer3d.py#L647-L700)

[補足診断入口](../../src/ouem/r1_base_city_audit.py)は固定P1環境で `python -B -m ouem.r1_base_city_audit <run-b> <run-a> <dataset> <new-result.json>` として使う。結果は `data/work/r1-253/review-7373393034.json`（SHA-256 `266bcf6315fcd9245ae29bbdd06b1965746060842d7f693cc9fd061c19c3e582`）。関連pytestは23件PASS。初回限定の技術成立を支持し、R1全体、R2、科学的妥当性・正式受入の未判定状態を維持する。
