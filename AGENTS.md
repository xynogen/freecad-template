# Template status

Rules for coding agents. People: start with the Quick start in `README.md`.

- This is a project template. Copy a reference part for each new part: `src/parts/bracket.py` (a `BodyPart` with a PartDesign feature tree, no input) or `src/parts/spacer.py` (a `SolidPart` with an input and `default_input`).
- Project-owned files: `src/parts/` (one part class per module; the build discovers it), `src/assemblies.py` (which parts sit where, and the `FITS` table), `src/config.py` (printer, materials, mesh tolerance), `src/project.py` (hands parts, assembly, fits and printer limits to the framework as one `Project`), `src/component/bought/` and `reference/` (bought-part sizes and their sources). Everything else (`lib/framework/`, `lib/helper/`, `scripts/`, `build.FCMacro`, `mise.toml`) is framework code.
- Read part facts from `out/report.json`, never guess them. The build writes a `Report` (`lib/framework/pipeline.py`) there: the project version (`[project] version` in `pyproject.toml`); per part its name, kind (`SolidPart`/`BodyPart`), source file, material, colour, print rotation, size and print size in mm, volume, mass, features, bought items, every `Assumed` value in its module, its 3MF triangle count and the mesh tolerance used; per placed copy its name, part, position and turn; per `FITS` pair its fit and measured gap. A new part appears there with no extra code. `out/build.log` holds a one-line summary per part, warnings and any traceback.
- Tasks: `mise run build|gui|preview|render|triangles|test|test-cad|lint`. `BUILD_PART=<name>` limits `build` to one part. Rename `build.FCMacro` outputs and `BUILD_*` variables only if the project needs it.

# Outputs

Every output is generated from the parts that the build finds; adding a part needs no script change. `build` deletes stale files in `out/3mf/` and `out/cad/`; `render` replaces `out/render/`.

| Task | Writes | Runs in |
|---|---|---|
| `build` | `out/3mf/<part>.3mf`, `out/cad/assembly.FCStd` (or `<part>.FCStd` with `BUILD_PART`), `out/report.json`, `out/build.log` | FreeCAD GUI under xvfb |
| `render` | `out/render/{iso,top,front,right}.png` of the assembly, `out/report.json`, `out/build.log` | FreeCAD GUI under xvfb |
| `test-cad` | `out/test-cad.log`: every `check_*` in every `tests/**/test_*.py` | FreeCAD GUI under xvfb |
| `triangles` | prints the triangle count per 3MF/OBJ in `out/` | plain Python |

- Scripts that run in the FreeCAD GUI binary cannot print to the terminal; redirect stdout and stderr to a line-buffered log under `out/` and run them through `scripts/headless.sh <script> <log>`, which deletes the old log first, stops FreeCAD after `FREECAD_TIMEOUT` seconds (default 600) and says so when FreeCAD dies without a log. The Flatpak build cannot read `/tmp`, so keep scripts it runs inside the project.
- Place the same part more than once with a distinct `label=` on each `Placed`; the build fails on duplicate names. A part whose `In` is not `None` must set `default_input` (used when it is built on its own) or be placed with `inp=`.
- Every part is built and checked once on its own; a placed copy with the default input reuses that shape, and a copy with another input is built and checked with it. The 3MF is the part on its own; the FCStd holds the placed copies, coloured from the part class.
- After every `build`, check each part's `triangles` in `out/report.json` (`mise run triangles` counts any 3MF/OBJ): small for flat faces, growing with curved area and small radii. If a count looks wrong, find the cause before changing `MESH_TOLERANCE` in `src/config.py` (all parts) or a part's `mesh_tolerance` class attribute (that part only), and report the counts with the tolerance used.

# FreeCAD workflow

- Load the `freecad` skill for the FreeCAD API cheat sheet, standards, fits and verification order. This file holds the project rules and wins on conflict.

