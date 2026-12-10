# R5-B 狛江120 mの累積全天日射量

[Issue #281](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/281) の限定技術実証。基準main `716cd5c46e82f749d2df3b6755bee25e37e62885`。**典型年8月1日24時間と8月全体744時間のCPU評価およびGeoTIFF 8枚の読戻しが成立した。** 科学的妥当性・正式Acceptanceは **NOT_VERIFIED**。旧M4 Stage 4は **PAUSED/BLOCKED**、`terrain_integration_ready=false`。[第2世代設計](../OUEM_Concept_Architecture_v0.5.md)・[開発計画](../planning/OUEM_Integrated_Roadmap_v0.3.md)

## 気象原典と適格性

Linda K. Lawrie、Drury B. CrawleyのClimate.OneBuilding.orgが公開する `JPN_TK_Chofu.AP.476830_TMYx.2011-2025.zip` を2026-12-10 22:40 JSTに取得した。2026年版TMYxはNOAA NCEI ISDの毎時気象をもとにTMY／ISO 15927-4手法で典型月を選び、Oikolab提供のERA5再解析日射を対応させている。このEPWの8月は2018年表記。典型年全体は7つの年の月から構成される。[日本一覧](https://climate.onebuilding.org/WMO_Region_2_Asia/JPN_Japan/index.html)・[配布元のデータ説明](https://climate.onebuilding.org/sources/default.html)

配布元はシミュレーション向けの取得・利用を案内し、サイトには権利留保の表示がある。今回の原典はローカル実験に使用し、ZIP・EPWはGit管理外に保全した。利用権利の拡張は未評価。[配布元の案内](https://climate.onebuilding.org/about/default.html)・[取得URL](https://climate.onebuilding.org/WMO_Region_2_Asia/JPN_Japan/TK_Tokyo/JPN_TK_Chofu.AP.476830_TMYx.2011-2025.zip)

| 原典 | バイト | SHA-256 |
| --- | ---: | --- |
| 配布ZIP | 420,404 | `8813527fae47022617926ba27df94f97e648bd39af2caed87f67fe8d3679f9d5` |
| EPW | 1,602,103 | `bb6b64410ac48e31543a8c6641127890ca58945a12dff7cf7057c7ec2e50c17e` |

EPWの地点は `Chofu.AP`／WMO 476830、東経139.5330°・北緯35.6670°、標高44.0 m、UTC+9。太陽位置には、R5-Aと同じ実セル中心平均から算出した狛江代表点（東経139.5843114602°、北緯35.6403559440°）を使用した。地点間はWGS84測地距離5.507 km。時間帯はEPWに従いJST（+9）を明示した。[R5-A実験記録](R5A_KOMAE_INSTANT_SOLAR_20261208.md)

- `DATA PERIODS` は1期間・毎時1行・1/1～12/31。夏時間指定なし、2月29日なし。生の月日・Hour順を8760時間の典型暦と照合し、欠落・重複0。Hourは1～24、Minuteは全行30。DNI/DHIの欠測コード・負・非有限は0行。固定版公開EPWリーダーの全8760行と独立読取りの年・月日・時刻・DNI/DHIが完全一致した。
- 固定版はMinuteを参照せず、Hour−1を期間開始時刻として扱う。EPWのDNI/DHIはWh/m²。1時間間隔ではその1時間の平均W/m²と数値が等しい。継承した代表時刻で太陽位置を求め、その1時間を加算した。[EnergyPlus EPW仕様](https://energyplus.net/assets/nrel_custom/pdfs/pdfs_v24.2.0/AuxiliaryPrograms.pdf#page=64)・[固定版EPWリーダー](https://github.com/kunifujiwara/VoxCity/blob/06f1d06791bdf57b09615f3c83d48192a783a518/src/voxcity/utils/weather/epw.py#L94)
- 暦月日で先に絞り、累積APIの開始・終了を `08-01 00:00:00`～`08-01 23:00:00` または `08-31 23:00:00` と指定した。8月は2018年の連続744時間。先頭年を基準にする上流の通算日フィルターで入力が変わらないことを、APIが実際にAstralへ渡したUTC時刻列と直達呼出しで両シナリオとも照合した。[固定版累積API](https://github.com/kunifujiwara/VoxCity/blob/06f1d06791bdf57b09615f3c83d48192a783a518/src/voxcity/simulator/solar/temporal.py#L212)

| 入力・上限 | 8月1日 | 8月全体 |
| --- | ---: | ---: |
| 選択レコード数 | 24 | 744 |
| DNI／DHI合計 Wh/m² | 6,748／1,650 | 144,103／54,927 |
| 太陽高度0°以下の時間数 | 10 | 329 |
| 高度0°以下で正のDNI／正のDHIの行数 | 0／1 | 0／28 |
| 高度0°以下のDHI合計 Wh/m² | 6 | 87 |
| 無遮蔽水平面の積算上限 kWh/m² | 6.595607 | 155.848102 |

正の地平線下DHIは8月1～28日の19:00の入力で、該当する太陽高度は約−3.29°～−9.56°。DNIは全該当行で0、実行時の有効点の直達もすべてゼロだった。DHIは固定APIの散乱計算に原値を使用した。その散乱寄与のセル最大は両シナリオで日間5.55、月間80.475 Wh/m²。夜間・薄明のDHIの現地妥当性は未検証。

## 計算と検証

R5-Aと同じ `data/work/r3-267-komae-final/` のCurrent／No-Canopy HDF5・保存診断・報告を使用。120×120×13層、1 m格子、EPSG:6677。実XYZ、格子、非TREE占有、共通観測点7,511点が保存基準と一致した。除外6,889点、中央60 mの観測点2,166点。入力SHAを計算前後と別プロセスで照合した。[保存入力SHAと来歴](R5A_KOMAE_INSTANT_SOLAR_20261208.md#保存入力と評価条件)

`get_cumulative_global_solar_irradiance` の `use_sky_patches=False`、1時間、DNI/DHI倍率1。k=.6、LAD=1、要求観測高1.5 m、屋上除外。SVFは `grid` 120×20、仰角0～90°。CPU 2スレッド。各期間・シナリオの各時刻の直達マップと共通単位散乱マップのshape・有限値／NaNマスク・範囲を、上流が積算する前の公開API呼出しで検証した。毎時の散乱はその有限なSVFと検査済みDHIの積。8月1日は独立に直達と単位散乱の公開APIを呼んで1時間ずつ加算し、累積APIとの全観測点での最大絶対差は両シナリオとも0 Wh/m²だった。その後、同一経路を月間へ進めた。

Wh/m²を最後に一度だけ1,000で割った。低減量はNo-Canopy−Current。低減率は対照が厳密に正のセルで `100×低減量/No-Canopy`、対照ゼロと除外はNaN。適用した絶対許容差は既存B1の毎時1e−9 Wh/m²相当を時間数に応じて加えた値で、日間2.4e−11、月間7.44e−10 kWh/m²。全ての有効点で範囲を満たし、月間のCurrent・No-Canopy・低減量は日間以上だった。正の最小対照は日間0.144375、月間4.8061125 kWh/m²。両期間とも対照ゼロおよび許容差以下の正の対照は0点だった。

| 期間・範囲 | Current平均 kWh/m² | No-Canopy平均 kWh/m² | 低減量平均 kWh/m² | 点ごとの低減率の平均 % | 低減量の平均÷対照の平均 % |
| --- | ---: | ---: | ---: | ---: | ---: |
| 8月1日・全域 | 4.339 | 4.798 | 0.459 | 8.77 | 9.56 |
| 8月1日・中央60 m | 5.069 | 5.263 | 0.194 | 3.19 | 3.68 |
| 8月全体・全域 | 97.457 | 108.018 | 10.562 | 8.96 | 9.78 |
| 8月全体・中央60 m | 114.737 | 119.342 | 4.606 | 3.29 | 3.86 |

点ごとの率は各有効地点に等しい重みを与え、平均量の比は対照の積算量を重みとする。固定版のSVFは方向透過率平均で、反射は含まない。有限領域、Hour−1の代表時刻、固定樹冠光学、典型気象と2019年CHMの時点差がある。実気象2026年の再現、路上の実測日射、人体の温熱・暑熱緩和全体は未検証。

別プロセスでHDF5、期間別NPZとGeoTIFF 8枚を照合し、EPSG:6677、軸、affine、実セル中心、値、NoData、成果SHAが一致した。描画affineと実中心の最大距離は0.00197 mm。各期間で比較図を保存した。QGIS GUIでの受入確認は未実施。

## 資源と回帰

GEEKOM-A6、Windows、Python 3.11.9、VoxCity 1.9.0 `06f1d06791bdf57b09615f3c83d48192a783a518`、VoxCityGML 0.3.0 `19628c033b1cbbbdee80fe781f516672765d1eee`、Numba 0.68.1。#259のVoxCity 142・VoxCityGML 29ソース照合を使用した。試験とは別に空のNumbaキャッシュで実験を開始した。任意依存MeshLibなしの上流インポート警告があった。

| 工程 | 壁時計秒 | 最大ワーキングセット MiB |
| --- | ---: | ---: |
| 入力・ソース・気象照合 | 6.619 | — |
| 8月1日合計（API 4.799／0.981、独立検算 1.016／0.977秒、保存込み） | 8.691 | 385.86 |
| 8月全体合計（API 1.628／1.574秒、保存込み） | 3.867 | 392.50 |
| 別プロセスの両期間読戻し | 2.641 | 262.73 |

ワーキングセットは各工程終了までのプロセスピーク。最初のAPI計測にはNumbaの初回起動・コンパイルが含まれる。出力合計は1,773,523バイト。

焦点テスト91件が成功。既知の毎時入力、地平線下のDNI拒否、ゼロ日射、建物遮蔽、樹冠透過、NaN、期間選択と欠測、単位換算、低減率を合成試験で確認した。既存B2の描画に非推奨・Agg非対話表示の警告36件があった。保存狛江モデルの固定B1/B2の5マップとR5-Aの33診断配列を再計算し、保存基準と完全一致。R5-Aの23成果はSHAも一致した。元のR3の18ファイル、元のR5-Aの23成果と報告・読戻しのSHAを照合した。

## 再実行と証拠

通常のPowerShellから既存の独立venvを指定する。`$out` は新規ディレクトリ。取得・ZIP展開で記録した原典のSHAとURLを `receipt.json` に保持する。現在の原典と記録は `data/raw/weather/r5b-281-chofu` にある。

```powershell
$p = 'data/work/voxcity-190-259/code/.venv/Scripts/python.exe'
$pair = 'data/work/r3-267-komae-final'
$audit = 'data/work/voxcity-190-259/installed-source-comparison.json'
$receipt = 'data/raw/weather/r5b-281-chofu/receipt.json'
$out = 'data/work/r5b-replay/komae'
$env:PYTHONPATH = (Resolve-Path src).Path
$env:NUMBA_NUM_THREADS = '2'
& $p -B -m ouem.r5_cumulative_solar run $pair $audit $receipt $out
& $p -B -m ouem.r5_cumulative_solar read $out
```

実機の保存先は `data/work/r5b-281/komae`。`weather.json` にEPW来歴と8月の時刻、DNI、DHI、太陽位置を記録した。`day` と `month` の各フォルダには4枚のGeoTIFF、実格子・観測点・指標のNPZ、比較図、入力・成果・コードのSHAと統計を持つ `report.json`、独立 `readback.json` がある。実行・回帰のログは親ディレクトリに保存した。

| 証拠 | SHA-256 |
| --- | --- |
| `weather.json` | `cc4ec9d03837130bfe6e505b52e7db79083cbedb0bf687f71429b39ce7337575` |
| `day/report.json` | `e359cd00fcc529b704356667edfe7521bfcf597e9480fe330cfd329d43e811f8` |
| `day/diagnostics.npz` | `7cd64c33707bcbb16cc48572d85b431a921db4cd305b00a2fdb9621eb4b3af91` |
| `month/report.json` | `17a4ff6650bf093c6407e4f8442254185b58d5044a66481748e8c1e4e9f9b7c4` |
| `month/diagnostics.npz` | `4850d653cb4e600b43a2d0dc06684f1f056383749045fe974d745dd4d7006c8b` |
| `day/readback.json` と `month/readback.json` | `86d27523bd236057a6311e173c868594c664be616b6a72aa85682b94abf89d69` |
