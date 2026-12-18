# freecad-template

Template for scripted, checkable, 3D-printable FreeCAD projects. Parts are typed Python classes; every part carries its own geometry check; one source builds the CAD document and the print files.

Extracted from a working multi-part project. It builds out of the box with one example part, `bracket`: a printed L bracket fastened with ISO 4762 M4 screws (sized from `reference/`), placed twice in the assembly.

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
mise run build      # out/cad/assembly.FCStd and out/3mf/bracket.3mf
mise run render     # out/render/{iso,top,front,right}.png
mise run test       # pure-Python tests, no FreeCAD
mise run test-cad   # inside FreeCAD: helpers, pipeline contract, every part
mise run lint       # ruff check + format check + ty
mise run triangles  # triangle count per 3MF in out/
```

| Task | What it does |
|---|---|
| `build` | Headless build: finds every part, runs its `check()`, checks the bed size, writes FCStd and watertight 3MF |
| `gui` | Same build in a FreeCAD window; the assembly stays open |
| `preview` | Model and checks only, no outputs (fast) |
| `render` | Build, then PNG renders of the assembly (iso, top, front, right) |
| `test` | `tests/helper/test_dims.py` with plain Python |
| `test-cad` | Every `check_*` function in every `tests/**/test_*.py`, inside FreeCAD: helpers, pipeline contract, joints and fits, every part builds and checks |
| `lint` | `ruff check`, `ruff format --check` and `ty check` (the same as CI) |
| `triangles` | Triangle count per 3MF/OBJ in `out/`, plain Python |

`BUILD_PART=<name> mise run build` builds and checks one part only and writes `out/cad/<name>.FCStd`. An unknown name fails with the list of parts found.

A failed `check()`, fit or test exits non-zero, so the task fails. The FreeCAD GUI binary does not print to the terminal, so `scripts/headless.sh` runs it under xvfb and prints the log it writes (`out/build.log`, `out/test-cad.log`). It stops FreeCAD after `FREECAD_TIMEOUT` seconds (default 600) and says so when FreeCAD dies without a log.

## Outputs

Outputs follow the parts in `src/parts/`. Adding, renaming or removing a part needs no script change: `build` deletes stale files in `out/3mf/` and `out/cad/`.

| Path | From | Content |
|---|---|---|
| `out/3mf/<part>.3mf` | `build` | One per part, on its own, in print orientation, bed-checked and watertight-checked |
| `out/cad/assembly.FCStd` | `build` | Every copy listed in `ASSEMBLY`, at its position, coloured from its part class |
| `out/render/*.png` | `render` | Four views of the assembly, no navigation cube |
| `out/report.json` | `build`, `render` | The `Report`: the project version and overhang limit; per part size, volume, mass, bought items, `Assumed` values, triangle count, mesh tolerance and overhang area; per placed copy its position and turn; per `FITS` pair its fit and measured gap |
| `out/build.log` | `build`, `render` | One line per part, warnings (such as overhang that needs support), or the traceback |

Pass files to count other meshes: `python3 scripts/count_triangles.py part.3mf`.

## Architecture

You write parts and say where they sit. The framework finds the parts, builds and checks each one, and writes the outputs.

```mermaid
flowchart LR
    P["src/parts/*.py"] --> B["pipeline"]
    A["assemblies.py"] --> B
    H["lib/helper/"] --> P
    B --> M["out/3mf"]
    B --> C["out/cad"]
    B --> R["out/render"]
```

- **`src/parts/`** and **`assemblies.py`**: what a project edits, together with `config.py`, `component/bought/` and `reference/`.
- **`lib/helper/`**: the helper library, separate from the project code: typed shape helpers (`geom`, `pattern`, `finish`, `expect`) over FreeCAD. It never imports from `src/`.
- **`pipeline`**: finds every part, runs `shape()` and `check()`, writes the files.

How one part is built:

```mermaid
flowchart LR
    A["base() or form()<br/>complete form"] --> B["features<br/>fillets, chamfers"] --> C["check()"] --> D["3MF"]
```

The complete form comes first: every solid, hole and pocket. A `SolidPart` builds it in `base()` from shape operations; a `BodyPart` builds it in `form()` as a PartDesign Body, which the FCStd keeps as an editable tree. `features` lists the fillets and chamfers applied to that form, so edge selectors see the final edges. `check()` must pass before the 3MF is written.

## Layout

```
src/                 project code (edit this)
  config.py          printer bed, layer height, overhang limit, materials, mesh tolerance
  assemblies.py      ASSEMBLY: which parts sit where (by joints); FITS: how they fit
  project.py         hands parts, assembly and printer limits to the framework as one Project
  component/bought/  bought items: spec dataclasses (fasteners.M4) and Bought classes (fasteners.Screw)
  parts/             one module per printed part (start from bracket.py or spacer.py)
lib/                 framework and helpers; never import from src/
  framework/         Part, Placed, Bought, Seated; solid.py (SolidPart), body.py (BodyPart),
                     pipeline.py (discover, build, check, Report), output.py (FCStd, 3MF)
  helper/            the helper library
    cad.py           Protocols for the FreeCAD API this project uses
    dims.py          plain value types: Vec3, Box3, Span, Direction, Joint, Measured, Assumed, ...
    geom.py          typed shape helpers: box, hole, teardrop, counterbore_bridge, extrude, revolve, loft, shell, ...
    pattern.py       linear, grid, polar, holes_at, mirrored
    partdesign.py    PartDesign and constrained-sketch helpers (rectangle, polygon, rounded_rect, slot, teardrop)
    finish.py        Fillet, Chamfer and finish()
    expect.py        named geometry assertions used in check()
reference/           source sheets for bought-part sizes (ISO 4762 screws)
scripts/             build runners and output generation, no geometry
tests/               mirrors src/ and lib/; test_cad.py runs every check_* in tests/**/test_*.py
build.FCMacro        entry point; reloads modules, then calls framework.pipeline.build(project.PROJECT)
```

A part's name is its module file name (`parts/bracket.py` gives `bracket`), so keep one `Part` class per module. To place a part twice, give each `Placed` a distinct `label=`.

`src/` and `lib/` are flat and imported by absolute name (`from helper.geom import box`, `from framework.body import BodyPart`).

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
| Offset, distance | `offset`, `distance` | `makeOffsetShape`, `distToShape` | `offset` rejects zero and a shrink that collapses the solid (which hangs FreeCAD); `distance` returns one number, not a tuple |
| Real extents | `bbox(shape)` | `optimalBoundingBox` | returns `Box3`; ignores spline control points |
| Shape diagnosis | `diagnose(name, shape)` | `Shape.check(True)` | error names the part |
| Fillet, chamfer | `Fillet`, `Chamfer`, `finish` (`helper/finish.py`) | `makeFillet`, `makeChamfer` | applied to the complete form; edge count asserted |
| Edge selection | `FlatEdges(name, count, z, width)` (`helper/geom.py`) | `Edge.BoundBox` | edges at a height, optionally one outline picked by its X width |
| Arrays and mirror | `linear`, `grid`, `polar`, `holes_at`, `mirrored` (`helper/pattern.py`) | `translated`, `rotate`, `mirror` | plain shapes to fuse or cut once |
| Sketch profiles | `polygon`, `rounded_rect`, `slot`, `teardrop`, `block` (`helper/partdesign.py`) | `Sketcher.Constraint` | fully constrained; `check_constrained` names the sketch |
| Horizontal hole without support | `teardrop(radius, depth, at, direction, up, flat_top)` (`helper/geom.py`) | `Part.Arc`, `Face.extrude` | two 45 deg tangents to a tip at `up` (pass `cls.rotation.up`); `flat_top` keeps the true hole height |
| Counterbore facing the bed | `counterbore_bridge(hole_radius, bore_radius, at, direction, layer)` | `makeBox`, `makeCylinder` | two one-layer steps (slot, then square) so the hole starts on bridges, not in mid-air |
| Fits | `expect.fit(a, shape_a, b, shape_b, fit)` | `common` (skipped when bounding boxes are apart), `distToShape` | one `Fit` (`Disjoint`, `Touch`, `Clear(gap)`, `InsideBox`) per pair |
| Checks | `expect.*` (`helper/expect.py`) | `isInside`, `common`, `distToShape`, mesh checks | message names the point, axis or overlap |
| 3MF export | `output.three_mf` | `MeshPart`, `Mesh` | print orientation, bed fit (`config.PRINTER`), watertight check |
| Overhang check | `output.overhang_area(mesh, max_overhang_deg)` | `Mesh.Facets` | downward area past the limit, off the bed; `build` reports it and warns |

### Print without support

`build` meshes each part in print orientation and adds up the downward faces steeper than `PRINTER.max_overhang_deg` (45 deg from vertical by default). The area is `overhang_mm2` in `out/report.json`, and `out/build.log` warns when it is not zero. It is a warning, not a failure: a short bridge counts too. Fix the model where it can:

- Horizontal hole: `teardrop` (`geom` for a `SolidPart`, `partdesign` for a sketch). Aim the tip at `cls.rotation.up`, the part direction that is up on the bed. Use `flat_top=True` where a shaft must touch the top.
- For a horizontal hole that needs closer fit, use [`partdesign.horihole`](https://hydraraptor.blogspot.com/2020/07/horiholes-2.html) with `PRINTER.layer_height.value`. It compensates for rounded extrusion edges and closes with a short flat bridge. Aim `tip_deg` (measured from sketch +X) along print-up. Match the fixed layer height in the slicer; use a pointed `teardrop` if you need no flat roof or don't want the geometry tied to layer height. Leave upright holes round unless there is a separate fit issue.
- Counterbore or nut pocket that opens toward the bed: cut `counterbore_bridge` with it, at the step, with `PRINTER.layer_height` as `layer`. Put the step on a layer boundary.
- Lower edge: a 45 deg `Chamfer`, not a `Fillet`.

Overhang area alone cannot tell whether a feature needs support: it counts short bridges and features the slicer may already handle. Slice in the exported orientation with support off and inspect the bridge paths before deciding. A warning-free slice still does not verify screw or heat-set insert fit; use a printed coupon for that.

Before you write a new helper, check what FreeCAD already has (`AGENTS.md`). Add a helper only when it adds a type, a validation or a clearer error.

## Add a part

1. Copy `src/parts/bracket.py` (GUI-editable, no input) or `src/parts/spacer.py` (fixed solid with an input) to `src/parts/<name>.py`.
2. Describe dimensions in frozen dataclasses; validate in `__post_init__`. Take bought-part sizes from `src/component/bought/`, sourced from `reference/`.
3. Pick the part kind: `BodyPart` (tune it in the GUI; build the form in `form()`) or `SolidPart` (fixed; build it in `base()`). Make the complete form there: solids, holes, pockets. List fillets and chamfers in `features`; they are applied last. Return bought items from `bought()` as `Seated` items.
4. Verify with `check()`, using `helper/expect.py`. Pair each present feature with an absent-space check.
5. Run `mise run build`: the part is found on its own. Use `BUILD_PART=<name> mise run build` for that part only. To place it, declare its `Joint`s, add it to `ASSEMBLY` in `src/assemblies.py` with `joined()`, and list any fit other than `Disjoint` in `FITS`.

## Example parts

`src/parts/bracket.py` is a printed L bracket fastened with ISO 4762 M4 screws. It shows:

- bought-part sizes from `fasteners.M4` (`component/bought/fasteners.py`), copied from `reference/ISO_4762_Socket_Head_Cap_Screws_ref.txt` and tagged `Assumed` with their source; the screw itself is a `fasteners.Screw(M4, length)`, a `Bought` with a `name` (`M4x10`) and a ghost `shape()`
- `form()` as the complete form, a PartDesign Body: two pads, two counterbored M4 holes in the base, one teardrop clearance hole in the upright, so it prints without support
- `features` applied after: an inside-corner fillet and edge-break chamfers
- a `check()` that pairs each feature with the space around it, with probe points derived from the feature sizes, and checks that each screw ghost (`Seated` in `bought()`) sits in its counterbore without touching the bracket

`src/parts/spacer.py` is a `SolidPart[SpacerSize]`: a round spacer whose bore and wall come from the screw spec and whose height comes from its input. It sets `default_input` (used when built on its own) and overrides `shape(inp)`.

`assemblies.py` places two brackets back to back: the left one is `joined()` to the right one at the `back` joint of each upright, which turns it half a turn about Z. A spacer is `joined()` under the right bracket's first hole with its own `inp=`, so it is built and checked at that height too. `FITS` says the uprights and the spacer `Touch`; every other pair, the screw ghosts included, must be `Disjoint`.

## Conventions

The rules live in [`AGENTS.md`](AGENTS.md) and apply to people and coding agents alike. In short:
- Geometry comes only from saved source files; never patch it through a console.
- Tag every physical input `Measured(value, tol)` or `Assumed(value, reason)`.
- Analytic checks are the gate. Renders are for review only.
- Types over assertions; assertions live in `check()`.

## Not in the template yet

Add these when a project needs them: generic insert and counterbore helpers.

Technical drawing sheets (views, hidden lines, dimensions, title block) are in progress and kept out of the template until they are reliable.

## License

[MIT](LICENSE)
