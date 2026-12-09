"""ISO 4762 socket head cap screws (bought, not printed). Sizes and ghost shapes for clearance holes and fit checks.
Source: reference/ISO_4762_Socket_Head_Cap_Screws_ref.txt. Values are standard limits, not measurements, so they are Assumed."""

import math
from dataclasses import dataclass

import Part as FCPart

from helper.cad import Shape, vector
from helper.dims import Assumed, Direction, Quantity, Vec3
from helper.finish import Chamfer, Fillet, finish
from helper.geom import FlatEdges, extrude, hexagon, hole

# ISO 724: basic minor diameter d1 = d - 1.082532 P.
MINOR_DIAMETER_FACTOR = 1.082532
# ISO 4762 drill-point socket bottom.
SOCKET_CONE_DEG = 118.0


def iso(value: float, what: str = 'nominal') -> Assumed:
    return Assumed(value, f'ISO 4762 {what}; see reference/')


@dataclass(frozen=True)
class ScrewSpec:
    name: str
    thread_diameter: Quantity
    pitch: Quantity
    head_diameter: Quantity
    head_height: Quantity
    hex_key: Quantity
    socket_depth: Quantity
    head_chamfer: Quantity
    underhead_fillet: Quantity
    clearance_diameter: Quantity

    def __post_init__(self):
        if not 0 < self.socket_depth.value < self.head_height.value:
            raise ValueError(f'{self.name}: socket depth must be under the head height')
        if not self.hex_key.value < self.thread_diameter.value < self.head_diameter.value:
            raise ValueError(f'{self.name}: needs hex key < thread < head diameter')

    @property
    def minor_diameter(self) -> float:
        return self.thread_diameter.value - MINOR_DIAMETER_FACTOR * self.pitch.value

    @property
    def clearance_radius(self) -> float:
        return self.clearance_diameter.value / 2

    @property
    def head_radius(self) -> float:
        return self.head_diameter.value / 2

    @property
    def socket_corner_radius(self) -> float:
        return self.hex_key.value / math.sqrt(3)

    @property
    def socket_cone_depth(self) -> float:
        return self.socket_corner_radius / math.tan(math.radians(SOCKET_CONE_DEG / 2))

    @property
    def end_chamfer(self) -> float:
        return (self.thread_diameter.value - self.minor_diameter) / 2


M3 = ScrewSpec(
    name='M3',
    thread_diameter=iso(3.0),
    pitch=iso(0.5),
    head_diameter=iso(5.5, 'max'),
    head_height=iso(3.0, 'max'),
    hex_key=iso(2.5),
    socket_depth=iso(1.3, 'min'),
    head_chamfer=iso(0.3, 'max'),
    underhead_fillet=iso(0.1, 'min'),
    clearance_diameter=Assumed(3.4, 'ISO 273 medium clearance; test-fit with a coupon'),
)
M4 = ScrewSpec(
    name='M4',
    thread_diameter=iso(4.0),
    pitch=iso(0.7),
    head_diameter=iso(7.0, 'max'),
    head_height=iso(4.0, 'max'),
    hex_key=iso(3.0),
    socket_depth=iso(2.0, 'min'),
    head_chamfer=iso(0.4, 'max'),
    underhead_fillet=iso(0.2, 'min'),
    clearance_diameter=Assumed(4.5, 'ISO 273 medium clearance; test-fit with a coupon'),
)


def shape(spec: ScrewSpec, length: float) -> Shape:
    """Ghost screw: head on z = 0..k, shank down to z = -length. No thread (ISO 6410 simplified)."""
    if not length > spec.thread_diameter.value:
        raise ValueError(f'{spec.name} screw length {length:g} must exceed its diameter {spec.thread_diameter.value:g}')
    d, k, t = spec.thread_diameter.value, spec.head_height.value, spec.socket_depth.value
    head = hole(spec.head_radius, k, Vec3(0, 0, 0), Direction.Z_POS)
    shank = hole(d / 2, length, Vec3(0, 0, -length), Direction.Z_POS)
    prism = extrude(hexagon(Vec3(0, 0, k - t), spec.hex_key.value), Direction.Z_POS, t + 1)
    cone_at = vector(Vec3(0, 0, k - t))
    tip = FCPart.makeCone(spec.socket_corner_radius, 0, spec.socket_cone_depth, cone_at, vector(Direction.Z_NEG))
    form = head.fuse(shank).cut(prism.fuse(tip)).removeSplitter()
    return finish(
        form,
        (
            Chamfer(FlatEdges('head top rim', 1, k, width=spec.head_diameter.value), spec.head_chamfer.value),
            Chamfer(FlatEdges('shank end', 1, -length), spec.end_chamfer),
            Fillet(FlatEdges('shank-head joint', 1, 0, width=d), spec.underhead_fillet.value),
        ),
    )
