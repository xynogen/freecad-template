"""src/parts/spacer.py inside FreeCAD: the input sets the size, and check() rejects a spacer built for another input.
Run by `mise run test-cad`."""

from support import raises

from component.bought import fasteners
from framework import pipeline
from helper.dims import Assumed
from helper.geom import bbox
from parts.spacer import Spacer, SpacerSize

TALL = SpacerSize(fasteners.M4, Assumed(12.0, 'test size'))


def check_input_sets_size() -> None:
    shape = pipeline.built_shape(Spacer, TALL)
    height = bbox(shape).size.z
    assert abs(height - 12) < 1e-6, f'spacer height follows the input: expected 12 mm, got {height:g}'
    short = SpacerSize(fasteners.M4, Assumed(5.0, 'test size'))
    raises(lambda: Spacer.check(shape, short), 'spacer: z spans -12..0')
    raises(lambda: SpacerSize(fasteners.M4, Assumed(0.0, 'test')), 'height must be > 0 mm')
