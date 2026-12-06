# OUEM Integrated Roadmap v0.3 — 第2世代

2026-12-03 JST、[PR #251](https://github.com/iwamoto31206803-max/open-urban-environment-model/pull/251)の承認・マージにより、[Concept & Architecture v0.5](../OUEM_Concept_Architecture_v0.5.md)を具体化する開発計画として正式登録された。実行承認や正式な技術Acceptanceは個別の根拠と判断を要する。準備時のmainは [`d2e9388d49be232a5ab78f1a5421a3cd943cd271`](https://github.com/iwamoto31206803-max/open-urban-environment-model/tree/d2e9388d49be232a5ab78f1a5421a3cd943cd271)（PR #249）。[登録記録](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/250#issuecomment-7362024926)

## 1. 段階と出口

| 段階 | 開発の焦点 | 限定技術成果として確認すること |
|---|---|---|
| **R1 都市ベースモデル** | PLATEAU建物＋TINをVoxCityGMLの公開APIで直接3D化 | 実ソースの適用条件、地盤・建物と実格子、無樹冠の占有、保存・読戻しと再利用、時間・ピークメモリを記録する。[初回候補](#2-r1初回の限定実証候補) |
| **R2 樹冠と環境評価** | CHMv2＋簡易CRのEnvelopeから共通ベースへTREEを配置し、既存CPUのB1/B2に接続 | 実格子との対応、地盤と絶対Zの関係、樹冠占有と鉛直容量、Current／No-Canopyの非樹冠占有・観測点の一致、指標・数値／空間QA・来歴とGIS読戻しまでを限定E2Eで確認する。 |
| **R3 地域一般化と簡素化** | 別地域・規模への適用と利用者向けの入口を整備 | 再利用できる処理と地域別設定を実データから見極め、適用範囲、適用を止める条件、必要十分な手順を残す。旧経路の重複整理は移行・復帰条件を確認してから判断する。 |
| **R4 広域化** | 256/512 m級から2 km級等へ段階的に拡張 | 解像度1 m/2 m、余白、時間・メモリ・I/Oと被覆を実測し、必要時にCPU/GPUや分割を検証する。周辺領域を含む評価の支持と、資源内で処理できる範囲を記録する。R3を必要に応じて反復する。 |
| **R5 樹冠の改善と独立検証** | 独自樹冠マスク・点群、科学的検証、不確実性、時間指標等 | 評価用途に対応する独立参照・時点・条件を選び、モデル差と観測誤差、用途別限界を記録する。日照時間・累積評価は選定APIと条件を別途検証する。 |
| **R6 社会実装** | 緑地施策・計画・設計・管理等への利用 | 用途適合性、科学的根拠と限界、データ・OSS・派生成果の権利、実行資源と利用手順を明記し、利用者が再現・解釈できる成果を用意する。 |

独立樹冠研究、検証計画の準備および必要な科学的検証は各段階と並行して進める。R5まで検証を先送りしない。技術的到達、科学的妥当性、正式な契約・受入、利用権利を別々に記録し、未検証の事項を次段階で引き継ぐ。

## 2. R1初回の限定実証候補

- **範囲と実行条件の候補**。国立周辺の64–128 m級で[第1世代の停止棟](../status/M4_STAGE4_PAUSE_RESTART_20261201.md)と通常棟を含める。同じ領域でLoD2を確保できなければ別の小領域を候補とする。PLATEAU 2025建物・TIN、適切な土地被覆、1 m CPU、GEEKOM-A6を初期候補とする。初回の出口は無樹冠ベースの確認まで。樹冠・環境評価はR2で扱う。
- **着手前に確かめること**。実際のmember・被覆・取得可否、時点、TINの解像度と鉛直基準、建物LoD、土地被覆と水域扱いを確認する。既存P1環境の VoxCity 1.7.0 `fa212656305328a9a657973bae26f352bfe813bc` ／VoxCityGML 0.3.0 `19628c033b1cbbbdee80fe781f516672765d1eee` は候補。新版を選ぶ場合は互換性を別途確認する。実行対象・取得・実装を承認するIssueは別に設ける。[P1記録](../reviews/OUEM_VoxCityGML_P1_Architecture_Closeout_20261110.md)
- **一つの公開経路から始める**。同じ実座標上で、ソースと計算されたTIN由来地盤、補間・水域処理、地盤と建物の実占有、浮き・埋没、絶対位置、無樹冠、HDF5保存・読戻しと必要なメタデータ、負荷を確認する。まずR1の適用条件を明らかにし、比較条件は判断に必要な場合に追加する。従来の2.5D方式との数値一致は採用条件に含めない。重大な不整合があれば停止し、影響と次の判断を記録する。

## 3. 第1世代と移行

- [Roadmap v0.2（M0–M5）](OUEM_Integrated_Roadmap_v0.2.md)は第1世代の計画・到達点の記録として維持する。M0の限定技術基盤、狛江／国立64 mの[M1限定成果](../status/CANOPY_CURRENT_STATE.md)、狛江の[M2限定CPU環境評価](../status/M2_LIMITED_TECHNICAL_EXIT_CLOSEOUT.md)、M4 Stage 1〜3の[候補A](../experiments/real_komae_source_h/M4_KUNITACHI_CANDIDATE_A_INTEGRATION.md)・[候補C](../experiments/real_komae_source_h/M4_KUNITACHI_CANDIDATE_C_PREPARATION.md)、P1の詳細LoD2の限定証拠は、比較・再利用の資産とする。第1世代M1全体、Canopy Standard、M3の科学的検証の判断は各記録に従う。
- [M4 Stage 4の復帰チェックポイント](../status/M4_STAGE4_PAUSE_RESTART_20261201.md)にある入力、統合停止、初回所有格子の全棟診断を保全する。2 km級実証は **PAUSED**、3D統合は **BLOCKED**、`terrain_integration_ready=false`。科学的妥当性と正式統合受入は **NOT_VERIFIED**。旧M4完了はR1の条件に含めず、第2世代の成功を旧結果へ遡及しない。既存チェックポイントの独立媒体への追加バックアップを省略するオーナー判断を維持する。
- 同じリポジトリで小さな経路を作り、既存の入力来歴、Canopy、分析・GIS・QAなど適用できる部分を選ぶ。新経路の成立、利用者の移行、基準コミットと保存成果からの復帰参照を確認した後、旧コードの整理を別途承認する。二重実装の維持期限はその時点で判断する。既存の [#178](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/178)・[#179](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/179)・[#183](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/183)・[#184](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/184) は将来の棚卸し候補とする。
