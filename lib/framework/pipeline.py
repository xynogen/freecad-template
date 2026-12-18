"""Discover parts, build and check each one, compose the assembly, write outputs and the `Report`.
Project-independent: the project hands its parts package, assembly and printer limits in as one `Project`."""

import importlib
import inspect
import pkgutil
import sys
import tomllib
import typing
from collections.abc import Mapping
from dataclasses import dataclass, is_dataclass, replace
from pathlib import Path
from types import ModuleType
from typing import TypeAlias

from framework import AnyPart, AnyPlaced, Part, output
from helper import expect
from helper.cad import Shape
from helper.dims import Assumed, Box3, Disjoint, Fit, Vec3, assumptions
from helper.geom import bbox, distance

Fits: TypeAlias = Mapping[tuple[str, str], Fit]


@dataclass(frozen=True)
class Project:
    root: Path
    parts: ModuleType
    assembly: tuple[AnyPlaced, ...]
    # Fit of each listed pair of placed copies or bought items; every other pair must be Disjoint.
    fits: Fits
    bed: Box3
    mesh_tolerance: float
    max_overhang_deg: float

    @property
    def out(self) -> Path:
        return self.root / 'out'

    @property
    def version(self) -> str:
        """`[project] version` in pyproject.toml: the project runs from source, never installed, so no package metadata."""
        pyproject = self.root / 'pyproject.toml'
        found = tomllib.loads(pyproject.read_text()).get('project', {}).get('version')
        if not isinstance(found, str):
            raise TypeError(f'{pyproject} needs a [project] version string, for example version = "0.1.0"')
        return found


def discover(package: ModuleType) -> dict[str, type[AnyPart]]:
    """Every concrete Part subclass defined in a module of `package`, keyed by its name."""
    found: dict[str, type[AnyPart]] = {}
    for module_info in pkgutil.iter_modules(package.__path__):
        module = importlib.import_module(f'{package.__name__}.{module_info.name}')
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


def needs_input(cls: type[AnyPart]) -> bool:
    """True when the part subclasses Part[In] with an In other than None."""
    for base in getattr(cls, '__orig_bases__', ()):
        if isinstance(origin := typing.get_origin(base), type) and issubclass(origin, Part):
            (arg,) = typing.get_args(base)
            return arg is not None and arg is not type(None)
    return False


def input_for(cls: type[AnyPart], inp: object, where: str) -> object:
    chosen = cls.default_input if inp is None else inp
    if chosen is None and needs_input(cls):
        raise ValueError(f'part {cls.name} needs an input {where}: set {cls.__qualname__}.default_input or pass inp=')
    return chosen


def built_shape(cls: type[AnyPart], inp: object) -> Shape:
    shape = cls.shape(inp)
    cls.check(shape, inp)
    return shape


Built: TypeAlias = dict[str, tuple[type[AnyPart], Shape]]


def shapes(project: Project, only: str | None = None) -> Built:
    """Build and check every discovered part on its own (or just `only`), with its default input."""
    catalogue = discover(project.parts)
    if only is not None and only not in catalogue:
        raise ValueError(f'unknown part {only!r}; found {sorted(catalogue)}')
    return {
        name: (cls, built_shape(cls, input_for(cls, None, 'to be built on its own')))
        for name, cls in catalogue.items()
        if only in (None, name)
    }


def placements(assembly: tuple[AnyPlaced, ...], built: Built) -> dict[str, tuple[AnyPlaced, Shape]]:
    """Each placed copy of a part in `built`, with its own input, moved to its position, keyed by its unique name.
    A copy with the default input reuses the shape already built and checked."""
    names = [p.name for p in assembly]
    if duplicates := sorted({n for n in names if names.count(n) > 1}):
        raise ValueError(f'ASSEMBLY places {duplicates} more than once: give each copy a distinct label=')
    cache = {(name, input_for(cls, None, 'to be built on its own')): shape for name, (cls, shape) in built.items()}
    placed: dict[str, tuple[AnyPlaced, Shape]] = {}
    for p in assembly:
        if p.part.name not in built:
            continue
        inp = input_for(p.part, p.inp, f'where ASSEMBLY places {p.name}')
        key = (p.part.name, inp)
        if key not in cache:
            cache[key] = built_shape(p.part, inp)
        placed[p.name] = (replace(p, inp=inp), p.place(cache[key]))
    return placed


def placed_ghosts(placed: dict[str, tuple[AnyPlaced, Shape]]) -> dict[str, Shape]:
    """Each placed copy's bought items, moved with it, keyed '<copy> <label>'."""
    return {
        f'{name} {label}': p.place(shape)
        for name, (p, _) in placed.items()
        for label, shape in p.part.ghosts(p.inp).items()
    }


@dataclass(frozen=True)
class FitReport:
    first: str
    second: str
    fit: str
    gap_mm: float


