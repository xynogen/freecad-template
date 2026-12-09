"""Write build outputs: FreeCAD documents and print-oriented, watertight 3MFs. Colour and grouping live here only.
Outputs are regenerated on every build; each file is written to a temp name first, so a failed build keeps the old one."""

import os
from pathlib import Path
from typing import TYPE_CHECKING, cast

import FreeCAD as App
import Mesh
import MeshPart

import config as C
from helper import expect
from helper.cad import Document, Shape, TriMesh, vector
from helper.dims import ORIGIN, Box3, PrintRotation, Rgb, Transparency
from helper.geom import bbox

if TYPE_CHECKING:
    from component import Placed

ASSEMBLY_DOC = 'Assembly'
BOUGHT_COLOR = Rgb(0.6, 0.6, 0.6)
BOUGHT_TRANSPARENCY = Transparency(50)


def prune(folder: Path, keep: set[str]) -> None:
    """Delete files in `folder` that no current part produces (renamed or removed parts, failed temp files)."""
    for stale in folder.glob('*') if folder.exists() else ():
        if stale.is_file() and stale.name not in keep:
            stale.unlink()


def save(doc: Document, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.building.FCStd')
    doc.saveAs(str(temp))
    os.replace(temp, path)
    doc.FileName = str(path)


def assembly(placed: 'dict[str, tuple[Placed, Shape]]', bought: dict[str, Shape], path: Path) -> Document:
    """One Part::Feature per placed copy, coloured from its part class, plus grey see-through bought parts.
    Replaces an earlier run's document."""
    if ASSEMBLY_DOC in App.listDocuments():
        App.closeDocument(ASSEMBLY_DOC)
    doc = cast(Document, App.newDocument(ASSEMBLY_DOC))
    for name, (p, shape) in placed.items():
        obj = doc.addObject('Part::Feature', name)
        obj.Shape = shape
        if App.GuiUp:
            obj.ViewObject.ShapeColor = p.part.color.as_tuple()
    for label, shape in bought.items():
        obj = doc.addObject('Part::Feature', 'bought')
        obj.Label = label
        obj.Shape = shape
        if App.GuiUp:
            obj.ViewObject.ShapeColor = BOUGHT_COLOR.as_tuple()
            obj.ViewObject.Transparency = BOUGHT_TRANSPARENCY.percent
    doc.recompute()
    save(doc, path)
    return doc


def in_print_orientation(shape: Shape, rotation: PrintRotation) -> Shape:
    """Rotate, then drop onto the bed at the origin. Uses real extents: spline control points can lie below a flat face."""
    printed = shape.copy()
    if rotation is not PrintRotation.NONE:
        printed.rotate(vector(ORIGIN), App.Vector(*rotation.axis), rotation.degrees)
    low = bbox(printed).min
    printed.translate(App.Vector(-low.x, -low.y, -low.z))
    return printed


def three_mf(shape: Shape, path: Path, rotation: PrintRotation = PrintRotation.NONE, bed: Box3 | None = None) -> Box3:
    """Export `shape` in print orientation as a watertight 3MF. Returns its extents; fails if it exceeds `bed`."""
    printed = in_print_orientation(shape, rotation)
    if bed is not None:
        expect.fits_bed(path.name, printed, bed)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.building.3mf')
    # MeshPart preserves shared fillet boundaries; the default exporter can leave cracks there.
    MeshPart.meshFromShape(Shape=printed, LinearDeflection=C.MESH_TOLERANCE.value, Relative=False).write(str(temp))
    expect.watertight(path.name, cast(TriMesh, Mesh.Mesh(str(temp))))
    os.replace(temp, path)
    return bbox(printed)
