# 第2世代OUEM 独自Canopy Envelope初期PoC総括

2026-12-14 JST、[Issue #294](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/294)。
試行と保全照合の基準mainは `30979c9626974f76961f30efef205dc4361abb77`。
保存済みの樹冠抽出結果と東京都航空レーザ点群を使い、国立96 m・1 mの支持域限定モデルを
VoxCityに配置し、保存対から固定B1/B2と瞬時直達日射の感度を比較した。
本記録の範囲は同一所有者のローカル非商用研究。科学的妥当性と正式Acceptanceは
**NOT_VERIFIED**、Standard Canopyは **DRAFT**、固定した提供モデルの正式R1は
**0/150 HOLD**、狛江の全AOI点群Envelopeは **HOLD**。

## 実験結果と根拠

| 段階 | 確認した技術成果 | 実行報告／独立レビュー・所有者承認 |
| --- | --- | --- |
| #288 水平入力 | Step2472の確率・二値・有効性を0.50 m原典のまま読み、EPSG:6677の実セル形状と交差。狛江14,400セル、国立9,216セルが完全支持。実交差の予測樹冠面積は314.759／257.788 m²、有効面積比2.1858／2.7971%。名目2×2との最大セル別差は0.0970／0.1726パーセントポイント。小さな差で占有候補の閾値をまたぐセルがある。 | [報告](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/288#issuecomment-7688456083)・[承認](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/288#issuecomment-7691103408) |
| #289 点群 | 承認された3図郭。無リターンは狛江1,758セル（うち1,755が北東に連結）、国立3セル（孤立）。クラス2のZ−点XYでの元TINのp05／中央値／p95は、狛江−0.121／−0.014／+0.087 m、国立−0.596／−0.049／+0.525 m。実測支持・分類・基準差を保持。 | [報告](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/289#issuecomment-7691788859)・[承認](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/289#issuecomment-7691952499) |
| #290 連続Envelope | 国立の面積率・点数・最大／p95・建物重複・絶対Z／地盤上面HAGを比較。試行条件では水平陽性258、建物列外238、高さ有効214、開放列の高さ未知24、建物重複保留20。 | [報告](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/290#issuecomment-7694074785)・[承認](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/290#issuecomment-7695066271) |
| #291 実配置 | 上記214列中、丸め後の空区間39、非AIRのみ1、配置174列・813 TREEボクセル。独立予測・実占有・HDF5読戻しのTREEマスクは全ビット一致。非TREEと4,787観測点の索引・XYZ・有効性を保持。Bのうち36点は同じ座標でTREE起点になった。無樹冠Nは元R3とバイト一致。 | [報告](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/291#issuecomment-7695394145)・[承認](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/291#issuecomment-7695665167) |
| #292 固定B1/B2 | Aは保存済み全域CHMv2（653列／1,917ボクセル）、Bは#291、C/Dは共通151セルのCHMv2高／点群高（146列／875、118列／658）。151は量子化前の支持で、実TREE共通は113列。全4モデルで同じN・観測点・条件を使用し、B/C/DをR5-D共通入口で評価。 | [報告](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/292#issuecomment-7695956349)・[承認](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/292#issuecomment-7696744156) |
| #293 瞬時直達・有限領域 | 制御6条件と2026-08-01のAstral太陽位置3条件（固定DNI 800 W/m²）。135°／35°の直達結果が#292と完全一致。空間分布・対応点差・無遮蔽水平入射で正規化した差・箱側面の幾何を記録。 | [報告](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/293#issuecomment-7697083274)・[承認](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/293#issuecomment-7698006711) |

**試行条件。** #290–#291は、完全水平支持、実交差面積率50%以上、建物列外、
陽性0.50 m画素内のクラス1が5点以上、上端はその絶対Zのp95で元TINより上、下端は
`セル中心元TIN + 0.4 × (上端Z − 元TIN)`（CR=.60）。元TIN、点XYの地盤、補間DEM、
実地盤占有上面および格子底面は別の量である。予測背景、陽性だが面積閾値未満、水平支持未知、
高さ未知、建物保留、量子化空区間、非AIRのみを区別した。実効水平占有が変わるため、
C/Dは共通支持・同一規則での**高さ入力の感度**を示す。A/Bは水平分布・高さ・保留・配置参照が複合して変わる。

**配置の再利用。** 固定版のVoxCityGML `reapply_canopy` は実地盤占有上面からの
相対高さを受け取る。PoCは連続絶対Zを格子底面70.66 m基準で先に最近接偶数丸めし、
半開区間を確定した。AIRを持つ列のみ、上下端の整数インデックスから地盤上面の整数
インデックスを引き、逆変換・符号・21層の容量・同形状・非TREE不変を確認した。
API値のゼロは無操作を表す。HDF5の `tree_canopy` と対応するextrasにはこの離散入力が入る。
連続絶対Z・HAG・地盤参照・面積率・確率・支持・状態の根拠は別に保持した。

**観測点差と有限領域。** #292の全域平均はB−A／D−Cで、B1低減量
−3.421／−0.773 W/m²、B2 −0.022795／−0.000946（無次元）。
D−Cの固定条件で、占有差のある列の外にもB1の差が127点、B2の差が755点あった。
#293のC/Dは制御条件の平均絶対差が3.45〜11.92 W/m²（水平入射で正規化すると1.09〜1.72%）。
西270°・高度35°では平均+0.061 W/m²でも234点に正負の差があった。
中央1,078点のC/D直達差は9条件すべてでゼロ。占有差145列がすべて南端10 m以内にあり、
方位90°で差が出た168点のうち側面判定内は0点、180°では220点中216点。
固定135°／35°では、遮蔽を無視した光線で共通上端90.66 m T.P.未満の側面到達可能点を
全域889・中央0で再現した。側面判定は域内の遮蔽や域外の物体の有無を測定していない。
点数は空間的に依存し、差分は同じ計算条件でのモデル応答を表す。

**科学的留保。** 50%例のCHMv2正値と水平マスクのJaccardは狛江13.7%、国立17.0%。
マスクの過小予測は仮説の一つで、CHMv2のどちらの不一致側にも独立した樹冠真値はない。
狭い予測群、屋根周辺、地表近くの点、時点差を同定できておらず、提供側への修正要求は出していない。
クラス1は植生ラベルではなく、国立の高所クラス9群やクラス4の属性の解釈も未解決。
GPS時刻の実値はヘッダの週内秒表記と矛盾し、adjusted GPSとして読んだ
2022-11-16（狛江）／11-14（国立）は候補日。T.P.の実現とepochにも留保がある。
GSIは2019年6〜11月、CHMv2の原画像は狛江2019-05-25／国立2020-02-09。
GSI上の定量精度、真の冠頂・冠底、評価精度、商用・再配布の適格性は未検証。

## 保全監査と再現の入口

Issue #294では既存ピンと現物 **404ファイルを照合して欠落・不一致0件**。
該当する報告の出力索引、受領記録、上流・下流を結ぶSHA、保存コードの同一バイト控え、
インストール済みVoxCity/VoxCityGMLソースを確認した。VoxCityの
`saved_pair` 経由でA/B/C/D・狛江CHMv2のHDF5、NPZ、報告と占有・観測点を読戻し、
国立4対で4,787点と共通N、狛江で7,511点を確認した。保全ファイルの所在と
同一性についての今回の確認であり、元実験の別環境再実行、独立科学検証、QGIS GUI、
外部バックアップからの復元は未実施。#288〜#293の独立レビューは各リンクの確認範囲を参照。

| 資産・所有者 | ローカルの基点（OUEMは `data/work/` 以下） | 再現の起点 |
| --- | --- | --- |
| Provider #134/#135 | 別のCanopy Segmentationチェックアウトの `config/ouem_canopy_poc_v0.1.json`、`data/issue-134-poc-handoff/`、`data/issue-132-gsi-r3/` | [固定版引渡し](https://github.com/iwamoto31206803-max/ouem-canopy-segmentation/blob/3f7c552c3433c95c3c1ebe76076bf076f982c032/docs/implementation/OUEM_CANOPY_POC_V01.md)・[提供側レビュー](https://github.com/iwamoto31206803-max/ouem-canopy-segmentation/issues/134#issuecomment-7687703684)。PoC v0.1、`d7-a2-main6592-01` Step2472、原推論 `efe41194e0d853e3c43a9343fcf0c588eb159645`。両市の6 TIFF・28 JPEG・準備済みRGB・run/scene/receipt、封印済みreceiptと1,066,829,711 Bのcheckpoint本体のSHAを照合。推論環境の再構築や再推論は未実施。 |
| CHMv2と都市ベース | `r3-261-{komae,kunitachi}-final`、`r3-267-{komae,kunitachi}-final`、各 report のBase・元TIN・CHMv2取得記録、`r5d-285/{komae,kunitachi}` | [R3](R3_COMMON_E2E_20261206.md) の来歴と [R5-D](R5D_SAVED_EVALUATION_20261213.md)。`config/evaluation/` が後期R3の報告SHAを指定。 |
| #288 水平 | `r5e-288/verified-{komae,kunitachi}`、`r5e-288/readback-and-catalogue.json` | 同ディレクトリの `diagnose.py <site> <provider-root> <new-out>`、`check_evidence.py`（所定の作業配置、有効面積の読戻し）。 |
| #289 点群 | `r5f-289/archives/`（3 ZIP計232,838,134 BとHTTP受領JSON）、`{komae,kunitachi}/<tile>/`（LAS計462,927,483 B、PDAL設定・ヘッダ・切出し・receipt）、`diagnostics-{komae,kunitachi}/` | `prepare_las.py <site> <pdal-exe>`（保存ZIPから）、`diagnose_structure.py <site> <new-out>`、`readback_and_sensitivity.py <site> <out>`。図郭別SHAと条件は#289報告および受領記録。 |
| #290 Envelope | `r5f-290/kunitachi/` | `compare_envelope.py <new-out>`、`readback.py <out>`。報告に比較条件・NPZ・コードSHA。 |
| #291 配置B | `r5f-291/kunitachi-final/` | `place.py <new-out>`（`figures.py` を使用）、`readback.py <out>`、`common_support.py <out>`。報告に連続値・配置診断・VoxCityGMLソースSHA。 |
| #292 固定比較 | `r5g-292/pairs/{C,D}`、`evaluation-config/{B,C,D}.json`、`evaluation/{B,C,D}`、`comparison/` | `pairs.py prepare`・`verify`、各設定で [R5-D共通入口](../ENVIRONMENT_EVALUATION.md) の `run/read`、`analyse.py`・`check_comparison.py`。 |
| #293 感度 | `r5g-293/kunitachi/` | `sensitivity.py <new-out>` と `readback.py <out>`。報告に6+3条件、共通幾何、入力・配列・CSV・45 GeoTIFF・5図のSHA。 |

実行時は各入口をリポジトリ直下のPowerShellから、`src` を `PYTHONPATH` に含めて、
`data/work/voxcity-190-259/code/.venv/Scripts/python.exe -X utf8 -B` で呼ぶ。
GEEKOM-A6、Windows、Python 3.11.9、VoxCity 1.9.0
`06f1d06791bdf57b09615f3c83d48192a783a518`、VoxCityGML 0.3.0
`19628c033b1cbbbdee80fe781f516672765d1eee`、評価はNumba 2スレッド。
PDAL 2.10.0は#289でOSGeo4W側から別プロセスとして使用した記録。環境の根拠は
`installed-source-comparison.json`、`candidate-dependencies.json` と各報告。
今回の読戻しでは既存のMeshLib任意依存警告が出た。

各報告の全SHAはIssue報告と `report.json`／読戻し記録を参照。今回の照合結果
`r5-review-294/preservation-audit-final.json` のSHA-256は
`0f83dcb692ca9da18e9b1555db02d9704b22451d4c65e1d0be47dc23e7aafa6b`。
同所の `audit.py` と `issue-pins.json` に照合手順と公開済みピンを保持した。
既存SHAに照合できなかった補助物（PDAL設定・ローカル位置情報・#288照合スクリプトなど）は
今回のSHAを別欄に記録した。元の実験当時からの同一性は、当時のピンがある範囲で確認できる。

**復元リスク。** 無視対象の実験コード・設定・成果と別リポジトリのローカル原典はGitから復元できない。
一部設定・受領索引は絶対パス、#289と#292の一部実行は固定相対配置・新規出力先、
#292/#293は実験当時のHEADに依存する。将来の再実行は固定コミットと当時のディレクトリ関係を
保つ隔離作業領域を用意し、位置の調整が必要なら作業用コピーで記録する。上の入口は
元成果を保全した復元用の参照で、既存出力先への実行手順ではない。独立コピーの所在・保持期限・
復元結果は未確認。別途承認を得られる場合は、いまの索引で復元できるかを先に確認し、
原典を複製する範囲は既存保全状況・権利・再取得可能性を基に判断する。
出所表示は「国土地理院の地理院タイルを加工して作成」と
「東京都デジタルツイン実現プロジェクト 多摩地域点群データ（東京都デジタルサービス局）」を保持。

## 実装の責任と今後の候補

| 責任 | 現在の再利用と重複 | 将来、同じ需要が確認できた場合 |
| --- | --- | --- |
| Base・実格子・従来CHMv2 | [R3](../../src/ouem/r3_city.py)・[Base](../../src/ouem/r1_base_city.py)・[樹冠配置検査](../../src/ouem/r2_canopy_trial.py) が実格子、地盤、占有区間、対の不変条件を供給。#288/#289の投影・支持診断は同じ格子を利用するが、画素面積交差とLAS点割当には別の判定が必要。 | 二地域で使った実セルへの面積集約（面積・確率・支持）を最初の候補とする。完全・部分・ゼロ支持と境界を小さな合成入力で検証する。 |
| 支持域Envelope・絶対辺 | #290は上端候補の比較。#291の `place.py` と#292の `pairs.py` は、同じ公開APIで整数辺を相対化する配置・観測点照合をそれぞれ保持。読戻し側の独立な占有計算は照合の根拠。 | 二つ目の利用場面が決まった段階で、共用の絶対辺アダプターを小さく検討する。連続Z/HAG/参照と離散値を分離し、同形状・容量・AIRのみ・非TREE不変を検査。Envelope推定の閾値・点選択・下端は比較設定として残す。 |
| 保存対・環境評価・GIS | [R5-D共通入口](../../src/ouem/environment_evaluation.py) と [保存対・日射検査](../../src/ouem/r5_instant_solar.py) が既に利用可能。観測点・固定B1/B2・GIS読戻しは [共通CPU検査](../../src/ouem/r2_cpu_evaluation.py) を再利用。#292/#293に対応点差の集計と作図の類似処理がある。#293は公開直達APIと既存の有限領域規則を用いた局所診断。 | 再利用の必要が出た場合に、整列済みシナリオの差・単位・マスク検査だけを共有候補とする。条件別作図、LAS分類・時刻の診断、研究用の層別や箱側面の解釈は当面ローカルに置く。 |

現行 [Concept v0.6](../OUEM_Concept_Architecture_v0.6.md) の責任分担がこの実装を説明できる。
重点は、既存の環境評価入口と、ローカル限定の独自樹冠生成・統合を利用者が区別できること。
今回の提案は引渡し・実配置の事実をConceptに短く追記し、研究上の優先順位を
[ロードマップ更新案](../planning/OUEM_Integrated_Roadmap_v0.5.md) に置く。Standard案の旧版参照と
狛江候補GridSpecは起草当時のもので、国立実格子は今回の実験条件として記録する。
将来の契約審査で整合を確認する。既存の利用ガイドは共通入口を引き続き所有する。
