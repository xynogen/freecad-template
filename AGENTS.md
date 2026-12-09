# Template status

- This is a project template. `src/parts/socket_screw.py` is the reference part. A project edits only `src/parts/` (one `Part` class per module; the build discovers it) and `src/assemblies.py` (which parts sit where). `src/pipeline.py`, `scripts/` and `helper/` are framework code. Bought-part sizes come from `reference/` via `src/component/bought/`.
- `Fit`, `Report` and joint placement below are required for real assemblies but are not yet in the template; add them in `src/helper/` and `src/assemblies.py` with the first multi-part assembly.
- Tasks: `mise run build|gui|preview|render|triangles|test|lint`. `BUILD_PART=<name>` limits `build` to one part. Rename `build.FCMacro` outputs and `BUILD_*` variables only if the project needs it.

# Outputs

Every output is generated from the parts that the build finds; adding a part needs no script change. Each task deletes stale files in its own folder.

| Task | Writes | Runs in |
|---|---|---|
| `build` | `out/3mf/<part>.3mf`, `out/cad/assembly.FCStd` (or `<part>.FCStd` with `BUILD_PART`) | FreeCAD GUI under xvfb |
| `render` | `out/render/{iso,top,front,right}.png` of the assembly | FreeCAD GUI under xvfb |
| `triangles` | prints the triangle count per 3MF/OBJ in `out/` | FreeCAD or plain Python |

- Scripts that run in the FreeCAD GUI binary cannot print to the terminal; write a log under `out/` and let the task print it. The Flatpak build cannot read `/tmp`, so keep scripts it runs inside the project.

# FreeCAD workflow

- Load the `freecad` skill for the FreeCAD API cheat sheet, standards, fits and verification order. This file holds the project rules and wins on conflict.

- Define parts in `src/parts/` and compose the assembly in `src/assemblies.py`. Reserve `scripts/` for build runners and output generation; do not define parts or compose assemblies there.
- Put the component base API in `src/component/__init__.py`. Put bought-part references (sizes and ghost shapes of parts you buy, not print) in `src/component/bought/`, one module per bought item (for example `servo`, `fasteners`). Import the module, not its members, and name members without repeating the module name (`servo.shape()`, `fasteners.M3_HEAD_R`).
- Define each printed part as a class subclassing `Part[In]` from `src/component/`. `In` is a frozen dataclass that holds every input the part needs from other parts or bought references; use `None` when the part needs none. A module-level builder or a raw FreeCAD object alone is not the part API.
- Give each part class `color: ClassVar[Rgb]` and `rotation: ClassVar[PrintRotation]`. Implement `shape(inp) -> Shape` to build the geometry and `check(shape, inp) -> None` to verify it. Both methods are pure: no FreeCAD document, no view provider, no state stored on `self` between calls.
- Build PartDesign parts in a scratch document inside `shape()` and return the recomputed `.Shape`. Callers always receive a `Shape`.
- Split each part into `base() -> Shape` (primary solids only) and `features`, an ordered tuple of `Fillet`, `Chamfer` and `Cut` values from `src/helper/finish.py`. `build()` is `finish(base(), features)` and contains no fillet, chamfer, cut or selection logic. The order of the tuple is the finishing order; assemblies may call `base()` and `finish()` separately to finish a part after it is placed.
- Select edges for a `Fillet` or `Chamfer` with a frozen `EdgeSelector` dataclass (a named class with `name`, `count` and `matches(shape, edge)`), never an inline `BoundBox` filter in the part body. A selector fails through `select(..., what, count)` when the edge count differs.
- Pass the build result directly to callers and tests; do not recover it from the active document or an exported file. Apply colour, transparency, visibility and grouping only in the output layer, from the part's class data.
- Reuse geometry utilities in `src/helper/geom.py` for shape operations and `src/helper/partdesign.py` for native features. Share repeated hole, chamfer, and fillet logic there; keep part-specific dimensions and edge choices with the part.
- Keep `src/` flat: its top-level modules and packages (`config`, `assemblies`, `component`, `helper`, `parts`, ...) are imported by absolute name, with no project package around them. The repository name already says what the code is. Use absolute imports (`import config as C`, `from helper.geom import box`, `from parts import my_part`), never relative imports.
- Put standalone automated tests in `tests/`, mirroring `src/` (for example, `src/parts/` → `tests/parts/`). Keep fit-test coupon geometry in the CAD source.
- Make all geometry changes in checked-in source files under `src/` or in the relevant project macro. Run the saved code to rebuild and verify the model. Do not create, test-fit, or patch geometry through direct FreeCAD console or MCP `execute_code` calls.
- Use direct FreeCAD code only for UI tasks, such as opening documents, toggling visibility, setting the view, or capturing renders. Run saved scripts or macros with `execute_file` or the project build tasks for geometry work.
- Keep one canonical geometry per assembly part. Generate CAD, renders, and print exports from that same source. Keep fit-test coupons separate; do not introduce alternative part geometries unless requested.

# Python tooling

