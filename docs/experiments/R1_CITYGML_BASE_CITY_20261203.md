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

- 配列は south-up（row＝南から北、col＝西から東）、`int16`、**96×96×21**。HDF5格子メタデータはEPSG:4326、元水平軸の座標をEPSG:6677に戻してQAした。南西／北東の実中心は概ね `(-34328.500,-33716.500)`／`(-34233.500,-33621.500)` m。南西近傍のEW／SN間隔は1.000011／1.000000 m。名目セル1 m、`voxel_min_z=70.66 m` は第0層の底面。建物35,834 voxel（4,429列）、地盤内部88,796、地表分類9,216、AIR 59,690、TREE **0**。
- 公開経路は元TIN頂点からDEMを再三角網化した。元三角形を使う独立補間との差は **−0.972～+0.688 m**（中央値0、絶対1 cm超2,596セル）。凸包外の欠測を回避できるよう元TINの実中心被覆を先に確認した。元TINの観測時点や測量精度はこの差から推定できない。
- terrain solidのBoolean unionは失敗し、上流はベース箱との結合を省いて水密な押出しsolidを使用した。Numba Z-scanlineが実行され、次いで上流ログ上9,216列をDEM上面に合わせて補完した。最終地盤上面−DEMは−4.022～+1.392 m。−1 m未満の2,823列は全てBUILDING占有と同じ列にある。これは建物優先の占有後に残る地盤・表面クラスから求めた差で、元TIN、補間DEM、建物下の最終地盤位置を区別する。
- 読込バッファ内で99棟を取得し、最高利用可能LoDの設定で全てLoD1となった。LoD2の公開統合は今回未実施。下表の2棟は元GMLの選択LoDと頂点Hの両端が解析meshと一致した。地盤との上下関係は投影mesh内かつ対応するIDの列で確認した。各列の建物底面は最終地盤上面に接し、投影内で建物占有を欠く中心は0。建物下の連続地表や現地の浮き・埋没の正しさは未検証。

| 事例 | 元形状下／上端 H (m) | 占有底面／上面 H (m) | 投影・ID一致の建物列／voxel |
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
