"""Self-checks inside FreeCAD: helper.pattern, sketch helpers, the pipeline contract, and every part builds and checks.
Run by `mise run test-cad`; the result goes to out/test-cad.log (the GUI binary does not forward stdout)."""

import contextlib
import os
import sys
import traceback
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'lib'))
sys.path.insert(0, str(ROOT / 'tests'))
LOG = ROOT / 'out' / 'test-cad.log'

import FreeCAD as App

from helper import expect, pattern
from helper import partdesign as pd
from helper.cad import Shape, Sketch
from helper.dims import Box3, Direction, Span, Vec3
from helper.geom import bbox, box, disc, hole, rect, rounded_box

VOL = 1e-3


def fused(shapes: list[Shape]) -> Shape:
    first, *rest = shapes
    return first.fuse(rest) if rest else first


def check_patterns():
    cube = box(Box3(Span(0, 2), Span(0, 2), Span(0, 2)))
    assert abs(fused(pattern.linear(cube, Vec3(5, 0, 0), 3)).Volume - 24) < VOL, 'linear: 3 separate cubes'
    assert len(fused(pattern.linear(cube, Vec3(5, 0, 0), 3)).Solids) == 3, 'linear: copies stay apart'
    assert len(fused(pattern.grid(cube, 3, 2, 5, 5)).Solids) == 6, 'grid: 3x2 copies'
    ring = pattern.polar(box(Box3(Span(10, 12), Span(-1, 1), Span(0, 2))), Direction.Z_POS, 4)
    assert len(fused(ring).Solids) == 4, 'polar: 4 copies'
    assert abs(ring[1].BoundBox.YMax - 12) < VOL, 'polar: 2nd copy rotated 90 degrees about Z'
    holes = pattern.holes_at([Vec3(0, 0, 0), Vec3(10, 0, 0)], 1, 5, Direction.Z_POS)
    assert len(holes) == 2 and abs(holes[0].BoundBox.ZMax - 5) < VOL, 'holes_at: along direction'
    for bad in (lambda: pattern.linear(cube, Vec3(1, 0, 0), 0), lambda: pattern.grid(cube, 0, 1, 1, 1)):
        try:
            bad()
        except ValueError:
            continue
        raise AssertionError('pattern must reject a zero count')


def raises(make: Callable[[], object], fragment: str) -> None:
    try:
        make()
    except (ValueError, AssertionError) as error:
        assert fragment in str(error), f'error should mention {fragment!r}, got {error}'
        return
    raise AssertionError(f'expected an error mentioning {fragment!r}')


def check_helpers():
    region = Box3(Span(1, 5), Span(2, 4), Span(0, 3))
    cube = box(region)
    assert bbox(cube) == Box3(Span(1, 5), Span(2, 4), Span(0, 3)) or abs(bbox(cube).x.hi - 5) < VOL, (
        'bbox reads extents'
    )
    expect.extent('cube', cube, region)
    raises(lambda: expect.extent('cube', cube, Box3(Span(0, 5), Span(2, 4), Span(0, 3))), 'x spans 1..5, expected 0..5')

    drill = hole(1, 10, Vec3(0, 0, 0), Direction.Z_POS)
    assert abs(drill.BoundBox.ZMax - 10) < VOL and abs(drill.Volume - 31.4159265) < 0.01, 'hole follows direction'
    raises(lambda: hole(0, 5, Vec3(0, 0, 0), Direction.Z_POS), 'radius and depth > 0')

    round_z = rounded_box(Box3(Span(0, 10), Span(0, 10), Span(0, 4)), 2)
    assert round_z.Volume < 400 and len(round_z.Solids) == 1, 'rounded_box rounds edges along Z'
    round_x = rounded_box(Box3(Span(0, 10), Span(0, 6), Span(0, 6)), 1, Direction.X_POS)
    assert round_x.Volume < 360, 'rounded_box rounds edges along X'
    raises(lambda: rounded_box(Box3(Span(0, 10), Span(0, 4), Span(0, 4)), 2), 'under half the shorter cross side')

    assert abs(rect(Span(0, 4), Span(0, 3)).Area - 12) < VOL, 'rect area'
    assert abs(disc(Vec3(0, 0, 0), 2).Area - 12.566370614) < 0.01, 'disc area'
    raises(lambda: disc(Vec3(0, 0, 0), -1), 'radius > 0')

    other = box(Box3(Span(4, 8), Span(2, 4), Span(0, 3)))
    raises(lambda: expect.clear('cube', cube, {'other': other}), 'cube overlaps other by')
    raises(lambda: expect.void('cube', cube, Vec3(3, 3, 1)), 'expected empty space at (3, 3, 1)')
    raises(lambda: expect.solid('cube', cube, Vec3(9, 9, 9)), 'expected material at (9, 9, 9)')


def pad_volume(draw: Callable[[Sketch], None], height: float = 3.0) -> float:
    doc = App.newDocument('SketchCheck')
    owner = pd.body(doc, 'Body', 'Body')
    sk = pd.sketch(owner, 'Sk', 0)
    draw(sk)
    doc.recompute()
    pd.check_constrained(sk)
    volume = pd.feature(owner, sk, 'Pad', 'Pad', height).Shape.Volume
    App.closeDocument(doc.Name)
    return volume


def check_sketches():
    expected = 3 * (20 * 10 - (4 - 3.14159265) * 2 * 2)
    assert abs(pad_volume(lambda sk: pd.rounded_rect(sk, Span(0, 20), Span(0, 10), 2)) - expected) < 0.01, (
        'rounded_rect area'
    )
    expected = 3 * (10 * 4 + 3.14159265 * 2 * 2)
    assert abs(pad_volume(lambda sk: pd.slot(sk, Span(0, 10), 0, 2)) - expected) < 0.01, 'slot area'
    triangle = [(0, 0), (10, 0), (0, 6)]
    assert abs(pad_volume(lambda sk: pd.polygon(sk, triangle)) - 3 * 30) < VOL, 'polygon area'
    try:
        pd.rounded_rect(None, Span(0, 4), Span(0, 4), 2)  # ty: ignore[invalid-argument-type]
    except ValueError:
        return
    raise AssertionError('rounded_rect must reject a radius of half the side')


def main() -> int:
    import test_pipeline

    try:
        check_helpers()
        check_patterns()
        check_sketches()
        print('PASS: pattern and sketch helpers')
        test_pipeline.check_contract()
        print('PASS: pipeline contract (inputs, duplicate placements, required part fields)')
        print(f'PASS: every part builds and checks: {test_pipeline.check_every_part()}')
    except Exception:  # noqa: BLE001 - report and return a nonzero status
        traceback.print_exc()
        return 1
    return 0


LOG.parent.mkdir(parents=True, exist_ok=True)
with LOG.open('w') as log, contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
    status = main()
os._exit(status)
