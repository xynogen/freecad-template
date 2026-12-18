import itertools
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import TypeVar, cast

import Part

from helper.cad import Edge, Face, Shape, Wire, vector
from helper.dims import ORIGIN, Box3, Direction, Span, Turn, Vec3, align

TOL = 1e-6

Item = TypeVar('Item')


class SelectionError(ValueError): ...


def select(items: Iterable[Item], what: str, count: int | None = None) -> list[Item]:
    found = list(items)
    if len(found) != count if count is not None else not found:
        raise SelectionError(f'{what}: expected {"at least one" if count is None else count}, found {len(found)}')
    return found


def box(region: Box3) -> Shape:
    return cast(Shape, Part.makeBox(*region.size.as_tuple(), vector(region.min)))


def bbox(shape: Shape) -> Box3:
    """Real extents: spline control points do not count (BoundBox would include them)."""
    b = shape.optimalBoundingBox(False, False)
    return Box3(Span(b.XMin, b.XMax), Span(b.YMin, b.YMax), Span(b.ZMin, b.ZMax))


def rect(x: Span, y: Span, z: float = 0) -> Face:
    corners = [Vec3(x.lo, y.lo, z), Vec3(x.hi, y.lo, z), Vec3(x.hi, y.hi, z), Vec3(x.lo, y.hi, z)]
    return cast(Face, Part.Face(Part.makePolygon([vector(c) for c in (*corners, corners[0])])))


def disc(center: Vec3, radius: float) -> Face:
    if radius <= 0:
        raise ValueError(f'disc needs radius > 0, got {radius:g}')
    return cast(Face, Part.Face(Part.Wire(Part.makeCircle(radius, vector(center)))))


def hexagon(center: Vec3, across_flats: float) -> Face:
    if across_flats <= 0:
        raise ValueError(f'hexagon needs across_flats > 0, got {across_flats:g}')
    r = across_flats / math.sqrt(3)
    corners = [
        Vec3(center.x + r * math.cos(math.pi / 3 * i), center.y + r * math.sin(math.pi / 3 * i), center.z)
        for i in range(6)
    ]
    return cast(Face, Part.Face(Part.makePolygon([vector(c) for c in (*corners, corners[0])])))


def hole(radius: float, depth: float, at: Vec3, direction: Direction) -> Shape:
    if radius <= 0 or depth <= 0:
        raise ValueError(f'hole needs radius and depth > 0, got {radius:g}, {depth:g}')
    return cast(Shape, Part.makeCylinder(radius, depth, vector(at), vector(direction)))


def _placed(shape: Shape, turn: Turn, at: Vec3) -> Shape:
    return shape.rotated(vector(ORIGIN), vector(turn.axis), turn.degrees).translated(vector(at))


def teardrop(
    radius: float, depth: float, at: Vec3, direction: Direction, up: Direction, flat_top: bool = False
) -> Shape:
    """A `hole` whose top rises in two 45 degree tangents to a point toward `up`, so a horizontal hole prints without
    support. Pass the part's `rotation.up`. `flat_top` cuts the point level with the circle: a bridge of 0.83 r."""
    if radius <= 0 or depth <= 0:
        raise ValueError(f'teardrop needs radius and depth > 0, got {radius:g}, {depth:g}')
    if up in (direction, -direction):
        raise ValueError(f'teardrop up {up.name} must be across its direction {direction.name}')
    s = radius / math.sqrt(2)
    left, right = Vec3(-s, s, 0), Vec3(s, s, 0)
    if flat_top:
        f = radius * (math.sqrt(2) - 1)
        top = [Vec3(-f, radius, 0), Vec3(f, radius, 0)]
    else:
        top = [Vec3(0, radius * math.sqrt(2), 0)]
    corners = [left, *top, right]
    arc = Part.Arc(vector(right), vector(Vec3(0, -radius, 0)), vector(left)).toShape()
    lines = [Part.makeLine(vector(a), vector(b)) for a, b in itertools.pairwise(corners)]
    drop = cast(Face, Part.Face(Part.Wire([arc, *lines]))).extrude(vector(Direction.Z_POS * depth))
    return _placed(drop, align(Direction.Z_POS, -direction, up=(Direction.Y_POS, up)), at)


def counterbore_bridge(hole_radius: float, bore_radius: float, at: Vec3, direction: Direction, layer: float) -> Shape:
    """Extra void for a counterbore that opens toward the bed: one layer as a slot as wide as the hole, then one layer as
    a square, so the step prints as two short bridges instead of loops in mid-air. Cut it with the counterbore and hole.
    `at` is the step centre, `direction` points from the counterbore into the hole; put the step on a layer boundary."""
    if not 0 < hole_radius < bore_radius:
        raise ValueError(
            f'counterbore_bridge needs 0 < hole_radius < bore_radius, got {hole_radius:g}, {bore_radius:g}'
        )
    if layer <= 0:
        raise ValueError(f'counterbore_bridge needs layer > 0, got {layer:g}')
    r, b = hole_radius, bore_radius
    bore = hole(b, layer, ORIGIN, Direction.Z_POS)
    slot = box(Box3(Span(-b, b), Span(-r, r), Span(0, layer))).common(bore)
    square = box(Box3(Span(-r, r), Span(-r, r), Span(layer, 2 * layer)))
    return _placed(slot.fuse(square).removeSplitter(), align(Direction.Z_POS, -direction), at)


