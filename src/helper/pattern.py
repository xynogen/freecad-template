"""Copies of a shape: arrays, rotations and mirrors. Each returns plain shapes to fuse or cut in one call."""

from collections.abc import Sequence

import Part

from helper.cad import Shape, V
from helper.dims import Direction, Vec3


def at(shape: Shape, offset: Vec3) -> Shape:
    return shape.translated(V(*offset.as_tuple()))


def linear(shape: Shape, step: Vec3, count: int) -> list[Shape]:
    if count < 1:
        raise ValueError(f'linear needs count >= 1, got {count}')
    return [at(shape, Vec3(step.x * i, step.y * i, step.z * i)) for i in range(count)]


def grid(shape: Shape, nx: int, ny: int, dx: float, dy: float) -> list[Shape]:
    if nx < 1 or ny < 1:
        raise ValueError(f'grid needs nx, ny >= 1, got {nx}, {ny}')
    return [at(shape, Vec3(dx * i, dy * j, 0)) for j in range(ny) for i in range(nx)]


ORIGIN = Vec3(0, 0, 0)


def polar(shape: Shape, axis: Direction, count: int, center: Vec3 = ORIGIN, degrees: float = 360) -> list[Shape]:
    if count < 1:
        raise ValueError(f'polar needs count >= 1, got {count}')
    step = degrees / count if degrees == 360 else degrees / max(count - 1, 1)
    copies = []
    for i in range(count):
        copy = shape.copy()
        copy.rotate(V(*center.as_tuple()), V(*axis.value), step * i)
        copies.append(copy)
    return copies


def mirrored(shape: Shape, origin: Vec3, normal: Direction) -> Shape:
    return shape.mirror(V(*origin.as_tuple()), V(*normal.value))


def holes_at(points: Sequence[Vec3], radius: float, depth: float, direction: Direction) -> list[Shape]:
    return [Part.makeCylinder(radius, depth, V(*p.as_tuple()), V(*direction.value)) for p in points]
