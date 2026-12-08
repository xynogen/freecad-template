"""Compose parts into one model, check it, write outputs. Placement comes from Joint pairs, not coordinate maths."""

from pathlib import Path

import FreeCAD as App

import output
from component import PartId
from config import MESH_TOLERANCE  # noqa: F401
from helper import expect
from helper.cad import Shape
from parts.example_plate import ExamplePlate

OUT = Path(__file__).resolve().parents[1] / 'out'


def build(outputs: bool = True) -> dict[str, object]:
    shapes: dict[PartId, Shape] = {ExamplePlate.id: ExamplePlate.shape(None)}
    ExamplePlate.check(shapes[ExamplePlate.id], None)
    expect.disjoint({p.value: s for p, s in shapes.items()})
    if outputs:
        doc = App.newDocument('Assembly')
        for part_id, shape in shapes.items():
            doc.addObject('Part::Feature', part_id.value).Shape = shape
        doc.recompute()
        output.save(doc, OUT / 'cad' / 'assembly.FCStd')
        rot = ExamplePlate.rotation
        output.three_mf(shapes[ExamplePlate.id], OUT / '3mf' / 'example_plate.3mf', rot)
    return {
        'parts': [p.value for p in shapes],
        'mass_g': {ExamplePlate.id.value: round(ExamplePlate.material.mass(shapes[ExamplePlate.id].Volume), 2)},
    }
