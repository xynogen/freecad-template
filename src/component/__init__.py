"""Part API: a printed part is a class with typed inputs, pure geometry and a pure check."""

from abc import ABC, abstractmethod
from enum import Enum
from typing import ClassVar, Generic, TypeVar

from helper.cad import Shape
from helper.dims import Material, PrintRotation, Rgb

In = TypeVar('In')


class PartId(Enum):
    EXAMPLE_PLATE = 'example_plate'


class Part(ABC, Generic[In]):
    id: ClassVar[PartId]
    color: ClassVar[Rgb]
    rotation: ClassVar[PrintRotation]
    material: ClassVar[Material]

    @staticmethod
    @abstractmethod
    def shape(inp: In) -> Shape: ...

    @staticmethod
    @abstractmethod
    def check(shape: Shape, inp: In) -> None: ...
