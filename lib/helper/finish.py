from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from helper.cad import Edge, Shape
from helper.geom import select


class EdgeSelector(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def count(self) -> int: ...

    def matches(self, shape: Shape, edge: Edge, /) -> bool: ...


@dataclass(frozen=True)
class Fillet:
    where: EdgeSelector
    radius: float


@dataclass(frozen=True)
class Chamfer:
    where: EdgeSelector
    size: float


Feature = Fillet | Chamfer


def edges(shape: Shape, where: EdgeSelector) -> list[Edge]:
    return select((e for e in shape.Edges if where.matches(shape, e)), where.name, where.count)


def finish(shape: Shape, features: Sequence[Feature]) -> Shape:
    """Round and bevel a complete shape. Holes and pockets belong in the shape itself, so edges are selected on the final form."""
    for feature in features:
        match feature:
            case Fillet(where, radius):
                shape = shape.makeFillet(radius, edges(shape, where))
            case Chamfer(where, size):
                shape = shape.makeChamfer(size, edges(shape, where))
    return shape.removeSplitter()
