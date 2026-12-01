# 国立市候補C — 由来付きモザイクTerrainの個別受入

| 項目 | 決定 |
| --- | --- |
| Status | **ACCEPTED** |
| Standard output SHA-256 | `a6b717ef59d0449566796bce99fcb55c47050d3991abbbb83cd8ca874e9609f3` |
| Derived profile | `ouem-derived-tama-standard-terrain/v0.1` |
| Derived manifest SHA-256 | `ddbd96e69f1581f865f3b8691a53198664eab2bf1b246eef2cc2fb1722ac5aec` |
| Mosaic manifest SHA-256 | `8dde25e425cb2d1883778745d89baf449fbb5d5d754bcd6211362796d5ad6383` |

[Issue #236のオーナー判断](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/236) に基づく。対象は `data/work/m4-candidate-c-236/terrain-review/` の上記TIFF・対応manifest一組。候補Cの明示的な由来付き経路における技術適合に限る。

- 9枚の公式原本、取得receipt、保存モザイクおよび元タイル逆引きTIFFをSHAで結び、候補時の全1,248,900値・有効マスクの保存QAを継承した。作成時に構造とタグを照合し、候補TIFFと同一のバイト列をStandard側に保存。出所の扱いは `derived_mosaic` であり、元TIFFは各9タイル。元ファイルと単一タイルNativeの記録を保全した。[準備証拠](../experiments/real_komae_source_h/M4_KUNITACHI_CANDIDATE_C_PREPARATION.md)
- 採用するラスタ表現は [Standard Terrain v0.1 §§1–3](../OUEM_Standard_Terrain_v0.1.md) と同じ単バンド、EPSG:6677、北上0.5 m、Float32、NoData −9999、提供元宣言T.P.。従来の単一原本Native登録を使わず、[由来付きprofile](../../src/ouem/derived_tama_terrain.py) を使用する。Height EnvelopeではTIFFに加え、このprofile名と両manifestのSHAに一致する個別承認を検証する。正式Adapterの適用範囲とv0.1レガシーschemaを維持する。
- 09LD1102／1112境界の3.668 m差は元2枚の近傍値とも一致。モザイクで新しい段差を加えた証拠は得られなかった。発生理由、標高・樹冠・鉛直基準の現地精度、外部遮蔽物、統合適格性は未検証。用途限定のCHM組合せはIssue #236の別判断による。
