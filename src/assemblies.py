"""The assembly: which parts sit where (project-owned). Parts not listed here are still built, checked and exported.
Place the same part twice by giving each copy a distinct label=."""

from component import Placed
from helper.dims import Vec3
from parts.bracket import Bracket

ASSEMBLY: tuple[Placed, ...] = (
    Placed(Bracket, Vec3(0, 0, 0), label='bracket_left'),
    Placed(Bracket, Vec3(0, 30, 0), label='bracket_right'),
)