def rounded_box(region: Box3, radius: float, axis: Direction = Direction.Z_POS) -> Shape:
    """Box with the four edges parallel to `axis` rounded."""
    size = region.size
    lengths = {'X': size.x, 'Y': size.y, 'Z': size.z}
    along = axis.name[0]
    across = min(length for name, length in lengths.items() if name != along)
    if not 0 < radius < across / 2:
        raise ValueError(f'rounded_box radius {radius:g} must be under half the shorter cross side {across:g}')
    solid = box(region)
    parallel = [e for e in solid.Edges if getattr(e.BoundBox, along + 'Length') > lengths[along] - TOL]
    return solid.makeFillet(radius, parallel)


def plane_faces(shape: Shape, normal: Direction, z: float | None = None) -> list[Face]:
    facing = vector(normal)
    return [
        f
        for f in shape.Faces
        if f.Surface.TypeId == 'Part::GeomPlane'
        and f.normalAt(0, 0).getAngle(facing) < TOL
        and (z is None or abs(f.BoundBox.ZMin - z) < TOL)
    ]


def outer_edges(shape: Shape, normal: Direction, z: float) -> list[Edge]:
    (face,) = select(plane_faces(shape, normal, z), f'face at z={z:g}', 1)
    return face.OuterWire.Edges


def extrude(face: Face, direction: Direction, length: float) -> Shape:
    if length <= 0:
        raise ValueError(f'extrude needs length > 0, got {length:g}')
    return face.extrude(vector(direction * length))


def revolve(face: Face, axis: Direction, degrees: float = 360, about: Vec3 = ORIGIN) -> Shape:
    if not 0 < degrees <= 360:
        raise ValueError(f'revolve needs 0 < degrees <= 360, got {degrees:g}')
    return face.revolve(vector(about), vector(axis), degrees)


def loft(sections: Sequence[Wire], ruled: bool = False) -> Shape:
    if len(sections) < 2:
        raise ValueError(f'loft needs at least 2 sections, got {len(sections)}')
    return cast(Shape, Part.makeLoft(list(sections), True, ruled))


def sweep(profile: Wire, path: Wire, frenet: bool = False) -> Shape:
    return path.makePipeShell([profile], True, frenet)


def shell(solid: Shape, wall: float, open_faces: Sequence[Face], tol: float = 1e-3) -> Shape:
    """Hollow the solid inward, leaving `open_faces` open. A wall too thick for the solid fails here, with the numbers."""
    if wall <= 0:
        raise ValueError(f'shell needs wall > 0, got {wall:g}')
    if not open_faces:
        raise ValueError('shell needs at least one open face, or the cavity is sealed inside')
    hollow = solid.makeThickness(open_faces, -wall, tol)
    if hollow.isNull() or hollow.Volume >= solid.Volume:
        raise ValueError(f'shell wall {wall:g} mm does not fit this solid (volume {solid.Volume:.4g} mm3)')
    return hollow


def offset(solid: Shape, distance: float, tol: float = 1e-3) -> Shape:
    """Grow (distance > 0) or shrink (< 0) the solid. A shrink that collapses it fails here, with the numbers."""
    if distance == 0:
        raise ValueError('offset needs distance != 0')
    thinnest = min(bbox(solid).size.as_tuple())
    # ponytail: OCC segfaults on a collapsing shrink; this catches the box case, a thin concave wall can still crash.
    if -distance >= thinnest / 2:
        raise ValueError(f'offset {distance:g} mm collapses a solid {thinnest:g} mm thin')
    moved = solid.makeOffsetShape(distance, tol)
    grew = not moved.isNull() and moved.Volume > solid.Volume
    if not moved.isValid() or grew != (distance > 0):
        raise ValueError(f'offset {distance:g} mm does not fit this solid (volume {solid.Volume:.4g} mm3)')
    return moved


def distance(a: Shape, b: Shape) -> float:
    """Shortest gap between two shapes; 0 when they touch or overlap."""
    return a.distToShape(b)[0]


def diagnose(name: str, shape: Shape) -> None:
    """Run FreeCAD's full shape check; it raises with the failing sub-shapes named."""
    try:
        shape.check(True)
    except Exception as error:
        raise ValueError(f'{name}: shape check failed: {error}') from error


@dataclass(frozen=True)
class FlatEdges:
    """Edges lying in the horizontal plane at `z`; `width` (X extent of a whole outline) picks one outline among several."""

    name: str
    count: int
    z: float
    width: float | None = None

    def matches(self, shape: Shape, edge: Edge, /) -> bool:
        b = edge.BoundBox
        if not (abs(b.ZMin - self.z) < TOL and b.ZLength < TOL):
            return False
        if self.width is None:
            return True
        flat_faces = plane_faces(shape, Direction.Z_POS, self.z) + plane_faces(shape, Direction.Z_NEG, self.z)
        outlines = [w for f in flat_faces for w in f.Wires if abs(w.BoundBox.XLength - self.width) < TOL]
        return any(edge.isSame(e) for w in outlines for e in w.Edges)
