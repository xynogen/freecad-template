# freecad-template

Template for scripted, checkable, 3D-printable FreeCAD projects. Parts are typed Python classes; every part carries its own geometry check; one source builds the CAD document and the print files.

Extracted from a working multi-part project. It builds out of the box with one example part.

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
mise run build      # out/cad/assembly.FCStd and out/3mf/example_plate.3mf
mise run test       # pure-Python tests, no FreeCAD
mise run test-cad   # geometry self-checks inside FreeCAD
mise run lint       # ruff + ty
```

| Task | What it does |
|---|---|
| `build` | Headless build: parts, checks, FCStd, watertight 3MF |
| `gui` | Same build in a FreeCAD window; the assembly stays open |
| `preview` | Model and checks only, no outputs (fast) |
| `test` | `tests/helper/test_dims.py` with plain Python |
| `test-cad` | `tests/test_cad.py`: patterns and sketch helpers in FreeCAD |
| `lint` | `ruff check` and `ty check` |

A failed `check()` or test exits non-zero, so the task fails.

## Architecture

A part is an object with typed inputs, pure geometry and its own check. Everything flows one way: raw shapes at the top, printed files at the bottom. A layer imports only from the layers above it.

```mermaid
flowchart TD
    subgraph T["Types and FreeCAD boundary"]
        dims["dims<br/>Vec3, Box3, Span, Direction,<br/>Measured, Assumed, Joint"]
        cad["cad<br/>Protocols, vector()"]
    end
    subgraph S["Shapes: raw, standard, custom"]
        geom["geom<br/>box, hole, extrude, revolve,<br/>loft, sweep, shell, bbox"]
        pattern["pattern<br/>linear, grid, polar, mirrored"]
        pd["partdesign<br/>constrained sketches"]
        bought["component/bought<br/>bought-part references"]
    end
    subgraph F["Finish and verify"]
        finish["finish<br/>Fillet, Chamfer, Cut,<br/>EdgeSelector"]
        expect["expect<br/>solid, void, extent,<br/>clear, gap, watertight"]
    end
    subgraph P["Parts"]
        comp["component<br/>Part[In], PartId"]
        part["parts/*<br/>base() + features,<br/>shape(), check()"]
    end
    subgraph A["Assemble and output"]
        asm["assemblies<br/>compose, check fits"]
        out["output<br/>FCStd, 3MF"]
    end
    fc[("FreeCAD<br/>Part, Sketcher, Mesh")]

    dims --> cad
    cad --> fc
    cad --> geom
    geom --> pattern
    geom --> finish
    geom --> expect
    cad --> pd
    expect --> pd
    finish --> part
    geom --> part
    expect --> part
    comp --> part
    bought -.-> part
    part --> asm
    expect --> asm
    asm --> out
    expect --> out
```

How a shape becomes a printed part:

```mermaid
flowchart LR
    A["Raw shape<br/>box, hole, loft"] --> B["base()<br/>primary solids"]
    S["Standard shape<br/>bought part"] -.-> B
    B --> C["features<br/>Fillet, Chamfer, Cut"]
    C --> D["finish()<br/>ordered, edge count asserted"]
    D --> E["check()<br/>feature present, space empty"]
    E --> F["Fit table<br/>parts do not collide"]
    F --> G["3MF<br/>oriented, watertight"]
    classDef later stroke-dasharray: 5 5
    class S,F later
```

Dashed boxes are not in the template yet: bought-part shapes and the `Fit` table.

## Layout

```
src/
  config.py          project-wide constants
  assemblies.py      compose parts, run checks, write outputs
  output.py          save FCStd, export watertight 3MF
  component/         Part[In] base class, PartId; bought/ for bought-part references
  parts/             one module per printed part (start from example_plate.py)
  helper/
    cad.py           Protocols for the FreeCAD API this project uses
    dims.py          plain value types: Vec3, Box3, Span, Direction, Joint, Measured, Assumed, ...
    geom.py          typed shape helpers: box, hole, extrude, revolve, loft, sweep, shell, bbox, ...
    pattern.py       linear, grid, polar, holes_at, mirrored
    partdesign.py    PartDesign and constrained-sketch helpers (rectangle, polygon, rounded_rect, slot)
    finish.py        Fillet, Chamfer, Cut and finish()
    expect.py        named geometry assertions used in check()
