# OUEM Concept & Architecture v0.6 — 第2世代の発展

2026-12-14 JST 更新案。基準main `0ba24d61c45dacfb392ed6f0853ee2e7ea74ae76`（PR #286、R5-D終了）。本版を承認・マージした時点で第2世代の上位設計を更新する。旧 [Concept v0.5](OUEM_Concept_Architecture_v0.5.md) は第2世代への移行時の記録（PR #251）、[v0.4](OUEM_Concept_Architecture_v0.4.md) は第1世代・継承指標の参照元として保全する。[Roadmap v0.4](planning/OUEM_Integrated_Roadmap_v0.4.md) は本Concept登録時の研究計画を記録する。本版は技術到達の更新と研究方向の承認であり、科学的妥当性、正式契約・Acceptance、商用・再配布の承認や個別実験の実行承認を含まない。

現行の研究計画は [Roadmap v0.5](planning/OUEM_Integrated_Roadmap_v0.5.md)。

## 1. 目的

利用可能な地理空間データとOSSを用いて、都市樹木が人の生活環境にもたらす機能を面的に評価するオンデマンド型の枠組みを提供する。利用先はグリーンインフラの計画・設計・管理・社会実装とし、3D都市モデルは日射や樹冠の視認を評価する手段とする。

## 2. 都市ベースモデルと責任分界

```text
PLATEAU CityGML（建物・TIN地形）→ VoxCityGML公開API → 直接3D都市ベースモデル
OUEM Canopy Envelope ────────────────────────→ 共通ベースへ適用
                                               → Current／No-Canopy
                                               → VoxCity B1／B2 → GIS・科学的解釈
```

この経路を第2世代の主経路として維持する。R1〜R3で実PLATEAU建物・TINから無樹冠Base、CHMv2樹冠配置、共通観測点の固定B1/B2、HDF5・GIS読戻しを国立96 m・狛江120 m（1 m）で実証した。R4-Cは別の2048 m四方で固定B1/B2まで完走したが、拡大は保留し、広域の時間評価・十分な遮蔽支持は未検証。R5-A〜Dで瞬間・累積・DSH/PSHと保存対からの共通評価を両小領域で成立させた。[R3記録](experiments/R3_COMMON_E2E_20261206.md)・[R4-C記録](experiments/R4C_CPU_2048_20261207.md)・[R5-D記録](experiments/R5D_SAVED_EVALUATION_20261213.md)。科学的妥当性・正式Acceptanceは NOT_VERIFIED。旧M4 Stage 4 PAUSED/BLOCKED、terrain_integration_ready=false を維持し、旧経路の受入へ遡及しない。

