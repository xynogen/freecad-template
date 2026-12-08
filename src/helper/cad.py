from collections.abc import Sequence
from typing import Protocol, cast, overload

import FreeCAD as App


class Vector(Protocol):
    x: float
    y: float
    z: float

    @property
    def Length(self) -> float: ...
    def __add__(self, other: 'Vector') -> 'Vector': ...
    def __sub__(self, other: 'Vector') -> 'Vector': ...
    def __mul__(self, factor: float) -> 'Vector': ...
    def __neg__(self) -> 'Vector': ...
    def getAngle(self, other: 'Vector') -> float: ...


class VectorFactory(Protocol):
    def __call__(self, x: float = 0.0, y: float = 0.0, z: float = 0.0) -> Vector: ...


class BoundBox(Protocol):
    XMin: float
    XMax: float
    YMin: float
    YMax: float
    ZMin: float
    ZMax: float
    XLength: float
    YLength: float
    ZLength: float


class Placement(Protocol):
    Base: Vector

    def multVec(self, point: Vector) -> Vector: ...
    def copy(self) -> 'Placement': ...
    def inverse(self) -> 'Placement': ...


class Shape(Protocol):
    Volume: float
    Area: float
    BoundBox: BoundBox
    CenterOfMass: Vector
    Placement: Placement
    Faces: list['Face']
    Edges: list['Edge']
    Solids: list['Shape']

    def common(self, other: 'Shape | Sequence[Shape]') -> 'Shape': ...
    def cut(self, other: 'Shape | Sequence[Shape]') -> 'Shape': ...
    def fuse(self, other: 'Shape | Sequence[Shape]') -> 'Shape': ...
    def distToShape(self, other: 'Shape') -> tuple[float, list[tuple[Vector, Vector]], list[tuple[object, ...]]]: ...
    def isInside(self, point: Vector, tolerance: float, check_face: bool) -> bool: ...
    def isValid(self) -> bool: ...
    def isNull(self) -> bool: ...
    def removeSplitter(self) -> 'Shape': ...
    def makeFillet(self, radius: float, edges: Sequence['Edge']) -> 'Shape': ...
    @overload
    def makeChamfer(self, size: float, edges: Sequence['Edge']) -> 'Shape': ...
    @overload
    def makeChamfer(self, size_1: float, size_2: float, edges: Sequence['Edge']) -> 'Shape': ...
    def copy(self) -> 'Shape': ...
    def mirror(self, base: Vector, normal: Vector) -> 'Shape': ...
    def isSame(self, other: 'Shape') -> bool: ...
    def translate(self, offset: Vector) -> 'Shape': ...
    def translated(self, offset: Vector) -> 'Shape': ...
    def rotate(self, base: Vector, axis: Vector, degrees: float) -> object: ...
    def extrude(self, offset: Vector) -> 'Shape': ...


class Wire(Shape, Protocol): ...


class Surface(Protocol):
    TypeId: str


class Face(Shape, Protocol):
    OuterWire: Wire
    Surface: Surface

    def normalAt(self, u: float, v: float) -> Vector: ...


class Curve(Protocol):
    Center: Vector
    Radius: float


class Edge(Shape, Protocol):
    Curve: Curve


class ViewObject(Protocol):
    ShapeColor: tuple[float, float, float]
    Visibility: bool


class DocumentObject(Protocol):
    Name: str
    Label: str
    TypeId: str
    Visibility: bool
    Document: 'Document'
    ViewObject: ViewObject
    Shape: Shape


class Document(Protocol):
    def addObject(self, type_id: str, name: str) -> DocumentObject: ...
    def recompute(self) -> int: ...


class Sketch(DocumentObject, Protocol):
    Placement: Placement
    FullyConstrained: bool

    def addGeometry(self, geometry: object, construction: bool) -> int: ...
    def addConstraint(self, constraint: object) -> int: ...


class Feature(DocumentObject, Protocol):
    Profile: Sketch
    Length: float
    Reversed: bool
    Base: tuple[DocumentObject, list[str]]
    ReferenceAxis: tuple[Sketch, list[str]]
    Angle: float
    Sections: list[Sketch]
    Ruled: bool


class Body(DocumentObject, Protocol):
    Tip: DocumentObject
    Group: list[DocumentObject]

    def addObject(self, obj: DocumentObject) -> list[DocumentObject]: ...
    def newObject(self, type_id: str, name: str) -> Feature: ...


V = cast(VectorFactory, App.Vector)