- Define parts in `src/parts/` and compose the assembly in `src/assemblies.py`. Reserve `scripts/` for build runners and output generation; do not define parts or compose assemblies there.
- The framework lives in `lib/framework/`: the abstract contracts in `__init__.py` (`Part`, `Placed` and `joined()` for printed parts, `Bought` and `Seated` for bought items), one module per part kind (`solid.py` → `SolidPart`, `body.py` → `BodyPart`), `pipeline.py` (discovery, build, checks, fit table, `Project`, `Report`) and `output.py` (3MF, FCStd, colours). Put bought items (screws, inserts, servos) in `src/component/bought/`, one module per family (for example `servo`, `fasteners`): a frozen spec dataclass with the standard sizes (`fasteners.ScrewSpec`, instance `fasteners.M4`) and a `Bought` subclass that builds the ghost (`fasteners.Screw(spec, length)`). Import the module, not its members, and name members without repeating the module name (`fasteners.Screw`, not `fasteners.FastenerScrew`).
- `Part[In]` is abstract: it declares `shape(inp)`, `add_to(doc, name, inp)`, `check(shape, inp)` and `bought(inp)`. The pipeline, output layer and assembly call only these, never test which kind a part is. Define each printed part as a class subclassing `SolidPart[In]` (from `framework.solid`) or `BodyPart[In]` (from `framework.body`), never `Part` directly. `In` is a frozen dataclass that holds every input the part needs from other parts or bought references; use `None` when the part needs none. A module-level builder or a raw FreeCAD object alone is not the part API.
- Give each part class `color: ClassVar[Rgb]`, `rotation: ClassVar[PrintRotation]` and `material: ClassVar[Material]`; `Part` fails at class definition when one is missing. Implement `check(cls, shape, inp) -> None` as a `@classmethod` to verify the geometry, and name the part in messages and ghosts through `cls` (`cls.name`, `cls.ghosts(inp)`), never the class name, so a copied part checks itself. `check()` and `shape()` are pure: no state stored between calls, and any document they need is a scratch one they close. `add_to()` adds the part in its own frame; the output layer places and colours it.
- A part that holds bought items returns them from `bought(inp) -> dict[str, Seated]`: each `Seated(item, at, facing)` is a `Bought` at a point in the part's own frame, its own +Z turned to `facing` (default `Z_POS`), as `Placed` is a part in the assembly. Every `Bought` has the same interface: `name` (catalogue name, for example `M4x10`) and `shape()` (the ghost in its own frame). `check()` passes `cls.ghosts(inp)` (the seated shapes, keyed like `bought()`) to its clearance checks, the assembly shows the same shapes as grey, see-through ghosts, and the `Report` lists each as `label: name`. They are never printed or exported to 3MF. A bought item that no part's `bought()` uses is not checked against the model. Keep bought items as plain `Part::Feature` solids, never a feature tree: their sizes come from a standard, not from a GUI edit.
- Choose the part kind per part. `BodyPart` for a printed part you will tune in the GUI: `form(doc, inp) -> Body` builds the complete form as a PartDesign Body (sketches, pads, pockets), `body()` adds `features` as PartDesign Fillet/Chamfer and checks every sketch is fully constrained, `shape()` builds the same Body in a scratch document and returns its `.Shape`, and `add_to()` puts the live Body in the FCStd. `SolidPart` for a simple or fixed part: `base() -> Shape` builds the form, `shape()` defaults to `finish(base(), features)` (override it only when the part needs its input or a different build), and `add_to()` puts one `Part::Feature` solid in the FCStd. Callers always receive a `Shape`.
- Every part is built twice per build: once alone for checks, 3MF and the assembly, once by `add_to()` for the FCStd. A `BodyPart` costs more: the FCStd is larger and every GUI edit recomputes the chain after it, slowest at fillets and chamfers. Use `SolidPart` when nobody edits the part in the GUI.
- GUI edits to a Body change only the open document. The next build regenerates it from `src/parts/`; make lasting changes there.
- Make the shape first, then finish it. `base()` (`SolidPart`) or `form()` (`BodyPart`) returns the complete form: every solid, hole, pocket and counterbore. `features` is an ordered tuple of `Fillet` and `Chamfer` values from `lib/helper/finish.py`, applied to that complete form, so edge selectors see the final edges. Do not cut holes after rounding: a later cut can remove or split a rounded edge. Keep fillet, chamfer and selection logic out of `base()` and `form()`.
- Select edges for a `Fillet` or `Chamfer` with a frozen `EdgeSelector` dataclass (a named class with `name`, `count` and `matches(shape, edge)`), never an inline `BoundBox` filter in the part body. A selector fails through `select(..., what, count)` when the edge count differs.
- Pass the build result directly to callers and tests; do not recover it from the active document or an exported file. Apply colour, transparency, visibility and grouping only in the output layer, from the part's class data.
- Reuse geometry utilities in `lib/helper/geom.py` for shape operations and `lib/helper/partdesign.py` for native features. Share repeated hole, chamfer, and fillet logic there; keep part-specific dimensions and edge choices with the part.
- Keep the framework (`lib/framework/`) and the helper library (`lib/helper/`) apart from the project code in `src/`. Both are project-independent: they never import `config`, `assemblies`, `component`, `parts`, `project` or anything else from `src/`; `src/` imports them. The project reaches the framework only through `src/project.py`. Put a helper in `lib/helper/` only when any part in any project could use it; keep part-specific code in `src/`.
- Keep `src/` and `lib/` flat: their top-level modules and packages (`config`, `assemblies`, `project`, `component`, `parts` in `src/`; `framework`, `helper` in `lib/`) are imported by absolute name, with no project package around them. Both folders are on the import path (`build.FCMacro`, `pyproject.toml`). Use absolute imports (`import config as C`, `from helper.geom import box`, `from framework.body import BodyPart`), never relative imports.
- Put standalone automated tests in `tests/`, mirroring `src/` and `lib/` (for example, `src/parts/` → `tests/parts/`, `lib/helper/` → `tests/helper/`). Name each file `test_<name>.py` with a name unique across `tests/`, and put its checks in `check_*` functions: `mise run test-cad` imports every such file and runs every `check_*` (a file with none fails). Shared test helpers live in `tests/support.py`. A test that needs no FreeCAD also runs with plain `uv` (`mise run test`). Keep fit-test coupon geometry in the CAD source.
- Make all geometry changes in checked-in source files under `src/` or in the relevant project macro. Run the saved code to rebuild and verify the model. Do not create, test-fit, or patch geometry through direct FreeCAD console or MCP `execute_code` calls.
- Use direct FreeCAD code only for UI tasks, such as opening documents, toggling visibility, setting the view, or capturing renders. Run saved scripts or macros with `execute_file` or the project build tasks for geometry work.
- Keep one canonical geometry per assembly part. Generate CAD, renders, and print exports from that same source. Keep fit-test coupons separate; do not introduce alternative part geometries unless requested.

