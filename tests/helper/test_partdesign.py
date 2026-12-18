"""lib/helper/partdesign.py inside FreeCAD. Run by `mise run test-cad`."""

import math
from collections.abc import Callable
from typing import cast

import FreeCAD as App
import Part
from support import raises

from helper import expect
from helper import partdesign as pd
from helper.cad import Body, Document, Sketch, V
from helper.dims import Box3, Span, Vec3

VOL = 1e-3


def in_scratch(work: Callable[[Body], float]) -> float:
    doc = cast(Document, App.newDocument('PartDesignCheck'))
    try:
        return work(pd.body(doc, 'Body', 'Body'))
    finally:
        App.closeDocument(doc.Name)


def pad_volume(draw: Callable[[Sketch], None], height: float = 3.0) -> float:
    def pad(owner: Body) -> float:
        sk = pd.sketch(owner, 'Sk', 0)
        draw(sk)
        owner.Document.recompute()
        pd.check_constrained(sk)
        return pd.feature(owner, sk, 'Pad', 'Pad', height).Shape.Volume

    return in_scratch(pad)


def check_sketches() -> None:
    expected = 3 * (20 * 10 - (4 - math.pi) * 2 * 2)
    assert abs(pad_volume(lambda sk: pd.rounded_rect(sk, Span(0, 20), Span(0, 10), 2)) - expected) < 0.01, (
        'rounded_rect area'
    )
    expected = 3 * (10 * 4 + math.pi * 2 * 2)
    assert abs(pad_volume(lambda sk: pd.slot(sk, Span(0, 10), 0, 2)) - expected) < 0.01, 'slot area'
    triangle = [(0, 0), (10, 0), (0, 6)]
    assert abs(pad_volume(lambda sk: pd.polygon(sk, triangle)) - 3 * 30) < VOL, 'polygon area'
    raises(lambda: pd.rounded_rect(None, Span(0, 4), Span(0, 4), 2), 'under half the shorter side')  # ty: ignore[invalid-argument-type]

    r = 2.0
    pointed = 3 * (3 * math.pi * r**2 / 4 + r**2)
    for center, tip in (((0, 0), 90), ((5, 3), 90), ((5, 3), 0), ((-4, 1), 270)):
        got = pad_volume(lambda sk, c=center, t=tip: pd.teardrop(sk, c, r, t))
        assert abs(got - pointed) < 0.01, f'teardrop at {center}, tip {tip} deg: area, got {got / 3:g}'
    flat = pointed - 3 * (r * (math.sqrt(2) - 1)) ** 2
    got = pad_volume(lambda sk: pd.teardrop(sk, (5, 3), r, 90, flat_top=True))
    assert abs(got - flat) < 0.01, f'flat teardrop area, got {got / 3:g}'


def check_horihole() -> None:
    def pad(owner: Body) -> float:
        sk = pd.sketch(owner, 'Horihole', 0)
        pd.horihole(sk, (5, 3), 2, 0.2, tip_deg=0)
        shape = pd.feature(owner, sk, 'Pad', 'Pad', 3).Shape
        bottom = math.sqrt(2.1**2 - 0.1**2)
        expect.extent('rotated horihole', shape, Box3(Span(5 - bottom, 7.1), Span(1, 5), Span(0, 3)))
        expect.solid('flat roof near the side of the bridge', shape, Vec3(7.08, 3.65, 1))
        expect.void('space beyond the flat roof', shape, Vec3(7.12, 3, 1))
        return shape.Volume

    in_scratch(pad)


def check_polyhole() -> None:
    flats, sides = 3.4, 7
    expected = 3 * sides * (flats / 2) ** 2 * math.tan(math.pi / sides)
    got = pad_volume(lambda sk: pd.polyhole(sk, (0, 0), flats))
    assert abs(got - expected) < VOL, f'polyhole must preserve {flats:g} mm across flats, got volume {got:g}'
    raises(lambda: pad_volume(lambda sk: pd.polyhole(sk, (0, 0), flats, sides=2)), 'at least 3 sides')


def check_block_and_constraints() -> None:
    corners = [(0, 0), (4, 0), (4, 3), (0, 3)]
    square = [Part.LineSegment(V(*corners[i], 0), V(*corners[(i + 1) % 4], 0)) for i in range(4)]
    assert abs(pad_volume(lambda sk: pd.block(sk, square)) - 4 * 3 * 3) < VOL, 'block: fixed square pads'

    def unconstrained_circle(sk: Sketch) -> None:
        sk.addGeometry(Part.Circle(V(0, 0, 0), V(0, 0, 1), 2), False)

    raises(lambda: pad_volume(unconstrained_circle), 'sketch not fully constrained')


def check_primitive() -> None:
    def add_box(owner: Body) -> float:
        return pd.primitive(owner, 'AdditiveBox', 'Box', Length=2, Width=3, Height=4).Shape.Volume

    assert abs(in_scratch(add_box) - 24) < VOL, 'primitive: 2 x 3 x 4 additive box'
