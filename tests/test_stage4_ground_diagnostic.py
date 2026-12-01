import numpy as np
import pytest

from ouem.stage4_ground_diagnostic import classify, empty_candidate, owner_diagnostics, summary


def test_owner_diagnostics_uses_only_supplied_cells():
    row = owner_diagnostics([80, 81, 83, 84], 78, 81.9, 8, "8")
    assert row["ground_fsum"] == row["ground_numpy"] == 82
    assert row["dem_range"] == 4
    assert row["max_cell_abs_conditioning"] == 2
    assert row["roof_minus_ground"] == pytest.approx(-0.1)
    assert row["bottom_minus_ground"] == -4
    assert row["span_roof_shift"] == 4
    assert row["measured_roof_shift"] == pytest.approx(8.1)
    assert classify(row)["nonpositive"]
    assert classify(row)["ground_range_over_three"]


def test_comparison_keeps_missing_values_and_disjoint_cohorts():
    rows = []
    for index, (top, measured) in enumerate([(9.5, 5), (10.3, None), (10.5, 0), (16, 9)]):
        row = owner_diagnostics([9, 11], 8, top, measured, None)
        row.update(classify(row))
        row.update(target=index < 3, lod=2 if index % 2 else 1)
        rows.append(row)
    result = summary(rows)
    assert result["all"]["comparison"]["roof_minus_ground"]["empty"] == 2
    assert result["all"]["comparison"]["source_span"]["empty"] == 0
    assert result["all"]["comparison"]["measured_height"]["missing"] == 1
    assert result["all"]["comparison"]["measured_height"]["nonpositive"] == 1
    assert result["all"]["comparison"]["measured_height"]["ordinary_roof_shift_over_half"] == 1
    assert result["target"]["flags"]["positive_under_half"] == 1
    assert result["lod2"]["buildings"] == 2
    assert result["context"]["intersections"] == {"none": 1}


def test_rounding_uses_engine_candidate_arithmetic():
    assert empty_candidate(0)
    assert empty_candidate(0.49)
    assert not empty_candidate(np.nextafter(0.5, 0.0))
    assert not empty_candidate(0.5)
