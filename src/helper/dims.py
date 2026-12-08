"""Lengths are mm. No FreeCAD import, so these types are tested with plain uv."""

from dataclasses import dataclass
from enum import Enum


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


@dataclass(frozen=True)
class Vec3:
    x: float
    y: float
    z: float

    def __add__(self, other: 'Vec3') -> 'Vec3':
        return Vec3(self.x + other.x, self.y + other.y, self.z + other.z)

    def as_tuple(self) -> tuple[float, float, float]:
        return (self.x, self.y, self.z)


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
