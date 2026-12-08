# freecad-template

Template for scripted, checkable, 3D-printable FreeCAD projects. Parts are typed Python classes; every part carries its own geometry check; one source builds the CAD document and the print files.

Extracted from a working multi-part project. It builds out of the box with one example part.

## Requirements

| Tool | Use |
|---|---|
| [FreeCAD 1.1](https://www.freecad.org/downloads.php) | Runs the build. Bundles Python, OCCT, Qt and numpy; nothing to `pip install`. |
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
    geom.py          OCCT shape helpers
    pattern.py       linear, grid, polar, holes_at
    partdesign.py    PartDesign and constrained-sketch helpers (rectangle, polygon, rounded_rect, slot)
    finish.py        Fillet, Chamfer, Cut and finish()
    expect.py        named geometry assertions used in check()
scripts/             build runners only, no geometry
tests/               mirrors src/
build.FCMacro        entry point; reloads modules, then calls assemblies.build()
```

`src/` is flat and imported by absolute name (`from helper.geom import box`).

## Use FreeCAD's own operations

The template wraps only what FreeCAD lacks. Call the rest directly on a `Shape`:

| Want | Call |
|---|---|
| Pad, extrude | `face.extrude(vec)` |
| Revolve | `face.revolve(base, axis, degrees)` |
| Loft | `Part.makeLoft(wires, solid)` |
| Sweep | `wire.makePipeShell([profile], solid, frenet)` |
| Fillet, chamfer | `shape.makeFillet(r, edges)`, `shape.makeChamfer(d, edges)`; list them in `features` |
| Shell | `shape.makeThickness(faces, offset, tol)` |
| Mirror | `shape.mirror(base, normal)` |
| Pocket, hole | `base.cut(tool)`; list it as a `Cut` in `features` |

The template adds `linear`, `grid`, `polar` and `holes_at` (FreeCAD has no shape-level array), constrained sketch profiles, `EdgeSelector` and `expect`.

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
