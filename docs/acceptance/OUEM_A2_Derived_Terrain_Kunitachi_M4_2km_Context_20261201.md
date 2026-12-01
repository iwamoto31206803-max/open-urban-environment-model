# 国立市周辺2.2 km処理域の由来付きTerrain個別受入

| 項目 | 決定 |
| --- | --- |
| Status | **ACCEPTED** |
| Standard output SHA-256 | `bbf4ca5379ce7578c2e5774b34db706b41a0b6a1506fd96efa165ce76a728f4b` |
| Derived profile | `ouem-derived-tama-standard-terrain/v0.1` |
| Derived manifest SHA-256 | `e4af01b5aeb53ecd2a89ef89b3d2b7f367a83a9680ec0789acd06a745719b8ce` |
| Mosaic manifest SHA-256 | `b7b38d5d3d8b8b7555662c602d7271b0e7e1f060dfb77196c8037945b233ff26` |

[Issue #242の条件付き承認](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/242)に基づき、`data/work/m4-stage4-inputs-242/terrain-review/` の上記TIFFと由来manifestの一組を対象とする。EPSG:6677 `[-36100,-34800,-33900,-32600]`、4,400×4,400・0.5 m、北上、Float32、単バンド、NoData −9999。保存東京都多摩DEM56枚の原本、取得receipt、元タイル逆引きをSHAで結んだ。既存モザイク／由来付き経路で全19,360,000セルを再読込照合し、欠測・範囲外・重複セル0。整列した原本値とマスクを保持し、補間や優先順位を適用していない。

T.P.は提供元宣言。現地精度、基準の実現・時点、CHM推定地盤との一致は未検証。候補Cで確認されたDEM継ぎ目の成因も未解決。統合モデルの受入、他のTerrain、科学的妥当性に適用しない。`terrain_integration_ready=false`。[Stage 4入力準備](../planning/OUEM_Kunitachi_Data_Source_Preflight_v0.1.md)
