# Kunitachi terrain-only TREE preparation

Synthetic-only implementation for [Issue #215](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/215). Real execution requires a separate review and authorization.

The frozen technical scenario is the building-free EPSG:6677 extent
`[-35032, -33782, -34968, -33718]`, nominal 1 m, using accepted 09LD1122
Standard DEM (SHA-256 `e361663312a7d2c72308ba6a97bbf67411b7d0fffdefa871301684821147c124`)
and the [previously checked Envelope](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/215#issuecomment-7239843532).
Its local directory is `data/work/kunitachi-height-envelope-64m-adbab2002b72415488aea00c4b8897ce/`.
Pin the manifest SHA-256 `225b08771af223152151f8b39c27a006f295cf214a46aeb6f5d90f64aab1437d`
and fingerprint `0a41606c0e5bae713cc81d9bb0cabd4c5c1257caf0ab26af81e50572429023fc`,
with the existing CHM acquisition, source evidence and Terrain acceptance.

After approval, a thin caller can bind those saved inputs and use the
following in-memory interfaces. This PR does not add a real-data entry point
or publication logic.

1. Use `build_terrain_only_base()` with the accepted Terrain and bounds.
   Record actual engine centres, DEM and D0. Check all centres are supported.
2. Classify valid Meta HAG on the saved Envelope grid with
   `effective_hag()` and `meta_presence_fields()`. Map that classification
   with `map_envelope_fields()` and sample the saved top, bottom and state with
   `sample_canopy()` at the same actual centres. Do not sample native CHM
   directly at engine centres or infer presence from height validity.
3. Pass aligned fields and the ground baseline to `integrate_common_canopy()`
   with `terrain_only=True` and the reviewed profile/provenance. Use the
   scalar oracle to verify no clipping, unchanged ground and surface and
   exact Current minus TREE versus No-Canopy equality. Account separately for
   model-positive cells with collapsed envelope, below-ground bottom or
   intervals lost in rounding. Keep any unexplained count unresolved.

The earlier read-only centre review found D0 about 72.7549972534 m and
2,472 modelled PRESENT / 1,624 ABSENT before allocation, with predicted
base/allocated/shared Z of 4/25/24 layers. These are prior observations
and predictions, not acceptance thresholds. Fingerprint integrity and
repeat-run voxel reproducibility are separate checks. If a reviewed caller
requires normal Windows PowerShell for publication, reuse the existing
[operator approach](../../../scripts/operations/README.md) without changing
permissions. Scientific validity and formal Canopy acceptance remain unverified.
