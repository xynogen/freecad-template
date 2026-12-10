"""Write build outputs: FreeCAD documents and print-oriented, watertight 3MFs. Colour and grouping live here only.
Outputs are regenerated on every build; each file is written to a temp name first, so a failed build keeps the old one."""

import os
from pathlib import Path
from typing import cast

import FreeCAD as App
import Mesh
import MeshPart

from framework import AnyPlaced
from helper import expect
from helper.cad import Document, Shape, TriMesh, vector
from helper.dims import ORIGIN, Box3, PrintRotation, Rgb, Transparency
from helper.geom import bbox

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


def assembly(placed: dict[str, tuple[AnyPlaced, Shape]], bought: dict[str, Shape], path: Path) -> Document:
    """One tree object per placed copy (the part decides which, via `add_to`), coloured from its part class,
    plus grey see-through bought parts. Replaces an earlier run's document."""
    if ASSEMBLY_DOC in App.listDocuments():
        App.closeDocument(ASSEMBLY_DOC)
    doc = cast(Document, App.newDocument(ASSEMBLY_DOC))
    for name, (p, _) in placed.items():
        obj = p.part.add_to(doc, name, p.inp)
        obj.Label = name
        obj.Placement = App.Placement(vector(p.at), App.Rotation(vector(p.turn.axis), p.turn.degrees))
        if App.GuiUp:
            # A Body shows its Tip; both carry the colour.
            for shown in (obj, getattr(obj, 'Tip', None)):
                if shown is not None:
                    shown.ViewObject.ShapeColor = p.part.color.as_tuple()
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


def three_mf(shape: Shape, path: Path, tolerance: float, rotation: PrintRotation, bed: Box3) -> int:
    """Export `shape` in print orientation as a watertight 3MF meshed to `tolerance` mm; return its triangle count.
    Fails if it exceeds `bed`."""
    printed = in_print_orientation(shape, rotation)
    expect.fits_bed(path.name, printed, bed)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.building.3mf')
    # MeshPart preserves shared fillet boundaries; the default exporter can leave cracks there.
    MeshPart.meshFromShape(Shape=printed, LinearDeflection=tolerance, Relative=False).write(str(temp))
    mesh = cast(TriMesh, Mesh.Mesh(str(temp)))
    expect.watertight(path.name, mesh)
    os.replace(temp, path)
    return mesh.CountFacets
