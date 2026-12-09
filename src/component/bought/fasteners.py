"""ISO 4762 socket head cap screws. Source: reference/ISO_4762_Socket_Head_Cap_Screws_ref.txt."""

from dataclasses import dataclass

from helper.dims import Measured, Quantity

# ISO 724: basic minor diameter d1 = d - 1.082532 P.
MINOR_DIAMETER_FACTOR = 1.082532


@dataclass(frozen=True)
class ScrewSpec:
    name: str
    thread_diameter: Quantity
    pitch: Quantity
    head_diameter: Quantity
    head_height: Quantity
    hex_key: Quantity
    socket_depth: Quantity
    head_chamfer: Quantity
    underhead_fillet: Quantity
    clearance_diameter: Quantity

    def __post_init__(self):
        if not 0 < self.socket_depth.value < self.head_height.value:
            raise ValueError(f'{self.name}: socket depth must be under the head height')
        if not self.hex_key.value < self.thread_diameter.value < self.head_diameter.value:
            raise ValueError(f'{self.name}: needs hex key < thread < head diameter')

    @property
    def minor_diameter(self) -> float:
        return self.thread_diameter.value - MINOR_DIAMETER_FACTOR * self.pitch.value

    @property
    def clearance_radius(self) -> float:
        return self.clearance_diameter.value / 2


M3 = ScrewSpec(
    name='M3',
    thread_diameter=Measured(3.0),
    pitch=Measured(0.5),
    head_diameter=Measured(5.5),
    head_height=Measured(3.0),
    hex_key=Measured(2.5),
    socket_depth=Measured(1.3),
    head_chamfer=Measured(0.3),
    underhead_fillet=Measured(0.1),
    clearance_diameter=Measured(3.4),
)
M4 = ScrewSpec(
    name='M4',
    thread_diameter=Measured(4.0),
    pitch=Measured(0.7),
    head_diameter=Measured(7.0),
    head_height=Measured(4.0),
    hex_key=Measured(3.0),
    socket_depth=Measured(2.0),
    head_chamfer=Measured(0.4),
    underhead_fillet=Measured(0.2),
    clearance_diameter=Measured(4.5),
)
