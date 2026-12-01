# 国立市周辺2 km実証の西側拡張域Terrain個別受入

| 項目 | 決定 |
| --- | --- |
| Status | **ACCEPTED** |
| Standard output SHA-256 | `d13370d21ed1d028d80c76fd1e616f267b04b0d0960f4aba08865d4fb2dc54e2` |
| Derived profile | `ouem-derived-tama-standard-terrain/v0.1` |
| Derived manifest SHA-256 | `741e4433b0d44bb8a6259972b975d90b1a0fd70ba60c0f50ebf42c7f054c4bb4` |
| Mosaic manifest SHA-256 | `9b18fadc420fa4df01a29d19fda0911202af9c72cd12a9181b52ce0af4ce8c7b` |

[Issue #244の条件付き承認](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/244)に基づく。対象は `data/work/m4-stage4-final-244/terrain-review/` の成果一件。EPSG:6677 `[-36118,-34800,-33900,-32600]`、4,436×4,400・0.5 m、北上、Float32、単バンド、NoData −9999。東京都多摩DEMの保存56枚と取得receipt・元タイル逆引きをSHAで結ぶ。19,518,400セルすべて有効。既存QAで元値とマスクの保持、再読込、欠測・重複0を確認した。

T.P.は提供元宣言。実現・時点・現地精度・CHM推定地盤との一致は未検証。継ぎ目も補正していない。この承認は過去の候補域、他のTerrainや統合モデルに適用しない。`terrain_integration_ready=false`。