# Python tooling

- Use Astral `uv` for standalone Python scripts and dependency management, `ruff` for linting and formatting, and `ty` for type checking, with every ty rule set to error (`[tool.ty.rules] all = "error"`). Use `mise run lint` for the project checks; do not add a second type checker.
- Run FreeCAD macros and scripts that import FreeCAD inside FreeCAD’s bundled Python, not with `uv run`. Keep system Python for scripts that depend on system GTK/Cairo bindings.
- Before you write a helper, check what FreeCAD already has: probe `dir(module)` in the installed FreeCAD's own Python (`Part.Shape`, `PartDesign`, `Draft`, `Assembly`, `Measure`, `Mesh`), and read `freecad-stubs` offline as a reference. Call the FreeCAD function directly unless a helper adds something: a project type (`Box3`, `Vec3`, `Direction`), input validation, or an error that names the numbers. Run it once on a small shape before you rely on it.
- Type FreeCAD calls through the Protocols in `lib/helper/cad.py`. Declare there only the FreeCAD API this project uses, and annotate shapes, vectors and placements with those Protocols. Do not depend on `freecad-stubs`: it is unmaintained and diverges from runtime behaviour. Switch to official FreeCAD stubs once FreeCAD ships them, and delete the matching Protocols in the same change.

# Comments

- Make the code explain itself. Express intent through names, types, enum members and small named functions instead of comments.
- Keep a comment only when the code cannot say it: a physical reason or measurement source, a known ceiling (`ponytail:`), or a non-obvious FreeCAD workaround. One line, stating why, never what.
- Do not write docstrings that repeat the name or signature. Do not comment enum members, fields or constants whose name already states their meaning.
- Delete a comment when you rename or retype code so the comment is no longer needed.

# Types

