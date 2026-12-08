"""Project-wide constants. Tag every physical input as Measured or Assumed (helper.dims)."""

from helper.dims import Assumed, Material

MESH_TOLERANCE = Assumed(0.05, 'chord tolerance starting point; confirm in the slicer')
PLA = Material('PLA', Assumed(1.24, 'datasheet typical; weigh a printed cube to measure'))
