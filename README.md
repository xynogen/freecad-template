# freecad-template

Template for scripted, checkable, 3D-printable FreeCAD projects. Parts are typed Python classes; every part carries its own geometry check; one source builds the CAD document and the print files.

Extracted from a working multi-part project. It builds out of the box with one example part, `socket_screw` (ISO 4762 M4, sized from `reference/`).

## Requirements

| Tool | Use |
|---|---|
| [FreeCAD](https://www.freecad.org/downloads.php) 1.1 or 26.3+ | Runs the build. Bundles Python, OCCT, Qt and numpy; nothing to `pip install`. |
| [mise](https://mise.jdx.dev) | Task runner. |
| [uv](https://docs.astral.sh/uv/) | Runs `ruff` and `ty` with `uvx`. |
| `xvfb` | Headless build (the build needs FreeCAD's GUI module). |

FreeCAD defaults to the Flatpak. Use another install with `FREECAD=/path/to/FreeCAD.AppImage mise run build`.

## Quick start

```sh
mise trust
mise run build      # out/cad/assembly.FCStd and out/3mf/socket_screw.3mf
mise run render     # out/render/{iso,top,front,right}.png
mise run test       # pure-Python tests, no FreeCAD
mise run test-cad   # geometry self-checks inside FreeCAD
mise run lint       # ruff + ty
```

| Task | What it does |
|---|---|
| `build` | Headless build: finds every part, runs its `check()`, writes FCStd and watertight 3MF |
| `gui` | Same build in a FreeCAD window; the assembly stays open |
| `preview` | Model and checks only, no outputs (fast) |
| `render` | Build, then PNG renders of the assembly (iso, top, front, right), coloured from each part class |
| `test` | `tests/helper/test_dims.py` with plain Python |
| `test-cad` | `tests/test_cad.py`: patterns and sketch helpers in FreeCAD |
| `lint` | `ruff check` and `ty check` |

`BUILD_PART=<name> mise run build` builds and checks one part only and writes `out/cad/<name>.FCStd`. An unknown name fails with the list of parts found.

A failed `check()` or test exits non-zero, so the task fails.

## Outputs

Outputs follow the parts in `src/parts/`. Adding, renaming or removing a part needs no script change, and stale files are deleted on the next run.

| Path | From | Content |
|---|---|---|
| `out/3mf/<part>.3mf` | `build` | One per part, in print orientation, watertight-checked |
| `out/cad/assembly.FCStd` | `build` | The parts listed in `ASSEMBLY`, at their positions |
| `out/render/*.png` | `render` | Four views of the assembly, no navigation cube |

Count the triangles in the print files with plain Python:

```sh
python3 scripts/count_obj_triangles.py              # every .3mf and .obj in out/
python3 scripts/count_obj_triangles.py part.3mf     # given files only
```

## Architecture

You write parts and say where they sit. The framework finds the parts, builds and checks each one, and writes the outputs.

```mermaid
flowchart LR
    P["src/parts/*.py"] --> B["pipeline"]
    A["assemblies.py"] --> B
    H["helper/"] --> P
    B --> M["out/3mf"]
    B --> C["out/cad"]
    B --> R["out/render"]
```

- **`src/parts/`** and **`assemblies.py`**: the only files a project edits.
- **`helper/`**: typed shape helpers (`geom`, `pattern`, `finish`, `expect`) over FreeCAD.
- **`pipeline`**: finds every part, runs `shape()` and `check()`, writes the files.

How one part is built:

```mermaid
flowchart LR
    A["base()"] --> B["features"] --> C["finish()"] --> D["check()"] --> E["3MF"]
```

`base()` makes the main solids. `features` lists fillets, chamfers and cuts in order. `check()` must pass before the 3MF is written.

## Layout

```
src/
  config.py          project-wide constants
  assemblies.py      ASSEMBLY: which parts sit where (edit this)
  pipeline.py        discover parts, build, check, write outputs (framework)
  output.py          save FCStd, export watertight 3MF, prune stale files
  component/         Part[In] base class, Placed; bought/ for bought-part references
  parts/             one module per printed part (edit this; start from socket_screw.py)
  helper/
    cad.py           Protocols for the FreeCAD API this project uses
    dims.py          plain value types: Vec3, Box3, Span, Direction, Joint, Measured, Assumed, ...
    geom.py          typed shape helpers: box, hole, hexagon, extrude, revolve, loft, sweep, shell, bbox, ...
    pattern.py       linear, grid, polar, holes_at, mirrored
    partdesign.py    PartDesign and constrained-sketch helpers (rectangle, polygon, rounded_rect, slot)
    finish.py        Fillet, Chamfer, Cut and finish()
    expect.py        named geometry assertions used in check()
reference/           source sheets for bought-part sizes (ISO 4762 screws)
scripts/             build runners and output generation, no geometry
tests/               mirrors src/
build.FCMacro        entry point; reloads modules, then calls pipeline.build()
```

A project edits only `src/parts/` and `src/assemblies.py`. A part's name is its module file name (`parts/socket_screw.py` gives `socket_screw`), so keep one `Part` class per module.

`src/` is flat and imported by absolute name (`from helper.geom import box`).

## Helpers over FreeCAD operations

Each helper takes the project's types (`Box3`, `Vec3`, `Direction`, `Span`) and fails early with a message that names the numbers. The raw FreeCAD call is the right choice only when no helper exists.

| Want | Helper | Wraps | Adds |
|---|---|---|---|
| Box, hole, rounded box, hexagon | `box`, `hole`, `rounded_box`, `hexagon` (`helper/geom.py`) | `makeBox`, `makeCylinder`, `makeFillet`, `makePolygon` | `Box3`/`Direction` inputs; rejects bad radius or size |
| Pad, extrude | `extrude(face, direction, length)` | `face.extrude` | rejects length <= 0 |
| Revolve | `revolve(face, axis, degrees, about)` | `face.revolve` | rejects degrees outside 0..360 |
| Loft | `loft(sections, ruled)` | `Part.makeLoft` | needs two sections |
| Sweep | `sweep(profile, path, frenet)` | `makePipeShell` | typed `Wire` |
| Shell | `shell(solid, wall, open_faces)` | `makeThickness` | rejects a wall that does not fit, with volume |
| Offset, distance | `offset`, `distance` | `makeOffsetShape`, `distToShape` | one number instead of a tuple |
| Real extents | `bbox(shape)` | `optimalBoundingBox` | returns `Box3`; ignores spline control points |
| Shape diagnosis | `diagnose(name, shape)` | `Shape.check(True)` | error names the part |
| Fillet, chamfer, cut | `Fillet`, `Chamfer`, `Cut`, `finish` (`helper/finish.py`) | `makeFillet`, `makeChamfer`, `cut` | ordered `features`; edge count asserted |
| Edge selection | `FlatEdges(name, count, z, width)` (`helper/geom.py`) | `Edge.BoundBox` | ring edges at a height, optionally by diameter |
| Arrays and mirror | `linear`, `grid`, `polar`, `holes_at`, `mirrored` (`helper/pattern.py`) | `translated`, `rotate`, `mirror` | plain shapes to fuse or cut once |
| Sketch profiles | `polygon`, `rounded_rect`, `slot` (`helper/partdesign.py`) | `Sketcher.Constraint` | fully constrained; `check_constrained` names the sketch |
| Checks | `expect.*` (`helper/expect.py`) | `isInside`, `common`, `distToShape`, mesh checks | message names the point, axis or overlap |
| 3MF export | `output.three_mf` | `MeshPart`, `Mesh` | print orientation, bed fit, watertight check |

Before you write a new helper, check what FreeCAD already has (`AGENTS.md`). Add a helper only when it adds a type, a validation or a clearer error.

## Add a part

1. Copy `src/parts/socket_screw.py` to `src/parts/<name>.py`.
2. Describe dimensions in frozen dataclasses; validate in `__post_init__`. Take bought-part sizes from `src/component/bought/`, sourced from `reference/`.
3. Build the solid in `base()`; list fillets, chamfers and cuts in `features`.
4. Verify with `check()`, using `helper/expect.py`. Pair each present feature with an absent-space check.
5. Run `mise run build`: the part is found on its own. Use `BUILD_PART=<name> mise run build` for that part only. Add it to `ASSEMBLY` in `src/assemblies.py` to place it in the assembly.

## Example part

`src/parts/socket_screw.py` is an ISO 4762 M4 socket head cap screw. Its sizes come from `fasteners.M4`, which copies `reference/ISO_4762_Socket_Head_Cap_Screws_ref.txt`. It shows:

- a bought-part spec (`ScrewSpec`) with derived values (`minor_diameter`, `clearance_radius`)
- `base()` plus ordered `features`: head chamfer, end chamfer, underhead fillet, hex socket with a 118° cone floor
- a `check()` that pairs each feature with the space around it (socket empty, wall under it solid)

The thread is not modelled; the shank is drawn at the nominal diameter.

## Conventions

The rules live in [`AGENTS.md`](AGENTS.md) and apply to people and coding agents alike. In short:
- Geometry comes only from saved source files; never patch it through a console.
- Tag every physical input `Measured(value, tol)` or `Assumed(value, reason)`.
- Analytic checks are the gate. Renders are for review only.
- Types over assertions; assertions live in `check()`.

## Not in the template yet

Add these with the first multi-part assembly: the `Fit` table, a `Report` dataclass, joint-based placement, an output layer for colour and visibility, and generic insert and counterbore helpers.

Technical drawing sheets (views, hidden lines, dimensions, title block) are in progress and kept out of the template until they are reliable.

## License

[MIT](LICENSE)
