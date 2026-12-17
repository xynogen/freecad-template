"""lib/helper/geom.py and expect.py inside FreeCAD. Run by `mise run test-cad`."""

import math
from typing import cast

import Part
from support import raises

from helper import expect
from helper.cad import V, Wire
from helper.dims import ORIGIN, Box3, Clear, Direction, Disjoint, InsideBox, Span, Touch, Vec3
from helper.finish import edges
from helper.geom import (
    FlatEdges,
    bbox,
    box,
    disc,
    distance,
    hole,
    loft,
    offset,
    outer_edges,
    plane_faces,
    rect,
    revolve,
    rounded_box,
    shell,
    sweep,
)

VOL = 1e-3


def check_solids_and_expect() -> None:
    region = Box3(Span(1, 5), Span(2, 4), Span(0, 3))
    cube = box(region)
    assert abs(bbox(cube).x.hi - 5) < VOL, 'bbox reads extents'
    expect.extent('cube', cube, region)
    raises(lambda: expect.extent('cube', cube, Box3(Span(0, 5), Span(2, 4), Span(0, 3))), 'x spans 1..5, expected 0..5')

    drill = hole(1, 10, Vec3(0, 0, 0), Direction.Z_POS)
    assert abs(drill.BoundBox.ZMax - 10) < VOL and abs(drill.Volume - math.pi * 10) < 0.01, 'hole follows direction'
    raises(lambda: hole(0, 5, Vec3(0, 0, 0), Direction.Z_POS), 'radius and depth > 0')

    round_z = rounded_box(Box3(Span(0, 10), Span(0, 10), Span(0, 4)), 2)
    assert round_z.Volume < 400 and len(round_z.Solids) == 1, 'rounded_box rounds edges along Z'
    round_x = rounded_box(Box3(Span(0, 10), Span(0, 6), Span(0, 6)), 1, Direction.X_POS)
    assert round_x.Volume < 360, 'rounded_box rounds edges along X'
    raises(lambda: rounded_box(Box3(Span(0, 10), Span(0, 4), Span(0, 4)), 2), 'under half the shorter cross side')

    assert abs(rect(Span(0, 4), Span(0, 3)).Area - 12) < VOL, 'rect area'
    assert abs(disc(Vec3(0, 0, 0), 2).Area - math.pi * 4) < 0.01, 'disc area'
    raises(lambda: disc(Vec3(0, 0, 0), -1), 'radius > 0')

    other = box(Box3(Span(4, 8), Span(2, 4), Span(0, 3)))
    raises(lambda: expect.clear('cube', cube, {'other': other}), 'cube overlaps other by')
    raises(lambda: expect.void('cube', cube, Vec3(3, 3, 1)), 'expected empty space at (3, 3, 1)')
    raises(lambda: expect.solid('cube', cube, Vec3(9, 9, 9)), 'expected material at (9, 9, 9)')

    apart = box(Box3(Span(7, 8), Span(2, 4), Span(0, 3)))
    assert abs(distance(cube, apart) - 2) < VOL, 'distance: 2 mm gap along X'
    assert distance(cube, other) == 0, 'distance: 0 when shapes overlap'
    expect.gap('cube', cube, apart, 2 - VOL)
    raises(lambda: expect.gap('cube', cube, apart, 3), 'gap is 2 mm, needs at least 3 mm')
    assert offset(cube, 1).Volume > cube.Volume, 'offset > 0 grows the solid'
    assert offset(cube, -0.5).Volume < cube.Volume, 'offset < 0 shrinks the solid'
    raises(lambda: offset(cube, 0), 'distance != 0')
    raises(lambda: offset(cube, -1.5), 'collapses a solid 2 mm thin')


