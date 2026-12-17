"""One named helper per geometry requirement; each asserts once and stops at the first failure."""

from collections.abc import Mapping
from typing import assert_never

from helper.cad import Shape, TriMesh, vector
from helper.dims import Box3, Clear, Disjoint, Fit, InsideBox, Touch, Vec3
from helper.geom import TOL, bbox, distance


def _at(point: Vec3) -> str:
    return f'({point.x:g}, {point.y:g}, {point.z:g})'


def single_solid(name: str, shape: Shape) -> None:
    assert not shape.isNull(), f'{name}: shape is empty'
    assert shape.isValid(), f'{name}: shape is invalid'
    assert len(shape.Solids) == 1, f'{name}: expected one solid, found {len(shape.Solids)}'


def solid(name: str, shape: Shape, at: Vec3) -> None:
    assert shape.isInside(vector(at), TOL, True), f'{name}: expected material at {_at(at)}'


def void(name: str, shape: Shape, at: Vec3) -> None:
    assert not shape.isInside(vector(at), TOL, True), f'{name}: expected empty space at {_at(at)}'


def extent(name: str, shape: Shape, expected: Box3, tol: float = 0.01) -> None:
    actual = bbox(shape)
    for axis in 'xyz':
        got, want = getattr(actual, axis), getattr(expected, axis)
        assert abs(got.lo - want.lo) <= tol and abs(got.hi - want.hi) <= tol, (
            f'{name}: {axis} spans {got.lo:g}..{got.hi:g}, expected {want.lo:g}..{want.hi:g}'
        )


def _boxes_apart(a: Shape, b: Shape) -> bool:
    """BoundBox may be loose but never too small, so boxes apart (or only touching) prove no shared material."""
    p, q = a.BoundBox, b.BoundBox
    return (
        p.XMax <= q.XMin
        or q.XMax <= p.XMin
        or p.YMax <= q.YMin
        or q.YMax <= p.YMin
        or p.ZMax <= q.ZMin
        or q.ZMax <= p.ZMin
    )


def clear(name: str, shape: Shape, others: Mapping[str, Shape], max_overlap_mm3: float = TOL) -> None:
    for other_name, other in others.items():
        if _boxes_apart(shape, other):
            continue
        overlap = shape.common(other).Volume
        assert overlap < max_overlap_mm3, f'{name} overlaps {other_name} by {overlap:.3g} mm3'


def disjoint(shapes: Mapping[str, Shape], max_overlap_mm3: float = TOL) -> None:
    names = list(shapes)
    for i, a in enumerate(names):
        clear(a, shapes[a], {b: shapes[b] for b in names[i + 1 :]}, max_overlap_mm3)


def gap(name: str, a: Shape, b: Shape, at_least: float) -> None:
    actual = distance(a, b)
    assert actual >= at_least, f'{name}: gap is {actual:.3g} mm, needs at least {at_least:g} mm'


def fit(a_name: str, a: Shape, b_name: str, b: Shape, wanted: Fit) -> None:
    pair = f'{a_name} / {b_name}'
    match wanted:
        case Disjoint():
            clear(a_name, a, {b_name: b})
        case Touch():
            clear(a_name, a, {b_name: b})
            actual = distance(a, b)
            assert actual < TOL, f'{pair}: must touch, gap is {actual:.3g} mm'
        case Clear(at_least):
            gap(pair, a, b, at_least)
        case InsideBox():
            clear(a_name, a, {b_name: b})
            inner, outer = bbox(a), bbox(b)
            for axis in 'xyz':
                i, o = getattr(inner, axis), getattr(outer, axis)
                assert o.lo - TOL <= i.lo and i.hi <= o.hi + TOL, (
                    f'{pair}: {a_name} {axis} spans {i.lo:g}..{i.hi:g}, outside {b_name} {o.lo:g}..{o.hi:g}'
                )
        case _:
            assert_never(wanted)


def watertight(name: str, mesh: TriMesh) -> None:
    assert mesh.isSolid(), f'{name}: mesh is not a closed solid'
    assert not mesh.hasNonManifolds(), f'{name}: mesh has non-manifold edges'
    assert not mesh.hasSelfIntersections(), f'{name}: mesh intersects itself'


def fits_bed(name: str, shape: Shape, bed: Box3) -> None:
    size, room = bbox(shape).size, bed.size
    assert size.x <= room.x and size.y <= room.y and size.z <= room.z, (
        f'{name}: {size.x:.1f} x {size.y:.1f} x {size.z:.1f} mm does not fit the {room.x:g} x {room.y:g} x {room.z:g} mm bed'
    )
