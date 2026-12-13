# R5-D 保存済みモデルの共通環境評価

[Issue #285](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/285) の限定技術実証。基準main `167ec6a099aae496423155291b1f12b557d27fa7`。科学的妥当性・正式Acceptanceは **NOT_VERIFIED**。旧M4 Stage 4は **PAUSED/BLOCKED**、`terrain_integration_ready=false`。Roadmapの樹冠改善・独立検証は別段階。[利用者ガイド](../ENVIRONMENT_EVALUATION.md)・[第2世代設計](../OUEM_Concept_Architecture_v0.5.md)・[開発計画](../planning/OUEM_Integrated_Roadmap_v0.3.md)

## 設計と使用した入力

`python -m ouem.environment_evaluation run <JSON> <新規出力先>` と `read <出力先>` を共通入口とした。JSONは既存ファイルの場所・報告SHAと評価条件を指定する。R3は引き続き都市モデル構築を担当する。共通入口はR3保存対を一度検査し、R2の固定B1/B2、R5-Aの瞬間、R5-Bの累積、R5-Cの日照時間の評価関数を呼ぶ。気象・太陽角は期間ごとに一度読み込み、累積と日照で共有した。各評価の比較・監査を再利用し、別の放射計算器は加えていない。旧R5-A/B/Cの入口は元の場面・既定条件を再現するため維持した。

R3記録の `r3-261-{kunitachi,komae}-final` と後続の `r3-267-{kunitachi,komae}-final` を現物で照合。両地域とも2本のHDF5と診断NPZのSHAが一致した。実験は後続の `r3-267-*` を使用し、各設定にその `report.json` のSHAを記録した。報告から形状・範囲・有効点数を得て、記録済み成果SHA、1 m格子、実座標、中央半分ROI、HDF5内の非TREE占有、保存観測点XYZとマスクを確認した。[R3成果の記録](R3_COMMON_E2E_20261206.md#再実行と証拠)・[狛江設定](../../config/evaluation/komae.json)・[国立設定](../../config/evaluation/kunitachi.json)

| 対象 | 形状 | 観測点 全域／中央 | 代表点（東経、北緯） |
| --- | --- | ---: | --- |
| 狛江 | 120×120×13 | 7,511／2,166 | 139.5843114602°、35.6403559440° |
| 国立 | 96×96×21 | 4,787／1,078 | 139.4545365036°、35.6959295657° |

既存の調布TMYx取得記録（SHA `799cc0676681fb2ae9cb3970f09d4443fee28a0a02c6188a14437190d6ded7cd`）、ZIPとEPWを両地域で照合した。非閏年典型暦、Hour−1・JST、原典年2018の8月1日24行と8月全体744行を使用。累積APIへの時刻列と入力を確認した。両地域で地平線下の正DNIは0行、地平線下DHIは日間6・月間87 Wh/m²で原値を散乱に使用。国立の代表気象としての適格性は未検証。瞬間は2026-08-01 09:00／12:00／15:00 JST、DNI 800／DHI 150 W/m²。[R5-Aの固定条件](R5A_KOMAE_INSTANT_SOLAR_20261208.md#保存入力と評価条件)・[R5-BのEPW原典SHAと時刻検査](R5B_KOMAE_CUMULATIVE_SOLAR_20261210.md#気象原典と適格性)

## 実測結果

| 全域の平均 | 狛江 | 国立 |
| --- | ---: | ---: |
| 固定B1の低減 W/m² | 25.214 | 19.692 |
| 固定B2のCurrent（無次元） | 0.042955 | 0.033068 |
| 瞬間全天の低減 09時／12時／15時 W/m² | 50.538／64.542／51.477 | 43.847／52.924／40.859 |
| 8月1日の累積全天 Current／No-Canopy／低減 kWh/m² | 4.339／4.798／0.459 | 4.003／4.367／0.364 |
| 8月全体の累積全天 Current／No-Canopy／低減 kWh/m² | 97.457／108.018／10.562 | 90.637／98.977／8.340 |
| 8月全体の累積全天の点ごとの低減率の平均 % | 8.962 | 7.099 |
| 8月1日の日照時間減少 DSH／PSH h | 0.108／0.059 | 0.198／0.187 |
| 8月全体の日照時間減少 DSH／PSH h | 2.819／1.491 | 6.259／4.815 |

狛江の固定・瞬間・累積・日照の全46指標配列と対応GeoTIFFのSHAがR3・R5-A/B/Cの保存基準に一致した。国立の固定5指標もR3と一致。両地域とも実格子・観測点配列を保存基準と照合した。新しい報告と診断NPZは統合入口の来歴・格納範囲を反映する。

国立は独自の実座標から太陽位置を計算した。瞬間の公開全天APIとの比較、累積日間と毎時独立加算、DSH/PSH日間と独立集計は全セルで差0（狛江も同じ）。月間は全対象のマスク、範囲、日間との整合を確認。DSH／PSHの対象時刻数は両地域とも日間14／12、月間415／301。各地域46枚のGeoTIFFを別プロセスで検査し、軸・EPSG:6677・affine・実中心・値・NoData・SHAを照合した。表示affineと実中心との差は全成果で1.97 µm以下だった。QGIS GUIでの受入確認は未実施。

国立の追加実行は `instant_direct` と `psh` のみを選択し、瞬間日時を2026-08-02 10:15 JST・DNI 640、EPW期間を8月2日にした。GeoTIFFは各3枚で、PSHは11時刻／シナリオだけを直達計算した。EPW設定を持たない `b1` 単独実行では3枚を出力し、R3固定B1と一致した。

旧R5-A/B/Cの `run` と `read` も狛江で実行し、診断配列と53成果のSHAが保存基準に一致した。R3の `read` は保存成果のコピーを使い再実行した。焦点テスト108件成功。報告SHA不一致、未対応設定、年混在の拒否、指標選択と不要APIの省略を試験した。上流の任意依存MeshLibのインポート警告と、既存B2の非推奨・Agg非対話表示のpytest警告36件があった。厳密比較の結果は `data/work/r5d-285/verification.log` に保存した。

## 資源・再現・保存

GEEKOM-A6、Windows、Python 3.11.9、固定VoxCity 1.9.0とVoxCityGML 0.3.0、CPU Numba 2スレッド。狛江の開始時は空の専用キャッシュ、国立はそのキャッシュを再利用した。次は壁時計秒とプロセスピークで、`run` には入力検査・計算・保存を含む。

| 対象 | 入力検査 s | run s／ピーク MiB | read s／ピーク MiB | 全出力 bytes |
| --- | ---: | ---: | ---: | ---: |
| 狛江 | 10.647 | 54.997／376.92 | 8.408／311.39 | 4,010,327 |
| 国立 | 7.020 | 31.228／317.96 | 7.801／309.09 | 2,795,330 |
| 国立の選択・日時変更 | 6.825 | 7.494／313.96 | 7.316／305.60 | 470,037 |
| 国立B1のみ | 3.287 | 6.794／308.36 | 3.742／253.93 | 232,450 |

実行コマンドは利用者ガイドの `run config/evaluation/komae.json data/work/r5d-285/komae` と `run config/evaluation/kunitachi.json data/work/r5d-285/kunitachi`、各出力への `read`。追加設定・ログは `data/work/r5d-285` に保存。基準成果・原典・実行先はGit管理外。有限領域、観測点と固定樹冠光学、太陽時刻・典型気象、CPU固有の正値・打ち切りの制約を継承する。[再実行手順](../ENVIRONMENT_EVALUATION.md#入力と実行)

| 実機証拠 | SHA-256 |
| --- | --- |
| `komae/report.json` | `0c2b32418ed3acd5eea4a493d8c9c4e1e9a072585c76fd3706d0c4d3071abf9e` |
| `komae/readback.json` | `b3d62edbe1991c79ac48321a3c45bf664afe100b5a0141697dcdda6d9639f9f5` |
| `kunitachi/report.json` | `944ebc52da4b77af74d1c55f58b6756935b24b50ae14b74e58baf0c829985d0b` |
| `kunitachi/readback.json` | `15369bac570019634eaa0006df5eb6ec21b71015dba87d68af783ae667819eed` |
