"""Pure Python: `uv run --no-project tests/helper/test_dims.py` (`mise run test`); test-cad runs it too."""

import sys
from collections.abc import Callable
from dataclasses import FrozenInstanceError
from pathlib import Path
from typing import assert_never

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'lib'))
from dataclasses import dataclass

from helper.dims import (
    NO_TURN,
    ORIGIN,
    TURNS,
    Assumed,
    Box3,
    Clear,
    Direction,
    Joint,
    Material,
    Measured,
    PrintRotation,
    Quantity,
    Span,
    Turn,
    Vec3,
    align,
    assumptions,
)


def rejects(make: Callable[[], object]) -> bool:
    try:
        make()
    except ValueError:
        return True
    return False


def describe(q: Quantity) -> str:
    match q:
        case Measured():
            return 'measured'
        case Assumed():
            return 'assumed'
        case _:
            assert_never(q)


def check_dims() -> None:
    a, b = Vec3(1, 2, 3), Vec3(10, 20, 30)
    assert a + b == Vec3(11, 22, 33), 'Vec3 addition is per axis'
    assert a.as_tuple() == (1, 2, 3), 'Vec3.as_tuple keeps x, y, z order'
    try:
        a.x = 5  # ty: ignore[invalid-assignment]
        raise AssertionError('Vec3 must be frozen')
    except FrozenInstanceError:
        pass
    assert -Direction.Z_POS is Direction.Z_NEG, 'negating a Direction flips it'

    box = Box3(Span(1, 3), Span(-2, 4), Span(0, 10))
    assert box.min == Vec3(1, -2, 0), 'Box3.min takes each Span.lo'
    assert box.max == Vec3(3, 4, 10), 'Box3.max takes each Span.hi'
    assert box.size == Vec3(2, 6, 10), 'Box3.size takes each Span.length'

    assert {r.name for r in PrintRotation} == {'NONE', 'X_180', 'Y_90', 'Y_NEG_90'}
    assert PrintRotation.X_180.axis == (1, 0, 0), 'X_180 turns about X'
    assert PrintRotation.X_180.degrees == 180, 'X_180 turns half a turn'
    assert PrintRotation.Y_NEG_90.axis == (0, 1, 0), 'Y_NEG_90 turns about Y'
    assert PrintRotation.Y_NEG_90.degrees == -90, 'Y_NEG_90 turns back a quarter turn'
    assert PrintRotation.NONE.degrees == 0, 'NONE does not turn'
    ups = {r.name: r.up for r in PrintRotation}
    assert ups == {
        'NONE': Direction.Z_POS,
        'X_180': Direction.Z_NEG,
        'Y_90': Direction.X_NEG,
        'Y_NEG_90': Direction.X_POS,
    }, f'PrintRotation.up is the part direction that ends up +Z, got {ups}'
    for r in PrintRotation:
        assert Turn(Direction(r.axis), r.degrees).direction(r.up) is Direction.Z_POS, f'{r.name}: up must turn to +Z'

    joint = Joint('shaft', a, Direction.Z_POS)
    assert joint.origin == a, 'Joint keeps its origin'
    assert joint.axis is Direction.Z_POS, 'Joint keeps its axis'
    assert rejects(lambda: Joint('', a, Direction.X_POS)), 'Joint must reject an empty name'

    assert Measured(5.0).tol == 0.0, 'Measured tol defaults to exact'
    assert Measured(5.0, 0.1).tol == 0.1, 'Measured keeps its tol'
    assert rejects(lambda: Measured(5.0, -0.1)), 'Measured must reject negative tol'
    assert Assumed(2.0, 'guess').reason == 'guess'
    assert rejects(lambda: Assumed(2.0, '')), 'Assumed must reject an empty reason'

    quantities: list[Quantity] = [Measured(1.0, 0.05), Assumed(2.0, 'not measured')]
    assert [describe(q) for q in quantities] == ['measured', 'assumed']
    assert a - b == Vec3(-9, -18, -27), 'Vec3 subtraction is per axis'
    assert -a == Vec3(-1, -2, -3), 'Vec3 negation flips every axis'
    assert a * 2 == Vec3(2, 4, 6), 'Vec3 scales by a number'
    assert Direction.X_NEG * 5 == Vec3(-5, 0, 0), 'Direction scales into a Vec3 along its axis'

    assert align(Direction.Z_POS, Direction.Z_NEG).degrees == 0, 'axes already facing each other need no turn'
    assert align(Direction.Z_POS, Direction.Z_POS).degrees == 180, 'parallel axes need a half turn'
    assert align(Direction.Z_POS, Direction.X_POS).degrees == 90, 'perpendicular axes need a quarter turn'

    @dataclass(frozen=True)
    class Spec:
        known: Quantity
        guessed: Quantity

    spec = Spec(Measured(1.0, 0.1), Assumed(2.0, 'not measured'))
    assert assumptions(spec) == ('guessed: not measured',), 'assumptions lists only Assumed fields, with reasons'

    pla = Material('PLA', Assumed(1.24, 'datasheet'))
    assert pla.mass(1000) == 1.24, '1 cm³ of PLA weighs its density in grams'
    assert rejects(lambda: Material('PLA', Assumed(0, 'bad'))), 'Material must reject zero density'
    assert rejects(lambda: Material('', Measured(1.0))), 'Material must reject an empty name'

    quarter = Turn(Direction.Z_POS, 90)
    turned = quarter.apply(Vec3(1, 0, 0))
    assert abs(turned.x) < 1e-9 and abs(turned.y - 1) < 1e-9, 'Turn: +90 about Z takes +X to +Y (right-handed)'
    assert quarter.direction(Direction.X_POS) is Direction.Y_POS, 'Turn.direction snaps to the turned axis'
    assert NO_TURN.apply(a) == a, 'NO_TURN leaves a point in place'
    assert rejects(lambda: Turn(Direction.Z_POS, 45).direction(Direction.X_POS)), 'a 45 degree turn leaves the axes'
    flip = align(Direction.X_NEG, Direction.X_NEG)
    assert flip == Turn(Direction.Z_POS, 180), 'a horizontal half turn goes about Z, so the part stays upright'
    assert flip.direction(Direction.X_NEG) is Direction.X_POS, 'after align the axis faces the target'
    assert rejects(lambda: Clear(0)), 'Clear must reject a zero gap'

    unique = {(t.direction(Direction.X_POS), t.direction(Direction.Y_POS)) for t in TURNS}
    assert len(TURNS) == len(unique) == 24, f'TURNS holds the 24 axis-keeping turns once each, got {len(unique)}'
    assert rejects(lambda: Turn(Vec3(1, 1, 0), 180)), 'a Vec3 turn axis must be unit length'
    assert rejects(lambda: Joint('j', ORIGIN, Direction.Z_POS, up=Direction.Z_NEG)), 'Joint up must be across its axis'
    rolled = align(Direction.X_POS, Direction.Z_POS, up=(Direction.Z_POS, Direction.Y_POS))
    assert rolled.direction(Direction.X_POS) is Direction.Z_NEG, f'{rolled} must make +X face a +Z target'
    assert rolled.direction(Direction.Z_POS) is Direction.Y_POS, f'{rolled} must turn my up +Z to the wanted +Y'
    diagonal = align(Direction.X_POS, Direction.Z_NEG, up=(Direction.Y_POS, Direction.X_POS))
    assert isinstance(diagonal.axis, Vec3), f'+X to +Z with +Y to +X needs a diagonal turn, got {diagonal}'
    assert diagonal.describe() == '240 deg about (0.577, 0.577, 0.577)', f'Turn names its axis, got {diagonal}'


if __name__ == '__main__':
    check_dims()
    print('PASS: dims value types (Vec3, Box3, PrintRotation, Joint, Measured, Assumed, Material, align, assumptions)')
