"""Framework: discover parts, build and check each one, compose the assembly, write outputs. No project edits needed here."""

import importlib
import inspect
import pkgutil
import typing
from pathlib import Path

import assemblies
import config as C
import output
import parts
from component import Part, Placed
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


def needs_input(cls: type[Part]) -> bool:
    """True when the part subclasses Part[In] with an In other than None."""
    for base in getattr(cls, '__orig_bases__', ()):
        if typing.get_origin(base) is Part:
            (arg,) = typing.get_args(base)
            return arg is not None and arg is not type(None)
    return False


def input_for(cls: type[Part], inp: object, where: str) -> object:
    chosen = cls.default_input if inp is None else inp
    if chosen is None and needs_input(cls):
        raise ValueError(f'part {cls.name} needs an input {where}: set {cls.__qualname__}.default_input or pass inp=')
    return chosen


def built(cls: type[Part], inp: object) -> Shape:
    shape = cls.shape(inp)
    cls.check(shape, inp)
    return shape


def shapes(only: str | None = None) -> dict[str, tuple[type[Part], Shape]]:
    """Build and check every discovered part on its own (or just `only`), with its default input."""
    catalogue = discover()
    if only is not None and only not in catalogue:
        raise ValueError(f'unknown part {only!r}; found {sorted(catalogue)}')
    return {
        name: (cls, built(cls, input_for(cls, None, 'to be built on its own')))
        for name, cls in catalogue.items()
        if only in (None, name)
    }


def placements(selected: set[str]) -> dict[str, tuple[Placed, Shape]]:
    """Build each placed copy with its own input, moved to its position, keyed by its unique name."""
    names = [p.name for p in assemblies.ASSEMBLY]
    if duplicates := sorted({n for n in names if names.count(n) > 1}):
        raise ValueError(f'ASSEMBLY places {duplicates} more than once: give each copy a distinct label=')
    cache: dict[tuple[str, object], Shape] = {}
    placed: dict[str, tuple[Placed, Shape]] = {}
    for p in assemblies.ASSEMBLY:
        if p.part.name not in selected:
            continue
        inp = input_for(p.part, p.inp, f'where ASSEMBLY places {p.name}')
        key = (p.part.name, inp)
        if key not in cache:
            cache[key] = built(p.part, inp)
        placed[p.name] = (p, pattern.at(cache[key], p.at))
    return placed


def ghosts(placed: dict[str, tuple[Placed, Shape]]) -> dict[str, Shape]:
    """Each placed copy's bought parts, moved with it, keyed '<copy> <bought part>'."""
    return {
        f'{name} {item}': pattern.at(shape, p.at)
        for name, (p, _) in placed.items()
        for item, shape in p.part.bought(input_for(p.part, p.inp, f'where ASSEMBLY places {name}')).items()
    }


def build(outputs: bool = True, only: str | None = None) -> dict[str, object]:
    parts_built = shapes(only)
    placed = placements(set(parts_built))
    expect.disjoint({name: shape for name, (_, shape) in placed.items()})

    if outputs:
        for name, (cls, shape) in parts_built.items():
            output.three_mf(shape, OUT / '3mf' / f'{name}.3mf', cls.rotation, C.PRINTER.bed)
        document = 'assembly' if only is None else only
        output.assembly(placed, ghosts(placed), OUT / 'cad' / f'{document}.FCStd')
        if only is None:
            output.prune(OUT / '3mf', {f'{name}.3mf' for name in parts_built})
            output.prune(OUT / 'cad', {f'{document}.FCStd'})
    return {
        'parts': sorted(parts_built),
        'assembly': sorted(placed),
        'mass_g': {name: round(cls.material.mass(shape.Volume), 2) for name, (cls, shape) in parts_built.items()},
    }
