"""Reference part: ISO 4762 M4 socket head cap screw, dimensions from reference/ISO_4762_Socket_Head_Cap_Screws_ref.txt.
Thread is not modelled; the shank is drawn at the nominal diameter d, as ISO 6410 simplified representation."""

import math
from dataclasses import dataclass
from typing import ClassVar

import Part as FCPart

import config as C
from component import Part
from component.bought import fasteners
from helper import expect
from helper.cad import Shape, vector
from helper.dims import Assumed, Box3, Direction, Material, PrintRotation, Quantity, Rgb, Span, Vec3
from helper.finish import Chamfer, Cut, Feature, Fillet, finish
from helper.geom import FlatEdges, extrude, hexagon, hole

SPEC = fasteners.M4
# ISO 4762 drill-point socket bottom and ISO 4753 end chamfer, both 118 / 90 degree conventions.
SOCKET_CONE_DEG = 118.0
END_CHAMFER_DEG = 45.0


@dataclass(frozen=True)
class Screw:
    length: Quantity

    def __post_init__(self):
        if not self.length.value > SPEC.thread_diameter.value:
            raise ValueError('screw must be longer than its diameter')


SCREW = Screw(length=Assumed(12.0, 'demo length; ISO 4762 lists 6 to 40 mm for M4'))

D = SPEC.thread_diameter.value
HEAD_R = SPEC.head_diameter.value / 2
K = SPEC.head_height.value
L = SCREW.length.value
S = SPEC.hex_key.value
T = SPEC.socket_depth.value
# Socket corner radius; the cone tip below the socket floor follows the drill angle.
SOCKET_CORNER_R = S / math.sqrt(3)
CONE_DEPTH = SOCKET_CORNER_R / math.tan(math.radians(SOCKET_CONE_DEG / 2))
END_CHAMFER = (D - SPEC.minor_diameter) / 2
REGION = Box3(Span(-HEAD_R, HEAD_R), Span(-HEAD_R, HEAD_R), Span(-L, K))


def socket() -> Shape:
    prism = extrude(hexagon(Vec3(0, 0, K - T), S), Direction.Z_POS, T + 1)
    tip = FCPart.makeCone(SOCKET_CORNER_R, 0, CONE_DEPTH, vector(Vec3(0, 0, K - T)), vector(Direction.Z_NEG))
    return prism.fuse(tip)


class SocketScrew(Part[None]):
    color: ClassVar[Rgb] = Rgb(0.7, 0.7, 0.75)
    rotation: ClassVar[PrintRotation] = PrintRotation.X_180
    material: ClassVar[Material] = C.PLA

    @staticmethod
    def base() -> Shape:
        head = hole(HEAD_R, K, Vec3(0, 0, 0), Direction.Z_POS)
        shank = hole(D / 2, L, Vec3(0, 0, -L), Direction.Z_POS)
        return head.fuse(shank)

    features: ClassVar[tuple[Feature, ...]] = (
        Chamfer(FlatEdges('head top', 1, K), SPEC.head_chamfer.value),
        Chamfer(FlatEdges('shank end', 1, -L), END_CHAMFER),
        Fillet(FlatEdges('shank-head joint', 1, 0, width=D), SPEC.underhead_fillet.value),
        Cut(socket()),
    )

    @staticmethod
    def shape(inp: None) -> Shape:
        return finish(SocketScrew.base(), SocketScrew.features)

    @staticmethod
    def check(shape: Shape, inp: None) -> None:
        expect.single_solid('screw', shape)
        expect.extent('screw', shape, REGION)
        expect.void('socket', shape, Vec3(0, 0, K - T / 2))
        expect.void('socket corner', shape, Vec3(SOCKET_CORNER_R - 0.05, 0, K - T / 2))
        expect.solid('head beside socket corner', shape, Vec3(SOCKET_CORNER_R + 0.1, 0, K - T / 2))
        expect.void('socket cone tip', shape, Vec3(0, 0, K - T - CONE_DEPTH / 2))
        expect.solid('wall under socket', shape, Vec3(0, 0, K - T - CONE_DEPTH - 0.2))
        expect.solid('head wall', shape, Vec3(HEAD_R - 0.5, 0, K / 2))
        expect.solid('shank', shape, Vec3(0, 0, -L / 2))
        expect.void('beside shank', shape, Vec3(D / 2 + 0.1, 0, -L / 2))
        expect.void('end chamfer corner', shape, Vec3(D / 2 - END_CHAMFER / 4, 0, -L + END_CHAMFER / 4))
        expect.solid('underhead fillet', shape, Vec3(D / 2 + 0.03, 0, -0.03))
