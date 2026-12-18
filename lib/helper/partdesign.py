import itertools
import math
from collections.abc import Callable, Sequence
from typing import Literal, TypeVar, cast

import FreeCAD as App
import Part
import Sketcher

from helper.cad import Body, Document, DocumentObject, Edge, Feature, Shape, Sketch, V, Vector
from helper.dims import Span

Obj = TypeVar('Obj', bound=DocumentObject)


def body(doc: Document, name: str, label: str) -> Body:
    obj = cast(Body, doc.addObject('PartDesign::Body', name))
    obj.Label = label
    return obj


def sketch(owner: Body, name: str, z: float) -> Sketch:
    """A sketch on the XY plane at height `z`."""
    obj = cast(Sketch, owner.Document.addObject('Sketcher::SketchObject', name))
    owner.addObject(obj)
    obj.Placement.Base.z = z
    return obj


def sketch_yz(owner: Body, name: str, x: float) -> Sketch:
    """A sketch on the YZ plane at `x`: sketch X is world Y, sketch Y is world Z, normal +X."""
    obj = sketch(owner, name, 0)
    obj.Placement = App.Placement(V(x, 0, 0), App.Rotation(0.5, 0.5, 0.5, 0.5))
    return obj


def rectangle(sk: Sketch, x: Span, y: Span) -> None:
    corners = [(x.lo, y.lo), (x.hi, y.lo), (x.hi, y.hi), (x.lo, y.hi)]
    ids = [sk.addGeometry(Part.LineSegment(V(*corners[i], 0), V(*corners[(i + 1) % 4], 0)), False) for i in range(4)]
    constraints = []
    for i in range(4):
        constraints.append(Sketcher.Constraint('Coincident', ids[i], 2, ids[(i + 1) % 4], 1))
        constraints.append(Sketcher.Constraint('Horizontal' if i % 2 == 0 else 'Vertical', ids[i]))
    constraints += [
        Sketcher.Constraint('DistanceX', ids[0], 1, x.lo),
        Sketcher.Constraint('DistanceY', ids[0], 1, y.lo),
        Sketcher.Constraint('Distance', ids[0], x.length),
        Sketcher.Constraint('Distance', ids[1], y.length),
    ]
    sk.addConstraint(constraints)


def circle(sk: Sketch, center: tuple[float, float], radius: float) -> None:
    if radius <= 0:
        raise ValueError(f'circle needs radius > 0, got {radius:g}')
    index = sk.addGeometry(Part.Circle(V(*center, 0), V(0, 0, 1), radius), False)
    sk.addConstraint(Sketcher.Constraint('Radius', index, radius))
    _fix_center(sk, index, center)


def _fix_center(sk: Sketch, index: int, center: tuple[float, float]) -> None:
    x, y = center
    if x == 0 and y == 0:
        sk.addConstraint(Sketcher.Constraint('Coincident', index, 3, -1, 1))
    else:
        sk.addConstraint(Sketcher.Constraint('DistanceX', index, 3, float(x)))
        sk.addConstraint(Sketcher.Constraint('DistanceY', index, 3, float(y)))


def teardrop(
    sk: Sketch, center: tuple[float, float], radius: float, tip_deg: float = 90, flat_top: bool = False
) -> None:
    """A circle whose top rises in two 45 degree tangents to a point at `tip_deg` from sketch +X (90 is sketch +Y).
    Aim the tip at the part's `rotation.up` so a horizontal hole prints without support; `flat_top` cuts the point
    level with the circle."""
    if radius <= 0:
        raise ValueError(f'teardrop needs radius > 0, got {radius:g}')
    cx, cy = center

    def polar(offset_deg: float, distance: float) -> tuple[float, float]:
        a = math.radians(tip_deg + offset_deg)
        return (cx + distance * math.cos(a), cy + distance * math.sin(a))

    if flat_top:
        slant = radius / math.cos(math.radians(22.5))
        corners, headings = [polar(-22.5, slant), polar(22.5, slant)], [45, 90, 135]
    else:
        corners, headings = [polar(0, radius * math.sqrt(2))], [45, 135]
    path = [polar(-45, radius), *corners, polar(45, radius)]
    arc = _arc(sk, cx, cy, radius, tip_deg + 45, tip_deg + 315)
    lines = [sk.addGeometry(Part.LineSegment(V(*a, 0), V(*b, 0)), False) for a, b in itertools.pairwise(path)]
    sk.addConstraint(
        [
            Sketcher.Constraint('Tangent', arc, 2, lines[0], 1),
            Sketcher.Constraint('Tangent', lines[-1], 2, arc, 1),
            *(Sketcher.Constraint('Coincident', a, 2, b, 1) for a, b in itertools.pairwise(lines)),
            *(Sketcher.Constraint('Angle', line, math.radians(tip_deg + h)) for line, h in zip(lines, headings)),
            Sketcher.Constraint('Radius', arc, radius),
        ]
    )
    if flat_top:
        sk.addConstraint(Sketcher.Constraint('Distance', arc, 3, lines[1], radius))
    _fix_center(sk, arc, center)