- Annotate every public function, method and dataclass field. Do not use `Any` in a public signature; the only exception is `framework.AnyPart` / `AnyPlaced` for collections of parts with different inputs. Mark every overriding method `@override` (import it from `framework`, which works on Python 3.11). Wrap an untyped FreeCAD return in `cast()` to the `helper.cad` Protocol.
- Keep FreeCAD types at the boundary. Use plain value types inside the model: `Vec3`, `Span`, `Box3`, `Direction`, `Turn`, `Joint`, `Fit`, `PrintRotation`, `Rgb`, `Transparency` from `lib/helper/dims.py`. Convert to `App.Vector` or `App.Placement` only where FreeCAD is called.
- Pass a region as `Box3`, not six loose floats. Pass a direction as `Direction`, not a vector literal.
- Tag every physical input as `Measured(value, tol)` or `Assumed(value, reason)`. Do not mark an unmeasured value only in a comment; reports list `Assumed` values from the data.
- Group the values of one bought or calibrated item in a frozen spec dataclass, such as `InsertSpec` or `ScrewSpec`. Derive dependent values (maximum size, pocket depth) as properties, not as separate constants.
- Group a part's dimensions by feature in a frozen dataclass (`Rib`, `ScrewAccess`, `Boss`) with one named instance per feature. Field names replace explanatory comments. Keep a loose module constant only for a value that belongs to no feature.
- Validate rules inside one feature in its `__post_init__`. Put rules that relate two features in one assert block after the instances. Do not keep aliases of other modules' values (`DISK_R = C.HUB_R`) or single-item tuples used as loops.
- A part's name is its module file name (`parts/bracket.py` → `bracket`), set by `Part`. Key outputs and the build `Report` by that name; keep one `Part` class per module.
- Describe every fit between parts as a `Fit` value (`Disjoint`, `Touch`, `Clear(gap)`, `InsideBox`, in `lib/helper/dims.py`) in the one `FITS` table in `src/assemblies.py`, keyed by a pair of names. The build checks every pair of placed copies and bought items (`'<copy> <label>'`, for example `'right bracket screw 0'`); a pair not in the table must be `Disjoint`, and a name in the table that the assembly does not have fails the build. `InsideBox` is ordered: the first name sits inside the second's bounding box (the box only, not its shape). Handle the `Fit` union with `match` and `assert_never` so `ty` flags a missing case.
- Declare each part's mating points as `Joint(name, origin: Vec3, axis: Direction, up: Direction | None)` class attributes in the part's own frame, the axis pointing out of the part. Place parts in the assembly by pairing joints with `joined(part, mine, to, theirs)`, which turns and moves the part so the joints meet with their axes facing each other. Do not compute a placement from coordinate formulas in the assembly. `joined()` keeps every part on the X, Y, Z axes. Set `up` on both joints when the roll about the joint axis matters: the two ups then point the same way. With `up` on neither, `joined()` picks the roll (a half turn goes about Z, so a part flipped end to end stays upright).
- Make the build `Report` a frozen dataclass tree, serialised with `asdict`. Do not build reports as `dict[str, Any]`.

# Print-oriented helpers

Choose a helper by how the part sits on the print bed, not by its orientation in the assembly. `PrintRotation.up` gives the direction that points up in the part's own frame.

| Feature in print orientation | Helper | What to check |
|---|---|---|
| Upright screw clearance that prints undersized | `partdesign.polyhole(sk, center, across_flats, sides=7)` | Size the inscribed circle to the desired clearance diameter, not the corners. Test the side count and clearance on a coupon. |
| Horizontal hole without a flat bridge | `geom.teardrop` for a solid cutter, `partdesign.teardrop` for a sketch | Aim the tip along print-up. `flat_top=True` trades the point for a short bridge. |
| Horizontal hole where fastener fit matters | `partdesign.horihole(sk, center, radius, layer_height, tip_deg=90)` | Horiholes 2 compensates for rounded extrusion edges and has a short flat roof. Match `PRINTER.layer_height.value` in the slicer. `tip_deg` is measured from sketch +X toward print-up. |
| Counterbore opening toward the bed | `geom.counterbore_bridge(hole_radius, bore_radius, at, direction, layer)` | Cut the extra void along with the bore and through-hole. Put `at` on the transition layer boundary and point `direction` into the through-hole. The slot and square each take one layer. Do not use this for sideways counterbores. |

Check bed fit and mesh validity first. Then review `overhang_mm2` in `out/report.json`: it includes short bridges, so it is not a support verdict. Slice in the exported orientation with support off and inspect the bridge paths. A clean slice does not verify printed screw or insert fit.

# Evidence

- Treat analytic contracts as the required gate: part `check()` methods, the `Fit` table and print-export checks must pass before a change is done.
- Use renders, snapshots and visual comparisons for review only. They do not prove a fit or a dimension; do not replace an analytic check with one.

# Assertions

- Prefer types over assertions. Encode a value-domain invariant (range, unit vector, axis, ordered bounds, positive size) in a small type — a frozen dataclass, `NamedTuple`, `Enum`, `NewType` or `Literal` — validated once at construction. Then annotate the API with it so `ty` checks every caller. Do not repeat `assert` for what a type already guarantees.
- Keep `assert` for facts that only exist after geometry is built, such as a hole being open or the result being one solid, and put them in `check()`.

- Keep assertions out of the construction flow. `base()`, `shape()` and their geometry helpers create shapes; they do not interleave construction with verification.
- Validate constants and parameters before construction, in one block at the top of the module or in a dedicated validation method.
- Verify results in `check()` or a named check method that receives the build result.
- Write geometry checks with the named helpers in `lib/helper/expect.py` (for example `expect.solid`, `expect.void`, `expect.clear`, `expect.single_solid`). Each helper asserts one requirement and stops at the first failure. Do not repeat raw `common().Volume < TOL` or `isInside(...)` probes in part code.
- Use one condition per assertion and a message that states the failed requirement.
- Pair each present-feature check with an absent-space check, such as a hole being empty and its surrounding wall being solid.
- Put edge and face selection checks in shared selector helpers in `lib/helper/geom.py` so part construction stays readable.
