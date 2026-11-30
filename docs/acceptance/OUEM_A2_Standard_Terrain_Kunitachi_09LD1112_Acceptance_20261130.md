# 国立市 09LD1112 — Standard Terrain v0.1 個別受入

| 項目 | 決定 |
| --- | --- |
| Status | **ACCEPTED** |
| Standard output SHA-256 | `95bb96b1845fee4257fd64eab7ff18bc924f54e1862013b02f558e7250ad81e1` |

2026-11-30のプロジェクトオーナー判断に基づく。対象は東京都多摩地盤タイル09LD1112から生成した上記SHAのStandard TIFF一件。提供元は裸地標高の基準を T.P. (Tokyo Peil / Tokyo Bay mean sea level) と宣言している。受入範囲は来歴、格子・標高値・マスクの保存、Terrain v0.1への技術適合。測量精度、鉛直基準の実現・時点、CHM推定地盤との一致は未検証。[判断記録](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/226) [東京都の出典](https://catalog.data.metro.tokyo.lg.jp/dataset/t000029d0000000020)

- RAW SHA-256 `08251a4fad3de3cf6962217b0214fc1764b2066412b9d50d2ca27c95bde77a1b`、取得receipt `047d6844f76d2b086f04379c81d5823e606ffefaf93b9d8e25b22a455819f381`、Native manifest `01745fba67c03f1033d8297efebb887388e09300bc23d89170ddbc7fe9b8ce96`、Standard manifest `abb013a0e3cbb59577057af19b973ec7bf3c2686ad961518a796a40a452d114e`。保存先は `data/work/m4-candidate-a-224-d5f163b4/`。
- 準備時はWindows、Python 3.11.9、main基点 `18a5164a50d4ff63b3d51ca6c499ca22fa61439b`。既存Native／Standard経路で800×600、EPSG:6677、Float32、Affine `[0.5,0,-35200,0,-0.5,-33300]` を保持。全480,000値と有効マスクの一致を再読込で確認し、NoData宣言を `-9999.0` に正規化した。[準備記録](../experiments/real_komae_source_h/M4_KUNITACHI_CANDIDATE_A_PREPARATION.md) [準備PRのWindows・Ubuntu CI](https://github.com/iwamoto31206803-max/open-urban-environment-model/actions/runs/46274714003)
- 今回は保存成果を再ハッシュし、Nativeを再読込した。Standard manifestの保存検証、TIFFの格子・型・NoData、Native・Standard・TIFFタグの `source-declared` T.P.を照合した。