def block(sk: Sketch, geometries: Sequence[object]) -> None:
    for geometry in geometries:
        sk.addConstraint(Sketcher.Constraint('Block', sk.addGeometry(geometry, False)))


def horihole(sk: Sketch, center: tuple[float, float], radius: float, layer_height: float, tip_deg: float = 90) -> None:
    """Flat-roof Horiholes 2 with rounded extrusion-edge compensation; aim tip_deg along print up."""
    if not (math.isfinite(radius) and radius > 0 and math.isfinite(layer_height) and layer_height > 0):
        raise ValueError('horihole needs a finite positive radius and layer height')
    if not math.isfinite(tip_deg):
        raise ValueError('horihole tip angle must be finite')
    edge = layer_height / 2
    corrected = radius + edge
    half_roof = corrected * (math.sqrt(2) - 1) - edge
    if half_roof <= 0:
        raise ValueError('horihole radius is too small for the layer height')
    phase = math.radians(tip_deg) - math.pi
    c, s = math.cos(phase), math.sin(phase)
    cx, cy = center

    def point(x: float, y: float) -> Vector:
        return V(cx + x * c - y * s, cy + x * s + y * c, 0)

    angle = math.asin(edge / corrected)
    lower = Part.Circle(point(0, edge), V(0, 0, 1), corrected)
    upper = Part.Circle(point(0, -edge), V(0, 0, 1), corrected)
    roof_lo, roof_hi = point(-corrected, -half_roof), point(-corrected, half_roof)
    tangent = corrected / math.sqrt(2)
    block(
        sk,
        (
            Part.ArcOfCircle(lower, phase - 3 * math.pi / 4, phase - angle),
            Part.ArcOfCircle(upper, phase + angle, phase + 3 * math.pi / 4),
            Part.LineSegment(point(-tangent, tangent - edge), roof_hi),
            Part.LineSegment(roof_hi, roof_lo),
            Part.LineSegment(roof_lo, point(-tangent, -tangent + edge)),
        ),
    )


def polyhole(sk: Sketch, center: tuple[float, float], across_flats: float, sides: int = 7) -> None:
    """An upright hole for a round fastener, sized by the inscribed circle diameter."""
    if not math.isfinite(across_flats) or across_flats <= 0:
        raise ValueError(f'polyhole needs finite across_flats > 0, got {across_flats:g}')
    if sides < 3:
        raise ValueError(f'polyhole needs at least 3 sides, got {sides}')
    x, y = center
    radius = across_flats / (2 * math.cos(math.pi / sides))
    angles = (math.tau * i / sides for i in range(sides))
    polygon(sk, [(x + radius * math.cos(a), y + radius * math.sin(a)) for a in angles])


def polygon(sk: Sketch, points: Sequence[tuple[float, float]]) -> None:
    if len(points) < 3:
        raise ValueError(f'polygon needs at least 3 points, got {len(points)}')
    n = len(points)
    ids = [sk.addGeometry(Part.LineSegment(V(*points[i], 0), V(*points[(i + 1) % n], 0)), False) for i in range(n)]
    constraints = [Sketcher.Constraint('Coincident', ids[i], 2, ids[(i + 1) % n], 1) for i in range(n)]
    for i, (x, y) in enumerate(points):
        constraints += [Sketcher.Constraint('DistanceX', ids[i], 1, x), Sketcher.Constraint('DistanceY', ids[i], 1, y)]
    sk.addConstraint(constraints)


def _arc(sk: Sketch, cx: float, cy: float, radius: float, start_deg: float, end_deg: float) -> int:
    circle_ = Part.Circle(V(cx, cy, 0), V(0, 0, 1), radius)
    return sk.addGeometry(Part.ArcOfCircle(circle_, math.radians(start_deg), math.radians(end_deg)), False)


def _tangent_loop(ids: Sequence[int]) -> list[object]:
    n = len(ids)
    return [Sketcher.Constraint('Tangent', ids[i], 2, ids[(i + 1) % n], 1) for i in range(n)]


