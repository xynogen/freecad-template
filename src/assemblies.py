"""The assembly: which parts sit where, and how they fit (project-owned). Parts not listed here are still built,
checked and exported. Place a part by pairing its joints with joints of a part already placed."""

from framework import AnyPlaced, Placed, joined
from framework.pipeline import Fits
from helper.dims import Touch
from parts.bracket import Bracket

RIGHT = Placed(Bracket, label='right bracket')
LEFT = joined(Bracket, Bracket.back, RIGHT, Bracket.back, label='left bracket')

ASSEMBLY: tuple[AnyPlaced, ...] = (RIGHT, LEFT)

# Every pair not listed here must be Disjoint: no shared material.
FITS: Fits = {
    ('right bracket', 'left bracket'): Touch(),
}
