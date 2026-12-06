# OUEM Concept & Architecture v0.5 — 第2世代

2026-12-03 JST、[PR #251](https://github.com/iwamoto31206803-max/open-urban-environment-model/pull/251)の承認・マージにより、第2世代の上位設計として正式登録された。[Concept v0.4](OUEM_Concept_Architecture_v0.4.md)は第1世代の方式と継承するB1/B2の参照元。[Roadmap v0.3](planning/OUEM_Integrated_Roadmap_v0.3.md)は開発計画を定める。技術到達、科学的妥当性、正式な契約・受入、利用権利は各々の根拠により判断する。[登録記録](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/250#issuecomment-7362024926)

## 1. 目的

利用可能な地理空間データとOSSを用いて、都市樹木が人の生活環境にもたらす機能を面的に評価するオンデマンド型の枠組みを提供する。利用先はグリーンインフラの計画・設計・管理・社会実装とし、3D都市モデルは日射や樹冠の視認を評価する手段とする。

## 2. 都市ベースモデルと責任分界

```text
PLATEAU CityGML（建物・TIN地形）→ VoxCityGML公開API → 直接3D都市ベースモデル
OUEM Canopy Envelope ────────────────────────→ 共通ベースへ適用
                                               → Current／No-Canopy
                                               → VoxCity B1／B2 → GIS・科学的解釈
```

この経路を第2世代の設計上の主経路とする。既存PoC-P1の証拠は4棟の詳細LoD2を扱った限定実証であり、都市ベースモデルの公開API、TIN、Canopy統合の技術到達と正式受入は今後の判断となる。[P1設計終了記録](reviews/OUEM_VoxCityGML_P1_Architecture_Closeout_20261110.md)

- **OUEM** はソースの適格性・来歴・利用条件、調査範囲、樹冠の生成と意味、シナリオの同一条件、品質検証、GIS成果と解釈を担当する。**OSS** の公開APIで建物・地盤の3D占有、樹冠配置と環境評価を実行する。接続に不足があれば薄い処理を追加する。3Dエンジンの独自開発は対象外。
- Raw／Native／Standard／Adapterは元データ保全、ソース固有処理、共通の意味と品質、エンジンへの接続を分ける考え方として使う。適格性を確認したPLATEAU元データは直接入力できる設計とする。物理変換や中間ファイルの要否は処理ごとに決める。独自Standard Building/Terrain生成、所有地盤の平均化による押出し、汎用エンジン抽象化は主経路の前提に含めない。[Standard Building](OUEM_Standard_Building_v0.1.md)、[Standard Terrain](OUEM_Standard_Terrain_v0.1.md)、[Adapter](OUEM_VoxCity_Adapter_v0.1.md)と[個別受入](acceptance/)は第1世代および適用済み経路の各範囲で効力を維持する。
- 地形・建物の共通ベースと樹冠生成を分ける。土地被覆はPLATEAU luseを初期候補とし、土地利用と物理的被覆の違い、水域指定による地盤補正への影響を確認して選ぶ。CityGML植生の除外とStatic高さ0は試験候補。使った入力と設定を記録し、ベースの保存配列に樹冠占有がないことを確認する。TIN由来DEMの再三角網化・穴補間、地盤ボクセルのDEM補完、水域の平坦化、建物優先の占有は固定ソースでの確認事項。実地での妥当性はR1で検証する。[VoxCityGML固定ソース](https://github.com/kunifujiwara/VoxCityGML/tree/19628c033b1cbbbdee80fe781f516672765d1eee) [PLATEAU利用事例](https://isprs-annals.copernicus.org/articles/XII-4-W1-2026/137/2026/)

## 3. Canopy Envelope

OUEM独自の共通地理空間契約はCanopy Envelopeを中心に据える。詳細仕様は実証の結果を踏まえて審査する。[Standard Canopy案](OUEM_Standard_Canopy_v0.1_Draft.md)はDRAFT、[既存Height Envelope](CHM_Height_Envelope_PoC_v0.1.md)は適用範囲付きの実装と証拠として参照する。

- BaselineはMeta CHMv2と簡易CR。航空写真のマスクで水平判定を改善する経路、点群で上下端・鉛直構造を改善する経路を段階的に検証する。独立リポジトリの樹冠研究は並行し、主経路の着手条件から外す。ポリゴンや3D meshは用途に応じた派生出力とする。
- 水平におけるモデル上の存在・不存在・判定不能と、高さの有効性を別に持つ。表現のPrimary／Derivedと根拠のObserved／Estimated／Interpolatedも別に記録する。推定上下端について絶対Z、HAG、鉛直基準、対象時点・推定根拠、絶対Z算出に用いた地盤を追跡する。
- 元TIN、補間DEM、格子上の地盤ボクセルの上面、モデルの鉛直原点 `voxel_min_z`（格子底面）を区別する。HAGを絶対Zへ接続する地盤の選択は実証で判断する。実座標、鉛直容量と樹冠の切断、建物・地盤の占有保持を確認する。上流 `reapply_canopy` を候補とする場合は、APIがHAGを受け取るためEnvelopeの絶対Zとの対応を記録し、in-place更新、south-up、shape不一致時の補間、CityGML植生保持、固定Z容量を明示的に確認する。元ベースを保全し、再登録や切断を暗黙に許容しない。[固定版の樹冠再適用](https://github.com/kunifujiwara/VoxCityGML/blob/19628c033b1cbbbdee80fe781f516672765d1eee/voxcitygml/reapply.py)

## 4. 空間と比較

ソースの配布単位を尊重し、必要な範囲を読んでAOIを一括処理することを優先する。評価対象、データ読込範囲、地形や遮蔽物を含むモデル範囲、GIS出力範囲を区別する。行政界は結果の抽出・集計に用いる。実格子の原点・軸方向、XY座標・CRS、鉛直基準、解像度、セル中心・底面を記録し、対応は実座標で検証する。バッファの十分性は評価方向と用途に応じて検証する。分割、CPU/GPU、1 m/2 mは広域化上の必要性に応じて比較する。

| 評価 | 第1世代から継承する初期参照指標 |
|---|---|
| B1 | VoxCity CPUの水平面瞬間直達日射強度（W/m²）。モデル上の低減量は **No-Canopy − Current**。固定太陽・DNIの既存実験と実日時・気象・期間評価を区別する。[B1技術記録](status/B1_TECHNICAL_MILESTONE_CLOSEOUT.md) |
| B2 | VoxCity CPUの無次元weighted first-TREE view index。写真式緑視率、二値ヒット率、標準Greenモード、GPU指標は測定量や計算を個別に扱う。[B2技術記録](status/B2_TECHNICAL_MILESTONE_CLOSEOUT.md) |

定義・既存設定の根拠は[Concept v0.4 §7](OUEM_Concept_Architecture_v0.4.md#7-phase-b既存ossによる環境指標)。比較では同じ実観測点XYZ、有効マスク、格子、選定APIの外部条件、非樹冠占有を使い、意図した樹冠差を確認する。観測位置の実高さ、適用条件と有効ゼロ、判定不能、有限領域や未支持の影響を明記する。未知とAIR／不存在を区別する。

## 5. QAと保存

| QA領域 | 確認する内容 |
|---|---|
| 入力 | 版・ID・来歴、被覆・欠損、時点、水平・鉛直基準、権利 |
| モデル | 実格子、建物と地盤の位置・占有、補間と水域、樹冠状態・上下端・容量 |
| シナリオ | 無樹冠ベース、建物・地盤の不変性、TREE差分、非対応・判定不能の扱い |
| 評価 | 観測点の一致、方向・外部条件と支持、再現性、数値と空間のQA、GIS読戻し |

重大な不整合は処理を止めるか、根拠と影響範囲を明示して扱う。除外やデータ不足が他セルからの光線に及ぼす影響も評価する。根拠を欠く修正や閾値緩和を避ける。日常の自動QA、技術マイルストーン、正式利用範囲の承認を区別し、承認記録の粒度は利用単位に合わせる。個別中間ファイルの受入文書は一律に求めない。

Sources／Models／Results／Recordsは保存のための論理分類とし、既存形式を優先する。元形式と手動取得を許容し、モデルはVoxCity HDF5を候補にsave/load・必要なextrasの読戻しを検証する。GISはGeoTIFF／GeoPackage、設定・来歴・QAはJSON等を使う。ソース版・IDと必要なSHA、処理条件、OSSの版／commit、結果の同一性を、再現・検証・再利用に必要な範囲で残す。ディレクトリやDBを先行固定しない。Study Area、Source Reference、Base City、Scenario、Evaluationは既存形式、実行設定、必要最小限のメタデータで表現し、Canopy Envelopeと合わせた六つの独立契約や実装パッケージを一律に設けない。

## 6. 適用の境界

PLATEAU未整備地域、GSI点群からの独自建物生成、3次元電子国土基本図、DEM置換、他エンジンへの汎用化、全国事前整備は当面の主経路の外に置き、需要と証拠に応じて検討する。配信カタログは候補抽出に使い、対象AOIの被覆・データ取得可否・TIN品質は現物で確認する。開発は[Development Principles P1〜P6](OUEM_Development_Principles_v0.1.md)を継承する。[PLATEAU作業手順](https://www.mlit.go.jp/plateaudocument02/) [公式カタログAPI](https://api.plateauview.mlit.go.jp/datacatalog/plateau-datasets) [VoxCity固定ソース](https://github.com/kunifujiwara/VoxCity/tree/fa212656305328a9a657973bae26f352bfe813bc)