def check_fits(shapes: Mapping[str, Shape], fits: Fits, complete: bool) -> tuple[FitReport, ...]:
    """Check every pair against its fit in `fits` (Disjoint when not listed). `complete`: every name in `fits` must exist.
    Returns the listed pairs that were checked, with their measured gap."""
    if complete and (unknown := sorted({n for pair in fits for n in pair} - set(shapes))):
        raise ValueError(f'FITS names {unknown}, which the assembly does not have; it has {sorted(shapes)}')
    names = list(shapes)
    listed: list[FitReport] = []
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            first, second = (b, a) if (b, a) in fits else (a, b)
            wanted = fits.get((first, second), Disjoint())
            expect.fit(first, shapes[first], second, shapes[second], wanted)
            if (first, second) in fits:
                gap = round(distance(shapes[first], shapes[second]), 3)
                listed.append(FitReport(first, second, repr(wanted), gap))
    return tuple(listed)


@dataclass(frozen=True)
class PartReport:
    name: str
    kind: str
    source: str
    material: str
    color: tuple[float, float, float]
    print_rotation: str
    size_mm: tuple[float, float, float]
    print_size_mm: tuple[float, float, float]
    volume_mm3: float
    mass_g: float
    features: tuple[str, ...]
    bought: tuple[str, ...]
    assumed: tuple[str, ...]
    triangles: int | None
    mesh_tolerance_mm: float | None
    # Downward area past the project's max_overhang_deg in print orientation: needs support or a bridge.
    overhang_mm2: float | None


@dataclass(frozen=True)
class PlacedReport:
    name: str
    part: str
    at_mm: tuple[float, float, float]
    turn: str


@dataclass(frozen=True)
class Report:
    version: str
    max_overhang_deg: float
    parts: tuple[PartReport, ...]
    assembly: tuple[PlacedReport, ...]
    fits: tuple[FitReport, ...]


def rounded(v: Vec3) -> tuple[float, float, float]:
    return (round(v.x, 3), round(v.y, 3), round(v.z, 3))


def assumed_in(cls: type[AnyPart]) -> tuple[str, ...]:
    """Every `Assumed` value in the part's module, as 'NAME.field: reason' (or 'NAME: reason' for a loose constant)."""
    found: list[str] = []
    for var, value in vars(sys.modules[cls.__module__]).items():
        if isinstance(value, Assumed):
            found.append(f'{var}: {value.reason}')
        elif is_dataclass(value) and not isinstance(value, type):
            found += [f'{var}.{entry}' for entry in assumptions(value)]
    return tuple(found)


def part_report(
    cls: type[AnyPart],
    shape: Shape,
    inp: object,
    root: Path,
    triangles: int | None,
    mesh_tolerance: float | None,
    overhang_mm2: float | None,
) -> PartReport:
    kind = next(base.__name__ for base in cls.__mro__[1:] if base.__module__.startswith('framework.'))
    return PartReport(
        name=cls.name,
        kind=kind,
        source=str(Path(inspect.getfile(cls)).relative_to(root)),
        material=cls.material.name,
        color=cls.color.as_tuple(),
        print_rotation=cls.rotation.name,
        size_mm=rounded(bbox(shape).size),
        print_size_mm=rounded(bbox(output.in_print_orientation(shape, cls.rotation)).size),
        volume_mm3=round(shape.Volume, 3),
        mass_g=round(cls.material.mass(shape.Volume), 2),
        features=tuple(f'{type(f).__name__} {f.where.name}' for f in cls.features),
        bought=tuple(f'{label}: {s.item.name}' for label, s in cls.bought(inp).items()),
        assumed=assumed_in(cls),
        triangles=triangles,
        mesh_tolerance_mm=mesh_tolerance,
        overhang_mm2=None if overhang_mm2 is None else round(overhang_mm2, 1),
    )


def mesh_tolerance(cls: type[AnyPart], project: Project) -> float:
    return project.mesh_tolerance if cls.mesh_tolerance is None else cls.mesh_tolerance


def build(project: Project, outputs: bool = True, only: str | None = None) -> Report:
    parts_built = shapes(project, only)
    placed = placements(project.assembly, parts_built)
    ghosts = placed_ghosts(placed)
    fits = check_fits(
        {name: shape for name, (_, shape) in placed.items()} | ghosts, project.fits, complete=only is None
    )

    triangles: dict[str, int] = {}
    overhangs: dict[str, float] = {}
    if outputs:
        out = project.out
        for name, (cls, shape) in parts_built.items():
            path = out / '3mf' / f'{name}.3mf'
            mesh = output.three_mf(shape, path, mesh_tolerance(cls, project), cls.rotation, project.bed)
            triangles[name] = mesh.CountFacets
            overhangs[name] = output.overhang_area(mesh, project.max_overhang_deg)
        document = 'assembly' if only is None else only
        output.assembly(placed, ghosts, out / 'cad' / f'{document}.FCStd')
        if only is None:
            output.prune(out / '3mf', {f'{name}.3mf' for name in parts_built})
            output.prune(out / 'cad', {f'{document}.FCStd'})
    return Report(
        version=project.version,
        max_overhang_deg=project.max_overhang_deg,
        parts=tuple(
            part_report(
                cls,
                shape,
                input_for(cls, None, 'to be built on its own'),
                project.root,
                triangles.get(name),
                mesh_tolerance(cls, project) if outputs else None,
                overhangs.get(name),
            )
            for name, (cls, shape) in parts_built.items()
        ),
        assembly=tuple(
            PlacedReport(name, p.part.name, rounded(p.at), p.turn.describe()) for name, (p, _) in placed.items()
        ),
        fits=fits,
    )
