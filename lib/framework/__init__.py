"""Part API: a printed part is a class with typed inputs, pure geometry and a pure check; a bought item is a `Bought`.
`Part` is the contract the pipeline and output layer use; subclass `framework.solid.SolidPart` or
`framework.body.BodyPart`, not `Part`. The framework never imports project code from src/."""

import inspect
import typing
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar, Generic, TypeAlias, TypeVar

from helper import pattern
from helper.cad import Document, DocumentObject, Shape
from helper.dims import NO_TURN, ORIGIN, Direction, Joint, Material, PrintRotation, Rgb, Turn, Vec3, align
from helper.finish import Feature

if TYPE_CHECKING:
    from typing_extensions import override
else:
    # typing.override is 3.12+; FreeCAD 1.1 can ship 3.11, where the marker is only for the type checker.
    override = getattr(typing, 'override', lambda method: method)

In = TypeVar('In')

REQUIRED = ('color', 'rotation', 'material')


class Part(ABC, Generic[In]):
    name: ClassVar[str]
    color: ClassVar[Rgb]
    rotation: ClassVar[PrintRotation]
    material: ClassVar[Material]
    # Ordered fillets and chamfers applied to the complete form; see helper/finish.py.
    features: ClassVar[tuple[Feature, ...]] = ()
    # Input used when the part is built on its own (not placed, or BUILD_PART). None means the part needs no input.
    default_input: ClassVar[object] = None
    # 3MF chord tolerance in mm for this part; None uses the project's. Tighten for small radii, loosen for big flat parts.
    mesh_tolerance: ClassVar[float | None] = None

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        if inspect.isabstract(cls):
            return
        # The module file name is the part name: parts/bracket.py -> out/3mf/bracket.3mf.
        cls.name = cls.__module__.rsplit('.', 1)[-1]
        if missing := [attr for attr in REQUIRED if not hasattr(cls, attr)]:
            raise TypeError(f'part {cls.name} ({cls.__qualname__}) must set {", ".join(missing)}')
        if cls.mesh_tolerance is not None and not cls.mesh_tolerance > 0:
            raise ValueError(f'part {cls.name}: mesh_tolerance must be > 0 mm, got {cls.mesh_tolerance:g}')

    @classmethod
    @abstractmethod
    def shape(cls, inp: In) -> Shape:
        """The finished part in its own frame, for checks and print export."""

    @classmethod
    @abstractmethod
    def add_to(cls, doc: Document, name: str, inp: In) -> DocumentObject:
        """Add the part to `doc` as one tree object named `name`, in its own frame. The caller places and colours it."""

    @classmethod
    @abstractmethod
    def check(cls, shape: Shape, inp: In) -> None:
        """Assert the built shape is right. Name messages and ghosts through `cls`, so a copied part checks itself."""

    @staticmethod
    def bought(inp: In) -> 'dict[str, Seated]':
        """Bought items (screws, inserts) seated on this part, in its frame; shown as ghosts in the assembly, never printed."""
        return {}

    @classmethod
    def ghosts(cls, inp: In) -> dict[str, Shape]:
        """The bought items' shapes, seated, keyed like `bought()`: pass them to clearance checks."""
        return {label: s.shape for label, s in cls.bought(inp).items()}


class Bought(ABC):
    """A bought item (screw, insert, bearing): a standard size, never printed, never edited in the GUI."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Catalogue name, for example 'M4x10'."""

    @abstractmethod
    def shape(self) -> Shape:
        """Ghost solid in the item's own frame, for clearance checks and the assembly."""


@dataclass(frozen=True)
class Seated:
    """A bought item at a point in a part's frame, as `Placed` is a part in the assembly.
    `facing` is where the item's own +Z points (a screw's head side)."""

    item: Bought
    at: Vec3 = ORIGIN
    facing: Direction = Direction.Z_POS

    @property
    def shape(self) -> Shape:
        turned = pattern.turned(self.item.shape(), align(Direction.Z_POS, -self.facing))
        return pattern.at(turned, self.at)


@dataclass(frozen=True)
class Placed(Generic[In]):
    """A part in the assembly: turned by `turn` about its own origin, then moved to `at`."""

    part: type[Part[In]]
    at: Vec3 = ORIGIN
    inp: In | None = None
    # Distinct name when the same part is placed more than once; defaults to the part name.
    label: str = ''
    turn: Turn = NO_TURN

    @property
    def name(self) -> str:
        return self.label or self.part.name

    def place(self, shape: Shape) -> Shape:
        """A shape in the part's frame, moved into the assembly."""
        return pattern.at(pattern.turned(shape, self.turn), self.at)


# A part or placement whose input type varies per item. `In` is invariant and Python has no 'some In', so Any is the only
# honest type for a mixed collection; keep it behind these two names.
AnyPart: TypeAlias = Part[Any]
AnyPlaced: TypeAlias = Placed[Any]


def joined(
    part: type[Part[In]], mine: Joint, to: AnyPlaced, theirs: Joint, inp: In | None = None, label: str = ''
) -> Placed[In]:
    """Place `part` so its joint `mine` sits on joint `theirs` of the placed copy `to`, the two axes facing each other.
    When both joints set `up`, the ups point the same way afterwards; when neither does, `align()` picks the roll."""
    my_up, their_up = mine.up, theirs.up
    if (my_up is None) != (their_up is None):
        raise ValueError(f'joints {mine.name!r} and {theirs.name!r}: set up on both to fix the roll, or on neither')
    up = None if my_up is None or their_up is None else (my_up, to.turn.direction(their_up))
    turn = align(mine.axis, to.turn.direction(theirs.axis), up)
    meet = to.at + to.turn.apply(theirs.origin)
    return Placed(part, meet - turn.apply(mine.origin), inp, label, turn)


__all__ = ['AnyPart', 'AnyPlaced', 'Bought', 'In', 'Part', 'Placed', 'Seated', 'joined', 'override']
