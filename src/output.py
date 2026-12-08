"""Write build outputs: FreeCAD documents and print-oriented, watertight 3MFs.
Outputs are regenerated on every build; each file is written to a temp name first, so a failed build keeps the old one."""

import os

import FreeCAD as App
import Mesh
import MeshPart

import config as C


def save(doc, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.building.FCStd')
    doc.saveAs(str(temp))
    os.replace(temp, path)
    doc.FileName = str(path)


def three_mf(shape, path, rotation=None):
    """Rotate into print orientation ((axis, degrees) or None), drop onto the bed at the origin, export, verify.
    Returns the size in mm."""
    printed = shape.copy()
    if rotation:
        printed.rotate(App.Vector(), *rotation)
    # B-spline control-point bounds can extend below a flat face; use geometric extrema for bed placement.
    box = printed.optimalBoundingBox(False, False)
    printed.translate(App.Vector(-box.XMin, -box.YMin, -box.ZMin))
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.building.3mf')
    # MeshPart preserves shared fillet boundaries; the default exporter can leave cracks there.
    mesh = MeshPart.meshFromShape(Shape=printed, LinearDeflection=C.MESH_TOLERANCE, Relative=False)
    mesh.write(str(temp))
    mesh = Mesh.Mesh(str(temp))
    assert mesh.isSolid() and not mesh.hasNonManifolds(), path.name + ': 3MF not watertight'
    os.replace(temp, path)
    return [round(v, 1) for v in (mesh.BoundBox.XLength, mesh.BoundBox.YLength, mesh.BoundBox.ZLength)]
