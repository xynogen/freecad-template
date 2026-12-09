"""Part API: a printed part is a class with typed inputs, pure geometry and a pure check."""

import inspect
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar, Generic, TypeVar

from helper.cad import Shape
from helper.dims import ORIGIN, Material, PrintRotation, Rgb, Vec3

In = TypeVar('In')


class Part(ABC, Generic[In]):
    name: ClassVar[str]
    color: ClassVar[Rgb]
    rotation: ClassVar[PrintRotation]
    material: ClassVar[Material]

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        # The module file name is the part name: parts/socket_screw.py -> out/3mf/socket_screw.3mf.
        if not inspect.isabstract(cls):
            cls.name = cls.__module__.rsplit('.', 1)[-1]

    @staticmethod
    @abstractmethod
    def shape(inp: In) -> Shape: ...

    @staticmethod
    @abstractmethod
    def check(shape: Shape, inp: In) -> None: ...


@dataclass(frozen=True)
class Placed(Generic[In]):
    part: type[Part[In]]
    at: Vec3 = ORIGIN
    inp: In | None = None
