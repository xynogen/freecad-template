# Changelog

Semantic versioning: while the version is 0.x, a breaking change bumps the minor version. The version lives in
`pyproject.toml`; each release is tagged `v<version>`. A project copied from this template can compare its version with
the template's to see which framework changes it lacks.

## 0.4.2

- Add `partdesign.polyhole()` for upright screw clearance holes sized across the flats.
- Explain when to use polyholes, teardrops, Horiholes, and counterbore bridges in `README.md` and `AGENTS.md`.

## 0.4.1

Added:

- `mise run overhang`: prints each part's overhang area (mm2 past `max_overhang_deg`) from `out/report.json`.

Changed:

- `.gitignore`: the toptal `linux,python` template (without its `lib/` and `parts/` lines) plus `mise.local.toml`.

## 0.4.0

Added:

- `partdesign.horihole`: a flat-roof horizontal hole (Horiholes 2) that compensates for rounded extrusion edges at a
  given layer height.

Changed:

- README: slice with support off to judge bridges; overhang area alone does not decide support.

## 0.3.0

Breaking:

- `Project` needs `max_overhang_deg`; `config.Printer` needs `layer_height` and `max_overhang_deg`.
- `pipeline.part_report()` takes `overhang_mm2`; `output.three_mf()` returns the mesh instead of its triangle count.

Added:

- `PrintRotation.up`: the part direction that points up on the bed.
- `geom.teardrop` and `partdesign.teardrop` (pointed or flat top) for horizontal holes; the bracket's upright hole uses it.
- `geom.counterbore_bridge`: two one-layer steps for a counterbore that opens toward the bed.
- `output.overhang_area`: `Report.max_overhang_deg` and `overhang_mm2` per part; `build.log` warns on overhang.

## 0.2.0

Added:

- `Report.version` and `Project.version`: the `[project] version` from `pyproject.toml`, also printed in `build.log`.

## 0.1.0

First versioned release. Breaking changes since the unversioned `8a7a6c6`:

- `Inside` fit renamed to `InsideBox`; it checks the bounding box only.
- `Report` gains `fits` (each `FITS` pair with its measured gap) and `mesh_tolerance_mm` per part.
- `pipeline.check_fits()` returns the listed pairs as `FitReport`s; `pipeline.part_report()` takes the mesh tolerance.
- `Turn.axis` may be a unit `Vec3` (diagonal turns); `Turn.describe()` names it in the report.

Added:

- `Joint.up`: set on both joints to fix the roll about the joint axis in `joined()`.
- `Part.mesh_tolerance`: per-part 3MF chord tolerance, overriding `MESH_TOLERANCE`.
- `src/parts/spacer.py`: reference `SolidPart` with an input and `default_input`, placed with `inp=`.

Changed:

- `expect.clear()` skips the boolean when bounding boxes are apart, so fit checks scale with the assembly.
- Bracket check probes are derived from the feature sizes; the inside fillet has a matching empty-space check.
