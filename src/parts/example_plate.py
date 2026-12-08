"""Reference part: copy this file for each new printed part."""

from dataclasses import dataclass
from typing import ClassVar

import config as C
from component import Part, PartId
from helper import expect
from helper.cad import Shape
from helper.dims import Assumed, Box3, Direction, Material, PrintRotation, Quantity, Rgb, Span, Vec3
from helper.finish import Cut, Feature, finish
from helper.geom import box, hole


@dataclass(frozen=True)
class Plate:
    length: Quantity
    width: Quantity
    thickness: Quantity
    hole_radius: Quantity

    def __post_init__(self):
        if not 0 < self.hole_radius.value * 2 < min(self.width.value, self.thickness.value):
            raise ValueError('hole must stay inside the plate, or it splits the solid')


PLATE = Plate(
    length=Assumed(40.0, 'example size'),
    width=Assumed(20.0, 'example size'),
    thickness=Assumed(4.0, 'example size'),
    hole_radius=Assumed(1.0, 'example size; under half the thickness or the hole splits the solid'),
)

PLATE_REGION = Box3(Span(0, PLATE.length.value), Span(0, PLATE.width.value), Span(0, PLATE.thickness.value))
MIDDLE = Vec3(PLATE.length.value / 2, PLATE.width.value / 2, PLATE.thickness.value / 2)


class ExamplePlate(Part[None]):
    id: ClassVar[PartId] = PartId.EXAMPLE_PLATE
    color: ClassVar[Rgb] = Rgb(0.8, 0.8, 0.8)
    rotation: ClassVar[PrintRotation] = PrintRotation.NONE
    material: ClassVar[Material] = C.PLA

    @staticmethod
    def base() -> Shape:
        return box(PLATE_REGION)

    features: ClassVar[tuple[Feature, ...]] = (
        Cut(
            hole(
                PLATE.hole_radius.value,
                PLATE.length.value,
                Vec3(0, PLATE.width.value / 2, PLATE.thickness.value / 2),
                Direction.X_POS,
            )
        ),
    )

    @staticmethod
    def shape(inp: None) -> Shape:
        return finish(ExamplePlate.base(), ExamplePlate.features)

    @staticmethod
    def check(shape: Shape, inp: None) -> None:
        expect.single_solid('plate', shape)
        expect.extent('plate', shape, PLATE_REGION)
        expect.void('plate hole', shape, MIDDLE)
        expect.solid('plate wall', shape, Vec3(MIDDLE.x, 1, MIDDLE.z))
