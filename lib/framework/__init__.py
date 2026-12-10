"""Part API: a printed part is a class with typed inputs, pure geometry and a pure check; a bought item is a `Bought`.
`Part` is the contract the pipeline and output layer use; subclass `framework.solid.SolidPart` or
`framework.body.BodyPart`, not `Part`. The framework never imports project code from src/."""

import inspect
import typing
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar, Generic, TypeAlias, TypeVar

from helper import pattern
from helper.cad import Document, DocumentObject, Shape
from helper.dims import ORIGIN, Material, PrintRotation, Rgb, Vec3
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

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        if inspect.isabstract(cls):
            return
        # The module file name is the part name: parts/bracket.py -> out/3mf/bracket.3mf.
        cls.name = cls.__module__.rsplit('.', 1)[-1]
        if missing := [attr for attr in REQUIRED if not hasattr(cls, attr)]:
            raise TypeError(f'part {cls.name} ({cls.__qualname__}) must set {", ".join(missing)}')

    @classmethod
    @abstractmethod
    def shape(cls, inp: In) -> Shape:
        """The finished part in its own frame, for checks and print export."""

    @classmethod
    @abstractmethod
    def add_to(cls, doc: Document, name: str, inp: In) -> DocumentObject:
        """Add the part to `doc` as one tree object named `name`, in its own frame. The caller places and colours it."""

    @staticmethod
    @abstractmethod
    def check(shape: Shape, inp: In) -> None: ...

    @staticmethod
    def bought(inp: In) -> 'dict[str, Seated]':
        """Bought items (screws, inserts) seated on this part, in its frame; shown as ghosts in the assembly, never printed."""
        return {}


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
    """A bought item at a point in a part's frame, as `Placed` is a part in the assembly."""

    item: Bought
    at: Vec3 = ORIGIN

    @property
    def shape(self) -> Shape:
        return pattern.at(self.item.shape(), self.at)


def ghosts(seated: Mapping[str, Seated]) -> dict[str, Shape]:
    return {label: s.shape for label, s in seated.items()}


@dataclass(frozen=True)
class Placed(Generic[In]):
    part: type[Part[In]]
    at: Vec3 = ORIGIN
    inp: In | None = None
    # Distinct name when the same part is placed more than once; defaults to the part name.
    label: str = ''

    @property
    def name(self) -> str:
        return self.label or self.part.name


# A part or placement whose input type varies per item. `In` is invariant and Python has no 'some In', so Any is the only
# honest type for a mixed collection; keep it behind these two names.
AnyPart: TypeAlias = Part[Any]
AnyPlaced: TypeAlias = Placed[Any]

__all__ = ['AnyPart', 'AnyPlaced', 'Bought', 'In', 'Part', 'Placed', 'Seated', 'ghosts', 'override']
