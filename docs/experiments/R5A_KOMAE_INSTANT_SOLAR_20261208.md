# R5-A 保存済み狛江120 mモデルの瞬間日射評価

[Issue #279](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/279) の限定技術実証。基準mainは `f3c2ee668ffc348ac8c8c13b4628508a3a493ce7`。科学的妥当性・正式Acceptanceは **NOT_VERIFIED**。旧M4 Stage 4は **PAUSED/BLOCKED**、`terrain_integration_ready=false`。[第2世代設計](../OUEM_Concept_Architecture_v0.5.md)・[開発計画](../planning/OUEM_Integrated_Roadmap_v0.3.md)

**保存済み狛江モデルで3時刻・2シナリオのCPU瞬間日射を計算し、21枚のGeoTIFFを別プロセスで読戻した。** 正午の公開全天日射APIと直達・散乱の合算は両シナリオで完全一致した。

## 保存入力と評価条件

狛江の `data/work/r3-267-komae-final/` にあるCurrent／No-Canopy HDF5、診断NPZ、報告を用いた。120×120×13層、1 m格子、EPSG:6677の範囲は `[-22612,-39932,-22492,-39812]`、Z底面22.688 m。PLATEAUとMeta CHMv2の来歴・利用条件はR3で記録した。元CHM画像日は2019-05-25。[R3実験記録](R3_COMMON_E2E_20261206.md)

| 保存入力 | SHA-256 |
| --- | --- |
| `current.h5` | `353a81fa4d64545eb31938b708ffa13ffd21257f88e5570bea87aea6a9c829a3` |
| `no_canopy.h5` | `28a38ad427452532d836de8b391e2a6f1073f3cda099f2d5c2c2137939a1e984` |
| `diagnostics.npz` | `4e3ca9137eaedeb9111c70ed099d939c413ef828df9044c8115a304d610d36d7` |
| `report.json` | `d03a248b6e683b6cd6847f7316e5bdd9cb49902bb885e56e7a668ce55f194992` |

120×120個の実セル中心のEPSG:6677東・北座標を平均し、緯度経度に逆変換して代表点を選んだ。仮想評価日は2026-08-01、時刻はJST 09:00／12:00／15:00。時間帯を明示したdatetimeからVoxCityの `get_solar_positions_astral` で太陽位置を得た。全時刻にDNI 800 W/m²、DHI 150 W/m²を与えた。実気象と当日の樹冠状態は未検証。

要求観測高1.5 m、屋上除外、k=.6、LAD=1を固定B1から継承。固定版CPUの直達と散乱はいずれも、下から最初に見つかる空き／TREEへの遷移、屋上・水面等の除外、整数ボクセル高の規則で観測点を選ぶ。実XYZはR3と照合した。SVFは120方位×20仰角、仰角0～90°の等間隔 `grid` を明示した。[固定版の太陽位置](https://github.com/kunifujiwara/VoxCity/blob/06f1d06791bdf57b09615f3c83d48192a783a518/src/voxcity/simulator/solar/temporal.py)・[日射](https://github.com/kunifujiwara/VoxCity/blob/06f1d06791bdf57b09615f3c83d48192a783a518/src/voxcity/simulator/solar/radiation.py)・[SVF](https://github.com/kunifujiwara/VoxCity/blob/06f1d06791bdf57b09615f3c83d48192a783a518/src/voxcity/simulator/visibility/view.py)

CPU公開の `get_direct_solar_irradiance_map` を各時刻に使用。`get_diffuse_solar_irradiance_map` の散乱はモデルごとに一度求め、3時刻で共有した。全天は直達＋SVF×DHIで、反射項は0。差分は各指標のNo-Canopy−Current。直達と散乱のshape・全格子の有限値／NaNマスクをそれぞれ照合してから足し合わせた。上流 `get_global_solar_irradiance_map` は直達がNaNのとき散乱へフォールバックするため、両成分を独立に照合したうえで正午の公開全天APIを検算に使用した。

直達は0～DNI sin(高度)、散乱は0～DHI、全天は両上限の和。非負性とAPI間の一致は継承するB1の絶対許容差 `1e-9 W/m²`（相対許容差0）で検査した。この許容差は倍精度演算の丸めを許容し、データ補正は行わない。占有・格子・実観測点は計算前後で保存基準と照合した。

SVFは固定APIが返す方向別透過率の平均。放射学的な天空率・実測日射との整合は未検証。有限モデルでは、太陽高度が低いほど対象範囲外の遮蔽物の影響が入り得る。地盤等の原典を読み込む余白と実際に保存された占有範囲は別であり、ここでの評価は120 m内に限られる。

## 実測結果

代表点は東経139.5843114602°、北緯35.6403559440°。有効観測点は全域7,511点、除外6,889点。Currentの起点はAIR 7,013点、TREE 498点。中央60 mは2,166有効点。放射強度の表は全有効点での記述統計。

| JST（UTC） | 方位／高度 ° | 直達上限 W/m² | 直達平均 Current／No-Canopy／低減 W/m² | 全天平均 Current／No-Canopy／低減 W/m² |
| --- | ---: | ---: | --- | --- |
| 09:00（00:00） | 104.084／49.015 | 603.901 | 399.928／441.247／41.319 | 483.359／533.897／50.538 |
| 12:00（03:00） | 189.327／72.197 | 761.689 | 627.165／682.488／55.323 | 710.596／775.137／64.542 |
| 15:00（06:00） | 260.380／44.230 | 558.032 | 334.642／376.900／42.258 | 418.073／469.550／51.477 |

散乱平均はCurrent 83.431、No-Canopy 92.650、低減9.219 W/m²。散乱の範囲はCurrent 2.120～138.750、No-Canopy 13.125～138.750 W/m²。全天低減の平均は中央60 mで順に24.763、24.063、19.074 W/m²。全域の負の低減値は0点。直達の有効ゼロは時刻順にCurrent 2,035／781／2,467点、No-Canopy 2,023／781／2,438点。各マップで6,889点の除外はNaN。正午の公開APIとの最大絶対差は両シナリオとも0 W/m²だった。

別プロセスで入力HDF5を読み、非TREE占有、格子、全観測点のXYZとマスク、全天と差分の式を保存データに照合した。GeoTIFF 21枚のEPSG:6677、北から南の格納順、affine、値、NaN NoDataと有効ゼロが確認できた。実セル中心とaffineが表す中心との最大距離は0.00197 mm。比較図1500×1350を保存し、読み込みと目視を確認した。QGIS GUI確認は未実施。

合成試験では遮蔽物のない場面での天頂直達＋散乱、建物の直達ゼロ、屋上のNoData、樹冠1 m透過の `800 exp(-.6)`、散乱の低下および異常マスクの拒否を確認した。地物がある合成場面で無遮蔽の散乱を期待した最初のテストは、離れた地物への天空方向を含むため失敗した。無遮蔽ケースを独立させ、最終の焦点テスト39件がPASS。保存モデルで固定B1を別途再計算し、2シナリオ各14,400セルが既存配列と完全一致した。元の評価成果16件と報告・読戻しの計18件のSHAを前後で照合した。

## 実行環境と資源

GEEKOM-A6のWindows、Python 3.11.9、VoxCity 1.9.0 `06f1d06791bdf57b09615f3c83d48192a783a518`、VoxCityGML 0.3.0 `19628c033b1cbbbdee80fe781f516672765d1eee`。Numba 0.68.1、NumPy 2.4.6、Astral 3.2。VoxCity 142・VoxCityGML 29ソースを#259の照合記録と比較した。両プロセスで、任意依存MeshLibがない旨の上流インポート警告が出た。保存モデルの読込と日射計算は完了した。

| 工程 | 壁時計秒 |
| --- | ---: |
| 初回の入力・環境照合と太陽位置 | 5.684 |
| 直達6マップ計 | 1.291 |
| 散乱 Current／No-Canopy | 3.477／0.966 |
| 正午の公開全天API照合 Current／No-Canopy | 1.021／0.983 |
| 保存・入力再照合 | 1.552 |
| run 本体 | 15.039 |
| 別プロセスの read 本体 | 5.082 |

試験とは分けた空のNumbaキャッシュでrunを開始した。最大ワーキングセットはrun 389.95 MiB、read 305.13 MiB。出力全体は2.044 MiB。個別APIの合計とrun本体には、API外の配列検証や初期化の時間差がある。

## 再実行と証拠

GEEKOM-A6の通常のPowerShellから、#259で採用した独立venvと既存ソース照合記録を使う。NumbaをCPU 2スレッドに設定する。`$out` は新規ディレクトリ。

```powershell
$p = 'data/work/voxcity-190-259/code/.venv/Scripts/python.exe'
$pair = 'data/work/r3-267-komae-final'
$audit = 'data/work/voxcity-190-259/installed-source-comparison.json'
$out = 'data/work/r5a-replay/komae'
$env:PYTHONPATH = (Resolve-Path src).Path
$env:NUMBA_NUM_THREADS = '2'
& $p -B -m ouem.r5_instant_solar run $pair $audit $out
& $p -B -m ouem.r5_instant_solar read $out
```

実験先は `data/work/r5a-279/komae`。`report.json` に入力と出力のSHA、実行コードのSHA、ランタイム、条件、指標別の統計、資源計測を保存。`diagnostics.npz` に実セル中心、観測点、マスクと日射マップを保存する。ファイル名の `0900`、`1200`、`1500` はJST。`diffuse_*` の3ファイルは時刻共通。`evaluation.png` は3時刻の全天・シナリオ差の比較図。`readback.json` は別プロセスでの読戻し結果。実行ログと既存B1の照合ログは親ディレクトリに置いた。生成成果とランタイムはGit管理外。

| 主な成果 | SHA-256 |
| --- | --- |
| `report.json` | `be8a6836f729c480096bc4efcda7f30c03af06858b7b4314f929528e23d99af8` |
| `diagnostics.npz` | `6c743bc36a0fb596d3c82238f29d54445e84557e154f022cb794a23fbc3e9cdc` |
| `evaluation.png` | `431e7a6caa91e6533a8fcba462aa84a626ff7ecd60c0a3d3edbeeb1a3da98cdb` |
| `readback.json` | `0973603abd79594066bcbf6e000359404a08c78d740bf611a6ee06f8bd390239` |
