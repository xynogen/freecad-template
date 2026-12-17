"""Reference SolidPart with an input: a round spacer sized from the screw that passes through it.
Its top face is at z = 0, so the `top` joint does not move when the input changes the height. Copy this file for a
simple part that nobody edits in the GUI."""

from dataclasses import dataclass
from typing import ClassVar

import config as C
from component.bought import fasteners
from framework import override
from framework.solid import SolidPart
from helper import expect
from helper.cad import Shape
from helper.dims import ORIGIN, Assumed, Box3, Direction, Joint, Material, PrintRotation, Quantity, Rgb, Span, Vec3
from helper.finish import finish
from helper.geom import hole

WALL = Assumed(1.6, 'four perimeters of a 0.4 mm nozzle')


@dataclass(frozen=True)
class SpacerSize:
    screw: fasteners.ScrewSpec
    height: Quantity

    def __post_init__(self):
        if not self.height.value > 0:
            raise ValueError(f'spacer height must be > 0 mm, got {self.height.value:g}')

    @property
    def bore(self) -> float:
        return self.screw.clearance_radius

    @property
    def radius(self) -> float:
        return self.bore + WALL.value


class Spacer(SolidPart[SpacerSize]):
    color: ClassVar[Rgb] = Rgb(0.9, 0.6, 0.1)
    rotation: ClassVar[PrintRotation] = PrintRotation.NONE
    material: ClassVar[Material] = C.PLA
    default_input: ClassVar[object] = SpacerSize(fasteners.M4, Assumed(5.0, 'demo size'))
    top: ClassVar[Joint] = Joint('top', ORIGIN, Direction.Z_POS)

    @classmethod
    @override
    def shape(cls, inp: SpacerSize) -> Shape:
        h = inp.height.value
        tube = hole(inp.radius, h, Vec3(0, 0, -h), Direction.Z_POS)
        bore = hole(inp.bore, h + 2, Vec3(0, 0, -h - 1), Direction.Z_POS)
        return finish(tube.cut(bore), cls.features)

    @classmethod
    @override
    def check(cls, shape: Shape, inp: SpacerSize) -> None:
        h, r = inp.height.value, inp.radius
        expect.single_solid(cls.name, shape)
        expect.extent(cls.name, shape, Box3(Span(-r, r), Span(-r, r), Span(-h, 0)))
        expect.void('bore', shape, Vec3(0, 0, -h / 2))
        expect.solid('wall', shape, Vec3((inp.bore + r) / 2, 0, -h / 2))
