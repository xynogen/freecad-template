"""The assembly: which parts sit where, and how they fit (project-owned). Parts not listed here are still built,
checked and exported. Place a part by pairing its joints with joints of a part already placed."""

from component.bought import fasteners
from framework import AnyPlaced, Placed, joined
from framework.pipeline import Fits
from helper.dims import Assumed, Touch
from parts.bracket import Bracket
from parts.spacer import Spacer, SpacerSize

RIGHT = Placed(Bracket, label='right bracket')
LEFT = joined(Bracket, Bracket.back, RIGHT, Bracket.back, label='left bracket')
# A placed copy with its own input is built and checked with that input, apart from the default one.
SPACER = joined(
    Spacer, Spacer.top, RIGHT, Bracket.under_hole, inp=SpacerSize(fasteners.M4, Assumed(3.0, 'demo: lifts the bracket'))
)

ASSEMBLY: tuple[AnyPlaced, ...] = (RIGHT, LEFT, SPACER)

# Every pair not listed here must be Disjoint: no shared material.
FITS: Fits = {
    ('right bracket', 'left bracket'): Touch(),
    ('spacer', 'right bracket'): Touch(),
}
