"""One named helper per geometry requirement; each asserts once and stops at the first failure."""

from collections.abc import Mapping, Sequence

from helper.cad import Shape, V
from helper.geom import TOL


def single_solid(name: str, shape: Shape) -> None:
    assert not shape.isNull() and shape.isValid() and len(shape.Solids) == 1, f'{name}: not one valid solid'


def solid(name: str, shape: Shape, x: float, y: float, z: float) -> None:
    assert shape.isInside(V(x, y, z), TOL, True), f'{name}: expected material at ({x:g}, {y:g}, {z:g})'


def void(name: str, shape: Shape, x: float, y: float, z: float) -> None:
    assert not shape.isInside(V(x, y, z), TOL, True), f'{name}: expected empty space at ({x:g}, {y:g}, {z:g})'


def clear(name: str, a: Shape, others: Sequence[Shape], max_overlap_mm3: float = TOL) -> None:
    for other in others:
        assert a.common(other).Volume < max_overlap_mm3, f'{name}: overlaps another part'


def disjoint(shapes: Mapping[str, Shape], max_overlap_mm3: float = TOL) -> None:
    names = list(shapes)
    for i, a in enumerate(names):
        clear(a, shapes[a], [shapes[b] for b in names[i + 1 :]], max_overlap_mm3)
