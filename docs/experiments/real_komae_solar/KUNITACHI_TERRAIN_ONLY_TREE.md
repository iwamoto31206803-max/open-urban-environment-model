# Kunitachi terrain-only TREE pilot

Implementation and bounded technical results for [Issue #215](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/215). Real execution requires a separate review and authorization.

The frozen technical scenario is the building-free EPSG:6677 extent
`[-35032, -33782, -34968, -33718]`, nominal 1 m, using accepted 09LD1122
Standard DEM (SHA-256 `e361663312a7d2c72308ba6a97bbf67411b7d0fffdefa871301684821147c124`)
and the [previously checked Envelope](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/215#issuecomment-7239843532).
Its local directory is `data/work/kunitachi-height-envelope-64m-adbab2002b72415488aea00c4b8897ce/`.
Pin the manifest SHA-256 `225b08771af223152151f8b39c27a006f295cf214a46aeb6f5d90f64aab1437d`
and fingerprint `0a41606c0e5bae713cc81d9bb0cabd4c5c1257caf0ab26af81e50572429023fc`,
with the existing CHM acquisition, source evidence and Terrain acceptance.

The `ouem.kunitachi_terrain_tree` caller binds those saved inputs and uses
the following in-memory interfaces.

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

## M1 Stage 2 bounded technical closeout

**Technical target attained — 2026-11-29.** The fixed Kunitachi 64 m
building-free, no-halo pilot reproduced the Meta CHMv2 → Height Envelope →
VoxCity TREE route on a second locality in EPSG:6677. This closes the defined
Stage 2 technical target. Overall M1 and Standard Canopy acceptance remain open.
The [independent exit review](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/215#issuecomment-7255527901) and
[owner decision](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/215#issuecomment-7255568159) set the scope.

### Source and execution evidence

- Saved Meta/WRI CHMv2 tile `1330021122` supplies estimated local-ground HAG.
  The [source preflight](../../planning/OUEM_Kunitachi_Data_Source_Preflight_v0.1.md)
  owns the acquisition record, CC BY 4.0 attribution context and Tokyo
  distribution terms. Imagery dates and model-weights revision remain unknown.
  Technical use of this bundle does not settle wider reuse or redistribution rights.
- The accepted DEM is Tokyo Tama tile `09LD1122`, 0.5 m source grid, with
  provider-declared T.P. [#216](https://github.com/iwamoto31206803-max/open-urban-environment-model/pull/216) retains the pending evidence
  history; [#217](https://github.com/iwamoto31206803-max/open-urban-environment-model/pull/217) records acceptance of the exact Terrain
  artifact. [#218](https://github.com/iwamoto31206803-max/open-urban-environment-model/pull/218) pins the bounded HAG+DEM scenario at
  CR=0.60 without an offset. Physical ground agreement and vertical accuracy
  remain unverified.
- [#219](https://github.com/iwamoto31206803-max/open-urban-environment-model/pull/219) supplied the Windows Envelope operator, with computational
  pin `dc477ad6c6bb3d99e2b039fc319fa3b2f438cf43`. [Envelope QA](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/215#issuecomment-7239843532)
  confirmed the published rasters, provenance and independent Float32 height
  calculation at all 4,096 cells, including 1,624 valid HAG zeros.
- [#220](https://github.com/iwamoto31206803-max/open-urban-environment-model/pull/220) added the terrain-only baseline through the common
  adapter; [#221](https://github.com/iwamoto31206803-max/open-urban-environment-model/pull/221) added the bounded caller.
  [TREE QA](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/215#issuecomment-7251622811) and its [review](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/215#issuecomment-7251669757)
  cover the merged caller at `31035df7be37c8ccdd2fdea35a239b4a2f00de1c`,
  VoxCity 1.7.0 CPU at `fa212656305328a9a657973bae26f352bfe813bc`, Numba enabled.

### Saved results and reproducibility

All 4,096 actual engine centres mapped one-to-one to the supported Envelope
grid. The two-stage HAG mapping returned 2,472 modelled PRESENT, 1,624 ABSENT
and 0 UNKNOWN. Height validity, the modelled presence decision and TREE
occupancy retain separate meanings. The caller fails closed for unsupported
or UNKNOWN inputs. Modelled ABSENT provides no independent observation of
absence, and the Bareland surface is an experimental class.

An independent integer-interval oracle matched the full saved occupancy.
The **64×64×24** Current contains **2,472 TREE columns and 15,980 TREE voxels**.
Replacing TREE with AIR matches No-Canopy at all 98,304 positions and preserves
the ground and discretized surface. D0 is **72.75499725341797 m**.

The original `data/work/kunitachi-tree-64m-0429a615527042c5b404f7b8c2b4f414/`
and repeat `data/work/kunitachi-tree-64m-repeat-60a26d6bf7bd42e4bcfd1cb23dd77594/`
matched **23/23 arrays byte-for-byte** on the same machine and runtime.
Both NPZ SHA-256 values are
`0c39613e5c1f551c51c7eb1e2ef3c169e23ea819a01e8fac46562cbb4e302ca0`;
both manifest SHA-256 values are
`5fe4ee844b79616080be51ae8aead44b37a5699253d46000c7d169dba11c484c`.
This is repeat-run evidence in addition to Envelope fingerprint integrity.

The local `data/work/kunitachi-tree-3d-0429a615/` includes
`kunitachi_tree_3d.gpkg`, `kunitachi_tree_3d.qgz` and
`saved_voxel_centres_preview.png`. PointZ readback and the saved-coordinate
preview were verified. QGIS reopened the layers; desktop 3D rendering remains
unverified. The [combined report](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/215#issuecomment-7255494338) owns the file
hashes and visualization details.

### Handoff to M4 and retained limits

- Preserve actual engine XY and its independent DEM samples. Even with maximum
  centre separation **0.000460 m**, **4,031** engine-centre DEM samples differed
  from those at the associated Envelope centres. Centre separation is a
  grid-registration observation; positional accuracy remains unverified.
- Retain the current ground-layer/rounding convention and quantify its effects.
  Voxel edge minus Envelope height was **+0.056999–1.987999 m** at the bottom
  and **+0.392998–1.811996 m** at the top. These are numerical differences
  under the saved convention. M3 retains physical ground/HAG compatibility,
  surveyed elevation, ecological accuracy and scientific calibration.
- The next candidate is a separately approved small Kunitachi
  Building/Terrain/Canopy integration. Review building priority, coverage and
  UNKNOWN, grid/vertical alignment, and context/halo before choosing wider
  domains and existing CPU B1/B2 analysis. Building integration, halo
  sufficiency, other CRS, other machines/backends and broad-scale applicability
  remain unverified. This checkpoint authorizes no new area or execution.
  Keep formal acceptance and rights separate from technical and scientific QA.

## Operator procedure after separate approval

Use the existing non-admin GEEKOM-A6 PowerShell approach. In the original
data checkout, fetch main and make a **new detached worktree at the reviewed
merged caller commit** as in the [operator README](../../../scripts/operations/README.md).
Leave the original checkout, its `.venv`, and the saved Envelope/code evidence
where they are. Set `$dataRepo` to its absolute path and `$operatorRepo` to
the new clean worktree. Pick a fresh run directory under `data/work`.

```powershell
$python = Join-Path $dataRepo '.venv/Scripts/python.exe'
$code = Join-Path $operatorRepo 'src'
$out = Join-Path $dataRepo ('data/work/kunitachi-tree-64m-' + [guid]::NewGuid().ToString('N'))
& $python -B -I -c 'import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module("ouem.kunitachi_terrain_tree",run_name="__main__")' $code --data-root $dataRepo --output $out
```

The caller verifies the inputs and pinned VoxCity installation before using
the public CPU API. Output creation uses an exclusive directory and file
writes, with no hardlink publication. On exit 0 expect `voxels.npz` and a
parseable `manifest.json` marked `COMPLETED`. Readback and per-array SHA-256
cover actual centres, ground/base, mapped presence, top/bottom/state,
relative endpoints, Current, No-Canopy and TREE mask. On failure preserve
diagnostics at the new path. A bundle without a valid completion manifest is
incomplete. Review saved results independently before proceeding.

For later QGIS/3D handoff use `centre_x/y` in EPSG:6677 as the XY positions
and `D0_H_m + k + 0.5` as voxel-centre Z at nominal 1 m; voxel interval
edges use `D0_H_m + k`. The u/v storage order is not a north-up GeoTIFF.
An exporter would need to use the actual coordinates, class codes and
vertical declaration in the manifest. This caller emits no visualization,
building, Solar or GVI products.
