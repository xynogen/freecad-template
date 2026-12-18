"""The project as the framework sees it (project-owned): where parts live, the assembly, printer and mesh limits."""

from pathlib import Path

import assemblies
import config as C
import parts
from framework.pipeline import Project

PROJECT = Project(
    root=Path(__file__).resolve().parents[1],
    parts=parts,
    assembly=assemblies.ASSEMBLY,
    fits=assemblies.FITS,
    bed=C.PRINTER.bed,
    mesh_tolerance=C.MESH_TOLERANCE.value,
    max_overhang_deg=C.PRINTER.max_overhang_deg.value,
)
