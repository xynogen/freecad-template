"""lib/helper/pattern.py inside FreeCAD. Run by `mise run test-cad`."""

from support import fused, raises

from helper import pattern
from helper.dims import ORIGIN, Box3, Direction, Span, Turn, Vec3
from helper.geom import bbox, box

VOL = 1e-3


def check_patterns() -> None:
    cube = box(Box3(Span(0, 2), Span(0, 2), Span(0, 2)))
    assert abs(fused(pattern.linear(cube, Vec3(5, 0, 0), 3)).Volume - 24) < VOL, 'linear: 3 separate cubes'
    assert len(fused(pattern.linear(cube, Vec3(5, 0, 0), 3)).Solids) == 3, 'linear: copies stay apart'
    assert len(fused(pattern.grid(cube, 3, 2, 5, 5)).Solids) == 6, 'grid: 3x2 copies'
    ring = pattern.polar(box(Box3(Span(10, 12), Span(-1, 1), Span(0, 2))), Direction.Z_POS, 4)
    assert len(fused(ring).Solids) == 4, 'polar: 4 copies'
    assert abs(ring[1].BoundBox.YMax - 12) < VOL, 'polar: 2nd copy rotated 90 degrees about Z'
    holes = pattern.holes_at([Vec3(0, 0, 0), Vec3(10, 0, 0)], 1, 5, Direction.Z_POS)
    assert len(holes) == 2 and abs(holes[0].BoundBox.ZMax - 5) < VOL, 'holes_at: along direction'
    raises(lambda: pattern.linear(cube, Vec3(1, 0, 0), 0), 'count >= 1')
    raises(lambda: pattern.grid(cube, 0, 1, 1, 1), 'nx, ny >= 1')


def check_moves() -> None:
    bar = box(Box3(Span(1, 2), Span(0, 1), Span(0, 1)))
    mirrored = bbox(pattern.mirrored(bar, ORIGIN, Direction.X_POS))
    assert abs(mirrored.x.lo + 2) < VOL and abs(mirrored.x.hi + 1) < VOL, 'mirrored: x 1..2 becomes -2..-1'
    turned = bbox(pattern.turned(bar, Turn(Direction.Z_POS, 90)))
    assert abs(turned.y.lo - 1) < VOL and abs(turned.y.hi - 2) < VOL, 'turned: +90 about Z takes +X to +Y'
    assert abs(bar.BoundBox.XMin - 1) < VOL, 'turned leaves the original in place'
    assert pattern.turned(bar, Turn(Direction.Z_POS, 90)).isPartner(bar), 'turned moves the shape, no geometry copy'
