# Kunitachi terrain-only TREE preparation

Implementation and synthetic checks for [Issue #215](https://github.com/iwamoto31206803-max/open-urban-environment-model/issues/215). Real execution requires a separate review and authorization.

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
