"""The assembly: which parts sit where (project-owned). Parts not listed here are still built, checked and exported.
Place the same part twice by giving each copy a distinct label=."""

from framework import AnyPlaced, Placed
from helper.dims import Vec3
from parts.bracket import Bracket

ASSEMBLY: tuple[AnyPlaced, ...] = (Placed(Bracket, Vec3(0, 0, 0)),)
