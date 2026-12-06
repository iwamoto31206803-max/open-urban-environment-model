"""Extent and context buffer for retained source-H voxel models."""
from dataclasses import dataclass
import math

from ouem.native.building.source_h_geometry import require

ROI = (-23320, -40760, -23256, -40696)
DOMAIN = (-23352, -40792, -23224, -40664)


def number(value, field):
    require(type(value) in (int, float), field, 'finite number required')
    try:
        result = float(value)
    except OverflowError:
        require(False, field, 'finite number required')
    require(math.isfinite(result), field, 'finite number required')
    return result


def rectangle(values, field):
    require(type(values) in (list, tuple) and len(values) == 4, field, 'four coordinates required')
    result = tuple(number(v, field) for v in values)
    require(result[0] < result[2] and result[1] < result[3], field, 'ordered positive rectangle required')
    return result


@dataclass(frozen=True)
class Extent:
    analysis: tuple = ROI
    buffer_m: float = 32.

    def __post_init__(self):
        object.__setattr__(self, 'analysis', rectangle(self.analysis, 'analysis_extent'))
        value = number(self.buffer_m, 'context_buffer_m')
        require(value > 0, 'context_buffer_m', 'positive context required for existing crop diagnostics')
        object.__setattr__(self, 'buffer_m', value)
        rectangle(self.domain, 'computation_reference')

    @property
    def domain(self):
        x0, y0, x1, y1 = self.analysis
        b = self.buffer_m
        return x0-b, y0-b, x1+b, y1+b
