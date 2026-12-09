"""Framework: discover parts, build and check each one, compose the assembly, write outputs. No project edits needed here."""

import importlib
import inspect
import pkgutil
from pathlib import Path

import FreeCAD as App

import assemblies
import output
import parts
from component import Part
from helper import expect, pattern
from helper.cad import Shape

OUT = Path(__file__).resolve().parents[1] / 'out'


def discover() -> dict[str, type[Part]]:
    """Every concrete Part subclass defined in a module under src/parts/, keyed by its name."""
    found: dict[str, type[Part]] = {}
    for module_info in pkgutil.iter_modules(parts.__path__):
        module = importlib.import_module(f'parts.{module_info.name}')
        for cls in vars(module).values():
            if (
                inspect.isclass(cls)
                and issubclass(cls, Part)
                and not inspect.isabstract(cls)
                and cls.__module__ == module.__name__
            ):
                if cls.name in found:
                    raise ValueError(f'two parts named {cls.name!r}: one Part class per module')
                found[cls.name] = cls
    return found


def shapes(only: str | None = None) -> dict[str, tuple[type[Part], Shape]]:
    """Build and check every discovered part (or just `only`); inputs come from the assembly."""
    catalogue = discover()
    if only is not None and only not in catalogue:
        raise ValueError(f'unknown part {only!r}; found {sorted(catalogue)}')
    inputs = {placed.part.name: placed.inp for placed in assemblies.ASSEMBLY}
    built: dict[str, tuple[type[Part], Shape]] = {}
    for name, cls in catalogue.items():
        if only in (None, name):
            shape = cls.shape(inputs.get(name))
            cls.check(shape, inputs.get(name))
            built[name] = (cls, shape)
    return built


def build(outputs: bool = True, only: str | None = None) -> dict[str, object]:
    built = shapes(only)
    selected = {name: cls for name, (cls, _) in built.items()}
    shapes_by_name = {name: shape for name, (_, shape) in built.items()}

    placed = {
        p.part.name: pattern.at(shapes_by_name[p.part.name], p.at)
        for p in assemblies.ASSEMBLY
        if p.part.name in shapes_by_name
    }
    expect.disjoint(placed)

    if outputs:
        if only is None:
            output.prune(OUT / '3mf', {f'{name}.3mf' for name in discover()})
        for name, cls in selected.items():
            output.three_mf(shapes_by_name[name], OUT / '3mf' / f'{name}.3mf', cls.rotation)
        doc = App.newDocument('Assembly')
        for name, shape in placed.items():
            doc.addObject('Part::Feature', name).Shape = shape
        doc.recompute()
        output.save(doc, OUT / 'cad' / ('assembly.FCStd' if only is None else f'{only}.FCStd'))
    return {
        'parts': sorted(selected),
        'assembly': sorted(placed),
        'mass_g': {name: round(cls.material.mass(shapes_by_name[name].Volume), 2) for name, cls in selected.items()},
    }
