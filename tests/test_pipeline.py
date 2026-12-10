"""Pipeline contract checks inside FreeCAD: discovery, input rules, duplicate placements, and every part builds and checks.
Run by `mise run test-cad`; writes out/test-cad.log (the GUI binary does not forward stdout)."""

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'lib')]

from collections.abc import Callable

import FreeCAD as App

import config as C
import project
from framework import Bought, Placed, Seated, ghosts, override, pipeline
from framework.solid import SolidPart
from helper import expect
from helper.cad import Shape
from helper.dims import Box3, Material, PrintRotation, Rgb, Span, Vec3
from helper.geom import box


def raises(make: Callable[[], object], fragment: str) -> None:
    try:
        make()
    except (ValueError, TypeError, AssertionError) as error:
        assert fragment in str(error), f'error should mention {fragment!r}, got {error}'
        return
    raise AssertionError(f'expected an error mentioning {fragment!r}')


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

    @staticmethod
    @override
    def check(shape: Shape, inp: Size) -> None:
        assert abs(shape.Volume - inp.side**3) < 1e-6, 'cube volume'


class Pin(Bought):
    @property
    @override
    def name(self) -> str:
        return 'pin'

    @override
    def shape(self) -> Shape:
        return box(Box3(Span(0, 1), Span(0, 1), Span(0, 1)))


def check_contract() -> None:
    seated = ghosts({'pin': Seated(Pin(), Vec3(5, 0, 0))})
    assert abs(seated['pin'].BoundBox.XMin - 5) < 1e-6, 'Seated moves the bought item to its point'

    def missing_material() -> type:
        class NoMaterial(SolidPart[None]):
            color: ClassVar[Rgb] = Rgb(1, 0, 0)
            rotation: ClassVar[PrintRotation] = PrintRotation.NONE

            @staticmethod
            @override
            def check(shape: Shape, inp: None) -> None: ...

        return NoMaterial

    raises(missing_material, 'must set material')
    assert pipeline.needs_input(Sized), 'Part[Size] needs an input'
    raises(lambda: pipeline.input_for(Sized, None, 'here'), 'needs an input here')
    assert pipeline.input_for(Sized, Size(2), 'here') == Size(2), 'an explicit input is used'
    doc = App.newDocument('AddTo')
    try:
        obj = Sized.add_to(doc, 'cube', Size(2))
        assert abs(obj.Shape.Volume - 8) < 1e-6, 'SolidPart.add_to holds the built shape'
    finally:
        App.closeDocument(doc.Name)
    report = pipeline.part_report(Sized, Sized.shape(Size(2)), Size(2), ROOT)
    assert report.kind == 'SolidPart', f'report names the part kind, got {report.kind}'
    assert report.size_mm == (2, 2, 2), f'report size comes from the shape, got {report.size_mm}'
    assert report.source == 'tests/test_pipeline.py', f'report names the source file, got {report.source}'

    first = project.PROJECT.assembly[0]
    twice = (Placed(first.part, Vec3(0, 0, 0)), Placed(first.part, Vec3(0, 50, 0)))
    raises(lambda: pipeline.placements(twice, {first.part.name}), 'more than once')
    labelled = (Placed(first.part, Vec3(0, 0, 0), label='a'), Placed(first.part, Vec3(0, 0, 0), label='b'))
    placed = pipeline.placements(labelled, {first.part.name})
    assert sorted(placed) == ['a', 'b'], 'labelled copies are both placed'
    raises(lambda: expect.disjoint({n: s for n, (_, s) in placed.items()}), 'a overlaps b')


def check_every_part() -> list[str]:
    built = pipeline.shapes(project.PROJECT)
    assert built, 'src/parts/ has at least one part'
    placed = pipeline.placements(project.PROJECT.assembly, set(built))
    expect.disjoint({name: shape for name, (_, shape) in placed.items()})
    return sorted(built)
