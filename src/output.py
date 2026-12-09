"""Write build outputs: FreeCAD documents and print-oriented, watertight 3MFs.
Outputs are regenerated on every build; each file is written to a temp name first, so a failed build keeps the old one."""

import os
from pathlib import Path
from typing import cast

import FreeCAD as App
import Mesh
import MeshPart

import config as C
from helper import expect
from helper.cad import Document, Shape, TriMesh, vector
from helper.dims import ORIGIN, Box3, PrintRotation
from helper.geom import bbox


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
    size = bbox(printed).size
    if bed is not None:
        room = bed.size
        assert size.x <= room.x and size.y <= room.y and size.z <= room.z, (
            f'{path.name}: {size.x:.1f} x {size.y:.1f} x {size.z:.1f} mm does not fit the {room.x:g} x {room.y:g} x {room.z:g} mm bed'
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.building.3mf')
    # MeshPart preserves shared fillet boundaries; the default exporter can leave cracks there.
    MeshPart.meshFromShape(Shape=printed, LinearDeflection=C.MESH_TOLERANCE.value, Relative=False).write(str(temp))
    expect.watertight(path.name, cast(TriMesh, Mesh.Mesh(str(temp))))
    os.replace(temp, path)
    return bbox(printed)
