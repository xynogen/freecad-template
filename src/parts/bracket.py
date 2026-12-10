"""Reference part: printed L bracket fastened with ISO 4762 M4 screws (component/bought/fasteners), modelled as a PartDesign Body.
Base: two counterbored holes, screw heads sit below the top face. Upright: one clearance hole. Copy this file for a new part."""

from dataclasses import dataclass
from typing import ClassVar

import config as C
from component.bought import fasteners
from framework import override
from framework.body import BodyPart
from helper import expect, pattern
from helper import partdesign as pd
from helper.cad import Body, Document, Edge, Shape
from helper.dims import Assumed, Box3, Material, PrintRotation, Quantity, Rgb, Span, Vec3
from helper.finish import Chamfer, Feature, Fillet

SCREW = fasteners.M4


@dataclass(frozen=True)
class Plate:
    length: Quantity
    width: Quantity
    thickness: Quantity


@dataclass(frozen=True)
class Counterbore:
    """Screw head pocket: head diameter plus clearance, and the head height plus a recess so the head sits below the face."""

    clearance: Quantity
    recess: Quantity

    @property
    def radius(self) -> float:
        return SCREW.head_radius + self.clearance.value / 2

    @property
    def depth(self) -> float:
        return SCREW.head_height.value + self.recess.value


@dataclass(frozen=True)
class Rounding:
    inside: Quantity
    edge_break: Quantity


BASE = Plate(
    length=Assumed(40.0, 'demo size'),
    width=Assumed(20.0, 'demo size'),
    thickness=Assumed(6.0, 'room for the M4 counterbore plus a 1.5 mm floor'),
)
UPRIGHT = Plate(
    length=Assumed(20.0, 'demo size; height above the base'),
    width=BASE.width,
    thickness=Assumed(4.0, 'demo size'),
)
POCKET = Counterbore(
    clearance=Assumed(0.6, 'printed hole shrink allowance; test-fit with a coupon'),
    recess=Assumed(0.5, 'head sits below the face'),
)
ROUND = Rounding(
    inside=Assumed(3.0, 'stiffens the inside corner'),
    edge_break=Assumed(0.8, 'breaks sharp outer edges'),
)
SCREW_LENGTH = Assumed(10.0, 'M4 x 10, through the base into the mating part')

assert POCKET.depth < BASE.thickness.value - 1.0, 'counterbore must leave at least 1 mm of floor under the head'
assert ROUND.inside.value < UPRIGHT.length.value - SCREW.clearance_radius * 2, (
    'inside fillet must clear the upright hole'
)

L, W, T = BASE.length.value, BASE.width.value, BASE.thickness.value
H, U = UPRIGHT.length.value, UPRIGHT.thickness.value
HOLES = (Vec3(L * 0.4, W / 2, 0), Vec3(L * 0.8, W / 2, 0))
UPRIGHT_HOLE = Vec3(0, W / 2, T + H / 2)
REGION = Box3(Span(0, L), Span(0, W), Span(0, T + H))


class InsideCorner:
    """The edge where the upright meets the base top face."""

    name: str = 'inside corner'
    count: int = 1

    @staticmethod
    def matches(shape: Shape, edge: Edge) -> bool:
        b = edge.BoundBox
        return abs(b.XMin - U) < 1e-6 and b.XLength < 1e-6 and abs(b.ZMin - T) < 1e-6 and b.ZLength < 1e-6


class OuterTopEdges:
    """The straight edges along Y on the base's far end and the upright's top: the edges a hand touches."""

    name: str = 'outer top edges'
    count: int = 3

    @staticmethod
    def matches(shape: Shape, edge: Edge) -> bool:
        b = edge.BoundBox
        along_y = b.XLength < 1e-6 and b.ZLength < 1e-6 and abs(b.YLength - W) < 1e-6
        base_end = abs(b.XMin - L) < 1e-6 and abs(b.ZMin - T) < 1e-6
        upright_top = abs(b.ZMin - (T + H)) < 1e-6
        return along_y and (base_end or upright_top)


class Bracket(BodyPart[None]):
    color: ClassVar[Rgb] = Rgb(0.2, 0.5, 0.8)
    rotation: ClassVar[PrintRotation] = PrintRotation.NONE
    material: ClassVar[Material] = C.PLA

    @staticmethod
    @override
    def form(doc: Document, inp: None) -> Body:
        owner = pd.body(doc, 'Body', 'bracket')
        base = pd.sketch(owner, 'BaseSketch', 0)
        pd.rectangle(base, Span(0, L), Span(0, W))
        pd.feature(owner, base, 'Pad', 'Base', T, Refine=True)
        upright = pd.sketch(owner, 'UprightSketch', T)
        pd.rectangle(upright, Span(0, U), Span(0, W))
        pd.feature(owner, upright, 'Pad', 'Upright', H, Refine=True)
        shanks = pd.sketch(owner, 'ShankSketch', T)
        counterbores = pd.sketch(owner, 'CounterboreSketch', T)
        for p in HOLES:
            pd.circle(shanks, (p.x, p.y), SCREW.clearance_radius)
            pd.circle(counterbores, (p.x, p.y), POCKET.radius)
        pd.feature(owner, shanks, 'Pocket', 'Shanks', T, Type='ThroughAll', Refine=True)
        pd.feature(owner, counterbores, 'Pocket', 'Counterbores', POCKET.depth, Refine=True)
        upright_hole = pd.sketch_yz(owner, 'UprightHoleSketch', U)
        pd.circle(upright_hole, (UPRIGHT_HOLE.y, UPRIGHT_HOLE.z), SCREW.clearance_radius)
        pd.feature(owner, upright_hole, 'Pocket', 'UprightHole', U, Type='ThroughAll', Refine=True)
        return owner

    features: ClassVar[tuple[Feature, ...]] = (
        Fillet(InsideCorner(), ROUND.inside.value),
        Chamfer(OuterTopEdges(), ROUND.edge_break.value),
    )

    @staticmethod
    @override
    def check(shape: Shape, inp: None) -> None:
        expect.single_solid('bracket', shape)
        expect.extent('bracket', shape, REGION)
        floor = T - POCKET.depth
        for i, p in enumerate(HOLES):
            expect.void(f'hole {i} shank', shape, Vec3(p.x, p.y, floor / 2))
            expect.solid(
                f'hole {i} floor beside shank', shape, Vec3(p.x + SCREW.clearance_radius + 0.3, p.y, floor / 2)
            )
            expect.void(f'hole {i} counterbore', shape, Vec3(p.x + POCKET.radius - 0.2, p.y, T - POCKET.depth / 2))
            expect.solid(f'hole {i} wall around counterbore', shape, Vec3(p.x + POCKET.radius + 0.3, p.y, T - 0.5))
        expect.void('upright hole', shape, UPRIGHT_HOLE + Vec3(U / 2, 0, 0))
        expect.solid('upright beside hole', shape, UPRIGHT_HOLE + Vec3(U / 2, 0, SCREW.clearance_radius + 0.5))
        expect.solid('inside fillet', shape, Vec3(U + 0.3, W / 2, T + 0.3))
        expect.clear('bracket', shape, Bracket.bought(inp), max_overlap_mm3=1e-3)

    @staticmethod
    @override
    def bought(inp: None) -> dict[str, Shape]:
        return {f'screw {i}': screw_at(p) for i, p in enumerate(HOLES)}


def screw_at(p: Vec3) -> Shape:
    """Bought screw seated in the counterbore: head top at the pocket top minus the recess."""
    return pattern.at(fasteners.shape(SCREW, SCREW_LENGTH.value), Vec3(p.x, p.y, T - POCKET.depth))
