"""Compose verified Mixed-LoD members on one processing domain."""

import json

from pyproj import Transformer
from shapely.geometry import box

from ouem.consumers._source_h_geometry import decode
from ouem.consumers.mixed_lod import SCHEMA, PROFILE
from ouem.mixed_lod_selector import _intersects
from ouem.native.building.source_h_geometry import open_readonly, require
from ouem.standardize.building import deterministic_ouem_id


def load_members(watch, receipts, domain, target):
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
        require(len(recorded) == len(final_ids) and set(recorded) == final_ids.keys(), key,
                "final-domain IDs differ from verified member; regenerate only this member")
        selected = {}
        with open_readonly(artifacts["standard_gpkg"]) as db:
            query = "SELECT source_id,ouem_id,source_member,source_release,geometry,source_lod,measured_height FROM building"
            for sid, oid, held_member, release, blob, lod, measured in db.execute(query):
                require(sid not in selected and sid in final_ids and oid == deterministic_ouem_id(sid)
                        and (held_member, release, lod) == (member, raw["release"], final_ids[sid]),
                        key, "verified Building IDs, release, member or LoD differ")
                selected[sid] = (decode(blob), lod, measured)
                identities[sid] = dict(ouem_id=oid, member=member, lod=lod)
        require(selected.keys() == final_ids.keys(), key, "incomplete verified member")
        features.update(selected)
        targets.update(member_targets)
        members.append(dict(member=member, release=raw["release"], receipt_sha256=sha,
            original_bounds=receipt["aoi"]["bounds"], final_bounds=list(domain), selected=len(selected),
            targets=len(member_targets), binding="exact verified selected membership"))
    require(len({r["ouem_id"] for r in identities.values()}) == len(identities), "members", "duplicate OUEM ID")
    return features, targets, identities, members
