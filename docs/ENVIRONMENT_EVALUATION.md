# 保存済みモデルで第2世代OUEMの環境評価を実行する

`ouem.environment_evaluation` は、R3で保存した樹冠あり（Current）と樹冠なし（No-Canopy）の対を使い、JSONで選んだ指標を計算する。狛江120 mと国立96 mの1 mモデルで実証した。都市モデルの生成と樹冠統合には既存の `ouem.r3_city` を使う。[R3のモデル構築手順](experiments/R3_COMMON_E2E_20261206.md#再実行と証拠)・[R5-D実証記録](experiments/R5D_SAVED_EVALUATION_20261213.md)

## 入力と実行

- R3の `current.h5`、`no_canopy.h5`、`diagnostics.npz`、`report.json`、`readback.json` と、報告に記載された保存成果を同じフォルダに置く。信頼できる記録から `report.json` のSHA-256を指定する。実行時に報告の成果SHA、HDF5占有・格子、実XY、共通観測点XYZとマスクを照合する。
- #259のWindows独立venvと `installed-source-comparison.json` を使う。検証済みはVoxCity 1.9.0、VoxCityGML 0.3.0、CPU 2スレッド。
- `cumulative`・`dsh`・`psh` を指定する場合は、R5-Bで保存した調布飛行場TMYxの取得記録・ZIP・EPWを使う。ZIP・EPWの内容と気象時刻を原典と突き合わせる。他の指標はEPWを必要としない。[気象原典と取得記録](experiments/R5B_KOMAE_CUMULATIVE_SOLAR_20261210.md#気象原典と適格性)

通常のPowerShellでリポジトリのルートから実行する。`run` の出力先には新しいディレクトリを指定し、`read` を別プロセスで実行する。

```powershell
$p = 'data/work/voxcity-190-259/code/.venv/Scripts/python.exe'
$env:PYTHONPATH = (Resolve-Path src).Path
$env:NUMBA_NUM_THREADS = '2'
$out = 'data/work/evaluation-komae'
& $p -B -m ouem.environment_evaluation run config/evaluation/komae.json $out
& $p -B -m ouem.environment_evaluation read $out
```

[狛江設定](../config/evaluation/komae.json)と[国立設定](../config/evaluation/kunitachi.json)は全指標を選ぶ例。保存先や指標を変える場合はコピーして編集する。JSON内の相対パスは設定ファイルの位置が基準。絶対パスも使える。例えば固定B1だけなら `metrics` を `["b1"]` とし、`saved_pair`、`saved_report_sha256`、`source_audit` を指定する。

## 指標と設定

| `metrics` の値 | 評価と出力単位 | 追加の設定 |
| --- | --- | --- |
| `b1` | 固定の水平面瞬間直達とNo-Canopy−Current、W/m² | 方位135°・高度35°・DNI 800の既存条件 |
| `b2` | 固定CPU weighted first-TREE view index、無次元 | 既存の方向・仰角・樹冠条件 |
| `instant_direct`、`instant_diffuse`、`instant_global` | 日時指定の水平面直達・散乱・全天と各低減、W/m² | `instant.date` と `times_jst`、直達に `dni_w_m2`、散乱に `dhi_w_m2`、全天に両方 |
| `cumulative` | 累積全天、低減量 kWh/m²、低減率 % | `weather.receipt`、`weather.receipt_sha256`、`weather.periods` |
| `dsh`、`psh` | CPU直達APIによる日照時間と減少、h | `cumulative` と同じ気象・期間設定 |

- 瞬間値はJSTの同一日付で `HH:MM` を1件以上指定する。太陽高度が正の時刻を扱い、DNI/DHIは有限の非負値。全天を選ぶと両成分を計算して合算し、指定時刻の少なくとも1件で公開全天APIと照合する。依存成分は診断NPZに含める。GeoTIFFと集計表は選択した指標を出力する。散乱は同一DHIの各時刻で共有する。
- 期間は名前付きの `{"start":"08-01","end":"08-31"}` で指定し、両端の暦日を含む。保存EPWの1時間・JST・Hour−1を使用し、年越し、2月29日、選択範囲内の原典年混在、欠測・重複を拒否する。典型年の日付を実気象年に置換する処理はない。地平線下の正DNIは停止条件。地平線下DHIは監査結果に残し、累積の散乱で原値を使う。
- DSHは太陽高度が正の時刻、PSHはその中で遮蔽前DNIが120 W/m²以上の時刻。両方を選ぶとDSH対象の単位DNI直達を共有し、PSHだけならPSH対象だけを計算する。観測点の正値判定とCPU固有の樹冠打ち切りはR5-Cを継承する。累積低減率は、対照が正の点で低減量÷対照×100とし、対照がゼロの点はNaN。[R5-Cの追跡・日照規則](experiments/R5C_KOMAE_SUNLIGHT_HOURS_20261211.md#入力と日照の規則)

## 成果と適用範囲

`fixed/`、`instant/`、`cumulative/<期間名>/`、`sunlight/<期間名>/` のうち選択した評価だけが出力される。各フォルダのGeoTIFFはEPSG:6677。`diagnostics.npz` に評価配列と実セル中心、観測点XYZ・マスクがある。`report.json` は単位、条件、統計、入力・コード・成果のSHAを記録する。日照時間の `schedule.json` には選択した日時列と太陽角、DNIがある。出力先直下の `report.json` は全工程の完了後に作成する。

`read` は元の設定・モデル・必要な気象入力を再照合し、式とマスク、GeoTIFFの格納順、affine、実中心、値、NoData、SHAを検証する。完了すると出力先直下に `readback.json` を作る。入力は実行時と同じパスで参照できる状態にする。

既存の `ouem.r3_city` と `ouem.r5_instant_solar`、`ouem.r5_cumulative_solar`、`ouem.r5_sunlight_hours` の実験入口は、各記録の手順で再現できる。共通入口はその評価関数を利用する。国立の代表気象としての調布EPWの適格性、実測との対応、科学的妥当性・正式Acceptanceは未検証。気象の典型年、有限モデル、CPU光学と刻みの制約は各実験記録を参照する。
