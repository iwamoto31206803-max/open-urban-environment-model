# R5-C 狛江120 mの日照時間 DSH・PSH

[Issue #283](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/283) の限定技術実証。基準main `2bb56cc44f3017a6f9352d05ffbbd2ba62d34a96`。**典型年8月1日と8月全体のCPU評価を完了し、GeoTIFF 12枚を別プロセスで読戻した。** 科学的妥当性・正式Acceptanceは **NOT_VERIFIED**。旧M4 Stage 4は **PAUSED/BLOCKED**、`terrain_integration_ready=false`。[第2世代設計](../OUEM_Concept_Architecture_v0.5.md)・[開発計画](../planning/OUEM_Integrated_Roadmap_v0.3.md)

## 入力と日照の規則

R5-A/Bと同じ保存済み狛江120 m・1 m格子のCurrent／No-Canopy、および調布飛行場TMYx 2011–2025を使用した。120×120×13層、共通観測点7,511点、除外6,889点、中央60 mの有効点2,166点。実XYZ・格子・非TREE占有を保存基準と照合した。両モードで、8月の原典年2018、Hour−1・JST（+9）、1時間間隔、代表点（東経139.5843114602°、北緯35.6403559440°）を共有した。[保存モデル・入力SHA](R5A_KOMAE_INSTANT_SOLAR_20261208.md#保存入力と評価条件)・[気象原典・入力SHA](R5B_KOMAE_CUMULATIVE_SOLAR_20261210.md#気象原典と適格性)

VoxCity 1.9.0のGPU公開 `get_sunlight_hours` の非天空パッチ分岐から、対象時刻と直達値の正値判定を継承した。

- DSH（Direct Sun Hours）は太陽高度が厳密に0°を超えるEPW日時。PSH（Probable Sunlight Hours）は、そのうち遮蔽前のEPW DNIが120 W/m²以上の日時。1時間記録のDNIのWh/m²と平均W/m²は数値が等しい。閾値120は気象時刻の選択に適用した。[固定版GPUの日照時間API](https://github.com/kunifujiwara/VoxCity/blob/06f1d06791bdf57b09615f3c83d48192a783a518/src/voxcity/simulator_gpu/solar/integration/ground.py#L763)
- 各シナリオでDSH対象の各時刻をCPU公開直達APIに単位DNIで一度渡した。有効点で水平面直達が厳密に正ならDSHに1時間を加算し、PSH対象なら同じ判定をPSHにも加算した。有効ゼロは0時間、除外点はNaN。時刻外は加算対象外。DHIは時刻の選択・日照の判定に使わない。[固定版CPUの直達API](https://github.com/kunifujiwara/VoxCity/blob/06f1d06791bdf57b09615f3c83d48192a783a518/src/voxcity/simulator/solar/radiation.py#L18)
- CPUでは地表を下から探し、屋上・水面等を除外し、要求観測高1.5 mを格子間隔で割った整数オフセットを使う。既存のボクセル境界横断による光線追跡で、樹冠透過率は通過区間ごとの `exp(−k×LAD×距離)` の積。k=.6、LAD=1。積が厳密に `.01` 未満に達するとCPU直達の遮蔽分岐が0を返す。打ち切りに達しない透過で直達値が正なら1時間を加算する。GPUの直達は上流の別の地表抽出と半セル刻みの追跡を使う。GPU実測・数値等価性の検証は範囲外。[CPUカーネル](https://github.com/kunifujiwara/VoxCity/blob/06f1d06791bdf57b09615f3c83d48192a783a518/src/voxcity/simulator/solar/kernels.py#L11)・[CPU光線追跡](https://github.com/kunifujiwara/VoxCity/blob/06f1d06791bdf57b09615f3c83d48192a783a518/src/voxcity/simulator/common/raytracing.py#L11)・[GPU直達追跡](https://github.com/kunifujiwara/VoxCity/blob/06f1d06791bdf57b09615f3c83d48192a783a518/src/voxcity/simulator_gpu/solar/integration/caching.py#L1108)

## 実測結果と検査

| 期間 | EPW時刻数 | DSH対象 h | PSH対象 h | 本計算の直達呼出し／シナリオ |
| --- | ---: | ---: | ---: | ---: |
| 8月1日 | 24 | 14 | 12 | 14 |
| 8月全体 | 744 | 415 | 301 | 415 |

対象時刻列は `schedule.json` にUTC・JSTの全行、DNI・太陽角・選択フラグ、モード別の日時列として保存した。744行の時刻・DNI・太陽角はR5-Bと完全一致し、8月1日の24行は月間の先頭24行と一致した。両シナリオの各呼出しで、shape、有限値／NaNマスク、0～sin(太陽高度)（上限の数値許容差1e−9 W/m²）を確認した。微小な正値も `>0` のまま判定し、負値は検査で拒否する。1日間は独立に毎時の公開APIとマスクの素朴な集計を実行し、両モード・両シナリオの全セルで差0時間。検証後に同一経路で月間へ進めた。

以下の平均は各範囲の共通観測点で求めた。減少量はNo-Canopy−Current。

| 期間・範囲 | DSH平均 Current／No-Canopy／減少 h | PSH平均 Current／No-Canopy／減少 h |
| --- | ---: | ---: |
| 8月1日・全域 | 8.534／8.642／0.108 | 8.125／8.183／0.059 |
| 8月1日・中央60 m | 9.440／9.546／0.106 | 9.247／9.257／0.011 |
| 8月全体・全域 | 247.858／250.677／2.819 | 196.673／198.164／1.491 |
| 8月全体・中央60 m | 280.171／281.994／1.823 | 227.055／227.444／0.389 |

全域で日間の正の減少はDSH 609点・PSH 308点、月間はDSH 997点・PSH 497点。減少の最大は日間4／4、月間124／101時間（DSH／PSH）。各指標は整数で、PSH対象はDSH対象の部分集合。各シナリオと減少量でPSH≤DSH、両モードでCurrent≤No-Canopy、6指標すべてで日間≤月間を確認した。除外6,889点は全マップでNaN。例えば月間Currentの有効ゼロはDSH 83点、PSH 87点だった。

CPUの観測点・有限領域、低太陽高度、代表時刻と1時間刻み、典型気象と2019年CHMの時点差、樹冠の固定光学と打ち切りが結果に影響する。月間DSH対象の最小の正の太陽高度は約0.121°で、領域外の遮蔽物の影響は未検証。減少量はモデル上の日照時間減少で、気象台での実測日照時間や人が感じる日陰時間との対応は未検証。

各期間6枚のGeoTIFFを別プロセスで照合した。EPSG:6677、北から南の格納、affine、実中心、値・NaNマスク・成果SHAが一致し、表示affineと実中心の最大距離は0.00197 mm。各期間の比較図を保存した。QGIS GUIでの受入は未実施。

## 環境・資源・回帰

GEEKOM-A6のWindows、Python 3.11.9、VoxCity 1.9.0 `06f1d06791bdf57b09615f3c83d48192a783a518`、VoxCityGML 0.3.0 `19628c033b1cbbbdee80fe781f516672765d1eee`、Numba 0.68.1、CPU 2スレッド。#259の照合記録とVoxCity 142・VoxCityGML 29ソースを照合した。実験を空の専用Numbaキャッシュから開始した。初回のCPU直達APIに初期化・JIT時間が含まれる。上流の任意依存MeshLibに関するインポート警告があった。

| 工程 | 壁時計秒 | 最大ワーキングセット MiB |
| --- | ---: | ---: |
| 入力・環境照合 | 3.199 | — |
| 8月1日（本計算2.286／0.010秒、独立検算と保存を含む） | 5.411 | 375.79 |
| 8月全体（本計算0.288／0.264秒、保存を含む） | 1.396 | 388.07 |
| 別プロセスの両期間読戻し | 4.991 | 315.43 |

ワーキングセットは各工程終了までのプロセスピーク。出力合計1,407,675バイト。焦点テスト99件成功。無遮蔽・建物・屋上NoData・樹冠の1/7/8 m経路、正値、太陽高度の境界、DNI閾値、対象ゼロ、時間加算と差分を確認した。既存B2の描画に非推奨・Agg非対話表示の警告36件があった。

既存の固定B1/B2は5マップが全セルで一致。R5-Aは33診断配列と23成果のSHA、R5-Bは日間・月間それぞれ16診断配列と6成果のSHA、および `weather.json` が再計算と一致した。既存R3の18ファイル、既存R5-A/Bの評価成果・報告・読戻しのSHAを照合した。回帰結果は `data/work/r5c-283/regression.log` に保存した。

## 再実行と証拠

通常のPowerShellから既存独立venvを指定する。`$out` は新規ディレクトリ。保存済みのR3モデルとR5-BのEPW取得記録を使う。

```powershell
$p = 'data/work/voxcity-190-259/code/.venv/Scripts/python.exe'
$pair = 'data/work/r3-267-komae-final'
$audit = 'data/work/voxcity-190-259/installed-source-comparison.json'
$receipt = 'data/raw/weather/r5b-281-chofu/receipt.json'
$out = 'data/work/r5c-replay/komae'
$env:PYTHONPATH = (Resolve-Path src).Path
$env:NUMBA_NUM_THREADS = '2'
& $p -B -m ouem.r5_sunlight_hours run $pair $audit $receipt $out
& $p -B -m ouem.r5_sunlight_hours read $out
```

実機の保存先は `data/work/r5c-283/komae`。`day`／`month` の各フォルダに6枚のGeoTIFF、比較図、時刻選択、実格子・観測点・指標のNPZ、来歴・条件・統計・資源・SHAを含む `report.json`、独立 `readback.json` を保存した。

| 証拠 | SHA-256 |
| --- | --- |
| `day/report.json` | `c3fb891a0732799ff072e5c3ea9333d9871a483bd654d43782c4ec7a9d8f23ab` |
| `day/schedule.json` | `19c4996f0ae918ac58bc352f957c7beb08efce14187d71776ab7ff9116cef89b` |
| `day/diagnostics.npz` | `eba5bd2e2f0b551714f0ff5b6e9c512f74458b9af52de881e3098588a09a77bd` |
| `month/report.json` | `bdf8576c7ca45c1ffe8678cbe0e1dc58b8d7f4686e475f692178ec42bbf440b5` |
| `month/schedule.json` | `e0219dffd8e3a582ab3e5d34452b3ce80b846c6667f1ee08914ec342841d0d8e` |
| `month/diagnostics.npz` | `84e4a6310698eab8f5b32be86be7cd701fcbf0896f1ab24cff3dafd0ba2d4d5d` |
| `day/readback.json` と `month/readback.json` | `3b178def09e7f11174285c64e13a19a5a17ae17d2723e1b847676407e29da63a` |
