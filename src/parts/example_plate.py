"""Reference part: copy this file for each new printed part."""

from dataclasses import dataclass
from typing import ClassVar

from component import Part, PartId
from helper import expect
from helper.cad import Shape
from helper.dims import PrintRotation, Rgb
from helper.finish import Cut, Feature, finish
from helper.geom import box, x_hole


@dataclass(frozen=True)
class Plate:
    length: float = 40.0
    width: float = 20.0
    thickness: float = 4.0
    hole_radius: float = 1.0

    def __post_init__(self):
        if not 0 < self.hole_radius * 2 < min(self.width, self.thickness):
            raise ValueError('hole must stay inside the plate, or it splits the solid')


PLATE = Plate()


class ExamplePlate(Part[None]):
    id: ClassVar[PartId] = PartId.EXAMPLE_PLATE
    color: ClassVar[Rgb] = Rgb(0.8, 0.8, 0.8)
    rotation: ClassVar[PrintRotation] = PrintRotation.NONE

    @staticmethod
    def base() -> Shape:
        return box(0, PLATE.length, 0, PLATE.width, 0, PLATE.thickness)

    features: ClassVar[tuple[Feature, ...]] = ()

    @staticmethod
    def shape(inp: None) -> Shape:
        cut = x_hole(PLATE.hole_radius, 0, PLATE.width / 2, PLATE.thickness / 2, PLATE.length)
        return finish(ExamplePlate.base(), (*ExamplePlate.features, Cut(cut)))

    @staticmethod
    def check(shape: Shape, inp: None) -> None:
        expect.single_solid('plate', shape)
        expect.void('plate hole', shape, PLATE.length / 2, PLATE.width / 2, PLATE.thickness / 2)
        expect.solid('plate wall', shape, PLATE.length / 2, 1, PLATE.thickness / 2)
