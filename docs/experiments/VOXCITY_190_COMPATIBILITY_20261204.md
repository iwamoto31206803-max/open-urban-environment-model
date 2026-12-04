# VoxCity 1.9.0への更新検証 — 2026-12-04 JST

[Issue #259](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/259)の限定比較。基準main `7acd9528c93c1ca54488a56c5792473851f08214`。保存R1/R2、公開APIによる国立R1再生成、固定条件の合成CPU評価が1.7.0と一致した。依存更新候補としてレビューに提出する。R2実データB1/B2、科学的妥当性および正式Acceptanceは別の判断対象。[第2世代設計](../OUEM_Concept_Architecture_v0.5.md) [オーナーのHAG配置判断](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/257#issuecomment-7409576656)

## リリースと実行環境

- 注釈付き正式タグ `v1.9.0` のオブジェクト `efccc11973d574ccd02d42e7a38bff5ac91cb015` は `06f1d06791bdf57b09615f3c83d48192a783a518` に解決。1.7.0 `fa212656305328a9a657973bae26f352bfe813bc` とのローカルGit差分を照合した。CPUシミュレータ、基本voxelizer、HDF5、モデル、方向・投影の対象ファイルに差分なし。高位の通常生成にはデータソース既定値、自動CHMv2取得、フォールバック、既定の建物列樹冠マスクの変更がある。固定VoxCityGMLの直接3D経路と明示的HAG再適用を用い、比較では通常生成の新機能を使わなかった。[上流差分](https://github.com/kunifujiwara/VoxCity/compare/fa212656305328a9a657973bae26f352bfe813bc...v1.9.0) [正式リリース](https://github.com/kunifujiwara/VoxCity/releases/tag/v1.9.0)
- GEEKOM-A6 Windows、普通のPowerShell、Python 3.11.9、CPU／Numba 2 threads。既存P1環境のインストール済みパッケージを二つの新規venvに複製し、両方に同じpytest 9.1.1を導入。候補に正式commitをGit URLから導入し、PEP 610の実commitを照合した。VoxCityの実行ソース1.7.0は136ファイル、1.9.0は142ファイルが各固定Gitツリーと一致した。VoxCityGMLは元P1と両比較環境の29ソースすべてが固定commit `19628c033b1cbbbdee80fe781f516672765d1eee` と改行正規化後に一致。NumPy 2.4.6、Numba 0.68.1、SciPy 1.17.1、GeoPandas 1.2.0、Rasterio 1.4.4、h5py 3.16.0、VoxCityGML 0.3.0は同じ。インストール一覧の差はVoxCityのみ。上流1.9.0の `timezonefinder<9.1` は両版の9.0.0で充足し、両環境で `pip check` は成功した。GIS Pythonは使用していない。
- 元OUEM `C:/dev/open-urban-environment-model/.venv` と元P1 `C:/dev/ouem-voxcitygml-p1` の前後のパッケージ一覧・`pip check`・エンジン導入記録のSHA、保存R1/R2の主要成果のSHA、#258 head `6e9149002a69fc5340b1051fd8069682d44dcfca` を照合した。比較・インストールの出力は `data/work/voxcity-190-259/` に保存。元の実験は、記録にあるコミットのcheckoutと該当する1.7.0環境を明示して再実行する。[国立R1記録](R1_CITYGML_BASE_CITY_20261203.md) [狛江R1記録](R1_CITYGML_LOD2_KOMAE_20261204.md) [R2の固定記録](https://github.com/iwamoto31206803-max/open-urban-environment-model/blob/6e9149002a69fc5340b1051fd8069682d44dcfca/docs/experiments/R2_CHMV2_CANOPY_TRIAL_20261204.md)

## 比較結果

| 対象 | 結果 |
| --- | --- |
| 保存R1の復元 | 国立96×96×21、底面70.66 m、狛江120×120×13、底面22.688 m。占有・dtype・形状、2D／3D実中心、格子情報、DEM、地表分類、建物高・ID・区間、樹冠、必要extrasの値とハッシュが両版で一致。各版で新規HDF5へ保存し、別プロセスで再照合した。新旧エンジン間の再保存バイトも一致した。元ファイルと再保存ファイルのSHAは異なり得る。 |
| 国立R1公開API | 保存入力と全く同じLoD1／TIN／CityGML土地利用、1 m、Static高さ0、読込余白20 m。両版で別々に実行し、元HDF5と同一SHA。診断NPZも元と同一SHA（地盤上面・DEM・元TIN・実中心・建物層・ID）。1.7.0／1.9.0は14.87／16.31秒、ピーク作業セット1,741,885,440／1,742,073,856 bytes。狛江は保存復元を検証した。 |
| 保存HAGのR2再適用 | #258の保存HAG上端・下端 `0.4H`、1 m・CR=.60、固定 `reapply_canopy`。両版で保存Currentと同じ1,917 TREE／653列、No-Canopyと非樹冠占有、原点、共通格子、4,787実XYZ・採否、CurrentのTREE起点177が一致。両シナリオを別プロセスで復元した。 |
| 合成B1 | 方位135°、高度35°、DNI800 W/m²、k=.6、LAD=1、屋上除外、要求観測高1.5 m。Currentと対照のマップ・共通マスク・起点が両版で一致。両シナリオともNaN 7、有限ゼロ20、0–458.861149 W/m²。対照−Currentに負値なし、正の低減あり。 |
| 合成B2 | 固定generic CPU weighted first-TREE、k=.5、LAD=1、120×20等重み、−30°〜+30°、屋上除外、要求観測高1.5 m。CurrentはNaN 7、有限ゼロ10、最大0.2557754。対照は有効281点すべてゼロ。起点・マスク・値の版間最大差0、B1/B2一式を含むNPZも同一SHA。 |

| 主な証拠 | SHA-256 |
| --- | --- |
| 保存および再生成の国立R1 HDF5 | `451685de4668fcff59c6745363ed0dea1dd306f87bffc91cf23b6ed2ab69985c` |
| 国立R1格子診断 | `b4382dcdce1146e06ce31842ce4cb48265339c292877605f65aec084493b0f6d` |
| 保存狛江R1 HDF5 | `901228b1f219b163d7cf47e39b52836815bc762766d118441e281bcd48b57904` |
| R2入力HAG・観測点のNPZ | `c4f7014b7e199b4c47085b85658edf47f950ab751b8c48a11ee32b5e7bc88570` |
| 再適用Current / No-Canopy | `6a9145686dd99ba0352780352d7e25c8bf895824cbbc5885471b0a2a08a18b40` / `f152c396ff4363ed3149b6a1ae1ba7adf2d0a620930ec7c6705a73bdd19664c0` |
| 合成CPUマップと観測点のNPZ | `f84b2db48010b6a12af87bd1b36c884eae3abb52d42b1cbcaaadeaa47cfc4fa` |

## 標準pinと再現手順

新規実行の[依存pin](../../pyproject.toml)を1.9.0とし、既存のPEP 610・RECORD照合を標準pinの合成テストでも使用する。旧実験・Acceptance CLIの1.7.0制約を維持する。テストで旧実験の処理を候補版に対して検証する際は、合成フィクスチャだけで期待pinを候補版へ明示的に差し替える。A3の元入口が1.9.0を拒否することもテストする。Windows／Ubuntuのpytestワークフローは既存設定を使用する。

再現例ではIssue #259のcheckout直下をカレントディレクトリとする。独立した候補 `.venv`、比較用の `../baseline/.venv`、既存実データの入った元 `data/work`、#258固定headの参照checkoutを使う。新しい出力名を選ぶ。

```powershell
$env:PYTHONPATH = 'src'
$env:NUMBA_NUM_THREADS = '2'
$env:MPLBACKEND = 'Agg'
$work = (Resolve-Path '../..').Path
$r2Code = "$work/r2-257-validation/src/ouem/r2_canopy_trial.py"
$harness = 'tests/integration/run_voxcity_release_comparison.py'
foreach ($case in 'baseline','candidate') {
    $python = if ($case -eq 'baseline') { '../baseline/.venv/Scripts/python.exe' } else { '.venv/Scripts/python.exe' }
    $env:NUMBA_CACHE_DIR = Join-Path (Resolve-Path '..').Path "numba-$case"
    & $python -B -m ouem.r1_base_city run "$work/r1-253/dataset" "../$case-r1-new"
    if ($LASTEXITCODE) { throw "R1 failed: $case" }
    & $python -B $harness capture $work $r2Code "../$case-r1-new" "../$case-capture-new"
    if ($LASTEXITCODE) { throw "Capture failed: $case" }
    & $python -B $harness read "../$case-capture-new"
    if ($LASTEXITCODE) { throw "Readback failed: $case" }
}
& .venv/Scripts/python.exe -B $harness compare ../baseline-capture-new ../candidate-capture-new
```

R2再開には更新の独立レビューとオーナー採用判断を先に行う。#258の変更は別作業とし、1.7.0専用入口と保存成果を再現用に残しながら、採用版を明示的に検証する入口でB1/B2を実行する。今回の相等性は限定入力・固定CPU条件に対する結果で、通常生成の自動ソース、既定樹冠マスク、GPU、評価域外の支持は対象外。
