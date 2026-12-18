"""lib/framework pipeline contract inside FreeCAD: discovery, input rules, placements, and every part builds and checks.
Run by `mise run test-cad`."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

import FreeCAD as App
from support import raises

import config as C
import project
from framework import Bought, Placed, Seated, joined, output, override, pipeline
from framework.solid import SolidPart
from helper import expect
from helper.cad import Shape
from helper.dims import NO_TURN, Box3, Direction, Joint, Material, PrintRotation, Rgb, Span, Touch, Turn, Vec3
from helper.geom import bbox, box, outer_edges

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Size:
    side: float


class Sized(SolidPart[Size]):
    color: ClassVar[Rgb] = Rgb(1, 0, 0)
    rotation: ClassVar[PrintRotation] = PrintRotation.NONE
    material: ClassVar[Material] = C.PLA

    @classmethod
    @override
    def shape(cls, inp: Size) -> Shape:
        return box(Box3(Span(0, inp.side), Span(0, inp.side), Span(0, inp.side)))

    @classmethod
    @override
    def check(cls, shape: Shape, inp: Size) -> None:
        assert abs(shape.Volume - inp.side**3) < 1e-6, 'cube volume'


class Pin(Bought):
    @property
    @override
    def name(self) -> str:
        return 'pin'

    @override
    def shape(self) -> Shape:
        return box(Box3(Span(0, 1), Span(0, 1), Span(0, 3)))


def check_contract() -> None:
    up = Seated(Pin(), Vec3(5, 0, 0)).shape
    assert abs(up.BoundBox.XMin - 5) < 1e-6, 'Seated moves the bought item to its point'
    sideways = Seated(Pin(), Vec3(5, 0, 0), facing=Direction.X_POS).shape.BoundBox
    assert abs(sideways.XMax - 8) < 1e-6, f'facing X_POS turns the pin +Z to +X, got XMax {sideways.XMax:g}'
    down = Seated(Pin(), facing=Direction.Z_NEG).shape.BoundBox
    assert abs(down.ZMin + 3) < 1e-6, f'facing Z_NEG flips the pin, got ZMin {down.ZMin:g}'

    def missing_material() -> type:
        class NoMaterial(SolidPart[None]):
            color: ClassVar[Rgb] = Rgb(1, 0, 0)
            rotation: ClassVar[PrintRotation] = PrintRotation.NONE

            @classmethod
            @override
            def check(cls, shape: Shape, inp: None) -> None: ...

        return NoMaterial

    raises(missing_material, 'must set material')

    def zero_mesh() -> type:
        class ZeroMesh(Sized):
            mesh_tolerance: ClassVar[float | None] = 0.0

        return ZeroMesh

    raises(zero_mesh, 'mesh_tolerance must be > 0 mm')
    assert pipeline.needs_input(Sized), 'Part[Size] needs an input'
    raises(lambda: pipeline.input_for(Sized, None, 'here'), 'needs an input here')
    assert pipeline.input_for(Sized, Size(2), 'here') == Size(2), 'an explicit input is used'
    doc = App.newDocument('AddTo')
    try:
        obj = Sized.add_to(doc, 'cube', Size(2))
        assert abs(obj.Shape.Volume - 8) < 1e-6, 'SolidPart.add_to holds the built shape'
    finally:
        App.closeDocument(doc.Name)
    report = pipeline.part_report(Sized, Sized.shape(Size(2)), Size(2), ROOT, None, 0.1, 8.0)
    assert report.overhang_mm2 == 8.0, f'report keeps the overhang area, got {report.overhang_mm2}'
    assert report.mesh_tolerance_mm == 0.1, f'report keeps the mesh tolerance used, got {report.mesh_tolerance_mm}'
    assert report.kind == 'SolidPart', f'report names the part kind, got {report.kind}'
    assert report.size_mm == (2, 2, 2), f'report size comes from the shape, got {report.size_mm}'
    assert report.source == 'tests/framework/test_pipeline.py', f'report names the source file, got {report.source}'

    def overhang(name: str, shape: Shape) -> float:
        mesh = output.three_mf(shape, ROOT / 'out' / 'test-cad' / f'{name}.3mf', 0.05, PrintRotation.NONE, bed)
        return output.overhang_area(mesh, 45)

    bed = project.PROJECT.bed
    stem = box(Box3(Span(0, 2), Span(0, 2), Span(0, 4)))
    tee = stem.fuse(box(Box3(Span(-2, 4), Span(0, 2), Span(4, 5)))).removeSplitter()
    assert abs(overhang('tee', tee) - 8) < 1e-3, 'overhang: the T top underside minus the stem, 6 x 2 - 2 x 2 mm2'
    cube = box(Box3(Span(0, 4), Span(0, 4), Span(0, 4)))
    chamfered = cube.makeChamfer(1, outer_edges(cube, Direction.Z_NEG, 0))
    assert overhang('chamfered', chamfered) == 0, 'overhang: a 45 deg chamfer and the bed face count as none'

    version = project.PROJECT.version
    assert re.fullmatch(r'\d+\.\d+\.\d+', version), f'pyproject.toml version must be MAJOR.MINOR.PATCH, got {version!r}'

    first = project.PROJECT.assembly[0]
    built = pipeline.shapes(project.PROJECT, first.part.name)
    twice = (Placed(first.part, Vec3(0, 0, 0)), Placed(first.part, Vec3(0, 50, 0)))
    raises(lambda: pipeline.placements(twice, built), 'more than once')
    labelled = (Placed(first.part, Vec3(0, 0, 0), label='a'), Placed(first.part, Vec3(0, 0, 0), label='b'))
    placed = pipeline.placements(labelled, built)
    shape = built[first.part.name][1]
    assert placed['a'][1].isPartner(shape), 'a copy with the default input reuses the shape built on its own'
    assert sorted(placed) == ['a', 'b'], 'labelled copies are both placed'
    raises(lambda: expect.disjoint({n: s for n, (_, s) in placed.items()}), 'a overlaps b')


class Cube(Sized):
    default_input: ClassVar[object] = Size(2)


def check_joints_and_fits() -> None:
    east = Joint('east', Vec3(2, 1, 1), Direction.X_POS)
    west = Joint('west', Vec3(0, 1, 1), Direction.X_NEG)
    a = Placed(Cube, label='a')
    b = joined(Cube, west, a, east, label='b')
    assert b.at == Vec3(2, 0, 0) and b.turn == NO_TURN, f'west on east: moved, not turned; got {b}'
    c = joined(Cube, east, a, east, label='c')
    assert c.turn == Turn(Direction.Z_POS, 180), f'east on east: a half turn about Z; got {c.turn}'
    d = joined(Cube, east, c, west, label='d')
    cubes = Box3(Span(0, 2), Span(0, 2), Span(0, 2))
    built: pipeline.Built = {Cube.name: (Cube, Cube.shape(Size(2)))}
    placed = {n: s for n, (_, s) in pipeline.placements((a, c, d), built).items()}
    expect.extent('c', placed['c'], Box3(Span(2, 4), cubes.y, cubes.z))
    expect.extent('d', placed['d'], Box3(Span(4, 6), cubes.y, cubes.z))
    listed = pipeline.check_fits(placed, {('a', 'c'): Touch(), ('d', 'c'): Touch()}, complete=True)
    assert [(f.first, f.second, f.fit, f.gap_mm) for f in listed] == [
        ('a', 'c', 'Touch()', 0),
        ('d', 'c', 'Touch()', 0),
    ], f'check_fits reports each listed pair with its gap, got {listed}'
    raises(lambda: pipeline.check_fits(placed, {('a', 'd'): Touch()}, complete=True), 'a / d: must touch')
    raises(lambda: pipeline.check_fits(placed, {('a', 'typo'): Touch()}, complete=True), "FITS names ['typo']")
    up = Joint('east up', Vec3(2, 1, 1), Direction.X_POS, up=Direction.Y_POS)
    rolled = joined(Cube, Joint('top', Vec3(1, 1, 2), Direction.Z_POS, up=Direction.X_POS), a, up, label='e')
    assert rolled.turn.direction(Direction.Z_POS) is Direction.X_NEG, f'top faces east; got {rolled.turn}'
    assert rolled.turn.direction(Direction.X_POS) is Direction.Y_POS, f'my up turns to their up; got {rolled.turn}'
    raises(lambda: joined(Cube, west, a, up), 'set up on both')


def check_every_part() -> None:
    built = pipeline.shapes(project.PROJECT)
    assert built, 'src/parts/ has at least one part'
    placed = pipeline.placements(project.PROJECT.assembly, built)
    ghosts = pipeline.placed_ghosts(placed)
    pipeline.check_fits(
        {name: shape for name, (_, shape) in placed.items()} | ghosts, project.PROJECT.fits, complete=True
    )
    doc = output.assembly(placed, ghosts, ROOT / 'out' / 'test-cad' / 'assembly.FCStd')
    try:
        for name, (_, shape) in placed.items():
            (obj,) = doc.getObjectsByLabel(name)
            expect.extent(f'{name} in the FCStd', obj.Shape, bbox(shape))
    finally:
        App.closeDocument(doc.Name)
