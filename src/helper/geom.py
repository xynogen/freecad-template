from collections.abc import Iterable, Mapping, Sequence
from typing import TypeVar

import Part

from helper.cad import Edge, Face, Shape, V, Vector
from helper.dims import Span

TOL = 1e-6

Item = TypeVar('Item')


class SelectionError(ValueError): ...


def select(items: Iterable[Item], what: str, count: int | None = None) -> list[Item]:
    found = list(items)
    if len(found) != count if count is not None else not found:
        raise SelectionError(f'{what}: expected {"at least one" if count is None else count}, found {len(found)}')
    return found


def box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Shape:
    x, y, z = Span(x0, x1), Span(y0, y1), Span(z0, z1)
    return Part.makeBox(x.length, y.length, z.length, V(x.lo, y.lo, z.lo))


def rect(x0: float, x1: float, y0: float, y1: float) -> Face:
    return Part.Face(Part.makePolygon([V(x0, y0, 0), V(x1, y0, 0), V(x1, y1, 0), V(x0, y1, 0), V(x0, y0, 0)]))


def disc(x: float, y: float, r: float) -> Face:
    return Part.Face(Part.Wire(Part.makeCircle(r, V(x, y, 0))))


def x_hole(radius: float, x: float, y: float, z: float, length: float) -> Shape:
    return Part.makeCylinder(radius, length, V(x, y, z), V(1, 0, 0))


def rounded_box(lx: float, ly: float, lz: float, base: Vector, r: float) -> Shape:
    box = Part.makeBox(lx, ly, lz, base)
    return box.makeFillet(r, [e for e in box.Edges if e.BoundBox.ZLength > lz - TOL])


def rounded_box_x(lx: float, ly: float, lz: float, base: Vector, r: float) -> Shape:
    assert lx > 0 and 0 < r < min(ly, lz) / 2
    box = Part.makeBox(lx, ly, lz, base)
    return box.makeFillet(r, [e for e in box.Edges if e.BoundBox.XLength > lx - TOL])


def solid_at(shape: Shape, x: float, y: float, z: float) -> bool:
    return shape.isInside(V(x, y, z), TOL, True)


def plane_faces(shape: Shape, normal: Vector, z: float | None = None) -> list[Face]:
    return [
        f
        for f in shape.Faces
        if f.Surface.TypeId == 'Part::GeomPlane'
        and f.normalAt(0, 0).getAngle(normal) < TOL
        and (z is None or abs(f.BoundBox.ZMin - z) < TOL)
    ]


def vertical_at(shape: Shape, points: Sequence[tuple[float, float]]) -> list[Edge]:
    return [
        e
        for e in shape.Edges
        if e.BoundBox.ZLength > TOL
        and e.BoundBox.XLength < TOL
        and e.BoundBox.YLength < TOL
        and any(abs(e.BoundBox.XMin - x) < TOL and abs(e.BoundBox.YMin - y) < TOL for x, y in points)
    ]


def outer_edges(shape: Shape, normal: Vector, z: float) -> list[Edge]:
    (face,) = select(plane_faces(shape, normal, z), f'face at z={z:g}', 1)
    return face.OuterWire.Edges


def chamfer_horizontal_perimeters(shape: Shape, z: float, size: float) -> Shape:
    edges = select(
        (
            edge
            for face in shape.Faces
            if face.BoundBox.ZLength < TOL and abs(face.BoundBox.ZMin - z) < TOL
            for edge in face.OuterWire.Edges
        ),
        f'horizontal perimeter at z={z:g}',
    )
    return shape.makeChamfer(size, edges)


def assert_single_solid(name: str, shape: Shape) -> None:
    assert not shape.isNull() and shape.isValid() and len(shape.Solids) == 1, name + ': invalid solid'


def clearance(box: Shape, obstacles: Sequence[Shape]) -> dict[str, float | None]:
    out: dict[str, float | None] = {}
    # No bottom side: the box sits on something.
    for side, n in (
        ('-x', V(-1, 0, 0)),
        ('+x', V(1, 0, 0)),
        ('-y', V(0, -1, 0)),
        ('+y', V(0, 1, 0)),
        ('+z', V(0, 0, 1)),
    ):
        face = next(f for f in box.Faces if f.normalAt(0, 0).getAngle(n) < TOL)
        prism = face.extrude(n * 1000)
        hits = [h for h in (o.common(prism) for o in obstacles) if h.Volume > TOL]
        out[side] = round(min(face.distToShape(h)[0] for h in hits), 2) if hits else None
    return out


def assert_disjoint(shapes: Mapping[str, Shape], max_overlap_mm3: float) -> None:
    names = list(shapes)
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            assert shapes[a].common(shapes[b]).Volume < max_overlap_mm3, a + ' collides with ' + b
