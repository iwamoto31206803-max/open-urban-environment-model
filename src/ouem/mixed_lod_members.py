"""Compose verified Mixed-LoD members on one processing domain."""

import json

from pyproj import Transformer
from shapely.geometry import box

from ouem.consumers._source_h_geometry import decode
from ouem.consumers import _mixed_lod_raw as city
from ouem.consumers.mixed_lod import SCHEMA, PROFILE, face_keys
from ouem.mixed_lod_selector import _intersects
from ouem.native.building.source_h_geometry import inspect_geopackage, open_readonly, polygons, require
from ouem.standardize.building import deterministic_ouem_id
from ouem.standardize.building.mixed_lod import SETTINGS, map_xy


def context_from_converter(watch, key, receipt, new_ids):
    """Project newly included LoD1 context from the already verified whole-member pass."""
    refs = receipt["artifacts"]
    member_ref = receipt["raw_source"]["members"][0]
    files = {role: watch.capture(f"{key}_{role}", refs[role]["path"], refs[role]["sha256"], refs[role]["size_bytes"])
             for role in ("raw_gml", "lod1_gpkg")}
    raw = city.read_member(files["raw_gml"].read_bytes(), member_ref["member"], member_ref)
    snapshot = inspect_geopackage(files["lod1_gpkg"], "bldg:Building")
    with open_readonly(files["lod1_gpkg"]) as db:
        heights = dict(db.execute('SELECT id,measuredHeight FROM "bldg:Building"'))
    projector = Transformer.from_crs(6668, 6677, **SETTINGS)
    rebound = {}
    for sid in sorted(new_ids):
        lods, _, declared = raw[sid]
        tree = snapshot.features[sid]
        require(set(lods) == {1} and face_keys(lods[1]) == face_keys(polygons(tree)), sid,
                "added context does not reconcile with the validated LoD1 Converter pass")
        height = heights[sid]
        expected = None
        if declared:
            require(len(declared) == 1 and declared[0][1:] == ("m", 0), sid, "unsupported measuredHeight")
            expected = float(declared[0][0])
        require(height == expected, sid, "added context measuredHeight differs from Raw")
        rebound[sid] = (map_xy(tree, lambda x, y: projector.transform(x, y, errcheck=True)), 1,
                        None if height == -9999 else height)
    return rebound


def load_members(watch, receipts, domain, target, *, extend_context=False):
    """Rebind membership using full verified Raw faces, preserving original receipts."""
    require(receipts and box(*domain).covers(box(*target)), "members", "invalid domain, target or member list")
    project = Transformer.from_crs(6668, 6677, always_xy=True)
    features, targets, identities, members = {}, set(), {}, []
    seen_raw, seen_members = set(), set()
    release_crs = None
    for idx, (locator, sha) in enumerate(receipts):
        key = f"member_{idx}"
        receipt = watch.capture(key, locator, sha, json_data=True)
        require((receipt["schema"], receipt["profile"], receipt["execution_status"], receipt["consumer_validation"])
                == (SCHEMA, PROFILE, "COMPLETED", "PASS"), key, "passing member receipt required")
        raw = receipt["raw_source"]
        identity = (raw["release"], receipt["crs"])
        if release_crs is None:
            release_crs = identity
        crs = identity[1]
        require(identity == release_crs and crs["output_horizontal_epsg"] == 6677
                and crs["vertical_epsg"] == 6695 and crs["vertical_operation"] == "identity_H"
                and len(raw["members"]) == 1, key, "inconsistent release, CRS or H semantics")
        member = raw["members"][0]["member"]
        require(member not in seen_members, key, "duplicate source member")
        seen_members.add(member)
        refs = receipt["artifacts"]
        artifacts = {}
        for kind in ("selector_manifest", "selector_geometry", "standard_gpkg"):
            ref = refs[kind]
            artifacts[kind] = watch.capture(f"{key}_{kind}", ref["path"], ref["sha256"], ref["size_bytes"],
                                            json_data=kind == "selector_manifest")
        selector = artifacts["selector_manifest"]
        require(selector["source"] == raw and selector["aoi"] == receipt["aoi"], key, "selector provenance differs")
        inventory = {r["source_id"]: r for r in selector["records"]}
        require(len(inventory) == len(selector["records"]) and not seen_raw.intersection(inventory), key, "duplicate Raw source ID")
        seen_raw.update(inventory)
        final_ids, member_targets = {}, set()
        with artifacts["selector_geometry"].open(encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                sid, lod = row["source_id"], row["selected_lod"]
                require(inventory[sid]["selected_lod"] == lod, key, "selector LoD differs")
                if _intersects(row["faces"], box(*domain), project.transform):
                    final_ids[sid] = lod
                    if _intersects(row["faces"], box(*target), project.transform):
                        member_targets.add(sid)
        recorded = receipt["validation"]["matched_ids"]
        old_ids = set(recorded)
        added = final_ids.keys()-old_ids
        require(len(recorded) == len(old_ids) and old_ids <= final_ids.keys()
                and (not added or (extend_context and not added & member_targets
                     and all(final_ids[sid] == 1 for sid in added))), key,
                "final-domain IDs differ outside the allowed LoD1 context extension")
        selected = {}
        with open_readonly(artifacts["standard_gpkg"]) as db:
            query = "SELECT source_id,ouem_id,source_member,source_release,geometry,source_lod,measured_height FROM building"
            for sid, oid, held_member, release, blob, lod, measured in db.execute(query):
                require(sid not in selected and sid in final_ids and oid == deterministic_ouem_id(sid)
                        and (held_member, release, lod) == (member, raw["release"], final_ids[sid]),
                        key, "verified Building IDs, release, member or LoD differ")
                selected[sid] = (decode(blob), lod, measured)
                identities[sid] = dict(ouem_id=oid, member=member, lod=lod)
        require(selected.keys() == old_ids, key, "incomplete verified member")
        if added:
            selected.update(context_from_converter(watch, key, receipt, added))
            identities.update({sid: dict(ouem_id=deterministic_ouem_id(sid), member=member, lod=1) for sid in added})
        features.update(selected)
        targets.update(member_targets)
        members.append(dict(member=member, release=raw["release"], receipt_sha256=sha,
            original_bounds=receipt["aoi"]["bounds"], final_bounds=list(domain), selected=len(selected),
            targets=len(member_targets), added_context=sorted(added),
            binding="verified existing selection and whole-member LoD1 context" if added else "exact verified selected membership"))
    require(len({r["ouem_id"] for r in identities.values()}) == len(identities), "members", "duplicate OUEM ID")
    return features, targets, identities, members
