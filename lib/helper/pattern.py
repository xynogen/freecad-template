"""Copies of a shape: arrays and rotations. Each returns plain shapes to fuse or cut in one call."""

from collections.abc import Sequence

from helper.cad import Shape, vector
from helper.dims import ORIGIN, Direction, Turn, Vec3
from helper.geom import hole


def at(shape: Shape, offset: Vec3) -> Shape:
    return shape.translated(vector(offset))


def turned(shape: Shape, turn: Turn, about: Vec3 = ORIGIN) -> Shape:
    return shape.rotated(vector(about), vector(turn.axis), turn.degrees)


def linear(shape: Shape, step: Vec3, count: int) -> list[Shape]:
    if count < 1:
        raise ValueError(f'linear needs count >= 1, got {count}')
    return [at(shape, step * i) for i in range(count)]


def grid(shape: Shape, nx: int, ny: int, dx: float, dy: float) -> list[Shape]:
    if nx < 1 or ny < 1:
        raise ValueError(f'grid needs nx, ny >= 1, got {nx}, {ny}')
    return [at(shape, Vec3(dx * i, dy * j, 0)) for j in range(ny) for i in range(nx)]


def polar(shape: Shape, axis: Direction, count: int, center: Vec3 = ORIGIN, degrees: float = 360) -> list[Shape]:
    if count < 1:
        raise ValueError(f'polar needs count >= 1, got {count}')
    step = degrees / count if degrees == 360 else degrees / max(count - 1, 1)
    copies = []
    for i in range(count):
        copy = shape.copy()
        copy.rotate(vector(center), vector(axis), step * i)
        copies.append(copy)
    return copies


def holes_at(points: Sequence[Vec3], radius: float, depth: float, direction: Direction) -> list[Shape]:
    return [hole(radius, depth, p, direction) for p in points]


def mirrored(shape: Shape, origin: Vec3, normal: Direction) -> Shape:
    return shape.mirror(vector(origin), vector(normal))