scripts/             build runners only, no geometry
tests/               mirrors src/
build.FCMacro        entry point; reloads modules, then calls assemblies.build()
```

`src/` is flat and imported by absolute name (`from helper.geom import box`).

## Helpers over FreeCAD operations

Each helper takes the project's types (`Box3`, `Vec3`, `Direction`, `Span`) and fails early with a message that names the numbers. The raw FreeCAD call is the right choice only when no helper exists.

| Want | Helper | Wraps | Adds |
|---|---|---|---|
| Box, hole, rounded box | `box`, `hole`, `rounded_box` (`helper/geom.py`) | `makeBox`, `makeCylinder`, `makeFillet` | `Box3`/`Direction` inputs; rejects bad radius |
| Pad, extrude | `extrude(face, direction, length)` | `face.extrude` | rejects length <= 0 |
| Revolve | `revolve(face, axis, degrees, about)` | `face.revolve` | rejects degrees outside 0..360 |
| Loft | `loft(sections, ruled)` | `Part.makeLoft` | needs two sections |
| Sweep | `sweep(profile, path, frenet)` | `makePipeShell` | typed `Wire` |
| Shell | `shell(solid, wall, open_faces)` | `makeThickness` | rejects a wall that does not fit, with volume |
| Offset, distance | `offset`, `distance` | `makeOffsetShape`, `distToShape` | one number instead of a tuple |
| Real extents | `bbox(shape)` | `optimalBoundingBox` | returns `Box3`; ignores spline control points |
| Shape diagnosis | `diagnose(name, shape)` | `Shape.check(True)` | error names the part |
| Fillet, chamfer, cut | `Fillet`, `Chamfer`, `Cut`, `finish` (`helper/finish.py`) | `makeFillet`, `makeChamfer`, `cut` | ordered `features`; edge count asserted |
| Arrays and mirror | `linear`, `grid`, `polar`, `holes_at`, `mirrored` (`helper/pattern.py`) | `translated`, `rotate`, `mirror` | plain shapes to fuse or cut once |
| Sketch profiles | `polygon`, `rounded_rect`, `slot` (`helper/partdesign.py`) | `Sketcher.Constraint` | fully constrained; `check_constrained` names the sketch |
| Checks | `expect.*` (`helper/expect.py`) | `isInside`, `common`, `distToShape`, mesh checks | message names the point, axis or overlap |
| 3MF export | `output.three_mf` | `MeshPart`, `Mesh` | print orientation, bed fit, watertight check |

Before you write a new helper, check what FreeCAD already has (`AGENTS.md`). Add a helper only when it adds a type, a validation or a clearer error.

## Add a part

1. Copy `src/parts/example_plate.py`.
2. Add a member to `PartId` in `src/component/__init__.py`.
3. Describe dimensions in frozen dataclasses; validate in `__post_init__`.
4. Build the solid in `base()`; list fillets, chamfers and cuts in `features`.
5. Verify with `check()`, using `helper/expect.py`. Pair each present feature with an absent-space check.
6. Compose the part in `src/assemblies.py`, then run `mise run build`.

## Conventions

The rules live in [`AGENTS.md`](AGENTS.md) and apply to people and coding agents alike. In short:
- Geometry comes only from saved source files; never patch it through a console.
- Tag every physical input `Measured(value, tol)` or `Assumed(value, reason)`.
- Analytic checks are the gate. Renders are for review only.
- Types over assertions; assertions live in `check()`.

## Not in the template yet

Add these with the first multi-part assembly: the `Fit` table, a `Report` dataclass, joint-based placement, an output layer for colour and visibility, and generic insert and counterbore helpers.

## License

[MIT](LICENSE)