def check_profiles() -> None:
    tube = revolve(rect(Span(1, 2), Span(0, 3)), Direction.Y_POS)
    assert abs(tube.Volume - math.pi * (2**2 - 1**2) * 3) < 0.01, f'revolve: tube volume, got {tube.Volume:g}'
    raises(lambda: revolve(rect(Span(1, 2), Span(0, 3)), Direction.Y_POS, 0), '0 < degrees <= 360')

    square = Span(0, 2)
    prism = loft([rect(square, square).OuterWire, rect(square, square, 5).OuterWire], ruled=True)
    assert abs(prism.Volume - 20) < VOL, f'loft: 2 x 2 x 5 prism, got {prism.Volume:g}'
    raises(lambda: loft([rect(square, square).OuterWire]), 'at least 2 sections')

    path = cast(Wire, Part.Wire([Part.makeLine(V(0, 0, 0), V(0, 0, 5))]))
    rod = sweep(disc(ORIGIN, 1).OuterWire, path)
    assert abs(rod.Volume - math.pi * 5) < 0.01, f'sweep: r1 x 5 rod, got {rod.Volume:g}'


def check_shell() -> None:
    cube = box(Box3(Span(0, 10), Span(0, 10), Span(0, 10)))
    top = plane_faces(cube, Direction.Z_POS)
    assert len(top) == 1, f'plane_faces: one face up, got {len(top)}'
    cup = shell(cube, 1, top)
    assert abs(cup.Volume - (1000 - 8 * 8 * 9)) < 0.01, f'shell: 1 mm walls, open top, got {cup.Volume:g}'
    raises(lambda: shell(cube, 1, []), 'at least one open face')
    raises(lambda: shell(cube, 0, top), 'wall > 0')


def check_edge_selection() -> None:
    plate = box(Box3(Span(0, 20), Span(0, 10), Span(0, 4)))
    assert len(outer_edges(plate, Direction.Z_POS, 4)) == 4, 'outer_edges: the top face outline'
    pocketed = plate.cut(box(Box3(Span(7, 13), Span(3, 7), Span(2, 4))))
    assert len(edges(pocketed, FlatEdges('top edges', 8, 4))) == 8, 'FlatEdges: both rings on the top face'
    assert len(edges(pocketed, FlatEdges('outline', 4, 4, width=20))) == 4, 'FlatEdges: the 20 mm ring'
    assert len(edges(pocketed, FlatEdges('pocket rim', 4, 4, width=6))) == 4, 'FlatEdges: the 6 mm pocket rim'


def check_fits() -> None:
    cube = box(Box3(Span(0, 2), Span(0, 2), Span(0, 2)))
    beside = box(Box3(Span(2, 4), Span(0, 2), Span(0, 2)))
    apart = box(Box3(Span(3, 4), Span(0, 2), Span(0, 2)))
    overlap = box(Box3(Span(1, 3), Span(0, 2), Span(0, 2)))
    expect.fit('cube', cube, 'beside', beside, Disjoint())
    raises(lambda: expect.fit('cube', cube, 'overlap', overlap, Disjoint()), 'cube overlaps overlap by')
    expect.fit('cube', cube, 'beside', beside, Touch())
    raises(lambda: expect.fit('cube', cube, 'apart', apart, Touch()), 'must touch, gap is 1 mm')
    expect.fit('cube', cube, 'apart', apart, Clear(1 - VOL))
    raises(lambda: expect.fit('cube', cube, 'beside', beside, Clear(0.5)), 'gap is 0 mm, needs at least 0.5 mm')
    housing = box(Box3(Span(-2, 4), Span(-2, 4), Span(-2, 4))).cut(box(Box3(Span(-1, 3), Span(-1, 3), Span(-1, 3))))
    expect.fit('cube', cube, 'housing', housing, InsideBox())
    raises(lambda: expect.fit('beside', apart, 'cube', cube, InsideBox()), 'beside x spans 3..4, outside cube 0..2')
    raises(
        lambda: expect.fit('housing', housing, 'core', box(Box3(Span(-1.5, 0), Span(0, 1), Span(0, 1))), Disjoint()),
        'housing overlaps core',
    )
