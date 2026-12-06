"""OUEM process, installed engine and GIS runtime checks."""

from __future__ import annotations

import base64
import hashlib
from importlib import metadata, util
import json
import os
from pathlib import Path
import sys

from ouem.runtime_evidence import PUBLIC_VOXCITY_URL, STANDARD_VOXCITY_COMMIT, STANDARD_VOXCITY_VERSION


GIS_ENVIRONMENT_VARIABLES = (
    "OSGEO4W_ROOT",
    "QGIS_PREFIX_PATH",
    "QGIS_PLUGINPATH",
    "GDAL_DATA",
    "PROJ_LIB",
)


def gis_environment_leaks(environment: dict[str, str] | None = None) -> list[str]:
    """Return variables which show that a GIS runtime leaked into OUEM."""

    env = os.environ if environment is None else environment
    leaks = [name for name in GIS_ENVIRONMENT_VARIABLES if env.get(name)]
    for name in ("PYTHONHOME", "PYTHONPATH"):
        value = env.get(name, "")
        if "qgis" in value.lower() or "osgeo4w" in value.lower():
            leaks.append(name)
    return leaks


def validate_ouem_runtime(expected_python: str | Path) -> None:
    """Fail unless this is the requested clean, repository-local interpreter."""

    expected = Path(expected_python).resolve()
    actual = Path(sys.executable).resolve()
    if actual != expected:
        raise RuntimeError(f"OUEM interpreter mismatch: expected {expected}, got {actual}")
    leaks = gis_environment_leaks()
    if leaks:
        names = ", ".join(leaks)
        raise RuntimeError(
            "GIS runtime variables are present in the OUEM process "
            f"({names}). Run this stage from a new Windows cmd or VS Code terminal."
        )


def verify_voxcity_provenance(expected_version, expected_commit):
    """Verify PEP 610 installation provenance and RECORD integrity, not upstream bytes."""
    result = {"expected_version": expected_version, "expected_commit": expected_commit,
              "verified": False, "method": "PEP 610 VCS origin + installed source RECORD hashes",
              "limitation": "Not an independent comparison with the upstream Git tree."}
    try:
        dist = metadata.distribution("voxcity")
        origin = json.loads(dist.read_text("direct_url.json") or "{}")
        vcs = origin.get("vcs_info", {})
        result.update(version=dist.version, commit=vcs.get("commit_id"), url=origin.get("url"))
        if (dist.version != expected_version or vcs.get("vcs") != "git"
                or vcs.get("commit_id") != expected_commit
                or origin.get("url", "").lower().removesuffix(".git")
                != PUBLIC_VOXCITY_URL.lower().removesuffix(".git")
                or origin.get("dir_info", {}).get("editable")):
            raise ValueError("VoxCity pinned non-editable VCS installation is not established")
        package = Path(dist.locate_file("voxcity")).resolve()
        spec = util.find_spec("voxcity")
        if spec is None or Path(spec.origin).resolve() != package / "__init__.py":
            raise ValueError("VoxCity import is shadowed or cannot be located")
        sources = {p.relative_to(package.parent).as_posix(): p for p in package.rglob("*.py")}
        records = {str(p): p for p in (dist.files or [])}
        if not sources:
            raise ValueError("VoxCity installed sources are unavailable")
        verified_sources = {}
        for name, path in sources.items():
            entry = records.get(name)
            if entry is None or entry.hash is None or entry.hash.mode != "sha256":
                raise ValueError(f"VoxCity source lacks a SHA-256 RECORD entry: {name}")
            digest = hashlib.sha256(path.read_bytes())
            actual = base64.urlsafe_b64encode(digest.digest()).decode().rstrip("=")
            if actual != entry.hash.value:
                raise ValueError(f"VoxCity installed source differs from RECORD: {name}")
            verified_sources[name] = digest.hexdigest()
        canonical = json.dumps(verified_sources, sort_keys=True, separators=(",", ":"),
                               ensure_ascii=False, allow_nan=False).encode("utf-8")
        result.update(verified=True, checked_source_files=len(verified_sources),
                      source_content_sha256=hashlib.sha256(canonical).hexdigest())
    except (OSError, ValueError, TypeError, metadata.PackageNotFoundError) as exc:
        result["reason"] = str(exc)
    return result


def standard_voxcity_provenance():
    """Verify the current project pin for new work and synthetic regressions."""
    return verify_voxcity_provenance(STANDARD_VOXCITY_VERSION, STANDARD_VOXCITY_COMMIT)


def memory_bytes(*, peak=False):
    """Process working set or its lifetime peak, using the standard library."""
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in ('PeakWorkingSetSize', 'WorkingSetSize',
                'QuotaPeakPagedPoolUsage', 'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage',
                'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage')]
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        query = ctypes.windll.psapi.GetProcessMemoryInfo
        query.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        query.restype = wintypes.BOOL
        if not query(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            raise OSError('GetProcessMemoryInfo failed')
        return int(counters.PeakWorkingSetSize if peak else counters.WorkingSetSize)
    # Linux RSS, for synthetic CI only. Targeted execution is ordinary Windows.
    if peak:
        from resource import getrusage, RUSAGE_SELF
        return getrusage(RUSAGE_SELF).ru_maxrss * 1024
    return int(Path('/proc/self/statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE')
