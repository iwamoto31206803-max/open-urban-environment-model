# Open Urban Environment Model (OUEM)

**オープン都市環境モデル**

OUEM prepares reproducible 3D urban environment models from geospatial data
and explores human-scale environmental assessment using external engines.
Phase A covers model construction; Phase B covers solar/shade and green view.
[Concept & Architecture v0.6](docs/OUEM_Concept_Architecture_v0.6.md) and
[Integrated Roadmap v0.5](docs/planning/OUEM_Integrated_Roadmap_v0.5.md)
describe the Generation 2 design and current research priorities.
[Roadmap v0.4](docs/planning/OUEM_Integrated_Roadmap_v0.4.md) records the R5-D
planning baseline and the inherited R1–R5-D scope.
[Concept v0.5](docs/OUEM_Concept_Architecture_v0.5.md) and
[Roadmap v0.3](docs/planning/OUEM_Integrated_Roadmap_v0.3.md) preserve the design
registered by [PR #251](https://github.com/iwamoto31206803-max/open-urban-environment-model/pull/251).
The [independent Canopy Envelope checkpoint](docs/experiments/R5EFG_INDEPENDENT_CANOPY_POC_20261214.md)
records the bounded Kunitachi placement and sensitivity trials and the Komae
full-area hold. The next research priority is checking real surrounding-domain
support before interpreting period metrics. Scientific validity and formal
Acceptance are **NOT_VERIFIED**.
The main design path uses PLATEAU buildings and TIN terrain with VoxCityGML.
See the bounded R1 demonstrations in
[Kunitachi](docs/experiments/R1_CITYGML_BASE_CITY_20261203.md) and
[Komae](docs/experiments/R1_CITYGML_LOD2_KOMAE_20261204.md), and the
[R2 canopy placement and CPU evaluation](docs/experiments/R2_CHMV2_CANOPY_TRIAL_20261204.md).
The [R3 run guide and evidence](docs/experiments/R3_COMMON_E2E_20261206.md)
show how to use `python -m ouem.r3_city` to build or reuse a Base City, evaluate
B1/B2 and verify GeoTIFFs for both AOIs with the same entry point.
The [R4-A scale record](docs/experiments/R4A_CPU_SCALE_20261206.md)
reports the completed scales and their resource use in the 1 m CPU trials in Kunitachi.
The [R4-B input audit](docs/experiments/R4B_MULTI_MEMBER_20261207.md)
records the six-member building check and the terrain coverage gap at 1024 m.
The [R4-B2 terrain audit](docs/experiments/R4B2_TIN_ELIGIBILITY_20261207.md)
records the coverage and elevation conflicts across the three original TINs.
The [R4-B3 scale record](docs/experiments/R4B3_KUNITACHI_1024_20261207.md)
documents the complete 1024 m CPU trial using the single Kunitachi TIN.
The [R4-C scale record](docs/experiments/R4C_CPU_2048_20261207.md)
documents the 2048 m CPU trial near the former M4 site using saved inputs.
The [R5-A solar trial](docs/experiments/R5A_KOMAE_INSTANT_SOLAR_20261208.md)
shows how to reuse the saved Komae pair for timestamped direct, diffuse and global CPU irradiance with `python -m ouem.r5_instant_solar`.
The [R5-B cumulative solar trial](docs/experiments/R5B_KOMAE_CUMULATIVE_SOLAR_20261210.md)
records the day and August totals from the saved Komae pair and the Chofu TMYx EPW.
The [R5-C sunlight-hours trial](docs/experiments/R5C_KOMAE_SUNLIGHT_HOURS_20261211.md)
records DSH and PSH from the CPU direct solar API for the same model and periods.
The [saved-model evaluation guide](docs/ENVIRONMENT_EVALUATION.md) shows how to select
these CPU evaluations and run or verify them with `python -m ouem.environment_evaluation`.

[Concept v0.4](docs/OUEM_Concept_Architecture_v0.4.md) retains the Generation 1 design and inherited
B1/B2 definitions. [Roadmap v0.2](docs/planning/OUEM_Integrated_Roadmap_v0.2.md)
records the Generation 1 milestones and evidence, following the earlier
[v0.1 proposal](docs/planning/OUEM_Integrated_Roadmap_v0.1.md).

The [Canopy Current State](docs/status/CANOPY_CURRENT_STATE.md) links the
Generation 2 checkpoint and preserves navigation to the earlier Kunitachi/M4 evidence.
The [Kunitachi Candidate A closeout](docs/experiments/real_komae_source_h/M4_KUNITACHI_CANDIDATE_A_INTEGRATION.md#m4-stage-1-限定技術終了記録)
records the approved M4 Stage 1 technical result for the integrated Building,
Terrain and Canopy model. The [Kunitachi Candidate C record](docs/experiments/real_komae_source_h/M4_KUNITACHI_CANDIDATE_C_PREPARATION.md)
records the approved Stage 3 finite-domain CPU evaluation and GIS result. The
[Stage 4 pause and restart checkpoint](docs/status/M4_STAGE4_PAUSE_RESTART_20261201.md)
records the prepared 2 km inputs, the building–terrain integration blocker,
the saved evidence and the conditions for resuming the demonstration.

## Roadmap M1 Stage 1 historical checkpoint — 2026-11-19

The bounded **Meta CHMv2 → modelled canopy presence / absolute-Z envelope →
existing VoxCity TREE** route has a same-scene real-data technical MATCH. With
the saved Komae PR #99 Building/Terrain/Canopy inputs and engine, the newly
generated Current, No-Canopy and TREE-mask arrays matched the preserved
128×128×27 reference voxel-for-voxel (**0 mismatches**, including the saved
64×64 ROI). The reference TREE contains 11,175 columns / 95,735 voxels in
the whole scene and 3,742 columns / 34,632 voxels in the ROI.

Start with the [Canopy Current State](docs/status/CANOPY_CURRENT_STATE.md) for the
bounded #195–#203 evidence chain, [Issue #202's execution review](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/202#issuecomment-7009576894)
for reported local execution conditions, and
[`komae_saved_tree_comparison`](src/ouem/komae_saved_tree_comparison.py)
for the diagnostic owner. This is **technical reproducibility for one
complete-validity Meta scene**, not field validation, multi-source generality,
a ratified Canopy Standard, or an overall Roadmap M1 completion declaration.
There is no newly approved next development task at this checkpoint.

## Project tracks (2026-11-06 status baseline; 2026-11-10 P1 addendum)

The bounded **Komae B1/B2 technical E2E** is already implemented and recorded;
scientific accuracy and full formal acceptance are separate questions. Recent
upstream work follows distinct tracks, not a replacement for the existing B1/B2 implementation:

| Track | Recorded evidence | Scope at this checkpoint |
|---|---|---|
| Komae B1/B2 environmental assessment | [B1 closeout](docs/status/B1_TECHNICAL_MILESTONE_CLOSEOUT.md), [B2 closeout](docs/status/B2_TECHNICAL_MILESTONE_CLOSEOUT.md) | Existing bounded real-data Solar and provisional CPU green-view outputs, GIS and checks; not field-calibrated results |
| Kunitachi transfer preparation | [2 km source preflight](docs/planning/OUEM_Kunitachi_Data_Source_Preflight_v0.1.md), [study-area configuration](config/study_areas/kunitachi_2km.yaml) | Building/DEM/CHM coverage examined; no Kunitachi Native/Standard/Envelope/Voxel/Solar/GVI E2E yet; the rectangle includes areas outside Kunitachi |
| Mixed-LoD Building experiment (Candidate B) | [T5-4 baseline](docs/experiments/real_komae_source_h/MIXED_LOD_CANDIDATE_B_T5_4_CLOSURE.md), [STEP 2-C2 canopy pair](docs/experiments/real_komae_source_h/STEP2C2_REAL_CANOPY_INTEGRATION.md), [STEP 2-C3 Solar](docs/experiments/real_komae_source_h/STEP2C3_REAL_SOLAR.md), [STEP 2-C4 GVI](docs/experiments/real_komae_source_h/STEP2C4_REAL_GVI.md) | Komae-distribution cross-municipality sample: 31 LoD1 Setagaya-attribute and 32 LoD2 Komae-attribute buildings; all 63 voxelized. Real saved-model Solar and weighted first-TREE view index have experimental technical E2E evidence, not scientific/formal acceptance. |
| Detailed LoD2 / VoxCityGML PoC-P1 | [Five-module responsibility and technical closeout review](docs/reviews/OUEM_VoxCityGML_P1_Architecture_Closeout_20261110.md), [P1-2b execution](docs/experiments/voxcitygml_p1/p1-2b/P1-2b_REPORT.md) | Fixed F/S/M/C LoD2 mesh→voxel and shared-observer A/B/C binary shadow technically passed; independent P1 venv/private API. **Not** a formally integrated Adapter, Canopy/B1/B2 scientific validation or production acceptance. |

The earlier [Candidate B E1 design](docs/planning/OUEM_Candidate_B_E1_Minimal_Shadow_Design.md)
is historical planning, not the current execution status. Subsequent
[STEP 2-A building-only shadow](docs/experiments/real_komae_source_h/STEP2A_BUILDING_SHADOW_E2E.md)
and STEP 2-C2/C3/C4 reused existing VoxCity and B1/B2 calculation kernels.
The candidate remains experimental and does not expand Accepted v0.1.

## Earlier bounded environmental-assessment milestones

**B1 Technical E2E Milestone reached for the bounded Komae A/B experiments.**
Prepared Building, Terrain and estimated Canopy reach configuration-driven
VoxCity voxels, Current / No-Canopy / Difference direct irradiance and QGIS-ready
styles/projects. The [closeout](docs/status/B1_TECHNICAL_MILESTONE_CLOSEOUT.md)
distinguishes the original PR #97–99 PoC, v0.2 reuse/shared Z, v0.3 GIS/GUI work,
and PR #119–121 parameter, synthetic-physics and real-geometry diagnostics.

B1's full scientific validation is **deferred**; its shared geometry/observer
uncertainties remain in the
[deferred validation backlog](docs/planning/OUEM_B1_Deferred_Validation_Backlog.md).

B2 has [CPU synthetic characterization](docs/experiments/b2_gvi/B2_CPU_GVI_Synthetic_Characterization_v0.1.md)
following the [VoxCity GVI API audit](docs/planning/OUEM_B2_VoxCity_GVI_API_Audit_v0.1.md).
The [Komae A/B CPU Technical E2E](docs/experiments/b2_gvi/RESULTS.md) now has bounded
execution/GIS evidence using the provisional CPU weighted first-TREE view index;
the [B2 Technical Closeout](docs/status/B2_TECHNICAL_MILESTONE_CLOSEOUT.md)
records completion of this bounded milestone and the unresolved handoff.
Scientific validation remains unverified. The original
[minimal proposal](docs/planning/OUEM_B2_Minimal_Technical_E2E_Design_v0.1.md)
retains its dated design context. See the
[B2 deferred backlog](docs/planning/OUEM_B2_Deferred_Validation_Backlog.md).

**Candidate B STEP 2 technical E2E is also complete within its experimental scope.**
The saved 63-building Mixed-LoD voxel model and derived Canopy pair feed
[real direct Solar comparison](docs/experiments/real_komae_source_h/STEP2C3_REAL_SOLAR.md)
and [CPU weighted first-TREE view index](docs/experiments/real_komae_source_h/STEP2C4_REAL_GVI.md)
at the same saved observer locations and EPSG:6677 ROI cells.
`terrain_integration_ready=false`; scientific accuracy, observer eye height,
source datum realization and formal acceptance remain **NOT_VERIFIED**.
[STEP 3-A synthetic building-height distribution](docs/experiments/height_distribution/STEP3A_SYNTHETIC_HEIGHT_DISTRIBUTION.md)
compares centre and cell-maximum roof Z before engine connection, preserving the
current representative-height baseline. It establishes no real-data or formal acceptance.
[STEP 3-B synthetic voxelization](docs/experiments/height_distribution/STEP3B_SYNTHETIC_VOXELIZATION.md)
connects that Derived to the pinned public Voxelizer with independent occupancy,
owner-ground, rounding and capacity QA; unresolved inputs remain BLOCKED.
[STEP 3-C synthetic Solar/Shadow](docs/experiments/height_distribution/STEP3C_SYNTHETIC_SOLAR_SHADOW.md)
compares the three height models at common nonbuilding observers, with explicit
axis conversion and independent shadow geometry checks; scientific accuracy remains unverified.
[STEP 4-0 read-only real LoD2 audit](docs/experiments/height_distribution/STEP4_0_REAL_LOD2_ACCEPTANCE_AUDIT.md)
checks source roof semantics and face correspondence before real height-distribution
processing. The existing LoD2 population remains CONDITIONAL, not formally accepted.
[STEP 4-A absolute roof-top distribution](docs/experiments/height_distribution/STEP4A_REAL_LOD2_ROOF_DISTRIBUTION.md)
derives centre/cell-max absolute source H for the four fixed audited samples under
a provisional GroundSurface-footprint rule; HAG and engine connection remain unverified.
[STEP 4-B real LoD2 voxelization](docs/experiments/height_distribution/STEP4B_REAL_LOD2_VOXELIZATION.md)
generates four actual 3D building volumes from saved cell-max H with constant
numeric anchors; real DEM/HAG integration remains unverified.
[STEP 4-B2 saved-Terrain voxelization](docs/experiments/height_distribution/STEP4B2_REAL_LOD2_TERRAIN_VOXELIZATION.md)
places the same four roof distributions over saved Candidate B DEM in a conditional
numerical experiment; 1m terrain quantization and roof/occupancy changes are recorded.
[STEP 4-C real roof shadow comparison](docs/experiments/height_distribution/STEP4C_REAL_LOD2_SHADOW_COMPARISON.md)
compares max-roof representative versus distributed roofs under shared Terrain,
observers and sun; the four isolated-building sensitivity results remain experimental.

| Available saved-run workflow | Start here |
|---|---|
| Completed-run QML/manifest, exact-cell inspection, QGZ generation | [GIS procedures and recorded A/B verification](docs/experiments/real_komae_solar/README.md#qml--manifest-visualization) |
| Saved-model observer/geometry diagnostics, without model execution | [Phase 2 diagnostic CLI and report](docs/experiments/real_komae_solar/B1_GEOMETRY_OBSERVER_PHASE2.md) |

These are bounded technical results. Formal acceptance of this source-H / mixed
solar lane is **NOT_VERIFIED**, source-H eligibility **NOT_ESTABLISHED**, and
Phase 5 A1–A4 remain **OPEN**. Scientific accuracy, nationwide applicability and
general solar-boundary sufficiency have not been established. Canopy is estimated,
and direct irradiance is modeled with assumed optics, not measured exposure.

## Accepted and experimental paths

| Path | Boundary and status |
|---|---|
| Generation 2 shared R3 path | PLATEAU CityGML → VoxCityGML Base City → saved CHMv2 → paired CPU B1/B2 and GIS. [Run guide and evidence](docs/experiments/R3_COMMON_E2E_20261206.md) cover the bounded 1 m Kunitachi and Komae demonstrations. Scientific validity and formal Acceptance are **NOT_VERIFIED**. |
| Accepted v0.1 Komae path | Converter GeoPackage → Native → Standard Building + Terrain → versioned VoxCity Building Adapter and voxel generation. Acceptance is limited to the recorded datasets and conditions. |
| Experimental source-H path | Fixed Converter retains source H; separate Native / Standard / Consumer and real-city runners reach mixed voxels and direct solar. It does not extend the accepted Adapter's manifest whitelist or acceptance scope. |
| Experimental Mixed-LoD Candidate B | Separate Raw selector / Converter bridge / Native / Standard / independent Consumer, experimental WARD_FIRST Terrain, 63-building VoxCity grid, derived Canopy, and same-observer Solar/GVI technical E2E. City-border sample using Komae distributed data; scientific validity, source eligibility and formal acceptance not established. |

The [Building acceptance record](experiments/a1_e2e_pilot/README.md),
[A2 Terrain record](docs/acceptance/OUEM_A2_Standard_Terrain_Komae_Acceptance_20261006.md)
and [A3 Adapter record](docs/acceptance/OUEM_A3_VoxCity_Komae_Acceptance_20261005.md)
remain unchanged. Standard Building and Terrain remain **PROVISIONAL**;
Standard Canopy remains **DRAFT**. A2/A3 in these implementation records mean
Terrain/Adapter, distinct from the conceptual National Baseline/GSI-LiDAR variants.

## Documentation Guide

Use the routes below for the bounded B1/B2 Technical E2E milestones and their
unverified scientific questions. Each linked record retains its own status and
scope; this guide adds no Acceptance or validation criteria.

| Information owner | Start here / responsibility |
|---|---|
| Architecture / Standards | [Concept v0.5](docs/OUEM_Concept_Architecture_v0.5.md) governs Generation 2. [Concept v0.4](docs/OUEM_Concept_Architecture_v0.4.md) covers Generation 1 and the inherited B1/B2 definitions. The [runtime architecture](docs/architecture.md) and Standards below document their respective contracts. [Development Principles](docs/OUEM_Development_Principles_v0.1.md) own development decisions. |
| Status / Closeout | [Canopy Current State](docs/status/CANOPY_CURRENT_STATE.md) now owns the latest bounded Roadmap M1 evidence; [B1 Technical Closeout](docs/status/B1_TECHNICAL_MILESTONE_CLOSEOUT.md) and [B2 Technical Closeout](docs/status/B2_TECHNICAL_MILESTONE_CLOSEOUT.md) preserve earlier environmental-assessment milestones. Technical completion does not establish scientific validity. |
| Backlog | [B1 deferred validation](docs/planning/OUEM_B1_Deferred_Validation_Backlog.md) and [B2 deferred validation](docs/planning/OUEM_B2_Deferred_Validation_Backlog.md) own unresolved verification questions; these remain open within their recorded scope. |
| Experiments / RESULTS | [Historical B1 Solar](docs/experiments/real_komae_solar/README.md), [B1 original results](docs/experiments/real_komae_solar/RESULTS.md), [historical B2](docs/experiments/b2_gvi/README.md) and [B2 results](docs/experiments/b2_gvi/RESULTS.md) record the original conditions and outputs. Use the [Windows runbook](scripts/work/README.md) for retained workflows, including [Candidate B](docs/experiments/real_komae_source_h/README.md). |
| Planning | [Repository Inventory](docs/planning/OUEM_Repository_Inventory_v0.1.md) and [Cleanup Plan](docs/planning/OUEM_Repository_Cleanup_Plan_v0.1.md) record the reviewed baseline and proposed work. [GIS Output Visualization Audit](docs/planning/OUEM_GIS_Output_Visualization_Audit_v0.1.md) is a dated design proposal; implemented GIS procedures and evidence are in the Solar guide. |
| Acceptance | [Building pilot](experiments/a1_e2e_pilot/README.md) and [acceptance records](docs/acceptance/) own existing formal acceptance evidence and its limits. Closeouts and planning summaries do not extend that scope. |

Start with the [Building Current State](docs/status/BUILDING_CURRENT_STATE.md)
or [Canopy Current State](docs/status/CANOPY_CURRENT_STATE.md), then follow its
implementation, verification and acceptance links. Detailed metrics, hashes and
commands belong to those owning records.

| Reference | Role |
|---|---|
| [Documentation governance](docs/OUEM_Documentation_Governance_v0.1.md) | Proposed roles and update rules; summaries do not override contracts or acceptance. |
| [Concept v0.5](docs/OUEM_Concept_Architecture_v0.5.md), [Roadmap v0.3](docs/planning/OUEM_Integrated_Roadmap_v0.3.md) | Registered Generation 2 design and development plan. |
| [Concept v0.4](docs/OUEM_Concept_Architecture_v0.4.md), [historical v0.3](docs/OUEM_Concept_Architecture_v0.3.md), [historical v0.2](docs/OUEM_Concept_Architecture_v0.2.md), [historical v0.1](docs/OUEM_Concept_Architecture_v0.1.md), [Phase A implementation design](docs/Phase_A_Implementation_Design_v0.1.md) | Generation 1 design and inherited indicator context; read the implementation design's current-status note. |
| [Standard Building](docs/OUEM_Standard_Building_v0.1.md), [Standard Terrain](docs/OUEM_Standard_Terrain_v0.1.md), [VoxCity Building Adapter](docs/OUEM_VoxCity_Adapter_v0.1.md) | Existing contracts and accepted boundaries. |
| [Standard Canopy draft](docs/OUEM_Standard_Canopy_v0.1_Draft.md), [Height Envelope](docs/CHM_Height_Envelope_PoC_v0.1.md) | Full Canopy proposal and separate experimental raster contract. |
| [Canopy shadow experiment index](docs/experiments/voxcity_canopy_shadow/README.md) | Earlier canopy-only results, observer/presence audits and historical context. |
| [Completion Gate](docs/experiments/voxcity_canopy_shadow/PHASE4_COMPLETION_GATE_REVIEW_20261027.md), [Phase 5 draft plan](docs/experiments/voxcity_canopy_shadow/PHASE5_INTEGRATION_PLAN_v0.1_Draft.md) | Recorded gate and proposal; subsequent exploratory execution does not close approval conditions. |

## Data and reproduction

The existing Generation 1 implementation uses `raw → native → standard → model → output` under
`data/`. Generation 2 does not require every layer to produce these intermediate
artifacts; follow Concept v0.5 and the applicable contracts. `data/work/` is a side workspace for non-authoritative processing and
experiments; Converter output there is not already OUEM Native. Real datasets,
run artifacts and runtime snapshots remain outside Git. The shared study area
is [komae_09LD3451.yaml](config/study_areas/komae_09LD3451.yaml).

For Generation 2 prepared inputs and saved Base Cities, use
`python -m ouem.r3_city base`, `run`, or `read` as described in the
[R3 run guide](docs/experiments/R3_COMMON_E2E_20261206.md#再実行と証拠).

For completed configured runs, generate QGIS styles and a presentation manifest
without rerunning analysis: `python -m ouem.gis_visualization --run-root PATH --output NEW_DIRECTORY`.
See [QML generation and application](docs/experiments/real_komae_solar/README.md#qml--manifest-visualization)
for required evidence, seven layers and manual QGIS loading. Generation validates
saved results; generation alone leaves GUI verification **NOT_VERIFIED**.
Separate A/B [helper GUI checks](docs/experiments/real_komae_solar/README.md#gis-helper-gui-smoke-2026-10-29-after-pr-116)
and [QGZ generation/reopen/GUI evidence](docs/experiments/real_komae_solar/README.md#qgz-project-generation)
are recorded for **QGIS 4.2.3**, not arbitrary QGIS versions or scientific accuracy.
For GIS-side alpha-safe styling and exact original-cell inspection, see
[GIS display helpers](docs/experiments/real_komae_solar/README.md#gis-display-compatibility-and-exact-lookup).
To open the saved comparison as a project, use the standalone GIS-Python
[QGZ generator and reopen check](docs/experiments/real_komae_solar/README.md#qgz-project-generation)
in `src/ouem/gis_project.py`; QGIS remains separate from the OUEM venv.

Use the [Tama Terrain acquisition recipe](docs/Terrain_Acquisition_PoC_v0.1.md)
and [CHMv2 acquisition guide](docs/Meta_CHMv2_AOI_Acquisition_PoC.md) for source
preparation. The historical `tokyo_23ku_dem_050m` path remains in old records;
consult the [Terrain provenance correction](docs/acceptance/OUEM_A2_Terrain_Source_Provenance_Correction_20261026.md)
for its Tama source identity. EPSG:6677 is horizontal; vertical declarations
and numerical H retention do not independently prove surveyed datum accuracy.

### Historical replay

The Generation 1 source-H Voxel/Solar producers and the saved-B1 B2 benchmark
and evaluation entry have retired from current operation. The saved-run readers,
GIS tools and Candidate B workflows remain available within their recorded scope.
The three former commands are available at the
[pre-retirement commit](https://github.com/iwamoto31206803-max/open-urban-environment-model/tree/2cf2edc3e8c2ab1ef773d9e4825c96ee2906fd72).

For historical replay, check out the experiment's recorded revision in a
separate worktree and use its recorded Windows OUEM environment, including
VoxCity 1.7.0 at `fa212656305328a9a657973bae26f352bfe813bc` for the runs below.
Verify the recorded source and input hashes, preserve the artifact-root and
path bindings, and select a new output directory. Keep GIS Python separate.

| Experiment | Fixed reference and evidence |
|---|---|
| Configured Voxel/Solar Phase 3C | [Recorded base commit](https://github.com/iwamoto31206803-max/open-urban-environment-model/tree/a2c2bd0954a2afdda79dbc75a4661cae09f4809b), plus the saved source bytes in `data/work/shared-vertical-domain/phase3c-20261029-01/implementation/`. See the [Voxel guide](docs/experiments/real_komae_voxel/README.md#configurable-reuse-v02-phase-2) and [Solar Phase 3C record](docs/experiments/real_komae_solar/README.md#phase-3c-shared-z-real-data-verification--2026-10-29-jst) for the configuration, prepared inputs and receipts. |
| B2 Komae A/B | [B2 merged implementation](https://github.com/iwamoto31206803-max/open-urban-environment-model/tree/b19bec4ee76ac246435c121956305c3c461e3be5), plus the executed source copies, benchmark receipts and output hashes in the [historical B2 results](docs/experiments/b2_gvi/RESULTS.md). Use the [historical commands](docs/experiments/b2_gvi/README.md#runtime-and-commands) with the recorded A/B inputs. |

## Development

Use the [Development Principles](docs/OUEM_Development_Principles_v0.1.md) for
shared development decisions and collaboration; [AGENTS.md](AGENTS.md) contains
daily Codex instructions. These do not change data contracts or acceptance.

For Generation 2, [r3_city](src/ouem/r3_city.py) runs the bounded E2E.
[b1_conditions](src/ouem/b1_conditions.py) owns the fixed B1 conditions used
by evaluation and boundary diagnostics. [b2_metrics](src/ouem/b2_metrics.py)
owns the shared B2 settings and checks. [runtime](src/ouem/runtime.py)
verifies the installed VoxCity pin and source hashes. The [R3 run guide](docs/experiments/R3_COMMON_E2E_20261206.md)
covers input, execution and readback.

Retained diagnostics and shared code for legacy experiments have these owners.

| Processing responsibility | Owning module | Related tests |
|---|---|---|
| Source-H extent arithmetic | [e2e_config](src/ouem/e2e_config.py) | [Extent](tests/test_e2e_config.py) |
| Retained Building/Terrain geometry, actual grid and base voxels | [real_komae_voxel](src/ouem/real_komae_voxel.py) | [Voxel](tests/test_real_komae_voxel.py) |
| Envelope sampling, shared Z, TREE integration and fixed-sun QA | [real_komae_solar](src/ouem/real_komae_solar.py) | [Solar / common consumer](tests/test_real_komae_solar.py), [shared vertical domain](tests/test_shared_vertical_domain.py) |
| Saved B1 readback and shared B2 CPU/GIS helpers | [b2_gvi](src/ouem/b2_gvi.py) | [Saved handoff and public API](tests/test_b2_gvi.py) |
| Meta modelled presence and fields mapped via the Envelope grid | [canopy_height_candidate](src/ouem/canopy_height_candidate.py) | [Meta presence](tests/test_meta_modelled_presence.py) |
| Frozen Komae presence/saved-TREE diagnostic and new-TREE full-array comparison | [komae_saved_tree_comparison](src/ouem/komae_saved_tree_comparison.py) | [Saved comparison](tests/test_komae_saved_tree_comparison.py), [full-array synthetic fixture](tests/test_real_komae_solar.py) |
| Read-only saved-run verification, QML styles and presentation manifest | [gis_visualization](src/ouem/gis_visualization.py) | [Visualization](tests/test_gis_visualization.py) |
| GIS-runtime alpha-safe styling and exact source-cell lookup | [gis_display](src/ouem/gis_display.py) | [Display helper](tests/test_gis_display.py) |
| GIS-runtime QGZ creation and separate-process reopen check | [gis_project](src/ouem/gis_project.py) | [Project](tests/test_gis_project.py) |
| Read-only saved Building/TREE/ground/observer diagnostics | [b1_geometry_diagnostics](src/ouem/b1_geometry_diagnostics.py) | [Diagnostics](tests/test_b1_geometry_diagnostics.py) |

The [closeout housekeeping audit](docs/planning/OUEM_B1_Closeout_Housekeeping_Audit_20261030.md)
records retained historical paths and future maintenance candidates; no cleanup
or prerequisite refactor is required to declare this bounded technical milestone.

Use Python 3.10–3.13 and the repository OUEM virtual environment.
[pyproject.toml](pyproject.toml) pins VoxCity 1.9.0 for new runs. Reproduce
historical 1.7.0 experiments in their recorded environment and checkout.
See the [compatibility record](docs/experiments/VOXCITY_190_COMPATIBILITY_20261204.md)
for the tested scope and commands for each environment.

```shell
python -m pip install -e .
python -m pytest -q -ra
```

On Windows, use `.venv/Scripts/python.exe` from an ordinary terminal. Keep
OUEM/VoxCity separate from QGIS/OSGeo4W Python; see the
[runtime architecture](docs/architecture.md), [execution runbook](scripts/work/README.md)
and [recorded Windows setup](docs/development/OUEM_Windows_Development_and_Remote_Setup_20261025.md).
The runbook and contracts own the accepted v0.1 CLI procedures.

No repository license has yet been selected; see [LICENSE](LICENSE).