- **OUEM** はソースの適格性・来歴・利用条件、調査範囲、樹冠の生成と意味、シナリオの同一条件、品質検証、GIS成果と解釈を担当する。**OSS** の公開APIで建物・地盤の3D占有、樹冠配置と環境評価を実行する。接続に不足があれば薄い処理を追加する。3Dエンジンの独自開発は対象外。
- Raw／Native／Standard／Adapterは元データ保全、ソース固有処理、共通の意味と品質、エンジンへの接続を分ける考え方として使う。適格性を確認したPLATEAU元データは直接入力できる設計とする。物理変換や中間ファイルの要否は処理ごとに決める。独自Standard Building/Terrain生成、所有地盤の平均化による押出し、汎用エンジン抽象化は主経路の前提に含めない。[Standard Building](OUEM_Standard_Building_v0.1.md)、[Standard Terrain](OUEM_Standard_Terrain_v0.1.md)、[Adapter](OUEM_VoxCity_Adapter_v0.1.md)と[個別受入](acceptance/)は第1世代および適用済み経路の各範囲で効力を維持する。
- 地形・建物の共通ベースと樹冠生成を分ける。実証済みの経路はPLATEAU luse、CityGML植生を入力しない無樹冠Base、Static高さ0を使用する。土地利用と物理的被覆の違い、水域指定による地盤補正への影響は引き続き確認する。土地被覆の選択では、元データの意味・適格性を確認する。使った入力と設定を記録し、ベースの保存配列に樹冠占有がないことを確認する。TIN由来DEMの再三角網化・穴補間、地盤ボクセルのDEM補完、水域の平坦化、建物優先の占有は固定ソースでの確認事項。R1/R4の元形状・TIN・占有診断を参照し、実地での妥当性は別途検証する。[VoxCityGML固定ソース](https://github.com/kunifujiwara/VoxCityGML/tree/19628c033b1cbbbdee80fe781f516672765d1eee) [PLATEAU利用事例](https://isprs-annals.copernicus.org/articles/XII-4-W1-2026/137/2026/)

## 3. Canopy Envelope

OUEM独自の共通地理空間契約はCanopy Envelopeを中心に据える。詳細仕様は実証の結果を踏まえて審査する。[Standard Canopy案](OUEM_Standard_Canopy_v0.1_Draft.md)はDRAFT、[既存Height Envelope](CHM_Height_Envelope_PoC_v0.1.md)は適用範囲付きの実装と証拠として参照する。

2026-12-14の実証追記。#134のStep2472引渡しは固定版で完了し、OUEMは両R3領域の保存水平GeoTIFFを限定研究用に受領した。国立では支持域限定の絶対Z Envelopeを公開API経由で実配置し、連続推定値と配置用の整数相対辺の区別を検証した。支持域、精度、永続化の留保は[初期PoC総括](experiments/R5EFG_INDEPENDENT_CANOPY_POC_20261214.md)を参照。

- **Baseline** は実証済みMeta CHMv2（上端HAG、H>0のモデル上の樹冠存在）とCR=.60、最終地盤占有上面基準のHAG、AIR-onlyのTREE配置。元入力・設定・モデル・評価を比較と復帰の資産として維持する。原典格子・欠測を保全する既存取得経路を使用し、上流CHMv2切出しの非整数画素ずれ・欠測ゼロ化の既知問題を引き継ぐ。[R2記録](experiments/R2_CHMV2_CANOPY_TRIAL_20261204.md)・[R3取得監査](experiments/R3_COMMON_E2E_20261206.md#voxcity-190公式chmv2取得)
- **開発候補**：GSI航空写真の樹冠抽出結果で水平分布を推定し、公開航空レーザ点群で上端・下端等の鉛直情報を得る。最初から個体樹分割、葉の実体ボクセルや詳細meshを必須としない。点群の実支持を調べ、まず上下端を持つ簡易Envelopeを試行する。樹冠下端の直接推定が不十分なら、上端＋明示したCRを比較候補に残す。点の最小Zや空セルを無条件に下端・樹冠不存在とみなさない。建物等との競合、地表基準、時点差を記録する。
- [ouem-canopy-segmentation](https://github.com/iwamoto31206803-max/ouem-canopy-segmentation) の [GSI pilot #132](https://github.com/iwamoto31206803-max/ouem-canopy-segmentation/issues/132) は両R3 AOIの定性・技術PoCを終了（main `9a98dca2a6822aba4e69ce5efc1a4b05e04cde02`）。樹冠抽出側はモデル、前処理・推論・クラス/確率/マスクの意味、学習来歴、再現条件を担当。OUEMは地理空間処理・実格子への集約、点群、Envelope、シナリオ比較、環境評価を担当。別CPU環境・最小限のファイル交換を優先し、OUEM本体にTorch導入を必須化しない。モデルID・重み/コード/設定のSHA・契約版を記録し、同じ契約の改良版を再現可能に差し替え、旧版を保全する。異なる契約や評価定義の変更は別途審査。引渡し完了・権利適格性の確認前に実利用を承認しない。定量精度、最終モデル選定、商用利用、正式R1/M1/M2は樹冠抽出側でも未承認。
- 0.50 mの予測確率、二値マスクから得る1 mセル内の樹冠面積割合、1 mのTREE占有を区別する。実格子・有効面積を照合し、集約・占有閾値は検討対象とする。欠測・境界・時点差を暗黙に背景化しない。ポリゴンや3D meshは用途に応じた派生出力とする。
- 水平におけるモデル上の存在・不存在・判定不能と、高さの有効性を別に持つ。表現のPrimary／Derivedと根拠のObserved／Estimated／Interpolatedも別に記録する。推定上下端について絶対Z、HAG、鉛直基準、対象時点・推定根拠、絶対Z算出に用いた地盤を追跡する。
- 元TIN、補間DEM、格子上の地盤ボクセルの上面、モデルの鉛直原点 `voxel_min_z`（格子底面）を区別する。HAGを絶対Zへ接続する地盤の選択は実証で判断する。実座標、鉛直容量と樹冠の切断、建物・地盤の占有保持を確認する。上流 `reapply_canopy` を候補とする場合は、APIがHAGを受け取るためEnvelopeの絶対Zとの対応を記録し、in-place更新、south-up、shape不一致時の補間、CityGML植生保持、固定Z容量を明示的に確認する。元ベースを保全し、再登録や切断を暗黙に許容しない。[固定版の樹冠再適用](https://github.com/kunifujiwara/VoxCityGML/blob/19628c033b1cbbbdee80fe781f516672765d1eee/voxcitygml/reapply.py)

## 4. 空間と比較

ソースの配布単位を尊重し、必要な範囲を読んでAOIを一括処理することを優先する。評価対象、データ読込範囲、地形や遮蔽物を含むモデル範囲、GIS出力範囲を区別する。行政界は結果の抽出・集計に用いる。実格子の原点・軸方向、XY座標・CRS、鉛直基準、解像度、セル中心・底面を記録し、対応は実座標で検証する。バッファの十分性は評価方向と用途に応じて検証する。分割、CPU/GPU、1 m/2 mは広域化上の必要性に応じて比較する。

| 評価 | 第1世代から継承する初期参照指標 |
|---|---|
| B1 | VoxCity CPUの水平面瞬間直達日射強度（W/m²）。モデル上の低減量は **No-Canopy − Current**。固定太陽・DNIの既存実験と実日時・気象・期間評価を区別する。[B1技術記録](status/B1_TECHNICAL_MILESTONE_CLOSEOUT.md) |
| B2 | VoxCity CPUの無次元weighted first-TREE view index。写真式緑視率、二値ヒット率、標準Greenモード、GPU指標は測定量や計算を個別に扱う。[B2技術記録](status/B2_TECHNICAL_MILESTONE_CLOSEOUT.md) |

定義・既存設定の根拠は[Concept v0.4 §7](OUEM_Concept_Architecture_v0.4.md#7-phase-b既存ossによる環境指標)。比較では同じ実観測点XYZ、有効マスク、格子、選定APIの外部条件、非樹冠占有を使い、意図した樹冠差を確認する。観測位置の実高さ、適用条件と有効ゼロ、判定不能、有限領域や未支持の影響を明記する。未知とAIR／不存在を区別する。

## 5. 環境評価と科学的検証の優先順位

実装済みの利用者入口は [r3_city](experiments/R3_COMMON_E2E_20261206.md)（Base生成、樹冠対・固定B1/B2）と [environment_evaluation](ENVIRONMENT_EVALUATION.md)（保存済み対の選択評価）。後者は固定B1/B2、瞬間直達/散乱/全天、EPWによる累積全天・低減量/率、CPU DSH/PSHを共通条件で実行する。固定環境 VoxCity 1.9.0 `06f1d06791bdf57b09615f3c83d48192a783a518`／VoxCityGML 0.3.0 `19628c033b1cbbbdee80fe781f516672765d1eee`（#259独立venv）を維持し、既存指標を無断変更しない。構築時の固定評価を省略する入口は将来の必要に応じて整理する。時間評価の既存定義はR5-A〜Dの記録・利用ガイドが所有する。

- 暑熱関連の主要候補は累積全天日射低減量・率。熱収支全体、MRT、気温、体感温度そのものではない。DSH/PSHは補完指標（CPUの単位DNI直達正値と固有の透過打ち切り、PSHの遮蔽前DNI閾値）。体感的な日陰やGPU版との数値等価性を主張しない。B2も写真式緑視率とは区別する。
- 次の優先事項は樹冠モデル改善と、同じベース・物理格子・観測点・条件での形状／光学感度分析。まず基準と候補の水平分布、上下端、TREE占有を比較し、日射・緑視への差の波及を評価する。入力から導いた点群・マスクをそのまま独立真値にしない。独立参照・現地観測・時点・測定対象の対応は研究計画として並行して確保する。候補モデルの精度が環境指標に必要な水準を満たすかを用途ごとに判断する。
- 有限領域、低太陽高度・低仰角、解像度、実観測高、光学条件、地盤と建物の誤差を区別して検証する。必要に応じて同一実XY/Zと観測点で余白・解像度・支持を比較する。R4の広域化は必要性と資源見積に基づき別途再開する。社会実装では用途適合性・権利・再現性・説明可能性を確認し、研究用途と実務利用を区別する。

## 6. QAと保存

| QA領域 | 確認する内容 |
|---|---|
| 入力 | 版・ID・来歴、被覆・欠損、時点、水平・鉛直基準、権利 |
| モデル | 実格子、建物と地盤の位置・占有、補間と水域、樹冠状態・上下端・容量 |
| シナリオ | 無樹冠ベース、建物・地盤の不変性、TREE差分、非対応・判定不能の扱い |
| 評価 | 観測点の一致、方向・外部条件と支持、再現性、数値と空間のQA、GIS読戻し |

重大な不整合は処理を止めるか、根拠と影響範囲を明示して扱う。除外やデータ不足が他セルからの光線に及ぼす影響も評価する。根拠を欠く修正や閾値緩和を避ける。日常の自動QA、技術マイルストーン、正式利用範囲の承認を区別し、承認記録の粒度は利用単位に合わせる。個別中間ファイルの受入文書は一律に求めない。

Sources／Models／Results／Recordsは保存のための論理分類とし、既存形式を優先する。元形式と手動取得を許容し、モデルはVoxCity HDF5を候補にsave/load・必要なextrasの読戻しを検証する。GISはGeoTIFF／GeoPackage、設定・来歴・QAはJSON等を使う。ソース版・IDと必要なSHA、処理条件、OSSの版／commit、結果の同一性を、再現・検証・再利用に必要な範囲で残す。ディレクトリやDBを先行固定しない。Study Area、Source Reference、Base City、Scenario、Evaluationは既存形式、実行設定、必要最小限のメタデータで表現し、Canopy Envelopeと合わせた六つの独立契約や実装パッケージを一律に設けない。

## 7. 適用の境界

PLATEAU未整備地域、GSI点群からの独自建物生成、3次元電子国土基本図、DEM置換、他エンジンへの汎用化、全国事前整備は当面の主経路の外に置き、需要と証拠に応じて検討する。配信カタログは候補抽出に使い、対象AOIの被覆・データ取得可否・TIN品質は現物で確認する。開発は[Development Principles P1〜P6](OUEM_Development_Principles_v0.1.md)を継承する。[PLATEAU作業手順](https://www.mlit.go.jp/plateaudocument02/) [公式カタログAPI](https://api.plateauview.mlit.go.jp/datacatalog/plateau-datasets) [VoxCity固定ソース](https://github.com/kunifujiwara/VoxCity/tree/06f1d06791bdf57b09615f3c83d48192a783a518)
