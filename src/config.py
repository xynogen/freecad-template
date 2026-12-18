"""Project-wide constants (project-owned: edit for your printer and materials). Tag every physical input as Measured or Assumed."""

from dataclasses import dataclass

from helper.dims import Assumed, Box3, Material, Quantity, Span


@dataclass(frozen=True)
class Printer:
    name: str
    bed_x: Quantity
    bed_y: Quantity
    bed_z: Quantity
    layer_height: Quantity
    # Steepest downward face, from vertical, that prints without support; steeper faces count as overhang.
    max_overhang_deg: Quantity

    def __post_init__(self):
        if not self.layer_height.value > 0:
            raise ValueError(f'layer_height must be > 0 mm, got {self.layer_height.value:g}')
        if not 0 < self.max_overhang_deg.value < 90:
            raise ValueError(f'max_overhang_deg must be between 0 and 90, got {self.max_overhang_deg.value:g}')

    @property
    def bed(self) -> Box3:
        return Box3(Span(0, self.bed_x.value), Span(0, self.bed_y.value), Span(0, self.bed_z.value))


MESH_TOLERANCE = Assumed(0.05, 'chord tolerance starting point; confirm in the slicer')
PLA = Material('PLA', Assumed(1.24, 'datasheet typical; weigh a printed cube to measure'))
PRINTER = Printer(
    name='generic 220 mm',
    bed_x=Assumed(220.0, 'common bed size; set your printer'),
    bed_y=Assumed(220.0, 'common bed size; set your printer'),
    bed_z=Assumed(250.0, 'common build height; set your printer'),
    layer_height=Assumed(0.2, 'common for a 0.4 mm nozzle; match the slicer profile'),
    max_overhang_deg=Assumed(45.0, 'prints on any FDM printer; a tuned PLA printer reaches 50-60'),
)