def rounded_rect(sk: Sketch, xs: Span, ys: Span, radius: float) -> None:
    width, length = xs.length, ys.length
    if not 0 < 2 * radius < min(width, length):
        raise ValueError(f'rounded_rect radius {radius:g} must be under half the shorter side {min(width, length):g}')
    x, y, x1, y1 = xs.lo, ys.lo, xs.hi, ys.hi

    def line(a: tuple[float, float], b: tuple[float, float]) -> int:
        return sk.addGeometry(Part.LineSegment(V(*a, 0), V(*b, 0)), False)

    bottom = line((x + radius, y), (x1 - radius, y))
    corner_br = _arc(sk, x1 - radius, y + radius, radius, -90, 0)
    right = line((x1, y + radius), (x1, y1 - radius))
    corner_tr = _arc(sk, x1 - radius, y1 - radius, radius, 0, 90)
    top = line((x1 - radius, y1), (x + radius, y1))
    corner_tl = _arc(sk, x + radius, y1 - radius, radius, 90, 180)
    left = line((x, y1 - radius), (x, y + radius))
    corner_bl = _arc(sk, x + radius, y + radius, radius, 180, 270)
    ring = [bottom, corner_br, right, corner_tr, top, corner_tl, left, corner_bl]
    sk.addConstraint(_tangent_loop(ring))
    sk.addConstraint(
        [
            Sketcher.Constraint('Horizontal', bottom),
            Sketcher.Constraint('Horizontal', top),
            Sketcher.Constraint('Vertical', right),
            Sketcher.Constraint('Vertical', left),
            Sketcher.Constraint('Radius', corner_br, radius),
            *(Sketcher.Constraint('Equal', corner_br, c) for c in (corner_tr, corner_tl, corner_bl)),
            Sketcher.Constraint('DistanceX', bottom, 1, x + radius),
            Sketcher.Constraint('DistanceY', bottom, 1, y),
            Sketcher.Constraint('Distance', bottom, width - 2 * radius),
            Sketcher.Constraint('Distance', right, length - 2 * radius),
        ]
    )


def slot(sk: Sketch, xs: Span, y: float, radius: float) -> None:
    if radius <= 0:
        raise ValueError(f'slot needs radius > 0, got {radius:g}')
    x0, x1 = xs.lo, xs.hi
    bottom = sk.addGeometry(Part.LineSegment(V(x0, y - radius, 0), V(x1, y - radius, 0)), False)
    cap_right = _arc(sk, x1, y, radius, -90, 90)
    top = sk.addGeometry(Part.LineSegment(V(x1, y + radius, 0), V(x0, y + radius, 0)), False)
    cap_left = _arc(sk, x0, y, radius, 90, 270)
    sk.addConstraint(_tangent_loop([bottom, cap_right, top, cap_left]))
    sk.addConstraint(
        [
            Sketcher.Constraint('Horizontal', bottom),
            Sketcher.Constraint('Horizontal', top),
            Sketcher.Constraint('Radius', cap_right, radius),
            Sketcher.Constraint('DistanceX', bottom, 1, x0),
            Sketcher.Constraint('DistanceY', bottom, 1, y - radius),
            Sketcher.Constraint('Distance', bottom, x1 - x0),
        ]
    )


def check_constrained(sk: Sketch) -> None:
    if not sk.FullyConstrained:
        raise ValueError(f'{sk.Name}: sketch not fully constrained')


def _done(owner: Body, obj: Obj, previous: DocumentObject | None) -> Obj:
    owner.Document.recompute()
    if previous and previous != obj:
        previous.Visibility = False
    solids = len(obj.Shape.Solids)
    if not obj.Shape.isValid() or solids != 1:
        raise ValueError(f'{obj.Name}: feature must leave one valid solid, found {solids}')
    return obj


def feature(
    owner: Body,
    profile: Sketch,
    kind: Literal['Pad', 'Pocket'],
    name: str,
    length: float,
    reverse: bool = False,
    **props: object,
) -> Feature:
    if length <= 0:
        raise ValueError(f'{name}: {kind} needs length > 0, got {length:g}')
    previous = owner.Tip
    obj = owner.newObject('PartDesign::' + kind, name)
    obj.Profile = profile
    obj.Length = length
    obj.Reversed = reverse
    for key, value in props.items():
        setattr(obj, key, value)
    profile.Visibility = False
    return _done(owner, obj, previous)


def primitive(owner: Body, kind: str, name: str, **props: object) -> Feature:
    previous = owner.Tip
    obj = owner.newObject('PartDesign::' + kind, name)
    for key, value in props.items():
        setattr(obj, key, value)
    return _done(owner, obj, previous)


def dressup(
    owner: Body, kind: Literal['Fillet', 'Chamfer'], name: str, size: float, pick: Callable[[Shape], Sequence[Edge]]
) -> Feature:
    previous = owner.Tip
    shape = previous.Shape
    picked = pick(shape)
    names = ['Edge%d' % (i + 1) for i, e in enumerate(shape.Edges) if any(e.isSame(p) for p in picked)]
    if not names:
        raise ValueError(f'{name}: no edges found')
    obj = owner.newObject('PartDesign::' + kind, name)
    obj.Base = (previous, names)
    setattr(obj, 'Radius' if kind == 'Fillet' else 'Size', size)
    _done(owner, obj, previous)
    if abs(obj.Shape.Volume - shape.Volume) <= 1e-3:
        raise ValueError(f'{name}: changed nothing (volume {shape.Volume:.4g} mm3)')
    return obj
