"""Project-wide constants. Tag every physical input as Measured or Assumed (helper.dims)."""

from helper.dims import Assumed

MESH_TOLERANCE = Assumed(0.05, 'chord tolerance starting point; confirm in the slicer')
