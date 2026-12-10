"""Lengths are mm. No FreeCAD import, so these types are tested with plain uv."""

import math
from dataclasses import dataclass, fields
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from _typeshed import DataclassInstance


@dataclass(frozen=True)
class Span:
    lo: float
    hi: float

    def __post_init__(self):
        if not self.lo < self.hi:
            raise ValueError(f'Span needs lo < hi, got {self.lo:g}..{self.hi:g}')

    @property
    def length(self) -> float:
        return self.hi - self.lo


class Direction(Enum):
    X_POS = (1, 0, 0)
    X_NEG = (-1, 0, 0)
    Y_POS = (0, 1, 0)
    Y_NEG = (0, -1, 0)
    Z_POS = (0, 0, 1)
    Z_NEG = (0, 0, -1)

    def __mul__(self, length: float) -> 'Vec3':
        return Vec3(*self.value) * length

    def __neg__(self) -> 'Direction':
        x, y, z = self.value
        return Direction((-x, -y, -z))


@dataclass(frozen=True)
class Vec3:
    x: float
    y: float
    z: float

    def __add__(self, other: 'Vec3') -> 'Vec3':
        return Vec3(self.x + other.x, self.y + other.y, self.z + other.z)

    def __sub__(self, other: 'Vec3') -> 'Vec3':
        return Vec3(self.x - other.x, self.y - other.y, self.z - other.z)

    def __neg__(self) -> 'Vec3':
        return Vec3(-self.x, -self.y, -self.z)

    def __mul__(self, factor: float) -> 'Vec3':
        return Vec3(self.x * factor, self.y * factor, self.z * factor)

    def as_tuple(self) -> tuple[float, float, float]:
        return (self.x, self.y, self.z)


ORIGIN = Vec3(0, 0, 0)


@dataclass(frozen=True)
class Box3:
    x: Span
    y: Span
    z: Span

    @property
    def min(self) -> Vec3:
        return Vec3(self.x.lo, self.y.lo, self.z.lo)

    @property
    def max(self) -> Vec3:
        return Vec3(self.x.hi, self.y.hi, self.z.hi)

    @property
    def size(self) -> Vec3:
        return Vec3(self.x.length, self.y.length, self.z.length)


class PrintRotation(Enum):
    NONE = ((0, 0, 1), 0)
    X_180 = ((1, 0, 0), 180)
    Y_90 = ((0, 1, 0), 90)
    Y_NEG_90 = ((0, 1, 0), -90)

    @property
    def axis(self) -> tuple[int, int, int]:
        return self.value[0]

    @property
    def degrees(self) -> float:
        return self.value[1]


@dataclass(frozen=True)
class Joint:
    name: str
    origin: Vec3
    axis: Direction

    def __post_init__(self):
        if not self.name:
            raise ValueError('Joint needs a non-empty name')


@dataclass(frozen=True)
class Measured:
    value: float
    tol: float = 0.0

    def __post_init__(self):
        if not self.tol >= 0:
            raise ValueError(f'Measured tol must be >= 0, got {self.tol:g}')


@dataclass(frozen=True)
class Assumed:
    value: float
    reason: str

    def __post_init__(self):
        if not self.reason:
            raise ValueError('Assumed needs a non-empty reason')


Quantity = Measured | Assumed


@dataclass(frozen=True)
class Material:
    name: str
    density: Quantity  # g/cm³

    def __post_init__(self):
        if not self.name:
            raise ValueError('Material needs a non-empty name')
        if not self.density.value > 0:
            raise ValueError(f'Material density must be > 0 g/cm³, got {self.density.value:g}')

    def mass(self, volume: float) -> float:
        """Grams from a volume in mm³."""
        return volume / 1000 * self.density.value


@dataclass(frozen=True)
class Rgb:
    r: float
    g: float
    b: float

    def __post_init__(self):
        if not all(0 <= channel <= 1 for channel in (self.r, self.g, self.b)):
            raise ValueError(f'Rgb channels must be 0..1, got {(self.r, self.g, self.b)}')

    def as_tuple(self) -> tuple[float, float, float]:
        return (self.r, self.g, self.b)


@dataclass(frozen=True)
class Transparency:
    percent: int

    def __post_init__(self):
        if not 0 <= self.percent <= 100:
            raise ValueError(f'Transparency must be 0..100, got {self.percent}')


OPAQUE = Transparency(0)


@dataclass(frozen=True)
class Turn:
    """A turn about `axis` through the origin, right-handed."""

    axis: Direction
    degrees: float

    def apply(self, point: Vec3) -> Vec3:
        k = Vec3(*self.axis.value)
        c, s = math.cos(math.radians(self.degrees)), math.sin(math.radians(self.degrees))
        along = k.x * point.x + k.y * point.y + k.z * point.z
        across = Vec3(k.y * point.z - k.z * point.y, k.z * point.x - k.x * point.z, k.x * point.y - k.y * point.x)
        return point * c + across * s + k * (along * (1 - c))

    def direction(self, d: Direction) -> Direction:
        """The turned direction; fails when the turn leaves the X, Y, Z axes (not a multiple of 90 degrees)."""
        turned = self.apply(Vec3(*d.value)).as_tuple()
        snapped = tuple(round(c) for c in turned)
        if any(abs(c - r) > 1e-9 for c, r in zip(turned, snapped, strict=True)):
            raise ValueError(f'{self.degrees:g} degrees about {self.axis.name} takes {d.name} off the axes')
        return Direction(snapped)


NO_TURN = Turn(Direction.Z_POS, 0)


def _dot(a: tuple[int, int, int], b: tuple[int, int, int]) -> int:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: tuple[int, int, int], b: tuple[int, int, int]) -> tuple[int, int, int]:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def align(mine: Direction, target: Direction) -> Turn:
    """Turn that makes joint axis `mine` face `target`: afterwards mine == -target. A zero-degree turn means done.
    A half turn goes about Z when it can, so a part flipped end to end stays upright."""
    have = mine.value
    want = (-target.value[0], -target.value[1], -target.value[2])
    if have == want:
        return NO_TURN
    if _dot(have, want) == -1:
        perpendicular = next(d for d in (Direction.Z_POS, Direction.X_POS, Direction.Y_POS) if _dot(d.value, have) == 0)
        return Turn(perpendicular, 180)
    return Turn(Direction(_cross(have, want)), 90)


@dataclass(frozen=True)
class Disjoint:
    """No shared material; faces may touch. The fit of every pair the fit table does not list."""


@dataclass(frozen=True)
class Touch:
    """Faces meet with no shared material: a part resting on or bolted to another."""


@dataclass(frozen=True)
class Clear:
    """At least `gap` mm of air between the two: moving parts, tool and finger access."""

    gap: float

    def __post_init__(self):
        if not self.gap > 0:
            raise ValueError(f'Clear needs gap > 0 mm, got {self.gap:g}')


@dataclass(frozen=True)
class Inside:
    """The first shape sits within the second's bounding box with no shared material: a board in its housing."""


Fit = Disjoint | Touch | Clear | Inside


def assumptions(spec: 'DataclassInstance') -> tuple[str, ...]:
    """Every field of a spec that is `Assumed`, as 'field: reason', so reports list them from the data."""
    found = ((f.name, getattr(spec, f.name)) for f in fields(spec))
    return tuple(f'{name}: {value.reason}' for name, value in found if isinstance(value, Assumed))
