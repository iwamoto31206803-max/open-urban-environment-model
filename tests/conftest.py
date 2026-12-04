import pytest


@pytest.fixture
def standard_voxcity_runtime(monkeypatch):
    """Select the checked project pin inside a synthetic legacy-workflow fixture."""
    from ouem import komae_integration

    def select(*modules):
        for module in (komae_integration, *modules):
            monkeypatch.setattr(module, "voxcity_provenance", komae_integration.standard_voxcity_provenance)

    return select


@pytest.fixture
def standard_candidate_b_runtime(standard_voxcity_runtime):
    from ouem import candidate_b_canopy, candidate_b_canopy_run, candidate_b_envelope, candidate_b_gvi, candidate_b_solar

    standard_voxcity_runtime(candidate_b_canopy, candidate_b_canopy_run, candidate_b_envelope,
                             candidate_b_gvi, candidate_b_solar)


@pytest.fixture
def standard_komae_runtime(standard_voxcity_runtime):
    from ouem import real_komae_solar, real_komae_voxel

    standard_voxcity_runtime(real_komae_solar, real_komae_voxel)


@pytest.fixture
def standard_height_voxel_runtime(monkeypatch):
    """Run the shared numeric core in authored tests with today's exact project pin."""
    from ouem import synthetic_height_voxel
    from ouem.komae_integration import standard_voxcity_provenance

    monkeypatch.setattr(synthetic_height_voxel, "voxcity_provenance", standard_voxcity_provenance)


@pytest.fixture(scope="module")
def standard_source_h_runtime():
    from ouem.adapters import source_h_synthetic_voxel
    from ouem.komae_integration import standard_voxcity_provenance

    engine = standard_voxcity_provenance()
    assert engine["verified"], engine
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(source_h_synthetic_voxel, "VERSION", engine["version"])
        patch.setattr(source_h_synthetic_voxel, "PIN", engine["commit"])
        yield
