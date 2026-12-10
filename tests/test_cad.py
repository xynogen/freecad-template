"""Run every tests/**/test_*.py inside FreeCAD: import each file and call each of its check_* functions.
Run by `mise run test-cad`; the result goes to out/test-cad.log (the GUI binary does not forward stdout)."""

import contextlib
import importlib.util
import os
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'lib'), str(ROOT / 'tests')]
LOG = ROOT / 'out' / 'test-cad.log'


def test_files() -> list[Path]:
    files = sorted(p for p in (ROOT / 'tests').rglob('test_*.py') if p != Path(__file__).resolve())
    stems = [p.stem for p in files]
    if duplicates := sorted({s for s in stems if stems.count(s) > 1}):
        raise ValueError(f'test file names must be unique (each is imported by its name): {duplicates}')
    return files


def run(path: Path) -> list[str]:
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise ImportError(f'cannot load {path}')
    module = importlib.util.module_from_spec(spec)
    # Registered so inspect.getfile() finds classes defined in the test (the report names their source).
    sys.modules[path.stem] = module
    spec.loader.exec_module(module)
    checks = [
        f for name, f in vars(module).items() if name.startswith('check_') and getattr(f, '__module__', '') == path.stem
    ]
    if not checks:
        raise ValueError(f'{path.relative_to(ROOT)} defines no check_* function')
    for check in checks:
        check()
    return [check.__name__ for check in checks]


def main() -> int:
    try:
        for path in test_files():
            print(f'PASS: {path.relative_to(ROOT)}: {", ".join(run(path))}')
    except Exception:  # noqa: BLE001 - report and return a nonzero status
        traceback.print_exc()
        return 1
    return 0


LOG.parent.mkdir(parents=True, exist_ok=True)
with LOG.open('w', buffering=1) as log, contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
    status = main()
os._exit(status)