- Use Astral `uv` for standalone Python scripts and dependency management, `ruff` for linting and formatting, and `ty` for type checking. Use `mise run lint` for the existing project checks.
- Run FreeCAD macros and scripts that import FreeCAD inside FreeCAD’s bundled Python, not with `uv run`. Keep system Python for scripts that depend on system GTK/Cairo bindings.
- Before you write a helper, check what FreeCAD already has: probe `dir(module)` in the installed FreeCAD's own Python (`Part.Shape`, `PartDesign`, `Draft`, `Assembly`, `Measure`, `Mesh`), and read `freecad-stubs` offline as a reference. Call the FreeCAD function directly unless a helper adds something: a project type (`Box3`, `Vec3`, `Direction`), input validation, or an error that names the numbers. Run it once on a small shape before you rely on it.
- Type FreeCAD calls through the Protocols in `src/helper/cad.py`. Declare there only the FreeCAD API this project uses, and annotate shapes, vectors and placements with those Protocols. Do not depend on `freecad-stubs`: it is unmaintained and diverges from runtime behaviour. Switch to official FreeCAD stubs once FreeCAD ships them, and delete the matching Protocols in the same change.

# Comments

- Make the code explain itself. Express intent through names, types, enum members and small named functions instead of comments.
- Keep a comment only when the code cannot say it: a physical reason or measurement source, a known ceiling (`ponytail:`), or a non-obvious FreeCAD workaround. One line, stating why, never what.
- Do not write docstrings that repeat the name or signature. Do not comment enum members, fields or constants whose name already states their meaning.
- Delete a comment when you rename or retype code so the comment is no longer needed.

# Types

- Annotate every public function, method and dataclass field. Do not use `Any` in a public signature.
- Keep FreeCAD types at the boundary. Use plain value types inside the model: `Vec3`, `Span`, `Box3`, `Direction`, `PrintRotation`, `Rgb`, `Transparency` from `src/helper/dims.py`. Convert to `App.Vector` or `App.Placement` only where FreeCAD is called.
- Pass a region as `Box3`, not six loose floats. Pass a direction as `Direction`, not a vector literal.
- Tag every physical input as `Measured(value, tol)` or `Assumed(value, reason)`. Do not mark an unmeasured value only in a comment; reports list `Assumed` values from the data.
- Group the values of one bought or calibrated item in a frozen spec dataclass, such as `InsertSpec` or `ScrewSpec`. Derive dependent values (maximum size, pocket depth) as properties, not as separate constants.
- Group a part's dimensions by feature in a frozen dataclass (`Rib`, `ScrewAccess`, `Boss`) with one named instance per feature. Field names replace explanatory comments. Keep a loose module constant only for a value that belongs to no feature.
- Validate rules inside one feature in its `__post_init__`. Put rules that relate two features in one assert block after the instances. Do not keep aliases of other modules' values (`DISK_R = C.HUB_R`) or single-item tuples used as loops.
- A part's name is its module file name (`parts/socket_screw.py` → `socket_screw`), set by `Part`. Key outputs and the build `Report` by that name; keep one `Part` class per module.
- Describe every fit between parts as a `Fit` value (`Disjoint`, `Clear`, `Touch`, `Inside`) in one table in the assembly. Handle the `Fit` union with `match` and `assert_never` so `ty` flags a missing case.
- Declare each part's mating points as `Joint(name, origin: Vec3, axis: Direction)` values in the part's own frame. Place parts in the assembly by pairing joints, for example hub to shaft. Do not compute a placement from coordinate formulas in the assembly.
- Make the build `Report` a frozen dataclass tree, serialised with `asdict`. Do not build reports as `dict[str, Any]`.

# Evidence

- Treat analytic contracts as the required gate: part `check()` methods, the `Fit` table and print-export checks must pass before a change is done.
- Use renders, snapshots and visual comparisons for review only. They do not prove a fit or a dimension; do not replace an analytic check with one.

# Assertions

- Prefer types over assertions. Encode a value-domain invariant (range, unit vector, axis, ordered bounds, positive size) in a small type — a frozen dataclass, `NamedTuple`, `Enum`, `NewType` or `Literal` — validated once at construction. Then annotate the API with it so `ty` checks every caller. Do not repeat `assert` for what a type already guarantees.
- Keep `assert` for facts that only exist after geometry is built, such as a hole being open or the result being one solid, and put them in `check()`.

- Keep assertions out of the construction flow. A `build()` method and its geometry helpers create shapes; they do not interleave construction with verification.
- Validate constants and parameters before construction, in one block at the top of the module or in a dedicated validation method.
- Verify results in `check()` or a named check method that receives the build result.
- Write geometry checks with the named helpers in `src/helper/expect.py` (for example `expect.solid`, `expect.void`, `expect.clear`, `expect.single_solid`). Each helper asserts one requirement and stops at the first failure. Do not repeat raw `common().Volume < TOL` or `isInside(...)` probes in part code.
- Use one condition per assertion and a message that states the failed requirement.
- Pair each present-feature check with an absent-space check, such as a hole being empty and its surrounding wall being solid.
- Put edge and face selection checks in shared selector helpers in `src/helper/geom.py` so part construction stays readable.
