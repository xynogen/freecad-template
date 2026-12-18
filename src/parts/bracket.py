"""Reference part: printed L bracket fastened with ISO 4762 M4 screws (component/bought/fasteners), modelled as a PartDesign Body.
Base: two counterbored holes, screw heads sit below the top face. Upright: one teardrop clearance hole, so it prints
without support. Copy this file for a new part."""

from dataclasses import dataclass
from typing import ClassVar

import config as C
from component.bought import fasteners
from framework import Seated, override
from framework.body import BodyPart
from helper import expect
from helper import partdesign as pd
from helper.cad import Body, Document, Edge, Shape
from helper.dims import Assumed, Box3, Direction, Joint, Material, PrintRotation, Quantity, Rgb, Span, Vec3
from helper.finish import Chamfer, Feature, Fillet
from helper.geom import TOL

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


@dataclass(frozen=True)
class InsideCorner:
    """The edge where the upright meets the base top face."""

    name: str = 'inside corner'
    count: int = 1

    def matches(self, shape: Shape, edge: Edge, /) -> bool:
        b = edge.BoundBox
        return abs(b.XMin - U) < TOL and b.XLength < TOL and abs(b.ZMin - T) < TOL and b.ZLength < TOL


@dataclass(frozen=True)
class OuterTopEdges:
    """The straight edges along Y on the base's far end and the upright's top: the edges a hand touches."""

    name: str = 'outer top edges'
    count: int = 3

    def matches(self, shape: Shape, edge: Edge, /) -> bool:
        b = edge.BoundBox
        along_y = b.XLength < TOL and b.ZLength < TOL and abs(b.YLength - W) < TOL
        base_end = abs(b.XMin - L) < TOL and abs(b.ZMin - T) < TOL
        upright_top = abs(b.ZMin - (T + H)) < TOL
        return along_y and (base_end or upright_top)


class Bracket(BodyPart[None]):
    color: ClassVar[Rgb] = Rgb(0.2, 0.5, 0.8)
    rotation: ClassVar[PrintRotation] = PrintRotation.NONE
    material: ClassVar[Material] = C.PLA
    back: ClassVar[Joint] = Joint('upright back', Vec3(0, W / 2, T + H / 2), Direction.X_NEG)
    under_hole: ClassVar[Joint] = Joint('under hole 0', HOLES[0], Direction.Z_NEG)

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
        # Sketch +Y is world +Z here: the tip faces the print-up direction that check() asserts.
        pd.teardrop(upright_hole, (UPRIGHT_HOLE.y, UPRIGHT_HOLE.z), SCREW.clearance_radius)
        pd.feature(owner, upright_hole, 'Pocket', 'UprightHole', U, Type='ThroughAll', Refine=True)
        return owner

    features: ClassVar[tuple[Feature, ...]] = (
        Fillet(InsideCorner(), ROUND.inside.value),
        Chamfer(OuterTopEdges(), ROUND.edge_break.value),
    )

    @classmethod
    @override
    def check(cls, shape: Shape, inp: None) -> None:
        expect.single_solid(cls.name, shape)
        expect.extent(cls.name, shape, REGION)
        floor = T - POCKET.depth
        # Probes sit halfway across each wall or opening, so they track the sizes above.
        ledge = (SCREW.clearance_radius + POCKET.radius) / 2
        side_wall = (POCKET.radius + W / 2) / 2
        for i, p in enumerate(HOLES):
            expect.void(f'hole {i} shank', shape, Vec3(p.x, p.y, floor / 2))
            expect.solid(f'hole {i} floor beside shank', shape, Vec3(p.x + ledge, p.y, floor / 2))
            expect.void(f'hole {i} counterbore', shape, Vec3(p.x + ledge, p.y, T - POCKET.depth / 2))
            expect.solid(f'hole {i} wall around counterbore', shape, Vec3(p.x, p.y + side_wall, T - POCKET.depth / 2))
        expect.void('upright hole', shape, UPRIGHT_HOLE + Vec3(U / 2, 0, 0))
        assert cls.rotation.up is Direction.Z_POS, f'{cls.name}: the upright hole teardrop must point print-up'
        tip = SCREW.clearance_radius * 2**0.5
        expect.void('upright hole teardrop', shape, UPRIGHT_HOLE + Vec3(U / 2, 0, 0.9 * tip))
        expect.solid('upright above teardrop tip', shape, UPRIGHT_HOLE + Vec3(U / 2, 0, 1.1 * tip))
        above_hole = (SCREW.clearance_radius + H / 2) / 2
        expect.solid('upright beside hole', shape, UPRIGHT_HOLE + Vec3(U / 2, 0, above_hole))
        # A fillet of radius r fills the corner to r / 5 along the diagonal and leaves r / 2 empty.
        r = ROUND.inside.value
        expect.solid('inside fillet', shape, Vec3(U + r / 5, W / 2, T + r / 5))
        expect.void('past inside fillet', shape, Vec3(U + r / 2, W / 2, T + r / 2))
        expect.clear(cls.name, shape, cls.ghosts(inp), max_overlap_mm3=1e-3)

    @staticmethod
    @override
    def bought(inp: None) -> dict[str, Seated]:
        # Head sits on the counterbore floor, so its top is `recess` below the face.
        screw = fasteners.Screw(SCREW, SCREW_LENGTH)
        return {f'screw {i}': Seated(screw, Vec3(p.x, p.y, T - POCKET.depth)) for i, p in enumerate(HOLES)}
