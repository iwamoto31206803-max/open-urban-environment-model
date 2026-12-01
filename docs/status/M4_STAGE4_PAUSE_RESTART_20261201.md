# M4 Stage 4 一時保留・復帰チェックポイント — 2026-12-01 JST

[Issue #248](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/248) のオーナー判断により、**2 km級実証を計画的に一時保留**する。研究前の固定基準は #247 マージ後の main [`9da6a7bd4bf79d3e9e79fc1fb0ba0725496c5894`](https://github.com/iwamoto31206803-max/open-urban-environment-model/tree/9da6a7bd4bf79d3e9e79fc1fb0ba0725496c5894)。この文書は復帰の入口とする。正式な [Concept v0.4](../OUEM_Concept_Architecture_v0.4.md)、[開発原則](../OUEM_Development_Principles_v0.1.md)、Raw／Native／Standard／Adapterの分界、個別Acceptanceは各記録の権限と適用範囲を維持する。[文書の責任分界](../OUEM_Documentation_Governance_v0.1.md)

## 到達点と停止点

| 範囲 | 保全する状態・参照先 |
|---|---|
| M0〜M3 | M0の限定基盤、M1の狛江と国立64 mでの限定技術到達、狛江のM2限定CPU技術終了を維持。M1全体・Canopy Standard・M3の現地検証は継続課題。[ロードマップ](../planning/OUEM_Integrated_Roadmap_v0.2.md) [Canopy](CANOPY_CURRENT_STATE.md) [M2終了記録](M2_LIMITED_TECHNICAL_EXIT_CLOSEOUT.md) |
| M4 Stage 1〜3 | 候補A（256 m対象、297×285×47処理格子）で統合とCPU評価、候補C（512 m対象、575×543×53）で複数入力の統合とCPU評価を限定技術終了。保存Current、TREEのみ除き一致するNo-Canopy、B1/B2とGISを有限領域の参照事例として維持。[候補A](../experiments/real_komae_source_h/M4_KUNITACHI_CANDIDATE_A_INTEGRATION.md) [候補C](../experiments/real_komae_source_h/M4_KUNITACHI_CANDIDATE_C_PREPARATION.md) |
| M4 Stage 4 | 入力準備済み。EPSG:6677、評価 `[-36000,-34700,-34000,-32700]`、処理 `[-36118,-34800,-33900,-32600]`。実格子2,200×2,218、全4,879,600中心のDEM／CHM／Envelopeが有効、評価内4,000,003中心。9 GML（2025／仕様5.0）、東京都多摩DEM 56タイル、個別受入済みDerived Terrain、Meta CHMv2・CR=.60のEnvelopeを固定。行政界は出力の抽出・集計に用いる。被覆の完全性、外部遮蔽、鉛直基準の実現と現地精度は未検証。100 m余白の十分性も未検証。[入力・実行・診断の記録 §§10–13](../planning/OUEM_Kunitachi_Data_Source_Preflight_v0.1.md#10-stage-4-自治体横断の取得準備) |

統合試行は初回所有ラスタ後、屋根−所有平均地盤が **−0.009596 m** となったLoD1の `53394336/bldg_83ef12a8-8044-4e5e-870f-870ae08bd8f4` で停止した（52セル、競合なし、DEMは09LD1124の1枚）。既存の配置と閾値を維持している。安定化済み所有、統合モデルNPZ／manifest、Stage 4 B1/B2・最終GISは存在しない。225.98秒・1.97 GiBは停止までの実測で、停止時にメモリ枯渇は観測されていない。[#244停止報告](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/244#issuecomment-7311014952)

15,927候補のうち初回所有15,596棟（評価対象13,034、支持周辺2,562）を診断した。周辺331棟は完全支持域外。非正1棟、正でも空区間候補2棟、下端−平均の絶対差3 m超4棟、所有セルDEM幅3 m超40棟、主要フラグの和集合43棟。固定初回格子上で元形状の上下端差と計測高さの各案は3棟の算術上の空区間を解消する一方、絶対屋根上端が0.5 m超移動する棟はそれぞれ952、13,328。計測高さ欠測は46棟で、最終占有・精度に関する結論は保留する。[#246全棟診断](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/246#issuecomment-7312906432) [分布・手法・成果SHA](../planning/OUEM_Kunitachi_Data_Source_Preflight_v0.1.md#13-stage-4-建物と地盤の全棟高さ診断)

状態は **2 km実証 PAUSED、統合 BLOCKED、`terrain_integration_ready=false`、科学的妥当性と正式統合Acceptanceは NOT_VERIFIED**。上記のTerrain個別受入は当該TIFF一件に適用する。[Terrain個別受入](../acceptance/OUEM_A2_Derived_Terrain_Kunitachi_M4_2km_Final_20261201.md)

## GEEKOM-A6の保全台帳

2026-12-01に読み取り専用で確認。パスは保存リポジトリのルート基準。データ・環境はGit管理外。入力パスの全階層を再計算せず、下記の実在・サイズと主要SHAの一致を確認した。

| 保全対象 | 保存先と今回の照合 |
|---|---|
| Stage 4 Building | `data/work/m4-stage4-inputs-242/` と [最終構成](../../config/m4_stage4_final_scene.json) が指す9件のConsumer receiptのSHA一致。Selector、Standard、追加LoD1 contextの参照先は診断manifestから解決。 |
| Stage 4 Terrain・Canopy | `data/work/m4-stage4-final-244/`。56元DEM TIFFの実在・receipt記載サイズ、`mosaic/manifest.json`、`terrain-review/` のStandard TIFF・manifestを確認。Envelope manifestの8入力と3出力TIFFのSHA一致。 `chm/` にcrop・取得記録。元COGは `data/raw/canopy/meta_chmv2/kunitachi-20261030-01/1330021122.tif` と `chm-replay-source/` に同一SHAの別ファイルがある。保存Terrain manifestの `derived_inputs` から元タイル・receipt、Envelope manifestの `input_files` から根拠へたどれる。 |
| 停止・全棟診断 | `data/work/m4-stage4-final-244/integrated/` は `failure.json` 一件。 `data/work/m4-stage4-ground-246/` の初回所有ラスタ・全棟CSV・重心GPKG・分布図・manifest・補足2 JSONを確認。診断manifestが指す58件は実在・サイズ一致。後続の方式比較には保存NPZの初回所有・実中心・DEM・寄与数を使う。 |
| 候補AとC | Aは `data/work/m4-candidate-a-228/` と `data/work/m4-candidate-a-environment-232/`。Cは `data/work/m4-candidate-c-236/integrated-reviewed/` と `data/work/m4-candidate-c-environment-238/`。各manifest記載成果の実在、モデル／環境NPZのSHA、評価入力とモデルmanifestの結び付きを再確認。モデルmanifest SHAはA `a1d323e664f342c780725f4d45230def33f8f7c9970ad34050638eda39a6a0fa`、C `d5e8420028e4358a29200ae7705b86cf20b74cc939a07064e4af2e572c704516`。 |
| M1・M2参照 | [国立市64 m記録](../experiments/real_komae_solar/KUNITACHI_TERRAIN_ONLY_TREE.md#m1-stage-2-bounded-technical-closeout)の初回／反復TREE manifestとNPZ、[狛江M2終了記録](M2_LIMITED_TECHNICAL_EXIT_CLOSEOUT.md)のB1／B2 runは実在を確認。詳細な保存パスと過去QAは各記録に従う。 |

復帰時に最初に照合するSHA-256を示す。その他のファイルは各manifestと[全棟診断の保存表](../planning/OUEM_Kunitachi_Data_Source_Preflight_v0.1.md#13-stage-4-建物と地盤の全棟高さ診断)を使用する。

| 基準ファイル（上記保存先内） | SHA-256 |
|---|---|
| 最終構成のGit blob（LF） | `9f83a3ec9e4343e93352264f18c96deff52190e4269b7ccdf2f9ce0b50f14a24` |
| `readiness.json` | `f409694eee5b887175391774efa3c33f9090bfdd3df9a45589aa23d64075ae64` |
| `envelope/height_envelope_manifest.json` | `c414c4d903a52957614d515633c17e4a95663be8a42a29375f8c12d60abeb0cd` |
| `terrain-review/terrain_standard.tif` | `d13370d21ed1d028d80c76fd1e616f267b04b0d0960f4aba08865d4fb2dc54e2` |
| CHMv2元COG `1330021122.tif` | `a82d9ad5b7fc7b6a96725c7e7e1f2497fb1e10999a31e8056aa68ba3e05f7d9d` |
| `integrated/failure.json` | `00bab3f54c9877a6608d95f1c59f4ccf7cf1f832ac159e860a36060b6588629b` |
| 診断 `manifest.json` | `1ba5f03473845ab7c6eab632b617a99dfde6599e51c4ed04070400220161e94a` |
| `initial_ownership.npz` | `50c57cd4a4d403e2b98b06f3c0507316225880b3026b880a4fdb7afc1621d680` |
| `owners.csv` | `1059478981b3d88ad9ab867cdefe328733ec3386e150198b11a10dc7ad09405b` |
| `source_geometry_profiles.json` | `8952b7373f5a8c3cb97e85c47a70a33c233af9090715a62d6840045815a98088` |

**P1の復帰証拠。** [P1設計終了記録](../reviews/OUEM_VoxCityGML_P1_Architecture_Closeout_20261110.md)のF/S/M/Cは、元LoD2からmerge-only mesh、mesh-only 1 m voxel、同一観測点での日陰比較までの限定成果。private APIを使用し、TIN／公開統合経路／Canopyへの適用は未検証。 `data/work/voxcitygml_p1/` のP1-1a最終2run（b/c）と1b・1c・2b最終2run（各d/e）のmanifest・記載出力が揃う。2bの両manifest SHAは [既存再現性記録](../experiments/voxcitygml_p1/p1-2b/reproducibility.json)の `5e81851c486cb439743971bda0e9459ef2ac504a3a1cf10b12c0de648d075d0f` と一致。記載されたローカル依存152件は実在し、STEP 4-C baseline manifest、Standard GPKG、元屋根監査reportと両runの代表出力のSHAを照合した。101出力の完全照合は既存記録を参照する。[P1-2b実行記録](../experiments/voxcitygml_p1/p1-2b/P1-2b_REPORT.md)

**実行環境。** OUEMの `.venv` はPython 3.11.9／Numba 0.68.0。リポジトリと同じ親ディレクトリの独立 `ouem-voxcitygml-p1` はPython 3.11.9／Numba 0.68.1、MeshLibなし。両方でVoxCity 1.7.0の導入来歴 `fa212656305328a9a657973bae26f352bfe813bc` を確認。P1のVoxCityGML 0.3.0は `data/work/voxcitygml_p1/p1-1a-preparation/source` から導入され、兄弟フォルダ `ouem-voxcitygml-source-p1` のGit HEADは `19628c033b1cbbbdee80fe781f516672765d1eee`。準備ディレクトリの `versions.lock`、`archives.lock`、ソースZIPと展開済みソースは実在する。ソースZIPのSHA-256は `dfb425f7a6c7316f8b3af262f0fa3e15171c58d269bfaa13ef35177c8b15c739`。[P1環境と再現手順](../experiments/voxcitygml_p1/p1-1a/P1-1a_REPORT.md)

**バックアップの状態。** 現機の保存先から復帰に必要な主要ファイルを読み出せる。別ドライブの `OUEM_Archive/` と旧狛江の独立コピーは存在するが、確認できた範囲でStage 4、候補A/C、P1に対応する独立バックアップは見つからなかった。Windowsシステムイメージ内はアクセスできず、復元試験も未実施。CHMの別ファイルは同一ボリューム、P1の反復runも同一ボリュームにある。Gitはコードと文書の復帰手段。将来の別承認で、まずStage 4の固定参照の連鎖・停止記録・診断、次いでA/CとP1の保存モデル・必要入力・環境の来歴を別媒体に保全し、パス対応と主要SHAを記録する。今回確認したStage 4の3作業ディレクトリは合計約2.27 GBで、参照元のrawやA/Cへの依存は別途必要。

## 復帰手順

1. この文書とIssue #248で保留理由・復帰可否を確認する。保存側の既存checkout・入出力をそのまま残し、基準commitを別の作業ツリーに開く。例えば基準commitが取得済みのcloneなら、`git -c core.autocrlf=false worktree add --detach <new-path> 9da6a7bd4bf79d3e9e79fc1fb0ba0725496c5894`。復帰後に研究用ブランチを分ける。
2. 保存側ルートで `Get-FileHash -Algorithm SHA256 <file>` を用い、最終構成→readiness・9 receipt→Standard Terrain・CHM・Envelope→停止・初回所有診断の順に照合する。保存manifestのパスを保持し、移設時は参照先を対応表に記録する。旧 `.m4-244` を含む記録上の一部パスは絶対パス。そこにある構成、Study Area、証拠2ファイル、Terrain受入記録は基準Git blobと同一SHA。通常のWindows CRLF checkoutでは最終構成のSHAが変わるので、復帰時はLFのGit blobを使う。歴史的manifestの書き換えや欠損の推定補完は避ける。
3. 通常PowerShellでOUEMの `.venv/Scripts/python.exe -B --version`、P1は独立venvの同コマンド、上流ソースは `git rev-parse HEAD` で確認する。[実行手順](../../scripts/work/README.md)。既存の [Stage 4診断入口と条件](../planning/OUEM_Kunitachi_Data_Source_Preflight_v0.1.md#13-stage-4-建物と地盤の全棟高さ診断)とP1の実行記録を参照し、研究には保存格子・mesh・モデルを優先する。診断・統合の再実行は別の判断を要する。

## 研究の順序と再開判断

1. **既存証拠の確認。** P1の成果と非公開APIへの依存、元CityGML・Standard・絶対Hの照合を再利用する。VoxCityでは所有地盤を平均化し、押出しには相対区間を使う。VoxCityGMLでは地盤交換の経路によりmeshの再アンカーが異なり、直接mesh占有と相対高ラスタも区別する。これは固定コードを対象とした設計上の確認事項で、実地比較結果はまだない。[VoxCity地盤処理](https://github.com/kunifujiwara/VoxCity/blob/fa212656305328a9a657973bae26f352bfe813bc/src/voxcity/geoprocessor/raster/core.py#L48-L92) [VoxCity区間](https://github.com/kunifujiwara/VoxCity/blob/fa212656305328a9a657973bae26f352bfe813bc/src/voxcity/generator/voxelizer.py#L158-L245) [VoxCityGML再アンカー](https://github.com/kunifujiwara/VoxCityGML/blob/19628c033b1cbbbdee80fe781f516672765d1eee/voxcitygml/terrain/processor.py#L115-L191) [pipeline](https://github.com/kunifujiwara/VoxCityGML/blob/19628c033b1cbbbdee80fe781f516672765d1eee/voxcitygml/pipeline.py#L342-L400) [3D占有](https://github.com/kunifujiwara/VoxCityGML/blob/19628c033b1cbbbdee80fe781f516672765d1eee/voxcitygml/voxelizer3d.py#L300-L415) [相対高さラスタ](https://github.com/kunifujiwara/VoxCityGML/blob/19628c033b1cbbbdee80fe781f516672765d1eee/voxcitygml/buildings/processor.py#L146-L243) [PLATEAU利用事例](https://doi.org/10.5194/isprs-annals-XII-4-W1-2026-137-2026) [LoD1作業手順](https://www.mlit.go.jp/plateaudocument02/tocC/tocC_03/tocC_03_01/tocC_03_01_02/)
2. **別途承認する小領域比較。** 停止棟と通常棟、必要なら標高変動の大きい棟を含む約64–128 m。PLATEAU TINの実在・対象memberと容量・receipt・時点・解像度・被覆を先に確認し、必要分だけ取得する。候補は A＝東京都DEM＋現行2.5D、B＝PLATEAU地盤＋同じ2.5D、C＝PLATEAU建物・地盤のVoxCityGML直接3D、D＝根拠がある場合のみ東京都DEMへの交換と明示的な再アンカー。樹冠と光線計算は初期比較から外す。可能な範囲で同じ物理XY／Z・source IDで原形状、D0、地盤下・露出・浮き、占有、未支持範囲を比較し、地盤ソース・形状・アンカー・格子の影響を記録する。4条件で各要因を独立に決められるとは限らず、いずれも真値とみなす根拠は未確認。
3. **採用・縮小・中止・基準復帰を明示。** 比較ごとに候補・根拠・残る障害・次の限定作業を記録する。API、軸、鉛直基準、ID、LoD、占有の意味、時間・メモリ、保守性を比較し、既存OSSを優先する。VoxCityGML採用を提案する場合も、OUEMは入力来歴・品質・Standard、樹冠、比較条件、GIS・環境指標の説明を担当する。新方式を支持する根拠が不足する場合は既存2.5Dと全棟診断へ戻り、限定した代替配置または未支持の扱いを別途審査する。建物別例外、無断除外・標高補正、未知のAIR化、合格のための閾値緩和は採用条件にしない。妥当な案がなければ保留を続け、A/Cの限定成果を参照する。独立の樹冠セグメンテーション開発は別系統で継続する。
4. **2 km実証の再開。** 具体的な配置方式、支持する入力・地盤・占有の意味、未知と対象外の扱い、異常棟と通常棟を含む実データ試験、実行資源と来歴をオーナーが承認してから再開する。互換な最終領域と保存入力を再利用し、方式変更で影響を受ける成果だけを更新する。Terrain変更時は個別受入範囲も再確認し、Envelopeとソースの紐付けを更新する。まず統合モデルを作り、次に保存モデルからB1/B2、方向別の支持、実観測点高さ、有限領域・自治体集計、ラスタ優先GISへ進む。正式統合AcceptanceとM3の科学検証はそれぞれの条件で判断する。
