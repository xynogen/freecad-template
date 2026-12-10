"""ISO 4762 socket head cap screws (bought, not printed): sizes for holes and a ghost shape for fit checks.
Source: reference/ISO_4762_Socket_Head_Cap_Screws_ref.txt. Standard values, not measurements, so they are Assumed."""

from dataclasses import dataclass

from framework import Bought, override
from helper.cad import Shape
from helper.dims import Assumed, Direction, Quantity, Vec3
from helper.geom import extrude, hexagon, hole


def iso(value: float) -> Assumed:
    return Assumed(value, 'ISO 4762; see reference/')


@dataclass(frozen=True)
class ScrewSpec:
    size: str
    thread_diameter: Quantity
    head_diameter: Quantity
    head_height: Quantity
    hex_key: Quantity
    socket_depth: Quantity
    clearance_diameter: Quantity

    @property
    def head_radius(self) -> float:
        return self.head_diameter.value / 2

    @property
    def clearance_radius(self) -> float:
        return self.clearance_diameter.value / 2


M4 = ScrewSpec(
    size='M4',
    thread_diameter=iso(4.0),
    head_diameter=iso(7.0),
    head_height=iso(4.0),
    hex_key=iso(3.0),
    socket_depth=iso(2.0),
    clearance_diameter=Assumed(4.5, 'ISO 273 medium clearance; test-fit with a coupon'),
)


@dataclass(frozen=True)
class Screw(Bought):
    spec: ScrewSpec
    length: Quantity

    @property
    @override
    def name(self) -> str:
        return f'{self.spec.size}x{self.length.value:g}'

    @override
    def shape(self) -> Shape:
        """Ghost screw: head on z = 0..k, shank down to z = -length, hex socket in the head. No thread."""
        spec, length = self.spec, self.length.value
        k = spec.head_height.value
        head = hole(spec.head_radius, k, Vec3(0, 0, 0), Direction.Z_POS)
        shank = hole(spec.thread_diameter.value / 2, length, Vec3(0, 0, -length), Direction.Z_POS)
        socket = extrude(hexagon(Vec3(0, 0, k - spec.socket_depth.value), spec.hex_key.value), Direction.Z_POS, k)
        return head.fuse(shank).cut(socket).removeSplitter()
